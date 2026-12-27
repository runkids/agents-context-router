# agents-context-router

[English](README.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | [简体中文](README.zh-CN.md) | **繁體中文**

讓 Agent 指令保持精簡，只在任務需要時載入專案資料。

`agents-context-router` 能把臃腫的 `AGENTS.md` 整理成精簡的共用規則，以及依任務載入的 wiki topic。輕量的 Python 腳本只輸出選定的 topic；歷史紀錄留在 repo 裡，不會預設載入每次任務的 context。

<p align="center">
  <img src="assets/context-router-stars.svg" alt="一顆可愛的小星星把任務引導到合適的專案文件" width="100%">
</p>

## 運作方式

所有任務都需要的規則放在 `AGENTS.md`。操作手冊和參考資料放進 topic 頁面，有日期的紀錄放進 history。Agent 讀取共用規則、選擇相關 topic，再只載入該 topic。

<p align="center">
  <img src="assets/context-router-comic-overload.svg" alt="三格漫畫：Agent 被冗長指令淹沒、找到深藏的規則，接著整理文件" width="100%">
</p>

<p align="center">
  <img src="assets/context-router-comic-routing.svg" alt="三格漫畫：任務經過精簡規則，被引導到符合需求的 wiki topic" width="100%">
</p>

## 功能

- 測量拆分前後，每次都會載入的指令文件大小。
- 將內容分類為共用規則、任務 topic、歷史紀錄和給人看的文件。
- 透過 `wiki/ai-context.json` 將 topic 對應到完整文件或精確的 Markdown 標題。
- 內含零額外依賴的 `scripts/ai-context.py`，支援 `list`、`--find`、topic 輸出和 `check`。
- 檢查位元組數上限、遺失或重複的標題、未列出的 topic，以及未被路由的 wiki／history 文件。
- 在 repo 內加入維護指南，移除 skill 後仍能繼續維護路由。

預設上限是根目錄指令文件 8 KiB、每個 topic 16 KiB。topic 超出上限時應拆分，而不是調高上限。

## 安裝

### Claude Code plugin

在 Claude Code session 中執行：

```text
/plugin marketplace add runkids/agents-context-router
/plugin install agents-context-router@agents-context-router
```

### Codex plugin

加入 repo 裡的 Codex plugin marketplace，再開啟 `/plugins` 安裝 **agents-context-router**：

```bash
codex plugin marketplace add runkids/agents-context-router
codex
```

Codex 預設只讓模型看到 skill 的名稱。請輸入 `$` 並選擇 **agents-context-router**，再寫下需求。若要讓 Codex 依描述自行找到 skill，請執行 `codex features disable omit_skill_descriptions`。

<details>
<summary>其他安裝方式</summary>

### Antigravity

透過 Antigravity CLI 安裝 plugin：

```bash
agy plugin install https://github.com/runkids/agents-context-router
```

根目錄的 `plugin.json` 會提供同一份 skill，不需額外設定。再次執行相同指令即可更新。

### Skillshare

已經在用 [Skillshare](https://github.com/runkids/skillshare) 嗎？可以當作一般 skill 安裝，並同步到所有 target：

```bash
skillshare install runkids/agents-context-router --global
skillshare sync
```

或安裝完整的原生 plugin，和其他 Agent plugin 一起同步到 Claude Code 和 Codex：

```bash
skillshare plugin add runkids/agents-context-router \
  --plugin agents-context-router \
  --target claude --target codex --global
skillshare sync plugins
```

Skillshare 可集中管理完整的原生 plugin，並查看各 Agent 的安裝狀態。請參閱 [plugin 指令指南](https://skillshare.runkids.cc/docs/reference/commands/plugin/)。

### DeepSeek Harness

DeepSeek Harness（`dsh`）可以用 bundle 的形式註冊 skill 目錄，不需要 extension 程式碼。將它加入你使用的 profile（此處為 `web`），然後重新啟動該 profile：

```bash
dsh plugin --profile web add github:runkids/agents-context-router
```

bundle 註冊後，`dsh --profile web --dump-config` 會顯示 `agents-context-router` 層。此行為在預發布版 `@deepseek-ai/dsh` 0.2.2-rc.5 上確認，bundle 格式仍可能變動；尚未在實際工作階段中確認 skill 出現在清單中。

### Pi

Pi 會透過 `package.json` 直接載入 skill，不需要 extension 或啟動 hook。

```bash
pi install git:github.com/runkids/agents-context-router
```

若要固定已發布的版本，在 Git 來源後加上 `@vX.Y.Z`，並將 `vX.Y.Z` 換成已存在的 tag。更新時仍會保留固定的 tag。

### Oh My Pi

Oh My Pi 會讀取 `.omp-plugin/marketplace.json` 中的目錄，並載入同一個 `skills/` 目錄：

```bash
omp plugin marketplace add runkids/agents-context-router
omp plugin install agents-context-router@agents-context-router
```

更新時先重新整理 marketplace，再升級 plugin 並重新啟動 `omp`：

```bash
omp plugin marketplace update agents-context-router
omp plugin upgrade agents-context-router@agents-context-router
```

### Hermes / Kimi Code / Muse

本 repo 還包含其他 Agent 的原生 manifest：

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

Repo 裡也有 Cursor 的 manifest（`.cursor-plugin/plugin.json`），但在 Cursor 安裝的做法尚未驗證。

### OpenCode

在 `opencode.json`（全域或專案內）加入 plugin，然後重新啟動 OpenCode：

```json
{
  "plugin": ["agents-context-router@git+https://github.com/runkids/agents-context-router.git"]
}
```

OpenCode 2.x 也接受 `plugins` 鍵。這個 plugin 只會向 OpenCode 原生的 `skill` 工具註冊 skill，不會新增工具、指令或提示詞。若要載入本機 checkout，請改填 repo 資料夾的絕對路徑。

### 其他支援 skill 的 Agent

使用 [Vercel Skills CLI](https://github.com/vercel-labs/skills) 安裝：

```bash
npx skills add runkids/agents-context-router
```

</details>

<details>
<summary>更新已安裝的版本</summary>

## 版本

套件、原生 plugin、skill 與附帶的 router 共用同一版本。正式版本會有 Git tag 與[發行說明](https://github.com/runkids/agents-context-router/releases)。貢獻與發布流程請參閱[發版指南](docs/releasing.md)。

複製到專案的 router 會保留來源版本，可用 `python3 scripts/ai-context.py --version` 查詢；更新 skill 不會替換既有副本。`--help` 會列出指令與選項。

marketplace 清單、已安裝的 plugin 與已複製到專案的 router 要分開更新。更新 plugin：

```bash
# Claude Code（更新後重新啟動 session）
claude plugin marketplace update agents-context-router
claude plugin update agents-context-router@agents-context-router

# Codex
codex plugin marketplace upgrade agents-context-router
codex plugin list
```

如果 `codex plugin list` 仍顯示舊版本，請再執行一次 `codex plugin add agents-context-router@agents-context-router`。這些指令已在 Claude Code 2.1.358 與 Codex CLI 0.180.0 上執行過，當時 plugin 已是最新版本；從舊版本更新的情況尚未驗證。

</details>

## 使用方式

在 Agent 文件已經很龐大的 repo，告訴你的 coding agent：

>「我們的 `AGENTS.md` 太大了，請拆成精簡的共用規則和依任務載入的 wiki topic。」

Skill 會先測量目前的 context，再整理文件、設定路由並檢查結果。它也會處理和 `AGENTS.md` 重複的 `CLAUDE.md` 規則，並以原本語言保留里程碑紀錄。

整理完成後，可在該 repo 執行：

```bash
python3 scripts/ai-context.py list
python3 scripts/ai-context.py --find E_CAPTCHA
python3 scripts/ai-context.py debugging
python3 scripts/ai-context.py check
```

只知道錯誤碼或符號時，可用 `--find E_CAPTCHA` 在路由選取的行中依字面搜尋，區分大小寫。結果依目錄順序列出每個符合的 topic，每個只顯示首次符合的位置和最近的標題，例如 `debugging  wiki/debugging.md:16  Failure codes`。請另行載入內文。查無結果時沒有輸出，結束碼為 0。無法讀取來源檔案或掛載時不輸出部分結果，結束碼為 1。

`check` 驗證結構，不保證事實正確或符合政策。特定任務的經驗留在 topic；只有每個任務都需要的規則才放進 kernel。產生的維護手冊說明證據與狀態註記、回查原始來源，以及針對變更主張的審查。

<details>
<summary>自動化工具的 JSON 輸出</summary>

```bash
python3 scripts/ai-context.py list --json
python3 scripts/ai-context.py check --json
```

`list --json` 和 `check --json` 輸出一個 JSON 物件，包含 `schemaVersion`（目前為 1）、`version`、`ok`、`topics` 和 `problems`；只要外層根目錄或任一掛載根有問題（使用 `--strict` 時有警告也算），`ok` 就是 false；`check` 將每個掛載根的問題放在其 `mounts` 項目中，而不是頂層 `problems`。使用方應拒絕不認得的 schema version：新增欄位時仍為 1，不相容的變更會提升版本號。設定無法載入或驗證時不輸出 JSON，訊息寫到 stderr，結束狀態為 1。

- `check` 另外包含 `warnings`、`rootInstructions`（`path`、`bytes`、`cap`）和 `mounts`。每個 topic 有 `name`、`description`、`bytes`、`cap` 和 `sources`（`path`，指定章節時還有 `heading`）。
- `mounts` 的每一項包含該掛載根的 `mount`、`root`、`rootInstructions`、`topics`、`problems` 和 `warnings`。`root` 相對於外層根目錄，其中的 `file` 相對於掛載根目錄。
- `list` 的 topic 有 `name` 和 `description`，掛載的 topic 還有 `mount` 和 `root`。`notices` 列出根目錄不存在的掛載的 `mount` 和 `message`。
- 每個 problem 有 `kind`（`budget`、`source`、`root`、`unlisted`、`orphan`、`link`、`mount` 或 `config`）和 `message`，適用時還有 `topic`、`file` 或 `mount`；只有 `link` problem 有 `line`。
- 每個 warning 結構相同，`kind` 為 `age`、`path` 或 `repeat`。
- 檔案或 topic 無法讀取時，`bytes` 為 `null`。無法載入的掛載 `rootInstructions` 為 `null`，根目錄無法解析時 `root` 也為 `null`。

</details>

<details>
<summary>檢查、設定與多個 topic 的載入方式</summary>

`list` 顯示可用的 topic。指定 topic 名稱後，腳本只會輸出對應內容，並標示來源路徑。`check` 會驗證路由和設定的上限，也會檢查每個根目錄的 `rootInstructions`（預設為 `AGENTS.md`）中的 Markdown 相對連結和圖片。目標路徑以該檔案所在的目錄為基準，必須指向同一根目錄內的檔案。例外：如果外層根目錄的 `rootInstructions` 解析到儲存庫之外，`check` 會接受該檔案，但不檢查其中的連結。

也可以在儲存庫外安裝一份共用腳本，不必在儲存庫內保留 `scripts/` 目錄：

```bash
AI_CONTEXT_ROOT=/work/repo AI_CONTEXT_CONFIG=/work/settings/router.json \
  python3 /opt/tools/ai-context.py check
```

`list` 和 topic 指令也應使用相同的環境，並將其記錄在核心規則的 context 載入指令和驗證 hook 中。未指定覆寫值時，根目錄是腳本所在目錄的上一層，設定檔是 `<root>/wiki/ai-context.json`。透過 `scripts/` 目錄之外的符號連結執行時（例如指向 `/work/repo/scripts/ai-context.py` 的 `~/.local/bin/ai-context`），若連結所在目錄的上一層沒有 `wiki/ai-context.json`，且未設定 `AI_CONTEXT_CONFIG`，則以連結目標所在目錄的上一層作為根目錄。只有原本會因缺少設定檔而失敗的執行才會改變；`scripts/` 目錄內的符號連結視為該儲存庫的副本，保留連結本身的根目錄。只指定 `AI_CONTEXT_ROOT` 會選用該儲存庫的預設設定；只指定 `AI_CONTEXT_CONFIG` 則保留從腳本位置推導的根目錄。覆寫值為空或未設定時使用預設值。設定 `AI_CONTEXT_LOG=<file>` 後，每請求一個 topic 就會向本機檔案附加一行 JSON（`time`、`root`、`topic`、`bytes`）；被 `--dedupe` 去掉的 topic 其 `bytes` 為 0。`list`、`--find`、`check`、`--version` 和失敗的執行不會寫入任何內容；檔案無法寫入時只會向 stderr 輸出一行，topic 仍照常輸出。檔案所在目錄必須已存在，相對路徑從呼叫時的目前工作目錄解析。寫入失敗可能留下不完整的行，讀取方應跳過無法解析的行。

這兩個路徑都會正規化。明確指定的相對路徑會各自以呼叫指令時的目前工作目錄為基準解析：在 `/work` 中，將根目錄設為 `repo`、設定檔設為 `settings/router.json`，會選用 `/work/repo` 和 `/work/settings/router.json`。即使設定檔在儲存庫外，JSON 內的相對路徑仍以選定的根目錄為基準解析。腳本不會展開 `~` 或 shell 變數；請使用絕對路徑，或讓 shell 展開它們。

刻意保留的未路由檔案例外應放在 `"unrouted"` 中，使用精確路徑或 fnmatch glob，並為每項提供理由。例如，`"projects/*/AGENTS.md": "Agents load these scoped instructions by cwd."` 會豁免這些檔案。比對區分大小寫，鍵中的反斜線會正規化為 `/`。`*`、`?` 和方括號字元類別遵循 Python fnmatch 語義：`*` 可以跨越 `/`，因此該範例也會符合 `projects/team/api/AGENTS.md`；`**` 沒有特殊的遞迴意義。不論檔案是否存在，鍵既符合自身，也會作為模式參與比對：`wiki/file[1].md` 會同時豁免自身和 `wiki/file1.md`。使用 `wiki/file[[]1].md` 可豁免帶有字面方括號的檔名，而不會同時豁免 `wiki/file1.md`。未符合的未路由檔案仍會導致 `check` 失敗。

對於 OKF 格式的 wiki，可在設定檔頂層設定 `"okfReservedPages": true`，讓 `check` 不再把保留頁面 `index.md` 和 `log.md`（名稱精確比對，位於 wiki 下任意層級）回報為孤立頁面。這些頁面中的連結仍會檢查。預設值為 `false`。

如需不會讓 `check` 失敗的警告，可在根目錄設定檔頂層加入 `"warnings"` 物件：`"warnings": {"sourceMaxAgeDays": 90, "backtickedPaths": true, "repeatedLines": true}`。缺少某個鍵時，對應警告關閉。`sourceMaxAgeDays` 對超過指定天數未修改的路由來源檔案發出警告；clone 或 CI checkout 會重設修改時間，因此它較適合長期使用的工作副本。`backtickedPaths` 對核心或路由章節中以反引號包住、從根目錄解析後指向根目錄內卻不存在的路徑（如 `` `docs/run.md` ``）發出警告；只有不含空白、glob 字元、`<`、`#`、`:` 或 `$`，不是絕對路徑或以 `~` 開頭，並且以 `.md` 或 `/` 結尾、或含 `/` 且帶副檔名的片段才算路徑；以 `/` 結尾的片段必須是目錄。`repeatedLines` 對在核心與路由來源中兩個以上檔案裡出現、長度至少 30 個字元的行發出警告，比對時忽略大小寫、空白和清單標記；重複依實體檔案計算，因此同一檔案被路由進兩個主題（整份或依標題），或經符號連結、硬連結引用，都不算重複；作為來源被路由的核心也算同一個檔案。除非 `stripFrontmatter` 將其去除，frontmatter 行也會參與比對。略過 `#` 標題、以 `|` 開頭的行、只由 `=`、`-`、`*`、`_` 和空格組成的行（Setext 底線和分隔線）以及程式碼圍欄，因此重複的 Setext 標題文字或不帶 `|` 的表格列仍可能被回報。`check` 在該根目錄的 `FAIL` 行之後以 `WARN` 行輸出這些警告，結束狀態仍為 0，最後的摘要形如 `ok, 2 warning(s)` 或 `1 problem(s), 2 warning(s)`；`check --strict` 在有任何警告時以 1 結束，沒有問題時摘要只是 `2 warning(s)`。有掛載根時，最後一行附上警告總數，如 `1 root(s) failed, 2 warning(s)`。每個掛載根使用自己設定中的 `warnings`。

另有四個警告，設為 `true` 即可開啟。`shadowedInstructions` 會回報根指令檔旁邊、可能被 agent 取代讀取的 `CLAUDE.md`、`.claude/CLAUDE.md`、`CLAUDE.local.md` 或 `AGENTS.override.md`；在 Claude 的檔案中用 `@AGENTS.md` 匯入根指令檔，或在 `"unrouted"` 加上附理由的項目，即可消除。Codex 不會展開匯入，因此 `AGENTS.override.md` 即使有匯入仍會回報。`importedFiles` 會列出根指令檔以 `@file` 匯入的每個根目錄內檔案及其大小，因為位元組預算只計算根指令檔本身。`unknownKeys` 會指出 router 忽略的設定鍵（如 `budgets.defaultTopicMaxByte`），並建議相近的已知鍵。`routerTopics` 會回報 router 檔案（預設為 `wiki/README.md`）中沒有以反引號列出名稱的 topic。

對於不含指令的大型目錄樹，例如產生的輸出或證據傾印，可用 `"skipDirs": ["projects/*/artifacts"]`（預設 `[]`）讓 `check` 不再走訪它們。每項是相對儲存庫的目錄精確路徑或區分大小寫的 fnmatch glob，比對方式與 `"unrouted"` 的鍵相同（`*` 可跨越 `/`）。`check` 不會進入符合的目錄，因此除非頁面列為 topic 的來源或用作根指令檔或 router 索引，這些頁面不會參與孤立頁面、indexed 與連結檢查。每個根目錄的 wiki 都會被走訪，但掛載目錄樹會從外層掃描中排除，並接受獨立檢查。

一次載入多個 topic 時，可用 `python3 scripts/ai-context.py --dedupe <topic> <topic>` 讓完全相同的來源只輸出一次，保留第一次出現的位置與來源標示。預設輸出、單一 topic 的輸出，以及 `check` 對每個 topic 的獨立上限都不變。細節與限制見[英文說明](README.md#combining-topics-without-repeating-exact-sources)。

在 topic 參數前加上 `--preview --json`，例如 `python3 scripts/ai-context.py --preview --json --dedupe a b`，即可查看一次請求會載入什麼。`bytes` 是完整輸出的 UTF-8 位元組數，包含掛載路徑、分隔內容和結尾換行；拿掉 `--dedupe` 則會把重複的來源也計算在內。`topics` 保留請求的順序與重複項目。每個 topic 有 `name` 和 `sources`，每個來源包含顯示的 `path`、指定標題時才有的 `heading`、原始檔案中的 `startLine` 和 `endLine`（從 1 開始計數，頭尾兩行都包含在內；內文為空時兩者皆為 null），以及表示是否因 `--dedupe` 而省略的 `omitted`。預覽不輸出內文，也不寫入 `AI_CONTEXT_LOG`；只要有一個請求的來源失敗，就不輸出 JSON。如果 `--preview` 和 `--json` 都是本機 topic 名稱，則照常載入這兩個 topic。

</details>

<details>
<summary>掛載既有 router</summary>

## 既有的 router 目錄樹

要使用專案內已存在的獨立 router，請在選取的外層設定中加入此欄位：

```json
"mounts": {
  "kb": { "root": "modules/kb-core" }
}
```

內層設定預設是 `wiki/ai-context.json`；選用的 `"config": "context/router.json"` 可指定該根目錄內的其他設定。使用專案選定的腳本與環境：

```bash
python3 scripts/ai-context.py list
python3 scripts/ai-context.py build-deploy kb/guide
python3 scripts/ai-context.py check
```

`list` 會附加帶有 `[modules/kb-core]` 來源的 `kb/guide`，輸出註解使用相對外層根目錄的來源路徑。模組保留不帶前綴的 `guide`，以及自己的設定、指令與索引。外層表格只列本地 topic，掛載 topic 用 `list` 探索。`check` 各自使用每個根目錄的探索規則、位元組上限、孤立頁面／history／indexed／連結規則與例外。topic 依根目錄原生渲染的位元組數計量，包含原生來源註解；較長的掛載顯示路徑不會增加模組的計量值。kernel 文字計量保留首尾空白。超限時拆分 topic，不調高上限。

掛載名稱必須是單一路徑段，不含斜線、反斜線、空白、控制字元、`.` 或 `..`；即使無法使用，`kb/` 仍會保留，禁止與本地 topic 衝突。本地 `kb` 和內層 `ops/guide` 仍有效。解析符號連結後，掛載根目錄必須嚴格位於外層根目錄之下；設定、指令、來源、相對連結與掃描都不能越過自己的根目錄。允許內部的絕對路徑與別名。相對 root 以選取的外層根目錄為基準，設定與文件以內層根目錄為基準，與 cwd、設定檔位置無關；不展開 `~` 或變數。內層 `mounts` 必須省略或為空。只讀取既有資料，不取得模組，也不執行模組腳本。

外層的孤立頁面／indexed／wiki 連結自動掃描會排除掛載的實體目錄樹與別名，即使模組位於外層 wiki 中或內層設定無效。明確指定的外層來源與 router 索引仍會檢查。內部根目錄遺失時，`list` 輸出一條帶路徑的 `NOTICE`，沒有其他錯誤則回傳狀態0；`check` 與要求該掛載 topic 都會失敗。無效宣告／設定、越界目錄與巢狀掛載是錯誤，但 list/check 會繼續處理正常項目。topic 要求只讀取選取的掛載設定，所有名稱與本文成功前不輸出任何內容。check 最後只給出一個 `ok` 或失敗根目錄數。

省略 mounts 或使用空物件可保留原有單根目錄行為；需要掛載時，將[掛載手冊](skills/agents-context-router/assets/wiki-ai-context-mounts.md)加入本機的 `ai-context-mounts` topic。舊的腳本副本需要比對本地修改後主動更新，更新已安裝 skill 不會自動取代它們。保留專案設定與文件，用 `--version` 確認選取的副本。

</details>

## Repo 結構

```text
AGENTS.md                 每次載入的規則與 topic 索引
wiki/ai-context.json      topic 與文件的對應表
scripts/ai-context.py     輸出 topic 並檢查文件
wiki/<topic>.md           任務指南和操作手冊
wiki/history/*.md         不會預設載入 context 的日期紀錄
wiki/README.md            給人看的 topic 與歷史索引
```

隨附腳本只使用 Python 標準函式庫（Python 3.8+）。範例使用 `python3`；Windows 請改用 `python` 或 `py -3`。skill 會在安裝 router 時選擇合適的指令。標題引用必須精確比對；若標題不存在或重複，檢查就會失敗，避免標題改名後悄悄載入錯誤內容。

<details>
<summary>Frontmatter 與連結壓縮</summary>

在指定標題的來源上設定 `"frontmatter": true`，標題選取才會略過文件開頭已閉合的 frontmatter（從 `---` 到 `---` 或 `...`），但不驗證 YAML 是否有效。省略或設為 `false`（且未設定 `stripFrontmatter`）時，frontmatter 裡的標題仍會被比對。整頁來源保留 frontmatter；沒有閉合分隔符時，開頭的 `---` 視為一般 Markdown。精確邊界規則見維護指南。這不是 OKF 驗證器，也不會額外輸出中繼資料。

若要讓頁面中繼資料不進入輸出和位元組預算，可在來源上設定 `"stripFrontmatter": true`，或在設定檔頂層設定一次，作為所有來源的預設值（來源上的值優先）。整頁來源會從輸出中移除開頭已閉合的 frontmatter，指定標題的來源則像 `"frontmatter": true` 一樣略過它。省略或設為 `false` 時不做任何改變；未閉合的 frontmatter 保持原樣。`check` 依移除後的輸出計算位元組數。

如果主題頁面用「文字即根目錄路徑」的連結列出路徑（例如 `[docs/run.md](../docs/run.md)`），可在設定檔頂層設定 `"compactPathLinks": true`，讓每個連結只輸出一次，寫成 `` `docs/run.md` ``。只有解析器認定為連結的一般相對路徑會改變；其他連結、程式碼和頁面本身維持不變。`check` 仍會驗證所有連結，並以精簡後的輸出計算位元組預算。預設值為 `false`。掛載主題輸出的精簡路徑相對於外層根目錄，但各掛載的預算仍依其自身的原生路徑計算。

主題可以省略 `description`，此時 `list` 會顯示第一個來源頁面 frontmatter 中的單行 `description:`。它讀取無引號、單引號或使用 JSON 跳脫的雙引號值，其他寫法顯示為空。請先升級讀取該設定的每個路由器副本，包括掛載它的外層路由器。

</details>

## 參與貢獻

歡迎提出 Issue 和 Pull Request。Skill 工作流程和 eval prompts 位於 [`skills/agents-context-router/`](skills/agents-context-router/)。

維護用的 `agents-context-router-code-review` 與 `agents-context-router-release` 由 Skillshare project mode 管理。執行 `skillshare install -p`、`skillshare sync -p` 即可同步到 `universal` 與 `claude`；詳見[review 指南](docs/review.md)與[發版指南](docs/releasing.md)。這兩個 skill 不包含在對外發布的 router skill 中。

## 授權條款

MIT

---

如果它幫你減少 Agent 的 context 負擔，歡迎給 repo 一顆 ⭐，讓更多開發者找到這個專案。
