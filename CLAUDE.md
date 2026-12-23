## 하네스: 창연명리 (changyeon)

**목표:** 사이트(changyeon4277.github.io) + 카카오챗봇(changyeon-kakao-bot) 운영을 전문 에이전트 팀으로 지원하고, 노트북 백업이 안 되는 환경에서 GitHub 원격 동기화를 실질적 백업선으로 관리한다. `changyeon` 저장소는 이 워크스페이스 루트의 `.claude/`와 `CLAUDE.md`(하네스 설정 자체)를 백업하는 용도로 확정.

**트리거:** 이 폴더 하위 프로젝트(사이트/챗봇/배포/백업) 관련 작업 요청 시 `changyeon-ops` 스킬을 사용하라. 단순 질문은 직접 응답 가능.

**변경 이력:**
| 날짜 | 변경 내용 | 대상 | 사유 |
|------|----------|------|------|
| 2026-09-22 | 초기 구성 (site-manager, bot-developer, deploy-ops 3개 에이전트 + changyeon-ops 오케스트레이터) | 전체 | 노트북 백업 불가 → 프로젝트를 이 폴더로 이전, 하네스로 운영 체계 구축 |
| 2026-09-22 | 전체 백업 실행 (3개 저장소 동기화 확인 + changyeon 저장소를 하네스 설정 백업소로 확정) | changyeon 저장소 | 사용자 요청 "백업해줘 전부" |
| 2026-09-22 | qa-reviewer 에이전트 + changyeon-qa 스킬 추가, changyeon-ops에 점진적 QA 단계 삽입 | agents/qa-reviewer.md, skills/changyeon-qa, skills/changyeon-ops | 사용자 요청 "하네스 엔지니어링" — QA/검증 에이전트 추가 |
| 2026-12-22 | Understand-Anything 플러그인(MIT, 코드베이스 지식그래프 분석) 등록 | .claude/settings.json | 사용자 요청 "코드/프로젝트 전체 분석 도구를 오픈소스로 적용" |
| 2026-12-22 | 사주 만세력 앱(apps/saju) 신규 제작 — 단일 HTML, 절기·음력 자체 계산, 독립 라이브러리와 대조 검증 | apps/saju | 사용자 요청 "처음부터 만들자" (기존 프로그램 분석·연동은 이용약관상 하지 않음) |
| 2026-12-23 | 사주 앱 AI 참조용 압축파일(dist/saju-app-for-ai.zip) + AI_HANDOFF.md + 출력 예시 추가, 안내 없는 '해외/직접입력' 출생지 항목 제거 | apps/saju | 사용자 요청 "다른 AI가 앱 만드는 데 참조할 수 있게 압축파일로 카톡 전송 가능하게" |
