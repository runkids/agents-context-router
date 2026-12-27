# agents-context-router

[English](README.md) | **日本語** | [한국어](README.ko.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md)

エージェント向けの指示は短く。プロジェクトの詳細は、必要なタスクでだけ読み込みます。

`agents-context-router` は、肥大化した `AGENTS.md` を小さな共通ルールとタスク別の wiki トピックに整理するスキルです。軽量な Python スクリプトで選んだトピックだけを表示し、履歴は毎回のコンテキストに含めずに保管できます。

<p align="center">
  <img src="assets/context-router-stars.svg" alt="小さな星のルーターがタスクに合ったドキュメントへ案内する" width="100%">
</p>

## 仕組み

すべてのタスクに必要なルールは `AGENTS.md` に残します。手順書やリファレンスはトピックページへ、日付付きの記録は履歴へ移します。エージェントは共通ルールを読んで該当トピックを選び、その内容だけを読み込みます。

<p align="center">
  <img src="assets/context-router-comic-overload.svg" alt="長い指示ファイルに困るエージェントが、埋もれたルールを見つけてドキュメントを整理する3コマ漫画" width="100%">
</p>

<p align="center">
  <img src="assets/context-router-comic-routing.svg" alt="タスクが小さな共通ルールから該当するwikiトピックへ案内される3コマ漫画" width="100%">
</p>

## できること

- 常時読み込まれる指示ファイルの分割前後のサイズを計測。
- 内容を共通ルール、タスク別トピック、履歴、人向けドキュメントに分類。
- `wiki/ai-context.json` で、トピックとファイル全体または正確な見出しを対応付け。
- 依存関係のない `scripts/ai-context.py` を同梱。`list`、`--find`、トピック表示、`check` に対応。
- バイト数の上限、見出しの欠落や重複、一覧にないトピック、参照されない wiki／履歴ファイルを検査。
- スキルを削除した後もルーターを保守できるよう、リポジトリ内のガイドを追加。

標準の上限はルート指示ファイルが 8 KiB、各トピックが 16 KiB です。トピックが大きくなったら上限を上げずに分割します。

## インストール

### Claude Code プラグイン

Claude Code のセッション内で実行します。

```text
/plugin marketplace add runkids/agents-context-router
/plugin install agents-context-router@agents-context-router
```

### Codex プラグイン

Codex のマーケットプレイスを追加し、`/plugins` を開いて **agents-context-router** をインストールします。

```bash
codex plugin marketplace add runkids/agents-context-router
codex
```

Codex は既定ではスキルの名前だけをモデルに渡します。`$` を入力して **agents-context-router** を選び、続けて依頼を書いてください。説明文から Codex にスキルを見つけさせるには、`codex features disable omit_skill_descriptions` を実行します。

<details>
<summary>その他のインストール方法</summary>

### Antigravity

Antigravity CLI でプラグインをインストールします。

```bash
agy plugin install https://github.com/runkids/agents-context-router
```

ルートの `plugin.json` が同じスキルを公開するため、追加設定は不要です。同じコマンドを再実行すると更新できます。

### Skillshare

[Skillshare](https://github.com/runkids/skillshare) を使っていますか？通常のスキルとしてインストールし、すべてのターゲットへ同期できます。

```bash
skillshare install runkids/agents-context-router --global
skillshare sync
```

または、完全なネイティブプラグインとして、ほかのエージェント用プラグインと一緒に Claude Code と Codex へインストールして同期できます。

```bash
skillshare plugin add runkids/agents-context-router \
  --plugin agents-context-router \
  --target claude --target codex --global
skillshare sync plugins
```

Skillshare なら複数のネイティブプラグインをまとめて管理でき、エージェントごとのインストール状況も確認できます。[プラグインのコマンドガイド](https://skillshare.runkids.cc/docs/reference/commands/plugin/)を参照してください。

### DeepSeek Harness

DeepSeek Harness（`dsh`）は拡張コードなしの bundle としてスキルのディレクトリを登録できます。使用する profile（ここでは `web`）に追加し、その profile を再起動します。

```bash
dsh plugin --profile web add github:runkids/agents-context-router
```

bundle が登録されると、`dsh --profile web --dump-config` に `agents-context-router` のレイヤーが表示されます。確認したのはプレリリース版の `@deepseek-ai/dsh` 0.2.2-rc.5 で、bundle の形式は今後変わる可能性があります。実際のセッションでスキルが一覧に出ることはまだ確認していません。

### Pi

Pi は `package.json` からスキルを直接読み込みます。拡張機能や起動フックは不要です。

```bash
pi install git:github.com/runkids/agents-context-router
```

公開済みのバージョンを固定するには、Git ソースの末尾に `@vX.Y.Z` を付け、`vX.Y.Z` を実在するタグに置き換えてください。更新時も固定したタグが維持されます。

### Oh My Pi

Oh My Pi は `.omp-plugin/marketplace.json` のカタログを読み、同じ `skills/` ディレクトリを読み込みます。

```bash
omp plugin marketplace add runkids/agents-context-router
omp plugin install agents-context-router@agents-context-router
```

更新するには、先に marketplace を更新してからプラグインをアップグレードし、`omp` を再起動します。

```bash
omp plugin marketplace update agents-context-router
omp plugin upgrade agents-context-router@agents-context-router
```

### Hermes / Kimi Code / Muse

このリポジトリには、ほかのエージェント向けのネイティブ manifest も入っています。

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

Cursor 用のマニフェスト（`.cursor-plugin/plugin.json`）もリポジトリにありますが、Cursor へのインストールは未確認です。

### OpenCode

`opencode.json`（グローバルまたはプロジェクト内）にプラグインを追加し、OpenCode を再起動します。

```json
{
  "plugin": ["agents-context-router@git+https://github.com/runkids/agents-context-router.git"]
}
```

OpenCode 2.x では `plugins` キーも使えます。このプラグインは OpenCode ネイティブの `skill` ツールにスキルを登録するだけで、ツール、コマンド、プロンプト文は追加しません。チェックアウトを読み込む場合は、代わりにリポジトリフォルダの絶対パスを指定してください。

### その他のスキル対応エージェント

[Vercel Skills CLI](https://github.com/vercel-labs/skills) でスキルとしてインストールできます。

```bash
npx skills add runkids/agents-context-router
```

</details>

<details>
<summary>インストール済みのバージョンを更新</summary>

## バージョン

パッケージ、各ネイティブプラグイン、スキル、付属のルーターは同じバージョンを使います。公開済みバージョンには Git タグと[リリースノート](https://github.com/runkids/agents-context-router/releases)があります。貢献とリリースの手順は[リリースガイド](docs/releasing.md)を参照してください。

プロジェクトにコピーしたルーターは元のバージョンを保持します。`python3 scripts/ai-context.py --version` で確認でき、スキルを更新しても既存のコピーは置き換わりません。`--help` はコマンドとオプションを一覧表示します。

マーケットプレイスのカタログ、インストール済みのプラグイン、プロジェクトにコピー済みのルーターは別々に更新します。プラグインを更新するには:

```bash
# Claude Code（更新後にセッションを再起動）
claude plugin marketplace update agents-context-router
claude plugin update agents-context-router@agents-context-router

# Codex
codex plugin marketplace upgrade agents-context-router
codex plugin list
```

`codex plugin list` に古いバージョンが表示される場合は、`codex plugin add agents-context-router@agents-context-router` をもう一度実行してください。これらのコマンドは Claude Code 2.1.358 と Codex CLI 0.180.0 で、プラグインが最新の状態で実行しました。古いバージョンからの更新は未確認です。

</details>

## 使い方

エージェント向けドキュメントが大きくなったリポジトリで、次のように依頼します。

> 「`AGENTS.md` が大きすぎます。小さな共通ルールとタスク別の wiki トピックに分けてください。」

スキルは現状のコンテキスト量を計測し、ドキュメントを整理してルーターを設定し、結果を検査します。重複した `CLAUDE.md` のルールも整理し、マイルストーン記録は元の言語のまま保管します。

整理後は、そのリポジトリで次のコマンドを使えます。

```bash
python3 scripts/ai-context.py list
python3 scripts/ai-context.py --find E_CAPTCHA
python3 scripts/ai-context.py debugging
python3 scripts/ai-context.py check
```

エラーコードやシンボルしか分からない場合、`--find E_CAPTCHA` でルーティング対象の行だけを、大文字と小文字を区別して文字列検索できます。該当するトピックごとに、最初に一致した位置と直近の見出しを `debugging  wiki/debugging.md:16  Failure codes` のように一覧順で 1 回ずつ表示します。本文は別途読み込んでください。一致しなければ出力なしで終了コード 0、ソースやマウントを読み込めなければ途中の結果を出力せず終了コード 1 になります。

`check` が検証するのは構造であり、事実の正確さやポリシーへの適合ではありません。特定タスクの教訓は topic に置き、すべてのタスクで必要な規則だけを kernel に含めます。生成される保守マニュアルでは、根拠と状態の記録、元資料の確認、変更した記述に絞ったレビューを説明します。

<details>
<summary>自動化用の JSON 出力</summary>

```bash
python3 scripts/ai-context.py list --json
python3 scripts/ai-context.py check --json
```

`list --json` と `check --json` は 1 つの JSON オブジェクトを出力し、`schemaVersion`（現在は 1）、`version`、`ok`、`topics`、`problems` を含みます。外側のルートかいずれかのマウントに問題が 1 つでもあれば（`--strict` では警告でも）`ok` は false です。`check` では、各マウントの問題はトップレベルの `problems` ではなく、その `mounts` の要素に入ります。知らない schema version は拒否してください。フィールドの追加では version 1 のまま、互換性のない変更では番号が上がります。設定を読み込みまたは検証できない場合、JSON は出力されず、メッセージが stderr に出て終了ステータスは 1 です。

- `check` は `warnings`、`rootInstructions`（`path`、`bytes`、`cap`）と `mounts` を追加します。各 topic は `name`、`description`、`bytes`、`cap`、`sources`（`path`、セクション指定なら `heading` も）を持ちます。
- `mounts` の各要素は、そのマウント先の `mount`、`root`、`rootInstructions`、`topics`、`problems`、`warnings` を持ちます。`root` は外側のルートからの相対パスで、その中の `file` はマウント先ルートからの相対パスです。
- `list` の topic は `name` と `description` を持ち、マウントされた topic には `mount` と `root` も付きます。`notices` はルートが存在しないマウントの `mount` と `message` です。
- 各 problem は `kind`（`budget`、`source`、`root`、`unlisted`、`orphan`、`link`、`mount`、`config`）と `message` を持ち、該当する場合は `topic`、`file`、`mount` も付きます。`line` は `link` の problem だけにあります。
- 各 warning も同じ形で、`kind` は `age`、`path`、`repeat` のいずれかです。
- ファイルや topic を読み込めない場合、`bytes` は `null` です。読み込めないマウントは `rootInstructions: null` になり、ルートを解決できなければ `root: null` にもなります。

</details>

<details>
<summary>チェック、設定、複数トピックの読み込み</summary>

`list` は利用できるトピックを表示します。トピック名を指定すると、対応するセクションだけを元ファイルのパス付きで表示します。`check` はルーターと設定された上限を検証します。各ルートの `rootInstructions`（デフォルトは `AGENTS.md`）でも Markdown の相対リンクと画像を検査します。リンク先はそのファイルのあるディレクトリを基準に解決し、同じルート内のファイルである必要があります。ただし、外側のルートの `rootInstructions` がリポジトリ外のファイルに解決される場合、`check` はそのファイルを受け入れますが、リンクは検査しません。

リポジトリ内に `scripts/` ディレクトリを置かず、リポジトリ外にインストールした 1 つのスクリプトを使うこともできます。

```bash
AI_CONTEXT_ROOT=/work/repo AI_CONTEXT_CONFIG=/work/settings/router.json \
  python3 /opt/tools/ai-context.py check
```

`list` とトピックのコマンドでも同じ環境を使い、カーネルのコンテキスト読み込みコマンドと検証フックに記録してください。上書き指定がなければ、ルートはスクリプトの 2 階層上のディレクトリ、設定ファイルは `<root>/wiki/ai-context.json` です。`/work/repo/scripts/ai-context.py` を指す `~/.local/bin/ai-context` のように、`scripts/` ディレクトリの外にあり、リンク側の 2 階層上に `wiki/ai-context.json` がないシンボリックリンクは、`AI_CONTEXT_CONFIG` が未設定ならリンク先の 2 階層上をルートにします。変わるのは設定ファイルがなく失敗していた実行だけで、`scripts/` 内のシンボリックリンクはそのリポジトリのコピーとしてリンク側のルートを維持します。`AI_CONTEXT_ROOT` だけを指定すると、そのリポジトリのデフォルト設定を使います。`AI_CONTEXT_CONFIG` だけなら、スクリプトの位置から求めたルートを維持します。上書き指定が空または未設定の場合はデフォルトを使います。`AI_CONTEXT_LOG=<file>` を指定すると、要求したトピックごとに 1 行の JSON（`time`、`root`、`topic`、`bytes`）をローカルファイルに追記します。`--dedupe` で省かれたトピックの `bytes` は 0 です。`list`、`--find`、`check`、`--version`、失敗した実行は何も書き込みません。書き込めない場合は stderr に 1 行出すだけで、トピックは通常どおり出力されます。ファイルのディレクトリは事前に存在している必要があり、相対パスは実行時のカレントディレクトリから解決されます。書き込みに失敗すると不完全な行が残ることがあるため、読み取り側は解析できない行を読み飛ばしてください。

どちらのパスも正規化されます。明示的に指定した相対パスは、それぞれコマンド実行時のカレントディレクトリを基準に解決されます。`/work` からルートに `repo`、設定に `settings/router.json` を指定すると、`/work/repo` と `/work/settings/router.json` を選びます。外部の設定ファイルを使う場合も、JSON 内の相対パスは選択したルートを基準に解決されます。スクリプトは `~` やシェル変数を展開しません。絶対パスを使うか、シェルで展開してください。

意図的にルーティングしないファイルは、理由を添えて `"unrouted"` に完全一致のパスまたは fnmatch の glob として指定します。たとえば、`"projects/*/AGENTS.md": "Agents load these scoped instructions by cwd."` は該当ファイルを検査対象から除外します。照合では大文字と小文字を区別し、キー内のバックスラッシュは `/` に正規化されます。`*`、`?`、角括弧の文字クラスは Python の fnmatch の仕様に従います。`*` は `/` をまたぐため、この例は `projects/team/api/AGENTS.md` にも一致します。`**` に特別な再帰の意味はありません。ファイルの存在に関係なく、キーは自身に一致し、同時にパターンとしても働きます。`wiki/file[1].md` は自身と `wiki/file1.md` の両方を除外します。`wiki/file1.md` を除外せずに、角括弧を文字どおり含むファイル名を除外するには、`wiki/file[[]1].md` を使います。一致しない未ルーティングのファイルがあれば、引き続き `check` は失敗します。

OKF 形式の wiki では、設定ファイルのトップレベルに `"okfReservedPages": true` を書くと、予約ページの `index.md` と `log.md`（完全一致の名前、wiki 配下の任意の階層）を、孤立ページとして `check` が報告しなくなります。その中のリンクは引き続き検査されます。既定値は `false` です。

`check` を失敗させない警告がほしい場合は、ルートの設定ファイルのトップレベルに `"warnings"` オブジェクトを書きます: `"warnings": {"sourceMaxAgeDays": 90, "backtickedPaths": true, "repeatedLines": true}`。キーがなければその警告は無効です。`sourceMaxAgeDays` は、指定日数より長く更新されていないルーティング先のソースファイルを警告します。clone や CI の checkout では更新日時がリセットされるため、長く使う作業コピーで役に立ちます。`backtickedPaths` は、カーネルやルーティングされたセクション内のバッククォートで囲まれたパス（`` `docs/run.md` `` など）のうち、ルートから解決してルート内を指すのに存在しないものを警告します。パスとみなすのは、空白、glob 文字、`<`、`#`、`:`、`$` を含まず、絶対パスでも `~` 始まりでもなく、`.md` か `/` で終わるか、`/` を含み拡張子を持つものだけです。`/` で終わるものはディレクトリでなければなりません。`repeatedLines` は、カーネルとルーティングされたソースのうち 2 つ以上のファイルに現れる 30 文字以上の行を警告します。大文字小文字、空白、リスト記号は無視します。重複は物理ファイル単位で数えるため、1 つのファイルを 2 つの topic に（ファイル全体でも見出し単位でも）ルーティングしても、シンボリックリンクやハードリンク経由で参照しても重複にはならず、ソースとしてルーティングされたカーネルも 1 つのファイルとして数えます。`stripFrontmatter` で取り除かない限り、frontmatter の行も比較されます。`#` の見出し、`|` で始まる行、`=`・`-`・`*`・`_` と空白だけの行（Setext の下線や区切り線）、コードフェンスは対象外なので、Setext 見出しの本文や `|` のない表の行は重複として報告されることがあります。`check` はこれらをそのルートの `FAIL` 行の後に `WARN` 行として出力し、終了ステータスは 0 のままです。最後の要約は `ok, 2 warning(s)` や `1 problem(s), 2 warning(s)` のようになります。`check --strict` では警告が 1 つでもあれば 1 で終了し、問題がなければ要約は `2 warning(s)` だけです。マウントがある場合、最終行に警告の合計が付きます（例: `1 root(s) failed, 2 warning(s)`）。各マウントは自身の設定の `warnings` を使います。

ほかに `true` で有効になる警告が 4 つあります。`shadowedInstructions` は、ルート指示ファイルの隣にあり、代わりに読まれる可能性がある `CLAUDE.md`、`.claude/CLAUDE.md`、`CLAUDE.local.md`、`AGENTS.override.md` を報告します。Claude のファイルから `@AGENTS.md` でルート指示ファイルをインポートするか、`"unrouted"` に理由付きで登録すると消えます。Codex はインポートを展開しないため、`AGENTS.override.md` はインポートがあっても報告されます。`importedFiles` は、ルート指示ファイルが `@file` でインポートするルート内の各ファイルとそのサイズを示します。バイト予算はルート指示ファイル自体しか数えないためです。`unknownKeys` は、`budgets.defaultTopicMaxByte` のようにルーターが無視する設定キーを示し、似た既知のキーを提案します。`routerTopics` は、ルーターファイル（既定は `wiki/README.md`）にバッククォート付きの名前がない topic を報告します。

生成物や証跡のダンプなど、指示を含まない大きなツリーは `"skipDirs": ["projects/*/artifacts"]`（デフォルト `[]`）で `check` の走査対象から外せます。各要素はリポジトリ相対のディレクトリの完全一致パス、または大文字と小文字を区別する fnmatch の glob で、`"unrouted"` のキーと同じように照合されます（`*` は `/` をまたぎます）。一致したディレクトリには `check` が入らないため、トピックのソース、ルートの指示ファイル、明示したルーター索引でない限り、その中のページは孤立、indexed、リンクの検査対象になりません。各所有ルートの wiki は走査されますが、マウントのツリーは外側の走査から除外され、独自に検査されます。

複数のトピックを一度に読み込むときは、`python3 scripts/ai-context.py --dedupe <topic> <topic>` で完全に同一のソースを 1 回だけ出力できます。最初に現れた位置とソースのマーカーは維持されます。通常の出力、単一トピックの出力、`check` によるトピックごとの上限は変わりません。詳細と制限は[英語版の説明](README.md#combining-topics-without-repeating-exact-sources)を参照してください。

トピック引数の前に `--preview --json` を付けると（例：`python3 scripts/ai-context.py --preview --json --dedupe a b`）、実際に読み込む前にその内容を確認できます。`bytes` は、マウント先のパス、区切り、末尾の改行を含む出力全体の UTF-8 バイト数です。`--dedupe` を外すと、重複するソースも数えます。`topics` は指定した順序と繰り返しをそのまま保ちます。各トピックは `name` と `sources` を持ち、各ソースには表示用の `path`、見出しを指定した場合の `heading`、元ファイルでの行範囲を示す `startLine` と `endLine`（1 から数え、両端の行を含む。本文が空ならどちらも null）、`--dedupe` で省かれたかどうかを示す `omitted` が入ります。プレビューは本文を出力せず、`AI_CONTEXT_LOG` にも書き込みません。指定したソースが 1 つでも失敗すれば、JSON は出力しません。ただし、`--preview` と `--json` が両方ともローカルのトピック名なら、どちらも通常どおり読み込みます。

</details>

<details>
<summary>既存のルーターをマウントする</summary>

## 既存のルーターツリー

プロジェクト内にある独立したルーターを利用するには、選択中の外側の設定に次のフィールドを追加します。

```json
"mounts": {
  "kb": { "root": "modules/kb-core" }
}
```

内側の設定は既定で `wiki/ai-context.json` です。任意の `"config": "context/router.json"` で、そのルート内の別ファイルを指定できます。プロジェクトで選択したスクリプトと環境を使います。

```bash
python3 scripts/ai-context.py list
python3 scripts/ai-context.py build-deploy kb/guide
python3 scripts/ai-context.py check
```

`list` には `[modules/kb-core]` 付きの `kb/guide` が追加され、出力コメントは外側のルートからのソースパスを示します。モジュールは接頭辞のない `guide` と自身の設定・指示・索引を保持します。外側の表にはローカルトピックだけを載せ、マウントは `list` で見つけます。`check` は各ルート自身の発見用の記述、バイト上限、孤立・履歴・indexed・リンクの規則と例外を使います。トピックのサイズは元のソースコメントを含むルート本来の出力で測るため、表示用の長い接頭辞で上限を超えることはありません。カーネルの前後の空白も測定に含めます。超過時は上限を上げず分割します。

マウント名は単一セグメントで、スラッシュ・バックスラッシュ・空白・制御文字・`.`・`..` は使えません。利用できない場合も `kb/` はローカルトピックとの衝突を防ぐため予約されます。ローカルの `kb` や内側の `ops/guide` は使えます。ルートはシンボリックリンク解決後も外側の厳密な子孫である必要があります。設定・指示・ソース・相対リンク・走査は各所有ルート内に収まり、内部の絶対パスや別名は使えます。相対ルートは選択中の外側のルート、設定と文書は内側のルートが基準です。cwd や設定ファイルの場所は基準にならず、`~` や変数も展開しません。内側の `mounts` は省略または空にします。既存データを読むだけで、取得やモジュールのスクリプト実行は行いません。

外側の孤立・indexed・wiki リンクの自動走査は、外側の wiki 内にある場合や内側の設定が不正な場合も、マウントの物理ツリーと別名を除外します。明示した外側のソースとルーター索引は検査されます。内部のルートが見つからない場合、`list` はパス付き `NOTICE` を1件出し、他のエラーがなければ終了コード0です。`check` と指定したマウントトピックは失敗します。不正な宣言・設定、外部ルート、入れ子はエラーですが、list/check は正常な項目を続けます。トピック要求は選択したマウントの設定だけを読み、すべての名前と本文が成功するまで何も出力しません。check の最後は1件の `ok` または失敗ルート数です。

mounts の省略と空オブジェクトは従来の単一ルート動作を保ちます。マウントを使う場合は、[マウントの手引き](skills/agents-context-router/assets/wiki-ai-context-mounts.md)をローカルの `ai-context-mounts` トピックに追加してください。コピー済みの古いスクリプトは、ローカルの変更を比較してから意図的に更新します。スキルの更新だけでは置き換わりません。プロジェクトの設定・文書を保持し、`--version` で選択中のコピーを確認します。

</details>

## リポジトリ構成

```text
AGENTS.md                 常時読み込むルールとトピック一覧
wiki/ai-context.json      トピックとドキュメントの対応表
scripts/ai-context.py     トピック表示とドキュメント検査
wiki/<topic>.md           タスク別ガイドと手順書
wiki/history/*.md         通常のコンテキストに含めない日付付き記録
wiki/README.md            人向けのトピック・履歴一覧
```

同梱スクリプトは Python 標準ライブラリのみを使います（Python 3.8 以降）。例では `python3` を使っています。Windows では `python` または `py -3` を使ってください。スキルがルーターの導入時に適切なコマンドを選びます。正確な見出しを参照し、見出しがない場合や重複している場合は失敗するため、名前変更後に誤った指示が読み込まれることはありません。

<details>
<summary>Frontmatter とリンクの圧縮</summary>

見出しを指定したソースに `"frontmatter": true` を設定すると、先頭の閉じたフロントマター（`---` から `---` または `...` まで）を除外します。YAML の妥当性は検証しません。省略または `false`（かつ `stripFrontmatter` 未設定）なら、フロントマター内の見出しも照合対象です。ページ全体の読み込みではフロントマターを保持し、閉じる区切りがなければ先頭の `---` は通常の Markdown として扱います。正確な境界規則は保守ガイドを参照してください。OKF 検証やメタデータの追加表示は行いません。

ページのメタデータを出力とバイト予算から外すには、ソースに `"stripFrontmatter": true` を設定するか、設定ファイルのトップレベルに一度だけ書いて全ソースの既定値にします（ソース側の値が優先）。ページ全体のソースでは先頭の閉じたフロントマターを出力から除き、見出しソースでは `"frontmatter": true` と同じようにそれを飛ばします。省略または `false` なら何も変わらず、閉じていないフロントマターはそのまま残ります。`check` は除去後の出力でバイト数を数えます。

トピックのページがルートからのパスをテキストにしたリンク（`[docs/run.md](../docs/run.md)` など）でパスを並べている場合、設定ファイルのトップレベルに `"compactPathLinks": true` を書くと、各リンクを `` `docs/run.md` `` として一度だけ出力します。パーサーがリンクと判断した素の相対パスだけが変わり、他のリンク、コード、ページ自体はそのままです。`check` はすべてのリンクを引き続き検証し、短くなった出力でバイト数を数えます。既定値は `false` です。マウントされたトピックの出力される短縮パスは外側のルートからの相対パスですが、マウントの予算は各マウント自身のネイティブなパスで数えます。

トピックの `description` は省略でき、その場合 `list` は最初のソースページのフロントマターにある一行の `description:` を表示します。読むのは引用符なし、単一引用符、または JSON のエスケープを使う二重引用符の値で、それ以外は空で表示されます。この設定を読むすべてのルーターのコピー（マウントする外側のルーターを含む）を先に更新してください。

</details>

## コントリビュート

Issue と Pull Request を歓迎します。スキルの手順と eval 用プロンプトは [`skills/agents-context-router/`](skills/agents-context-router/) にあります。

保守用の `agents-context-router-code-review` と `agents-context-router-release` は Skillshare の project mode で管理します。`skillshare install -p`、`skillshare sync -p` を実行すると `universal` と `claude` に同期されます。[レビューガイド](docs/review.md)と[リリースガイド](docs/releasing.md)を参照してください。この2つのスキルは公開用のルータースキルには含まれません。

## ライセンス

MIT

---

エージェントのコンテキスト整理に役立ったら、⭐ を付けてほかの開発者にもこのプロジェクトを知らせてください。
