# tiger-audio 유지보수 지침

tiger-audio는 음성, 효과음, 음악을 로컬에서 생성하는 독립 CLI입니다. 사용자가 엔진을 직접 설치하거나 별도 서비스와 에이전트 도구를 실행할 필요가 없도록 유지합니다.

## 작업별 출발점

먼저 `git status --short`로 기존 변경을 확인합니다. [문서 색인](docs/README.md)에서 변경할 동작의 설계 근거와 검증 범위를 찾습니다.

| 바꾸려는 동작 | 먼저 확인할 곳 |
|---|---|
| 옵션, 기본값, 종료 코드, 진단 | [cli.py](src/tiger_audio/cli.py)의 `parser`, `validate`, `inspect_engine`, `main`과 [명령 계약](SPEC.md#명령과-결과) |
| 엔진 업데이트, 설치, 빌드, 재사용 | [engines.json](src/tiger_audio/engines.json)의 고정값과 [runtime.py](src/tiger_audio/runtime.py)의 `Runtime` |
| 다운로드 중단, 이어받기, 해시 검증 | [assets.py](src/tiger_audio/assets.py)의 `transfer`, `fetch`와 [다운로드 테스트](tests/test_cli.py)의 `Downloads` |
| 엔진 호출, 응답 해석, WAV 저장 | [generate.py](src/tiger_audio/generate.py)의 엔진별 함수, `inspect_wav`, `publish` |
| 대본 분할, 발음, 음성 합성 | [speech.py](src/tiger_audio/speech.py)와 [음성 입력 규칙](SPEC.md#음성과-언어-선택) |

## 변경할 때 지킬 동작

- `--help`, `--version`, `doctor`는 설치나 다운로드 없이 동작해야 합니다. 생성할 때만 필요한 자산을 확인 질문 없이 준비합니다. 진행 상황은 표준 오류로 보내고 `--json`의 표준 출력은 자동화 도구가 읽을 수 있게 유지합니다.
- 기본 음성은 한국어 F2입니다. 다른 화자는 선택한 프리셋만 추가하고 무보컬 음악은 플래너 없이 생성합니다. 선택한 화자나 보컬을 준비할 수 없으면 원인과 복구 방법을 알립니다. 다른 결과로 대체하지 않습니다. 메모리가 모자라 VoxCPM2를 실행할 수 없을 때도 Supertonic을 제안만 합니다.
- 다운로드는 크기와 SHA-256을 확인한 뒤 확정합니다. 생성 결과는 WAV 검사를 통과한 뒤에만 지정 경로로 옮깁니다. 분할 출력은 전체가 성공해야 하며 동시 실행 시에도 기존 파일을 덮어쓰지 않습니다.
- 엔진을 갱신할 때 소스, 모델, 의존성의 고정값과 [라이선스 고지](THIRD_PARTY.md)를 함께 확인합니다. 고정값을 바꿀 때는 해당 엔진으로 짧은 음원을 하나 만들어 확인한 뒤 `checked_on`을 갱신합니다. 새 버전을 조회하고 올리지 않기로 했으면 `held`에 리비전과 이유를 적고 날짜를 갱신합니다. 빌드 옵션이나 자체 패치를 바꾸면 런타임 키에 반영되는지 확인합니다. 가중치, 가상환경, 빌드 결과, 캐시와 생성 샘플은 저장소와 배포본에서 제외합니다.

## 검증

저장소 루트에서 [프로젝트의 Python 요구 버전](pyproject.toml)을 만족하는 인터프리터로 실행합니다. 단위 테스트에는 모델이나 네트워크가 필요 없습니다.

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
ruff check src tests
ruff format --check src tests
```

평소 사용하는 `tiger-audio` 명령은 이전 설치본일 수 있습니다. 설치나 진단을 바꿨다면 아래처럼 현재 소스를 별도 도구 환경에 설치합니다. 빈 루트에서 `doctor`를 실행해도 모델과 런타임이 생기지 않아야 합니다.

```bash
(
  set -eu
  work="$(mktemp -d)"
  export UV_TOOL_DIR="$work/tools" UV_TOOL_BIN_DIR="$work/bin"
  export TIGER_AUDIO_HOME="$work/home"
  unset TIGER_AUDIO_MODEL_SOURCE
  uv tool install . --python 3.12.13
  "$work/bin/tiger-audio" doctor --json
  test ! -e "$TIGER_AUDIO_HOME"
)
```

실제 생성이 필요한 변경은 같은 괄호 안에서 마지막 검사 뒤에 해당 엔진 명령을 추가합니다. 출력은 `$work` 아래의 새 경로로 지정합니다. 첫 실행은 [다운로드 비용](README.md#첫-실행과-다운로드)이 들 수 있습니다. 사용자의 기존 모델, 실행 환경과 캐시는 수정하거나 삭제하지 않습니다.

설치 경로가 바뀌면 첫 실행, 재실행, 네트워크 차단, 중단 후 복구를 확인합니다. 합성 결과가 바뀌면 [검증 기준](SPEC.md#검증-기준)에 따라 WAV 전체를 디코딩하고 길이와 신호를 확인합니다. 청취한 항목과 미검증 항목을 구분해 기록합니다.

## 문서 갱신

사용법은 [README](README.md)와 도움말에, 동작 계약은 [설계서](SPEC.md)에 반영합니다. 실제 측정에는 [실행 기록](VERIFICATION.md)처럼 버전, 장비와 조건을 명시합니다. 설계가 바뀌면 [결정 기록 관리 방법](docs/README.md#결정-기록-관리)에 따라 기존 근거와 새 결정을 연결합니다.
