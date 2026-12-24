# tiger-audio 외부 소프트웨어 및 모델 고지

tiger-audio의 [MIT 라이선스](LICENSE)는 자체 코드에 적용됩니다. CLI 배포본은 엔진, 가중치, 음성 스타일, Python과 그 의존성을 포함하지 않습니다. 최초 실행 시 장비에서 직접 받습니다. [버전 명세](src/tiger_audio/engines.json)에 원본 URL, 크기와 SHA-256을 기록했습니다. 아래 고지는 사용 및 후속 배포 시 확인할 원문을 안내합니다.

## 음성

- [Supertonic의 Python 도우미](https://github.com/supertone-oss-archive/supertonic/tree/1e9799e964ea4c0dad7cde993b65c3c813a7b373/py)는 [MIT](https://github.com/supertone-oss-archive/supertonic/blob/1e9799e964ea4c0dad7cde993b65c3c813a7b373/LICENSE)입니다. 실행 환경에 저작권 및 허가문을 보존합니다.
- [Supertonic 3](https://huggingface.co/supertone-oss-archive/supertonic-3/tree/aafc6e32416a594460b32413efc49d7fe4ce6d46)의 ONNX, 설정, 문자 색인과 음성 스타일에는 [OpenRAIL-M 원문](https://huggingface.co/supertone-oss-archive/supertonic-3/blob/aafc6e32416a594460b32413efc49d7fe4ce6d46/LICENSE)을 적용합니다. 화자별 별도 허가문은 확인되지 않았습니다. 모델 폴더에 원문과 모델 카드를 저장합니다.
- 상업적 사용에도 부록 A의 사용 제한이 적용됩니다. 생성 음성을 사용하는 곳에 AI로 합성한 사실을 명확히 표시하세요. 모델이나 파생물을 배포할 때는 4~6조의 조건에 따라 원문과 고지를 유지하고 변경 사항을 표시하며 사용 제한을 전달해야 합니다.

- [PulipTTS](https://github.com/heavyrain39/PulipTTS/tree/947fe318e2e0fe24c64dd33b3a66f301e7a6df78)의 모델 가중치와 코드는 [Apache License 2.0](LICENSE-APACHE-2.0.txt)입니다. 원문과 [NOTICE](https://github.com/heavyrain39/PulipTTS/blob/947fe318e2e0fe24c64dd33b3a66f301e7a6df78/NOTICE)를 실행 환경에 보존합니다. 캐릭터 그림에는 다른 조건이 적용되며 tiger-audio는 받지 않습니다. 제작자는 세 목소리가 실존 인물의 음성을 쓰지 않은 가상의 목소리라고 밝히고, 사칭, 피싱과 허위 정보에 쓰지 말라고 요청합니다.
- [VoxCPM2 원 모델](https://huggingface.co/openbmb/VoxCPM2)과 4비트 [언어 모델](https://huggingface.co/coolthor/VoxCPM2-Q4_K_M-GGUF/tree/81cf28c7f44484c5774008bac2d38e5d5f95d3c0), 8비트 [음향 모델](https://huggingface.co/naymyomhan/voxcpm2-acoustic-q8-gguf/tree/fbe7c53d37a07275792af0328a4cbdfbe9f2c821) 변환본은 [Apache License 2.0](LICENSE-APACHE-2.0.txt)으로 표시됩니다. 원 모델의 저작권은 OpenBMB에 있습니다. 모델 폴더에 두 변환본의 모델 카드를 저장합니다. 원 모델 카드는 사칭, 사기와 허위 정보에 쓰는 것을 금지하고 AI로 만든 결과임을 표시하라고 요구합니다.
- 실행기 [llama.cpp-omni](https://github.com/tc-mb/llama.cpp-omni/tree/410b7f162c9a44e690c6b6b0967e628a9f1c53ed)는 [MIT](https://github.com/tc-mb/llama.cpp-omni/blob/410b7f162c9a44e690c6b6b0967e628a9f1c53ed/LICENSE)입니다. 허가문을 실행 파일 옆에 보존합니다.

## 효과음

[Earshot 1.0.0](https://github.com/Leonxlnx/earshot/tree/7a7f7c5c70d4a763a1eca4b3666af7c77e313f97)은 [MIT](https://github.com/Leonxlnx/earshot/blob/7a7f7c5c70d4a763a1eca4b3666af7c77e313f97/LICENSE)입니다. 소스 압축 파일에 원문과 데이터 출처를 보존합니다. [기본 카탈로그](https://github.com/Leonxlnx/earshot/tree/7a7f7c5c70d4a763a1eca4b3666af7c77e313f97#licence)는 공개 도메인 및 CC0 녹음에서 얻은 분석값을 사용합니다. 제작사는 기본 출력의 상업적 이용과 출처 표시 없는 사용을 허용합니다. 별도 분석 모델은 받지 않습니다.

## 음악

- [ACE-Step 1.5 코드](https://github.com/ACE-Music/ACE-Step-1.5/blob/ca1e85fe9430179831e6bc6be790c332190a3866/LICENSE), [원 모델](https://huggingface.co/ACE-Step/Ace-Step1.5/tree/19671f406d603126926c1b7e2adc169acbcade22) 및 [실행기 개발자의 GGUF 변환본](https://huggingface.co/Serveurperso/ACE-Step-1.5-GGUF/tree/666ac70204440867d8c01ba4b119cc79c95b370a)은 MIT로 표시됩니다. 모델 폴더에 배포본의 LICENSE와 README를 보존합니다. Turbo는 Q4_K_M, VAE는 BF16, 선택 설치하는 5Hz 언어 모델은 Q8_0입니다.
- 변환본의 텍스트 인코더는 [Qwen3-Embedding-0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B)를 GGUF Q8_0으로 양자화했습니다. 원 모델에는 [Apache License 2.0](LICENSE-APACHE-2.0.txt)이 적용됩니다. 재배포 시 원문과 적용되는 저작권 및 NOTICE 고지를 유지하고 변경을 표시해야 합니다.
- [acestep.cpp](https://github.com/ServeurpersoCom/acestep.cpp/tree/973517be024ff8b6bbd50e0adc9e308ab2ed71b3)와 [GGML](https://github.com/ServeurpersoCom/ggml/tree/ef4555b7aede4467a5de803b103615e0a5f30dd8)은 MIT입니다. 두 프로젝트의 허가문을 실행 파일 옆에 보존합니다. tiger-audio는 빌드 작업용 사본의 `src/audio-io.h`에서 최대 음량 산정 기준을 절댓값 최댓값으로, 목표를 −1 dBFS로 변경합니다. 원본 압축 파일과 사용자의 기존 실행기는 그대로 유지합니다.
- 해당 소스의 yyjson과 cpp-httplib에는 MIT가 적용됩니다. minimp3에는 [CC0](https://creativecommons.org/publicdomain/zero/1.0/)가 적용됩니다. 원문은 캐시의 소스 압축 파일에도 있습니다. 서버는 빌드하지 않습니다.

MIT와 Apache-2.0은 상업적 이용을 허용합니다. 입력 가사와 결과의 이용에 필요한 권리는 사용자가 확인해야 합니다. 이 CLI는 별도의 이용 권한을 부여하지 않습니다.

## 런타임

uv가 관리하는 CPython과 각 wheel의 라이선스는 설치 파일에 포함됩니다. ONNX Runtime, NumPy, SciPy, Numba, llvmlite, SoundFile 및 내장 libsndfile, soxr, CMake 등의 라이선스와 포함 라이브러리 고지는 각 환경의 설치 디렉터리 및 원본 wheel에서 확인할 수 있습니다. 실행 환경이나 모델을 별도로 배포할 때는 각 구성 요소의 조건도 확인하세요.

## MIT notices

```text
Copyright (c) 2025 Supertone Inc.
Copyright (c) 2026 Leon Lin
Copyright (c) 2026 ACEStep
Copyright (c) 2023-2026 The acestep.cpp authors
Copyright (c) 2023-2026 The ggml authors
Copyright (c) 2026 tc-mb
Copyright (c) 2020 YaoYuan <ibireme@gmail.com>
Copyright (c) 2017 yhirose
Copyright (c) 2026 Yuji Hirose. All rights reserved.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
