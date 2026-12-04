"""
Complaint classifier - fine-tuned DistilBERT (12 categories).

Source: ml_original/complaint_classifier/Prediction/predict.py
The model weights, tokenizer and inference code are unchanged. The only
differences are that the model is loaded lazily (on first use, so the API
starts quickly) and that the top-3 alternatives are also returned.
"""
import threading
from functools import lru_cache
from pathlib import Path

_lock = threading.Lock()  # warm-up thread and first request must not load the model twice

MODEL_PATH = Path(__file__).resolve().parent / "classifier_model"

ID2LABEL = {
    0: "Sanitation & Cleanliness",
    1: "Electrical",
    2: "Plumbing & Water Supply",
    3: "Infrastructure & Civil Works",
    4: "Furniture & Equipment",
    5: "IT & Networking",
    6: "Academic & Administration",
    7: "Hostel & Accommodation",
    8: "Food & Mess Services",
    9: "Safety & Security",
    10: "Transport & Parking",
    11: "Other",
}


def _load():
    with _lock:
        return _load_once()


@lru_cache(maxsize=1)
def _load_once():
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    tokenizer = AutoTokenizer.from_pretrained(str(MODEL_PATH), clean_up_tokenization_spaces=True)
    model = AutoModelForSequenceClassification.from_pretrained(str(MODEL_PATH))
    model.to(device)
    model.eval()
    return torch, tokenizer, model, device


def predict_complaint(complaint: str):
    
    result = classify(complaint)
    return result["category"], result["confidence"]


def classify(complaint: str) -> dict:
    torch, tokenizer, model, device = _load()
    inputs = tokenizer(
        complaint,
        truncation=True,
        max_length=128,
        return_tensors="pt",
        return_token_type_ids=False,  # DistilBERT doesn't accept token_type_ids
    )
    inputs = {k: v.to(device) for k, v in inputs.items()}

    with torch.inference_mode():
        logits = model(
                input_ids=inputs["input_ids"],
                attention_mask=inputs["attention_mask"]
                ).logits
        probs = torch.softmax(logits, dim=1)[0]

    top = torch.topk(probs, k=3)
    ranked = []

    for probability, index in zip(top.values, top.indices):
        label_id = index.item()
        category = ID2LABEL[label_id]
        confidence = probability.item()
        confidence = round(confidence, 4)
        result = {
            "category": category,
            "confidence": confidence
        }

        ranked.append(result)

    return {
        "category": ranked[0]["category"],
        "confidence": ranked[0]["confidence"],
        "alternatives": ranked[1:]
    }


def warm_up() -> None:
    """Load the model in the background at startup."""
    classify("warm up")
