# KB SMART RATE v1.4.1 — 검증 시각 갱신 및 레거시 정리

## 기존 금리가 동일해도 마지막 검증 시각을 표시
SMART ASSIST에서 8개 상품/29개 금리 전체 검증 및 최종 업로드 승인을 받은 후 실제 적용 시각을 갱신합니다.
- 금리/공시일/공식 우대 관측치/검증 모드/금리 revision이 모두 기존과 동일하면 `interest/rate_status.json`의 `checked_at`만 갱신합니다.
- 사이트는 KST 분 단위로 표시하므로 같은 KST 분에 반복 실행하면 파일 변경/커밋/Push를 하지 않습니다. PC 시각이 역행해도 갱신하지 않습니다.
- 다른 분에 새로 검증하고 업로드를 승인하면 검증 시각 변경을 전달하기 위해 상태 파일 1개의 커밋 및 Push가 필요합니다. 따라서 "시간 갱신과 GitHub 업로드 0회"를 동시에 보장할 수 없습니다. 새로운 금리 변경 이력/스크립트 변경/캐시 버전 변경은 없습니다.
- 실제 금리/공시 조건이 달라졌을 때는 기존 전체 검증/적용 경로 그대로입니다.
- 검증 실패 또는 취소 시 시각을 갱신하지 않습니다. 기존 사이트의 수동 제공 자료 산술 검증 안내, 날짜 및 우대/스트레스 수동 정책은 그대로입니다.
- 기존 HYBRID는 종전 동작을 유지합니다. 신규 SMART ASSIST에서만 갱신 옵션을 켭니다.
- 이미 열린 페이지는 새로고침 후 확인하세요. 기존 SW의 JSON network-first 및 no-store 경로를 그대로 사용합니다.

## 설치 방법
1. 현재 금리 자동 업로드 작업이 종료됐는지 확인. GitHub Desktop에서 kb/main Fetch/Pull.
2. ZIP을 kb 저장소 최상단에 복사하고 동일 파일 3개만 덮어쓰세요: kb-rate/update.py, publish.py, assist_gui.py. 기존 사이트/금리 데이터 및 Actions 파일은 ZIP에 없습니다.
3. 권장: 아래 정리 BAT 실행 후 GitHub Desktop에서 신규/수정 7개 및 삭제 5개를 확인하고 Commit to main → Push origin.
4. KB_SMART_ASSIST_Run.bat 실행(기존 이름 그대로). 기존 작업 자료가 아직 유효하면 복구된 8개 자료로 전체 검증 후 '검증 후 GitHub 자동 업로드'를 선택하고 확인. 새 공시 자료가 있으면 정상적으로 재등록.
5. 동일 금리이면 GitHub에 'chore: refresh KB rate verification time' 커밋 생성(같은 분에는 no-op). Pages 배포 완료 뒤 사이트 새로고침.

## 퇴역 파일 삭제 (선택)
KB_SMART_ASSIST_CLEANUP.bat를 더블클릭. 화면에 대상이 정확히 표시되면 DELETE 입력.
삭제 대상:
- KB_FULL_AUTO_README.md
- KB_FULL_AUTO_Run.bat
- kb-rate/full_auto.py
- kb-rate/full_auto_requirements.txt
- kb-rate/tests/test_full_auto.py

이 5개는 국민은행 접근 제한으로 퇴역한 v1.3 FULL AUTO 전용 파일입니다. v1.4 실행/테스트/workflow에서 의존하지 않습니다.
cleanup_legacy.py는 정확한 kb 원격 및 main, 설치 상태, 미완료 Push 유무, Git 추적 대상, 설치 당시 내용과 동일한지(줄바꿈 차이 허용) 확인 후 일반 git rm만 실행합니다. 원래 설치 후 사용자가 수정한 파일, 파일 누락, 다른 저장소 등은 중단합니다. 강제 삭제/자동 커밋/자동 Push는 하지 않습니다. GitHub Desktop에서 삭제 목록 확인 후 Commit + Push해야 GitHub 원격에서도 제거됩니다. 이미 제거했으면 대상 없음으로 정상 종료합니다.
기존 HYBRID/수동 CSV/공시 점검 등 보조 기능 파일과 해당 테스트, 원래 사이트 파일, ico/PWA, Actions, 데이터/이력은 보존합니다. 정리 도구는 유지보수용으로 남겨도 됩니다.

## 테스트
- v1.4 67개 중 퇴역 FULL AUTO 전용 테스트 14개 제외, 신규 5개 추가 = 58/58 PASS.
- 기존 JS 모의 DOM 25개 카드 / 9개 요약 PASS.
- 상태 파일만 변경, 다음 분 갱신, 같은 분 중복 방지, 시각 역행 방지, 기존 HYBRID/no-refresh 동작, 실패 시 무변경, 실제 임시 Git 원격 status-only 커밋/Push, 5개 파일 삭제 allowlist 및 변경 파일 차단 검증.
- 개발 환경에서 실제 사용자 GitHub에 직접 접근 가능한 쓰기 권한이 없으므로 원격 파일 수정/삭제/Push는 아직 수행하지 않았습니다. PC Windows BAT 및 실제 배포는 사용자 적용 후 확인해야 합니다.
