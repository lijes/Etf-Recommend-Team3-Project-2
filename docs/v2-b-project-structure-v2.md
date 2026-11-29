# 프로젝트 구조 설계서 — V2-B 편입기업 위험 분석

## 1. 기준과 범위

- 기준: [V2-B 요구사항](v2-b-requirements-v2.md), [기능 분해](v2-b-function-breakdown-v2.md), [MVP 계획](v2-b-mvp-plan-v2.md), [V1](etf-v1-requirements.md), [V2-A](v2-a-requirements-v2.md).
- 작업 모드: **설계만**. 실제 폴더, 코드, DDL, API, 환경설정은 만들지 않는다.
- 현재 웹앱은 `webapp/`의 FastAPI/Jinja2/SQLite 프로젝트 관리 앱이며 ETF route/table은 확인되지 않았다. 기존 `api/routes → schemas → services → repositories → db` 구조를 재사용할 수 있으나 프로젝트 관리 모듈과 데이터는 보존한다.
- 기존 의존성은 FastAPI/Pydantic/Uvicorn/python-dotenv/Jinja2. 외부 HTTP/금융/모델 SDK는 공급자와 공식 명세 확인 전 추가하지 않는다.

## 2. 기능과 모듈

| F-ID / R-ID | 모듈·파일 후보 | 책임 | 의존성 | T-ID |
|---|---|---|---|---|
| V2B-F-01/R-33 | `app/etf/contracts/v1_result.py`, `v2a_result.py` | V1/V2-A read-only 연결 | 기존 결과 계약 | T-33 |
| V2B-F-02~03/R-34~35 | `app/etf/integrations/holdings/`, `services/holdings_validation.py` | 공식 구성 수집, 기준일·중량·100% 대사 | 구성자료 접근/권리 | T-34,T-35 |
| V2B-F-04~05/R-36~37 | `services/entity_resolution.py`, `services/asset_classification.py` | 기업 ID 및 비기업 유형 확정 | 공식 코드/분류표 | T-36,T-37 |
| V2B-F-06/R-38 | `integrations/company_data/`, `services/metric_quality.py` | 지표 수집/출처·단위·기간 검증 | 승인된 출처/지표 정책 | T-38 |
| V2B-F-07~08/R-39 | `integrations/news/`, `integrations/decisions/`, `services/company_relevance.py` | V2-A 공통 전처리 재사용, 기업 전용 검색/판정 | 공식 기업 ID, text scope 권한 | T-39 |
| V2B-F-09/R-40 | `services/event_analysis.py` | 사건 묶기, 사실상태/정정/해소/상반 기사 | 입력 텍스트/모델 규칙 | T-40 |
| V2B-F-10~12/R-41~42 | `services/risk_calculation.py`, `risk_policy.py` | 코드 계산·중복 위험 근거 제거 | 승인된 수식·버전 | T-41,T-42 |
| V2B-F-13~15/R-43~46 | `services/eligibility.py`, `candidate_summary.py`, `api/routes/etf_risk.py`, schemas/template | 완전성 게이트, 추천/제외 UI | 모든 선행 데이터 | T-43~46 |
| V2B-F-16~17/R-47~49 | `core/external_policy.py`, `repositories/risk_results.py`, contracts | 권한·예산·V1 격리·V3 전달 | 저장/보관 승인 | T-47~49 |

## 3. 제안 폴더/파일 트리

다음은 구현 단계용 후보 위치이며 실제 생성하지 않았다.

```text
webapp/app/
  api/routes/etf_risk.py
  api/schemas/etf_risk.py
  etf/
    contracts/{v1_result.py,v2a_result.py,risk_result.py}
    integrations/
      holdings/{base.py,provider_adapter.py}
      company_data/{base.py,provider_adapter.py}
      news/{base.py,provider_adapter.py}
      decisions/{base.py,provider_adapter.py}
    services/
      holdings_validation.py
      entity_resolution.py
      asset_classification.py
      metric_quality.py
      company_relevance.py
      event_analysis.py
      risk_policy.py
      risk_calculation.py
      eligibility.py
      candidate_summary.py
    repositories/risk_results.py
  templates/etf_risk_results.html
  static/js/etf_risk.js
```

V2-A의 뉴스 검색·문자/URL/기간 처리 추상 기능은 재사용할 수 있지만 상품 ID용 query/판정 질문을 기업 ID용으로 재사용하지 않는다. 별도 adapter만 실제 제공자 확정 후 둔다. 모델용 별도 agent 런타임/SDK는 필요성과 권한 확인 전 설계에 넣지 않는다.

## 4. 데이터/API 계약

### API 후보

| 호출자 → 수신자 | 입력 필드·타입 | 출력 필드·타입 | 실패/응답 | 계약 문서 |
|---|---|---|---|---|
| 화면 → `POST /api/v2/etf-risk-runs` | `v1_result_id:string`, 기준일 선택 여부는 정책 승인 후 결정 | `run_id`, 실행 상태, 후보 처리 건수 | 422 유효성, 404 V1 결과 없음, 502 공식자료/제공자 실패를 후보별 상태로 변환, 500 내부 오류 | API 후보 |
| 화면 → `GET /api/v2/etf-risk-runs/{run_id}` | run ID | `v1_result_id`, V2-A 참조, eligible candidates, excluded candidates, company rows, basis/as_of, policy/calculation versions | 404 결과 없음, 500 저장/내부 오류 | API 후보 |
| 화면 → `GET /api/v2/etf-risk-runs/{run_id}/candidates/{candidate_id}/companies` | run/candidate ID | 기업 ID/비중/위험 근거/자료충족도/출처 | 404 후보 없음, 409 분석 미완료 | API 후보 |

상태 코드와 필드는 기존 FastAPI 오류 규약 및 확정된 provider 계약에 맞춰 구현 전 승인한다. 실패한 회사가 포함된 ETF는 결과의 `excluded_candidates`에만 있고 `eligible_candidates`에는 들어가지 않는다.

### 논리 데이터 모델

`V1 result → V2B run → holdings snapshot → holding(asset/entity ID, weight) → company data(metric/evidence) → article → company-article decision → event cluster → risk assessment → candidate eligibility/summary`. 원자료 스냅샷의 권한·저장 가능성을 확인하기 전 DDL 생성 금지. 재현에 필요한 최소 메타/원본 참조/해시/버전은 저장 정책 승인이 필요하다. 기업 동일 자료 캐시는 후보 독립으로 하되, holding weight와 candidate summary는 후보별 분리한다.

## 5. 상태와 오류 흐름

실행 상태 후보: `queued`, `holdings_fetch_failed`, `holdings_invalid`, `entity_mapping_failed`, `data_collection_failed`, `judgment_failed`, `analysis_incomplete`, `calculation_blocked`, `completed`. 후보 자격: `eligible` 또는 `excluded`; `eligible`만 V2-B 추천 영역에 표시한다. `excluded_reasons[]`에는 회사/자산/필드/출처/기준일과 원인 코드를 포함한다. 검색 0건은 조회가 성공했을 때만 결과 상태 `no_articles`로 기록할 수 있고, 그 자체로 위험 없음으로 간주하지 않는다. 미확인·오류·부분 분석은 후보 제외다.

실패 시 기존 V1/V2-A 응답을 별도 조회하고 유지한다. 외부 API 재시도/호출 중복을 막는 idempotency 정책은 공급자 쿼터 승인 뒤 정한다. 재시도 소진/권한 없음은 정상 완료로 변환하지 않는다.

## 6. 실행과 검증

| 항목 | 설계 |
|---|---|
| 환경 변수 후보 | `HOLDINGS_PROVIDER_*`, `COMPANY_DATA_PROVIDER_*`, `NEWS_PROVIDER_*`, `DECISIONS_API_*`, `V2B_*_LIMIT`; 실제 키/기본값 금지 |
| DB | 현재 SQLite는 프로젝트 관리 데이터 사용 중. ETF 결과는 별도 ETF DB 또는 격리 테이블 중 하나를 승인 후 선택. 기존 `schema.sql`에 덮어 쓰지 않음 |
| 의존성 | 기존 Pydantic/FastAPI 활용 가능. HTTP/모델 SDK는 provider 확정 후 추가 결정 |
| 고정자료 검증 | T-33~49: official holdings, weight sum, identity, metric units, event evidence, scores, incomplete exclusion, V1 preservation |
| 실 API 검증 | 미실행. 출처 권한·이용조건·API 필드 확인 뒤 승인된 제한 테스트 필요 |

## R/F/MVP/API/DB/T 추적

| R-ID | F-ID | MVP 기능 | 모듈/API | T-ID |
|---|---|---|---|---|
| R-33~37 | V2B-F-01~05 | 공식 구성·ID·대사 | holdings adapter/validation | T-33~37 |
| R-38~40 | V2B-F-06~09 | 기업 지표/뉴스/사건 | data/news/decision/event services | T-38~40 |
| R-41~42 | V2B-F-10~12 | 점수/중복 위험 계산 | risk_policy/calculation | T-41,T-42 |
| R-43~46 | V2B-F-13~15 | 완전성 게이트/화면 | eligibility/candidate summary/API | T-43~46 |
| R-47~49 | V2B-F-16~17 | 보안·장애격리·V3 | external policy/repository/contracts | T-47~49 |

## 확인 필요 사항과 단계 판정

| 미정 사항 | 담당·방법·시점 | 영향 |
|---|---|---|
| Holdings/기업지표/뉴스/Decisions provider 필드·권한·쿼터 | API·데이터 담당, 연결 구현 전 | adapter 실호출 비활성화 |
| 보관기간·원문/재배포 권리 | 보안/데이터 담당, DB 설계 전 | 저장 구조 확정 불가 |
| 전체 분석 호출량·시간/비용 | API 담당, 공급자 확정 및 표본 프로파일링 후 | 실시간 동기/비동기 처리 선택 |
| 위험 정책/버전 관리 담당 | 도메인 담당, 계산 구현 전 | 위험점수/추천 차단 |

- 판정: **확인 필요**. 기존 계층/SQLite 사용을 확인했고 별도 ETF module 경계를 제안했으나 공식 연동/위험 정책 계약은 미확정이다.
- 실행 검증: 미실행(설계만, 파일/DB 생성 없음).
- 다음 단계: 한 번에 하나의 승인된 F-ID를 구현 대상으로 지정한다.
