import os
from math import atan2, cos, radians, sin, sqrt

import threading
from functools import lru_cache

os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("TRANSFORMERS_NO_TF", "1")

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


CANDIDATE_SIMILARITY = 0.60   
DUPLICATE_SIMILARITY = 0.75   
ADDRESS_SIMILARITY = 0.65     
DUPLICATE_DISTANCE_M = 30     


_lock = threading.Lock()


def _model():
    with _lock:
        return _model_once()


@lru_cache(maxsize=1)
def _model_once():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME, device="cpu")


def generate_embedding(text):
    return _model().encode(text, convert_to_tensor=True, normalize_embeddings=True)


def calculate_similarity(embedding1, embedding2):
    from sentence_transformers import util

    return util.cos_sim(embedding1, embedding2).item()


def calculate_distance(lat1, lon1, lat2, lon2):
    R = 6371000  # Earth's radius in metres

    lat1 = radians(lat1)
    lon1 = radians(lon1)
    lat2 = radians(lat2)
    lon2 = radians(lon2)

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    c = 2 * atan2(sqrt(a), sqrt(1 - a))
    return R * c


def decide(new_complaint: dict, candidates: list[dict]) -> dict:
   
    complaint_embedding = generate_embedding(new_complaint["complaint_text"])
    address = (new_complaint["address"] or "").strip()
    address_embedding = generate_embedding(address) if address else None

    best = None
    for incident in candidates:
        
        if new_complaint["category"] != incident["category"]:
            continue

       
        complaint_similarity = calculate_similarity(
            complaint_embedding, generate_embedding(incident["complaint_text"])
        )
        if complaint_similarity < CANDIDATE_SIMILARITY:
            continue

        # 3. Address similarity
        incident_address = (incident["address"] or "").strip()
        address_similarity = (
            calculate_similarity(address_embedding, generate_embedding(incident_address))
            if address_embedding is not None and incident_address else 0.0
        )

        # 4. Geographic distance
        distance = None
        if None not in (new_complaint["latitude"], new_complaint["longitude"], incident["latitude"], incident["longitude"]):
            distance = calculate_distance(
                new_complaint["latitude"], new_complaint["longitude"],
                incident["latitude"], incident["longitude"],
            )

        scores = {
            "incident_id": incident["incident_id"],
            "complaint_similarity": round(complaint_similarity, 3),
            "address_similarity": round(address_similarity, 3),
            "distance": round(distance, 2) if distance is not None else None,
        }

        # 5. Duplicate decision (Decision.py rule)
        if complaint_similarity >= DUPLICATE_SIMILARITY and (
            address_similarity >= ADDRESS_SIMILARITY
            or (distance is not None and distance <= DUPLICATE_DISTANCE_M)
        ):
            return {"status": "DUPLICATE", **scores}

        if best is None or complaint_similarity > best["complaint_similarity"]:
            best = scores

    if best is not None:
        # Similar enough to be a candidate, but not certain: a human decides.
        return {"status": "REVIEW", **best}
    return {"status": "NEW_INCIDENT"}


def warm_up() -> None:
    generate_embedding("warm up")
