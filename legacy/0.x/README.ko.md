# agents-context-router

[English](README.md) | [日本語](README.ja.md) | **한국어** | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md)

에이전트 지침은 짧게 유지하고, 프로젝트 세부 정보는 필요한 작업에서만 불러오세요.

`agents-context-router`는 비대해진 `AGENTS.md`를 작은 공통 규칙(kernel)과 작업별 wiki topic으로 정리하는 스킬입니다. 가벼운 Python 스크립트로 선택한 topic만 출력하고, 기록은 매 작업의 context에 넣지 않고 보관합니다.

<p align="center">
  <img src="assets/context-router-stars.svg" alt="작은 별 모양 라우터가 작업에 맞는 문서로 안내합니다" width="100%">
</p>

## 작동 방식

모든 작업에 필요한 규칙은 `AGENTS.md`에 둡니다. runbook과 참고 자료는 topic 페이지로, 날짜가 있는 기록은 history로 옮깁니다. 에이전트는 공통 규칙을 읽고 맞는 topic을 골라 그 내용만 불러옵니다.

<p align="center">
  <img src="assets/context-router-comic-overload.svg" alt="긴 지침 파일에 압도된 에이전트가 묻힌 규칙을 찾고 문서를 정리하는 3컷 만화" width="100%">
</p>

<p align="center">
  <img src="assets/context-router-comic-routing.svg" alt="작업이 작은 공통 규칙을 거쳐 알맞은 wiki topic으로 연결되는 3컷 만화" width="100%">
</p>

## 주요 기능

- 분할 전후에 항상 로드되는 지침 파일의 크기를 측정합니다.
- 내용을 공통 규칙, 작업별 topic, history, 사용자 문서로 분류합니다.
- `wiki/ai-context.json`에서 topic을 파일 전체 또는 정확한 Markdown 제목에 연결합니다.
- 의존성이 없는 `scripts/ai-context.py`를 포함하며 `list`, `--find`, topic 출력, `check`를 지원합니다.
- 바이트 예산, 누락되거나 중복된 제목, 목록에 없는 topic, 연결되지 않은 wiki/history 파일을 검사합니다.
- 스킬을 제거한 뒤에도 router를 유지할 수 있도록 저장소 안에 관리 가이드를 추가합니다.

기본 예산은 루트 지침 파일 8 KiB, topic별 16 KiB입니다. topic이 한도를 넘으면 한도를 올리는 대신 나누세요.

## 설치

### Claude Code 플러그인

Claude Code 세션에서 실행하세요.

```text
/plugin marketplace add runkids/agents-context-router
/plugin install agents-context-router@agents-context-router
```

### Codex 플러그인

Codex 플러그인 마켓플레이스를 추가한 다음 `/plugins`를 열고 **agents-context-router**를 설치하세요.

```bash
codex plugin marketplace add runkids/agents-context-router
codex
```

Codex는 기본적으로 모델에 skill 이름만 보여 줍니다. `$`를 입력해 **agents-context-router**를 선택한 다음 요청을 작성하세요. Codex가 설명을 보고 skill을 직접 찾게 하려면 `codex features disable omit_skill_descriptions`를 실행하세요.

<details>
<summary>기타 설치 방법</summary>

### Antigravity

Antigravity CLI로 플러그인을 설치합니다.

```bash
agy plugin install https://github.com/runkids/agents-context-router
```

루트의 `plugin.json`이 같은 skill을 제공하므로 추가 설정은 필요하지 않습니다. 같은 명령을 다시 실행하면 업데이트됩니다.

### Skillshare

[Skillshare](https://github.com/runkids/skillshare)를 이미 사용 중인가요? 일반 스킬로 설치하고 모든 타깃에 동기화할 수 있습니다.

```bash
skillshare install runkids/agents-context-router --global
skillshare sync
```

또는 완전한 네이티브 플러그인으로 설치해 다른 에이전트 플러그인과 함께 Claude Code와 Codex에 동기화할 수도 있습니다.

```bash
skillshare plugin add runkids/agents-context-router \
  --plugin agents-context-router \
  --target claude --target codex --global
skillshare sync plugins
```

Skillshare로 여러 네이티브 플러그인을 한곳에서 관리하고 에이전트별 설치 상태를 확인하세요. [플러그인 명령 가이드](https://skillshare.runkids.cc/docs/reference/commands/plugin/)를 참고하세요.

### DeepSeek Harness

DeepSeek Harness(`dsh`)는 extension 코드 없이 bundle로 skill 디렉터리를 등록할 수 있습니다. 사용하는 profile(여기서는 `web`)에 추가한 다음 해당 profile을 다시 시작하세요.

```bash
dsh plugin --profile web add github:runkids/agents-context-router
```

bundle이 등록되면 `dsh --profile web --dump-config`에 `agents-context-router` 레이어가 표시됩니다. 프리릴리스 버전인 `@deepseek-ai/dsh` 0.2.2-rc.5에서 확인했으며 bundle 형식은 바뀔 수 있습니다. 실제 세션에서 skill이 목록에 나타나는지는 아직 확인하지 않았습니다.

### Pi

Pi는 `package.json`에서 skill을 직접 불러옵니다. extension이나 시작 hook은 필요하지 않습니다.

```bash
pi install git:github.com/runkids/agents-context-router
```

공개된 버전을 고정하려면 Git 소스 뒤에 `@vX.Y.Z`를 붙이고 `vX.Y.Z`를 실제 태그로 바꾸세요. 업데이트해도 고정한 태그는 유지됩니다.

### Oh My Pi

Oh My Pi는 `.omp-plugin/marketplace.json` 카탈로그를 읽고 같은 `skills/` 디렉터리를 불러옵니다.

```bash
omp plugin marketplace add runkids/agents-context-router
omp plugin install agents-context-router@agents-context-router
```

업데이트하려면 먼저 marketplace를 갱신한 다음 플러그인을 업그레이드하고 `omp`를 다시 시작하세요.

```bash
omp plugin marketplace update agents-context-router
omp plugin upgrade agents-context-router@agents-context-router
```

### Hermes / Kimi Code / Muse

이 저장소에는 다른 에이전트용 네이티브 manifest도 들어 있습니다.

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

Cursor용 매니페스트(`.cursor-plugin/plugin.json`)도 저장소에 있지만, Cursor에 설치하는 방법은 확인하지 않았습니다.

### OpenCode

`opencode.json`(전역 또는 프로젝트)에 플러그인을 추가하고 OpenCode를 다시 시작하세요.

```json
{
  "plugin": ["agents-context-router@git+https://github.com/runkids/agents-context-router.git"]
}
```

OpenCode 2.x에서는 `plugins` 키도 사용할 수 있습니다. 이 플러그인은 OpenCode의 네이티브 `skill` 도구에 skill을 등록하기만 하며, 도구나 명령, 프롬프트 텍스트는 추가하지 않습니다. 체크아웃을 불러오려면 대신 저장소 폴더의 절대 경로를 적으세요.

### 기타 스킬 호환 에이전트

[Vercel Skills CLI](https://github.com/vercel-labs/skills)로 스킬을 설치할 수 있습니다.

```bash
npx skills add runkids/agents-context-router
```

</details>

<details>
<summary>설치된 버전 업데이트</summary>

## 버전

패키지, 네이티브 플러그인, skill과 함께 제공되는 router는 같은 버전을 사용합니다. 공개된 버전에는 Git 태그와 [릴리스 노트](https://github.com/runkids/agents-context-router/releases)가 있습니다. 기여 및 릴리스 절차는 [릴리스 가이드](docs/releasing.md)를 참고하세요.

프로젝트에 복사한 router는 원본 버전을 유지합니다. `python3 scripts/ai-context.py --version`으로 확인할 수 있으며, skill을 업데이트해도 기존 복사본은 바뀌지 않습니다. `--help`는 명령과 옵션을 보여 줍니다.

마켓플레이스 카탈로그, 설치된 플러그인, 프로젝트에 이미 복사한 router는 각각 따로 업데이트합니다. 플러그인을 업데이트하려면:

```bash
# Claude Code (업데이트 후 세션을 다시 시작)
claude plugin marketplace update agents-context-router
claude plugin update agents-context-router@agents-context-router

# Codex
codex plugin marketplace upgrade agents-context-router
codex plugin list
```

`codex plugin list`에 이전 버전이 계속 표시되면 `codex plugin add agents-context-router@agents-context-router`를 다시 실행하세요. 이 명령들은 Claude Code 2.1.358과 Codex CLI 0.180.0에서 플러그인이 이미 최신인 상태로 실행했습니다. 이전 버전에서 업데이트하는 경우는 확인하지 않았습니다.

</details>

## 사용법

에이전트 지침이 너무 커진 저장소에서 다음과 같이 요청하세요.

> “우리 `AGENTS.md`가 너무 커요. 작은 공통 규칙과 작업별 wiki topic으로 나눠 주세요.”

스킬은 현재 context를 측정하고 문서를 정리한 다음 router를 연결하고 결과를 검사합니다. 겹치는 `CLAUDE.md` 규칙도 다루며 마일스톤 기록은 원래 언어 그대로 보존합니다.

정리한 뒤에는 해당 저장소에서 다음 명령을 사용할 수 있습니다.

```bash
python3 scripts/ai-context.py list
python3 scripts/ai-context.py --find E_CAPTCHA
python3 scripts/ai-context.py debugging
python3 scripts/ai-context.py check
```

오류 코드나 기호만 알고 있다면 `--find E_CAPTCHA`로 라우팅된 줄에서 대소문자를 구분해 문자열을 그대로 검색하세요. 일치하는 topic마다 처음 일치한 위치와 가장 가까운 제목을 `debugging  wiki/debugging.md:16  Failure codes`처럼 목록 순서대로 한 번씩 표시합니다. 본문은 따로 불러오세요. 일치 항목이 없으면 출력 없이 상태 0으로, 소스나 마운트를 읽을 수 없으면 부분 결과 없이 상태 1로 종료합니다.

`check`는 구조를 검증하며 사실의 정확성이나 정책 준수를 보장하지 않습니다. 특정 작업의 교훈은 topic에 두고, 모든 작업에 필요한 규칙만 kernel에 넣으세요. 생성된 유지보수 매뉴얼은 근거와 상태 기록, 원본 확인, 변경된 주장에 대한 집중 검토를 설명합니다.

<details>
<summary>자동화용 JSON 출력</summary>

```bash
python3 scripts/ai-context.py list --json
python3 scripts/ai-context.py check --json
```

`list --json`과 `check --json`은 JSON 객체 하나를 출력하며 `schemaVersion`(현재 1), `version`, `ok`, `topics`, `problems`를 담습니다. 바깥 루트나 어느 마운트에든 문제가 하나라도 있으면(`--strict`에서는 경고도) `ok`는 false입니다. `check`에서 각 마운트의 문제는 최상위 `problems`가 아니라 해당 `mounts` 항목에 들어갑니다. 모르는 schema version은 거부하세요. 필드가 추가될 때는 version 1이 유지되고, 호환되지 않는 변경이 있으면 번호가 올라갑니다. 설정을 불러오거나 검증할 수 없으면 JSON을 출력하지 않고, 메시지는 stderr로 나가며 종료 상태는 1입니다.

- `check`는 `warnings`, `rootInstructions`(`path`, `bytes`, `cap`)와 `mounts`를 추가합니다. 각 topic에는 `name`, `description`, `bytes`, `cap`, `sources`(`path`, 섹션 source라면 `heading`도)가 있습니다.
- `mounts`의 각 항목에는 해당 마운트 루트의 `mount`, `root`, `rootInstructions`, `topics`, `problems`, `warnings`가 있습니다. `root`는 바깥 루트 기준 상대 경로이고, 그 안의 `file`은 마운트 루트 기준 상대 경로입니다.
- `list`의 topic에는 `name`과 `description`이 있고, 마운트된 topic에는 `mount`와 `root`도 있습니다. `notices`에는 루트가 없는 마운트의 `mount`와 `message`가 담깁니다.
- 각 problem에는 `kind`(`budget`, `source`, `root`, `unlisted`, `orphan`, `link`, `mount`, `config`)와 `message`가 있고, 해당할 때 `topic`, `file`, `mount`가 붙습니다. `line`은 `link` problem에만 있습니다.
- 각 warning도 같은 형태이며 `kind`는 `age`, `path`, `repeat` 중 하나입니다.
- 파일이나 topic을 읽을 수 없으면 `bytes`는 `null`입니다. 불러올 수 없는 마운트는 `rootInstructions: null`이고, 루트를 해석할 수 없으면 `root: null`도 됩니다.

</details>

<details>
<summary>검사, 설정 및 여러 topic 불러오기</summary>

`list`는 사용 가능한 topic을 보여 줍니다. topic 이름을 지정하면 해당 부분만 원본 경로와 함께 출력합니다. `check`는 router와 설정된 한도를 검증합니다. 각 루트의 `rootInstructions`(기본값 `AGENTS.md`)에서도 Markdown 상대 링크와 이미지를 검사합니다. 대상 경로는 해당 문서가 있는 디렉터리를 기준으로 해석하며 같은 루트 안의 파일을 가리켜야 합니다. 단, 바깥 루트의 `rootInstructions`가 저장소 밖의 파일로 해석되면 `check`는 그 파일을 허용하되 링크는 검사하지 않습니다.

저장소 안에 로컬 `scripts/` 디렉터리를 두지 않고, 저장소 밖에 설치한 스크립트 하나를 사용할 수도 있습니다.

```bash
AI_CONTEXT_ROOT=/work/repo AI_CONTEXT_CONFIG=/work/settings/router.json \
  python3 /opt/tools/ai-context.py check
```

`list`와 topic 명령에도 같은 환경을 사용하고, 커널의 context 로드 명령과 검증 훅에 기록하세요. 재정의하지 않으면 루트는 스크립트의 두 단계 상위 디렉터리이며, 설정 파일은 `<root>/wiki/ai-context.json`입니다. `/work/repo/scripts/ai-context.py`를 가리키는 `~/.local/bin/ai-context`처럼 `scripts/` 디렉터리 밖에 있고 링크 쪽 두 단계 상위에 `wiki/ai-context.json`이 없는 심볼릭 링크는, `AI_CONTEXT_CONFIG`가 설정되지 않았다면 링크 대상의 두 단계 상위를 루트로 사용합니다. 설정 파일이 없어 실패하던 실행만 달라지며, `scripts/` 안의 심볼릭 링크는 해당 저장소의 복사본으로 보고 링크 쪽 루트를 유지합니다. `AI_CONTEXT_ROOT`만 지정하면 해당 저장소의 기본 설정을 사용합니다. `AI_CONTEXT_CONFIG`만 지정하면 스크립트 위치에서 구한 루트를 유지합니다. 재정의 값이 비어 있거나 설정되지 않으면 기본값을 사용합니다. `AI_CONTEXT_LOG=<file>`을 지정하면 요청한 topic마다 JSON 한 줄(`time`, `root`, `topic`, `bytes`)을 로컬 파일에 추가합니다. `--dedupe`로 생략된 topic의 `bytes`는 0입니다. `list`, `--find`, `check`, `--version`, 실패한 실행은 아무것도 기록하지 않으며, 파일에 쓸 수 없으면 stderr에 한 줄만 출력하고 topic은 그대로 출력합니다. 파일의 디렉터리는 미리 존재해야 하며, 상대 경로는 실행한 현재 작업 디렉터리를 기준으로 해석됩니다. 쓰기에 실패하면 불완전한 줄이 남을 수 있으므로, 읽는 쪽은 파싱되지 않는 줄을 건너뛰세요.

두 경로 모두 정규화됩니다. 명시적으로 지정한 상대 경로는 각각 명령을 실행하는 현재 작업 디렉터리를 기준으로 해석됩니다. `/work`에서 루트를 `repo`, 설정을 `settings/router.json`으로 지정하면 `/work/repo`와 `/work/settings/router.json`을 선택합니다. 외부 설정 파일을 사용해도 JSON 안의 상대 경로는 선택한 루트를 기준으로 해석됩니다. 스크립트는 `~`나 셸 변수를 확장하지 않습니다. 절대 경로를 사용하거나 셸에서 확장하세요.

의도적으로 라우팅하지 않는 파일은 이유와 함께 `"unrouted"`에 정확한 경로 또는 fnmatch glob으로 지정합니다. 예를 들어 `"projects/*/AGENTS.md": "Agents load these scoped instructions by cwd."`는 해당 파일을 검사 대상에서 제외합니다. 일치는 대소문자를 구분하며, 키 안의 백슬래시는 `/`로 정규화됩니다. `*`, `?`, 대괄호 문자 클래스는 Python fnmatch의 의미를 따릅니다. `*`는 `/`를 넘어서도 일치하므로 이 예시는 `projects/team/api/AGENTS.md`에도 일치합니다. `**`에는 특별한 재귀 의미가 없습니다. 파일의 존재 여부와 관계없이 키는 자기 자신과 일치하면서 패턴으로도 작동합니다. `wiki/file[1].md`는 자신과 `wiki/file1.md`를 모두 제외합니다. `wiki/file1.md`를 제외하지 않고 대괄호가 문자 그대로 포함된 파일 이름을 제외하려면 `wiki/file[[]1].md`를 사용하세요. 일치하지 않는 미라우팅 파일이 있으면 여전히 `check`가 실패합니다.

OKF 형식 wiki에서는 설정 파일 최상위에 `"okfReservedPages": true`를 두면 예약 페이지인 `index.md`와 `log.md`(정확한 이름, wiki 아래 모든 깊이)를 고아 페이지로 `check`가 보고하지 않습니다. 그 안의 링크는 계속 검사합니다. 기본값은 `false`입니다.

`check`를 실패시키지 않는 경고를 받으려면 루트 설정 파일 최상위에 `"warnings"` 객체를 둡니다: `"warnings": {"sourceMaxAgeDays": 90, "backtickedPaths": true, "repeatedLines": true}`. 키가 없으면 그 경고는 꺼져 있습니다. `sourceMaxAgeDays`는 지정한 일수보다 오래 수정되지 않은 라우팅된 source 파일을 경고합니다. clone이나 CI checkout은 수정 시각을 초기화하므로 오래 쓰는 작업 사본에서 유용합니다. `backtickedPaths`는 커널이나 라우팅된 섹션에서 백틱으로 감싼 경로(예: `` `docs/run.md` ``)를 루트 기준으로 해석했을 때 루트 안을 가리키지만 존재하지 않으면 경고합니다. 공백, glob 문자, `<`, `#`, `:`, `$`가 없고, 절대 경로나 `~`로 시작하는 경로가 아니며, `.md`나 `/`로 끝나거나 `/`와 확장자를 가진 경우에만 경로로 봅니다. `/`로 끝나는 경로는 디렉터리여야 합니다. `repeatedLines`는 커널과 라우팅된 source 중 두 개 이상의 파일에 나오는 30자 이상의 줄을 경고합니다. 대소문자, 공백, 목록 기호는 무시합니다. 반복은 물리 파일 단위로 세므로, 한 파일을 두 topic에(파일 전체든 제목 단위든) 라우팅하거나 심볼릭 링크·하드 링크로 참조해도 반복이 아니며, source로 라우팅된 커널도 한 파일로 셉니다. `stripFrontmatter`로 제거하지 않으면 frontmatter 줄도 비교합니다. `#` 제목, `|`로 시작하는 줄, `=`·`-`·`*`·`_`와 공백만으로 된 줄(Setext 밑줄과 구분선), 코드 펜스는 건너뛰므로 Setext 제목 텍스트나 `|` 없는 표 행은 반복으로 보고될 수 있습니다. `check`는 이를 해당 루트의 `FAIL` 줄 뒤에 `WARN` 줄로 출력하고 종료 상태는 0을 유지합니다. 마지막 요약은 `ok, 2 warning(s)`나 `1 problem(s), 2 warning(s)`처럼 나옵니다. `check --strict`는 경고가 하나라도 있으면 1로 종료하며, 문제가 없으면 요약은 `2 warning(s)`뿐입니다. 마운트가 있으면 마지막 줄에 경고 합계가 붙습니다(예: `1 root(s) failed, 2 warning(s)`). 각 마운트는 자체 설정의 `warnings`를 씁니다.

`true`로 켜는 경고가 네 가지 더 있습니다. `shadowedInstructions`는 루트 지침 파일 옆에 있어 대신 읽힐 수 있는 `CLAUDE.md`, `.claude/CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.override.md`를 보고합니다. Claude 파일에서 `@AGENTS.md`로 루트 지침 파일을 가져오거나 `"unrouted"`에 이유와 함께 등록하면 사라집니다. Codex는 import를 펼치지 않으므로 `AGENTS.override.md`는 import가 있어도 보고됩니다. `importedFiles`는 루트 지침 파일이 `@file`로 가져오는 루트 안의 각 파일과 크기를 보여 줍니다. 바이트 예산은 루트 지침 파일 자체만 세기 때문입니다. `unknownKeys`는 `budgets.defaultTopicMaxByte`처럼 router가 무시하는 설정 키를 알려 주고 비슷한 키를 제안합니다. `routerTopics`는 router 파일(기본값 `wiki/README.md`)에 백틱으로 감싼 이름이 없는 topic을 보고합니다.

생성된 출력물이나 증거 덤프처럼 지침이 없는 큰 트리는 `"skipDirs": ["projects/*/artifacts"]`(기본값 `[]`)로 `check`의 탐색에서 제외할 수 있습니다. 각 항목은 저장소 기준 디렉터리의 정확한 경로이거나 대소문자를 구분하는 fnmatch glob이며, `"unrouted"` 키와 같은 방식으로 일치시킵니다(`*`는 `/`를 넘어 일치합니다). `check`는 일치하는 디렉터리에 들어가지 않으므로, topic 소스, 루트 지침 파일 또는 명시한 router 색인이 아닌 한 그 안의 페이지는 고아, indexed, 링크 검사를 받지 않습니다. 각 소유 루트의 wiki는 탐색하지만 마운트 트리는 바깥쪽 탐색에서 제외하고 독립적으로 검사합니다.

여러 topic을 한 번에 불러올 때 `python3 scripts/ai-context.py --dedupe <topic> <topic>`을 사용하면 완전히 동일한 소스를 한 번만 출력합니다. 처음 나온 위치와 소스 표시는 그대로 유지됩니다. 기본 출력, 단일 topic 출력, `check`의 topic별 한도는 바뀌지 않습니다. 자세한 내용과 제한은 [영문 설명](README.md#combining-topics-without-repeating-exact-sources)을 참고하세요.

topic 인수 앞에 `--preview --json`을 붙이면(예: `python3 scripts/ai-context.py --preview --json --dedupe a b`) 요청이 무엇을 불러올지 미리 확인할 수 있습니다. `bytes`는 마운트된 경로, 구분자, 마지막 줄바꿈을 포함한 전체 출력의 UTF-8 바이트 수입니다. `--dedupe`를 빼면 중복된 소스도 함께 셉니다. `topics`는 요청한 순서와 반복을 그대로 유지합니다. 각 topic에는 `name`과 `sources`가 있고, 각 소스에는 표시되는 `path`, 제목을 지정한 경우의 `heading`, 원본 파일의 줄 범위인 `startLine`과 `endLine`(1부터 세며 양 끝 줄을 포함하고, 본문이 비어 있으면 둘 다 null), `--dedupe`로 생략되었는지를 나타내는 `omitted`가 있습니다. 미리보기는 본문을 출력하거나 `AI_CONTEXT_LOG`에 기록하지 않으며, 요청한 소스가 하나라도 실패하면 JSON을 출력하지 않습니다. 단, `--preview`와 `--json`이 모두 로컬 topic 이름이면 두 topic을 평소처럼 불러옵니다.

</details>

<details>
<summary>기존 router 마운트</summary>

## 기존 router 트리

프로젝트 안에 이미 있는 독립 router를 사용하려면 선택한 바깥쪽 설정에 다음 필드를 추가하세요.

```json
"mounts": {
  "kb": { "root": "modules/kb-core" }
}
```

안쪽 설정은 기본적으로 `wiki/ai-context.json`입니다. 선택 사항인 `"config": "context/router.json"`으로 해당 루트 안의 다른 파일을 지정할 수 있습니다. 프로젝트에서 선택한 스크립트와 환경을 사용하세요.

```bash
python3 scripts/ai-context.py list
python3 scripts/ai-context.py build-deploy kb/guide
python3 scripts/ai-context.py check
```

`list`는 `[modules/kb-core]` 출처와 함께 `kb/guide`를 추가하고, 출력 주석에는 바깥쪽 루트 기준 소스 경로가 표시됩니다. 모듈은 접두사 없는 `guide`와 자체 설정·지침·색인을 유지합니다. 바깥쪽 표에는 로컬 topic만 적고 마운트는 `list`로 찾으세요. `check`는 각 루트의 발견용 지침, 바이트 한도, 고아·history·indexed·링크 규칙과 예외를 따릅니다. topic 크기는 원래 소스 주석을 포함한 자체 렌더링으로 측정하므로 긴 마운트 표시 경로가 모듈 한도를 늘리지 않습니다. 커널 텍스트의 앞뒤 공백도 측정합니다. 한도를 넘으면 높이지 말고 나누세요.

마운트 이름은 단일 경로 구간이며 슬래시, 백슬래시, 공백, 제어 문자, `.`과 `..`를 허용하지 않습니다. 사용할 수 없어도 `kb/`는 로컬 topic과 충돌하지 않도록 예약됩니다. 로컬 `kb`와 안쪽 `ops/guide`는 사용할 수 있습니다. 심볼릭 링크를 해석한 뒤에도 루트는 바깥쪽 루트의 엄격한 하위 디렉터리여야 합니다. 설정·지침·소스·상대 링크·탐색은 소유 루트 안에 머물며, 내부 절대 경로와 별칭은 허용됩니다. 상대 루트는 선택한 바깥쪽 루트, 설정과 문서는 안쪽 루트를 기준으로 해석합니다. cwd나 설정 파일 위치를 기준으로 하지 않으며 `~`와 변수도 확장하지 않습니다. 안쪽 `mounts`는 없거나 비어 있어야 합니다. 기존 데이터를 읽을 뿐 가져오거나 모듈 스크립트를 실행하지 않습니다.

바깥쪽 고아·indexed·wiki 링크 자동 탐색은 마운트의 물리 트리와 별칭을 제외합니다. 바깥쪽 wiki 아래에 있거나 안쪽 설정이 잘못되어도 마찬가지입니다. 명시한 바깥쪽 소스와 router 색인은 계속 검사합니다. 내부 루트가 없으면 `list`는 경로가 있는 `NOTICE` 하나를 출력하고, 다른 오류가 없을 때 종료 코드0을 반환합니다. `check`와 요청한 마운트 topic은 실패합니다. 잘못된 선언·설정, 외부 루트, 중첩은 오류지만 list/check는 정상 항목을 계속 처리합니다. topic 요청은 선택한 마운트 설정만 읽고, 모든 이름과 본문이 성공할 때까지 아무것도 출력하지 않습니다. check는 마지막에 `ok` 하나 또는 실패한 루트 수를 표시합니다.

mounts를 생략하거나 빈 객체로 두면 기존 단일 루트 동작을 유지합니다. 마운트를 사용할 때는 [마운트 안내서](skills/agents-context-router/assets/wiki-ai-context-mounts.md)를 로컬 `ai-context-mounts` topic에 추가하세요. 복사된 구버전 스크립트는 로컬 변경을 비교한 뒤 직접 업데이트해야 합니다. 설치된 skill만 업데이트해도 교체되지 않습니다. 프로젝트 설정·문서를 보존하고 `--version`으로 선택한 복사본을 확인하세요.

</details>

## 저장소 구조

```text
AGENTS.md                 항상 로드하는 규칙과 topic 목록
wiki/ai-context.json      topic과 문서의 매핑
scripts/ai-context.py     topic 출력 및 문서 검사
wiki/<topic>.md           작업별 가이드와 runbook
wiki/history/*.md         기본 context에서 제외되는 날짜별 기록
wiki/README.md            사람이 읽는 topic 및 기록 목록
```

포함된 스크립트는 Python 표준 라이브러리만 사용합니다(Python 3.8 이상).예시는 `python3`를 사용합니다. Windows에서는 `python` 또는 `py -3`를 사용하세요. 스킬이 라우터를 설치할 때 알맞은 명령을 고릅니다. 제목을 정확히 참조하며, 제목이 없거나 중복되면 실패하므로 제목이 바뀐 뒤 잘못된 지침이 조용히 로드되지 않습니다.

<details>
<summary>Frontmatter 및 링크 압축</summary>

제목을 지정한 소스에 `"frontmatter": true`를 설정하면 문서 시작의 닫힌 frontmatter(`---`부터 `---` 또는 `...`까지)를 건너뛰며 YAML 유효성을 검사하지 않습니다. 생략하거나 `false`이면(`stripFrontmatter`도 설정하지 않은 경우) frontmatter 안의 제목도 매칭 대상입니다. 전체 페이지 소스는 frontmatter를 유지하고, 닫는 구분자가 없으면 시작 부분의 `---`는 일반 Markdown으로 처리합니다. 정확한 경계 규칙은 관리 가이드를 참고하세요. OKF 검증이나 메타데이터 추가 출력 기능은 아닙니다.

페이지 메타데이터를 출력과 바이트 예산에서 빼려면 소스에 `"stripFrontmatter": true`를 설정하거나, 설정 파일 최상위에 한 번 지정해 모든 소스의 기본값으로 쓰세요(소스 값이 우선). 전체 페이지 소스에서는 문서 시작의 닫힌 frontmatter를 출력에서 제거하고, 제목 소스에서는 `"frontmatter": true`처럼 이를 건너뜁니다. 생략하거나 `false`이면 아무것도 바뀌지 않으며, 닫히지 않은 frontmatter는 그대로 남습니다. `check`는 제거된 출력으로 바이트를 계산합니다.

토픽 페이지가 루트 기준 경로를 텍스트로 쓴 링크(`[docs/run.md](../docs/run.md)` 등)로 경로를 나열한다면, 설정 파일 최상위에 `"compactPathLinks": true`를 두어 각 링크를 `` `docs/run.md` ``처럼 한 번만 출력할 수 있습니다. 파서가 링크로 읽는 단순 상대 경로만 바뀌고, 다른 링크와 코드, 페이지 자체는 그대로입니다. `check`는 모든 링크를 계속 검증하고 줄어든 출력으로 바이트 예산을 셉니다. 기본값은 `false`입니다. 마운트된 토픽의 출력되는 축약 경로는 바깥쪽 루트를 기준으로 하지만, 마운트의 예산은 각 마운트 고유의 경로로 계산합니다.

토픽의 `description`은 생략할 수 있으며, 그러면 `list`는 첫 번째 소스 페이지 frontmatter의 한 줄짜리 `description:`을 보여 줍니다. 따옴표 없는 값, 작은따옴표 값, JSON 이스케이프를 쓰는 큰따옴표 값을 읽고, 그 밖의 형식은 빈 설명으로 표시합니다. 이 설정을 읽는 모든 라우터 사본(이를 마운트하는 바깥쪽 라우터 포함)을 먼저 업그레이드하세요.

</details>

## 기여

Issue와 Pull Request를 환영합니다. 스킬 절차와 eval 프롬프트는 [`skills/agents-context-router/`](skills/agents-context-router/)에 있습니다.

유지보수용 `agents-context-router-code-review`와 `agents-context-router-release`는 Skillshare project mode로 관리합니다. `skillshare install -p`, `skillshare sync -p`를 실행하면 `universal`과 `claude`에 동기화됩니다. [리뷰 가이드](docs/review.md)와 [릴리스 가이드](docs/releasing.md)를 참고하세요. 이 두 skill은 공개 router skill 번들에 포함되지 않습니다.

## 라이선스

MIT

---

에이전트 context를 정리하는 데 도움이 됐다면 ⭐를 눌러 더 많은 개발자가 이 프로젝트를 찾을 수 있게 해 주세요.
