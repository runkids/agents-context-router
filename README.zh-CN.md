# agents-context-router

[English](README.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | **简体中文** | [繁體中文](README.zh-TW.md)

**共用规则留在 `AGENTS.md`，做什么任务就读什么指南。**

`agents-context-router` 可以把臃肿的 `AGENTS.md` 整理成精简的共用规则，以及按任务加载的 wiki topic。轻量级 Python 脚本只输出选中的 topic；历史记录保留在仓库中，不会默认进入每次任务的上下文。

![出现 E_CAPTCHA 时，Agent 读取共用规则和 debugging，共计 3,494 B。](assets/task-context.svg)

在[示例项目](evals/fixtures/routed/)中，查询开发端口只需要共用规则（2,704 B）。处理 `E_CAPTCHA` 时，Agent 选择 `debugging`，找到暂停抓取该港口的操作步骤（合计 3,494 B）。如果还要规划回滚，则再读取 `build-deploy`（合计 4,048 B）。

以上是 `check` 列出的文件和 topic 大小之和。Skill 会选三个实际任务，比较整理前后读取的文档字节数。实际 token 用量取决于客户端。若指令很短且适用于每个任务，保留原样即可。

## 功能

- 测量拆分前后每次都会加载的指令文件大小。
- 将内容分类为共用规则、任务 topic、历史记录和面向人的文档。
- 通过 `wiki/ai-context.json` 将 topic 映射到完整文件或精确的 Markdown 标题。
- 内置无额外依赖的 `scripts/ai-context.py`，支持 `list`、`--find`、topic 输出和 `check`。
- 检查字节数上限、缺失或重复的标题、未列出的 topic，以及未被路由的 wiki／history 文件。
- 在仓库内添加维护指南，方便移除 skill 后继续维护路由结构。

默认上限为根指令文件 8 KiB、每个 topic 16 KiB。topic 超限时应拆分，而不是调高上限。

从 0.x 升级时，请先阅读[迁移指南](skills/agents-context-router/references/migration.md)。每次运行只使用一个项目根目录，Markdown 链接需单独检查。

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

请从 `$` 菜单手动启动 Skill。日常任务仍可直接根据项目的 `AGENTS.md` 对照表加载 topic。其他客户端对手动触发的支持可能有所不同。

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
pi install npm:agents-context-router
```

此命令跟随已发布的版本更新，下一条命令则跟随默认分支更新。请只保留其中一个。如需从 Git 切换，请先运行上面的 npm 命令，成功后再运行 `pi remove git:github.com/runkids/agents-context-router`。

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

请手动启动 Skill。在 Codex 中输入 `$` 并选择 **agents-context-router**。使用 Claude Code 插件时，输入 `/agents-context-router:agents-context-router`。然后加上你的需求，例如下面这段话。

> “我们的 `AGENTS.md` 太大了。请把它拆成精简的共用规则和按任务加载的 wiki topic。”

Skill 会先测量现有上下文，再整理文档、配置路由并检查结果。它也会处理与 `AGENTS.md` 重叠的 `CLAUDE.md` 规则，并以原语言保留里程碑记录。

新项目默认只用 `AGENTS.md`。已有的 Claude 专属指令会保留，只有 Claude Code 无法直接读取共享规则时，才补充导入指令。

从项目根目录运行以下命令。在 `wiki/` 下可运行 `python3 ../scripts/ai-context.py list`。任务明确时直接加载对应的 topic。

```bash
python3 scripts/ai-context.py list
python3 scripts/ai-context.py --find E_CAPTCHA
python3 scripts/ai-context.py debugging
python3 scripts/ai-context.py check
```

只知道错误码或符号时，可用 `--find E_CAPTCHA` 在路由选中的行中按字面搜索，区分大小写。结果按目录顺序列出每个匹配的 topic，每个只显示第一次匹配的位置和最近的标题，例如 `debugging  wiki/debugging.md:16  Failure codes`。正文需另行加载。无匹配时不输出内容，退出码为 0。来源文件无法读取时不输出部分结果，退出码为 1。

`--suggest "worker failure rollback"` 只列出推荐，可用 topic 的 `aliases` 补充跨语言关键词。要省去一次模型选题，先在本地执行 `--pack --suggest "worker failure rollback" --budget 8000`，再将共享规则、任务和 stdout 一起发送给模型。没有推荐时请确认共享规则是否足够。超出预算会失败，不输出部分内容。

在 topic 的 `sources` 旁加入 `"required": ["make rollback ENV=prod"]`，让 `check` 和 `--pack` 验证必要文本。用 `--diff HEAD` 比较其他变化。详见[评测方法](evals/benchmark.md)。

`audit` 沿用 `check` 的退出码，另列出只有标题的主题、重复加载核心指令的来源、未覆盖的标题、每条例外命中的路径、剩余预算和文档复查提示。在 `--find`、`--suggest` 或 `--pack` 命令末尾加上 `--explain`，即可从 stderr 查看所有命中位置、推荐依据或每个来源的实际成本。推荐会做 Unicode NFC 规范化，精确搜索仍匹配原文。还会提示已路由的 `AGENTS.md` 旁的覆盖文件，以及合并段落时可能失效或改变目标的引用链接。

空 topic 会导致检查和加载失败。移动章节前后要比较实际输出。例如，将回滚步骤从 `## Deploy` 移到同级的 `## Recovery` 后，只选择 `Deploy` 的 topic 会漏掉这些步骤，`check` 仍可能通过。

`check` 验证结构，不保证事实正确或符合政策。特定任务的经验留在 topic；只有每个任务都需要的规则才放进 kernel。生成的维护手册说明证据与状态标注、回查原始来源，以及针对变更主张的审查。

## 仓库结构

**已经有 `docs/` 目录？** 原有文档保留在原处，新指南默认放在 `wiki/`。例如只需要部署手册的回滚步骤，在 topic 的 `sources` 中加入 `{"path": "docs/deploy.md", "heading": "Rollback"}`，就能直接读取该章节。

如果希望 `check` 找出整个 `docs/` 中尚未纳入路由的页面，再将 `wikiDir` 设为 `docs`。此时默认索引和历史目录会改为 `docs/README.md` 和 `docs/history/`。要沿用其他位置，请分别指定 `routerFile` 和 `historyDir`。配置文件仍默认为 `wiki/ai-context.json`。详见 [OKF 示例](skills/agents-context-router/references/okf.md)。

```text
AGENTS.md                 每次加载的规则和 topic 索引
wiki/ai-context.json      topic 与文档的映射
scripts/ai-context.py     输出 topic 并检查文档
wiki/<topic>.md           任务指南和操作手册
wiki/history/*.md         不会默认载入上下文的日期记录
wiki/README.md            Wiki 导航和历史索引，最新 topic 由 list 列出
```

脚本只使用 Python 标准库（Python 3.8+）。示例使用 `python3`；在 Windows 上请改用 `python` 或 `py -3`。skill 会在安装 router 时选择合适的命令。标题引用必须精确匹配；标题缺失或重复时检查会失败，避免重命名后悄悄加载错误内容。

## 参与贡献

**新功能的收益要足以抵消它给核心流程增加的复杂度。** 请参阅[贡献指南](CONTRIBUTING.md)，了解我们如何评估提案，以及如何报告问题和提交修改。

维护用的 `agents-context-router-code-review` 和 `agents-context-router-release` 由 Skillshare project mode 管理。运行 `skillshare install -p`、`skillshare sync -p` 即可同步到 `universal` 和 `claude`；详见 [review 指南](docs/review.md)和[发布指南](docs/releasing.md)。这两个 skill 不包含在对外发布的 router skill 中。

## 许可证

MIT

---

如果它帮你减少了 Agent 的上下文负担，欢迎点个 ⭐，让更多开发者发现这个项目。
