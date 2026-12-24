<h1 align="center">
  <img src="assets/tiger-audio.webp" alt="TigerAudio" width="460">
</h1>

Apple Silicon Mac과 Linux x86_64에서 음성, 효과음, 음악을 WAV 파일로 만듭니다. 한국어 내레이션은 F2 목소리로, 배경음악은 가사 없이 시작합니다. 처음 쓰는 엔진만 자동으로 설치하고 내 컴퓨터에서 합성합니다.

## 첫 파일 만들기

[uv](https://docs.astral.sh/uv/getting-started/installation/)와 Git을 준비하세요. 기본 음성과 효과음은 두 환경 모두 CPU로 생성합니다. 음악과 VoxCPM2 음성을 만들 때만 컴파일러가 필요합니다.

- **Linux x86_64**에서는 glibc 2.28 이상이 필요합니다. 음악과 VoxCPM2 음성도 CPU로 생성하므로 별도 GPU가 필요 없습니다. Ubuntu와 Debian에서 빌드 도구가 없다면 `sudo apt install build-essential`로 설치하세요.
- **Apple Silicon Mac**에서는 음악과 VoxCPM2 음성에 Metal을 사용합니다. Apple 명령줄 개발 도구가 없다면 `xcode-select --install`로 설치하세요.

```bash
uv tool install git+https://github.com/MTGVim/tiger-audio --python 3.12.13
```

셸에서 명령을 찾지 못하면 `uv tool update-shell`을 실행한 뒤 터미널을 다시 여세요. 설치 후에는 어느 폴더에서든 원하는 명령을 실행할 수 있습니다.

```bash
tiger-audio tts "안녕하세요." -o voice.wav
tiger-audio sfx "soft cinematic whoosh" -o whoosh.wav
tiger-audio music "warm ambient piano" --duration 30 -o bgm.wav
```

출력에는 새 경로를 지정하세요. 상위 폴더는 자동으로 만들며 기존 파일은 덮어쓰지 않습니다.

**생성 음성을 사용할 때는 AI로 합성한 사실을 표시하세요.** 예를 들어 영상 설명에 “이 음성은 AI로 합성되었습니다.”를 넣을 수 있습니다. [모델별 사용 조건](THIRD_PARTY.md)을 확인하세요.

## 업데이트

위 명령으로 설치하면 GitHub의 `main` 브랜치에서 최신 커밋을 가져옵니다. 새 커밋을 적용하려면 다음 명령을 실행하세요.

```bash
uv tool upgrade tiger-audio
```

CLI 버전 번호가 같아도 최신 커밋을 받을 수 있습니다. 호환되는 모델과 실행 환경은 그대로 사용합니다.

## 첫 실행과 다운로드

명령을 실행하면 확인 질문 없이 준비부터 생성까지 진행합니다. 아래 용량은 모델, 엔진 파일과 Python 패키지의 합계입니다. uv가 따로 설치하는 Python, 빌드 임시 공간과 캐시는 빠져 있습니다.

| 처음 쓰는 기능 | Linux 다운로드 | Mac 다운로드 | Apple M4 Pro에서 걸린 시간 |
|---|---:|---:|---:|
| 한국어 F2 | 약 442 MB | 약 439 MB | 약 22초 |
| 게임 대사 (PulipTTS) | 약 43 MB | 약 40 MB | 약 10초 |
| 연기하는 목소리 (VoxCPM2) | 약 2.39 GB | 약 2.42 GB | 다운로드를 빼고 약 77초 |
| 효과음 | 약 153 MB | 약 121 MB | 약 37초 |
| 무보컬 음악 | 약 2.60 GB | 약 2.63 GB | 30초 곡에 약 91초 |
| 음악 설치 후 보컬 추가 | 약 710 MB | 약 710 MB | 30초 곡에 약 39초 |

인터넷 속도와 장비에 따라 달라집니다. 터미널에서는 큰 파일의 진행률, 받은 용량, 속도와 예상 남은 시간을 표시합니다. 빌드나 합성이 길어지면 경과 시간을 알립니다. 일시적인 다운로드 오류는 최대 세 번 더 시도합니다. 중단했거나 연결이 끊겼다면 **같은 명령을 다시 실행하세요.** 서버가 이어받기를 지원하면 받던 위치부터 계속합니다. 완료한 파일은 크기와 SHA-256을 확인해 재사용합니다.

이미 준비된 기능은 오프라인에서 실행할 수 있습니다. 새 화자나 보컬 모델을 처음 쓰려면 해당 파일이 필요합니다. 선택한 파일을 구하지 못하면 원인과 재시도 방법을 알립니다.

## 음성

```bash
tiger-audio tts "Good morning." --lang en --voice M2 -o english.wav
tiger-audio tts "おはようございます。" --lang ja -o japanese.wav
tiger-audio tts --file narration.txt -o narration.wav
tiger-audio tts --file narration.txt --split -o clips --json
```

- 엔진을 고르지 않으면 Supertonic으로 읽습니다. `--voice`는 F1~F5, M1~M5 중 하나입니다. 기본 실행에서는 F2만 받고 다른 화자는 선택할 때 해당 프리셋만 추가합니다.
- `--lang`은 읽을 언어입니다. 기본값은 `ko`이고 다음 실행에도 그대로 적용되는 설정은 없습니다. 언어를 바꿔도 같은 모델을 쓰며 번역은 하지 않습니다. 31개 코드의 목록은 `tiger-audio tts --help`에서 볼 수 있습니다.
- UTF-8 대본은 한 파일로 읽습니다. `--split`을 주면 모델을 한 번만 불러와 빈 줄을 건너뛰고 새 폴더에 `001.wav`, `002.wav` 순으로 저장합니다. JSON에는 원본 줄 번호도 들어갑니다.

### 게임 대사

게임 대사나 짧은 안내에는 PulipTTS를 고르세요. 한국어만 읽는 가벼운 엔진입니다. 화자는 `baram`(기본), `pulip`, `seori`입니다.

```bash
tiger-audio tts "문이 열렸어요. 서둘러요!" --engine pulip -o door.wav
tiger-audio tts "거기 누구냐!" --engine pulip --pitch -2 --speed 1.1 --pitch-range 1.3 -o guard.wav
```

- 말투는 네 가지로 조절합니다. 범위와 기본값은 제작자의 공식 데모와 같습니다.

  | 옵션 | 범위 | 기본값 | 조절하는 것 |
  |---|---|---:|---|
  | `--speed` | 0.75~1.35 | 1 | 말하는 속도 |
  | `--pitch` | -3~3 | 0 | 음높이 (반음) |
  | `--pitch-range` | 0.6~1.4 | 1 | 억양 폭. 작을수록 단조롭습니다 |
  | `--pause` | 0.06~0.8 | 0.22 | 문장과 줄 사이의 쉼 (초) |

- 사전에 없는 영어는 철자로 읽고, `H100`처럼 글자와 붙은 숫자나 한자는 빠뜨릴 수 있습니다. 이런 말은 표준 오류와 `--json` 결과의 `respell`에 표시됩니다. 한글 발음으로 고쳐 다시 만드세요.
- 버전 번호, 날짜 범위와 음수는 `respell`에 나오지 않아도 한글로 적으세요. 예를 들어 `v1.2.3`은 "버전 일 점 이 점 삼", `-5도`는 "영하 오 도"로 씁니다.

### 연기하는 목소리

등장인물의 대사처럼 감정을 살려야 하면 VoxCPM2를 고르세요. 정해진 화자 대신 글로 쓴 설명에 맞춰 목소리를 만듭니다. 마음에 드는 목소리가 나오면 그 WAV를 `--reference`로 넘겨 다음 대사에도 같은 목소리를 씁니다.

```bash
tiger-audio tts "오늘 회의가 세 개나 있었어요. 집에 오니까 벌써 아홉 시네요." --engine voxcpm2 --style "30대 한국인 남성 직장인, 낮고 지친 목소리" --seed 11 -o worker.wav
tiger-audio tts "아, 오늘은 진짜 못 하겠다." --engine voxcpm2 --reference worker.wav --style "한숨을 쉬며 지친 말투" -o line-1.wav
```

- `--style`에는 나이, 성별, 음색과 말투를 씁니다. `--reference`와 함께 쓰면 목소리는 참조 음원에서, 말투는 설명에서 가져옵니다. 둘 중 하나는 필요합니다.
- `--reference`는 소리가 있는 1~30초 길이의 16비트 PCM WAV를 받습니다. **실제 사람의 목소리는 본인이나 권한이 있는 당사자가 허락한 경우에만 쓰세요.** 사칭, 사기와 허위 정보에는 쓸 수 없습니다. 다른 합성 음성을 복제할 수도 있지만 원래 엔진으로 직접 읽는 편이 낫습니다.
- 대본이 여러 줄이고 `--reference`가 없으면 첫 구절에서 만든 목소리로 끝까지 읽습니다. `--split`도 함께 쓸 수 있습니다.
- `--seed`를 생략하면 무작위로 정하고 `--json` 결과에 남깁니다. 문장이 끝나지 않으면 파일을 저장하지 않고 다른 시드를 안내합니다.
- 사용할 수 있는 메모리가 약 3.5 GB보다 적으면 다운로드 전에 멈추고 필요한 용량과 현재 용량을 알립니다. Supertonic을 실행할 메모리가 있을 때만 Supertonic을 함께 제안합니다. 엔진을 자동으로 바꾸지는 않습니다.

## 효과음

```bash
tiger-audio sfx "page turn" -o turn.wav
tiger-audio sfx --sound page/turn -o paper.wav
tiger-audio sfx --sound lock/latch -o latch.wav
tiger-audio sfx "rain" --loop --duration 20 -o rain.wav
tiger-audio sfx --sound page/turn --n 3 -o page-variations
tiger-audio sfx --set film -o film-effects --json
```

Earshot은 영어 설명과 가까운 카탈로그 항목을 찾아 합성합니다. 선택된 ID를 확인하고 같은 소리를 다시 요청할 때 `--sound`를 쓰세요. 반영할 수 없는 조건이 있으면 파일을 저장하지 않고 누락된 조건과 가능한 후보를 알려 줍니다.

- `--loop`는 영어 설명으로 반복 재생할 효과음을 요청합니다. `--no-loop`는 한 번만 재생하도록 요청합니다. `--duration`으로 길이를 지정하면 실제 길이가 요청과 0.1초 넘게 차이 나는 결과는 저장하지 않습니다.
- `--n`은 변형 수(1~12)입니다. 두 개 이상이면 새 폴더를 지정하세요. `--set`은 `ui`, `game`, `arcade`, `film` 중 하나를 새 폴더에 만들고 `manifest.json`을 함께 저장합니다.

## 음악과 보컬

```bash
tiger-audio music "light jazz funk with brushed drums" --duration 60 --bpm 100 --seed 4151 -o jazz.wav
printf '%s\n' '[Verse]' '창문을 열면 바람이 불어' '고요한 아침이 방 안을 채워' > lyrics-ko.txt
tiger-audio music "acoustic folk, solo vocal" --duration 30 --lyrics-file lyrics-ko.txt -o song.wav
```

음악 설명은 영어로 씁니다. `--duration`은 1~600 사이의 정수 초입니다. `--bpm`은 20~300, `--seed`는 0~4294967295 범위에서 선택할 수 있습니다. 합성한 곡의 길이는 결과에 표시됩니다. 편집할 때는 이 실측 길이를 사용하세요.

`--seed`를 생략하면 실행할 때마다 무작위로 정합니다. `--json` 결과의 `seed` 값을 다음 실행에 지정해 같은 조건을 다시 요청할 수 있습니다.

음악 신호가 한쪽으로 크게 치우치면 파일을 저장하지 않습니다. 이때는 `--seed` 값을 바꾸거나 설명을 수정해 다시 실행하세요.

UTF-8 가사를 `--lyrics-file`로 전달하면 보컬 생성에 필요한 플래너를 추가로 준비합니다. 기본 가사 언어는 한국어입니다. 영어 가사라면 `--lang en`을 함께 쓰세요. `tiger-audio music --help`에서 가능한 50개 코드를 확인할 수 있습니다. 가사 전달과 보컬 유무는 결과를 들어 보고 판단하세요.

## 상태 확인과 자동화

```bash
tiger-audio --help
tiger-audio doctor
tiger-audio doctor --json
tiger-audio tts "오늘의 소식입니다." -o news.wav --json
```

`doctor`는 다운로드 없이 설치 경로, 버전, 고정한 버전을 마지막으로 점검한 날짜(`checked_on`), 엔진별 파일 크기, 준비된 화자와 음악 모드, 누락 파일을 확인합니다. `not_installed`는 아직 쓰지 않은 엔진입니다. `incomplete`라면 해당 생성 명령을 다시 실행하세요. 디스크 전체 사용량은 공유 Python과 캐시까지 포함하므로 더 큽니다.

모든 하위 명령은 `--json`을 지원합니다. 진행 상황은 표준 오류로 보내며 표준 출력에는 JSON 객체 하나를 씁니다. 성공 시 `files`에 절대 경로와 길이, 채널, 샘플레이트를 담습니다. 생성 실패 시 `error.message`와 `error.hint`를 확인하세요. 종료 코드는 성공 0, 입력 오류 2, 설치·환경 오류 3, 합성·출력 오류 4, 사용자 중단 130입니다.

## 저장 위치와 제거

기본 폴더는 `~/.tigeraudio/`입니다. 모델은 `models/`, 격리된 실행 환경은 `runtimes/`, 다운로드와 빌드 캐시는 `cache/`에 둡니다. 위치를 바꾸려면 첫 실행 전에 `TIGER_AUDIO_HOME`을 지정하세요. 기존 모델이 있으면 `TIGER_AUDIO_MODEL_SOURCE`에 Supertonic의 `onnx/`와 `voice_styles/`가 있는 상위 폴더 또는 음악이나 VoxCPM2의 GGUF 파일이 있는 폴더를 지정할 수 있습니다. 일치하는 파일만 복사하고 빠진 파일은 내려받습니다.

`uv tool uninstall tiger-audio`는 CLI를 제거합니다. 모델, 런타임과 출력 파일은 남습니다. uv 도구 환경과 설치 캐시, Apple 개발 도구의 캐시는 각 도구에서 관리합니다.

## 검증과 라이선스

Apple M4 Pro에서 한국어·영어·일본어 음성, 효과음, 무보컬 음악과 한국어·영어 가사 입력을 검증했습니다. VoxCPM2는 Apple M4 Pro에서만 실행했으며 Linux에서의 합성은 아직 검증하지 않았습니다. Ubuntu 24.04의 Intel N100(메모리 3.8 GiB)에서 CPU로 한국어 음성, 효과음, 배경음악과 한국어 가사를 넣은 곡을 생성했습니다. 설치 후 8초 음악 생성에 약 1분 53초가 걸렸습니다. 짧은 곡은 끝부분이 길게 비기도 합니다. 편집 전 실제 소리가 이어지는 구간을 확인하세요. [실행 기록](VERIFICATION.md) · [제품 설계](SPEC.md) · [제작 기록 조사](RESEARCH.md)

자체 코드는 [MIT](LICENSE)입니다. 엔진과 모델에는 [각 배포처의 조건](THIRD_PARTY.md)이 적용됩니다. 개발용 테스트는 `PYTHONPATH=src python3 -m unittest discover -s tests`로 실행할 수 있습니다.

저장소의 [문서 색인](docs/README.md)에서 아키텍처 결정과 그 근거를, [유지보수 지침](AGENTS.md)에서 변경할 코드와 검증 방법을 찾을 수 있습니다.
