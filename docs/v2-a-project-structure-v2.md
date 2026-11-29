# 프로젝트 구조 설계서 — V2-A 상품 직접 뉴스

## 1. 기준과 범위

- 요구사항: `docs/v2-a-requirements-v2.md`; 기능: `docs/v2-a-function-breakdown-v2.md`; MVP: `docs/v2-a-mvp-plan-v2.md`.
- 작업 모드: **설계만**. 실제 폴더/모듈/DB/API 생성은 요청하지 않았으므로 수행하지 않는다.
- 현재 저장소: `webapp/`에 FastAPI, Jinja2, SQLite의 프로젝트 관리 앱이 있다. `app/main.py`, `api/routes`, `api/schemas`, `services`, `repositories`, `db/schema.sql`, `templates`, `static` 계층을 사용한다. ETF 추천 모듈은 현재 목록에서 확인되지 않았다.
- 보호 원칙: 프로젝트 관리 기능·테이블·화면을 수정하지 않고 ETF 기능은 명시적으로 분리한다. dependency 버전은 기존 `webapp/requirements.txt`를 기준으로 한다.
- 외부 뉴스/Decisions API의 필드, 권한, 호출 한도, 비용, 보관권리가 미확인이라 adapter 계약은 논리 설계이며 실연동 확정이 아니다.

## 2. 기능과 모듈

| F-ID / R-ID | 모듈·파일 후보 | 책임 | 의존성 | T-ID |
|---|---|---|---|---|
| V2A-F-01/R-21 | `app/etf/contracts/v1_result.py` | V1 결과 read-only 계약 검증 | V1 result repository | T-21 |
| V2A-F-02/R-22 | `app/etf/services/product_query.py` | 공식명/식별표현 보존 | 후보 상품목록 | T-22 |
| V2A-F-03/R-23 | `app/etf/integrations/news/` | 검색 API 추상화/검색 파라미터 | 승인된 공급자 | T-23 |
| V2A-F-04/R-24 | `app/etf/services/article_validation.py` | 날짜·문자·URL 정리/중복 제거 | 뉴스 adapter | T-24 |
| V2A-F-05~06/R-25~26 | `app/etf/integrations/decisions/`, `services/relevance.py` | 단일 후보-기사 판정과 응답 검증 | 허용된 text scope | T-25,T-26 |
| V2A-F-07~08/R-27~28 | `app/etf/services/news_result.py`, `api/schemas/news.py` | 직접 기사 최대 3, 상태·건수 계산 | 검증 판정 | T-27,T-28 |
| V2A-F-09~11/R-29~31 | `app/etf/repositories/news_results.py`, `contracts/news_result.py` | 출처·시점·버전·후속 전달 | DB policy 승인 | T-29~31 |
| V2A-F-12/R-32 | `app/api/routes/etf_news.py`, `app/templates/etf_candidate.html` | 기존 V1 카드 아래 뉴스 패널 추가 | 기존 추천 화면 계약 확인 | T-32 |

## 3. 제안 폴더와 파일 구조

아래는 신규 구현 시 추가 **후보**다. 실제 파일 생성은 하지 않았다. 라우터/템플릿 경로는 기존 코드와의 통합 설계 검토 후 조정한다.

```text
webapp/app/
  api/routes/etf_news.py
  api/schemas/etf_news.py
  etf/
    contracts/v1_result.py
    contracts/news_result.py
    services/product_query.py
    services/article_validation.py
    services/relevance.py
    services/news_result.py
    integrations/news/{base.py,provider_adapter.py}
    integrations/decisions/{base.py,provider_adapter.py}
    repositories/news_results.py
  templates/etf_candidate.html (또는 현재 추천 화면에 독립 panel include)
  static/js/etf_news.js (현재 화면 구현 방식 확인 후 결정)
```

뉴스 제공자/Decisions API별 파일명·SDK 의존성은 공식 명세를 확인한 뒤 고른다. 불필요하게 `agent` 또는 별도 서비스 서버를 새로 만들지 않는다.

## 4. 데이터와 API 계약

### API 후보

| 호출자 → 수신자 | 입력 필드·타입 | 출력 필드·타입 | 실패 코드·응답 | 계약 문서 |
|---|---|---|---|---|
| 화면 → Backend `POST /api/v2/etf-news-runs` | `v1_result_id:string`; 후보 선택을 받는다면 후보 ID 목록은 V1 결과 소속 여부 재검증 | `run_id`, `status`, `candidate_count` | 422 입력 오류, 404 V1 결과 없음, 409 기준 불일치, 502 공급자 실패(후보별 부분 상태 포함), 500 내부 오류 | API 계약 후보 |
| 화면 → Backend `GET /api/v2/etf-news-runs/{run_id}` | `run_id` | `v1_result_id`, 후보별 `candidate_id`, `status`, searched/validated/judged/direct/displayed count, 기사 목록, 출처/근거/기준 시각 | 404 결과 없음, 500 저장소/내부 오류 | API 계약 후보 |

HTTP 코드는 제안이며 현재 API 구현의 실제 오류 계약과 맞춘 후 확정한다. 외부 adapter 오류와 내부 프로그래밍 오류를 구분하고 공급자 비밀을 응답에 포함하지 않는다.

### 논리 데이터 관계

`V1 recommendation run (read only) → V2A news run → candidate news result → search batch → article → candidate-article decision → evidence/provenance`. 각 행에 V1 result ID, candidate ID, article ID, 기준일/수집시각, source, text scope, query/decision/calculation version, status를 둔다. 실제 DDL은 데이터 권리/보관정책 승인 전에 만들지 않는다. 프로젝트 관리 DB와는 별도 namespace/table prefix 또는 별도 ETF DB 중 하나를 설계 검토에서 택하며 기존 테이블과 혼용하지 않는다.

## 5. 상태와 오류 흐름

상태 후보는 요구사항 R-28과 동일하다: `queued`, `searching`, `judging`, `completed`, `no_search_results`, `no_direct_articles`, `insufficient_data`, `search_failed`, `judgment_failed`, `partial`, `blocked_by_policy`. 후보 수준과 전체 실행 수준을 분리한다. `direct`만 카드에 표시하며 `insufficient`는 모델 판정 라벨이지 성공 상태가 아니다. retry는 idempotency key/run ID로 중복 기사/호출 생성을 막고, 승인 전 횟수는 미정이며 호출 불가 시 즉시 `blocked_by_policy`로 종료한다. V1 카드 데이터는 V2A 저장/갱신 대상이 아니다.

## 6. 실행·검증 설계

| 항목 | 설계 |
|---|---|
| 환경 설정 이름 후보 | `NEWS_PROVIDER_*`, `DECISIONS_API_*`, `V2A_MAX_REQUESTS`, `V2A_TIMEOUT_SECONDS` (값/기본값 미기록, 승인 후 정의) |
| 비밀정보 | Backend 환경 설정/secret store; `.env.example`에는 placeholder만 |
| 의존성 | 기존 FastAPI/Pydantic/Jinja/SQLite 확인. HTTP client/SDK 추가는 공식 API 결정 후 선택 |
| 계획 검증 | T-21~32 고정자료/수동 UI 시나리오 |
| 실제 실행 | 미실행. 문서화된 로컬 실행법은 프로젝트 README 기반, 이 설계서로 신규 앱을 실행하지 않음 |

## 추적표

| R-ID | F-ID | MVP 기능 | 모듈/API | T-ID |
|---|---|---|---|---|
| R-21~22 | V2A-F-01~02 | 후보·공식명 확인 | contract/product_query | T-21,T-22 |
| R-23~24 | V2A-F-03~04 | 뉴스 수집/정리 | news adapter/article_validation | T-23,T-24 |
| R-25~26 | V2A-F-05~06 | 쌍별 판정/검증 | decisions adapter/relevance | T-25,T-26 |
| R-27~28 | V2A-F-07~08 | 표시/상태 | news_result/API schema | T-27,T-28 |
| R-29~31 | V2A-F-09~11 | provenance/후속 계약 | repository/contracts | T-29~31 |
| R-32 | V2A-F-12 | V1 보존/UI 격리 | route/template | T-32 |

## 확인 필요 사항과 단계 판정

| 항목 | 담당·확인 방법·시점 | 영향 |
|---|---|---|
| 추천 화면의 현재 route/결과 계약과 통합 위치 | 구현 전 기존 ETF UI 확인 | UI 파일 위치 조정 |
| 뉴스/Decisions 공식 provider, API 필드/권한/비용 | API 담당, integration 전 | 실제 호출 adapter 차단 |
| DB 분리/보관/삭제 정책 | 팀/보안 담당, 데이터 설계 전 | repository/migration 확정 불가 |

- 판정: **확인 필요**. 현 웹앱의 기존 계층은 확인했지만 ETF 추천 화면/API는 아직 없고 외부 연동 계약도 미검증이다.
- 실행 검증: 미실행(설계만). 이 설계서는 파일·DB·API를 만들지 않았다.
- 다음 단계: 승인된 단일 F-ID를 기준으로 구현 요청을 받아서만 코드 변경한다.
