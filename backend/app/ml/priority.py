"""
Report-volume priority.

Source: ml_original/priority/priority.py - predict_priorities() is unchanged.
It ranks active incidents by how many students reported them: the top third
is High, the middle third Medium, the rest Low.

volume_priority() wraps it for a single incident. The backend combines this
signal with the keyword safety rules (app/services/priority_prediction.py) and
always keeps the HIGHER of the two, so volume can raise urgency but never
lower a safety-critical one.
"""


def predict_priorities(active_incidents):
    report_counts = [incident["report_count"] for incident in active_incidents]
    sorted_counts = sorted(report_counts)
    total = len(sorted_counts)

    for incident in active_incidents:
        count = incident["report_count"]
        rank = sorted_counts.index(count)
        percentile = rank / (total - 1) if total > 1 else 1

        if percentile >= 0.67:
            priority = "High"
        elif percentile >= 0.33:
            priority = "Medium"
        else:
            priority = "Low"

        incident["priority"] = priority

    return active_incidents


def volume_priority(incident_id, report_counts: dict) -> str | None:
    """
    report_counts: {incident_id: number_of_reports} for all active incidents.
    Returns "high" / "medium" / "low" for incident_id, or None when the signal
    is not meaningful (a single report, or fewer than 3 active incidents to rank).
    """
    
    if report_counts.get(incident_id, 0) < 2 or len(report_counts) < 3:
        return None
    ranked = predict_priorities(
        [{"incident_id": k, "report_count": v} for k, v in report_counts.items()]
    )
    for item in ranked:
        if item["incident_id"] == incident_id:
            return item["priority"].lower()
    return None
