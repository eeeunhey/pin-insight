# pin-insight 취향 리포트 데모

핀터레스트 주소를 넣으면 보드를 모아 자주 고른 색, 사진 모양, 많이 저장한 곳을 리포트로 보여 준다.
2026-11-25에 만든 `e:\pin-insight`의 데모만 따로 떼어 낸 폴더다 (2026-12-01).

- 여는 법: `데모 열기.bat` 더블클릭 → http://127.0.0.1:8766 (작게 뜬 검은 창을 닫으면 꺼짐)
- 직접 실행: `python -X utf8 demo.py`
- 처음 보는 계정을 분석하려면 gallery-dl이 필요하다 (`pip install --user gallery-dl`).

| 파일 | 역할 |
|---|---|
| `demo.py` | 서버 |
| `demo.html` | 화면 |
| `pin-insight-v2.html` | **지금 제출하는 화면** (http://127.0.0.1:8766/v2). index_v2(MOVO)의 구조와 움직임 위에 pin insight 데이터를 입힘. 바탕색과 글꼴은 demo.html과 같다 |
| `demo-movo.html` | MOVO 느낌으로 처음 다시 만든 화면 (http://127.0.0.1:8766/movo). 요소가 어색해서 v2로 다시 만듦 |
| `index.html`, `index_v2.html` | MOVO 사이트를 따라 만든 참고 파일. 다른 회사 브랜드라 Git에 올리지 않음 |
| `build_single.py` | 제출 파일 만들기: `dist/1주차_미션다했다_김은혜.zip` (더블클릭 데모 + 과제회고 + 서버판) |
| `gen_images.py`, `image-plan.json` | Gemini API로 화면에 넣을 이미지 만들기 (`GEMINI_API_KEY` 필요). 원칙은 `이미지 생성 원칙.md` |
| `작업 현황.md` | **새로 시작할 때 먼저 읽는 문서.** 지금 상태, 확정된 것, 대기 중인 결정, 작업 규칙 |
| `sample-report.html` | 유료 리포트 예시 (http://127.0.0.1:8766/report-sample) |
| `carousel.html`, `carousel/` | 인스타 캐러셀 7장 (원본과 PNG). 사진 계획은 `carousel-plan.json` |
| `서비스 문구 정리.md` | 화면 문구 고치기 전·후 제안 (대표님 확인 대기) |
| `.claude/agents/copy-editor.md` | 문구 담당 에이전트. 근거 규칙은 `ref/humanize-korean-quick-rules.md` |
| `tools/shot.mjs` | 화면 캡처 도구 |
| `디자인 피드백 기록.md` | 대표님 피드백 → 원인 → 고친 것 → 지킬 원칙. 화면을 고치기 전에 먼저 읽는다 |
| `.claude/agents/design-director.md` | 화면과 이미지를 판정하는 디자인 검토 에이전트 |
| `analyze.py` | 색·모양·출처 계산 |
| `ref/showcase.json` | 소개 페이지의 사례 분석 (취향 6가지와 근거 핀) |
| `개선 기록.md` | MOVO(index.html)를 참고해 demo.html을 고친 기록: 무엇을 가져오고 버렸는지, 검증에서 나온 문제와 해결 |
| `ref/demo.before-movo.html` | 그 작업 전 demo.html (되돌릴 때 이 파일을 demo.html로 복사) |
| `report/pins.csv` | 핀 번호표 |
| `pins/pinterest/**/*.json` | 받아 둔 핀 정보 (사진 파일 없이 정보만, 사진은 핀터레스트 주소로 불러옴) |

새로 분석한 계정 정보는 서버에 남기지 않는다. 리포트는 손님 브라우저 탭(sessionStorage)에만 있다가 탭을 닫으면 사라진다. 내 계정(`pins/`)은 그대로 둔다.

남의 핀 정보가 들어 있으니 공유하지 않는다.
