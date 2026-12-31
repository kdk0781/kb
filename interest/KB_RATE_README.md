# KB SMART RATE AUTO UPDATE v1.0
## 설치 전 중요
- 기존 사이트: https://kdk0781.github.io/kb/interest/
- 기존 저장소: https://github.com/kdk0781/kb/tree/main/interest
- 이 ZIP은 **기존 kb 저장소에 병합하는 패치**입니다. 저장소 전체 교체본이 아닙니다.
- GitHub 공개 디렉터리에서 interest의 기존 7개 파일, 루트 ico 및 다른 여러 페이지를 확인했습니다. 첨부 ZIP에 기반하여 수정했으며 원격 파일의 개별 바이트까지 대조하지는 않았습니다.
- 공식 상품 페이지(은행 obank.kbstar.com)는 조사 환경에서 robots 제한/HTTP2 접속 오류로 실제 금리표를 열 수 없었습니다. KB 공식 콘텐츠에서 표 형식은 확인했으나 KB스타 아파트담보대출 조건이 현재 금리표와 다르므로 자동 입력에 사용하지 않았습니다.
- 따라서 현재 공식 매핑 **0/24 검증 완료**입니다. 모의 시험 성공은 실시간 데이터 수집 성공을 뜻하지 않습니다.
- SGI URL은 2021년 연구자료에 인용된 공식 상품 URL 후보입니다. 현재 유효성 검증이 필요합니다. 나머지 3개의 URL과 모든 상품 조건은 확인 전 빈칸/미승인 상태입니다.
- 기존 숫자 29개를 그대로 보존하며 RATE GUARD가 확인 전 자동 게시를 차단합니다. 승인 후에도 24개가 모두 동일 조건/공시일로 검증되어야 변경됩니다.
- KB 공개 페이지의 자동 접근 허용 여부를 확인하고 이용 조건을 준수하십시오. robots.txt 불허, 로그인 요구, 접근 차단 발생 시 우회하지 않습니다.

## 1. 적용 (Windows / GitHub)
1. GitHub Desktop에서 기존 kb 저장소를 Fetch/Pull하여 최신으로 동기화하고 백업하세요.
2. ZIP을 별도 폴더에 풀고 **내용물**을 kb 저장소의 최상단에 병합하세요. 숨김 폴더 `.github`도 반드시 포함하세요.
3. 기존 `interest/` 파일은 덮어쓰되 `ico/`, 루트 index.html, 기타 앱 및 기존 다른 워크플로우는 삭제하지 마세요.
4. GitHub Desktop에서 변경 목록과 기존 금리 29개를 확인 후 Commit → Push origin.
5. 초기 상태는 '수동 보존 금리 · 공식 공시 자동 검증 전'입니다.
6. 웹/PWA 기존 주소가 유지됩니다. 처음 한 번 새로고침 버튼을 사용하세요.

## 2. 공식 소스 연결 및 점검
`kb-rate/rate_sources.json`을 UTF-8로 수정합니다.
- mort: KB주택담보대출(현재 사용하는 실제 상품명 확인)
- hf: KB주택전세자금대출(HF)
- hug: KB전세금안심대출(HUG)
- sgi: KB플러스전세자금대출(SGI)

각 상품의 **공개 금리표가 있는 세부 공식 HTTPS URL**을 입력하고, 실제 금리 산정에 적용된 상품명 및 신용등급, 담보/보증, 상환방식, 기간, 대출용도 등 조건을 확인합니다.
예: 조건이 공시 본문에 '신용등급 3등급', '만기일시상환', '대출기간 2년'으로 표시되며 실제 관리 조건과 같다면 그 문구를 conditions 배열에 정확히 넣습니다. 이 문자열은 예시일 뿐 현재 조건으로 확인된 값이 아닙니다.
`table_index`: 복수 금리 표가 있다면 inspect가 출력하는 0부터 시작하는 해당 표 번호 입력.
`rows`: 공시 표 첫 열의 실제 정확한 라벨을 확인하여 해당 키의 배열을 수정합니다. 6개월과 12개월을 구분하고 금융채 2년과 5년을 구분하세요. 비슷한 이름의 다른 상품을 대신 매핑하지 않습니다.
`render_js`: 공개 사이트의 정상 렌더링을 위해 JS가 꼭 필요한 경우에만 true; 사용 허용 확인 후 Python 환경에 `pip install playwright` 및 `python -m playwright install chromium` 실행. GitHub Actions는 설정에 따라 설치합니다. 로그인/차단/캡차 우회 기능 없음.
`same_m5_confirmed`: 기존 script.js는 금융채 5년 혼합형 및 5년 변동형에 동일 가산금리를 사용하는 구조입니다. 공식 상품 조건에서 두 방식의 값이 동일하다고 확인된 경우에만 true. 다르면 프로그램을 확장하기 전 승인 금지.

PC: Python 3.10 이상, Git은 선택(업로드 시 필요), 별도 API 키 불필요.
- KB_RATE_Run.bat → 4(Inspect) → mort/hf/hug/sgi 각각 실행. 모든 HTML 표와 공시 조건 확인.
- 또는 `py -3 kb-rate/update.py inspect --product mort`
- 직접 저장한 공식 HTML을 진단만 하려면 `py -3 kb-rate/update.py inspect --product mort --html "C:\\path\\mort.html"` (UTF-8 HTML, 자동 게시 기능 없음).
- 메뉴 1(Check API) 실행: 후보 데이터, 공시일, 상품별 5개 가산금리, 공식 우대금리/최저/최고 계산식 확인.
- `kb-rate/last_check.json`에서 실패 원인, 공시 값, 변경 후보를 확인합니다. 이 파일은 진단용이고 커밋하지 않습니다.
- 정확한 조건과 값이 확인된 경우에만 각 approved를 true로 설정하고 다시 check-api. 24/24 검증 후에만 update를 실행하세요.
- 일부 상품이 공개되지 않거나 실제 금리와 조건이 다른 경우 자동수집을 활성화하지 마십시오. 필요한 실제 공시 URL 및 조건 또는 정상 저장한 공식 금리표 HTML을 제공하면 파서를 맞춤 보완할 수 있습니다.

## 3. 24개 정확한 내부 필드 매핑
공개 페이지와의 실제 매핑은 위 승인 절차 전까지 미확정입니다. 다음 표는 기존 화면의 정확한 내부 대응입니다.

| 상품 | 금융채 | 신규 COFIX 6개월 | 신규 COFIX 12개월 | 신잔액 COFIX 6개월 | 신잔액 COFIX 12개월 |
|---|---|---|---|---|---|
| 담보 mort | m5 | n6 | n12 | s6 | s12 |
| HF hf | m2 | n6 | n12 | s6 | s12 |
| HUG hug | m2 | n6 | n12 | s6 | s12 |
| SGI sgi | m2 | n6 | n12 | s6 | s12 |

20개 가산금리: add.{상품}.{키}. 기준금리 4개: base.mor5(금융채5년), base.mor2(금융채2년), base.ncofix(신규 COFIX), base.scofix(신잔액 COFIX).
수동 유지 5개: base.primeOn, base.primeOff, stress.m5_cycle, stress.m5_mix, stress.v_6_12.
공시의 우대금리 및 최저/최고금리는 표의 산술 검증에만 사용하며 기존 수동 우대/스트레스 값을 덮어쓰지 않습니다. 신용/담보/상품 조건이 다른 표는 사용 금지.

## 4. RATE GUARD / SMART RECOVERY
- 공식 도메인 및 robots 검사, 상품명·승인 조건·공시일·정확한 행 이름·헤더·중복 여부 확인.
- 4개 상품 각각 5개 행, 공통 기준금리 4개 일치 확인.
- 공식 기준 + 가산 − 우대 = 최저, 기준 + 가산 = 최고 (오차 0.01%p 이내).
- 공시일 7일 이내 및 4개 상품 공시일 동일, 기존 데이터 대비 0.50%p 초과 급변동 차단. 설정 수정은 검토 후 가능.
- 일시적 연결 오류는 최대 3회 시도하되 불허/HTTP 오류/매핑 실패는 무의미한 반복 요청하지 않습니다. repair는 새로 4개를 재검증하며 이전 부분 데이터를 혼합하지 않습니다.
- 실패 시 금리 파일 변경 없음; last_check.json 및 Actions 진단 아티팩트에 이유 기록.
- 변경된 자동 대상 금리 숫자만 script.js 블록 안에서 수정. 우대·스트레스 및 기존 계산 유지. 계산식 표기 우대 값은 변수 연동.
- rate_history.json에 변경 전/후 스냅숏과 변경 필드 기록, rate_status.json에 마지막 성공한 검증일 기록. 동일 공시일/동일 값 재실행 시 사이트 파일 변경 없음.
- 네트워크 우선 JS/JSON, script URL 버전 자동 변경, 해당 앱 캐시만 삭제. 마지막 성공 검증일이 3일 넘으면 재확인 표시. '마지막 성공'이지 실시간 연결 상태가 아닙니다.
- 자동 수집이 실패했을 때 공개 사이트의 기존 상태는 그대로 유지되고 Actions에서 실패 확인 가능.

## 5. GitHub Actions (검증 전에는 수동 실행/check-only)
Actions → KB SMART RATE → Run workflow → check-api 선택.
기본 schedule은 월~금 KST 08:30 / 09:30 / 11:00 / 14:00 / 17:00 (UTC cron); 실제 시작은 GitHub 큐에 따라 지연 가능. 소스 미승인 시 빨간 오류는 정상적인 안전 차단으로 해석하세요.
스케줄은 변수 미설정 시 조회만 수행합니다. 자동 업데이트 활성화는 GitHub Settings → Secrets and variables → Actions → Variables에서 KB_RATE_DEPLOY_MODE 지정(아래 둘 중 하나) 후에만 가능합니다.

### A. 기존 Pages가 브랜치(main / root) 배포라면 (기존 설정 유지 추천)
- 변수 KB_RATE_DEPLOY_MODE = branch
- GitHub에 해당 저장소 Contents Read/write 권한의 fine-grained PAT를 발급하고 Actions Secret KB_RATE_PUSH_TOKEN 으로 저장. 토큰은 파일/채팅에 쓰지 마세요.
- 다른 저장소 권한이나 광범위 권한 부여하지 마세요.
- GITHUB_TOKEN으로 만든 커밋은 브랜치 기반 Pages 빌드를 시작하지 않으므로 PAT를 통한 push 또는 B 방식이 필요합니다.
- GitHub Pages 설정에서 main/root 유지. PAT 만료 시 갱신. PAT에 관한 실제 인증 가능 여부와 branch protection은 저장소에서 확인해야 합니다.

### B. Pages GitHub Actions 방식 (기존 사이트가 단순 정적 사이트일 때)
- 기존 워크플로우 및 사이트 배포 구조를 확인하고 Settings → Pages → Source = GitHub Actions 선택.
- 변수 KB_RATE_DEPLOY_MODE = pages
- PAT 필요 없음(GITHUB_TOKEN).
- workflow는 전체 저장소 HEAD를 GitHub Pages에 올립니다(interest만 배포하지 않음). .github 및 kb-rate 도구는 배포에서 제외합니다. 기존 Jekyll 빌드 의존성이 있다면 B 대신 A 선택.
- 기존 다른 Pages workflow가 있다면 중복 배포되지 않게 하나만 활성화하세요.
- 일반 main push 및 수동 deploy도 전체 정적 사이트 배포. 기존 GitHub Pages 환경 승인 조건이 있다면 승인 필요.
- 참고: https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site

검증된 경우 update 실행, 실패시 diagnostic artifact 다운로드. repair는 새로 재시도. Pages 배포 실패 시 Actions → deploy 재실행(또는 기존 branch Pages 작업 다시 실행). 동시 커밋 충돌이면 강제 push하지 않고 중단. 최신 main에서 재실행.
PC 메뉴 7은 현재 Git 체크아웃에 추적 파일 변경이 없어야 하고 main을 fast-forward한 다음 수집, 검증, 변경된 4개 사이트 파일만 stage하고 확인 후 push합니다. 사이트 공개 배포는 저장소 Pages 설정에 따릅니다.

## 6. 테스트 및 롤백
- `py -3 -m unittest discover -s kb-rate/tests -v`
- 13개 모의 테스트: 정상 24개 매핑, 수동 값 보존, 누락/중복/상품/조건/오래된 날짜/공시 산술/공통 기준/급변/승인/도메인 차단 및 업데이트·재실행·실패 시 파일 보존.
- Node.js script.js/sw.js 문법 검사 및 DOM 모의 테스트(21개 카드, 9개 요약, 계산식, 상태 표시) 완료. 실제 브라우저 바이너리 누락으로 PWA 실기기 및 화면 렌더링 테스트는 미완료입니다. 실제 은행 공시와 원격 Actions 실행도 검증 전입니다.
- 문제시 GitHub Actions 변수 KB_RATE_DEPLOY_MODE 제거 또는 workflow 비활성화. GitHub Desktop에서 해당 자동 업데이트 커밋을 Revert 후 Push. 기존 숫자는 rate_history.json 변경 전 스냅숏에도 기록.
- 진단 결과 공유 시 토큰이나 개인 금융정보를 포함하지 마십시오.
