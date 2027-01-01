# agents-context-router

[English](README.md) | [日本語](README.ja.md) | **한국어** | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md)

**공통 규칙은 `AGENTS.md`에 두고 작업에 필요한 가이드만 읽으세요.**

`agents-context-router`는 비대해진 `AGENTS.md`를 작은 공통 규칙(kernel)과 작업별 wiki topic으로 정리하는 스킬입니다. 가벼운 Python 스크립트로 선택한 topic만 출력하고, 기록은 매 작업의 context에 넣지 않고 보관합니다.

![E_CAPTCHA를 조사할 때 공통 규칙과 debugging을 합해 3,494 B를 읽습니다.](assets/task-context.svg)

[예제 프로젝트](evals/fixtures/routed/)에서 개발 서버 포트를 확인할 때는 공통 규칙(2,704 B)만 읽으면 됩니다. `E_CAPTCHA`가 발생하면 `debugging`을 읽고 해당 항구의 데이터 수집을 일시 중지하라는 지침을 확인합니다(총 3,494 B). 롤백도 계획한다면 `build-deploy`를 추가합니다(총 4,048 B).

수치는 `check`가 표시한 공통 파일과 선택한 주제의 바이트 수를 더한 값입니다. 스킬은 실제 작업 세 가지를 골라 정리 전후에 읽는 문서 크기를 비교합니다. 토큰 수는 클라이언트에 따라 달라집니다. 지침이 짧고 모든 작업에 필요하다면 그대로 두세요.

## 주요 기능

- 분할 전후에 항상 로드되는 지침 파일의 크기를 측정합니다.
- 내용을 공통 규칙, 작업별 topic, history, 사용자 문서로 분류합니다.
- `wiki/ai-context.json`에서 topic을 파일 전체 또는 정확한 Markdown 제목에 연결합니다.
- 의존성이 없는 `scripts/ai-context.py`를 포함하며 `list`, `--find`, topic 출력, `check`를 지원합니다.
- 바이트 예산, 누락되거나 중복된 제목, 목록에 없는 topic, 연결되지 않은 wiki/history 파일을 검사합니다.
- 스킬을 제거한 뒤에도 router를 유지할 수 있도록 저장소 안에 관리 가이드를 추가합니다.

기본 예산은 루트 지침 파일 8 KiB, topic별 16 KiB입니다. topic이 한도를 넘으면 한도를 올리는 대신 나누세요.

0.x에서 업그레이드하기 전에 [마이그레이션 안내서](skills/agents-context-router/references/migration.md)를 읽어 주세요. 한 번에 하나의 프로젝트 루트만 사용합니다. Markdown 링크는 별도로 검사하세요.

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

`$` 메뉴에서 스킬을 직접 실행하세요. 일상적인 작업에서는 프로젝트의 `AGENTS.md` 표에 따라 topic을 바로 불러올 수 있습니다. 수동 실행 지원은 클라이언트마다 다를 수 있습니다.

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
pi install npm:agents-context-router
```

이 명령으로 설치하면 공개된 릴리스를 따라 업데이트되고, 다음 명령으로 설치하면 기본 브랜치를 따라 업데이트됩니다. 둘 중 하나만 설치된 상태로 유지하세요. Git에서 전환하려면 먼저 위의 npm 명령을 실행하고, 성공한 뒤에 `pi remove git:github.com/runkids/agents-context-router`를 실행하세요.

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

스킬을 직접 실행하세요. Codex에서는 `$`를 입력하고 **agents-context-router**를 선택합니다. Claude Code 플러그인에서는 `/agents-context-router:agents-context-router`를 입력합니다. 이어서 다음 예시처럼 요청을 작성하세요.

> “우리 `AGENTS.md`가 너무 커요. 작은 공통 규칙과 작업별 wiki topic으로 나눠 주세요.”

스킬은 현재 context를 측정하고 문서를 정리한 다음 router를 연결하고 결과를 검사합니다. 겹치는 `CLAUDE.md` 규칙도 다루며 마일스톤 기록은 원래 언어 그대로 보존합니다.

새 프로젝트에서는 기본적으로 `AGENTS.md`만 사용합니다. 기존 Claude 전용 지침은 유지하고 Claude Code가 공통 규칙을 직접 읽지 못할 때만 가져오기 지시문을 추가합니다.

프로젝트 루트에서 실행하세요. `wiki/` 안에서는 `python3 ../scripts/ai-context.py list`를 사용하세요. 작업에 맞는 주제가 분명하면 바로 불러오세요.

```bash
python3 scripts/ai-context.py list
python3 scripts/ai-context.py --find E_CAPTCHA
python3 scripts/ai-context.py debugging
python3 scripts/ai-context.py check
```

오류 코드나 기호만 알고 있다면 `--find E_CAPTCHA`로 라우팅된 줄에서 대소문자를 구분해 문자열을 그대로 검색하세요. 일치하는 topic마다 처음 일치한 위치와 가장 가까운 제목을 `debugging  wiki/debugging.md:16  Failure codes`처럼 목록 순서대로 한 번씩 표시합니다. 본문은 따로 불러오세요. 일치 항목이 없으면 출력 없이 상태 0으로, 소스를 읽을 수 없으면 부분 결과 없이 상태 1로 종료합니다.

`--suggest "worker failure rollback"`은 추천 목록만 표시합니다. 다른 언어의 키워드는 토픽의 `aliases`에 추가할 수 있습니다. 모델 호출을 한 번으로 줄이려면 먼저 로컬에서 `--pack --suggest "worker failure rollback" --budget 8000`을 실행하고 공통 규칙, 작업, 표준 출력을 함께 모델에 전달하세요. 추천이 없으면 공통 규칙만으로 충분한지 확인하세요. 예산을 초과하면 출력 없이 실패합니다.

토픽의 `sources`와 같은 수준에 `"required": ["make rollback ENV=prod"]`를 추가하면 `check`와 `--pack`이 필수 문구를 검사합니다. 다른 변경 사항은 `--diff HEAD`로 확인하세요. [평가 방법](evals/benchmark.md)도 참고하세요.

`audit`은 `check`와 같은 종료 코드를 사용하며 제목만 있는 주제, 커널과 중복되는 소스, 누락된 제목, 예외 규칙별 경로, 남은 바이트 수와 문서 검토 시점을 표시합니다. `--find`, `--suggest`, `--pack` 명령 끝에 `--explain`을 붙이면 각각 모든 일치 위치, 추천 근거, 소스별 바이트 수를 표준 오류에서 확인할 수 있습니다. 추천은 유니코드 NFC로 정규화하고 정확한 검색은 원문을 사용합니다. 라우팅된 `AGENTS.md` 옆의 재정의 파일과 섹션을 합칠 때 참조 링크 대상이 바뀔 가능성도 알려 줍니다.

빈 주제는 검사와 로드 시 오류가 납니다. 섹션을 옮기기 전후에 출력을 비교하세요. 예를 들어 롤백 절차를 `## Deploy`에서 같은 수준의 `## Recovery`로 옮기면 `Deploy`만 선택한 주제에서 절차가 빠져도 `check`를 통과할 수 있습니다.

`check`는 구조를 검증하며 사실의 정확성이나 정책 준수를 보장하지 않습니다. 특정 작업의 교훈은 topic에 두고, 모든 작업에 필요한 규칙만 kernel에 넣으세요. 생성된 유지보수 매뉴얼은 근거와 상태 기록, 원본 확인, 변경된 주장에 대한 집중 검토를 설명합니다.

## 저장소 구조

**이미 `docs/` 폴더가 있나요?** 기존 문서는 그대로 두고 새 가이드는 기본적으로 `wiki/`에 작성합니다. 배포 가이드에서 롤백 절차만 필요하다면 topic의 `sources`에 `{"path": "docs/deploy.md", "heading": "Rollback"}`을 추가해 해당 섹션을 직접 읽을 수 있습니다.

`docs/` 전체에서 topic에 연결되지 않은 페이지를 `check`로 찾으려는 경우에만 `wikiDir`을 `docs`로 설정하세요. 색인과 기록의 기본 경로가 `docs/README.md`와 `docs/history/`로 바뀝니다. 기존 경로를 유지하려면 `routerFile`과 `historyDir`을 각각 지정하세요. 설정 파일의 기본 경로는 여전히 `wiki/ai-context.json`입니다. [OKF 예시](skills/agents-context-router/references/okf.md)를 참고하세요.

```text
AGENTS.md                 항상 로드하는 규칙과 topic 목록
wiki/ai-context.json      topic과 문서의 매핑
scripts/ai-context.py     topic 출력 및 문서 검사
wiki/<topic>.md           작업별 가이드와 runbook
wiki/history/*.md         기본 context에서 제외되는 날짜별 기록
wiki/README.md            Wiki 안내 및 기록 목록. 최신 주제는 list로 확인
```

포함된 스크립트는 Python 표준 라이브러리만 사용합니다(Python 3.8 이상).예시는 `python3`를 사용합니다. Windows에서는 `python` 또는 `py -3`를 사용하세요. 스킬이 라우터를 설치할 때 알맞은 명령을 고릅니다. 제목을 정확히 참조하며, 제목이 없거나 중복되면 실패하므로 제목이 바뀐 뒤 잘못된 지침이 조용히 로드되지 않습니다.

## 기여

**새 기능이 핵심 작업 흐름을 더 복잡하게 만든다면 그만큼의 이점이 있어야 합니다.** 제안 검토 기준과 버그 신고 및 변경 사항 제출 방법은 [기여 가이드](CONTRIBUTING.md)를 참고하세요.

유지보수용 `agents-context-router-code-review`와 `agents-context-router-release`는 Skillshare project mode로 관리합니다. `skillshare install -p`, `skillshare sync -p`를 실행하면 `universal`과 `claude`에 동기화됩니다. [리뷰 가이드](docs/review.md)와 [릴리스 가이드](docs/releasing.md)를 참고하세요. 이 두 skill은 공개 router skill 번들에 포함되지 않습니다.

## 라이선스

MIT

---

에이전트 context를 정리하는 데 도움이 됐다면 ⭐를 눌러 더 많은 개발자가 이 프로젝트를 찾을 수 있게 해 주세요.
