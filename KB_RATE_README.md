# KB SMART RATE v1.1 MULTI SOURCE (기존 v1.0 패치)
## 상태
- 제공된 국민은행 공식 주소 8개 등록. 제품 코드/행 연결은 사용자 지정, 실제 금리표에서 상품명·조건·열/행 구조가 확인되기 전에는 모두 승인=false.
- GitHub 진단에서 SGI robots.txt 자동 수집 불허 확인(2026-12-31 23:00:55 KST). 이번 조사에서 같은 호스트 robots.txt 요청은 503, 웹 검색 도구의 공식 상품 페이지 열람도 실패. 8개 실시간 표/금리는 검증하지 못함. 접근 불허 또는 robots 확인 불가 시 페이지를 요청하지 않음.
- 다른 은행/금융채/COFIX 외부 수치가 KB 적용 금리와 일치한다는 검증 없이 대입하지 않음.
- v1.0의 4개 기준금리, 20개 가산금리, 3개 스트레스 수치 유지. 사용자 지정 우대율: 전자계약 O 1.20%p, X 0.90%p, 오피스텔 0.90%p 고정. 기존 O 1.10%p만 1.20%p로 변경되므로 기존 O 표시 금리는 0.10%p 감소.
- 담보 변동형 분리: 신규 m5v 값은 null(공식 확인 전). 기존 공통 m5를 임시 표시하되 카드에 '개별 공시 확인 전' 안내. 신규 오피스텔 4개 가산은 null, 최종 금리 미확인으로 표시.
- 8개 소스, 25개 공시 행(담보6, HF5, HUG5, SGI5, 오피스텔4), 공통 기준금리4 + 독립 가산25 = 29 자동화 대상. 표에서 공식 우대 25개도 함께 수집/기록하되, 사용자 지정 우대율 3개를 자동 변경하지 않음. 스트레스3개도 수동 유지. 상품별 우대의 실제 적용 여부는 은행 확인 필요.
- 서로 다른 출처의 기준금리 또는 공시일이 다르면 차단. 공식 최저/최고 산술, 중복, 누락, 공시일, 조건, 급변동 검증. 오피스텔 신규 첫 값은 비교할 기존 숫자가 없으므로 범위/산술/날짜/상품 확인만 적용. 29개 모두 검증되어야 일괄 반영.

## 설치
기존 kb 저장소 최상단에서 압축 내용물만 병합. 기존 ico, 다른 앱, GitHub Pages 설정 유지. 기존 rate_history.json은 ZIP에서 제외하여 기록을 덮어쓰지 않음; 반드시 기존 파일 유지. 기존에 별도 수정한 금리/스트레스가 있으면 script.js의 r 블록을 비교 후 사용자 값을 보존. 프로젝트 v1.0에 대한 패치로, 새 저장소용 전체본이 아님.
ZIP에 포함된 템플릿은 kb-rate/input_template.csv이며 빈 템플릿입니다. 실제 입력은 저장소 바깥에 보관하거나 GitHub Desktop에서 커밋 대상에서 제외하세요.
GitHub Desktop Fetch/Pull → ZIP 병합 → 변경 내용 확인 → Commit → Push.
기존 주소 https://kdk0781.github.io/kb/interest/ 유지. 사이트 하단 상태에서 자동검증 여부 확인.

## 8개 소스
| ID | 상품 코드 | 대상 |
|---|---|---|
| mort | LN20001160 | 금융채5년 혼합/변동 + COFIX 4 |
| hf_fixed | LN20001331 | HF 금융채2년 |
| hf_variable | LN20000026 | HF COFIX 4 |
| hug_fixed | LN20001332 | HUG 금융채2년 |
| hug_variable | LN20000064 | HUG COFIX 4 |
| sgi_fixed | LN20001333 | SGI 금융채2년 |
| sgi_variable | LN20000041 | SGI COFIX 4 |
| office | LN20001162 | 오피스텔 COFIX 4 |

## 온라인 수집
GitHub Actions → KB SMART RATE → check-api. 실제 robots 허용 및 공시 표 추출 성공 전에는 update 활성화하지 말 것. 현재 모든 approved=false. 온라인 승인 전에는 실제 상품명, 금리표 행, 공시일, 대출 조건 문구를 확인해 rate_sources.json의 product/rows/conditions/table_index를 정확히 맞춤 설정해야 함(현재 행 별칭은 후보).
robots 불허/응답 실패 시 동일 호스트의 페이지 요청을 차단. 우회하지 않음. 공개 페이지 접근이 허용될 경우에만 자동 수집. 여러 표가 있으면 table_index(단일 표), row_table_indexes(행별 표 번호 지정 예: {"m5": 2, "m5v": 3})로 정확히 지정하고, JS 렌더링이 필요하면 render_js=true를 검토(공개 탭만, 접근 규칙 준수; 실제 KB DOM 미검증).
GitHub Actions 기존 스케줄 평일 08:30,09:30,11:00,14:00,17:00 KST 유지. 모든 source 승인 전까지 예약 수집은 건너뛰며 수동 check-api만 진단에 사용. 기존 브랜치 Pages 운영이면 승인 후 KB_RATE_DEPLOY_MODE=branch 및 해당 repo contents write 권한의 KB_RATE_PUSH_TOKEN secret 필요. GitHub Actions Pages 모드 사용 시 KB_RATE_DEPLOY_MODE=pages 및 Pages Source=GitHub Actions. 기존 설정 확인 후 선택, 지금은 변수 미설정 권장. 자세한 v1 설정은 기존 README 방식과 동일. 토큰은 채팅이나 파일에 포함 금지.
GitHub에서 check-api가 실패하면 artifact kb-rate-diagnostics의 last_check.json 확인.

## 수동 제공자료 일괄 반영 (온라인 자동수집과 구별됨)
### CSV (권장)
1. KB_RATE_Run.bat 8번 → kb-rate/inputs/kb-rate-input.csv 빈 템플릿 생성. Excel에서 열고 공식 페이지 '금리 및 이율' 탭에서 25행 직접 확인.
2. source/product_code/row 열은 수정하지 마세요. disclosure_date = YYYY-MM-DD, basis_rate = 기준금리, spread_rate = 가산금리, official_discount = 공시 우대금리, lowest_rate = 공시 최저금리, highest_rate = 공시 최고금리. % 없이 숫자로 입력. 각 상품·조건·변동주기·공시일이 동일한 기준인지 확인한 후에만 conditions_confirmed에 YES를 기입.
3. CSV에 공시값만 직접 입력하고 고객 정보는 입력 금지. UTF-8 CSV로 저장. 9번 check-csv에서 검증/변경 후보 확인. 자동 공식 검증이 아니라 사람이 제공한 값의 구조/산술 검증이며, 자동수집 불허를 우회하지 않음.
4. 10번 apply-csv → 명시적 확인 후 local 사이트 파일 수정. 기존 공식 우대 대신 사용자 설정 O/X/office 적용. GitHub Desktop에서 interest/script.js, index.html, rate_status.json, rate_history.json 변경을 확인 후 Commit/Push. CSV/HTML/진단 파일은 업로드하지 말 것.
5. 누락/공시일 불일치/계산 오류/공통 기준 불일치/급변동 시 수정하지 않음.

### 사용자가 직접 저장한 공개 HTML (선택)
- 로컬 kb-rate/inputs 아래 mort.html, hf_fixed.html, hf_variable.html, hug_fixed.html, hug_variable.html, sgi_fixed.html, sgi_variable.html, office.html을 저장(UTF-8, 실제 금리 표가 HTML 안에 포함되어야 함). 사용자 제공 파일만 파싱하며 네트워크 접근 없음.
- 11번 Inspect로 표 구조 확인. 정확한 상품명과 조건 및 행을 설정한 후 approved=true. 12번 check-local, 13번 apply-local. 사용자 제공 자료로 분류됨.
- HTML의 금리표가 저장되지 않거나 실제 구조가 다르면 CSV 사용. 실제 HTML fixture 제공 전까지 KB 페이지 파서는 미검증.

## 검증/기록
- python -m unittest discover -s kb-rate/tests -v (19개 모의 테스트).
- node kb-rate/tests/test_ui.js (25개 카드, 9개 요약, 우대율, 신규 미확인 상태, 독립 혼합/변동 가산).
- rate_status.json: 자동검증 validated_fields=29 또는 수동 자료 manual_validated_fields=29(자동검증 0), 공식 우대금리 25개 별도 기록.
- rate_history.json: 변경 전후 스냅숏. 기존 history는 유지. 동일 소스 방식·공시일·값·공식 우대 관측값은 재실행 시 변경 없음.
- 기존 CSS, PWA manifest 및 아이콘 유지. JS/SW 문법 및 DOM 모의 테스트 완료. 실제 브라우저/기기 및 GitHub 원격 실행은 미검증.
