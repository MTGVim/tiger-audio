# tiger-audio v0.0.1 제작 기록 조사

영상 제작에서 반복한 일은 한국어 대본을 여러 WAV로 나누고, 장면에 맞는 효과음을 찾고, 대사를 가리지 않는 길이의 배경음악을 만드는 일이었습니다. 설계 검토에서 사용자가 요청한 화자 추가, 언어 변경과 보컬곡은 해당 옵션을 선택할 때 사용할 수 있도록 제안합니다.

## 조사 범위와 근거

2026년 12월 13일 기준으로 이 Mac의 세션 색인에서 엔진명과 구현체명, 화자, 명령 옵션을 검색했습니다. 12월 6일부터 13일까지의 Codex 원문과 영상 작업 폴더의 대본, 스크립트, 실행 기록, WAV를 대조했습니다. Claude Code에서 찾은 ComfyUI 파일 목록은 실제 합성을 입증하지 못했습니다. Cursor, OMP, Antigravity 색인에서도 세 엔진으로 제작한 사례를 확인하지 못했습니다. 색인 밖 기록과 삭제된 작업은 집계에서 빠질 수 있습니다.

아래 자료명과 파일명으로 로컬 근거를 찾을 수 있습니다. 공개용 저장소에는 개인 경로와 대화 원문을 싣지 않습니다. 수치는 해당 표본의 기록이며 새 CLI의 성능은 구현 후 측정합니다.

| 제작 자료 | 확인한 파일과 동작 | 설계에 반영할 점 |
|---|---|---|
| 12월 13일 설명 영상 네 가지 스타일 | `explainer-video-ko.*/synthesize.py`가 대본 한 줄마다 프로세스를 시작했습니다. `projects/*/synthesis.log`와 원본 WAV는 paper 11개, domino 11개, type 12개, rail 11개입니다. 모두 F2입니다. | 줄 경계와 파일 순서를 보존하고 한 번 불러온 모델을 재사용합니다. |
| `ai-delegation-essay` | `narrate.py`가 문장 부호로 나누고 AI를 에이아이로 바꿨습니다. `audio/voice-*.json` 80건의 합성 길이는 총 352.60초입니다. 장면 편집에 각 파일의 길이를 사용했습니다. | 읽을 대본을 입력받고 파일별 실측 길이를 반환합니다. 발음 치환은 대본 작성자가 결정합니다. |
| `ai-delegation-move-the-machines` | `film/synthesize.py`가 TSV에서 대사를 읽어 동시 작업 두 개로 합성했습니다. 대사와 기존 파일을 대조하고 임시 WAV를 교체했습니다. F2 기록은 51건입니다. | 단일 실행에서 여러 줄을 처리하고 실패한 결과가 완성본에 섞이지 않게 합니다. |
| `indoor-bike-day-four` | `film/voice.py`와 `M2/voice.py`에서 F1과 M2로 각각 14개를 합성했습니다. `normalized.json`과 `NOTE.md`에 음량 조정과 최종 믹스가 남아 있습니다. | 화자 선택을 지원합니다. 장면별 음량, 페이드와 음악 편집은 영상 편집 단계에 둡니다. |

사용자는 설명 영상 네 가지 스타일과 실내 운동 쇼츠 등에서 F2를 직접 지정했고, 별도 설명 영상에서는 M2와 속도 1.05를 지정했습니다. 12월 6일 비교 후 ACE-Step 2B Turbo Q4_K_M 채택도 직접 요청했습니다. 영상별 BPM, 시드, 영어 효과음 표현, 병렬 작업 수는 제작 스크립트에서 확인한 값입니다. 사용자가 매번 지정한 값으로 일반화할 수 없습니다. 기존 음성 스크립트의 기본값은 F1입니다. 이번 설계 검토에서 사용자는 한국어를 기본으로 하고 첫 기본 합성에는 F2만 설치하도록 요청했습니다.

## 반복 비용과 실패 사례

### 한국어 내레이션

네 스타일의 대본 45줄은 총 58개 음성 조각으로 처리됐습니다. 각 작업의 로그 시작부터 마지막 원본 WAV 수정 시각까지 약 14.2~15.0초였습니다. 개별 합성 프로세스의 최대 상주 메모리(RSS)는 약 530~553 MiB였습니다. 파일 시각으로 추정한 시간에는 프로세스 시작과 파일 쓰기가 포함됩니다. 모델 로딩에만 걸린 시간과 일괄 실행의 절감량은 따로 측정해야 합니다.

기존 코드는 문장별로 나눈 뒤 약 120자를 목표로 다시 분할했습니다. 모델이 반환한 실제 길이만큼 각 조각을 잘라야 뒷부분이 잘리지 않습니다. 한 제작 기록에서는 두 문장을 담은 파일에서 앞 무음 총 0.97초를 덜어냈습니다. 장면 길이를 정할 때는 이 처리가 끝난 WAV를 기준으로 삼았습니다. 출력은 44.1 kHz 모노 PCM 16비트입니다. 일부 제작에서는 이후 FFmpeg로 음량을 맞췄습니다.

### 효과음 검색과 재시도

인쇄소 장면에서 영어로 기계식 걸쇠와 인쇄기 정지를 함께 묘사하자 Earshot은 서랍 닫는 소리를 골랐습니다. 종이 넘기는 요청에서도 잔향 조건을 적용하지 못했습니다. `stop-receipt.json`과 `paper-receipt.json`에는 누락된 조건과 후보 목록이 있습니다. 같은 작업에서 `--sound lock/latch`와 `--sound page/turn`으로 재시도해 각각 0.315초와 1.112초의 WAV를 얻었습니다.

실내 자전거 영상에서는 목록을 검색해 `plate/ceramic`, `timer/done`, `cloth/rustle`을 차례로 생성했습니다. 호출 기록부터 세 번째 결과 JSON 수정까지 약 7.5초였습니다. 세 WAV 모두 48 kHz 스테레오 PCM 24비트였습니다. 개별 메모리 기록은 없습니다. 영어 설명이 일부만 반영된 경우 선택한 ID와 누락 조건을 보여 주고, ID를 직접 지정해 다시 실행할 수 있어야 합니다.

### 음악 길이와 실행 비용

| 제작 자료와 입력 파일 | 요청 길이 | 실제 WAV | BPM | 시드 |
|---|---:|---:|---:|---:|
| 실내 자전거 `music.json` | 60초 | 60.00초 | 100 | 4151 |
| 위임 에세이 `score.json` | 105초 | 105.04초 | 78 | 331245 |
| 인쇄소 `score-request.json` | 112초 | 112.00초 | 76 | 482391 |

세 작업 모두 영어로 분위기와 악기를 설명하고 `[Instrumental]`을 지정했습니다. 출력은 48 kHz 스테레오 PCM 16비트였습니다. 실내 자전거 작업은 호출 시각부터 결과 기록까지 약 9.4초였습니다. 105초 요청에서 0.04초 차이가 났으므로 편집 프로그램에 실측 길이를 전달해야 합니다. 무보컬 조건의 청감 충족 여부는 파일 정보만으로 판정할 수 없습니다.

## ACE-Step 구현체 선택

1. 12월 6일 실험 기록에서 공식 Python 구현의 MLX 경로는 로딩 중 메모리 압력이 올라 생성을 중단했습니다. 별도 Swift MLX 포팅은 Metal 도구 설치 후 다시 빌드했습니다. 한국어 록과 영어 팝 75초 생성에 성공했고 발라드는 물리 메모리 최고 12.97 GiB에서 압력 경고로 중단했습니다. [공식 구현](https://github.com/ACE-Music/ACE-Step-1.5/tree/ca1e85fe9430179831e6bc6be790c332190a3866) · [Swift 포팅](https://github.com/xocialize/mlx-ace-step-swift)
2. 당시 Metal 양자화 비교표에서 2B Turbo Q4_K_M의 한국어 록 75.04초는 합성 13.9초, 영어 팝 74.40초는 14.0초였습니다. 두 행의 메모리 기록은 1.07 GiB입니다. 실험마다 측정 범위가 달라 이 값으로 전체 시스템 메모리나 MLX 대비 절감률을 계산할 수 없습니다. 별도 한국어 노래 세 곡의 `receipts/*/*/run.json`에는 XL Turbo Q6_K가 기록돼 있습니다. 보컬 실험과 영상용 음악은 모델과 실행 단계가 달랐습니다.
3. 12월 13일 설치 기록과 남아 있는 빌드 폴더에서 C++ 소스와 GGML 하위 모듈의 커밋, CMake 설정, 빌드한 `ace-synth`와 설치본의 SHA-256 일치를 확인했습니다. Release, 정적 링크, Metal 셰이더 내장, Accelerate, 네이티브 CPU 최적화를 켰습니다. 소스 작업 트리는 깨끗했습니다. 현행 실행 경로는 Apple GPU의 Metal 장치 `MTL0`을 쓰는 `acestep.cpp`입니다. [실행기 소스](https://github.com/ServeurpersoCom/acestep.cpp/tree/973517be024ff8b6bbd50e0adc9e308ab2ed71b3)

현재 설치에는 노래 구성을 계획하는 `ace-lm`도 있습니다. 영상 세 건의 입력은 모두 계획 단계를 건너뛰고 `ace-synth`로 직접 전달됩니다. 기존 합성기용 폴더에는 음원 생성 모델, 텍스트 인코더, 오디오 디코더를 담은 GGUF 파일 세 개의 링크가 있습니다. 파일 합계는 2,567,276,160바이트입니다. 무보컬만 사용하면 플래너 가중치 709,846,656바이트와 해당 빌드를 생략할 수 있습니다. 깨끗한 환경에서 세 파일만으로 동작하는지는 구현 후 검증합니다.

## 화자와 언어, 보컬의 선택 비용

Supertonic 3은 한 모델에서 언어 태그와 화자 스타일을 따로 읽습니다. 고정 배포본의 F1~F5와 M1~M5는 각각 290~293 kB의 JSON 파일입니다. 화자를 추가할 때 이 파일 하나만 있으면 되고, 같은 화자로 언어를 바꾸면 추가 다운로드가 없습니다. 모델 카드에 나오는 언어는 31개입니다. [화자 파일](https://huggingface.co/supertone-oss-archive/supertonic-3/tree/aafc6e32416a594460b32413efc49d7fe4ce6d46/voice_styles) · [언어별 처리 코드](https://github.com/supertone-oss-archive/supertonic/blob/1e9799e964ea4c0dad7cde993b65c3c813a7b373/py/helper.py)

이 Mac의 12월 13일 설치 시험에는 영어 가사와 `vocal_language=en`을 넣은 10초 요청이 남아 있습니다. 기존 `vocal.wav`는 9.44초의 48 kHz 스테레오 PCM 16비트였습니다. 이전 한국어 세 곡은 `ko`를 사용했으며 XL 모델로 제작했습니다. 현재 2B 모델의 한국어 가창 품질은 새 CLI에서 확인해야 합니다. 플래너가 받는 언어 코드 50개는 입력 허용 범위입니다. 언어별 음질은 별도 검증이 필요합니다. [플래너 언어 코드](https://github.com/ServeurpersoCom/acestep.cpp/blob/973517be024ff8b6bbd50e0adc9e308ab2ed71b3/src/metadata-fsm.h#L201) · [플래너 가중치](https://huggingface.co/Serveurperso/ACE-Step-1.5-GGUF/blob/666ac70204440867d8c01ba4b119cc79c95b370a/acestep-5Hz-lm-0.6B-Q8_0.gguf)

## 장비와 배포처 대조

Apple M4 Pro, 통합 메모리 24 GiB, macOS 27.2 arm64, uv 0.11.7에서 조사했습니다. 기존 TigerKit 소스 `c6f20bc7`과 설치본의 합성 스크립트를 읽고, F2 파일 11개 검증과 Earshot 출처 검사, ACE-Step 실행 파일과 모델 검사를 통과했습니다. 설치 검사와 과거 WAV가 근거입니다. 이 단계에서는 새 오디오를 만들지 않았습니다.

| 대상 | 장비에서 확인한 조합 | 12월 13일 공개 저장소와의 차이 |
|---|---|---|
| Supertonic 3 | Python 3.11.15, ONNX Runtime 1.23.1 CPU, NumPy 2.2.6, SoundFile 0.13.1. 모델 폴더 약 381 MiB, 가상환경 약 224 MiB. F1, F2, M2를 보관 중입니다. | [아카이브 코드](https://github.com/supertone-oss-archive/supertonic/tree/1e9799e964ea4c0dad7cde993b65c3c813a7b373)와 [모델](https://huggingface.co/supertone-oss-archive/supertonic-3/tree/aafc6e32416a594460b32413efc49d7fe4ce6d46)은 설치 리비전과 같습니다. 개발과 지원이 종료됐습니다. 배포처에는 화자 10종이 있습니다. |
| Earshot | Python 3.12.13, Earshot 1.0.0, NumPy 2.5.5, SciPy 1.18.1, Numba 0.68.1, SoundFile 0.14.0, soxr 1.2.0. 가상환경 약 280 MiB입니다. | [기본 브랜치](https://github.com/Leonxlnx/earshot/tree/7a7f7c5c70d4a763a1eca4b3666af7c77e313f97)와 고정 소스가 같습니다. 기본 합성은 CPU에서 카탈로그와 신호 처리를 사용합니다. 별도 모델이 필요하지 않습니다. |
| ACE-Step 1.5 | 위 C++ 빌드와 2B Turbo Q4_K_M을 사용합니다. 플래너까지 설치한 폴더는 약 3.1 GiB입니다. | [공식 Python 저장소](https://github.com/ACE-Music/ACE-Step-1.5/commit/ca1e85fe9430179831e6bc6be790c332190a3866)는 과거 MLX 실험과 같은 커밋입니다. [C++ 최신판](https://github.com/ServeurpersoCom/acestep.cpp/compare/973517be024ff8b6bbd50e0adc9e308ab2ed71b3...ad10fac370d54772a068ec235c5d173f4ad05f7d)은 GGML 변경과 인코더 마스크 크기 계산 수정으로 두 커밋 앞섭니다. [GGUF 배포본](https://huggingface.co/Serveurperso/ACE-Step-1.5-GGUF/tree/666ac70204440867d8c01ba4b119cc79c95b370a)은 동일합니다. |

기존 영상 환경에서는 스킬 파일이 있어도 별도 Earshot 환경이 빠지면 실행할 수 없었습니다. 음악도 실행 파일과 가중치를 다시 준비한 뒤 무보컬과 보컬 WAV로 복구를 확인했습니다. 기존 빌드의 실행 파일 해시가 새 로컬 빌드와 달라 설치별 해시 기록도 필요했습니다. CLI는 필수 파일, 실제 실행 가능 여부와 설치 출처를 함께 검사해야 합니다.

기존 음성 모델은 `~/.cache/tigerkit/tts/supertonic3/snapshots/` 아래에 있고 Earshot은 `TIGERKIT_EARSHOT_VENV`가 가리키는 별도 환경에 있습니다. 음악은 `~/.tigerkit/artifacts/lab/ace-step/`에 있습니다. 현행 세 경로는 조사와 해시 대조에만 썼습니다. 독립 CLI는 사용자가 지정한 모델 폴더에서 검증한 데이터만 가져오고, 런타임은 자체 경로에 준비하는 편이 안전합니다.

## 라이선스와 출처

- **Supertonic** 코드와 예제는 MIT입니다. 모델과 함께 배포하는 고정 음성 프리셋은 OpenRAIL-M 조건을 적용합니다. 프리셋별 별도 허가문은 확인하지 못했습니다. 상업 이용을 일괄 금지하는 조항은 없으나 사용 제한과 합성 사실 고지가 따릅니다. 4~6조와 부록 A(e)에 따라 모델을 재배포할 때는 원문과 고지, 용도 제한의 전달과 변경 표시가 필요합니다. 생성 음성을 사용하는 맥락에서 합성 사실을 명확히 밝혀야 합니다. [코드 조건](https://github.com/supertone-oss-archive/supertonic/blob/1e9799e964ea4c0dad7cde993b65c3c813a7b373/LICENSE) · [모델 조건](https://huggingface.co/supertone-oss-archive/supertonic-3/blob/aafc6e32416a594460b32413efc49d7fe4ce6d46/LICENSE)
- **Earshot** 코드는 MIT입니다. 기본 데이터는 공개 도메인과 CC0 녹음의 분석값입니다. 제작사는 기본 렌더 결과의 상업 이용과 무표기 사용을 허용합니다. 소스의 저작권과 허가문, 데이터 출처를 보존합니다. 선택 기능인 외부 분석 모델은 설치 범위에서 제외합니다. [코드 조건](https://github.com/Leonxlnx/earshot/blob/7a7f7c5c70d4a763a1eca4b3666af7c77e313f97/LICENSE) · [데이터와 출력 조건](https://github.com/Leonxlnx/earshot/tree/7a7f7c5c70d4a763a1eca4b3666af7c77e313f97#licence)
- **ACE-Step** 공식 코드, 원 모델 카드, C++ 구현과 GGML, GGUF 배포본은 MIT로 표시됩니다. GGUF는 C++ 구현자가 안내하는 변환본입니다. 원 개발팀은 별도로 원본 체크포인트를 제공합니다. Qwen 텍스트 인코더 원본은 Apache-2.0입니다. 이들 조건은 상업 이용을 허용합니다. MIT 저작권과 허가문, Apache 원문과 적용되는 고지 및 변경 이력을 보존합니다. [공식 코드](https://github.com/ACE-Music/ACE-Step-1.5/blob/ca1e85fe9430179831e6bc6be790c332190a3866/LICENSE) · [원 모델](https://huggingface.co/ACE-Step/Ace-Step1.5/tree/19671f406d603126926c1b7e2adc169acbcade22) · [C++](https://github.com/ServeurpersoCom/acestep.cpp/blob/973517be024ff8b6bbd50e0adc9e308ab2ed71b3/LICENSE) · [GGML](https://github.com/ServeurpersoCom/ggml/blob/ef4555b7aede4467a5de803b103615e0a5f30dd8/LICENSE) · [GGUF](https://huggingface.co/Serveurperso/ACE-Step-1.5-GGUF/blob/666ac70204440867d8c01ba4b119cc79c95b370a/LICENSE) · [Qwen](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B)

공개 배포처에서 사용자의 장비로 직접 받고 원문을 함께 저장하는 방식을 제안합니다. 다운로드한 자산에는 각 원본 조건이 적용됩니다. 출시 전에 실제 설치 파일과 배포 패키지를 대조해 전이 의존성 및 포함된 라이브러리의 고지까지 검사합니다.

## 기능 범위와 유지 비용

| 분류 | 기능 | 근거와 비용 |
|---|---|---|
| Must | 직접 입력과 대본 파일, 줄별 WAV, 모델 한 번 로딩, 한국어 F2 기본과 화자별 설치 | 45회와 80회 호출 사례를 줄입니다. 문장 경계와 앞 무음 회귀 검사가 필요해 비용은 중간입니다. |
| Must | 영어 효과음 설명과 `--sound`, 누락 조건과 후보 출력 | 잘못 선택된 두 효과음을 복구한 방식입니다. 카탈로그 응답 형식을 검증하는 비용은 중간입니다. |
| Must | 무보컬 음악, 길이 지정, Metal 자동 빌드 | 영상 세 편에 쓰였습니다. 컴파일러와 GGML 호환성 검증 비용이 가장 큽니다. |
| Must | 엔진별 최초 설치, 해시 검사, 오프라인 재사용, `doctor`, 유효한 WAV와 실측 길이 | 격리 환경의 누락과 재설치 문제를 해결합니다. 중단, 재시도와 업데이트 검증 비용이 큽니다. |
| Should | `--json`, 음악의 `--bpm`과 `--seed`, 기존 모델 복사 | 편집 스크립트가 길이를 읽고 세 BGM 모두 두 값을 사용했습니다. 응답은 저비용이고 안전한 파일 재사용은 중간입니다. 첫 버전에 포함합니다. |
| Should | `--lang`으로 언어 선택, `--lyrics-file`로 보컬곡 요청 | 사용자의 설계 검토 의견을 반영해 첫 버전에 포함합니다. 언어 선택은 기존 모델을 재사용합니다. 보컬은 플래너 설치, 가사 보존과 청취 검증에 추가 비용이 듭니다. |
| Later | 자동 작사, 효과음 묶음, 자동 음량 맞춤, 사전 설치와 정리 명령, 다른 플랫폼 | 영상마다 요구가 다르고 공통 수요를 확인하기 어렵습니다. |
| Reject | 엔진 공통 옵션 강제, 모델 선택기, 플러그인, 데몬, 편집기, 모델 미러, 여러 배포 채널 | 효과음은 모델이 필요 없고 대본 처리는 단일 프로세스로 해결할 수 있습니다. 편집과 배포 체계를 늘리면 유지 범위가 커집니다. |

[easy-supertonic-tts 1.0.0](https://registry.npmjs.org/easy-supertonic-tts)은 처음 초기화할 때 모델과 음성 스타일을 받습니다. 이 경험을 세 명령에 적용합니다. Python과 uv를 쓰면 음성과 효과음의 기존 Python 진입점을 재사용하고 음악만 네이티브 실행 파일로 호출할 수 있습니다.

```bash
tiger-audio tts --file narration.txt --split -o clips
tiger-audio tts "Good morning." --voice M2 --lang en -o greeting.wav
tiger-audio sfx --sound page/turn -o page.wav
tiger-audio music "warm ambient piano" --duration 30 -o bgm.wav
tiger-audio music "acoustic folk" --lyrics-file lyrics.txt --duration 60 -o song.wav
tiger-audio doctor
```

구체적인 입력 규칙과 설치 및 검증 조건은 [v0.0.1 설계안](SPEC.md)에 정리했습니다.
