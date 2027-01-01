# agents-context-router

[English](README.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | [简体中文](README.zh-CN.md) | **繁體中文**

**共用規則留在 `AGENTS.md`，任務指南按需讀取。**

**agents-context-router** 是幫 coding agent 整理專案指令的 Skill。它將操作步驟拆成獨立主題（topic），在 `AGENTS.md` 留下一張任務對照表。

Agent 看表選擇 topic，由本機 Python 腳本輸出對應的檔案或 Markdown 章節。排查 worker 故障時，Agent 可以直接讀取除錯步驟，略過部署手冊和歷史紀錄。

[快速開始](#快速開始) · [安裝](#安裝) · [試跑範例](#試跑範例) · [從 0.x 遷移](skills/agents-context-router/references/migration.md)

![遇到 E_CAPTCHA 時，Agent 讀取共用規則 2,704 B 和 debugging 790 B，合計 3,494 B，其他主題不載入。](assets/task-context.svg)

[範例專案](evals/fixtures/routed/)的 worker 回報 `E_CAPTCHA`。Agent 讀取 [`debugging`](evals/fixtures/routed/wiki/debugging.md)，得知應先**暫停抓取該港口的資料**。

| 任務 | 額外載入 | 總量 (B) |
| --- | --- | ---: |
| 查詢開發用連接埠 | 無 | 2,704 |
| Worker 出現 `E_CAPTCHA` | `debugging` | 3,494 |
| 排查故障並規劃回滾 | `debugging` + `build-deploy` | 4,048 |

表格加總 `check` 列出的共用規則與選定 topic 的位元組數。實際 token 用量還會受到用戶端和其他讀取內容影響。

## 快速開始

如果 Agent 每次改一行程式都得先讀完操作手冊、參考表和專案歷史，就適合用這個 Skill。如果指令已經很短、每條規則也都適用於所有任務，保留原樣即可。

[安裝 Skill](#安裝) 後，請手動啟動。在 Codex 輸入 `$` 並選擇 **agents-context-router**。使用 Claude Code 外掛時，輸入 `/agents-context-router:agents-context-router`。接著加上你的需求，例如下面這段話。

> 請用 agents-context-router 檢視我們的 AGENTS.md 和 CLAUDE.md。保留共用規則與不可違反的限制。如果按任務拆分能減少讀取量，就把操作細節整理成 topic，並用三個實際任務比較拆分前後的文件大小。

Skill 會確認各用戶端實際載入的指令，標出衝突，保留 Claude 專用設定和原文歷史紀錄。專案會有自己的路由腳本和[維護手冊](skills/agents-context-router/assets/wiki-ai-context.md)，日後移除 Skill 也能繼續使用。

**已經複製過舊版腳本？** 替換前先看[遷移指南](skills/agents-context-router/references/migration.md)。每次執行處理一個專案根目錄。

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

請從 `$` 選單手動啟動 Skill。日常任務仍可直接依專案的 `AGENTS.md` 對照表載入 topic。其他客戶端對手動觸發的支援可能不同。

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
pi install npm:agents-context-router
```

這個指令會跟著已發布的版本更新，下一個指令則會跟著預設分支更新。請只保留其中一個。若要從 Git 切換，請先執行上面的 npm 指令，成功後再執行 `pi remove git:github.com/runkids/agents-context-router`。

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

## 試跑範例

下載這個 repo 後，從根目錄執行以下指令。只需要 Python 3.8 以上的標準函式庫。Windows 可用 `py -3` 或 `python` 取代 `python3`。

```sh
cd evals/fixtures/routed
python3 scripts/ai-context.py list
python3 scripts/ai-context.py --find E_CAPTCHA
python3 scripts/ai-context.py debugging
python3 scripts/ai-context.py check
```

自己的專案設定完成後，直接在專案根目錄執行上面的 Python 指令。如果目前在 `wiki/`，可執行 `python3 ../scripts/ai-context.py list`。

| 情境 | 用法 |
| --- | --- |
| 任務已經對應到表格中的 topic | 直接載入，例如 `python3 scripts/ai-context.py debugging` |
| 想知道有哪些 topic | `list` 列出名稱與說明 |
| 只有錯誤碼或符號 | `--find E_CAPTCHA` 在已納入路由的內容中定位 |
| 修改了文件 | 執行 `check`，再讀一次受影響的 topic |

`--find` 依字面搜尋，區分大小寫。結果依清單順序列出每個符合的 topic 的第一個位置，例如 `debugging  wiki/debugging.md:16  Failure codes`。內文需另行載入。沒有命中時輸出為空，結束碼為 0。讀取失敗時不會輸出部分結果，結束碼為 1。

`--suggest "worker failure rollback"` 只列出推薦，可用 topic 的 `aliases` 補充跨語言關鍵字。若要省去一次模型選題，先在本機執行 `--pack --suggest "worker failure rollback" --budget 8000`，再把共享規則、任務和 stdout 一起送給模型。沒有推薦時請確認共享規則是否足夠。超出預算會失敗，沒有部分輸出。

在 topic 的 `sources` 旁加入 `"required": ["make rollback ENV=prod"]`，讓 `check` 和 `--pack` 驗證必要文字。用 `--diff HEAD` 比對其他變動。詳見[評測方法](evals/benchmark.md)。

`audit` 沿用 `check` 的退出碼，另列出只有標題的主題、重複載入核心指令的來源、未涵蓋的標題、每條例外命中的路徑、剩餘預算和文件複查提示。在 `--find`、`--suggest` 或 `--pack` 指令最後加上 `--explain`，即可從 stderr 查看所有命中位置、推薦依據或每個來源的實際成本。推薦會做 Unicode NFC 正規化，精確搜尋仍比對原文。也會提示已路由的 `AGENTS.md` 旁的覆寫檔，以及合併段落時可能失效或改變目標的參照連結。

## 專案裡會有哪些檔案

**已經有 `docs/` 了嗎？** 原有文件留在原處，新指南預設放在 `wiki/`。例如只需要部署手冊的回滾步驟，在 topic 的 `sources` 加入 `{"path": "docs/deploy.md", "heading": "Rollback"}`，就能直接讀取該章節。

想讓 `check` 找出整個 `docs/` 裡尚未納入路由的頁面，再把 `wikiDir` 設為 `docs`。此時預設索引和歷史目錄會改為 `docs/README.md` 和 `docs/history/`。若要沿用其他位置，請分別指定 `routerFile` 和 `historyDir`。設定檔仍預設放在 `wiki/ai-context.json`。詳見 [OKF 範例](skills/agents-context-router/references/okf.md)。

| 檔案 | 負責的內容 |
| --- | --- |
| `AGENTS.md` | 共用規則和一張任務對照表 |
| [`wiki/ai-context.json`](evals/fixtures/routed/wiki/ai-context.json) | 每個 topic 對應的檔案或精確的 Markdown 標題 |
| `wiki/<topic>.md` | 操作步驟、範例和特定任務的經驗 |
| `wiki/README.md` | Wiki 導覽及 `wiki/history/` 的歷史索引 |
| `scripts/ai-context.py` | 輸出 topic 和檢查設定的本機腳本 |

### 怎麼避免整理文件時漏掉重要步驟

`check` 會找出空 topic、遺失的檔案、重複或找不到的標題、無效或沒列出的 topic 名稱、沒有路由的頁面，以及漏列的歷史紀錄。預設上限為**共用規則 8 KiB，每個 topic 16 KiB**。Markdown 連結需另外檢查。

**移動章節前後，都要比較實際輸出。** 例如在 `## Deploy` 後面新增同層的 `## Recovery`，原本只選取 `Deploy` 的 topic 就可能漏掉回滾步驟。標題還在，`check` 仍可能通過。把兩段都納入路由，或將 Recovery 改為子標題，再確認輸出裡看得到完整流程。

## 參與貢獻

**新功能帶來的效益要足以抵銷核心流程增加的複雜度。** 歡迎參考[貢獻指南](CONTRIBUTING.md)，了解我們如何評估提案、回報問題與提交修改。

維護用的 `agents-context-router-code-review` 與 `agents-context-router-release` 由 Skillshare project mode 管理。執行 `skillshare install -p`、`skillshare sync -p` 即可同步到 `universal` 與 `claude`；詳見[review 指南](docs/review.md)與[發版指南](docs/releasing.md)。這兩個 skill 不包含在對外發布的 router skill 中。

## 授權條款

MIT

---

如果它幫你減少 Agent 的 context 負擔，歡迎給 repo 一顆 ⭐，讓更多開發者找到這個專案。
