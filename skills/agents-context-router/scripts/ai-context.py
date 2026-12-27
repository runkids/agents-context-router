#!/usr/bin/env python3
"""Print only the doc sections a task needs.

usage: ai-context.py list [--json] | check [--json] [--strict] | --version | --help
       ai-context.py [--preview --json] [--dedupe] <topic> [<topic>...]

usage: ai-context.py --find <text>
Search routed lines for a case-sensitive literal and print the first location
per topic. An empty result is still a success.

JSON output (schemaVersion 1) has schemaVersion, version, ok, topics, problems.
check adds warnings, rootInstructions {path, bytes, cap} and mounts [{mount, root,
rootInstructions, topics, problems, warnings}]; its topics have name, description, bytes,
cap and sources [{path, heading?}]. list topics have name and description, plus
mount and root for mounted topics; list adds notices [{mount, message}].
bytes is null when unreadable; a mount that cannot load has null rootInstructions
(and null root when its root cannot be resolved).
Problems have kind and message, plus topic, file, line (link problems only) or
mount where they apply. Kinds: budget, source, root, unlisted, orphan, link, mount,
config. Warnings have the same shape, with kinds age, path, repeat,
shadow, import, key and router.
ok is false when the outer root or any mount has a problem, or a warning in strict mode; check keeps each
mount's problems in its mounts entry, not in top-level problems. Inside a
mount, file is relative to that mount's root, and the mount's root is relative
to the outer root.
New fields keep schemaVersion 1; a breaking change bumps it, so refuse unknown
values. A config that cannot load or validate prints no JSON (one line on stderr, status 1).

--preview --json reports the load's total UTF-8 bytes (including native newlines)
and ordered topics [{name, sources: [{path, heading?, startLine, endLine, omitted}]}].
Lines are one-based and inclusive in the original file, null for an empty body.
Preview validates even omitted sources and never writes AI_CONTEXT_LOG.
If both --preview and --json are local topics, the pair loads them normally.

Topics live in wiki/ai-context.json. A source is a whole file or one exact
heading (the section runs to the next heading of the same or higher level).
Only # headings outside lists, quotes, code and HTML blocks count; underlined
(Setext) headings neither match nor end a section.
List uses the first source's frontmatter description when the topic omits one.
A source may set "frontmatter": true to exclude a closed opening YAML-style
envelope from heading discovery; whole-file output and default behavior stay unchanged.
check also fails on orphans, so docs cannot silently drift out of the router:
wiki pages no topic loads, history files missing from the router index, and
nested AGENTS.md files no topic loads, opted-in indexed pages no instructions name, and relative Markdown links are checked.
Set "okfReservedPages" to true to exempt index.md and log.md under the wiki
from orphan checks; relative links in those pages are still checked.
Mounted roots have independent topic namespaces and configs; check excludes
their subtrees from the outer wiki scan and checks each root separately.
List bulky trees that hold no instructions under "skipDirs" (exact paths or
case-sensitive fnmatch globs) to keep check from walking them; the wiki is walked
except for mounted subtrees, which are checked under their own configs.
List deliberate routing exceptions under
"unrouted" in the config as exact paths or case-sensitive fnmatch globs,
each with a reason. Keys match themselves and other names via fnmatch, regardless
of existence; use wiki/file[[]1].md to exempt the literal wiki/file[1].md
without matching wiki/file1.md.
Keys normalize backslashes to /; * also matches /.
Copy this file to <repo>/scripts/ai-context.py; the repo root is its parent's parent.
A symlink outside a scripts/ directory (e.g. on PATH) whose own parent's parent
has no wiki/ai-context.json uses its target's parent's parent, unless
AI_CONTEXT_CONFIG is set; only runs that would fail on a missing config change.
For a shared installation, set AI_CONTEXT_ROOT and optionally AI_CONTEXT_CONFIG
(default: <root>/wiki/ai-context.json). Explicit relative overrides resolve from
the invocation cwd independently; relative paths inside the config resolve from ROOT.
Empty or unset overrides use the defaults.
AI_CONTEXT_LOG=<file> appends one JSON line per requested topic (time, root, topic, bytes).
The file's directory must already exist; a relative path resolves from the invocation cwd.
A failed write can leave a partial line that also swallows the next run's first record; readers should skip lines that do not parse.
No dependencies beyond the Python 3.8+ standard library.
"""
import difflib, fnmatch, functools, json, os, re, stat, sys, time, unicodedata
from collections import namedtuple
from urllib.parse import unquote
from html import unescape
from html.entities import html5

VERSION = '0.8.0'  # x-release-please-version


def script_root():
    """The script's parent's parent, or its symlink target's when that is the only way to a config."""
    path = os.path.abspath(__file__)
    root = os.path.dirname(os.path.dirname(path))
    if (os.path.islink(path) and not os.environ.get('AI_CONTEXT_CONFIG')
            and os.path.basename(os.path.dirname(path)).lower() != 'scripts'
            and not os.path.exists(os.path.join(root, 'wiki', 'ai-context.json'))):
        root = os.path.dirname(os.path.dirname(os.path.realpath(path)))
    return root


ROOT = os.path.realpath(os.environ.get('AI_CONTEXT_ROOT') or script_root())
CFG_PATH = os.path.realpath(os.environ.get('AI_CONTEXT_CONFIG') or os.path.join(ROOT, 'wiki', 'ai-context.json'))
HEAD = re.compile(r'^ {0,3}(#{1,6})([ \t].*)?$')
LINK_FENCE = re.compile(r'^ {0,3}(`{3,}|~{3,})')
BLOCK_HTML = re.compile(r'^ {0,3}</?(?:address|article|aside|base|basefont|blockquote|body|caption|center|col|colgroup|dd|details|dialog|dir|div|dl|dt|fieldset|figcaption|figure|footer|form|frame|frameset|h[1-6]|head|header|hr|html|iframe|legend|li|link|main|menu|menuitem|nav|noframes|ol|optgroup|option|p|param|search|section|summary|table|tbody|td|tfoot|th|thead|title|tr|track|ul)(?:\s|/?>|$)', re.I)
THEMATIC = re.compile(r' {0,3}(?:(?:\*[ \t]*){3,}|(?:-[ \t]*){3,}|(?:_[ \t]*){3,})')
LIST_MARKER = re.compile(r'^ {0,3}(?:[-+*]|[0-9]{1,9}[.)])(?:[ \t]+|$)')
CONTAINER_LEAD = re.compile(r'(?:[ \t>]|(?:[-+*]|[0-9]{1,9}[.)])(?=[ \t]|$))*')
BLOCK_HEADING = re.compile(r'^ {0,3}#{1,6}(?:[ \t]|$)')
TITLE = r'(?:"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|\((?:\\.|[^)\\])*\))'
HTML_ATTRIBUTE = r"[A-Za-z_:][A-Za-z0-9_.:-]*(?:[ \t\r\n]*=[ \t\r\n]*(?:[^ \t\r\n\"'=<>`]+|'[^']*'|\"[^\"]*\"))?"
HTML_TAG = re.compile(r'</[A-Za-z][A-Za-z0-9-]*[ \t\r\n]*>|<[A-Za-z][A-Za-z0-9-]*(?:[ \t\r\n]+' + HTML_ATTRIBUTE + r')*[ \t\r\n]*/?>')

PUNCTUATION = '!"#$%&\'()*+,-./:;<=>?@[\\]^_`{|}~'
BACKTICKS = re.compile(r'`+')
BLANK_LINE = re.compile(r'\n[ \t]*\n')
WHITESPACE = re.compile(r'[ \t\r\n]*')
INLINE_END = re.compile(r'(?:\s+' + TITLE + r')?\s*\)')
AUTOLINK = re.compile(r'<(?:[A-Za-z][A-Za-z0-9+.-]{1,31}:[^<>\x00-\x20]*|[A-Za-z0-9.!#$%&\'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+)>')
INLINE_HTML = re.compile(r'<!--(?:(?!-->)[\s\S])*-->|<\?[\s\S]*?\?>|<![A-Z][\s\S]*?>|<!\[CDATA\[[\s\S]*?\]\]>|' + HTML_TAG.pattern)
DEFINITION_START = re.compile(r'^ {0,3}\[((?:\\.|[^\]\\])+)\]:')
DEFINITION_END = re.compile(r'(?:(?=[ \t\n])[ \t]*(?:\n[ \t]*)?' + TITLE + r')?[ \t]*(?:\n|$)')


def load_cfg(path=None, root=None):
    if path is None and not os.path.exists(CFG_PATH):
        sys.exit(f'missing {CFG_PATH}; copy this script to <repo>/scripts/ and create wiki/ai-context.json, or set AI_CONTEXT_ROOT and AI_CONTEXT_CONFIG for a shared installation')
    return json.loads(read_text(CFG_PATH if path is None else path, root,
                                f'config {path}: outside root {root}'))


def read_cfg(path=None, root=None):
    """Load a config; a failure names the file and the reason."""
    where = f'config {CFG_PATH if path is None else path}'
    try:
        return load_cfg(path, root)
    except UnicodeError as error:
        raise ValueError(f'{where}: invalid UTF-8: {error}') from error
    except json.JSONDecodeError as error:
        raise ValueError(f'{where}: invalid JSON: {error}') from error
    except OSError as error:
        raise ValueError(f'{where}: {error}') from error


def inside_root(path, root, allow_root=False):
    """Compare physical path components, including anchors and drive boundaries."""
    try:
        identity = root if isinstance(root, PhysicalPath) else PhysicalPath(root)
        return identity.contains(path, allow_root=allow_root)
    except (OSError, ValueError):
        return False


def alias_key(value):
    return unicodedata.normalize('NFD', value).casefold()


def case_alias_candidate(path, root):
    """Cheap rejection only; filesystem identity must still confirm an alias."""
    path, root = alias_key(path), alias_key(root)
    try:
        return os.path.commonpath([path, root]) == root
    except ValueError:
        return False


class PhysicalPath:
    """A physical root resolved once for a bounded operation, never globally cached."""
    def __init__(self, path):
        self.path = os.path.normcase(os.path.realpath(path))
        self.identity = None

    def contains(self, path, allow_root=False):
        return self.contains_resolved(os.path.normcase(os.path.realpath(path)), allow_root)

    def contains_resolved(self, path, allow_root=False):
        """Compare a path the caller already resolved, so several roots can share one realpath."""
        try:
            if os.path.commonpath([path, self.path]) == self.path:
                return allow_root or path != self.path
        except (OSError, ValueError):
            pass

        # Reject unrelated trees before touching their filesystem metadata.
        # Case folding is only a filter, never proof of physical containment.
        if not case_alias_candidate(path, self.path):
            return False
        if self.identity is None:
            try:
                info = os.stat(self.path)
                self.identity = (info.st_dev, info.st_ino)
            except (OSError, ValueError):
                return False
        current, depth = path, 0
        while True:
            try:
                info = os.stat(current)
                if (info.st_dev, info.st_ino) == self.identity:
                    return allow_root or depth > 0
            except (OSError, ValueError):
                pass
            parent = os.path.dirname(current)
            if parent == current:
                return False
            current, depth = parent, depth + 1


def read_text(path, root=None, outside='outside repo', scope=None):
    if root is not None and not inside_root(path, scope or root):
        raise ValueError(outside)
    with open(path, encoding='utf-8') as document:
        return document.read()


def excluded_path(path, excluded_roots):
    """Whether any excluded PhysicalPath contains path, resolving path only once."""
    if not excluded_roots:
        return False
    try:
        resolved = os.path.normcase(os.path.realpath(path))
        return any(owner.contains_resolved(resolved, allow_root=True) for owner in excluded_roots)
    except (OSError, ValueError):
        return False


def owner_relative(path, owner, preserve_name=False):
    """Return a physical path's identity relative to owner, handling case aliases."""
    path, owner = os.path.abspath(path), os.path.realpath(owner)
    try:
        if os.path.commonpath([path, owner]) == owner:
            return os.path.relpath(path, owner)
    except (OSError, ValueError):
        pass

    parts, current = [], path
    if preserve_name:
        parts.append(os.path.basename(current))
        current = os.path.dirname(current)
    while True:
        try:
            if os.path.samefile(current, owner):
                return os.path.join(*reversed(parts)) if parts else '.'
        except (OSError, ValueError):
            pass
        parent = os.path.dirname(current)
        if parent == current:
            return os.path.relpath(path, owner)
        parts.append(os.path.basename(current))
        current = parent


def inventory_name(path, root):
    """Physical owner-relative identity, never a replacement for a link's base."""
    path = os.path.realpath(os.path.join(root, path.replace('\\', '/')))
    return os.path.normcase(owner_relative(path, root)).replace(os.sep, '/')


def diagnostic(value):
    """Keep a mounted diagnostic on one line without changing ordinary Unicode."""
    return ''.join(f'\\x{ord(c):02x}' if unicodedata.category(c) == 'Cc' else c
                   for c in str(value)).encode('utf-8', 'backslashreplace').decode('utf-8')


def configured_path(value, root, field, allow_root=False):
    if not isinstance(value, str) or not value or '\x00' in value:
        raise ValueError(f'{field}: expected a nonempty path string without NUL')
    if any(unicodedata.category(c) == 'Cs' for c in value):
        raise ValueError(f'{field}: path must not contain surrogates')
    path = os.path.abspath(os.path.join(root, value.replace('\\', '/')))
    if not inside_root(path, root, allow_root=allow_root):
        raise ValueError(f'{field} {value}: outside root {root}')
    return path


Mount = namedtuple('Mount', 'name root config_path error')


class MissingMount(ValueError):
    """Only a safely contained root that stat could not find is optional in list."""


def valid_mount_name(name):
    return (isinstance(name, str) and bool(name) and name not in ('.', '..')
            and not any(c in '/\\' or c.isspace() or unicodedata.category(c) in ('Cc', 'Cs') for c in name))


def mount_entries(cfg, root=None):
    root = ROOT if root is None else root
    declarations = cfg.get('mounts', {})
    if not isinstance(declarations, dict):
        raise ValueError('mounts: expected an object')
    if not declarations:
        return []
    protected = []
    wiki_value = cfg.get('wikiDir', 'wiki')
    for field, value in [('wikiDir', wiki_value),
                         ('historyDir', cfg.get('historyDir', f'{wiki_value}/history'))]:
        try:
            path = os.path.realpath(configured_path(value, root, field, allow_root=True))
            protected.append((field, path, value))
        except (OSError, ValueError):
            pass  # The outer check reports an invalid inventory path separately.
    for field, value in [('config', CFG_PATH),
                         ('rootInstructions', cfg.get('rootInstructions', 'AGENTS.md'))]:
        try:
            path = value if field == 'config' else configured_path(value, root, field)
            protected.append((field, os.path.realpath(path), value))
        except (OSError, TypeError, ValueError):
            # The outer check reports an invalid protected path separately.
            continue
    entries = []
    for name, declaration in declarations.items():
        mounted_root = config_path = error = None
        # Resolve a safe root even if another declaration field is invalid:
        # ownership of that subtree must not depend on a readable config.
        try:
            if isinstance(declaration, dict) and 'root' in declaration:
                mounted_root = os.path.realpath(configured_path(declaration['root'], root, 'root'))
            if not valid_mount_name(name):
                raise ValueError('name: expected a nonempty single segment without whitespace, controls or surrogates')
            if not isinstance(declaration, dict):
                raise ValueError('declaration: expected an object')
            if 'root' not in declaration:
                raise ValueError('root: required path')
            unknown = set(declaration) - {'root', 'config'}
            if unknown:
                raise ValueError(f'declaration: unknown field {sorted(unknown)[0]}')
            config_path = configured_path(declaration.get('config', 'wiki/ai-context.json'),
                                          mounted_root, 'config')
            if any(topic.startswith(name + '/') for topic in cfg['topics']):
                raise ValueError(f'namespace collision: local topic reserves {name}/')
            root_identity = PhysicalPath(mounted_root)
            for field, path, display in protected:
                if root_identity.contains(path, allow_root=True):
                    raise ValueError(f'root {declaration["root"]}: contains outer {field} {display}')
        except (OSError, ValueError) as failure:
            error = str(failure)
        entries.append(Mount(name, mounted_root, config_path, error))
    errors = [entry.error for entry in entries]
    identities = [PhysicalPath(entry.root) if entry.root is not None else None for entry in entries]
    for index, entry in enumerate(entries):
        if identities[index] is None:
            continue
        for other_index in range(index):
            other = entries[other_index]
            if identities[other_index] is None:
                continue
            entry_in_other = identities[other_index].contains(entry.root, allow_root=True)
            other_in_entry = identities[index].contains(other.root, allow_root=True)
            if entry_in_other == other_in_entry:
                continue  # The same physical root may have multiple names.
            for current_index, other_mount in ((index, other), (other_index, entry)):
                message = (f'root {declarations[entries[current_index].name]["root"]}: strict '
                           f'ancestor/descendant overlap with mount {other_mount.name} '
                           f'({declarations[other_mount.name]["root"]})')
                errors[current_index] = (errors[current_index] + '; ' + message
                                         if errors[current_index] else message)
    return [entry._replace(error=errors[index]) for index, entry in enumerate(entries)]


KNOWN_KEYS = {
    'config': {'budgets', 'compactPathLinks', 'historyDir', 'indexed', 'mounts', 'okfReservedPages',
               'rootInstructions', 'routerFile', 'skipDirs', 'stripFrontmatter', 'topics', 'unrouted',
               'warnings', 'wikiDir'},
    'budgets': {'rootInstructionsMaxBytes', 'defaultTopicMaxBytes'},
    'warnings': {'sourceMaxAgeDays', 'backtickedPaths', 'repeatedLines', 'shadowedInstructions',
                 'importedFiles', 'unknownKeys', 'routerTopics'},
    'topic': {'description', 'maxBytes', 'sources'},
    'source': {'path', 'heading', 'frontmatter', 'stripFrontmatter'},
}


def unknown_keys(cfg):
    """Yield (location, similar known key or None) for each key this router ignores."""
    objects = [('', cfg, 'config'), ('budgets.', cfg.get('budgets', {}), 'budgets'),
               ('warnings.', cfg.get('warnings', {}), 'warnings')]
    for name, topic in cfg['topics'].items():
        objects.append((f'topics.{name}.', topic, 'topic'))
        objects += [(f'topics.{name}.sources[{index}].', source, 'source')
                    for index, source in enumerate(topic['sources'])]
    for where, value, kind in objects:
        for key in value:
            if key not in KNOWN_KEYS[kind]:
                yield where + key, next(iter(difflib.get_close_matches(key, sorted(KNOWN_KEYS[kind]), 1)), None)


def validate_defaults(cfg):
    warnings = cfg.get('warnings', {})
    if not isinstance(warnings, dict):
        raise ValueError('warnings: expected an object')
    if 'sourceMaxAgeDays' in warnings:
        days = warnings['sourceMaxAgeDays']
        if isinstance(days, bool) or not isinstance(days, (int, float)) or not days >= 0:
            raise ValueError('warnings.sourceMaxAgeDays: expected a nonnegative number')
    for field in sorted(KNOWN_KEYS['warnings'] - {'sourceMaxAgeDays'}):
        if not isinstance(warnings.get(field, False), bool):
            raise ValueError(f'warnings.{field}: expected a boolean')
    for field in ('stripFrontmatter', 'compactPathLinks', 'okfReservedPages'):
        if not isinstance(cfg.get(field, False), bool):
            raise ValueError(f'{field}: expected a boolean')


def validate_topic_shape(cfg, name):
    """Reject only topic shapes that cannot render."""
    topic, field = cfg['topics'][name], f'config {CFG_PATH}: topics.{name}'
    if not isinstance(topic, dict):
        raise ValueError(f'{field}: expected an object')
    if not isinstance(topic.get('sources'), list):
        raise ValueError(f'{field}.sources: expected a list')
    for source in topic['sources']:
        if not isinstance(source, dict):
            raise ValueError(f'{field}.sources: expected source objects')
        if not isinstance(source.get('path'), str):
            raise ValueError(f'{field}.sources.path: expected a string')


def validate_outer_shape(cfg, check=False):
    """Reject only outer shapes that would crash; validate_mounted_cfg is stricter.

    list and topic loads do not read the check-only fields, so they keep working with them.
    """
    where = f'config {CFG_PATH}: '
    if not isinstance(cfg, dict):
        raise ValueError(where + 'expected an object')
    if not isinstance(cfg.get('topics'), dict):
        raise ValueError(where + 'topics: expected an object')
    if not check:
        return
    for field in ('budgets', 'unrouted'):
        if not isinstance(cfg.get(field, {}), dict):
            raise ValueError(f'{where}{field}: expected an object')
    for field in ('rootInstructions', 'wikiDir', 'historyDir', 'routerFile'):
        if not isinstance(cfg.get(field, ''), str):
            raise ValueError(f'{where}{field}: expected a string')
    budgets = cfg.get('budgets', {})
    caps = [('budgets.' + field, budgets.get(field, 0))
            for field in ('rootInstructionsMaxBytes', 'defaultTopicMaxBytes')]
    for name, topic in cfg['topics'].items():
        validate_topic_shape(cfg, name)
        caps.append((f'topics.{name}.maxBytes', topic.get('maxBytes', 0)))
    for field, value in caps:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f'{where}{field}: expected a number')


def validate_mounted_cfg(cfg, root):
    """Validate only shapes used by this router; leave legacy outer configs alone."""
    if not isinstance(cfg, dict):
        raise ValueError('config: expected an object')
    topics = cfg.get('topics')
    if not isinstance(topics, dict):
        raise ValueError('topics: expected an object')
    mounts = cfg.get('mounts', {})
    if not isinstance(mounts, dict):
        raise ValueError('mounts: expected an object')
    if mounts:
        raise ValueError('nested mounts are not supported')
    budgets = cfg.get('budgets', {})
    if not isinstance(budgets, dict):
        raise ValueError('budgets: expected an object')
    def cap(value, field):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f'{field}: expected a nonnegative integer')
    for field in ('rootInstructionsMaxBytes', 'defaultTopicMaxBytes'):
        if field in budgets:
            cap(budgets[field], 'budgets.' + field)
    for field in ('rootInstructions', 'wikiDir', 'historyDir', 'routerFile'):
        if field in cfg:
            configured_path(cfg[field], root, field, allow_root=field in ('wikiDir', 'historyDir'))
    for field in ('indexed', 'skipDirs'):
        if field in cfg and (not isinstance(cfg[field], list)
                             or any(not isinstance(item, str) for item in cfg[field])):
            raise ValueError(f'{field}: expected a list of strings')
    if not isinstance(cfg.get('unrouted', {}), dict):
        raise ValueError('unrouted: expected an object')
    for name, topic in topics.items():
        field = f'topics.{name}'
        if (not isinstance(name, str) or not name
                or any(unicodedata.category(c) == 'Cs' for c in name)):
            raise ValueError('topics: expected nonempty topic names without surrogates')
        if not isinstance(topic, dict):
            raise ValueError(f'{field}: expected an object')
        description = topic.get('description')
        if 'description' in topic and (not isinstance(description, str)
                or any(unicodedata.category(c) == 'Cs' for c in description)):
            raise ValueError(f'{field}.description: expected a string without surrogates')
        if 'maxBytes' in topic:
            cap(topic['maxBytes'], field + '.maxBytes')
        sources = topic.get('sources')
        if not isinstance(sources, list):
            raise ValueError(f'{field}.sources: expected a list')
        for source in sources:
            if not isinstance(source, dict):
                raise ValueError(f'{field}.sources: expected source objects')
            configured_path(source.get('path'), root, field + '.sources.path')
            if 'heading' in source and not isinstance(source['heading'], str):
                raise ValueError(f'{field}.sources.heading: expected a string')
            if 'frontmatter' in source and not isinstance(source['frontmatter'], bool):
                raise ValueError(f'{field}.sources.frontmatter: expected a boolean')
            if 'stripFrontmatter' in source and not isinstance(source['stripFrontmatter'], bool):
                raise ValueError(f'{field}.sources.stripFrontmatter: expected a boolean')
    validate_defaults(cfg)


def load_mount(entry):
    if entry.error:
        raise ValueError(entry.error)
    try:
        info = os.stat(entry.root)
    except FileNotFoundError:
        raise MissingMount(f'missing root {entry.root}')
    except OSError as error:
        raise ValueError(f'root {entry.root}: {error}') from error
    if not stat.S_ISDIR(info.st_mode):
        raise ValueError(f'root {entry.root}: expected a directory')
    try:
        path = configured_path(entry.config_path, entry.root, 'config')
        if not stat.S_ISREG(os.stat(path).st_mode):
            raise ValueError(f'config {path}: expected a regular file')
        cfg = read_cfg(path, root=entry.root)
    except OSError as error:
        raise ValueError(f'config {entry.config_path}: {error}') from error
    validate_mounted_cfg(cfg, entry.root)
    return cfg


def frontmatter_end(lines):
    """Return the end of a closed leading frontmatter envelope, without parsing YAML."""
    if not lines or lines[0].lstrip('\ufeff').rstrip(' \t\r') != '---':
        return 0
    for i in range(1, len(lines)):
        if lines[i].rstrip(' \t\r') in ('---', '...'):
            return i + 1
    # A leading thematic break without a closing delimiter is ordinary Markdown.
    return 0


def page_description(lines):
    """Read a supported single-line YAML string from a closed envelope."""
    end = frontmatter_end(lines)
    for index in range(1, end - 1):
        match = re.match(r'^description:[ \t]+(.*)$', lines[index])
        if not match:
            continue
        for following in lines[index + 1:end - 1]:
            if not following.strip() or following.lstrip().startswith('#'):
                continue
            if following.startswith((' ', '\t')):
                return ''
            break
        value = match.group(1).strip(' \t\r')
        if value.startswith(('"', "'")):
            if value[0] == '"':
                try:
                    result, end_value = json.JSONDecoder().raw_decode(value)
                except ValueError:
                    return ''
            else:
                quoted = re.match(r"'((?:[^']|'')*)'", value)
                if not quoted:
                    return ''
                result, end_value = quoted.group(1).replace("''", "'"), quoted.end()
            if not re.fullmatch(r'(?:[ \t]+(?:#.*)?)?', value[end_value:]):
                return ''
        else:
            result = re.split(r'[ \t]+#', value, maxsplit=1)[0].strip(' \t')
            if (not result or result[0] in '[]{},#&*!|>%@`'
                    or re.match(r'^[-?:](?:[ \t]|$)', result)
                    or re.search(r':(?:[ \t]|$)', result)
                    or result.lower() in ('~', 'null')):
                return ''
        if any(unicodedata.category(c) in ('Cc', 'Cs', 'Zl', 'Zp') and c != '\t' for c in result):
            return ''
        return result
    return ''


def topic_description(topic, root):
    try:
        if 'description' in topic:
            return topic['description']
        return page_description(source_lines(topic['sources'][0], root, PhysicalPath(root)))
    except (OSError, ValueError, TypeError, LookupError, AttributeError):
        return ''


def without_initial_bom(index, line):
    """Ignore one leading BOM for block recognition only."""
    return line[1:] if index == 0 and line.startswith('\ufeff') else line


def closes_fence(line, mark, fence):
    return mark is not None and mark[1].startswith(fence) and not line[mark.end():].strip(' \t')


def headings(lines, frontmatter=False):
    """Yield active top-level # headings at their original line indexes."""
    return iter(page_headings('\n'.join(lines), frontmatter))


@functools.lru_cache(maxsize=16)
def page_headings(text, frontmatter):
    """Scan one text once, however many topics select its sections."""
    lines = text.split('\n')
    start = frontmatter_end(lines) if frontmatter else 0
    found = []
    # Blank the envelope instead of slicing it off, so line indexes stay put.
    markdown_text([''] * start + lines[start:], found)
    return tuple(found)


def display_path(src, root):
    name = src['path'].replace('\\', '/')
    path = os.path.join(root, name)
    # Keep local aliases, but relpath would collapse .. before following symlinks.
    if '..' in name.split('/') or not path.startswith(os.path.join(root, '')):
        path = os.path.realpath(path)
    return path


def source_path(src, root, scope):
    """Resolve the source before normalizing any parent steps across symlinks."""
    path = os.path.realpath(os.path.join(root, src['path'].replace('\\', '/')))
    if not inside_root(path, scope):
        raise ValueError(f'{src["path"]}: outside repo')
    if not stat.S_ISREG(os.stat(path).st_mode):
        raise ValueError(f'{src["path"]}: expected a regular file')
    return path


def source_lines(src, root, scope):
    """Read a source within its owning root without transforming its contents."""
    path = source_path(src, root, scope)
    return read_text(path, root, f'{src["path"]}: outside repo', scope=scope).split('\n')


def section_lines(src, root=None, scope=None, strip_default=False):
    """Return the zero-based start and selected lines."""
    return select_section(src, root, scope, strip_default)[:2]


def select_section(src, root=None, scope=None, strip_default=False):
    """Return the zero-based start, the selected lines and the page's headings, None for a whole page. A source's stripFrontmatter (else the config default) drops
    a closed leading frontmatter envelope from the output and from heading discovery."""
    root = ROOT if root is None else root
    scope = scope or PhysicalPath(root)
    frontmatter = src.get('frontmatter', False)
    if not isinstance(frontmatter, bool):
        raise ValueError(f'{src["path"]}: frontmatter: expected a boolean')
    strip = src.get('stripFrontmatter', strip_default)
    if not isinstance(strip, bool):
        where = f'{src["path"]}: ' if 'stripFrontmatter' in src else ''
        raise ValueError(f'{where}stripFrontmatter: expected a boolean')
    frontmatter = frontmatter or strip
    lines = source_lines(src, root, scope)
    if 'heading' not in src:
        start = frontmatter_end(lines) if strip else 0
        return start, lines[start:], None
    hs = list(headings(lines, frontmatter=frontmatter))
    hits = [(i, lv) for i, lv, t in hs if t == src['heading']]
    if len(hits) != 1:  # fail closed: a renamed or duplicated heading must not load the wrong text
        raise ValueError(f'{src["path"]}: heading {src["heading"]!r} found {len(hits)}x')
    start, level = hits[0]
    end = next((i for i, lv, _ in hs if i > start and lv <= level), len(lines))
    return start, lines[start:end], hs


def section(src, root=None, scope=None, strip_default=False):
    """Return one source as stripped text."""
    _, lines = section_lines(src, root, scope, strip_default)
    return '\n'.join(lines).strip()


def link_page_path(path):
    """Shorten each parent step only where it preserves the configured directory."""
    if os.name == 'posix' and '..' in path.split('/'):
        base = '/'
        for part in path.split('/'):
            if part == '..':
                base = parent_path(base)
            elif part and part != '.':
                base = os.path.join(base, part)
        return base
    return os.path.abspath(path)


def parent_path(path):
    parent = os.path.dirname(path)
    physical = os.path.realpath(os.path.join(path, '..'))
    return parent if physical == os.path.realpath(parent) else physical


def link_target(base, dest):
    """Ascend lexically from the page, following aliases introduced by the link."""
    if os.altsep:
        dest = dest.replace(os.altsep, os.sep)
    if os.path.basename(dest) in ('', '.', '..') or os.path.isabs(dest):
        return None
    depth = 0
    for part in dest.split(os.sep):
        if part == '..':
            if depth:
                if not os.path.isdir(base):
                    return None
                base = parent_path(base)
                depth -= 1
            else:
                base = os.path.dirname(base)
        elif part and part != '.':
            base = os.path.join(base, part)
            depth += 1
    return base


# A plain relative path: no spaces, escapes, entities, percent-encoding or code
# markers, so the text is the path it names.
PATH_LINK = re.compile(r'\[([A-Za-z0-9._~/+-]+)\]\(([A-Za-z0-9._~/+-]+)\)')


# Links resolve from the configured source path, not a symlink's target, as link_problems does.
def compact_path_links(body, source, root=None, display_root=None):
    """Print parser-recognized plain path links as their root-relative paths."""
    owner = ROOT if root is None else root
    page = link_page_path(os.path.join(owner, source.replace('\\', '/')))
    lines = body.split('\n')
    # Map spans back to the original text, including the BOM and container tabs.
    offsets, offset = [], 0
    for i, line in enumerate(lines):
        offset += len(line) - len(markdown_line(i, line))
        offsets.append(offset)
    pieces, last = [], 0
    for number, _, start, end in link_destinations(lines, spans=True):
        start, end = start + offsets[number - 1], end + offsets[number - 1]
        match = PATH_LINK.fullmatch(body[start:end])
        if not match:
            continue
        path, dest = match.groups()
        target = link_target(os.path.dirname(page), dest)
        label = link_target(owner, path)
        if not target or not label:
            continue
        path = owner_relative(target, owner)
        if path != owner_relative(label, owner):
            continue
        path = path.replace(os.sep, '/')
        if display_root is not None:
            path = os.path.relpath(os.path.join(owner, path), display_root).replace(os.sep, '/')
        if '`' in path:
            continue  # A mount directory name with a backtick cannot print as a plain code span.
        pieces.append(body[last:start])
        if ''.join(pieces[-2:]).endswith('`'):
            pieces.append('<!-- -->')  # Keep adjacent code delimiters distinct.
        pieces.append(f'`{path}`' + '<!-- -->' * (body[end:end + 1] == '`'))
        last = end
    pieces.append(body[last:])
    return ''.join(pieces)


def render(cfg, name, root=None, display_root=None, scope=None, seen=None, sources=None, sections=None):
    """Render one topic. With seen, omit exact sources an earlier topic already printed."""
    out, current = [], set()
    for s in cfg['topics'][name]['sources']:
        where = s['path']
        if display_root is not None:
            path = display_path(s, ROOT if root is None else root)
            where = owner_relative(path, display_root).replace(os.sep, '/')
        # Validate even omitted sources. Use the same read for text and original line numbers.
        start, lines = section_lines(s, root, scope, cfg.get('stripFrontmatter', False))
        body = '\n'.join(lines).strip()
        # Same owner root and identical source entry only: overlapping sections,
        # other path spellings and repeats inside one topic are kept.
        key = (ROOT if root is None else root, json.dumps(s, sort_keys=True))
        current.add(key)
        omitted = seen is not None and key in seen
        if sources is not None:
            first = next((i for i, line in enumerate(lines, start + 1) if line.strip()), None)
            source = {'path': where, 'startLine': first, 'endLine': first + body.count('\n') if body else None,
                      'omitted': omitted}
            if 'heading' in s:
                source['heading'] = s['heading']
            sources.append(source)
        if cfg.get('compactPathLinks', False):
            body = compact_path_links(body, s['path'], root=root, display_root=display_root)
        if sections is not None:
            sections.append(body)
        if not omitted:
            where += f' § {s["heading"]}' if 'heading' in s else ''
            out.append(f'<!-- {where} -->\n{body}')
    if seen is not None:
        seen.update(current)
    return '\n\n'.join(out)


def indexed_prefixes(indexed):
    """The literal text each indexed pattern starts with; every match starts with it."""
    return [os.path.normcase(re.split(r'[*?\[]', p, maxsplit=1)[0]) for p in indexed]


def may_hold_indexed(rel_dir, prefixes):
    """Whether a file below repo-relative rel_dir could match an indexed pattern."""
    path = os.path.normcase(rel_dir + '/')
    return any(path.startswith(p) or p.startswith(path) for p in prefixes)


def skip_patterns(cfg):
    """Configured skipDirs as forward-slash patterns, or None when the value is invalid."""
    value = cfg.get('skipDirs', [])
    if not isinstance(value, list) or any(not isinstance(p, str) for p in value):
        return None
    return [p.replace('\\', '/').rstrip('/') for p in value]


def plain_path(path):
    """A configured path without backslashes, "./" or a trailing slash."""
    path = link_page_path(os.path.join(ROOT, path.replace('\\', '/')))
    # External paths cannot match the walk and may be on a different drive.
    if case_alias_candidate(path, ROOT):
        path = owner_relative(path, ROOT)
    return path.replace(os.sep, '/')


def wiki_path(rel, wiki, traversing=False, root=None):
    """Wiki membership, optionally including ancestors needed for traversal."""
    if root is not None:
        rel = os.path.normcase(rel).replace(os.sep, '/')
        wiki = inventory_name(wiki, root)
    return ((root is not None and wiki == '.') or rel == wiki or rel.startswith(wiki + '/')
            or (traversing and wiki.startswith(rel + '/')))


def skipped_dir(rel, patterns, wiki, traversing=False, root=None):
    """Whether a directory is skipped; traversal may retain the path to the wiki."""
    if wiki_path(rel, wiki, traversing=traversing, root=root):
        return False
    parts = rel.split('/')
    return any(path == p or fnmatch.fnmatchcase(path, p)
               for path in ('/'.join(parts[:i]) for i in range(1, len(parts) + 1)) for p in patterns)


def child_dir(base, name):
    """The repo-relative path of directory name under walk directory base."""
    return name if base == '.' else f'{base}/{name}'


def entry_name(path, owner):
    # Resolve parent aliases but retain the native file's own name.
    path = os.path.join(os.path.realpath(os.path.dirname(path)), os.path.basename(path))
    return owner_relative(path, owner, preserve_name=True).replace(os.sep, '/')


def inventory_exemptions(paths, owner):
    exemptions = {inventory_name(path, owner) for path in paths}
    for path in paths:
        name = entry_name(os.path.join(owner, path.replace('\\', '/')), owner)
        exemptions.add(os.path.normcase(name).replace(os.sep, '/'))
    return exemptions


def history_indexed(path, rel, files, wiki, router_text, links, cfg, root=None):
    candidates = links.get(alias_key(rel), ())
    if rel in candidates:
        return True
    # A case alias can name the same entry, but separate leaf names still need their own links.
    owner = ROOT if root is None else root
    for target in candidates:
        leaf = os.path.basename(target)
        if leaf != os.path.basename(rel) and leaf in files:
            continue
        other = os.path.join(owner, target)
        if same_file(path, other) and same_file(os.path.dirname(path), os.path.dirname(other)):
            return True
    references = [os.path.relpath(rel, wiki).replace(os.sep, '/'), rel]
    if root is not None:
        configured_wiki = cfg.get('wikiDir', 'wiki')
        configured_history = cfg.get('historyDir', f'{configured_wiki}/history')
        lexical_wiki, lexical_history = (os.path.abspath(os.path.join(root, name.replace('\\', '/')))
                                         for name in (configured_wiki, configured_history))
        lexical = os.path.join(lexical_history, owner_relative(path, lexical_history))
        relative = owner_relative(lexical, root)
        references += [os.path.relpath(relative, owner_relative(lexical_wiki, root)).replace(os.sep, '/'),
                       relative.replace(os.sep, '/')]
    return any(named_path(router_text, reference) for reference in references)


class Problem(str):
    def __new__(cls, message, file=None, line=None, kind=None):
        result = super().__new__(cls, message)
        result.file, result.line, result.kind = file, line, kind
        return result


def reference_prose(text, destinations):
    """Keep prose and labels separate from whole destinations in one document."""
    if '[' not in text:
        return text
    lines, ranges = text.split('\n'), []
    for _, raw in link_destinations(lines, ranges=ranges):
        path = re.split(r'[?#]', raw, maxsplit=1)[0]
        destinations.add(re.sub(r'^(?:\.{1,2}/)+', '', path))
    if not ranges:
        return text
    text = '\n'.join(lines)
    pieces, last = [], 0
    for start, end in sorted(ranges):
        pieces.append(text[last:start])
        last = end
    pieces.append(text[last:])
    return '\n'.join(pieces)


def path_boundary(char, punctuation, categories):
    return (char.isspace() or char in punctuation or
            (not char.isascii() and unicodedata.category(char) in categories))


def named_path(text, path):
    start = text.find(path)
    while start >= 0:
        left, right = start, start + len(path)
        while text.endswith(('../', './'), 0, left):
            left -= 3 if text.endswith('../', 0, left) else 2
        for marker in ('__', '_', ''):
            if not text.endswith(marker, 0, left) or not text.startswith(marker, right):
                continue
            before = text[left - len(marker) - 1] if left > len(marker) else ' '
            end = right + len(marker)
            end += text.startswith('.', end)
            after = text[end:end + 1]
            if (path_boundary(before, "'\"`[({<|*", ('Ps', 'Pi', 'Po')) and
                    path_boundary(after, "'\"`])}>|*,:;!?#", ('Pe', 'Pf', 'Po'))):
                return True
        start = text.find(path, start + 1)
    return False


def orphans(cfg, reference_text='', root=None, excluded_roots=(), scope=None, router_links=None):
    """Docs that exist on disk but that no agent can reach through the router."""
    owner = ROOT if root is None else root
    scope = scope or PhysicalPath(owner)
    excluded_roots = tuple(path if isinstance(path, PhysicalPath) else PhysicalPath(path)
                           for path in excluded_roots)
    indexed = cfg.get('indexed', [])
    if not isinstance(indexed, list) or any(not isinstance(p, str) for p in indexed):
        return [Problem('indexed: expected a list of strings', kind='config')]
    skip_dirs = skip_patterns(cfg)
    if skip_dirs is None:
        return [Problem('skipDirs: expected a list of strings', kind='config')]
    wiki = cfg.get('wikiDir', 'wiki')
    okf = cfg.get('okfReservedPages', False)
    history = cfg.get('historyDir', f'{wiki}/history')
    router = cfg.get('routerFile', f'{wiki}/README.md')
    root_file = cfg.get('rootInstructions', 'AGENTS.md')
    routed = {s['path'].replace('\\', '/') for t in cfg['topics'].values() for s in t['sources']}
    if root is not None:
        try:
            for field, value in [('wikiDir', wiki), ('historyDir', history)]:
                configured_path(value, owner, field, allow_root=True)
        except ValueError as error:
            return [Problem(str(error), kind='config')]
        exemptions = inventory_exemptions((root_file, router), owner)
        routed = {inventory_name(path, owner) for path in routed}
        wiki, history, root_file = (inventory_name(path, owner) for path in (wiki, history, root_file))
    allowed = {p.replace('\\', '/'): reason for p, reason in cfg.get('unrouted', {}).items()}
    try:
        router_text = section({'path': router}, root=root, scope=scope)
    except (ValueError, OSError):
        router_text = ''  # link_problems reports the invalid or unreadable router.
    router_links = router_links or {}
    destinations = set()
    router_text = reference_prose(router_text, destinations)
    if indexed:
        documents = [reference_text] if isinstance(reference_text, str) else reference_text
        reference_text = '\n'.join([router_text] + [reference_prose(doc, destinations) for doc in documents])
    if root is not None:
        router = inventory_name(router, owner)
    else:
        # Compare spellings such as "wiki/" and "./wiki" as the paths os.walk reports.
        wiki, history, router, root_file = map(plain_path, (wiki, history, router, root_file))
        routed = {plain_path(path) for path in routed}
    bad = []
    skip = {'.git', 'node_modules', 'dist', 'build', 'vendor', '.venv', 'target'}
    prefixes = indexed_prefixes(indexed)
    def walk_error(error):
        rel = os.path.relpath(error.filename or owner, owner).replace(os.sep, '/')
        bad.append(Problem(f'{rel}: cannot scan directory: {error}', rel))
    for d, dirs, files in os.walk(owner, onerror=walk_error if root is not None else None):
        base = os.path.relpath(d, owner).replace(os.sep, '/')
        dirs[:] = [x for x in dirs if x != '.git' and
                   not excluded_path(os.path.join(d, x), excluded_roots) and
                   (root is None or inside_root(os.path.join(d, x), scope, allow_root=True)) and
                   ((root is not None and wiki_path(child_dir(base, x), wiki, traversing=True, root=root)) or
                    (x not in skip and not x.startswith('.')) or
                    may_hold_indexed(child_dir(base, x), prefixes)) and
                   not skipped_dir(child_dir(base, x), skip_dirs, wiki, traversing=True, root=root)]
        if base != '.' and skipped_dir(base, skip_dirs, wiki, root=root):
            continue
        for f in files:
            path = os.path.join(d, f)
            if excluded_path(path, excluded_roots):
                continue
            rel = os.path.relpath(path, owner).replace(os.sep, '/')
            if not f.endswith('.md'):
                continue
            identity = rel if root is None else inventory_name(path, owner)
            scanned = rel if root is None else os.path.normcase(rel).replace(os.sep, '/')
            reasons = [reason for pattern, reason in allowed.items()
                       if rel == pattern or fnmatch.fnmatchcase(rel, pattern)]
            if (any(fnmatch.fnmatch(rel, pattern) for pattern in indexed)
                    and identity not in routed
                    and rel not in destinations and not named_path(reference_text, rel)
                    and not any(isinstance(reason, str) and reason.strip() for reason in reasons)):
                bad.append(Problem(f'{rel}: indexed page not named (name it in a topic page, route it, or list it under "unrouted" with a reason)', rel))
            if (reasons or (not (root is not None and wiki_path(scanned, wiki, root=root))
                            and any(x in skip or x.startswith('.') for x in rel.split('/')[:-1]))):
                continue
            # Membership and exemptions follow the scanned path, not its target.
            if root is not None and scanned in exemptions:
                continue
            if okf and f in ('index.md', 'log.md') and wiki_path(scanned, wiki, root=root):
                continue
            if scanned.startswith(history + '/') or (root is not None and history == '.'):
                if not history_indexed(path, rel, files, wiki, router_text, router_links, cfg, root=root):
                    bad.append(Problem(f'{rel}: history file not indexed in {router}', rel))
            elif scanned.startswith(wiki + '/') or (root is not None and wiki == '.'):
                if (scanned != router and identity not in routed
                        and (root is None or scanned != root_file)):
                    bad.append(Problem(f'{rel}: wiki page no topic loads (map it, or list it under "unrouted" with a reason)', rel))
            elif f == 'AGENTS.md' and scanned != root_file and identity not in routed:
                bad.append(Problem(f'{rel}: scoped instructions no topic loads', rel))
    return bad


MARKDOWN_ESCAPE = re.compile(r'\\([' + re.escape(PUNCTUATION) + r'])|&(?:\#(?:[xX][0-9A-Fa-f]{1,6}|[0-9]{1,7})|[A-Za-z][A-Za-z0-9]{1,31});')


def decode_markdown_token(match):
    """Decode a Markdown escape or a complete, recognized character reference."""
    token = match.group()
    if match.group(1):
        return match.group(1)
    return unescape(token) if token.startswith('&#') or token[1:] in html5 else token


def markdown_unescape(value):
    return MARKDOWN_ESCAPE.sub(decode_markdown_token, value)


def destination(text, start, end=None):
    """Read an angle-wrapped or balanced bare Markdown destination."""
    end = len(text) if end is None else end
    start = WHITESPACE.match(text, start, end).end()
    angle = text[start:start + 1] == '<'
    pos, depth = start + angle, 0
    begin = pos
    while pos < end:
        char = text[pos]
        if char == '\\' and pos + 1 < end and text[pos + 1] in PUNCTUATION:
            pos += 2
            continue
        if angle:
            if char == '>':
                return text[begin:pos], pos + 1, begin
            if char in '<\n':
                break
        else:
            if char.isspace() or (char == ')' and depth == 0):
                return (text[begin:pos], pos, begin) if depth == 0 else None
            if char == '(':
                depth += 1
            elif char == ')':
                depth -= 1
        pos += 1
    if not angle and depth == 0:
        return text[begin:pos], pos, begin
    return None


def reference_definition(text):
    """Read one complete definition and its exact consumed line count."""
    match = DEFINITION_START.match(text)
    found = destination(text, match.end()) if match and valid_label(match[1]) else None
    # Only <> may be empty; a definition needs a bare destination.
    if not found or (not found[0] and not text[:found[1]].endswith('>')) or BLANK_LINE.search(text, 0, found[1]):
        return None
    tail = DEFINITION_END.match(text, found[1], len(text))
    if tail:
        end = tail.end()
        count = text.count('\n', 0, end) + (text[end - 1:end] != '\n')
        # Container prefixes were removed. Locate the destination from its line end.
        row = text.count('\n', 0, found[2])
        return match[1], found[0], count, row, len(text[found[2]:].partition('\n')[0])
    return None


def indent_prefix(text, minimum=None, start=0):
    """Return consumed characters and indentation columns without expanding text."""
    pos, column = 0, start
    while pos < len(text) and text[pos] in ' \t' and (minimum is None or column - start < minimum):
        column += 1 if text[pos] == ' ' else 4 - column % 4
        pos += 1
    return pos, column - start


def list_padding(content, marker, base=0):
    """Return marker prefix, list indentation, and any partially consumed tab."""
    start = re.match(r'^ {0,3}(?:[-+*]|[0-9]{1,9}[.)])', content).end()
    padding, columns = indent_prefix(content[start:marker.end()], start=base + start)
    if columns <= 4:
        return marker.end(), base + start + max(columns, 1), base + start + columns, 0
    first_columns = indent_prefix(content[start:start + 1], start=base + start)[1]
    return start + 1, base + start + 1, base + start + first_columns, first_columns - 1


def list_interrupts(content, marker):
    """A new list interrupts a paragraph only with content and start number 1."""
    if not content[marker.end():].strip():
        return False
    ordered = re.match(r'([0-9]{1,9})[.)]', content.lstrip())
    return not ordered or ordered[1].lstrip('0') == '1'


def title_continuations(lines):
    """A title continuation cannot consume a line starting a new block."""
    for line in lines:
        fence = LINK_FENCE.match(line)
        if (BLOCK_HEADING.match(line) or THEMATIC.fullmatch(line) or LIST_MARKER.match(line)
                or re.fullmatch(r' {0,3}(?:=+|-+)[ \t]*', line)
                or (fence and (fence[1][0] == '~' or '`' not in line[fence.end():]))
                or BLOCK_HTML.match(line)
                or re.match(r'^ {0,3}<(?:pre|script|style|textarea)(?:\s|>|$)', line, re.I)
                or re.match(r'^ {0,3}(?:<!--|<\?|<![A-Z]|<!\[CDATA\[)', line)):
            return
        yield line


def title_closed(line, closing):
    """Match a trailing title delimiter preceded by an even backslash run."""
    line = line.rstrip(' \t')
    if not line.endswith(closing):
        return False
    prefix = line[:-1]
    return (len(prefix) - len(prefix.rstrip('\\'))) % 2 == 0


def definition_candidate(lines, index, content, depth, list_indent):
    """Collect only a possible definition and its optional continuation title."""
    candidate = [content]
    def following():
        for following_index in range(index + 1, len(lines)):
            line = container_prefix(lines[following_index], list_indent)[0]
            quote = re.match(r'^(?: {0,3}>[ \t]?)+', line)
            end = quote.end() if quote else 0
            text = line[end:]
            if line[:end].count('>') != depth or not text.strip():
                return
            characters, columns = indent_prefix(text, list_indent)
            if columns < list_indent:
                return
            yield text[characters:]
    rest = iter(following())
    text = content
    # A label may span lines, but CommonMark limits it to 999 characters.
    while not DEFINITION_START.match(text) and len(text) <= 1002:
        if not text.lstrip().startswith('[') or ']' in re.sub(r'\\.', '', text):
            return None
        next_line = next(rest, None)
        if next_line is None:
            return None
        candidate.append(next_line)
        text = '\n'.join(candidate)
    match = DEFINITION_START.match(text)
    if not match or not valid_label(match[1]):
        return None
    if not text[match.end():].strip():
        next_line = next(rest, None)
        if next_line is not None:
            candidate.append(next_line)
            text = '\n'.join(candidate)
    definition = reference_definition(text)
    if not definition:
        found = destination(text, match.end())
        tail = text[found[1]:].lstrip() if found else ''
        if not tail.startswith(('"', "'", '(')):
            return None
        closing = ')' if tail[0] == '(' else tail[0]
        for next_line in title_continuations(rest):
            candidate.append(next_line)
            if title_closed(next_line, closing):
                break
        return reference_definition('\n'.join(candidate))
    # A title can start on the following line and span more than one line.
    title_rest = iter(title_continuations(rest))
    next_line = next(title_rest, None)
    if next_line is not None and next_line.lstrip().startswith(('"', "'", '(')):
        candidate.append(next_line)
        closing = ')' if next_line.lstrip()[0] == '(' else next_line.lstrip()[0]
        fragment = next_line.lstrip()[1:]
        while not title_closed(fragment, closing):
            next_line = next(title_rest, None)
            if next_line is None:
                break
            candidate.append(next_line)
            fragment = next_line
        extended = reference_definition('\n'.join(candidate))
        if extended:
            return extended
    return definition


def leading_quote(line, list_indent, open_lists=None):
    """Keep an outer quote's indentation ahead of a nested list quote.

    With open_lists, measure against the list opened inside those outer quotes.
    """
    if open_lists is not None:
        ends = [0]
        while True:
            token = re.match(r' {0,3}>[ \t]?', line[ends[-1]:])
            if not token:
                break
            ends.append(ends[-1] + token.end())
        # Try the deepest split first: k outer quotes, then a list's spaces, then another '>'.
        for depth in range(len(ends) - 1, 0, -1):
            space = re.match(r'[ \t]+(?=>)', line[ends[depth]:])
            inside = [width for width, quote_at in open_lists if quote_at == depth]
            if space and inside and indent_prefix(space.group())[1] >= inside[-1]:
                return ends[depth], [line[:ends[depth]]], inside[-1]
        return 0, [], list_indent
    match = re.match(r'^((?: {0,3}>[ \t]?)+)([ \t]+)>', line)
    if match and list_indent and indent_prefix(match[2])[1] >= list_indent:
        return match.end(1), [match[1]], list_indent
    return 0, [], list_indent


def container_prefix(line, list_indent, open_lists=None):
    """Put quote markers before list prefixes while retaining source offsets.

    Also return, per list marker, how many quote markers precede it and its content indent,
    and the length of the quote prefix. open_lists, as (indent, quote depth) pairs, lets
    leading quotes use the list opened inside them; list_indent is the list ahead of them.
    """
    pos, quotes, inner = leading_quote(line, list_indent, open_lists)
    if quotes:  # Spaces after the leading quotes belong to the list inside them.
        list_indent = inner
    lists, saw_list, saw_quote, nested, indentation, markers = [], False, False, False, 0, []
    while pos < len(line):
        start = pos
        pos += indent_prefix(line[pos:])[0]
        space = line[start:pos]
        indentation += indent_prefix(space)[1]
        if line[pos:pos + 1] == '>' and not (list_indent and not saw_list and not saw_quote and
                                             indentation >= list_indent + 4):
            nested |= saw_list or (list_indent > 0 and indentation >= list_indent)
            saw_quote = True
            end = pos + 1
            if line[end:end + 1] in (' ', '\t'):
                end += 1
            keep = indent_prefix(space, list_indent)[0] if list_indent and not lists and not saw_list else len(space)
            quotes.append(space[keep:] + line[pos:end])  # Columns past the list indent stay before the marker.
            lists.append(space[:keep])
            pos = end
        else:
            match = LIST_MARKER.match(line[pos:])
            if not match or (not saw_list and not quotes and indent_prefix(space)[1] >= 4):
                pos = start
                break
            end, width, _, extra = list_padding(line[pos:], match, len(line[:pos].expandtabs(4)))
            lists.append(space + line[pos:pos + end])
            markers.append((len(quotes), width))
            saw_list, pos = True, pos + end
            if extra or end < match.end():
                break
    return (''.join(quotes + lists) + line[pos:] if nested else line), nested, markers, len(''.join(quotes))


def block_regions(result, eligible):
    """Combine adjacent eligible lines belonging to the same paragraph."""
    offsets = [0]
    for ln in result:
        offsets.append(offsets[-1] + len(ln) + 1)
    regions, previous, ended = [], -2, True
    for index, starts, ends in eligible:
        end = offsets[index] + len(result[index])
        if index == previous + 1 and not starts and not ended:
            regions[-1] = (regions[-1][0], end, regions[-1][2])
        else:
            regions.append((offsets[index], end, index + 1))
        previous, ended = index, ends
    return regions


def open_indent(lists):
    """Return the content indent of the innermost open list item, or 0."""
    return lists[-1][0] if lists else 0


def markdown_line(index, line):
    """Normalize the prefix before scanning blocks or mapping link spans."""
    line = without_initial_bom(index, line)
    if line[:1].isalpha():
        return line  # No container prefix starts with a letter.
    end = CONTAINER_LEAD.match(line).end()
    return line[:end].expandtabs(4) + line[end:]


def markdown_text(lines, found=None, ranges=None):
    """Mask inactive Markdown contexts without changing line numbers.

    Append each # heading outside lists and quotes to found, as (line index, level, title).
    The other results are then incomplete, because plain lines are skipped.
    """
    normalized = [markdown_line(i, line) for i, line in enumerate(lines)]
    if ranges is not None:
        lines[:] = normalized  # Give the caller the same text the destination offsets address.
    lines = normalized
    blank = lambda value: re.sub(r'[^\n]', ' ', value)
    result, definitions, eligible = [], [], []
    consumed, owner = 0, (0, 0)
    fence, raw = None, None
    paragraph, quote_depth = False, 0
    lists = []  # (content indent, quote depth it opened at) of open list items, innermost last.
    offset = 0
    for line_index, ln in enumerate(lines):
        offset += len(ln) + 1
        if line_index < consumed:
            result.append(blank(ln))
            continue
        if found is not None and not lists and not quote_depth:
            # Most lines cannot change the block state outside lists and quotes.
            if fence:
                if '`' not in ln and '~' not in ln:
                    result.append(ln)
                    continue
            elif raw is None and (not ln or ln[0].isalpha()):
                paragraph = bool(ln)
                result.append(ln)
                continue
        column = indent_prefix(ln)[1]
        if re.match(r'[ \t]*>', ln) and any(not quote_at and width > column for width, quote_at in lists):
            # A quote marker left of an outer list item closes that item and everything inside it.
            lists = [(width, quote_at) for width, quote_at in lists if not quote_at and width <= column]
            if owner[1] > column:
                fence, raw = None, None
            if quote_depth:  # The quote inside the closed item ends; this line starts another.
                paragraph, quote_depth = False, 0
        outer = [width for width, quote_at in lists if not quote_at]  # Only these sit ahead of the quote markers.
        source = ln
        ln, nested, markers, quote_end = container_prefix(ln, outer[-1] if outer else 0, lists)
        quote = re.match(r'^(?: {0,3}>[ \t]?)+', ln)
        # The regex would read a moved list indent as the optional space after a bare '>'.
        prefix = quote_end if nested else quote.end() if quote else 0
        depth = ln[:prefix].count('>')
        if fence or raw is not None:
            block = ln if owner[0] else source  # A '>' inside a code block outside quotes is literal.
            inside = None
            if depth >= owner[0]:
                inside = (prefix if owner[0] == depth else
                          re.match(r'^(?: {0,3}>[ \t]?){' + str(owner[0]) + '}', block).end())
            rest = block[inside:] if inside is not None else ''
            # A list marker ahead of the quote starts a new item, which ends a block owned by the old quote.
            new_item = nested and markers and markers[0][0] < owner[0]
            if inside is not None and not new_item and not (
                    owner[1] and rest.strip() and indent_prefix(rest)[1] < owner[1]):
                ln, prefix, depth = block, inside, owner[0]
            else:
                fence, raw, paragraph = None, None, False
        content = ln[prefix:]
        indentation = indent_prefix(content)[1]
        base_column, extra_indent = 0, 0
        reopened = bool(nested and markers and markers[0][0] < depth)  # An item opened before its quote.
        if reopened and not (fence or raw is not None):
            paragraph, quote_depth = False, markers[0][0]  # The new item's quote is a new quote.
        lazy = None
        if paragraph and depth < quote_depth and content.strip():
            # A lazy line keeps the quote open but sits outside the lists opened inside it.
            lazy = lists
            lists = [(width, quote_at) for width, quote_at in lists if quote_at <= depth]
        elif depth != quote_depth:
            if not nested:
                # Leaving a quote keeps the items around it; entering one closes the items it interrupts.
                keep = depth if depth < quote_depth else quote_depth - 1
                lists = [(width, quote_at) for width, quote_at in lists if quote_at <= keep]
            paragraph, quote_depth = False, depth
        sibling = indentation < open_indent(lists) or lazy is not None
        if sibling and content.strip():
            if lazy is None and paragraph:
                lazy = lists  # Restored if the line continues the paragraph.
            lists = [(width, quote_at) for width, quote_at in lists if width <= indentation]
        list_indent = open_indent(lists)
        if list_indent:
            characters, columns = indent_prefix(content, list_indent)
            if columns >= list_indent:
                prefix += characters
                base_column, extra_indent = columns, columns - list_indent
                content = ln[prefix:]
        # A marker moved after the quotes can join the quoted text into a false thematic break.
        thematic = THEMATIC.fullmatch(content) and not reopened
        marker = None if thematic else LIST_MARKER.match(content)
        while (marker and not (fence or raw is not None) and
               (not paragraph or sibling or list_interrupts(content, marker))):
            end, list_indent, base_column, extra_indent = list_padding(content, marker, base_column)
            quote_at, width = markers.pop(0) if markers else (depth, list_indent)
            if not quote_at:  # Reordering moves a quote's padding after an enclosing marker; use the source indent.
                list_indent = width
            lists.append((list_indent, quote_at))
            prefix += end
            content = ln[prefix:]
            paragraph = False
            thematic = THEMATIC.fullmatch(content)
            indent = indent_prefix(content, start=base_column)[1] + extra_indent
            marker = None if thematic or indent >= 4 else LIST_MARKER.match(content)
        indent = indent_prefix(content, start=base_column)[1] + extra_indent
        mark = LINK_FENCE.match(content)
        if fence:
            result.append(blank(ln))
            if closes_fence(content, mark, fence):
                fence = None
            paragraph = False
            continue
        if raw is not None:
            result.append(blank(ln))
            if (not raw and not content.strip()) or (raw and re.search(raw, content, re.I)):
                raw = None
            continue
        if indent >= 4 and not paragraph:
            result.append(blank(ln))
            continue
        mark = LINK_FENCE.match(content)
        html = re.match(r'^ {0,3}<(pre|script|style|textarea)(?:\s|>|$)', content, re.I)
        if mark and (mark[1][0] == '~' or '`' not in content[mark.end():]):
            fence = mark[1]
            owner = (depth, list_indent)
            result.append(blank(ln))
            paragraph = False
        elif html:
            raw = r'</' + html[1] + r'\s*>'
            owner = (depth, list_indent)
            if re.search(raw, content, re.I):
                raw = None
            result.append(blank(ln))
            paragraph = False
        elif re.match(r'^ {0,3}(?:<!--|<\?|<![A-Z]|<!\[CDATA\[)', content):
            raw = (r'-->' if content.lstrip().startswith('<!--') else r'\?>' if content.lstrip().startswith('<?')
                   else r'\]\]>' if content.lstrip().startswith('<![CDATA[') else '>')
            owner = (depth, list_indent)
            if re.search(raw, content):
                raw = None
            result.append(blank(ln))
            paragraph = False
        elif (BLOCK_HTML.match(content)
              or (not paragraph and HTML_TAG.fullmatch(content.strip()))):
            raw = ''  # Ordinary HTML blocks end at a blank line.
            owner = (depth, list_indent)
            result.append(blank(ln))
            paragraph = False
        else:
            if not paragraph and content.lstrip().startswith('['):
                definition = definition_candidate(lines, line_index, content, depth, list_indent)
                if definition:
                    label, dest, count, row, remaining = definition
                    if ranges is not None:
                        continuation = lines[line_index + 1:line_index + row + 1]
                        start = offset - 1 - remaining + sum(len(line) + 1 for line in continuation)
                        ranges.append((start, start + len(dest)))
                    definitions.append((label, line_index + 1, dest))
                    consumed = line_index + count
                    result.append(blank(ln))
                    continue
            result.append(' ' * prefix + content)
            if found is not None and not lists and not depth:
                heading = HEAD.match(content)
                if heading:
                    # Only whitespace-separated hashes close an ATX heading, as in "## C# ##".
                    title = re.sub(r'[ \t]#+$', '', (heading[2] or '').rstrip()).strip()
                    found.append((line_index, len(heading[1]), title))
            boundary = (thematic or BLOCK_HEADING.match(content) or
                        (paragraph and lazy is None and re.fullmatch(r' {0,3}(?:=+|-+)[ \t]*', content)))
            if lazy is not None and paragraph and not boundary:
                lists = lazy
            if content.strip():
                eligible.append((line_index, not paragraph or bool(boundary), bool(boundary)))
            paragraph = bool(content.strip()) and not boundary
    return '\n'.join(result), definitions, block_regions(result, eligible)


def link_destinations(lines, spans=False, code=False, ranges=None):
    """Resolve inline syntax once, in source order, inside eligible blocks."""
    text, collected, regions = markdown_text(lines, ranges=ranges)
    normalize = lambda value: re.sub(r'[ \t\r\n]+', ' ', value.strip(' \t\r\n')).casefold()
    definitions, used = {}, set()
    for label, line, dest in collected:
        definitions.setdefault(normalize(label), (line, dest))
    for begin, end, line in regions:
        # Index exact backtick-run closers without assigning token ownership yet.
        closers, latest = {}, {}
        runs = list(BACKTICKS.finditer(text, begin, end))
        for run in reversed(runs):
            size = run.end() - run.start()
            # An escaped first backtick may leave a shorter opening run.
            for width in range(1, size + 1):
                closers[run.end() - width] = latest.get(width)
            latest[size] = run.start()
        stack, generation, pos = [], 0, begin
        while pos < end:
            char, stop = text[pos], pos + 1
            if char == '\\' and pos + 1 < end and text[pos + 1] in PUNCTUATION:
                stop = pos + 2
            elif char == '`':
                run = BACKTICKS.match(text, pos, end)
                close = closers.get(pos)
                stop = close + run.end() - pos if close is not None else run.end()
                if code and close is not None:
                    yield line, text[run.end():close]
            elif char == '<':
                token = AUTOLINK.match(text, pos, end) or INLINE_HTML.match(text, pos, end)
                if token:
                    stop = token.end()
            elif char == '[' or (char == '!' and text[pos + 1:pos + 2] == '['):
                image = char == '!'
                opening = pos + image
                stack.append((opening, line, image, generation))
                stop = opening + 1
            elif char == ']' and stack:
                opening, source_line, image, opened_generation = stack.pop()
                if image or opened_generation == generation:
                    target, reference = None, None
                    if stop < end and text[stop] == '(':
                        found = destination(text, stop + 1, end)
                        tail = INLINE_END.match(text, found[1], end) if found else None
                        if tail:
                            target, stop = found[0], tail.end()
                            if ranges is not None:
                                ranges.append((found[2], found[2] + len(target)))
                    if target is None:
                        label = reference_label(text, stop, end) if text[stop:stop + 1] == '[' else None
                        own = text[opening + 1:pos] if pos - opening <= 1000 else ''
                        value = (label[0] or own) if label else own
                        if valid_label(value):
                            key = normalize(value)
                            if key in definitions:
                                reference = key
                                if label:
                                    stop = label[1]
                    if not code and (target is not None or reference is not None):
                        if not image:
                            generation += 1  # Earlier link openers become inactive; images remain active.
                        if reference is not None:
                            used.add(reference)
                        else:
                            if spans:
                                if not image and not any(item[2] for item in stack):
                                    yield source_line, target, opening, stop
                            else:
                                yield source_line, target
            line += text.count('\n', pos, stop)
            pos = stop
    for name, value in definitions.items():
        if not code and not spans and name in used:
            yield value


def valid_label(value):
    if not value.strip(' \t\r\n') or len(value) > 999 or BLANK_LINE.search(value):
        return False
    pos = 0
    while pos < len(value):
        if value[pos] == '\\' and pos + 1 < len(value) and value[pos + 1] in PUNCTUATION:
            pos += 2
            continue
        if value[pos] in '[]':
            return False
        pos += 1
    return True


def reference_label(text, start, end):
    pos = start + 1
    while pos < end and pos - start <= 1000:
        if text[pos] == '\\' and pos + 1 < end and text[pos + 1] in PUNCTUATION:
            pos += 2
            continue
        if text[pos] == ']':
            value = text[start + 1:pos]
            return (value, pos + 1) if not value or valid_label(value) else None
        if text[pos] == '[':
            break
        pos += 1
    return None


def link_problems(cfg, root=None, excluded_roots=(), scope=None, root_text=None, router_links=None):
    """Check links in root instructions, routed sources, wiki pages, and indexed pages."""
    owner = ROOT if root is None else root
    scope = scope or PhysicalPath(owner)
    excluded_roots = tuple(path if isinstance(path, PhysicalPath) else PhysicalPath(path)
                           for path in excluded_roots)
    sources = {link_page_path(os.path.join(owner, s['path'].replace('\\', '/')))
               for t in cfg['topics'].values() for s in t['sources']}
    wiki = cfg.get('wikiDir', 'wiki')
    skip_wiki = plain_path(wiki) if root is None else wiki
    router = link_page_path(os.path.join(owner, cfg.get('routerFile', f'{wiki}/README.md').replace('\\', '/')))
    root_file = cfg.get('rootInstructions', 'AGENTS.md')
    path = os.path.join(owner, root_file if root is None else root_file.replace('\\', '/'))
    # Mounted instructions are opened through configured_path, which uses abspath.
    kernel = link_page_path(path) if root is None else os.path.abspath(path)
    paths = sources | {router}
    if root_text is not None:
        paths.add(kernel)
    bad, indexed_paths = [], set()
    indexed = cfg.get('indexed', [])
    if isinstance(indexed, list) and indexed and all(isinstance(pattern, str) for pattern in indexed):
        prefixes, skip_dirs = indexed_prefixes(indexed), skip_patterns(cfg) or []
        def walk_error(error):
            rel = os.path.relpath(error.filename or owner, owner).replace(os.sep, '/')
            bad.append(Problem(f'{rel}: cannot scan indexed directory: {error}', rel))
        for directory, dirs, files in os.walk(owner, onerror=walk_error if root is not None else None):
            base = os.path.relpath(directory, owner).replace(os.sep, '/')
            if root is not None:
                for name in dirs:
                    rel = child_dir(base, name)
                    if (name.endswith('.md') and any(fnmatch.fnmatch(rel, pattern) for pattern in indexed)
                            and not excluded_path(os.path.join(directory, name), excluded_roots)
                            and not skipped_dir(rel, skip_dirs, skip_wiki, root=root)):
                        bad.append(Problem(f'{rel}: indexed page is not a file inside repo', rel))
            dirs[:] = [name for name in dirs if name != '.git' and
                       not excluded_path(os.path.join(directory, name), excluded_roots) and
                       (root is None or inside_root(os.path.join(directory, name), scope, allow_root=True)) and
                       may_hold_indexed(child_dir(base, name), prefixes) and
                       not skipped_dir(child_dir(base, name), skip_dirs, skip_wiki, traversing=True, root=root)]
            if base != '.' and skipped_dir(base, skip_dirs, skip_wiki, root=root):
                continue
            for name in files:
                if not name.endswith('.md'):
                    continue
                path = os.path.join(directory, name)
                if excluded_path(path, excluded_roots):
                    continue
                rel = os.path.relpath(path, owner).replace(os.sep, '/')
                if any(fnmatch.fnmatch(rel, pattern) for pattern in indexed):
                    paths.add(rel)
                    indexed_paths.add(os.path.abspath(path))
    paths = {os.path.abspath(os.path.join(owner, p)) for p in paths}
    wiki_paths = set()
    pending = [(os.path.join(owner, wiki.replace('\\', '/')), frozenset())]
    while pending:
        directory, ancestors = pending.pop()
        if excluded_path(directory, excluded_roots):
            continue
        canonical = os.path.realpath(directory)
        if not inside_root(directory, scope, allow_root=True):
            bad.append(Problem(f'{os.path.relpath(directory, owner).replace(os.sep, "/")}: wiki directory is outside repo', os.path.relpath(directory, owner).replace(os.sep, '/')))
            continue
        if canonical in ancestors:
            continue
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    if excluded_path(entry.path, excluded_roots):
                        continue
                    if entry.is_dir():
                        pending.append((entry.path, ancestors | {canonical}))
                    elif entry.name.endswith('.md'):
                        wiki_paths.add(link_page_path(entry.path))
        except OSError as error:
            bad.append(Problem(f'{os.path.relpath(directory, owner).replace(os.sep, "/")}: cannot scan wiki directory: {error}', os.path.relpath(directory, owner).replace(os.sep, '/')))
    for path in sorted(paths | wiki_paths):
        valid_file = inside_root(path, scope) and os.path.isfile(path)
        if not valid_file:
            if path == router:
                role = 'router'
            elif path in wiki_paths and path not in sources:
                role = 'wiki page'
            elif root is not None and path in indexed_paths:
                role = 'indexed page'
            else:
                continue  # Rendering retains ownership of invalid configured sources.
            rel = os.path.relpath(path, owner).replace(os.sep, '/')
            bad.append(Problem(f'{rel}: {role} is not a file inside repo', rel))
            continue
        rel = os.path.relpath(path, owner).replace(os.sep, '/')
        try:
            text = root_text if path == kernel and root_text is not None else read_text(path, owner, scope=scope)
        except (ValueError, OSError) as error:
            bad.append(Problem(f'{rel}: {error}', rel))
            continue
        for line, raw in link_destinations(text.split('\n')):
            dest = markdown_unescape(raw)
            if re.match(r'^[A-Za-z][A-Za-z0-9+.-]*:', dest) or dest.startswith(('/', '\\', '#', '?')):
                continue
            dest = unquote(re.split(r'[?#]', dest, maxsplit=1)[0])
            if not dest:
                continue
            target = link_target(os.path.dirname(path), dest)
            if not target or not inside_root(target, scope) or not os.path.isfile(target):
                bad.append(Problem(f'{rel}:{line}: relative link {raw!r} is not a file inside repo', rel, line))
            elif path == router and router_links is not None:
                name = entry_name(target, owner)
                router_links.setdefault(alias_key(name), set()).add(name)
    return bad


# An escape or an unpaired run stays text; a code span or comment is inactive.
INACTIVE = re.compile(r'\\[\\`]|(`+)(?!`)[\s\S]*?(?<!`)\1(?!`)|`+|<!--[\s\S]*?-->')
IMPORT = re.compile(r'(?<!\S)@([^\s\x00]+)')


def import_targets(text):
    # Search each Markdown block alone, so inline code cannot span two of them.
    text, _, regions = markdown_text(text.split('\n'))
    for begin, end, _ in regions:
        yield from IMPORT.findall(INACTIVE.sub(
            lambda match: match[0] if match[0][0] == '\\' or not match[0].strip('`') else '\x00', text[begin:end]))


def same_file(path, other):
    try:
        return os.path.samefile(path, other)
    except (OSError, ValueError):
        return False


def imported_files(path, scope):
    """Return real paths of files inside scope that path imports with @file, directly or not.

    As in Claude Code, a target is relative to the importing file; code and HTML comments are ignored.
    An @word that names no file is ordinary text.
    """
    found, pending = [], [os.path.realpath(path)]
    seen = set(pending)
    while pending:
        current = pending.pop(0)
        try:
            text = read_text(current)
        except (OSError, ValueError):
            continue
        for target in import_targets(text):
            for name in (target, target.rstrip('.,;:!?)')):
                try:
                    resolved = os.path.realpath(os.path.join(os.path.dirname(current), name))
                    if not os.path.isfile(resolved) or not inside_root(resolved, scope):
                        continue
                except (OSError, ValueError):
                    continue
                if resolved not in seen:
                    seen.add(resolved)
                    found.append(resolved)
                    pending.append(resolved)
                break
    return found


def shadowing_files(cfg, owner, scope, kernel):
    """Yield (file, reason) for instruction files that an agent may read instead of the kernel."""
    folder, name = os.path.split(kernel)
    # Claude Code loads all its files together, so one that leads to the kernel is enough.
    # Codex does not expand imports, so its override has to be the kernel itself.
    groups = [(True, ('CLAUDE.md', '.claude/CLAUDE.md', 'CLAUDE.local.md'))]
    if name == 'AGENTS.md':
        groups.append((False, ('AGENTS.override.md',)))
    exceptions = [pattern.replace('\\', '/') for pattern, reason in cfg.get('unrouted', {}).items()
                  if isinstance(reason, str) and reason.strip()]
    for imports, names in groups:
        paths = [path for path in (os.path.join(folder, name) for name in names) if os.path.isfile(path)]
        if any(same_file(found, kernel) for path in paths
               for found in [path] + (imported_files(path, scope) if imports else [])):
            continue
        for path in paths:
            rel = os.path.relpath(path, owner).replace(os.sep, '/')
            if not any(rel == pattern or fnmatch.fnmatchcase(rel, pattern) for pattern in exceptions):
                target = os.path.relpath(kernel, os.path.dirname(path)).replace(os.sep, '/')
                yield rel, f'import it there with @{target}, remove {rel},' if imports else 'remove the override'


def config_warnings(cfg, owner, scope, root_file, kernel, namespace):
    """Warnings about the config and instruction files rather than routed text."""
    settings, warnings = cfg.get('warnings', {}), []
    if settings.get('unknownKeys'):
        for key, similar in unknown_keys(cfg):
            hint = f' (did you mean {similar}?)' if similar else ''
            warnings.append({'kind': 'key', 'message': f'config: unknown key {diagnostic(key)}{hint}'})
    if settings.get('shadowedInstructions'):
        for rel, remedy in shadowing_files(cfg, owner, scope, kernel):
            warnings.append({'kind': 'shadow', 'file': rel,
                             'message': f'{rel}: agents may read it instead of {root_file} '
                                        f'({remedy} or list it under "unrouted" with a reason)'})
    if settings.get('importedFiles'):
        for path in imported_files(kernel, scope):
            rel = owner_relative(path, owner).replace(os.sep, '/')
            warnings.append({'kind': 'import', 'file': root_file,
                             'message': f'{root_file}: imports {rel} ({os.path.getsize(path)} B), '
                                        'which its budget does not count'})
    if settings.get('routerTopics'):
        router = cfg.get('routerFile', f"{cfg.get('wikiDir', 'wiki')}/README.md").replace('\\', '/')
        try:
            text = read_text(os.path.join(owner, router), owner, scope=scope)
        except (OSError, ValueError):
            return warnings  # link_problems reports the router file.
        for name in cfg['topics']:
            if f'`{name}`' not in text:
                warnings.append({'kind': 'router', 'topic': namespace + name, 'file': router,
                                 'message': f'{name}: not listed in {router}'})
    return warnings


def warning_records(cfg, owner, scope, root_file, root_text, sources, kernel_path, namespace=''):
    settings = cfg.get('warnings', {})
    if not settings:
        return []
    warnings = config_warnings(cfg, owner, scope, root_file, kernel_path, namespace)
    limit = settings.get('sourceMaxAgeDays')
    if limit is None and not settings.get('backtickedPaths') and not settings.get('repeatedLines'):
        return warnings  # The rest reads every source again.
    try:
        kernel = os.stat(kernel_path)
        kernel_identity = (kernel.st_dev, kernel.st_ino)
    except OSError:
        kernel_identity = None
    pages, aged = [(kernel_identity, root_file, root_text.split('\n'))], set()
    for source in sources:
        path = source['path'].replace('\\', '/')
        try:
            _, lines = section_lines(source, owner, scope, cfg.get('stripFrontmatter', False))
            info = os.stat(os.path.join(owner, path))
        except (ValueError, OSError):
            continue  # render already reports the source as FAIL source
        identity = (info.st_dev, info.st_ino)
        if limit is not None and identity not in aged:
            aged.add(identity)
            age = time.time() - info.st_mtime
            if age > limit * 86400:
                warnings.append({'kind': 'age', 'file': path,
                                 'message': f'{path}: last modified {int(age / 86400)} days ago (limit {limit})'})
        pages.append((identity, path, lines))
    found, repeats = set(), {}
    for identity, path, lines in pages:
        if settings.get('backtickedPaths'):
            for _, span in link_destinations(lines, code=True):
                if not (span != '.md' and re.fullmatch(r'[^\s*?\[<#:$~/\\\x00][^\s*?\[<#:$\x00]*', span)
                        and (span.endswith(('.md', '/')) or ('/' in span and os.path.splitext(span)[1]))):
                    continue
                try:
                    target = os.path.realpath(os.path.join(owner, span))
                except (OSError, ValueError):
                    continue
                exists = os.path.isdir(target) if span.endswith('/') else os.path.exists(target)
                if (inside_root(target, scope, allow_root=True) and not exists
                        and (identity, span) not in found):
                    found.add((identity, span))
                    warnings.append({'kind': 'path', 'file': path,
                                     'message': f"{path}: backticked path '{span}' does not exist"})
        if settings.get('repeatedLines'):
            for line in markdown_text(lines)[0].split('\n'):
                value = re.sub(r'^\d+[.)]\s+', '', ' '.join(line.split()))
                if (len(value) < 30 or BLOCK_HEADING.match(line.lstrip()) or value.startswith('|')
                        or re.fullmatch(r'[-=*_ ]+', value)):  # Setext underlines, thematic breaks
                    continue
                repeats.setdefault(value.casefold(), (value, {}))[1].setdefault(identity, path)
    for value, files in repeats.values():
        if len(files) > 1:
            warnings.append({'kind': 'repeat', 'message': f"repeated line in {', '.join(files.values())}: {value}"})
    return warnings


def collect_check(cfg, root=None, excluded_roots=(), namespace='', detail=False):
    owner = ROOT if root is None else root
    scope = PhysicalPath(owner)
    excluded_roots = tuple(path if isinstance(path, PhysicalPath) else PhysicalPath(path)
                           for path in excluded_roots)
    def records(kind, messages):
        return [dict({'kind': getattr(message, 'kind', None) or kind, 'message': str(message)},
                     **{key: getattr(message, key) for key in ('file', 'line')
                        if getattr(message, key, None) is not None})
                for message in messages]
    bad = []
    budgets = cfg.get('budgets', {})
    root_file = cfg.get('rootInstructions', 'AGENTS.md')
    root_cap = budgets.get('rootInstructionsMaxBytes', 8192)
    root_result = {'path': root_file, 'bytes': None, 'cap': root_cap}
    root_text = None
    path = os.path.join(owner, root_file.replace('\\', '/'))
    try:
        path = (os.path.join(owner, root_file) if root is None else
                configured_path(root_file, owner, 'rootInstructions'))
        if root is not None and not stat.S_ISREG(os.stat(path).st_mode):
            raise ValueError('expected a regular file')
        # Read the kernel without section stripping; its own whitespace and
        # UTF-8 bytes belong to its budget, not the caller's displayed markers.
        root_text = read_text(path, root, f'rootInstructions {path}: outside root {owner}', scope=scope)
        root_size = len(root_text.encode('utf-8'))
        root_result['bytes'] = root_size
        if root_size > root_cap:
            bad.append({'kind': 'budget', 'file': root_file, 'message': f'{root_file} {root_size} B > {root_cap}'})
    except (ValueError, OSError) as error:
        bad.append({'kind': 'root', 'file': root_file, 'message': f'{root_file}: {error}'})
    router_links = {}
    bad = records('link', link_problems(cfg, root=root, excluded_roots=excluded_roots,
                                       scope=scope, root_text=root_text, router_links=router_links)) + bad
    root_text = root_text or ''
    reference_text, topics, sources = [root_text], [], []
    for name, t in cfg['topics'].items():
        qualified = namespace + name
        cap = t.get('maxBytes', budgets.get('defaultTopicMaxBytes', 16384))
        item = {'name': qualified, 'bytes': None, 'cap': cap}
        if detail:
            item['description'] = topic_description(t, owner)
            item['sources'] = [dict({'path': source['path'].replace('\\', '/')},
                                    **({'heading': source['heading']} if 'heading' in source else {}))
                               for source in t['sources']]
        topics.append(item)
        if f'`{name}`' not in root_text:
            bad.append({'kind': 'unlisted', 'topic': qualified, 'message': f'{name}: not listed in {root_file} (agents will not know it exists)'})
        sources.extend(t['sources'])
        try:
            sections = [] if cfg.get('indexed') else None
            rendered = render(cfg, name, root=root, scope=scope, sections=sections)
            size = len(rendered.encode())
        except (ValueError, OSError) as e:
            bad.append({'kind': 'source', 'topic': qualified, 'message': f'{name}: {e}'})
            continue
        if sections:
            reference_text.extend(sections)
        item['bytes'] = size
        if size > cap:
            bad.append({'kind': 'budget', 'topic': qualified, 'message': f'{name}: {size} B > {cap} (split the topic; do not raise the cap)'})
    bad = records('orphan', orphans(cfg, reference_text, root=root,
                                  router_links=router_links,
                                  excluded_roots=excluded_roots, scope=scope)) + bad
    return {'mount': namespace[:-1] if namespace else None, 'rootInstructions': root_result,
            'topics': topics, 'problems': bad,
            'warnings': warning_records(cfg, owner, scope, root_file, root_text, sources, path, namespace)}


def check_failed(result, strict):
    return bool(result['problems'] or (strict and result['warnings']))


def show_check(result, summary=True, strict=False):
    namespace = result['mount'] + '/' if result['mount'] is not None else ''
    root = result['rootInstructions']
    if root is not None and root['bytes'] is not None:
        print(f"{namespace + root['path']:18} {root['bytes']:6} B  (cap {root['cap']})")
    for topic in result['topics']:
        if topic['bytes'] is not None:
            print(f"{topic['name']:18} {topic['bytes']:6} B  (cap {topic['cap']})")
    for problem in result['problems']:
        message = problem['message']
        print(f'FAIL mount {diagnostic(result["mount"])}: {diagnostic(message)}' if result['mount'] is not None else f'FAIL {message}')
    for warning in result['warnings']:
        message = warning['message']
        print(f'WARN mount {diagnostic(result["mount"])}: {diagnostic(message)}' if result['mount'] is not None else f'WARN {message}')
    if summary:
        count = len(result['warnings'])
        base = f"{len(result['problems'])} problem(s)" if result['problems'] else ('' if strict and count else 'ok')
        print((base + (', ' if base else '') + f'{count} warning(s)') if count else base)
    return int(check_failed(result, strict))


def check_results(cfg, entries, detail):
    excluded = [entry.root for entry in entries if entry.root is not None]
    yield collect_check(cfg, excluded_roots=excluded, detail=detail)
    for entry in entries:
        origin = os.path.relpath(entry.root, ROOT).replace(os.sep, '/') if entry.root is not None else None
        try:
            mounted = load_mount(entry)
        except (OSError, ValueError) as error:
            yield {'mount': entry.name, 'root': origin, 'rootInstructions': None, 'topics': [],
                   'problems': [{'kind': 'mount', 'message': str(error)}], 'warnings': []}
            continue
        yield dict({'mount': entry.name, 'root': origin},
                   **collect_check(mounted, root=entry.root, namespace=entry.name + '/', detail=detail))


def first_match(query, topic, root, scope, strip_default):
    """Keep one location, but validate every source even after a hit."""
    match = None
    for src in topic['sources']:
        start, lines, found = select_section(src, root, scope, strip_default)
        if match is not None:
            continue
        index = next((i for i, line in enumerate(lines) if query in line), None)
        if index is None:
            continue
        path = display_path(src, root)
        where = owner_relative(path, ROOT).replace(os.sep, '/')
        title = ''
        # Only an unsliced page can still have a frontmatter envelope.
        if found is None:
            found = [(start + i, level, text) for i, level, text in
                     headings(lines, frontmatter=start == 0 and src.get('frontmatter', False))]
        for i, _, text in found:
            if i > start + index:
                break
            if i >= start:
                title = '  ' + text
        match = f'{where}:{start + index + 1}{title}'
    return match


def find_topics(query, cfg, entries):
    matches = []
    for entry in [None, *entries]:
        root = ROOT if entry is None else entry.root
        prefix = '' if entry is None else entry.name + '/'
        label = 'mount ' + entry.name if entry is not None else 'config'
        try:
            owner = cfg if entry is None else load_mount(entry)
            scope = PhysicalPath(root)
            for name, topic in owner['topics'].items():
                label = prefix + name
                match = first_match(query, topic, root, scope, owner.get('stripFrontmatter', False))
                if match is not None:
                    matches.append(f'{diagnostic(label)}  {diagnostic(match)}')
        except (OSError, ValueError, TypeError, LookupError, AttributeError) as error:
            print(f'{diagnostic(label)}: {diagnostic(error)}', file=sys.stderr)
            return 1
    for match in matches:
        print(match)
    return 0


def list_items(cfg, entries, namespaces):
    for name, topic in cfg['topics'].items():
        if name.split('/', 1)[0] not in namespaces or '/' not in name:
            yield 'topics', {'name': name, 'description': topic_description(topic, ROOT)}
    for entry in entries:
        try:
            mounted = load_mount(entry)
        except MissingMount as error:
            yield 'notices', {'mount': entry.name, 'message': str(error)}
            continue
        except (OSError, ValueError) as error:
            yield 'problems', {'kind': 'mount', 'mount': entry.name, 'message': str(error)}
            continue
        origin = os.path.relpath(entry.root, ROOT).replace(os.sep, '/')
        for name, topic in mounted['topics'].items():
            yield 'topics', {'name': entry.name + '/' + name,
                             'description': topic_description(topic, entry.root),
                             'mount': entry.name, 'root': origin}


def log_loads(rendered):
    path = os.environ.get('AI_CONTEXT_LOG')
    if not path:
        return
    now = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    lines = ''.join(json.dumps({'time': now, 'root': ROOT, 'topic': topic, 'bytes': len(body.encode())}) + '\n'
                    for topic, body in rendered)
    try:
        with open(path, 'a', encoding='utf-8', newline='') as log:
            log.write(lines)
    except (OSError, ValueError) as error:
        print(f'cannot write AI_CONTEXT_LOG: {diagnostic(error)}', file=sys.stderr)


USAGE = """usage: ai-context.py [<command> | [<options>] <topic> [<topic>...]]

Print only the doc sections a task needs.

commands:
  list [--json]              list topics and descriptions (the default)
  check [--json] [--strict]  check topics, links, budgets and orphans; --strict also fails on warnings
  --find <text>              print the first routed line per topic that contains the text
  --version                  print the version of this copy
  -h, --help                 print this help

options for loading topics:
  --dedupe                   print a source shared by several topics only once
  --preview --json           print source line ranges and total bytes instead of the text"""


def local_topic(name):
    """Whether the config, if it loads at all, has this topic."""
    try:
        return name in read_cfg()['topics']
    except (SystemExit, ValueError, TypeError, LookupError):
        return False


def main(argv):
    sys.stdout.reconfigure(encoding='utf-8')  # section markers and CJK pages break cp1252/cp950 consoles on Windows
    sys.stderr.reconfigure(encoding='utf-8')  # error messages can carry non-ASCII paths
    args = argv[1:] or ['list']
    strict = args[:1] == ['check'] and '--strict' in args
    if strict:
        args = [arg for arg in args if arg != '--strict']
    as_json = args in (['list', '--json'], ['check', '--json'])
    if as_json:
        args = args[:1]
    if args == ['--version']:
        print(f'agents-context-router {VERSION}')
        return 0
    if args in (['--help'], ['-h']) and not local_topic(args[0]):
        print(USAGE)
        return 0
    try:
        cfg = read_cfg()
        validate_outer_shape(cfg, check=args == ['check'])
        # Validate the config-wide default up front, as mounted configs are, so a bad
        # value fails even when every source sets its own.
        validate_defaults(cfg)
        entries = mount_entries(cfg)
    except ValueError as error:
        print(f'FAIL {diagnostic(error)}', file=sys.stdout if args == ['check'] and not as_json else sys.stderr)
        return 1
    namespaces = {entry.name: entry for entry in entries if valid_mount_name(entry.name)}
    if args[0] == '--find' and '--find' not in cfg['topics']:
        if len(args) != 2 or not args[1]:
            print('--find requires one nonempty query', file=sys.stderr)
            return 1
        return find_topics(args[1], cfg, entries)
    if args == ['list']:
        sections = {'topics': [], 'notices': [], 'problems': []}
        for section, item in list_items(cfg, entries, namespaces):
            sections[section].append(item)
            if not as_json:
                if section == 'topics':
                    suffix = f" [{item['root']}]" if 'root' in item else ''
                    print(f"{item['name']:18} {item['description']}{suffix}")
                else:
                    label = 'NOTICE' if section == 'notices' else 'FAIL'
                    print(f"{label} mount {diagnostic(item['mount'])}: {diagnostic(item['message'])}",
                          file=sys.stdout if section == 'notices' else sys.stderr)
        failed = bool(sections['problems'])
        if as_json:
            print(json.dumps(dict(schemaVersion=1, version=VERSION, ok=not failed, **sections), indent=2))
        return int(failed)
    if args == ['check']:
        results = []
        failed = 0
        warning_count = 0
        for result in check_results(cfg, entries, as_json):
            warning_count += len(result['warnings'])
            if as_json:
                results.append(result)
                failed += check_failed(result, strict)
            else:
                failed += show_check(result, summary=not entries, strict=strict)
        if as_json:
            main_result = results[0].copy()
            main_result.pop('mount')
            print(json.dumps(dict(schemaVersion=1, version=VERSION, ok=not failed,
                                  **main_result, mounts=results[1:]), indent=2))
        elif entries:
            summary = f'{failed} root(s) failed' if failed else 'ok'
            print(summary + (f', {warning_count} warning(s)' if warning_count else ''))
        return int(bool(failed))
    preview = args[:2] == ['--preview', '--json'] and not all(arg in cfg['topics'] for arg in args[:2])
    if preview:
        args = args[2:]
        if not args:
            print('--preview --json requires at least one topic', file=sys.stderr)
            return 1
    # A local topic literally named --dedupe keeps priority over the option.
    dedupe = args[0] == '--dedupe' and '--dedupe' not in cfg['topics']
    if dedupe:
        args = args[1:]
        if not args:
            print('--dedupe requires at least one topic', file=sys.stderr)
            return 1
    loaded, selected = {}, []
    for requested in args:
        prefix, separator, topic = requested.partition('/')
        entry = namespaces.get(prefix) if separator else None
        try:
            if entry is not None:
                if prefix not in loaded:
                    loaded[prefix] = load_mount(entry)
                owner_cfg, owner_root = loaded[prefix], entry.root
            else:
                owner_cfg, owner_root, topic = cfg, None, requested
            if topic not in owner_cfg['topics']:
                print(f'unknown topic {requested!r}; rerun this script with list', file=sys.stderr)
                return 1
            if entry is None:
                validate_topic_shape(owner_cfg, topic)
            selected.append((requested, owner_cfg, topic, owner_root))
        except (OSError, ValueError) as error:
            print(f'{diagnostic(requested)}: {diagnostic(error)}', file=sys.stderr)
            return 1
    rendered, topics, seen = [], [], set() if dedupe else None
    for requested, owner_cfg, topic, owner_root in selected:
        try:
            sources = [] if preview else None
            body = render(owner_cfg, topic, root=owner_root, sources=sources,
                          display_root=ROOT if owner_root is not None else None, seen=seen)
            rendered.append((requested, body))
            if preview:
                topics.append({'name': requested, 'sources': sources})
        except (OSError, ValueError) as error:
            print(f'{diagnostic(requested)}: {diagnostic(error)}', file=sys.stderr)
            return 1
    output = '\n\n'.join(body for _, body in rendered if body or not dedupe) + '\n'
    if preview:
        size = len(output.replace('\n', os.linesep).encode('utf-8'))
        print(json.dumps(dict(schemaVersion=1, version=VERSION, ok=True, bytes=size,
                              topics=topics, problems=[]), indent=2))
    else:
        log_loads(rendered)
        sys.stdout.write(output)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
