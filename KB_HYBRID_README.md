# KB SMART RATE v1.2 HYBRID (v1.1 설치 대상 추가 패치)
## 적용 범위
- 기존 v1.1이 설치된 kb 저장소 전용. 압축을 기존 kb 최상단에 병합합니다. 이번 ZIP은 새 도구/테스트/설명서만 포함하여 interest 디렉터리, 현재 금리, 변경 이력, ico, PWA, 기존 BAT, rate_sources.json 및 GitHub Actions를 건드리지 않습니다.
- GitHub Desktop에서 먼저 Fetch/Pull 후 패치 파일만 Commit/Push. KB_HYBRID_Run.bat는 Windows Python 3 (Tkinter) 및 Git 필요. GitHub Desktop에서 기존 Git 로그인 완료 필요. Python 3.12 권장.
- 기존 check-api는 공식 사이트 접근 정책을 확인하는 진단용입니다. 2026-12-31 23:56:59 KST 실제 GitHub #4: 8개 URL 등록, 모두 robots.txt 자동 수집 불허, 실제 수집 0/29. 이를 우회하지 않습니다. '금리 및 이율' 탭을 자동 클릭하는 방식도 자동 수집이므로 사용하지 않습니다.
- 8개 상품의 동일 조건별 기준/가산/우대 데이터 전체를 제공하는 허용된 다른 공식 API는 이번 조사에서 확인하지 못했습니다.
  - 금융감독원 금융상품한눈에 https://finlife.fss.or.kr : 비교공시, 해당 8개 제품별 29개 요소의 일치 미검증.
  - 은행연합회 https://portal.kfb.or.kr : 비교공시/COFIX, COFIX 자체 지표는 제품별 가산금리가 아니므로 대체 입력 안 함.
  - 금융위원회 https://www.data.go.kr/data/15178802/openapi.do 주택금융상품정보: 상품 관련 정보, 해당 29개 요소 일치 미검증.
  - 한국금융연구원에 게재된 은행연합회 COFIX 공시: https://www.kif.re.kr/KIF/Publication/OthersDetail.aspx?ControlNo=371016&NodeID=402
## 실행
1. KB_HYBRID_Run.bat 더블클릭. 상품별 8개 탭.
2. 공식 페이지 브라우저에서 열기 클릭(사용자 클릭으로 일반 브라우저에서만 열림). 직접 '금리 및 이율' 탭으로 이동.
3. 주소창 URL을 복사해 URL 입력칸에 붙여넣기. 실제 공시 기준일 YYYY-MM-DD 직접 확인 후 입력.
4. 금리표의 기준/가산/우대/최저/최고 헤더와 행을 마우스로 선택하여 복사·붙여넣기. 표 이외의 고객정보나 개인 자료는 입력 금지. 고정형/변동형 및 공시조건을 직접 비교하고 체크. '이 상품 매핑 확인' 버튼에서 수치와 행을 직접 대조.
5. 8개 모두 반복. 8개 검증 / CSV 저장 버튼은 로컬 kb-rate/inputs/hybrid-preview.csv 생성 및 검증만 합니다(업로드 안 함). 텍스트는 메모리에만 존재하며 생성 CSV는 기존 inputs/ gitignore로 커밋되지 않습니다.
6. '검증 후 자동 업로드' 버튼은 원격 main 최신 여부와 로컬 변경 없음, 29개 금리 및 현재 데이터의 비교값을 검사합니다. 변경내역 확인창에서 승인하면 금리 적용, 4개 사이트 파일만 Commit, Push 및 원격 커밋 일치 확인까지 자동화. Git 로그인 오류 시 GitHub Desktop에서 인증 상태 확인. 페이지 배포는 기존 GitHub Pages 설정에 따릅니다.
7. 모든 금리가 같은 날짜이어야 합니다. 단위/산술/기준금리 일치/공시 날짜/급변동/중복/누락 검증. 공식 할인값은 관측·이력에만 사용; 기존 사용자 고정 1.20/0.90/0.90 및 스트레스 금리 유지.
8. 업로드 화면에는 수동자료 검증 29/29, 공식 자동수집 0/29를 구분합니다. 수동 입력 자료에 대한 검증이며 공식 값 자동 인증이 아닙니다.
## 복사 형식
지원: 행 이름 + 5개 숫자, 표 헤더는 기준/가산/우대/최저/최고 또는 최고/최저 역순. 탭, 공백, 여러 줄 셀 지원. 기존 rate_sources.json의 행 별칭과 정확히 매칭합니다.
실제 은행 DOM/복사 형식 미검증. 표가 다르면 자동으로 임의 매핑하지 않고 중단합니다. 실제 표 일부(상품명/기준일/공시조건 포함, 개인 정보 제외)를 제공하면 파서 개선 가능.
대안: 기존 KB_RATE_Run.bat의 CSV 템플릿 생성 및 직접 입력 후 HYBRID의 '기존 CSV로 업로드' 사용.
## 오류 복구
- 원격/로컬 HEAD 불일치, 다른 파일 수정/스테이징, 입력 변경, 브랜치/저장소 오류 → 업로드 전 차단. GitHub Desktop에서 정리/Pull 후 재검증.
- 커밋 후 Push 실패: '미완료 Push 재시도'는 기록한 커밋 및 부모 검사 후 해당 커밋만 Push. 원격이 달라져 있으면 자동 병합/강제 Push하지 않음. 기록은 무시 폴더 kb-rate/inputs/publish_pending.json에 저장, 정상 원격 확인 후 삭제.
- 커밋 전 적용은 성공했으나 Git commit 실패 또는 작업 갑작스러운 종료: GitHub Desktop에서 4개 변경 파일을 반드시 직접 확인한 뒤 커밋/푸시 또는 복원. 강제 초기화하지 않습니다.
- Windows BAT/실제 KB 브라우저 및 사용자 GitHub push는 환경상 미실행. Linux 임시 bare Git origin에서 실제 commit+push+실패 후 재시도 검증.
## 테스트
python -m unittest discover -s kb-rate/tests -v
node kb-rate/tests/test_ui.js (v1.1 초기 금리 기준 DOM 모의 회귀 테스트)
