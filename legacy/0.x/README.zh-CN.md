# agents-context-router

[English](README.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | **简体中文** | [繁體中文](README.zh-TW.md)

让 Agent 指令保持精简，只在任务需要时加载项目资料。

`agents-context-router` 可以把臃肿的 `AGENTS.md` 整理成精简的共用规则，以及按任务加载的 wiki topic。轻量级 Python 脚本只输出选中的 topic；历史记录保留在仓库中，不会默认进入每次任务的上下文。

<p align="center">
  <img src="assets/context-router-stars.svg" alt="一颗可爱的小星星把任务引导到合适的项目文档" width="100%">
</p>

## 工作方式

所有任务都需要的规则放在 `AGENTS.md`。操作手册和参考资料放入 topic 页面，带日期的记录放入 history。Agent 读取共用规则、选择相关 topic，然后只加载该 topic。

<p align="center">
  <img src="assets/context-router-comic-overload.svg" alt="三格漫画：Agent 被冗长指令淹没，找到深藏的规则，然后整理文档" width="100%">
</p>

<p align="center">
  <img src="assets/context-router-comic-routing.svg" alt="三格漫画：任务经过精简规则，被引导到匹配的 wiki topic" width="100%">
</p>

## 功能

- 测量拆分前后每次都会加载的指令文件大小。
- 将内容分类为共用规则、任务 topic、历史记录和面向人的文档。
- 通过 `wiki/ai-context.json` 将 topic 映射到完整文件或精确的 Markdown 标题。
- 内置无额外依赖的 `scripts/ai-context.py`，支持 `list`、`--find`、topic 输出和 `check`。
- 检查字节数上限、缺失或重复的标题、未列出的 topic，以及未被路由的 wiki／history 文件。
- 在仓库内添加维护指南，方便移除 skill 后继续维护路由结构。

默认上限为根指令文件 8 KiB、每个 topic 16 KiB。topic 超限时应拆分，而不是调高上限。

## 安装

### Claude Code 插件

在 Claude Code 会话中运行：

```text
/plugin marketplace add runkids/agents-context-router
/plugin install agents-context-router@agents-context-router
```

### Codex 插件

添加仓库中的 Codex 插件市场，然后打开 `/plugins` 并安装 **agents-context-router**：

```bash
codex plugin marketplace add runkids/agents-context-router
codex
```

Codex 默认只让模型看到 skill 的名称。请输入 `$` 并选择 **agents-context-router**，再写下需求。若要让 Codex 根据描述自行找到 skill，请运行 `codex features disable omit_skill_descriptions`。

<details>
<summary>其他安装方式</summary>

### Antigravity

通过 Antigravity CLI 安装插件：

```bash
agy plugin install https://github.com/runkids/agents-context-router
```

根目录的 `plugin.json` 会提供同一份 skill，无需额外配置。再次执行相同命令即可更新。

### Skillshare

已经在用 [Skillshare](https://github.com/runkids/skillshare)？可以作为普通 skill 安装，并同步到所有 target：

```bash
skillshare install runkids/agents-context-router --global
skillshare sync
```

或者安装完整的原生插件，和其他 Agent 插件一起同步到 Claude Code 和 Codex：

```bash
skillshare plugin add runkids/agents-context-router \
  --plugin agents-context-router \
  --target claude --target codex --global
skillshare sync plugins
```

Skillshare 可以集中管理完整的原生插件，并查看各 Agent 的安装状态。参阅 [插件命令指南](https://skillshare.runkids.cc/docs/reference/commands/plugin/)。

### DeepSeek Harness

DeepSeek Harness（`dsh`）可以以 bundle 的形式注册 skill 目录，不需要 extension 代码。将它添加到你使用的 profile（此处为 `web`），然后重启该 profile：

```bash
dsh plugin --profile web add github:runkids/agents-context-router
```

bundle 注册后，`dsh --profile web --dump-config` 会显示 `agents-context-router` 层。此行为在预发布版 `@deepseek-ai/dsh` 0.2.2-rc.5 上确认，bundle 格式仍可能变化；尚未在实际会话中确认 skill 出现在列表中。

### Pi

Pi 通过 `package.json` 直接加载 skill，不需要 extension 或启动 hook。

```bash
pi install git:github.com/runkids/agents-context-router
```

如需固定已发布的版本，在 Git 来源后加上 `@vX.Y.Z`，并将 `vX.Y.Z` 替换为已存在的 tag。更新时仍会保留固定的 tag。

### Oh My Pi

Oh My Pi 读取 `.omp-plugin/marketplace.json` 中的目录，并加载同一个 `skills/` 目录：

```bash
omp plugin marketplace add runkids/agents-context-router
omp plugin install agents-context-router@agents-context-router
```

更新时先刷新 marketplace，再升级插件并重启 `omp`：

```bash
omp plugin marketplace update agents-context-router
omp plugin upgrade agents-context-router@agents-context-router
```

### Hermes / Kimi Code / Muse

本仓库还包含其他 Agent 的原生 manifest：

```bash
# Hermes Agent
hermes plugins install runkids/agents-context-router --enable

# Muse
git clone https://github.com/runkids/agents-context-router.git
muse plugins install ./agents-context-router
muse plugins approve agents-context-router
```

```text
# Kimi Code
/plugins install https://github.com/runkids/agents-context-router
```

仓库里还有 Cursor 的 manifest（`.cursor-plugin/plugin.json`），但在 Cursor 中安装尚未验证。

### OpenCode

在 `opencode.json`（全局或项目内）中添加插件，然后重启 OpenCode：

```json
{
  "plugin": ["agents-context-router@git+https://github.com/runkids/agents-context-router.git"]
}
```

OpenCode 2.x 也接受 `plugins` 键。该插件只向 OpenCode 原生的 `skill` 工具注册 skill，不添加工具、命令或提示词。如需加载本地检出，请改为填写仓库目录的绝对路径。

### 其他兼容 skill 的 Agent

使用 [Vercel Skills CLI](https://github.com/vercel-labs/skills) 安装：

```bash
npx skills add runkids/agents-context-router
```

</details>

<details>
<summary>更新已安装的版本</summary>

## 版本

包、原生插件、skill 和附带的 router 共用同一版本。正式版本会有 Git tag 和[发行说明](https://github.com/runkids/agents-context-router/releases)。贡献与发布流程请参阅[发布指南](docs/releasing.md)。

复制到项目的 router 会保留来源版本，可用 `python3 scripts/ai-context.py --version` 查询；更新 skill 不会替换已有副本。`--help` 会列出命令和选项。

marketplace 清单、已安装的插件和已复制到项目的 router 需要分别更新。更新插件：

```bash
# Claude Code（更新后重启会话）
claude plugin marketplace update agents-context-router
claude plugin update agents-context-router@agents-context-router

# Codex
codex plugin marketplace upgrade agents-context-router
codex plugin list
```

如果 `codex plugin list` 仍显示旧版本，请再运行一次 `codex plugin add agents-context-router@agents-context-router`。这些命令已在 Claude Code 2.1.358 和 Codex CLI 0.180.0 上运行过，当时插件已是最新版本；从旧版本更新的情况尚未验证。

</details>

## 使用

在 Agent 文档已经膨胀的仓库中，告诉你的编程 Agent：

> “我们的 `AGENTS.md` 太大了。请把它拆成精简的共用规则和按任务加载的 wiki topic。”

Skill 会先测量现有上下文，再整理文档、配置路由并检查结果。它也会处理与 `AGENTS.md` 重叠的 `CLAUDE.md` 规则，并以原语言保留里程碑记录。

整理完成后，可在该仓库中运行：

```bash
python3 scripts/ai-context.py list
python3 scripts/ai-context.py --find E_CAPTCHA
python3 scripts/ai-context.py debugging
python3 scripts/ai-context.py check
```

只知道错误码或符号时，可用 `--find E_CAPTCHA` 在路由选中的行中按字面搜索，区分大小写。结果按目录顺序列出每个匹配的 topic，每个只显示第一次匹配的位置和最近的标题，例如 `debugging  wiki/debugging.md:16  Failure codes`。正文需另行加载。无匹配时不输出内容，退出码为 0。来源文件或挂载无法读取时不输出部分结果，退出码为 1。

`check` 验证结构，不保证事实正确或符合政策。特定任务的经验留在 topic；只有每个任务都需要的规则才放进 kernel。生成的维护手册说明证据与状态标注、回查原始来源，以及针对变更主张的审查。

<details>
<summary>自动化工具的 JSON 输出</summary>

```bash
python3 scripts/ai-context.py list --json
python3 scripts/ai-context.py check --json
```

`list --json` 和 `check --json` 输出一个 JSON 对象，包含 `schemaVersion`（当前为 1）、`version`、`ok`、`topics` 和 `problems`；只要外层根目录或任一挂载根有问题（使用 `--strict` 时有警告也算），`ok` 就是 false；`check` 将每个挂载根的问题放在其 `mounts` 项中，而不是顶层 `problems`。使用方应拒绝不认识的 schema version：新增字段时仍为 1，不兼容的变更会提升版本号。配置无法加载或验证时不输出 JSON，消息写到 stderr，退出状态为 1。

- `check` 额外包含 `warnings`、`rootInstructions`（`path`、`bytes`、`cap`）和 `mounts`。每个 topic 有 `name`、`description`、`bytes`、`cap` 和 `sources`（`path`，指定章节时还有 `heading`）。
- `mounts` 的每一项包含该挂载根的 `mount`、`root`、`rootInstructions`、`topics`、`problems` 和 `warnings`。`root` 相对于外层根目录，其中的 `file` 相对于挂载根目录。
- `list` 的 topic 有 `name` 和 `description`，挂载的 topic 还有 `mount` 和 `root`。`notices` 列出根目录不存在的挂载的 `mount` 和 `message`。
- 每个 problem 有 `kind`（`budget`、`source`、`root`、`unlisted`、`orphan`、`link`、`mount` 或 `config`）和 `message`，适用时还有 `topic`、`file` 或 `mount`；只有 `link` problem 有 `line`。
- 每个 warning 结构相同，`kind` 为 `age`、`path` 或 `repeat`。
- 文件或 topic 无法读取时，`bytes` 为 `null`。无法加载的挂载 `rootInstructions` 为 `null`，根目录无法解析时 `root` 也为 `null`。

</details>

<details>
<summary>检查、配置与多个 topic 的加载方式</summary>

`list` 显示可用 topic。指定 topic 名称后，脚本只会输出映射的内容，并标注来源路径。`check` 会验证路由配置和所设上限，也会检查每个根目录的 `rootInstructions`（默认为 `AGENTS.md`）中的 Markdown 相对链接和图片。目标路径以该文件所在的目录为基准，必须指向同一根目录内的文件。例外：如果外层根目录的 `rootInstructions` 解析到仓库之外，`check` 会接受该文件，但不检查其中的链接。

也可以在仓库外安装一份共用脚本，无需在仓库内保留 `scripts/` 目录：

```bash
AI_CONTEXT_ROOT=/work/repo AI_CONTEXT_CONFIG=/work/settings/router.json \
  python3 /opt/tools/ai-context.py check
```

`list` 和 topic 命令也应使用相同的环境，并将其记录在核心规则的上下文加载命令和验证 hook 中。未指定覆盖值时，根目录是脚本所在目录的上一级，配置文件是 `<root>/wiki/ai-context.json`。通过 `scripts/` 目录之外的符号链接运行时（例如指向 `/work/repo/scripts/ai-context.py` 的 `~/.local/bin/ai-context`），如果链接所在目录的上一级没有 `wiki/ai-context.json`，且未设置 `AI_CONTEXT_CONFIG`，则以链接目标所在目录的上一级作为根目录。只有原本会因缺少配置而失败的运行才会改变；`scripts/` 目录内的符号链接视为该仓库的副本，保留链接自身的根目录。仅指定 `AI_CONTEXT_ROOT` 会选用该仓库的默认配置；仅指定 `AI_CONTEXT_CONFIG` 则保留从脚本位置推导的根目录。覆盖值为空或未设置时使用默认值。设置 `AI_CONTEXT_LOG=<file>` 后，每请求一个 topic 就向本地文件追加一行 JSON（`time`、`root`、`topic`、`bytes`）；被 `--dedupe` 去掉的 topic 其 `bytes` 为 0。`list`、`--find`、`check`、`--version` 和失败的运行不写入任何内容；文件无法写入时只向 stderr 输出一行，topic 仍照常输出。文件所在目录必须已存在，相对路径从调用时的当前工作目录解析。写入失败可能留下不完整的行，读取方应跳过无法解析的行。

这两个路径都会规范化。显式指定的相对路径分别基于命令调用时的当前工作目录解析：在 `/work` 中，将根目录设为 `repo`、配置设为 `settings/router.json`，会选用 `/work/repo` 和 `/work/settings/router.json`。即使配置文件在仓库外，JSON 内的相对路径仍基于选定的根目录解析。脚本不会展开 `~` 或 shell 变量；请使用绝对路径，或让 shell 展开它们。

有意保留的未路由文件例外应放在 `"unrouted"` 中，使用精确路径或 fnmatch glob，并为每项提供理由。例如，`"projects/*/AGENTS.md": "Agents load these scoped instructions by cwd."` 会豁免这些文件。匹配区分大小写，键中的反斜杠会规范化为 `/`。`*`、`?` 和方括号字符类遵循 Python fnmatch 语义：`*` 可以跨越 `/`，因此该示例也会匹配 `projects/team/api/AGENTS.md`；`**` 没有特殊的递归含义。无论文件是否存在，键既匹配自身，也作为模式参与匹配：`wiki/file[1].md` 会同时豁免自身和 `wiki/file1.md`。使用 `wiki/file[[]1].md` 可豁免带有字面方括号的文件名，而不会同时豁免 `wiki/file1.md`。未匹配到的未路由文件仍会导致 `check` 失败。

对于 OKF 格式的 wiki，可在配置顶层设置 `"okfReservedPages": true`，让 `check` 不再把保留页面 `index.md` 和 `log.md`（名称精确匹配，位于 wiki 下任意层级）报告为孤立页面。这些页面中的链接仍会检查。默认值为 `false`。

如需不会让 `check` 失败的警告，可在根目录配置顶层添加 `"warnings"` 对象：`"warnings": {"sourceMaxAgeDays": 90, "backtickedPaths": true, "repeatedLines": true}`。缺少某个键时，对应警告关闭。`sourceMaxAgeDays` 对超过指定天数未修改的路由源文件发出警告；clone 或 CI checkout 会重置修改时间，因此它更适合长期使用的工作副本。`backtickedPaths` 对内核或路由章节中用反引号包裹、从根目录解析后指向根目录内但不存在的路径（如 `` `docs/run.md` ``）发出警告；只有不含空白、glob 字符、`<`、`#`、`:` 或 `$`，不是绝对路径或以 `~` 开头，并且以 `.md` 或 `/` 结尾、或含 `/` 且带扩展名的片段才算路径；以 `/` 结尾的片段必须是目录。`repeatedLines` 对在内核和路由源中两个或以上文件里出现、长度至少 30 个字符的行发出警告，比较时忽略大小写、空白和列表标记；重复按物理文件计算，因此同一文件被路由进两个主题（整份或按标题），或经符号链接、硬链接引用，都不算重复；作为源被路由的内核也算同一个文件。除非 `stripFrontmatter` 将其去掉，frontmatter 行也会参与比较。跳过 `#` 标题、以 `|` 开头的行、只由 `=`、`-`、`*`、`_` 和空格组成的行（Setext 下划线和分隔线）以及代码围栏，因此重复的 Setext 标题文字或不带 `|` 的表格行仍可能被报告。`check` 在该根目录的 `FAIL` 行之后以 `WARN` 行输出这些警告，退出状态仍为 0，最后的摘要形如 `ok, 2 warning(s)` 或 `1 problem(s), 2 warning(s)`；`check --strict` 在存在任何警告时以 1 退出，没有问题时摘要只是 `2 warning(s)`。有挂载根时，最后一行附上警告总数，如 `1 root(s) failed, 2 warning(s)`。每个挂载根使用自己配置中的 `warnings`。

另有四个警告，设为 `true` 即可开启。`shadowedInstructions` 会报告根指令文件旁边、可能被 agent 取代读取的 `CLAUDE.md`、`.claude/CLAUDE.md`、`CLAUDE.local.md` 或 `AGENTS.override.md`；在 Claude 的文件中用 `@AGENTS.md` 导入根指令文件，或在 `"unrouted"` 中添加附理由的条目，即可消除。Codex 不会展开导入，因此 `AGENTS.override.md` 即使有导入仍会报告。`importedFiles` 会列出根指令文件以 `@file` 导入的每个根目录内文件及其大小，因为字节预算只计算根指令文件本身。`unknownKeys` 会指出 router 忽略的配置键（如 `budgets.defaultTopicMaxByte`），并建议相近的已知键。`routerTopics` 会报告 router 文件（默认为 `wiki/README.md`）中没有以反引号列出名称的 topic。

对于不含指令的大型目录树，例如生成的输出或证据转储，可用 `"skipDirs": ["projects/*/artifacts"]`（默认 `[]`）让 `check` 不再遍历它们。每项是相对仓库的目录精确路径或区分大小写的 fnmatch glob，匹配方式与 `"unrouted"` 的键相同（`*` 可跨越 `/`）。`check` 不会进入匹配的目录，因此除非页面列为 topic 的来源或用作根指令文件或 router 索引，这些页面不会参与孤立页面、indexed 和链接检查。每个根目录的 wiki 都会被遍历，但挂载目录树从外层扫描中排除，并接受独立检查。

一次加载多个 topic 时，可用 `python3 scripts/ai-context.py --dedupe <topic> <topic>` 让完全相同的来源只输出一次，保留首次出现的位置与来源标注。默认输出、单个 topic 的输出，以及 `check` 对每个 topic 的独立上限都不变。细节与限制见[英文说明](README.md#combining-topics-without-repeating-exact-sources)。

在 topic 参数前加上 `--preview --json`，例如 `python3 scripts/ai-context.py --preview --json --dedupe a b`，即可查看一次请求会加载什么。`bytes` 是完整输出的 UTF-8 字节数，包含挂载路径、分隔内容和末尾换行；去掉 `--dedupe` 则会把重复的来源也计算在内。`topics` 保留请求的顺序和重复项。每个 topic 有 `name` 和 `sources`，每个来源包含显示的 `path`、指定标题时才有的 `heading`、原文件中的 `startLine` 和 `endLine`（从 1 开始计数，首尾两行都包含在内；正文为空时两者均为 null），以及表示是否因 `--dedupe` 而省略的 `omitted`。预览不输出正文，也不写入 `AI_CONTEXT_LOG`；只要有一个请求的来源失败，就不输出 JSON。如果 `--preview` 和 `--json` 都是本地 topic 名，则按常规方式加载它们。

</details>

<details>
<summary>挂载已有 router</summary>

## 已有的 router 目录树

要使用项目内已经存在的独立 router，请在选中的外层配置中添加此字段：

```json
"mounts": {
  "kb": { "root": "modules/kb-core" }
}
```

内层配置默认为 `wiki/ai-context.json`；可选的 `"config": "context/router.json"` 可选择该根目录内的其他配置。使用项目选定的脚本和环境：

```bash
python3 scripts/ai-context.py list
python3 scripts/ai-context.py build-deploy kb/guide
python3 scripts/ai-context.py check
```

`list` 会追加带有 `[modules/kb-core]` 来源的 `kb/guide`，输出注释使用相对外层根目录的来源路径。模块保留不带前缀的 `guide`，以及自己的配置、指令和索引。外层表格只列本地 topic，挂载 topic 用 `list` 发现。`check` 分别使用每个根目录自己的发现规则、字节上限、孤立页面／history／indexed／链接规则和例外。topic 按根目录原生渲染的字节数计量，包含原生来源注释；更长的挂载显示路径不会增加模块的计量值。kernel 文本计量保留首尾空白。超限时拆分 topic，不提高上限。

挂载名必须是单一路径段，不含斜杠、反斜杠、空白、控制字符、`.` 或 `..`；即使不可用，`kb/` 仍会保留，禁止与本地 topic 冲突。本地 `kb` 和内层 `ops/guide` 仍然有效。解析符号链接后，挂载根目录必须严格位于外层根目录之下；配置、指令、来源、相对链接和扫描都不能越过自己的根目录。允许内部的绝对路径和别名。相对 root 以选中的外层根目录为基准，配置和文档以内层根目录为基准，与 cwd、配置文件位置无关；不展开 `~` 或变量。内层 `mounts` 必须省略或为空。只读取已有数据，不获取模块，也不执行模块脚本。

外层的孤立页面／indexed／wiki 链接自动扫描会排除挂载的物理目录树及别名，即使模块位于外层 wiki 中或内层配置无效。显式指定的外层来源与 router 索引仍会检查。内部根目录缺失时，`list` 输出一条带路径的 `NOTICE`，没有其他错误则返回状态0；`check` 和请求该挂载 topic 都会失败。无效声明／配置、越界目录和嵌套挂载是错误，但 list/check 会继续处理健康条目。topic 请求只读取所选挂载配置，所有名称和正文成功前不输出任何内容。check 最后只给出一个 `ok` 或失败根目录数。

省略 mounts 或使用空对象可保留原有单根目录行为；需要挂载时，将[挂载手册](skills/agents-context-router/assets/wiki-ai-context-mounts.md)加入本地的 `ai-context-mounts` topic。旧的脚本副本需要比较本地修改后主动更新，更新已安装 skill 不会自动替换它们。保留项目配置和文档，用 `--version` 确认所选副本。

</details>

## 仓库结构

```text
AGENTS.md                 每次加载的规则和 topic 索引
wiki/ai-context.json      topic 与文档的映射
scripts/ai-context.py     输出 topic 并检查文档
wiki/<topic>.md           任务指南和操作手册
wiki/history/*.md         不会默认载入上下文的日期记录
wiki/README.md            面向人的 topic 与历史索引
```

脚本只使用 Python 标准库（Python 3.8+）。示例使用 `python3`；在 Windows 上请改用 `python` 或 `py -3`。skill 会在安装 router 时选择合适的命令。标题引用必须精确匹配；标题缺失或重复时检查会失败，避免重命名后悄悄加载错误内容。

<details>
<summary>Frontmatter 与链接压缩</summary>

在指定标题的来源上设置 `"frontmatter": true`，标题选择才会跳过文档开头已闭合的 frontmatter（从 `---` 到 `---` 或 `...`），但不验证 YAML 是否有效。省略或设为 `false`（且未设置 `stripFrontmatter`）时，frontmatter 中的标题仍会参与匹配。整页来源保留 frontmatter；没有闭合分隔符时，开头的 `---` 按普通 Markdown 处理。精确边界规则见维护指南。这不是 OKF 验证器，也不会额外输出元数据。

若要让页面元数据不进入输出和字节预算，可在来源上设置 `"stripFrontmatter": true`，或在配置顶层设置一次，作为所有来源的默认值（来源上的值优先）。整页来源会从输出中去掉开头已闭合的 frontmatter，指定标题的来源则像 `"frontmatter": true` 一样跳过它。省略或设为 `false` 时不做任何改变；未闭合的 frontmatter 保持原样。`check` 按去除后的输出计算字节数。

如果主题页面用“文本即根目录路径”的链接列出路径（例如 `[docs/run.md](../docs/run.md)`），可在配置顶层设置 `"compactPathLinks": true`，让每个链接只输出一次，写成 `` `docs/run.md` ``。只有解析器识别为链接的普通相对路径会改变；其他链接、代码和页面本身保持不变。`check` 仍会验证所有链接，并按压缩后的输出计算字节预算。默认值为 `false`。挂载主题输出的精简路径相对于外层根目录，但各挂载的预算仍按其自身的原生路径计算。

主题可以省略 `description`，此时 `list` 会显示第一个来源页面 frontmatter 中的单行 `description:`。它读取无引号、单引号或使用 JSON 转义的双引号值，其他写法显示为空。请先升级读取该配置的每个路由器副本，包括挂载它的外层路由器。

</details>

## 参与贡献

欢迎提交 Issue 和 Pull Request。Skill 工作流程和 eval 提示词位于 [`skills/agents-context-router/`](skills/agents-context-router/)。

维护用的 `agents-context-router-code-review` 和 `agents-context-router-release` 由 Skillshare project mode 管理。运行 `skillshare install -p`、`skillshare sync -p` 即可同步到 `universal` 和 `claude`；详见 [review 指南](docs/review.md)和[发布指南](docs/releasing.md)。这两个 skill 不包含在对外发布的 router skill 中。

## 许可证

MIT

---

如果它帮你减少了 Agent 的上下文负担，欢迎点个 ⭐，让更多开发者发现这个项目。
