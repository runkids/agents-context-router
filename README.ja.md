# agents-context-router

[English](README.md) | **日本語** | [한국어](README.ko.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md)

**共通ルールは `AGENTS.md` に。手順書は必要なときにだけ読み込みます。**

`agents-context-router` は、肥大化した `AGENTS.md` を小さな共通ルールとタスク別の wiki トピックに整理するスキルです。軽量な Python スクリプトで選んだトピックだけを表示し、履歴は毎回のコンテキストに含めずに保管できます。

![E_CAPTCHA の調査では共通ルールと debugging の合計 3,494 B を読み込みます。](assets/task-context.svg)

[サンプル](evals/fixtures/routed/)で開発用ポートを確認するには共通ルール（2,704 B）だけで十分です。`E_CAPTCHA` が出たら `debugging` を読み、該当する港のデータ収集を一時停止する手順を確認します（計 3,494 B）。ロールバックも計画する場合は `build-deploy` を加えます（計 4,048 B）。

数値は `check` が表示するファイルとトピックのバイト数の合計です。スキルは実際のタスクを 3 つ選び、分割前後の読み込み量を比較します。トークン数はクライアントによって変わります。指示が短く、すべてのタスクに共通なら、そのままで十分です。

## できること

- 常時読み込まれる指示ファイルの分割前後のサイズを計測。
- 内容を共通ルール、タスク別トピック、履歴、人向けドキュメントに分類。
- `wiki/ai-context.json` で、トピックとファイル全体または正確な見出しを対応付け。
- 依存関係のない `scripts/ai-context.py` を同梱。`list`、`--find`、トピック表示、`check` に対応。
- バイト数の上限、見出しの欠落や重複、一覧にないトピック、参照されない wiki／履歴ファイルを検査。
- スキルを削除した後もルーターを保守できるよう、リポジトリ内のガイドを追加。

標準の上限はルート指示ファイルが 8 KiB、各トピックが 16 KiB です。トピックが大きくなったら上限を上げずに分割します。

0.x から更新する前に[移行ガイド](skills/agents-context-router/references/migration.md)を確認してください。1 回の実行で扱うルートは 1 つです。Markdown リンクは別途チェックしてください。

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

`$` メニューからスキルを手動で起動します。通常の作業では、プロジェクトの `AGENTS.md` の対応表に従ってトピックを直接読み込めます。手動起動の扱いはクライアントによって異なります。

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
pi install npm:agents-context-router
```

このコマンドでは公開済みのリリースに沿って更新され、次のコマンドではデフォルトブランチに沿って更新されます。インストールしておくのはどちらか一方だけにしてください。Git から切り替える場合は、先に上の npm のコマンドを実行し、成功してから `pi remove git:github.com/runkids/agents-context-router` を実行してください。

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

スキルは手動で起動します。Codex では `$` を入力して **agents-context-router** を選択します。Claude Code プラグインでは `/agents-context-router:agents-context-router` に続けて、次のように依頼を入力します。

> 「`AGENTS.md` が大きすぎます。小さな共通ルールとタスク別の wiki トピックに分けてください。」

スキルは現状のコンテキスト量を計測し、ドキュメントを整理してルーターを設定し、結果を検査します。重複した `CLAUDE.md` のルールも整理し、マイルストーン記録は元の言語のまま保管します。

新規プロジェクトでは原則として `AGENTS.md` だけを使います。Claude 専用の指示は残し、Claude Code が共通ルールを直接読み込めない場合にだけインポートを追加します。

プロジェクトのルートから実行します。`wiki/` にいる場合は `python3 ../scripts/ai-context.py list` を使います。目的が明確なら該当トピックを直接読み込みます。

```bash
python3 scripts/ai-context.py list
python3 scripts/ai-context.py --find E_CAPTCHA
python3 scripts/ai-context.py debugging
python3 scripts/ai-context.py check
```

エラーコードやシンボルしか分からない場合、`--find E_CAPTCHA` でルーティング対象の行だけを、大文字と小文字を区別して文字列検索できます。該当するトピックごとに、最初に一致した位置と直近の見出しを `debugging  wiki/debugging.md:16  Failure codes` のように一覧順で 1 回ずつ表示します。本文は別途読み込んでください。一致しなければ出力なしで終了コード 0、ソースを読み込めなければ途中の結果を出力せず終了コード 1 になります。

`--suggest "worker failure rollback"` は候補だけを表示します。別言語のキーワードはトピックの `aliases` に追加できます。モデルの呼び出しを1回に抑えるには、先にローカルで `--pack --suggest "worker failure rollback" --budget 8000` を実行し、共通ルール、タスク、標準出力をまとめてモデルに渡します。候補がない場合は共通ルールだけで十分か確認してください。予算を超えると出力せずに失敗します。

トピックの `sources` と同じ階層に `"required": ["make rollback ENV=prod"]` を追加すると、`check` と `--pack` が必須の文字列を検証します。その他の変更は `--diff HEAD` で確認できます。[評価方法](evals/benchmark.md)も参照してください。

`audit` は `check` と同じ終了コードで、見出しだけのトピック、カーネルと重複するソース、未選択の見出し、各除外ルールに一致するパス、残りのバイト数、文書の見直し時期も表示します。`--find`、`--suggest`、`--pack` の末尾に `--explain` を付けると、全一致箇所、推薦理由、各ソースのバイト数をそれぞれ標準エラー出力で確認できます。推薦は Unicode NFC で正規化し、完全一致検索は原文を使います。ルーティング対象の `AGENTS.md` と同じディレクトリの上書きファイルや、セクションの結合で参照リンクの宛先が変わる可能性も示します。

空のトピックは検査と読み込み時にエラーになります。セクションの移動前後で出力を比較してください。たとえばロールバック手順を `## Deploy` から同じ階層の `## Recovery` に移すと、`Deploy` だけを選ぶトピックから手順が消えても `check` は通ることがあります。

`check` が検証するのは構造であり、事実の正確さやポリシーへの適合ではありません。特定タスクの教訓は topic に置き、すべてのタスクで必要な規則だけを kernel に含めます。生成される保守マニュアルでは、根拠と状態の記録、元資料の確認、変更した記述に絞ったレビューを説明します。

## リポジトリ構成

**すでに `docs/` がある場合**は、既存の文書をそのまま使えます。新しいガイドの既定の保存先は `wiki/` です。デプロイ手順書のロールバック手順だけが必要なら、トピックの `sources` に `{"path": "docs/deploy.md", "heading": "Rollback"}` を追加すると、その節を直接読み込めます。

`docs/` 全体でトピックに割り当てていないページを `check` で検出したい場合だけ、`wikiDir` を `docs` に設定します。索引と履歴の既定の場所は `docs/README.md` と `docs/history/` に変わります。別の場所を使い続けるには、`routerFile` と `historyDir` でそれぞれ指定します。設定ファイルの既定の場所は `wiki/ai-context.json` のままです。[OKF の例](skills/agents-context-router/references/okf.md)もご覧ください。

```text
AGENTS.md                 常時読み込むルールとトピック一覧
wiki/ai-context.json      トピックとドキュメントの対応表
scripts/ai-context.py     トピック表示とドキュメント検査
wiki/<topic>.md           タスク別ガイドと手順書
wiki/history/*.md         通常のコンテキストに含めない日付付き記録
wiki/README.md            Wiki の案内と履歴一覧。最新のトピックは list で確認
```

同梱スクリプトは Python 標準ライブラリのみを使います（Python 3.8 以降）。例では `python3` を使っています。Windows では `python` または `py -3` を使ってください。スキルがルーターの導入時に適切なコマンドを選びます。正確な見出しを参照し、見出しがない場合や重複している場合は失敗するため、名前変更後に誤った指示が読み込まれることはありません。

## コントリビュート

**新機能には、基本の作業手順が複雑になる分に見合う価値が必要です。** 提案の判断基準や不具合の報告方法、変更の提出方法は[貢献ガイド](CONTRIBUTING.md)をご覧ください。

保守用の `agents-context-router-code-review` と `agents-context-router-release` は Skillshare の project mode で管理します。`skillshare install -p`、`skillshare sync -p` を実行すると `universal` と `claude` に同期されます。[レビューガイド](docs/review.md)と[リリースガイド](docs/releasing.md)を参照してください。この2つのスキルは公開用のルータースキルには含まれません。

## ライセンス

MIT

---

エージェントのコンテキスト整理に役立ったら、⭐ を付けてほかの開発者にもこのプロジェクトを知らせてください。
