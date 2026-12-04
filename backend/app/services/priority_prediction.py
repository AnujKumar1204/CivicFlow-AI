
import re


PRIORITY_RULES = {
    "critical": {
        "keywords": [
            "fire",
            "flames",
            "electric shock",
            "electrocution",
            "exposed live wire",
            "gas leak",
            "building collapse",
            "structural collapse",
            "severe injury",
            "life threatening",
            "major flooding",
        ],
        "score": 100,
    },
    "high": {
        "keywords": [
            "electrical short circuit",
            "sparking",
            "smoke",
            "sewage overflow",
            "sewage leakage",
            "burst pipe",
            "major water leakage",
            "water flooding",
            "no water supply",
            "network outage",
            "internet outage",
            "security risk",
            "unsafe condition",
            "urgent",
            "immediately",
        ],
        "score": 60,
    },
    "medium": {
        "keywords": [
            "water leakage",
            "pipe leakage",
            "blocked drainage",
            "drainage blockage",
            "broken equipment",
            "damaged equipment",
            "damaged furniture",
            "not working",
            "malfunction",
            "bad smell",
            "overflowing dustbin",
        ],
        "score": 30,
    },
    "low": {
        "keywords": [
            "minor",
            "cosmetic",
            "small repair",
            "routine cleaning",
            "minor damage",
            "suggestion",
        ],
        "score": 10,
    },
}


from app.ml.categories import CATEGORIES

CATEGORY_DEFAULTS = {
    name.lower(): info["default_priority"] for name, info in CATEGORIES.items()
}


def normalize_text(text: str) -> str:
    """Normalize text for keyword matching."""
    return re.sub(r"\s+", " ", text.lower().strip())




def is_negated(text: str, keyword: str) -> bool:
    """Detect common negation patterns before or after an urgency keyword."""

    escaped_keyword = re.escape(keyword)

    # Negation appearing before the keyword:
    # "no fire", "without any fire", "fire risk ruled out" is handled below.
    before_pattern = (
        r"\b(?:no|not|without|never|neither|absence of|ruled out)"
        r"(?:\s+\w+){0,3}\s+"
        + escaped_keyword
        + r"\b"
    )

    # Negation appearing after the keyword:
    # "fire risk is ruled out", "fire has been ruled out".
    after_pattern = (
        r"\b"
        + escaped_keyword
        + r"(?:\s+\w+){0,4}\s+"
        r"(?:is\s+|was\s+|has\s+been\s+|have\s+been\s+)?"
        r"(?:ruled out|not detected|not present|absent)"
        + r"\b"
    )

    return bool(
        re.search(before_pattern, text)
        or re.search(after_pattern, text)
    )




def predict_incident_priority(
    title: str,
    description: str,
    category: str | None = None,
) -> dict:
    """
    Generate an explainable rule-based priority recommendation.

    This is a baseline system, not a trained machine-learning model.
    An administrator must remain able to override the recommendation.
    """

    text = normalize_text(f"{title} {description}")
    normalized_category = (category or "").strip().lower()

    matched_rules = []

    for priority, rule in PRIORITY_RULES.items():
        for keyword in rule["keywords"]:
            if keyword in text and not is_negated(text, keyword):
                matched_rules.append({
                    "priority": priority,
                    "keyword": keyword,
                    "score": rule["score"],
                })

    # Highest-severity matching rule takes precedence.
    priority_order = ["critical", "high", "medium", "low"]

    if matched_rules:
        highest_priority = min(
            matched_rules,
            key=lambda item: priority_order.index(item["priority"]),
        )["priority"]

        matched_keywords = list(dict.fromkeys(
            item["keyword"] for item in matched_rules
            if item["priority"] == highest_priority
        ))

        reason = (
            f"Recommended {highest_priority} priority because "
            f"the complaint contains these urgency indicators: "
            f"{', '.join(matched_keywords)}."
        )

    else:
        highest_priority = CATEGORY_DEFAULTS.get(
            normalized_category,
            "medium",
        )

        reason = (
            f"No explicit urgency indicators were detected. "
            f"The recommendation uses the default priority for "
            f"the {normalized_category or 'unspecified'} category."
        )

    return {
        "predicted_priority": highest_priority,
        "reason": reason,
        "matched_keywords": list(dict.fromkeys(
            item["keyword"] for item in matched_rules
        )),
        "prediction_method": "rule_based_baseline",
    }


PRIORITY_ORDER = ["low", "medium", "high", "critical"]


def combine_priorities(rule_result: dict, volume: str | None) -> dict:
    """
    Final priority = the higher of the keyword/safety rules and the ML team's
    report-volume ranking (app/ml/priority.py). Volume can only raise urgency.
    """
    priority = rule_result["predicted_priority"]
    reason = rule_result["reason"]
    if volume and PRIORITY_ORDER.index(volume) > PRIORITY_ORDER.index(priority):
        reason += (
            f" Raised to {volume} because this incident is among the most "
            f"reported active incidents (report-volume model)."
        )
        priority = volume
    return {**rule_result, "predicted_priority": priority, "reason": reason, "volume_priority": volume}
