CATEGORIES = {
    "Sanitation & Cleanliness": {
        "department": "Housekeeping",
        "skills": ["cleaning", "sanitation", "waste management"],
        "default_priority": "low",
        "duration_minutes": 60
    },
    "Electrical": {
        "department": "Electrical",
        "skills": ["electrical repair", "lighting maintenance"],
        "default_priority": "medium",
        "duration_minutes": 90
    },
    "Plumbing & Water Supply": {
        "department": "Plumbing",
        "skills": ["plumbing", "pipe repair", "drainage maintenance"],
        "default_priority": "medium",
        "duration_minutes": 90
    },
    "Infrastructure & Civil Works": {
        "department": "Civil Works",
        "skills": ["civil repair", "masonry"],
        "default_priority": "medium",
        "duration_minutes": 180
    },
    "Furniture & Equipment": {
        "department": "Carpentry",
        "skills": ["carpentry", "furniture repair"],
        "default_priority": "low",
        "duration_minutes": 120
    },
    "IT & Networking": {
        "department": "IT Support",
        "skills": ["network troubleshooting", "computer repair"],
        "default_priority": "medium",
        "duration_minutes": 90
    },
    "Academic & Administration": {
        "department": "Administration",
        "skills": ["administrative support"],
        "default_priority": "low",
        "duration_minutes": 60
    },
    "Hostel & Accommodation": {
        "department": "Hostel Office",
        "skills": ["hostel maintenance"],
        "default_priority": "medium",
        "duration_minutes": 90
    },
    "Food & Mess Services": {
        "department": "Mess Services",
        "skills": ["mess supervision", "food safety"],
        "default_priority": "medium",
        "duration_minutes": 60
    },
    "Safety & Security": {
        "department": "Security",
        "skills": ["security patrol", "fire safety", "cctv maintenance"],
        "default_priority": "high",
        "duration_minutes": 60
    },
    "Transport & Parking": {
        "department": "Transport",
        "skills": ["transport coordination", "parking management"],
        "default_priority": "low",
        "duration_minutes": 60
    },
    "Other": {
        "department": "General Maintenance",
        "skills": ["general maintenance"],
        "default_priority": "low",
        "duration_minutes": 90
    }
}


CATEGORY_NAMES = list(CATEGORIES)


_BY_LOWER = {name.lower(): name for name in CATEGORY_NAMES}


def canonical_category(value: str | None) -> str | None:
    """Return the official spelling of a category, or None if unknown."""
    if not value:
        return None
    return _BY_LOWER.get(value.strip().lower())


def category_info(value):
    return CATEGORIES.get(canonical_category(value) or "Other", CATEGORIES["Other"])
