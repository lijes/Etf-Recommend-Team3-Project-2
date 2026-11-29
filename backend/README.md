# ETF Lens V1 Backend

## 실행

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

`.env`에 KRX 인증키를 설정한 뒤 아래 명령으로 API 서버를 시작합니다.

```powershell
python -m uvicorn app.main:app --reload
```

- Swagger: `http://127.0.0.1:8000/docs`
- 선택지: `GET /api/v1/options`
- 추천: `POST /api/v1/recommendations`
- 결과 조회: `GET /api/v1/recommendations/{result_id}`

## 환경 설정 전 확인

`.env.example`의 `KRX_FIELD_*`는 기본 필드 매핑 예시입니다. KRX에서 받은 ETF 일별매매정보의 공식 개발 명세와 대조해 실제 출력명·타입을 확인하세요. ETF 일별매매정보에 자산분류 필드가 없으므로, KRX 공식 ETF 전종목 기본정보를 근거로 `data/etf_classification.json`을 버전·기준일과 함께 관리합니다. `classifications`는 표준코드를 기준으로 하고 `code_aliases`에는 같은 원자료의 단축코드를 연결합니다. API가 단축코드 앞에 `A`를 붙여 반환하는 형식도 조회 시 정규화합니다. `domestic_equity`만 포함하며 `non_domestic_equity`, `leveraged`, `inverse`, `synthetic` 및 미분류 코드는 제외합니다. 분류 근거가 없는 ETF는 국내주식형으로 추정하지 않습니다.

추천 실행은 선택한 1/3/5년 구간의 평일별 자료를 조회합니다. 종가가 없는 일별 관측만 제외하며 ETF의 다른 날짜 이력은 유지합니다. 가격을 보간하거나 0으로 대체하지 않고, 변동성은 연속 거래 세션의 수익률만 사용합니다. 필수 지표 자료가 부족한 ETF는 후보에서 제외하고 결측 건수와 영향 ETF 수를 결과에 표시합니다. 자료는 Backend 프로세스 메모리에만 캐시하며 DB에는 정규화한 추천 결과만 저장합니다. 재시작하면 메모리 자료 캐시가 비워집니다. KRX 호출한도·이력 요청 정책을 확인한 뒤 실제 API를 사용하세요.

`.env`와 SQLite 결과 파일은 커밋하지 않습니다. 실제 인증키를 문서·코드·로그에 기록하지 마세요.
