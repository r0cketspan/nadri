# 기술스택 후보 — nadri Voice AI Agent (Phase 2a, **G2 승인 2026-12-02**)

> 기반 논문: **"A Frontend-Backend Architecture for Tool Calls in Full-Duplex Speech Models"** — <https://arxiv.org/abs/2609.19334>
> 입력: `requirements.md`(G1 승인 2026-12-02). 이전 텍스트 챗봇의 G2 승인본은 git `4a578cf`에 있다.
> 표시: **[실측]** 2026-12-02 이 PC에서 잼 · **[공식]** 개발사 문서 · **[추정]** 계산한 값 · **[미확인]** 아직 모름

## G2 결과 (최종 — 아래 절은 논의 기록)

| 역할 | 결정 |
|---|---|
| 전사 | Nemotron 3.5 ASR Streaming 0.6B, GPU, 0.32초 단위로 시작. 비교용 Whisper large-v3-turbo |
| 말 시작·끼어들기 / 말 끝 | Silero VAD(0.3초 이상이면 끼어들기) / Smart Turn v3.2. 둘 다 CPU |
| 앞단 판단·뒷단·검증 LLM | `gpt-6-luna`, 생각 모드 없음(`effort=none`) |
| 뒷단 툴 호출 | LangGraph ReAct. 툴을 쓴 답만 검증 1회 |
| 음성 합성 | Supertonic 3, GPU(onnxruntime-gpu), 문장 단위 |
| 서버 / 음성 연결 | FastAPI + asyncio / WebSocket + PCM |
| 화면 | 웹앱 1장, 음성·글 입력, PC 브라우저 먼저. 휴대폰 접속 방법은 나중(추천 Tailscale) |
| 툴 9개 | `rag_query`·`data_query`·`get_datetime`(있음), `tour_live`·`get_weather`·`find_festival`·`find_nearby`·`plan_course`·`get_crowd`(새로) |
| 날씨 / 유해성 검사 | 기상청 단기예보 / `omni-moderation-latest` 문장 단위 |
| 리랭커 | 끔 |
| 도커 GPU | NVIDIA Container Toolkit 1.20.2(설치 확인) |

## 0. 2026-12-02 사용자 의견으로 다시 보는 중 (이 절이 아래 추천보다 우선)

논문 본문(v2)을 직접 읽고 확인한 것:
- 앞단은 Duplex STT 모델 하나다. 음성을 들으며 **전사문과 AI 쪽 글을 동시에** 낸다. 툴이 필요하면 AI 쪽 글에 `<tc_bos>` → 짧은 필러 → `<tc_eos>`를 낸다. 툴이 필요 없으면 바로 답을 내고, 스트리밍 TTS가 읽는다.
- `<tc_eos>`가 나오면 전사문을 뒷단으로 보낸다. 뒷단은 **LangGraph ReAct**(agent 노드 ⇄ tools 노드)이다.
- 뒷단의 답은 앞단에 다시 넣어지고, 앞단이 그대로 따라 말한다.
- 끼어들기는 앞단이 맡고, 뒷단 LangGraph와 무관하다. 다만 툴 실행 중 앞단은 말하지 않는다.
- 앞단은 9B LLM + 0.6B 음성 인코더이고, 학습에 약 53만 시간(사전학습)의 음성을 썼다. 공개된 비슷한 모델 VoiceChat 11B는 **영어 전용**이다.

| # | 바뀐 안 | 상태 |
|---|---|---|
| V1 | STT는 처음부터 **Nemotron 3.5 ASR Streaming**. Whisper는 비교용 | 사용자 지적 반영 |
| V4·V6 | 앞단 = Nemotron(전사) + `gpt-6-luna`(판단 토큰 또는 바로 답)로 논문 Duplex STT를 흉내 냄 | 확인 필요 |
| V5 | 뒷단 툴 호출은 **LangGraph ReAct** | 사용자 지적 반영. 직접 작성 안 철회 |
| V7 | 화면은 웹앱: PC에서는 가운데 휴대폰 폭, 휴대폰에서는 꽉 차게. 말과 글이 대화창에 함께 표시 | 사용자 지적 반영. 글 입력 여부 확인 필요 |
| V9 | 지금은 PC 브라우저 `localhost`(HTTPS 불필요). 휴대폰 접속은 나중에 | 사용자 의견 반영. 요구사항 D-214 순서 변경 필요 |
| 툴 | 아래 8개 후보에서 고름 | 확인 필요 |

툴 후보: 있음 `rag_query`·`data_query`·`get_datetime` / 새로 `tour_live`(운영시간·요금)·`get_weather`·`find_festival`(행사)·`find_nearby`(주변 관광지·음식점)·`plan_course`(일정 짜기)

### 0.1 2026-12-02 두 번째 답변과 추가 측정

**사용자 결정**: 논문에서 따라 할 수 있는 것은 모두 따라 한다(벤치마킹이 목적) · 앞단은 Nemotron 전사 → LLM이 판단 토큰 출력 · LLM은 비용과 품질을 함께 보되 아낀다 · 뒷단 LangGraph · 툴은 §0 후보 8개 + 실시간 API 추가 검토 · 글 입력 칸 넣음 · 별도 앱 없이 브라우저 웹앱. **G2 승인은 아직 아님.** 글 입력·기기 순서는 G1 승인본(D-201·D-214)을 고쳐야 한다.

**추가 실측 (RTX 4060, 합성 음성 8문장)**

| 항목 | 결과 |
|---|---|
| Nemotron 스트리밍 0.32초 단위 | 말 끝 → 마지막 글자 중앙값 0.30초(최대 0.56), 오류율 2.5% |
| Nemotron 스트리밍 0.56초 단위 | 0.53초(최대 0.72), 2.5% |
| Nemotron 스트리밍 1.12초 단위 | 0.96초(최대 1.13), 0% |
| Magpie, NeMo 3.0.0(파이썬) | 약 2.8초 음성에 중앙값 5.07초(최대 7.66), GPU +2.9GB(최고 약 3.4GB), Whisper로 되받아 적은 오류율 0%. NeMo 3.0.0에 한국어 연결이 빠져 측정 코드에서 이어 줌. 실시간보다 느려 이 방식은 못 씀 |
| Magpie, NeMo-Speech.cpp | 미측정(권한 설정에 막힘, 사용자 허용 여부 미확인) |
| Supertonic 3, CPU | 다시 재니 기본 8단계 1.80초(최대 2.43), 5단계 1.30초(최대 2.10). 처음 값 0.91초와 차이가 커서 0.9~1.8초로 본다 |
| 판단 토큰, `gpt-6-luna` `none` | 툴 필요 14/15, 바로 답 15/15, 첫 응답 0.39초(최대 2.06) |
| 판단 토큰, `gpt-6-luna` `low` | 툴 필요 15/15, 바로 답 15/15, 첫 응답 0.56초(최대 2.32) |

판단 토큰 문장은 에이전트가 만든 30개로, 논문 시험(BFCL)과 다르다. 논문은 툴 필요 92~97%, 관계없는 요청 거절 81.2%.
논문 지연: 필러 0.72~0.8초, 최종 답 2.80~3.14초(본문 확인). 논문도 뒷단 LLM을 생각 모드 없이 썼다.

`gpt-6-luna` 값(검색 요약): 100만 토큰당 입력 $0.10 · 캐시 $0.01 · 출력 $0.50. 한 질문 약 $0.001 [추정: 입력 6,500·출력 500토큰], 하루 300턴이면 최대 약 $0.3.

추가 API 후보: 서울 실시간 도시데이터(주요 장소 약 120곳 혼잡도·교통, 하루 한도 미확인) · 관광지 집중률 예측(앞으로 30일) · 에어코리아 대기질·천문연 공휴일(한도 미확인)

### 0.2 2026-12-02 세 번째 답변

- 결정: TTS **Supertonic 3(CPU)** — Magpie는 제외, NeMo-Speech.cpp도 실행하지 않음 · STT Nemotron 확정 · 툴을 안 쓰는 답은 LangGraph·검증 없이 바로 TTS, 툴을 쓴 답만 검증 1회
- NVIDIA Container Toolkit 1.20.2 설치 완료(사용자). 도커 안에서 `nvidia-smi`와 torch CUDA 계산 성공 [실측]
- 논문과 다른 점 추가: Supertonic은 문장 하나를 다 만든 뒤 소리를 낸다(논문은 스트리밍 TTS). 문장 단위로 나눠 만든다
- 남은 확인: `get_crowd` 포함 여부, G2 승인. 승인 때 requirements(D-201 글 입력, D-205, D-208, D-214 등)·README·TECH_STACK을 고친다

### 0.3 2026-12-02 TTS 추가 측정 (G2 승인 대기)

- `get_crowd` 포함 결정(툴 9개). TTS는 더 논의하기로 함
- Supertonic 3을 **GPU(onnxruntime-gpu)** 로 실행: 3초 안팎 문장 기본 8단계 중앙값 0.16초(최대 0.22), 5단계 0.11초(최대 0.22), 짧은 문장 8단계 0.15초. GPU 메모리 +0.9GB [실측]. 패키지 기본은 CPU라 측정 코드에서 GPU로 바꿈. GPU로 만든 소리의 품질은 아직 확인 안 함. CPU 재측정은 시간 초과로 실패
- GPU 합계 [추정]: 기본 1.3~1.9 + Nemotron 1.4 + Supertonic 0.9 = 약 3.6~4.2GB
- 사용자가 목소리를 들어 보고 Supertonic 선택(2026-12-02). GPU로, 문장 단위로 만들어 재생. 나중에 설정값으로 교체 가능(NFR-229)

## 1. 한눈에 보는 추천 (의견 반영 전)

| # | 정할 것 | 추천 | 다른 선택지 |
|---|---|---|---|
| V1 | 음성 → 글 (STT) | 1~4단계 **Faster-Whisper `large-v3-turbo`**, 5단계 비교 대상 Nemotron 3.5 | `large-v3`: 더 느리고 이번 측정에서 정확도 이득 없음 |
| V2 | 글 → 음성 (TTS) | **Supertonic 3(CPU)로 시작**, Magpie는 재 본 뒤 교체 결정 | Magpie로 바로 시작: 아직 재지 못함 |
| V3 | 말소리 감지 + 말 끝 판단 | **Silero VAD + Smart Turn v3.2 (CPU)** | 무음 시간만 보기: 간단하지만 말을 끊기 쉬움 |
| V4 | LLM | **`gpt-6-luna`, Responses API 스트리밍, `effort=low`로 시작** | `effort=none` |
| V5 | 에이전트 구현 | **OpenAI SDK + `mcp` SDK로 직접 작성** | LangGraph·LangChain 유지 |
| V6 | 음성 대화 흐름 | **FastAPI + asyncio로 직접 작성** | Pipecat 1.17: 기능은 많지만 검증·출력 검사 순서를 틀에 맞춰야 함 |
| V7 | 화면 | **HTML 1장 + TypeScript 조금(Vite 빌드)** | Next.js: 화면 1개에는 과함 |
| V8 | 음성 연결 | **WebSocket + PCM(16비트)**: 올림 16kHz, 내림은 TTS 원래 값 | WebRTC: 에코 제거에 유리하지만 구성이 복잡 |
| V9 | 휴대폰 접속 | **Tailscale 컨테이너** (내 기기만 접속) | Cloudflare 터널(누구나 접속) / 같은 Wi-Fi + 직접 만든 인증서 |
| V10 | 도커 GPU | **NVIDIA Container Toolkit** (사용자가 1회 설치) | `/dev/dxg` 직접 연결 |
| V11 | 날씨 | **기상청 단기예보** (공공데이터포털) | 다른 날씨 API: 키를 따로 받아야 함 |
| V12 | 출력 유해성 검사 | **`omni-moderation-latest`, 문장 단위** | 답 전체를 한 번에: 첫 소리가 늦어짐 |
| V13 | 리랭커 | **끈 상태 유지** | GPU에 올리기: 필요가 확인되면 그때 |
| V14 | 서버 구성 | **`voice` 컨테이너 1개 추가** (화면·WebSocket·STT·TTS) | STT·TTS를 따로 분리: 통화 1개에는 불필요 |

## 2. 직접 잰 값

환경: RTX 4060 8GB, Ryzen 5 5600, WSL2. 음성 8문장은 **Supertonic이 만든 깨끗한 음성**이다.
그래서 아래 오류율은 실제 사람 목소리·잡음에서의 성능이 아니다. 실제 값은 사용자 녹음(FR-276)으로 잰다.

### 음성 → 글
| 모델 | 시간 중앙값 | 최대 | GPU 메모리 | 글자 오류율 |
|---|---|---|---|---|
| **Whisper large-v3-turbo** (int8) | 0.24초 | 0.28초 | 약 1.2GB | 0% |
| Whisper large-v3 (int8) | 0.42초 | 0.54초 | 약 2.0GB | 0% |
| Nemotron 3.5 ASR (0.6B) | 0.11초 | 0.13초 | 약 1.4GB | 2.5% |

- Nemotron은 "문을 여나요"를 "문을 연하여"로 들었다. 이번에는 **문장을 통째로** 넣었고, 스트리밍으로는 재지 않았다.
- Nemotron 공식 한국어 글자 오류율은 FLEURS 기준 7.1~7.6%다. 한국어는 추가 학습 없이 쓸 수 있는 등급이다. [공식]

### 나머지
| 항목 | 값 |
|---|---|
| Supertonic 3, CPU | 음성 약 3초짜리 문장 1개에 중앙값 0.91초, 최대 1.22초 |
| `gpt-6-luna` 첫 응답, `none` | 바로 답 0.66초(최대 2.23) · 툴 호출 0.98초(최대 1.86) |
| `gpt-6-luna` 첫 응답, `low` | 바로 답 0.76초(최대 1.71) · 툴 호출 0.52초(최대 1.26) |
| `gpt-6-luna` 툴 선택 | `none` 21/24, `low` 22/24. 틀린 것은 모두 "내일 제주도 비 와요?"이고, 날씨 전에 날짜 툴을 먼저 부른 것 |
| 유해성 검사 1회 | 0.33~1.07초 (중앙값 약 0.6초) |
| TourAPI 상세 조회 1회 | 0.17~0.21초 |
| Smart Turn 1회, CPU | 약 0.031초(모델 계산만) |
| Silero VAD 1조각, CPU | 약 0.0002초 |
| GPU 기본 사용량(Windows 화면 등) | 약 1.1~1.3GB |
| 도커 GPU, `--gpus all` | 실패 (Toolkit 없음) |
| 도커 GPU, `/dev/dxg` 연결 | `nvidia-smi`에서 GPU 보임. 모델 실행은 안 해 봄 |

`none`과 `low`는 문항 8개를 3번씩만 물었고 순서도 섞지 않았다. 둘의 속도 차이는 확실하지 않다.

**메모리**: 기본 1.3 + Whisper 1.2 = 약 2.5GB [추정: 따로 잰 값의 합]. Supertonic은 GPU를 쓰지 않으므로 8GB 안에 들어간다. Magpie를 더한 값은 [미확인].

## 3. 예상 지연 [추정]

| 구간 | 필러까지 | 최종 답까지 |
|---|---|---|
| 무음 확인 + 말 끝 판단 | 약 0.25초 | 약 0.25초 |
| 전사 | 0.24초 | 0.24초 |
| LLM 판단 | 0.5~1.0초 | 0.5~1.0초 |
| 툴 | — | 0.3~2초 |
| LLM 최종 답 + 검증 | — | 1.5~2.5초 |
| 음성 합성 | 0 (미리 만듦) | 약 0.9초 |
| **합계** | **약 1.0~1.5초** | **약 3.7~6.9초** |
| 논문 참고값(사용자 문서 기준, 미확인) | 0.72~0.8초 | 2.8~3.1초 |

논문보다 느릴 가능성이 크다. 가장 큰 원인은 LLM을 여러 번 부르는 것이다.
전송 시간은 넣지 않았다. 필러는 "툴이 필요하다는 판단 직후" 방식(R-04)으로 시작한다.

## 4. 선택 이유와 대가

**V1 STT** — 1단계에는 정확한 Whisper turbo가 맞다. Nemotron이 2배 빠르지만 차이는 0.13초다.

**V2 TTS** — Supertonic은 이 PC에서 돌아가는 것을 확인했다. 대가: 문장 하나를 다 만든 뒤 소리가 나므로 첫 소리가 약 0.9초 늦다.
Magpie는 공식 문서상 RTX 4090에서 첫 소리 0.009초, CPU에서도 0.2초로 훨씬 빠르다. 한국어는 v2607부터 된다. 다만 목소리 5개가 모두 **영어 화자**라 한국어 억양을 들어 봐야 한다.
Magpie를 빠르게 돌리려면 NVIDIA의 NeMo-Speech.cpp가 필요하다. 이번 세션에서는 권한 설정이 이 프로그램의 내려받기·실행을 막아 재지 못했다.

**V3 턴 감지** — Smart Turn v3.2 CPU판의 공식 한국어 정확도는 96.96%(889건), 23개 언어 중 가장 높다. 실제 오판은 FR-275로 센다.

**V4 LLM** — 확정된 모델(D-05)이다. 날씨처럼 날짜가 필요한 질문은 시스템 프롬프트에 오늘 날짜를 넣으면 툴 호출 1번을 줄일 수 있다(캐싱되는 앞부분 뒤에 넣는다).

**V5 에이전트** — 흐름이 "판단 → 툴 → 답 → 검증 1회"로 짧다. 끼어들 때 요청을 바로 취소하기도 쉽다. 대가: `feat/02`의 LangGraph 코드는 버린다. 근거 추출(`evidence.py`)·유해성 검사(`moderation.py`)·출력 검사·프롬프트는 고쳐서 쓴다.

**V8 음성 연결** — 요구사항(FR-202)대로 WebSocket으로 시작한다. **가장 큰 위험**이다. iOS Safari는 마이크의 에코 제거를 켜면 재생 소리가 지직거린다는 신고가 있고(WebKit 326286, iOS 27), AI가 자기 목소리에 반응한다는 사례도 있다. 그래서 **1단계 첫 작업에서 실제 iPhone으로 확인**하고, 안 되면 WebRTC 전환을 다시 묻는다.

**V9 휴대폰 접속**

| 방법 | 누가 접속할 수 있나 | 준비물 | 인증서 |
|---|---|---|---|
| **Tailscale (추천)** | 내 계정에 등록한 기기만 | 무료 계정, iPhone 앱 | `*.ts.net` 자동 발급 |
| Cloudflare 고정 터널 | 주소를 아는 누구나 | 도메인 구입 | 자동 |
| 같은 Wi-Fi + 직접 인증서 | 집 Wi-Fi 안 | iPhone에 인증서 설치, Windows 방화벽·포트 설정 | 직접 |

Tailscale 공식 문서는 WSL2 안이 아니라 Windows에 설치하라고 한다. 이 레포는 Windows에 도구를 깔지 않으므로 **컨테이너 안에서만** 돌린다. 이 구성과 WebSocket 통과는 [미확인]이라 첫 작업에서 확인한다. iCloud 비공개 릴레이가 켜져 있으면 iPhone에서 주소를 못 찾을 수 있다.

**V10 도커 GPU** — Toolkit이 공식 방법이다. WSL 관리자 비밀번호가 필요해 **사용자가 직접 설치**해야 한다.

**V11 날씨** — 무료, 자동 승인, 개발계정 하루 10,000건. TourAPI와 같은 포털이지만 이 서비스의 활용 신청은 따로 해야 한다. 며칠 뒤까지만 예보한다. 4단계 전까지만 신청하면 된다.

**V12 유해성 검사** — 바로 답하는 말은 첫 소리가 약 0.6초 늦어진다. 툴을 쓴 답은 검증과 동시에 돌린다. 켬/끔 비교는 FR-279.

## 5. 사용 조건(라이선스)

| 부품 | 조건 | 개인 파일럿 |
|---|---|---|
| Faster-Whisper, large-v3-turbo 변환판 | MIT | 가능 |
| Nemotron 3.5 ASR | OpenMDW 1.1 | 가능 (상업 사용 가능 표기) |
| Magpie TTS | NVIDIA Open Model License | 가능 (상업 사용 가능 표기) |
| NeMo-Speech.cpp | Apache-2.0 | 가능 |
| Supertonic 3 | 모델 OpenRAIL-M(금지 용도 조항 있음), 코드 MIT | 가능 |
| Smart Turn v3.2 | BSD-2 | 가능 |

모델 파일은 레포에 넣지 않고 빌드·기동 때 내려받는다. 라이선스 전문을 법률 검토한 것은 아니다.

## 6. 첫 작업에서 확인할 것

1. iPhone Safari: 소리 재생, 에코, 지직거림, 화면이 꺼졌을 때 마이크와 연결
2. Tailscale 컨테이너로 HTTPS와 WebSocket이 통과하는지
3. 도커 안에서 Whisper가 GPU로 도는지
4. Supertonic과 Magpie 목소리를 사용자가 듣고 비교
5. 한 통화 중 GPU 메모리 최고값

## 7. 출처

- Nemotron <https://huggingface.co/nvidia/nemotron-3.5-asr-streaming-0.6b> · Magpie <https://huggingface.co/nvidia/magpie_tts_multilingual_357m> · NeMo-Speech.cpp <https://github.com/NVIDIA/NeMo-Speech.cpp>
- Smart Turn <https://huggingface.co/pipecat-ai/smart-turn-v3> · Supertonic <https://huggingface.co/Supertone/supertonic-3> · Whisper turbo <https://huggingface.co/deepdml/faster-whisper-large-v3-turbo-ct2>
- Tailscale+WSL2 <https://tailscale.com/docs/install/windows/wsl2> · Serve <https://tailscale.com/docs/features/tailscale-serve> (Serve·iCloud 릴레이 내용은 검색 요약으로 확인: <https://flaviocopes.com/tailscale-dev-server-phone/>)
- iOS 에코: <https://bugs.webkit.org/show_bug.cgi?id=326286> · <https://community.openai.com/t/realtime-api-echo-cancellation-bug-on-ios-safari/1075890> (검색 요약으로 확인)
- 기상청 단기예보 <https://www.data.go.kr/data/15084084/openapi.do> (검색 요약으로 확인)
