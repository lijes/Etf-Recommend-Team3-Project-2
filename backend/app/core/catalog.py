from __future__ import annotations


OPTIONS_VERSION = "v1.0.0"
RULE_VERSION = "v1.0.0"
THEME_MAPPING_VERSION = "v1.0.0"

PERIODS = [
    {"id": "1y", "label": "1년"},
    {"id": "3y", "label": "3년"},
    {"id": "5y", "label": "5년"},
]

THEMES = [
    {"id": "semiconductor", "label": "반도체", "keywords": ["반도체", "semiconductor"]},
    {"id": "secondary_battery", "label": "2차전지", "keywords": ["2차전지", "배터리", "secondary battery"]},
    {"id": "automotive", "label": "자동차", "keywords": ["자동차", "모빌리티", "automotive"]},
    {"id": "finance", "label": "금융", "keywords": ["금융", "은행", "보험", "finance"]},
    {"id": "bio_healthcare", "label": "바이오·헬스케어", "keywords": ["바이오", "헬스케어", "제약", "bio", "healthcare"]},
    {"id": "ai_robotics", "label": "AI·로봇", "keywords": ["인공지능", "로봇", "ai", "robot"]},
    {"id": "k_content", "label": "K-콘텐츠", "keywords": ["콘텐츠", "미디어", "엔터", "k-content"]},
    {"id": "eco_friendly", "label": "친환경", "keywords": ["친환경", "환경", "탄소", "신재생", "clean energy"]},
]

RISK_PROFILES = [
    {"id": "conservative", "label": "안정형"},
    {"id": "balanced", "label": "균형형"},
    {"id": "growth", "label": "성장형"},
    {"id": "aggressive", "label": "공격투자형"},
]

# Metric order: return, volatility, max drawdown, traded value, net assets, NAV gap.
PROFILE_WEIGHTS: dict[str, tuple[float, ...]] = {
    "conservative": (0.10, 0.25, 0.25, 0.15, 0.10, 0.15),
    "balanced": (0.20, 0.20, 0.20, 0.15, 0.10, 0.15),
    "growth": (0.30, 0.15, 0.15, 0.15, 0.10, 0.15),
    "aggressive": (0.35, 0.10, 0.10, 0.15, 0.10, 0.15),
}

METRIC_DIRECTIONS = {
    "return": "higher",
    "volatility": "lower",
    "max_drawdown": "lower",
    "average_traded_value": "higher",
    "net_assets": "higher",
    "nav_gap": "lower",
}


def get_catalog() -> dict[str, object]:
    return {
        "options_version": OPTIONS_VERSION,
        "periods": [{"id": item["id"], "label": item["label"]} for item in PERIODS],
        "themes": [{"id": item["id"], "label": item["label"]} for item in THEMES],
        "risk_profiles": [{"id": item["id"], "label": item["label"]} for item in RISK_PROFILES],
    }
