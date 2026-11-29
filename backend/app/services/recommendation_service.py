from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
import re
from uuid import uuid4

from app.core.catalog import OPTIONS_VERSION, RULE_VERSION, THEMES, THEME_MAPPING_VERSION
from app.api.schemas.recommendations import RecommendationRequest
from app.providers.krx_client import (
    ETFDailyRecord,
    KRXClient,
    KRXProviderError,
    classification_version,
    has_official_classification,
    is_domestic_equity,
    official_classification,
)
from app.repositories.recommendation_repository import RecommendationRepository
from app.services.metrics_service import MetricSet, calculate_metrics, period_years
from app.services.ranking_service import rank_metrics, sort_codes


METRIC_LABELS = {
    "return": ("기간 수익률", "%"),
    "volatility": ("연환산 변동성", "%"),
    "max_drawdown": ("최대 낙폭(MDD)", "%"),
    "average_traded_value": ("최근 20거래일 평균 거래대금", "원"),
    "net_assets": ("순자산총액", "원"),
    "nav_gap": ("NAV 괴리율", "%"),
}


def _keyword_matches(keyword: str, text: str) -> bool:
    if not keyword:
        return False
    if keyword.isascii() and all(char.isalnum() for char in keyword):
        return re.search(rf"(?<![A-Za-z0-9]){re.escape(keyword)}(?![A-Za-z0-9])", text, re.IGNORECASE) is not None
    return keyword.casefold() in text.casefold()


class RecommendationService:
    def __init__(
        self,
        krx_client: KRXClient | None = None,
        repository: RecommendationRepository | None = None,
    ):
        self.krx_client = krx_client or KRXClient()
        self.repository = repository or RecommendationRepository()

    def recommend(self, request: RecommendationRequest) -> dict[str, object]:
        # Korea uses UTC+09:00 year-round; a fixed offset avoids Windows tzdata dependency.
        end_date = datetime.now(timezone(timedelta(hours=9))).date()
        start_date = _subtract_years(end_date, period_years(request.investment_period_id))
        records, collected_at, missing_close_counts = self.krx_client.fetch_history(start_date, end_date)
        if not records:
            raise KRXProviderError(
                "KRX_DATA_UNAVAILABLE",
                "KRX API에서 선택한 기간의 ETF 자료를 받지 못했습니다.",
                retryable=True,
            )
        by_code: dict[str, list[ETFDailyRecord]] = defaultdict(list)
        for record in records:
            by_code[record.etf_code].append(record)
        as_of_date = max(record.base_date for record in records)
        market_dates = sorted({record.base_date for record in records})
        theme = next(item for item in THEMES if item["id"] == request.theme_id)

        eligible_metrics: dict[str, MetricSet] = {}
        latest_by_code: dict[str, ETFDailyRecord] = {}
        evidence_by_code: dict[str, list[dict[str, str]]] = {}
        filters_by_code: dict[str, list[dict[str, object]]] = {}
        excluded = Counter()
        unknown_classification_count = 0
        domestic_candidate_count = 0
        for code, history in by_code.items():
            history.sort(key=lambda item: item.base_date)
            latest = history[-1]
            latest_by_code[code] = latest
            filters: list[dict[str, object]] = []

            classification = official_classification(latest)
            if not has_official_classification(latest):
                unknown_classification_count += 1
            domestic = is_domestic_equity(latest)
            if domestic:
                classification_reason = "공식 분류표 기준 국내주식형이며 승인된 제외 유형이 아님"
            elif classification is None:
                classification_reason = "KRX 공식 분류표에서 종목코드 분류를 찾지 못함"
            elif classification.casefold() in {"leveraged", "inverse", "synthetic"}:
                classification_reason = f"공식 분류표에서 '{classification}' 유형으로 확인되어 정책상 제외"
            else:
                classification_reason = f"공식 분류값 '{classification}'이 국내주식형 포함 기준과 일치하지 않음"
            filters.append({"id": "domestic_equity", "label": "국내주식형", "passed": domestic,
                            "reason": classification_reason})
            if not domestic:
                excluded["국내주식형 분류 확인 불가/비대상"] += 1
                filters_by_code[code] = filters
                continue
            domestic_candidate_count += 1

            same_as_of = latest.base_date == as_of_date
            filters.append({"id": "same_as_of", "label": "동일 기준일", "passed": same_as_of,
                            "reason": "전체 자료의 최신 거래 기준일과 일치" if same_as_of else "최신 기준일 자료가 없어 비교 대상에서 제외"})
            if not same_as_of:
                excluded["전체 최신 기준일 자료 없음"] += 1
                filters_by_code[code] = filters
                continue

            text_fields = [("공식 종목명", latest.official_name), ("기초지수명", latest.index_name or "")]
            evidence: list[dict[str, str]] = []
            for field_label, text in text_fields:
                for keyword in theme["keywords"]:
                    if _keyword_matches(str(keyword), text):
                        evidence.append({"field": field_label, "matched_keyword": str(keyword), "matched_text": text})
            theme_match = bool(evidence)
            filters.append({"id": "theme_match", "label": "산업/테마", "passed": theme_match,
                            "reason": f"'{theme['label']}' 키워드 근거 있음" if theme_match else "공식 종목명·기초지수명에서 일치 근거 없음"})
            if not theme_match:
                excluded["테마 매칭 근거 없음"] += 1
                filters_by_code[code] = filters
                continue
            evidence_by_code[code] = evidence

            affordable = request.investment_amount >= latest.close
            filters.append({"id": "affordable", "label": "투자금 기준 1좌", "passed": affordable,
                            "reason": "기준일 종가 1좌 가격이 투자금 이하" if affordable else "기준일 종가 1좌 가격이 투자금을 초과"})
            if not affordable:
                excluded["예산으로 기준일 종가 1좌 매수 불가"] += 1
                filters_by_code[code] = filters
                continue

            required_start = _subtract_years(as_of_date, period_years(request.investment_period_id))
            expected_start_date = next((day for day in market_dates if day >= required_start), None)
            metrics = calculate_metrics(
                history,
                request.investment_period_id,
                expected_start_date,
                market_dates,
            )
            metric_complete = metrics is not None
            filters.append({"id": "required_metrics", "label": "필수 지표", "passed": metric_complete,
                            "reason": "여섯 지표 계산 완료" if metric_complete else "가격 이력 또는 필수 KRX 지표가 부족함"})
            filters_by_code[code] = filters
            if not metric_complete:
                excluded["필수 지표 자료 부족"] += 1
                continue
            eligible_metrics[code] = metrics

        classifiable_code_count = len(by_code)
        if classifiable_code_count and unknown_classification_count == classifiable_code_count:
            status = "DATA_INSUFFICIENT"
            message = "KRX 응답 종목코드와 공식 분류표가 매칭되지 않습니다. 분류표 경로와 표준코드·단축코드 형식을 확인해 주세요."
        elif domestic_candidate_count == 0:
            status = "NO_ELIGIBLE_CANDIDATES"
            message = "국내주식형으로 분류된 ETF가 없습니다. 다른 자산 유형을 후보로 포함하지 않았습니다."
        elif not evidence_by_code:
            status = "NO_THEME_MATCH"
            message = "선택한 테마와 일치하는 공식 종목명·기초지수명 근거가 없습니다. 기준을 자동 완화하지 않았습니다."
        elif not eligible_metrics:
            status = "NO_ELIGIBLE_CANDIDATES"
            message = "모든 필수 분류·예산·지표 조건을 통과한 ETF가 없습니다. 기준을 자동 완화하지 않았습니다."
        else:
            status = "COMPLETED"
            message = "KRX 자료와 승인된 V1 기준으로 후보를 비교했습니다. 점수는 후보 집합 내 상대 비교이며 투자 적합성이나 수익을 보장하지 않습니다."

        scores = rank_metrics(eligible_metrics, request.risk_profile_id) if eligible_metrics else {}
        ordered_codes = sort_codes(list(eligible_metrics), eligible_metrics, scores)[:5]
        candidates: list[dict[str, object]] = []
        for rank, code in enumerate(ordered_codes, start=1):
            latest = latest_by_code[code]
            metrics = eligible_metrics[code]
            values = metrics.as_score_values()
            metric_outputs = []
            for metric_id, value in values.items():
                label, unit = METRIC_LABELS[metric_id]
                metric_outputs.append({
                    "id": metric_id,
                    "label": label,
                    "value": round(value, 4),
                    "unit": unit,
                    "observation_start": (
                        metrics.liquidity_observation_start.isoformat()
                        if metric_id == "average_traded_value"
                        else metrics.observation_start.isoformat()
                        if metric_id in {"return", "volatility", "max_drawdown"}
                        else metrics.observation_end.isoformat()
                    ),
                    "observation_end": metrics.observation_end.isoformat(),
                })
            candidates.append({
                "rank": rank,
                "etf_code": latest.etf_code,
                "official_name": latest.official_name,
                "index_name": latest.index_name,
                "score": round(scores[code], 4),
                "metrics": metric_outputs,
                "theme_evidence": evidence_by_code[code],
                "filter_results": filters_by_code[code],
            })

        result = {
            "result_id": str(uuid4()),
            "status": status,
            "candidate_count": len(candidates),
            "as_of_date": as_of_date.isoformat(),
            "collected_at": collected_at.isoformat(),
            "source": "KRX",
            "data_mode": "LIVE_API",
            "options_version": OPTIONS_VERSION,
            "rule_version": RULE_VERSION,
            "theme_mapping_version": THEME_MAPPING_VERSION,
            "classification_map_version": classification_version(),
            "observation_period": request.investment_period_id,
            "request_summary": request.model_dump(),
            "message": message,
            "excluded_count": sum(excluded.values()),
            "excluded_reasons": [f"{reason}: {count}개" for reason, count in sorted(excluded.items())],
            "data_quality": {
                "missing_close_observation_count": sum(missing_close_counts.values()),
                "affected_etf_count": len(missing_close_counts),
                "missing_close_policy": "해당 날짜 관측만 제외; 가격 보간·0 대체 없음",
            },
            "candidates": candidates,
        }
        self.repository.save(result)
        return result


def _subtract_years(value: date, years: int) -> date:
    try:
        return value.replace(year=value.year - years)
    except ValueError:
        return value.replace(month=2, day=28, year=value.year - years)
