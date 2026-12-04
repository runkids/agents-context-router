// OpenCode plugin: makes this repository's skills/ folder available to OpenCode's native
// skill tool. It adds no tools, commands or prompt text, and imports only Node built-ins.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const skillsDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../skills');

// Reads the single-line top-level `name:` and `description:` keys this repository's skills use.
function parseSkill(text) {
  const match = text.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n?([\s\S]*)$/);
  const fields = {};
  for (const line of match ? match[1].split(/\r?\n/) : []) {
    const pair = line.match(/^([A-Za-z][\w-]*):\s*(.+)$/);
    // A block scalar (`>` or `|`) spans several lines; leave it unset instead of keeping its marker.
    if (pair && !/^[>|][+-]?$/.test(pair[2].trim())) fields[pair[1]] = pair[2].trim().replace(/^(["'])(.*)\1$/, '$2');
  }
  return { fields, content: match ? match[2] : text };
}

function readSkills() {
  const skills = [];
  for (const entry of fs.readdirSync(skillsDir, { withFileTypes: true })) {
    const file = path.join(skillsDir, entry.name, 'SKILL.md');
    if (!entry.isDirectory() || !fs.existsSync(file)) continue;
    const { fields, content } = parseSkill(fs.readFileSync(file, 'utf8'));
    const skill = { id: entry.name, name: fields.name || entry.name, path: file, content };
    if (fields.description) skill.description = fields.description;
    skills.push(skill);
  }
  return skills;
}

// OpenCode 1.x: add the folder to the skill search paths.
export const AgentsContextRouterPlugin = async () => ({
  config: async (config) => {
    if (Array.isArray(config.skills)) return; // OpenCode 2.x config; setup() registers there.
    config.skills = config.skills || {};
    config.skills.paths = config.skills.paths || [];
    if (!config.skills.paths.includes(skillsDir)) config.skills.paths.push(skillsDir);
  },
});

// OpenCode 2.x: register each skill. An error thrown here would disable the plugin and
// can stop OpenCode loading its other plugins, so failures are logged instead.
async function setup(ctx) {
  if (typeof ctx?.skill?.transform !== 'function') return; // OpenCode 1.x also calls setup.
  try {
    const skills = readSkills();
    if (!skills.length) throw new Error(`no SKILL.md under ${skillsDir}`);
    await ctx.skill.transform((draft) => {
      for (const skill of skills) {
        try {
          draft.add(skill);
        } catch (error) {
          console.error(`agents-context-router: OpenCode refused skill "${skill.id}":`, error);
        }
      }
    });
  } catch (error) {
    console.error('agents-context-router: skill registration failed:', error);
  }
}

export default { id: 'agents-context-router', server: AgentsContextRouterPlugin, setup };
