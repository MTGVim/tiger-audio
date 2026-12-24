# tiger-audio 실행 검증

## v0.0.6 PulipTTS 음성

2026년 12월 24일 Apple M4 Pro에서 별도 uv 도구 환경과 빈 `TIGER_AUDIO_HOME`에 설치해 합성했습니다.

| 실행 | 결과 |
|---|---|
| 첫 설치, 다운로드와 네 줄 분할 합성 | 9.71초. 2.65초, 5.73초, 5.12초, 2.91초 분량의 24 kHz 모노 WAV를 만들었습니다. |
| 설치 뒤 한 문장 합성 | 0.88초에 1.89초 분량을 만들었습니다. |
| 네트워크를 막고 `seori`로 합성 | 다운로드 없이 성공했습니다. |
| `Kubernetes`, `H100`, `漢字`가 든 대본 | 세 말이 모두 `respell`에 나왔고, 사전에 있는 `TypeScript`는 나오지 않았습니다. |
| 한자와 가나만 있는 대본 | 종료 코드 4로 끝났고 파일이 남지 않았습니다. |
| 최대 메모리 | 약 106 MB였습니다. macOS의 `maximum resident set size` 기준입니다. |

같은 두 문장을 `baram`으로 읽고 옵션을 하나씩 양 끝값으로 바꿨습니다. 음높이는 자기상관으로 추정한 값이고, 억양 폭은 음높이의 15~85백분위 차이입니다.

| 옵션 | 최솟값 → 기본값 → 최댓값 |
|---|---|
| `--speed` | 길이 4.00초 → 3.05초 → 2.41초 |
| `--pitch` | 중심 음높이 −3.1반음 → 0 → +3.0반음 |
| `--pitch-range` | 억양 폭 2.6반음 → 4.5반음 → 6.0반음 |
| `--pause` | 길이 2.89초 → 3.05초 → 3.63초 |

설치한 파일은 약 121 MB입니다. 숫자를 한글로 바꾼 결과는 글자로 확인했으며 소리로는 확인하지 않았습니다. Linux에서의 설치와 합성은 검증하지 않았습니다.

## v0.0.5 VoxCPM2 음성

2026년 12월 24일 Apple M4 Pro(메모리 24 GiB)에서 별도 `TIGER_AUDIO_HOME`에 설치하고 Metal로 합성했습니다. 모델 파일은 미리 받은 사본을 `TIGER_AUDIO_MODEL_SOURCE`로 넘겨 SHA-256을 확인한 뒤 재사용했습니다.

| 실행 | 결과 |
|---|---|
| 첫 설치, 빌드와 두 줄 분할 합성 | 76.8초. CMake와 소스 다운로드를 포함하고 모델 다운로드는 뺀 시간입니다. |
| 설치 뒤 설명으로 새 목소리 만들기 | 4.42초에 5.44초 분량을 만들었습니다. |
| 만든 WAV를 참조한 대사 3개 | 3.68초, 4.80초, 2.72초 분량의 48 kHz 모노 WAV를 만들었습니다. |
| 실행기의 최대 메모리 | 같은 모델 조합으로 14개 문장을 합성할 때 3.27 GB였습니다. macOS의 `peak memory footprint` 기준입니다. |

문장 14개를 언어 8비트와 음향 16비트 조합으로도 합성해 비교했습니다. 문장 길이의 비는 0.90~1.08이었고 비정상적으로 긴 무음은 없었습니다. 한 사람이 엔진 이름을 가린 채 듣고 두 조합의 차이를 구별하지 못했습니다. 청취자가 한 명이고 대본이 둘이라 일반적인 품질 비교로 볼 수는 없습니다.

기존 엔진 세 개의 런타임 키는 두 플랫폼에서 v0.0.4와 같아 다시 빌드하지 않습니다. 긴 문장에서 드물게 생기는 붕괴는 재현하지 못했습니다. Linux에서의 VoxCPM2 빌드와 합성은 검증하지 않았습니다.

## v0.0.4 음악 길이

Apple M4 Pro에서 기존 모델과 Metal 런타임의 격리 사본을 사용했습니다. 아래 출력은 모두 48 kHz 스테레오 PCM 16비트 WAV이며 FFmpeg로 끝까지 디코딩했습니다.

| 요청 | 시드 | 실측 WAV | 관찰 |
|---|---:|---:|---|
| 무보컬 1초 | 101 | 1.040초 | 짧은 피아노 입력에서 성공했습니다. 이전 세 번의 짧은 시도는 큰 직류 편향으로 저장을 거부했습니다. |
| 무보컬 600초 | 42 | 600.000초 | 77.48초에 생성했습니다. 끝의 약 10.5초는 −50 dBFS 아래였습니다. |
| 한국어 가사 1초 | 101 | 21.200초 | 계획한 오디오 코드를 그대로 사용했습니다. 요청 길이와 실측 길이를 함께 반환했습니다. |
| 한국어 가사 600초 | 42 | 600.000초 | 107.82초에 생성했습니다. 계획기의 3,101개 중 합성기가 처리할 수 없는 마지막 101개를 줄였습니다. |

격리 uv 설치본에서 0초와 601초 요청은 종료 코드 2였고 출력 파일을 만들지 않았습니다. Linux의 새 범위와 가사 전달 및 음악의 청취 품질은 미검증입니다.

## v0.0.3 효과음 CLI

Apple Silicon Mac에서 검증된 Earshot 런타임 사본과 새 출력 경로를 사용했습니다. `page/turn --n 2`는 WAV 2개를 저장했습니다. 20초 빗소리는 반복 모드 20.000초, 단발 모드 19.991초였고 각 모드가 JSON에 표시됐습니다. `ui` 17개, `game` 22개, `arcade` 16개, `film` 17개 WAV와 각 세트 목록을 확인했습니다. 효과음은 WAV 기술 검사를 통과했습니다. 청취와 Linux에서의 신규 효과음 옵션 실행은 미검증입니다.

격리된 uv 도구 환경에서 로컬 Git 원본을 사용해 v0.0.2를 설치한 뒤 `uv tool upgrade tiger-audio`로 v0.0.3 갱신을 확인했습니다. 갱신 중 모델과 엔진 런타임은 설치되지 않았습니다.

## v0.0.2 Intel N100 실기

2026년 12월 13일 Intel N100 4코어, 메모리 3.8 GiB, 스왑 4 GiB, Ubuntu 24.04.4 x86_64, glibc 2.39에서 CPU로 실행했습니다. uv 0.11.7로 전용 폴더에 CLI와 Python 3.12.13을 설치하는 데 2.54초가 걸렸습니다. 설치 전후에 사용자의 기존 실행 환경과 모델은 변경하지 않았습니다.

```bash
tiger-audio tts "안녕하세요. 오늘은 자전거를 타는 날입니다." -o voice.wav --json
tiger-audio sfx --sound page/turn -o page.wav --json
tiger-audio music "warm ambient piano" --duration 8 --seed 42 -o music.wav --json
printf '%s\n' '[Verse]' '창문을 열면 바람이 불어' '고요한 아침이 방 안을 채워' > lyrics.txt
tiger-audio music "acoustic folk, solo vocal" --lyrics-file lyrics.txt --duration 10 --seed 42 -o song.wav --json
```

| 요청 | 첫 설치와 생성 | 오프라인 재실행 | 최대 RSS(최초 / 재실행) | WAV 길이(최초 / 재실행) |
|---|---:|---:|---:|---:|
| 한국어 F2 | 34.96초 | 13.93초 | 484 / 484 MiB | 3.148 / 3.188초 |
| Earshot `page/turn` | 19.53초 | 7.44초 | 273 / 261 MiB | 1.112 / 1.112초 |

음성은 AI로 합성했습니다. 효과음은 재실행 전후 SHA-256이 일치했습니다. 메모리는 Linux `/usr/bin/time`이 보고한 프로세스 최대 상주 메모리입니다.

### 음악 실행 중 확인한 문제

- 첫 빌드에서는 사용자 폴더의 `cc`와 시스템 `c++`가 선택됐습니다. `readelf`와 `ldd`로 실행 파일의 RUNPATH에 Zig 캐시가 들어가 그 안의 `libc.so.6`을 불러오는 것을 확인했습니다. 최초 무보컬 요청은 178.95초, 가사 요청은 108.47초 뒤 종료 코드 4로 실패했습니다. 진단용으로 해당 프로세스에서만 시스템 라이브러리를 우선하자 실행됐습니다. 수정본은 시스템 컴파일러를 우선하고 실행 파일에 빌드 경로를 넣지 않습니다.
- `warm ambient piano`를 8초, 시드 4151로 요청하면 피크는 −1 dBFS지만 좌우 채널의 평균이 각각 전체 진폭의 78.7%, 36.4%였습니다. 에뮬레이션에서도 바이트가 같은 파일이 나왔고, Mac의 Metal에서도 같은 조건으로 큰 직류 편향이 재현됐습니다. 이 파일은 음악 성공 사례에서 제외했습니다. 수정본은 [출력 검사](SPEC.md#출력과-실패-처리)에서 이런 신호를 거부합니다. Mac에서는 종료 코드 4와 출력 경로가 비어 있음을 확인한 뒤 시드 42로 유효한 WAV를 생성했습니다.

### 수정 후 오프라인 검증

수정한 wheel을 오프라인으로 다시 설치했습니다. N100과 Mac에서 단위 테스트 19개가 각각 통과했습니다. N100에서 기존 모델과 소스 캐시를 재사용해 네트워크가 차단된 상태로 새 Linux 런타임을 빌드했습니다. CMake가 `/bin/cc`와 `/bin/c++`를 선택했습니다. 두 실행기 모두 RPATH와 RUNPATH가 없었고 별도 환경 변수 없이 시스템의 `libc.so.6`을 불러왔습니다. 이전 시드 4151 결과는 새 출력 검사에서 종료 코드 4에 해당하는 오류로 거부했습니다.

| 요청 | 포함한 작업 | 소요 시간 | 최대 RSS | WAV 길이 |
|---|---|---:|---:|---:|
| 피아노, 시드 42 | 합성기 빌드와 생성 | 3분 25.64초 | 1,856,784 KiB | 8초 |
| 한국어 가사, 시드 42 | 플래너 추가 빌드와 생성 | 3분 58.14초 | 1,843,068 KiB | 9.6초 |
| 피아노, 시드 43 | 설치된 합성기로 재실행 | 1분 52.85초 | 1,778,788 KiB | 8초 |

FFmpeg로 세 파일을 끝까지 디코딩했습니다. 시드 42의 피아노는 20 Hz 고역 통과 필터를 적용해 측정했을 때 3.52초부터 끝까지 약 4.48초간 신호가 −60 dBFS 아래였습니다. [실행기가 요청 길이로 정하는 프레임 수](https://github.com/ServeurpersoCom/acestep.cpp/blob/973517be024ff8b6bbd50e0adc9e308ab2ed71b3/src/pipeline-synth-ops.cpp#L314-L334)는 소리가 이어지는 시간을 보장하지 않습니다. 음악이 일찍 끝난 원인은 확인하지 못했습니다. 보컬 유무와 발음, 음악적 품질은 청취로 평가하지 않았습니다. N100에서 장시간 곡은 시험하지 않았습니다.

마지막 `doctor`에서 세 엔진 모두 `ready`였고 음악 두 모드를 모두 사용할 수 있었습니다. 검증 후 N100의 전용 설치, 모델, 캐시와 샘플을 삭제해 5,100,920,832바이트를 회수했습니다. Mac의 이번 Linux 검증용 임시 파일도 삭제했습니다.

## v0.0.2 Linux x86_64 CPU

2026년 12월 13일 Apple M4 Pro의 Docker Desktop에서 Ubuntu 24.04.5 x86_64(glibc 2.39)를 에뮬레이션했습니다. 아래는 N100 실기 검증 전의 기록입니다. 무보컬 음악은 후속 신호 검사에서 불합격했습니다.

별도 uv 도구 환경과 빈 `TIGER_AUDIO_HOME`에서 Python 3.12.13으로 CLI를 설치했습니다. [엔진 명세](src/tiger_audio/engines.json)의 소스와 모델은 v0.0.1과 같습니다. Linux용 Python 패키지 13개는 배포처에서 받아 크기와 SHA-256을 확인했습니다. Supertonic 3의 ONNX와 ACE-Step 1.5 Turbo의 GGUF는 읽기 전용으로 연결한 기존 모델에서 `TIGER_AUDIO_MODEL_SOURCE`로 복사했습니다. 첫 실행 시간에는 가중치를 인터넷에서 내려받는 시간이 빠져 있습니다.

```bash
tiger-audio tts "안녕하세요. 오늘은 자전거를 타는 날입니다." -o voice.wav --json
tiger-audio sfx --sound page/turn -o page.wav --json
printf '%s\n' '안녕하세요.' '' '반갑습니다.' > narration.txt
tiger-audio tts --file narration.txt --split -o clips --json
tiger-audio sfx "soft cinematic whoosh" -o whoosh.wav --json
tiger-audio music "warm ambient piano" --duration 8 --seed 4151 -o music.wav --json
printf '%s\n' '[Verse]' '창문을 열면 바람이 불어' '고요한 아침이 방 안을 채워' > lyrics.txt
tiger-audio music "acoustic folk, solo vocal" --lyrics-file lyrics.txt --duration 10 --seed 42 -o song.wav --json
```

음악은 `build-essential`을 설치한 환경에서 `Runtime("ace-step").prepare(vocal=True)`로 합성기와 플래너를 함께 준비했습니다. CMake 설치, 빌드와 모델 복사에 77.57초가 걸렸습니다. 대본 분할부터는 컨테이너의 네트워크를 끊었습니다. 이후 같은 환경에 wheel을 오프라인으로 재설치하고 새 출력 경로로 재실행했습니다.

| 요청 | 첫 실행 | 오프라인 재실행 | 첫 실행 최대 RSS | 첫 WAV 길이 |
|---|---:|---:|---:|---:|
| 한국어 F2 | 설치 포함 12.66초 | 5.37초 | 529,888 KiB | 3.208초 |
| Earshot `page/turn` | 설치 포함 17.41초 | 4.19초 | 407,392 KiB | 1.112초 |
| 배경음악 8초(신호 불량) | 준비 후 47.56초 | 49.91초 | 743,804 KiB | 8.000초 |
| 한국어 가사 10초 | 메모리 조정 후 92.48초 | 추가 측정 없음 | 747,108 KiB | 9.600초 |

최대 RSS는 Linux `/usr/bin/time`이 보고한 프로세스의 최대 상주 메모리입니다. 컨테이너에는 메모리 740 MiB, 스왑 포함 총 1,550 MiB를 허용했습니다. 플래너가 기본 8,192토큰을 예약했을 때 메모리 부족으로 강제 종료됐고 결과 파일은 남지 않았습니다. 같은 가사에 `--max-seq 2048`을 적용해 성공했습니다. 긴 가사에는 [입력 크기에 따른 한도](SPEC.md#배경음악과-보컬곡)를 적용합니다. 이 측정값으로 최소 메모리 사양을 정하지 않았습니다.

대본 분할은 4.99초에 두 파일(1.025초, 1.044초)을, 영어 설명으로 요청한 효과음은 4.62초에 한 파일(0.398초)을 만들었습니다. FFmpeg로 WAV를 끝까지 디코딩하고 샘플 값과 피크를 검사했습니다. 초기 검사에서는 무음과 클리핑이 발견되지 않았지만 시드 4151의 배경음악에서 큰 직류 편향을 놓쳤습니다. 같은 시드의 배경음악과 같은 ID의 효과음은 재실행 전후 SHA-256이 각각 일치했습니다. 음성은 AI로 합성했습니다. 발음, 효과음의 일치도, 보컬 유무와 가사 전달은 청취로 확인하지 않았습니다.

`doctor`가 집계한 모델과 실행 환경의 파일 크기는 음성 542.9 MB, 효과음 443.8 MB, 보컬 포함 음악 3,362.1 MB입니다. 공유 캐시 폴더는 `du -sh` 기준 942 MiB를 차지했습니다. 공유 파일을 중복 집계할 수 있어 수치를 합산하지 않았습니다.

같은 wheel을 Apple M4 Pro의 독립된 도구 환경에도 설치했습니다. 이전 Mac 런타임 키 세 개가 유지됐습니다. v0.0.1 자산을 복제한 뒤 네트워크와 원본 쓰기를 차단하고 한국어 F2, `page/turn`과 Metal 배경음악 8초를 생성해 전체 디코딩을 확인했습니다. 두 플랫폼에서 단위 테스트 18개가 각각 통과했고 빈 루트에서 `doctor`가 파일을 만들지 않았습니다.

## v0.0.1 Apple Silicon

2026년 12월 13일 Apple M4 Pro, 통합 메모리 24 GiB, macOS 27.2 arm64, uv 0.11.7에서 검증했습니다. 이 장비에서는 세 엔진이 모두 설치됐고 네트워크를 차단한 뒤에도 각각 새 WAV를 생성했습니다. v0.0.1에서는 다른 Mac과 Linux, Windows에서 시험하지 않았습니다.

## 설치와 실행 방법

빈 uv 도구 폴더와 별도 `TIGER_AUDIO_HOME`을 사용해 `uv tool install . --python 3.12.13`으로 설치했습니다. 저장소 밖에서 실행했습니다. 이후 기본 uv 도구 위치에도 설치해 `tiger-audio --version`이 0.0.1을 반환하고 `doctor --json`에서 세 엔진 모두 `ready`임을 확인했습니다. 아래 파일명은 저장소 밖 검토 폴더의 `samples/` 기준입니다. 음성은 AI로 합성했습니다.

```bash
tiger-audio tts "실내 자전거, 사흘은 열심히 탔는데, 나흘째엔 왜 옷걸이가 될까요?" -o voice.wav --json
tiger-audio tts "Good morning, it is time to ride." --lang en -o english.wav --json
tiger-audio tts "おはようございます。" --lang ja -o japanese.wav --json
tiger-audio tts --file narration.txt --split -o clips --json
tiger-audio sfx --sound page/turn -o page.wav --json
tiger-audio sfx "soft cinematic whoosh" -o whoosh.wav --json
tiger-audio music "warm ambient piano" --duration 30 --seed 489110626 -o warm-piano.wav --json
tiger-audio music "Playful breezy mellow jazz funk underscore for a short slice-of-life comic animation. Pizzicato upright bass, dry soft brushed rim clicks, muted nylon guitar plucks, light syncopated Rhodes piano chords. Intimate warm room, subtle swing, light pulse with room for narration, gently uplifting final cadence." --duration 60 --bpm 100 --seed 4151 -o bgm.wav --json
tiger-audio music "Gentle acoustic folk with solo female lead, sparse piano and guitar" --duration 30 --seed 42 --lyrics-file lyrics-ko.txt -o vocal.wav --json
tiger-audio music "Gentle acoustic folk with solo female lead, sparse piano and guitar" --duration 10 --seed 1231010639 --lyrics-file lyrics-en.txt --lang en -o vocal-en.wav --json
```

한국어 가사 파일의 첫 두 줄은 “창문을 열면 바람이 불어 / 고요한 아침이 방 안을 채워”입니다. 원본 가사 파일 두 개와 실행별 명령, 종료 상태 및 측정 로그는 검토 폴더에 두었습니다. 반복 실행은 다른 출력 경로를 지정했습니다.

## 실행 비용

한 번씩 잰 경과 시간입니다. 파일 크기와 메모리는 10진 MB 단위입니다. 최초와 재실행의 최대 상주 메모리는 각각 `/usr/bin/time -l`의 maximum resident set size이고, GPU 할당과 자식 프로세스 전체의 동시 사용량을 합산한 수치가 아닙니다. 디스크 증분은 해당 루트의 실행 전후 `du -sk` 차이입니다. 내려받을 크기는 [고정 파일 목록](src/tiger_audio/engines.json)의 합계이며 uv 관리 Python, 통신 오버헤드와 재시도를 포함한 실전송량은 측정하지 않았습니다.

| 기능과 측정 파일 | 최초 준비와 생성 | 오프라인 재실행 | 최대 상주 메모리 최초 / 재실행 | 디스크 증분 | 받을 파일 |
|---|---:|---:|---:|---:|---:|
| 한국어 F2 `voice.wav` | 22.01초 | 1.49초 | 559 / 578 MB | 821 MB | 439 MB |
| 종이 넘김 `page.wav` | 37.36초 | 2.12초 | 332 / 303 MB | 965 MB | 121 MB |
| 30초 피아노 `piano.wav` | 91.09초 | 5.22초 | 2,024 / 2,013 MB | 3,028 MB | 2,630 MB |
| 한국어 보컬 추가 `song.wav` | 39.49초 | 7.62초 | 2,864 / 2,863 MB | 730 MB | 710 MB |

음성 측정 루트에는 음악 빌드를 미리 시험한 파일이 있었고 Supertonic은 처음 설치했습니다. 효과음과 음악은 각각 빈 루트에서 시작했습니다. 보컬은 무보컬 설치에 플래너를 추가한 비용입니다. 네 행 모두 재실행의 디스크 증분은 0이었습니다. 첫 피아노 실행에서 임의로 정한 시드 489110626을 이후 명시했습니다.

위 음악 비용은 출력 피크 조정 전 기록입니다. 최종 빌드는 기존 소스와 가중치를 재사용해 네트워크 없이 실행 파일 두 개를 다시 빌드하고 보컬곡까지 생성하는 데 27.56초가 들었습니다. 최종 빌드의 무보컬 피아노는 5.11초, 한국어 보컬 재실행은 7.54초였습니다. 최종 빌드에서 전체 모델을 다시 다운로드하는 시험은 반복하지 않았습니다.

## 실제 결과

| 엔진과 백엔드 | 검증한 범위와 출력 |
|---|---|
| Supertonic 3 · ONNX Runtime 1.23.1 CPU | Python 3.11.15, NumPy 2.2.6을 사용했습니다. 한국어 F2 4.920초, 영어 1.930초, 일본어 1.536초입니다. 화자 10종을 각각 생성했습니다. 빈 루트에서 기본 F2만 설치했고 별도 시험에서는 M2를 먼저 선택해 M2만 받았습니다. |
| Earshot 1.0.0 · CPU | Python 3.12.13, NumPy 2.5.5와 Numba 0.68.1을 사용했습니다. `page/turn` 1.112초, `whoosh/soft` 0.398초, `lock/latch`와 영어 검색을 확인했습니다. |
| ACE-Step 1.5 Turbo · acestep.cpp와 GGML Metal MTL0 | Q4_K_M Turbo, Q8_0 Qwen, BF16 VAE를 썼습니다. 무보컬 8·30·60·120초 결과는 요청 시간과 일치했습니다. 최종 60초 BGM은 8.45초, 120초 음악은 15.43초에 생성됐습니다. |
| 보컬 · 위 세 모델과 5Hz 0.6B Q8_0 | 보컬부터 처음 설치하는 경우도 성공했습니다. 최종 한국어 30초 요청은 30.40초, 영어 10초 요청은 9.84초입니다. 가사·설명·언어·요청 길이를 플래너 출력과 대조했습니다. |

소스 커밋, 가중치 리비전과 빌드 조건은 [설계 문서](SPEC.md#배포와-실행-환경)에 적었습니다. TTS는 44.1 kHz 모노 16비트, 효과음은 48 kHz 스테레오 24비트, 음악은 48 kHz 스테레오 16비트 PCM입니다.

- 실제 도미노 영상 대본 11줄을 한 번 호출해 12.05초에 총 48.46초의 WAV 11개로 만들었습니다. 빈 줄이 있는 다른 대본은 1·3·4행에 해당하는 파일 세 개가 순서대로 나왔습니다. 한국어 120자를 넘는 한 문장도 한 파일로 합성했습니다.
- 검토 폴더의 시험 WAV 58개를 FFmpeg로 끝까지 디코딩하고 macOS `afinfo`와 SoundFile로 형식, 길이, 유한한 신호와 진폭을 확인했습니다. 대표 파일 6개는 `afplay`로 음량을 0으로 두고 첫 0.15초의 재생 경로를 확인했습니다.
- 최초 피아노에서 PCM 한계에 닿은 샘플 값이 19개 있었습니다. 고정한 [출력 코드](https://github.com/ServeurpersoCom/acestep.cpp/blob/973517be024ff8b6bbd50e0adc9e308ab2ed71b3/src/audio-io.h#L306-L354)의 상위 0.001% 절단을 해제하고 최대 음량을 −1 dBFS로 설정했습니다. 최종 음악 7개 모두 최대 −1.0004 dBFS로 한계에 닿은 값은 0개였습니다. 검토용 최종 파일은 `bgm.wav`, `warm-piano.wav`, `vocal.wav`, `vocal-en.wav`입니다.
- 실제 청취에 의한 발음, 끝 음절, 효과음의 장면 적합성, 무보컬 여부와 가사 전달은 미검증입니다. 모든 언어 조합에 대한 음질을 보장하지 않습니다.

## 실패와 복구

- macOS `sandbox-exec -p '(version 1)(allow default)(deny network*)'`로 네트워크를 차단했습니다. 기본 루트에서 음성, 효과음, 음악과 보컬을 번갈아 생성했습니다. 기본 음성과 효과음은 별도 가상환경을 사용했습니다. 미설치 F3 요청은 세 번 재시도한 뒤 코드 3으로 끝났고 설치된 F2는 계속 사용할 수 있었습니다.
- 다른 시험 루트에서 보컬 플래너 파일을 임시로 옮기고 네트워크를 차단했습니다. 보컬은 코드 3으로 종료하고 무보컬은 정상 생성했습니다. 이후 파일을 복원했습니다. 빌드 옵션이 바뀌었는데 CMake wheel 캐시가 없는 별도 루트에서는 오프라인 재빌드가 실패했습니다. 빌드 구성이 바뀐 업데이트는 처음 한 번 온라인 준비가 필요할 수 있습니다.
- 실제 텍스트 인코더의 앞 1 MiB를 임시 파일로 두고 이어받았습니다. 서버가 HTTP 206으로 1,048,576~36,416,149바이트를 보냈으며 완성 파일의 SHA-256이 일치했습니다. 자동화 테스트에서는 중간에 끝난 응답, 범위 무시, 잘못된 해시와 공간 부족도 재현했습니다.
- 같은 출력 경로에 두 프로세스가 동시 설치와 합성을 요청했습니다. 하나만 파일을 저장했고 나머지는 코드 2로 종료했습니다. 샌드박스가 쓰기를 차단한 경로는 코드 3을 반환했습니다. 잘못된 효과음 ID와 반영할 수 없는 잔향 조건은 코드 2를 반환했고, 후자는 후보 세 개를 제시했습니다. 실패 결과를 WAV로 남기지 않았습니다.
- CLI 버전만 0.0.1.post1로 바꾼 임시 복사본을 별도 도구 환경에 설치했습니다. 세 엔진 모두 네트워크 없이 실행됐고 모델·런타임 파일 17,268개의 경로와 수정 시각이 그대로였습니다. 로컬 복사 원본 24개도 고정 해시와 일치했습니다. 이 시험 후 0.0.1로 되돌렸습니다.
- `PYTHONPATH=src python3 -m unittest discover -s tests`로 네트워크를 쓰지 않는 테스트 13개를 실행했습니다. 전체 자동화와 실제 생성은 따로 검증했습니다. 대용량 파일과 사용자 대본은 Git에 포함하지 않습니다.
