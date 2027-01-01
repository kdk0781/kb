# KB SMART RATE v1.6 SMART VISION
2027-01-01 · v1.5 SMART QUICK UPDATE 패치

## 적용
1. 모든 SMART ASSIST 창/Git 작업 종료. GitHub Desktop에서 기존 kb/main Fetch/Pull.
2. ZIP을 저장소 최상단에 풀고 동일 파일 덮어쓰기. 총 6개 파일만 추가/수정합니다.
3. 기존 interest/ 전체, ico, PWA, 계산기, 실제 금리 29개, 우대/스트레스, 기존 이력, GitHub Actions, rate_sources.json, 기존 로컬 draft, 잠금 및 Git 업로드 모듈을 포함하지 않으며 덮어쓰지 않습니다. 기존 v1.5가 적용된 상태가 전제입니다.
4. GitHub Desktop에서 변경 6개 확인 → Summary "KB SMART RATE v1.6 SMART VISION" → Commit to main → Push origin.
5. Windows 최초 설치 및 점검(아래). 기존 BAT 더블클릭으로 실행.

## Windows OCR 설치 (최초 한 번)
OCR는 로컬 Tesseract 5 및 한국어 kor / 영어 eng 언어 모델을 사용합니다. 공식 안내:
- https://tesseract-ocr.github.io/tessdoc/Installation.html
- Windows 설치 안내: https://github.com/UB-Mannheim/Tesseract_Dokumentation/blob/main/Tesseract_Doku_Windows.md
- 언어 데이터: https://tesseract-ocr.github.io/tessdoc/Data-Files
Windows 설치 프로그램에서 추가 언어 중 Korean을 선택(English도 설치). 설치 위치 기본 C:\Program Files\Tesseract-OCR. 해당 경로 tessdata에 kor.traineddata와 eng.traineddata가 있어야 합니다. 기존 설치 경로가 다르면 PATH 또는 KB_TESSERACT 환경변수(실행 파일 전체 경로)를 설정합니다.
CMD에서 kb 저장소 최상단으로 이동 후:
    KB_SMART_ASSIST_Run.bat vision-setup
Pillow를 설치하고 OCR 엔진/언어 파일을 점검합니다. OCR READY가 표시되어야 합니다.
재점검:
    KB_SMART_ASSIST_Run.bat vision-check
선택 사항인 이전 자동 탭 기능 설치 명령은 그대로:
    KB_SMART_ASSIST_Run.bat setup
OCR 설치 없이도 종전 클립보드/수동 등록 방식 가능.

## 일상 사용
1. KB_SMART_ASSIST_Run.bat 실행 → 새 검증 시작 (이전 자료 보관) 클릭.
2. 8개 공식 페이지 순서대로 열기. 자동 탭 이동은 이전과 동일하게 접근 허용 시에만 시도합니다. 실패하면 일반 브라우저에서 금리 및 이율 탭을 직접 클릭합니다.
3. 상품 URL은 기존에 확인된 자동 이동 결과를 이용하거나 수동 브라우저에서 주소창 Ctrl+L, Ctrl+C로 인식합니다. 프로그램 주소 항목에서 상품코드가 일치해야 합니다. 금리표 자체를 드래그하거나 복사할 필요는 없습니다.
4. PC 브라우저 창에 공개 금리표, 헤더, 공시일, 상품 제목을 표시(필요 시 Ctrl+-로 약간 축소). 주택담보 혼합형/변동형은 각각의 제목을 포함합니다.
5. 프로그램의 "금리표 화면 자동 인식" → 확인 → 4초 이내 국민은행 브라우저 창을 활성화. 화면에 떠 있는 브라우저 창만 캡처합니다. 화면 밖 데이터는 읽지 않습니다.
6. 세 가지 전처리/인식 설정으로 재인식합니다. 최소 두 번 일치한 숫자와 라벨을 등록 후보로 만듭니다. OCR의 인식 오류를 기존 숫자로 채우지 않습니다. 행의 산식, 정확한 5열, 명시적 라벨, 상품별 URL, 25개 행 및 4개 공유 기준금리, 공시일을 기존 RATE GUARD로 검증합니다.
7. 일부 표만 인식되면 인식된 행은 현재 상품에서 메모리에 누적합니다. 나머지 표의 헤더·제목·행을 화면에 띄운 뒤 다시 인식합니다. 서로 다른 공시일/숫자가 나오면 중단하고 "OCR 누적 초기화"로 해당 상품만 처음부터 재시도합니다. 이전에 등록된 상품이나 사이트는 건드리지 않습니다. 머리글이 화면 밖이면 축소하거나 다시 스크롤합니다.
8. 공시일이 두 번 이상 동일하게 인식되면 자동 입력합니다. 공시일 불명확하면 공식 페이지에서 날짜 확인 후 직접 입력. 모든 필수 행을 읽고 날짜가 있으면 상품별 확인 창이 뜹니다. 공식 상품/URL/조건/공시일/모든 5열 숫자를 직접 확인 후 예를 선택하면 등록하고 다음 상품을 엽니다. 아니오를 선택하면 미등록입니다. OCR이 정확해 보여도 반드시 사람이 대조해야 합니다.
9. OCR 실패가 계속되면 기존 복사/붙여넣기 또는 동일 자료 직접 확인 버튼을 사용합니다. OCR 후보가 잘못된 경우 누적 초기화 후 재시도. 자동 접근 차단을 우회하거나 숨겨진 데이터를 읽지 않습니다.
10. 8/8 및 25/25 등록 후 29개 변경 비교 → 검증 후 GitHub 자동 업로드 → 승인. 기존 29개 RATE GUARD, 급변동 차단, 금리 데이터/이력 보호, 검증 시각 갱신, 같은 KST 분 중복 방지, non-force Push, Git 잠금/복구 및 Push 재시도를 유지합니다.
11. GitHub Actions와 Pages 배포 성공 후 Ctrl+F5. Git Push 성공과 배포 성공은 다릅니다.

## 개인 정보 및 데이터 안전
- 촬영은 사용자가 버튼을 눌렀을 때만, Windows 활성 브라우저 창에 제한합니다. 공개 금리표만 띄우세요. 로그인/고객 정보/다른 사이트를 사용하지 마세요.
- 화면 이미지는 메모리로 OCR 엔진에만 전달하며 디스크 저장/외부 업로드하지 않습니다. 화면 밖은 촬영하지 않습니다. OCR 인식 행은 최종 사용자 승인 후 기존 로컬 draft에 저장됩니다.
- assist_last_check.json 버전 1.6, source_capture_methods 및 source_confirmed_at으로 OCR 직접확인/수동 텍스트/이전 자료 재확인 구분. 기존 수동 자료 산술 검증이고 공식 온라인 자동 검증 수치는 0을 유지합니다.
- 실제 은행 조건/URL을 사용자가 확인하는 것은 삭제하지 않았습니다. 두 번 동일하게 틀리는 OCR도 가능하므로 승인 없이 게시하지 않습니다.

## 오피스텔 라벨 수정 (사용자가 원하는 경우)
이미 수정한 현재 사이트를 보존하기 위해 interest/script.js를 ZIP에 포함하지 않습니다.
해당 파일에서 아래 한 줄 검색:
    <span class="label">${isOffice ? '고정 우대 0.90%p' : '전자계약 O'}</span>
다음으로 교체:
    <span class="label">${isOffice ? '전자계약 X' : '전자계약 O'}</span>
제목/설명/우대 계산 변수와 금리 값은 수정하지 마세요. 오피스텔은 기존 단일 카드 및 0.90%p 차감 유지. 변경 후 commit/push와 배포, Ctrl+F5.
참고: 기존 test_ui.js의 고정 우대 문자열 단언은 라벨 변경 시 실패할 수 있습니다. 로컬 테스트용 기준 데이터/라벨과 실제 사용자 수정 사이트를 구분하세요. GitHub Actions Python 테스트는 이 문자열에 의존하지 않습니다.

## 테스트 결과
- Python 90/90 통과(기존 70 + 신규 20).
- 8개 상품 모의 OCR 텍스트 → 25개 행 → 29개 전체 검증. OCR 다중 일치, 충돌, 5열 순서, 주택담보 제목, 숫자 소수점, 산식, 저신뢰도, 날짜 불일치, 상품 코드, 부분 누적/충돌 보호, 인식 재시도 테스트.
- 실제 Tesseract eng 엔진으로 합성 숫자 이미지 5개 인식 성공. 한국어 kor 엔진 및 실제 국민은행 화면, Windows 활성창 캡처는 이 개발 환경에서 실검증 불가합니다. PC에서 시범 실행 후 실제 인식률과 Windows 실행을 확인해야 합니다.
- 기존 JS 렌더러 25개 카드/9개 요약 PASS. 별도 모의 DOM에서 오피스텔 고정 우대 문구를 전자계약 X로 바꿨을 때 금리 수치·산식·레이아웃이 완전히 동일한지 테스트 PASS.
- 기존 Git 임시 원격 커밋/Push, 검증 시간 단독 갱신, 중복 방지 및 비정상 종료 복구 테스트 PASS. 사용자 GitHub 직접 수정/배포는 하지 않았습니다.
- PC 테스트 명령: KB_SMART_ASSIST_Run.bat test
