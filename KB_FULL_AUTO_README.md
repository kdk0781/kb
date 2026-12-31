# KB SMART RATE v1.3 FULL AUTO — PC 수집/검증/자동 업로드 (조건부)

## 중요한 제한
2027-01-01 개발 환경의 실제 진단: 공식 8개 모두 robots.txt 확인 HTTP 503으로 차단(0/8, 0/29).
이전 사용자 GitHub Actions 진단에는 8개 모두 robots.txt 자동 수집 불허로 기록되어 있음.
공식 페이지 직접 조회 역시 robots.txt 제한을 반환함. 따라서 **실제 국민은행 8개 페이지 자동 수집 성공은 검증되지 않았습니다.** 정상 PC에서 허가 여부와 실제 DOM을 확인해야 합니다. 제한이 지속되면 FULL AUTO는 중단하고 기존 HYBRID를 이용합니다.
이 버전은 Playwright로 일반적인 Edge/Chrome 창을 열고 공개 '금리 및 이율' 탭의 보이는 표만 읽도록 구현했습니다. 로그인, 인증, CAPTCHA, 보안도구 우회, 비공개 API, 차단 우회를 하지 않습니다. robots.txt 접근 실패/금지 시 브라우저 탐색을 시작하지 않습니다. PC 실행으로 제한이 자동 해제되는 것은 아닙니다.

## 설치 (기존 v1.2.1 위에 추가)
1. GitHub Desktop에서 kdk0781/kb, main 선택 → Fetch origin / 필요시 Pull origin.
2. 압축을 풀어 **kb 저장소 최상단**(interest, kb-rate 폴더가 있는 위치)에 복사.
   기존 파일 삭제 금지. ZIP은 신규 5개 파일만 포함하며 interest 데이터, PWA, ico, 디자인, 기존 HYBRID, GitHub Actions를 건드리지 않습니다.
3. GitHub Desktop Changes에 신규 파일 5개가 나타나면 Summary에 "KB SMART RATE v1.3 FULL AUTO" 입력 → Commit to main → Push origin.
4. Windows Python 3.10 이상, Git 명령어(PATH), Chrome 또는 Edge 필요.
5. 저장소 최상단의 KB_FULL_AUTO_Run.bat 더블클릭 → 1번 Playwright 설치.
   설치된 Edge/Chrome을 우선 사용합니다. 둘 다 실행 불가능할 때만 9번을 이용해 Chromium 추가 설치.
   기존 Git Credential Manager 로그인을 사용합니다. 토큰을 파일에 입력하지 않습니다.

## 최초 진단 — 반드시 먼저
- 2번 Check: 공식 URL 8개로 접근 허가를 확인하고 허가된 경우에만 창을 열어 금리 및 이율 탭을 클릭합니다.
- 6번으로 kb-rate/inputs/full_auto_last_check.json을 확인합니다.
- 8/8 및 numeric_checks_passed 29가 나오면 조건 검토 후보입니다. 아직 실제 업로드되지 않습니다.
- 0/8, 부분 수집, 공시일/표 제목/상품명 오류 시 자동 업로드하지 마세요. 해당 JSON을 보내 진단하거나 7번 HYBRID로 전환합니다.
- 3번 Approve: 화면에 출력되는 8개 상품/보증기관/표 제목/대출조건을 실제 공식 공시와 기존 사이트 기준으로 직접 비교한 뒤 **APPROVE**를 입력합니다. 최대 24시간 이내의 성공 진단만 승인 가능.
  승인 프로필은 이 PC의 무시 폴더(inputs)에만 저장합니다. 조건과 표 구조 변경 시 재진단·재승인해야 합니다.
  제목 없는 주택담보대출 5년 표는 두 표의 순서만으로 혼합/변동형을 추정하지 않습니다. 실제 DOM에 명시적 제목이 없으면 기존 HYBRID의 직접 확인 기능을 이용하세요.
- 4번 Update: 8개 페이지를 다시 수집 → 조건 프로필 일치 → 29개 검증 → 기존 금리 변경 → Git commit/push → 원격 HEAD 일치 확인.
  기존 GitHub Actions와 Pages 배포는 push 후 따로 실행됩니다. PC의 성공 표시는 GitHub 원격 업로드까지이며 Pages 배포 완료를 뜻하지 않습니다.
- 로컬 Git과 원격 main이 다르거나 작업 중 파일이 수정됐으면 멈춥니다. GitHub Desktop에서 먼저 정리하고 Pull하십시오.
- 수집 실패 시 기존 사이트, 공시일, 스크립트, 이력 및 원격 금리를 그대로 유지합니다.

## 상품 매핑 (4개 기준금리 + 25개 가산금리 = 29개)
| 상품 | 코드 | 가산금리 |
| --- | --- | --- |
| 주택담보 | LN20001160 | 금융채5년 혼합·변동, 신규6/12, 신잔액6/12 (6) |
| HF 고정 | LN20001331 | 금융채2년 (1) |
| HF 변동 | LN20000026 | 신규6/12, 신잔액6/12 (4) |
| HUG 고정 | LN20001332 | 금융채2년 (1) |
| HUG 변동 | LN20000064 | 신규6/12, 신잔액6/12 (4) |
| SGI 고정 | LN20001333 | 금융채2년 (1) |
| SGI 변동 | LN20000041 | 신규6/12, 신잔액6/12 (4) |
| 일반부동산/오피스텔 | LN20001162 | 신규6/12, 신잔액6/12 (4) |

공통 기준금리 mor5, mor2, ncofix, scofix는 각 행의 값이 동일해야 합니다. 우대금리는 공시값을 관측 기록 및 검산에만 사용; 기존 사이트 계산용 primeOn 1.20, primeOff 0.90, primeOffice 고정 0.90와 스트레스 금리 값은 유지됩니다.

## RATE GUARD / SMART RECOVERY
- HTTPS 공식 주소 및 정확한 상품 코드·페이지 코드, 상품명 확인.
- 공개 탭 정확 일치, 실제 렌더링 가시 표, 금리 헤더, 고정/변동형 제목 검증.
- 명시적 공시일, 8개 동일 공시일, 7일 이내, 미래 날짜/이전 공시일 차단.
- 25행 전부, 공통 기준금리 4개 일치, 중복 금지, 범위 점검, 가산/우대/최저·최고 산식 검사.
- 기존 금리 대비 0.50%p 초과 변화 자동 차단(기존 설정 유지).
- 8개 모두 통과하지 않으면 부분 업데이트 없음.
- 브라우저 일시 시간 초과만 제한적으로 1회 재시도. 차단은 재시도하지 않음.
- GitHub origin/main 정확 매칭, 로컬 clean, 원격 HEAD 동시 변경 점검, 강제 push 금지.
- 검증된 4개 파일만 업데이트: script.js, index.html, rate_history.json, rate_status.json.
- 기존 JS 캐시 버전 마커 및 검증 상태 활용. 금리 변경만 이력에 기록; 같은 날짜/값/관측치의 같은 날 재실행은 중복 커밋 방지.
- Push 실패(커밋 완료 후)는 5번으로 동일 커밋만 재시도. 이전 HYBRID와 같은 pending journal 사용. 원격 다른 변경 발생 시 자동 병합하지 않음.
- Git commit 전 단계에서 실패/PC 강제 종료되면 GitHub Desktop에서 변경 파일을 확인하고 수동 정리 후 재시도. 의심스러운 변경을 강제 삭제하지 않음. 다른 실행이 없다는 것을 확인한 경우에만 kb-rate/inputs/full_auto.lock (빈 폴더)을 삭제할 수 있음.

## 옵션: PC에서 수동 실행/작업 스케줄러
최초 실제 검증과 승인 후에만 다음 명령을 사용합니다.
- `KB_FULL_AUTO_Run.bat check`: 8개 진단만, 비대화형
- `KB_FULL_AUTO_Run.bat update`: 8개 재수집/검증/자동 Git push, 메뉴와 pause 없이 종료
- 직접 지정: `py -3 kb-rate/full_auto.py check --browser chrome` (msedge, chromium도 가능)
- Windows 작업 스케줄러에서는 프로그램/스크립트에 cmd.exe, 인수에 /c "절대경로\KB_FULL_AUTO_Run.bat" update, 시작 위치에 kb 저장소의 절대 경로를 지정. Chrome/Edge 창이 보이도록 **사용자가 로그온할 때만 실행**으로 설정. 중복 실행 금지 설정 권장.
- PC가 꺼져 있거나 네트워크/인증 문제, 절전 상태에서는 동작을 보장할 수 없습니다. 다른 컴퓨터에서 저장소에 변경이 생기면 Pull이 필요합니다.
- 처음에는 자동 예약하지 말고 2번 결과부터 검토하세요. 8개 직접 수집이 계속 차단된다면 7번 HYBRID로 운영.

## 테스트 결과
- 기존 Python 36개 + 신규 Python 14개 = 50/50 PASS (오프라인 합성 표 및 실제 로컬 bare Git 저장소).
- 기존 JS 회귀 25개 카드 / 9개 요약 PASS (모의 DOM).
- 8개 상품/25행/4 기준금리, 잘못된 URL/상품/탭/날짜/중복/누락/산식/공통기준금리 충돌, 조건 변경 감지, 자동 접근 차단, 실제 로컬 Git commit·push, Push 실패 복구, 반복 실행 중복 방지, 수동 우대·스트레스 유지 검증.
- 실제 은행 진단 0/8(robots HTTP 503) — 기대된 차단 상태로 파일 미변경.
- Windows BAT/Chrome/Edge 실제 실행, 은행 DOM 구조 및 실시간 금리 29개, 실제 GitHub push와 Pages 배포는 미검증. 개발 환경 Chromium 실행 파일 미제공으로 브라우저 DOM 종단 테스트 미실행.
- 사용자 저장소 및 운영 사이트에 직접 푸시하지 않았습니다. 사용자 PC의 최신 데이터는 이 ZIP으로 교체되지 않습니다.
