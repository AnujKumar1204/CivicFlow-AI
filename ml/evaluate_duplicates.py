
import csv
import sys
from pathlib import Path
from collections import defaultdict

# Make backend modules importable.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.services.incident_intelligence import (
    AUTO_LINK_THRESHOLD,
    REVIEW_THRESHOLD,
    CATEGORY_COMPATIBILITY,
    calculate_similarities,
    get_complaint_text,
    get_compatible_categories,
)

DATASET_PATH = Path(__file__).with_name("duplicate_test_cases.csv")

ACTIONS = ["auto_link", "review", "new_incident"]


def predict_action(row, similarity):
    """Simulate the matching decision for one candidate incident."""

    query_category = row["query_category"].strip().lower()
    candidate_category = row["candidate_category"].strip().lower()

    compatible = candidate_category in get_compatible_categories(
        query_category
    )

    distance = float(row["distance_m"])
    hours_apart = float(row["hours_apart"])
    candidate_status = row["candidate_status"].strip().lower()

    # Match eligibility checks from incident_intelligence.py.
    eligible = (
        compatible
        and distance <= 50
        and hours_apart <= 24
        and candidate_status not in {"resolved", "closed"}
    )

    if not eligible:
        return "new_incident"

    if similarity >= AUTO_LINK_THRESHOLD:
        return "auto_link"

    if similarity >= REVIEW_THRESHOLD:
        return "review"

    return "new_incident"


def main():
    with DATASET_PATH.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        rows = list(csv.DictReader(file))

    if not rows:
        print("ERROR: Dataset is empty.")
        return

    required_columns = {
        "query_title",
        "query_description",
        "query_category",
        "candidate_title",
        "candidate_description",
        "candidate_category",
        "distance_m",
        "hours_apart",
        "candidate_status",
        "expected_action",
    }

    missing = required_columns - set(rows[0].keys())

    if missing:
        print("ERROR: Missing CSV columns:", sorted(missing))
        return

    query_texts = [
        get_complaint_text(
            row["query_title"],
            row["query_description"],
        )
        for row in rows
    ]

    candidate_texts = [
        get_complaint_text(
            row["candidate_title"],
            row["candidate_description"],
        )
        for row in rows
    ]

    print("Calculating semantic similarities...")
    similarities = calculate_similarities(
        query_texts[0],
        candidate_texts[:1],
    ) if False else None

    # Calculate each query against its corresponding candidate.
    # This uses the same embedding model and normalization as the service.
    from app.services.incident_intelligence import get_embedding_model

    model = get_embedding_model()

    all_texts = query_texts + candidate_texts

    embeddings = model.encode(
        all_texts,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    )

    query_embeddings = embeddings[:len(rows)]
    candidate_embeddings = embeddings[len(rows):]

    import numpy as np

    scores = np.sum(
        query_embeddings * candidate_embeddings,
        axis=1,
    )

    confusion = {
        actual: {predicted: 0 for predicted in ACTIONS}
        for actual in ACTIONS
    }

    correct = 0
    results = []

    for index, row in enumerate(rows):
        expected = row["expected_action"].strip().lower()

        if expected not in ACTIONS:
            print(
                f"ERROR: Invalid expected_action on CSV row "
                f"{index + 2}: {expected}"
            )
            return

        score = float(scores[index])
        predicted = predict_action(row, score)

        confusion[expected][predicted] += 1
        correct += predicted == expected

        results.append({
            "row": index + 2,
            "title": row["query_title"],
            "similarity": score,
            "expected": expected,
            "predicted": predicted,
        })

    total = len(rows)
    accuracy = correct / total

    print("\n========== DUPLICATE DETECTION EVALUATION ==========")
    print(f"Total test cases : {total}")
    print(f"Correct          : {correct}")
    print(f"Incorrect        : {total - correct}")
    print(f"Accuracy         : {accuracy:.4f} ({accuracy:.2%})")

    print("\n---------- ACTION CLASSIFICATION REPORT ----------")
    print(
        f"{'Action':<15}"
        f"{'Precision':>12}"
        f"{'Recall':>12}"
        f"{'F1-score':>12}"
        f"{'Support':>10}"
    )

    f1_scores = []

    for action in ACTIONS:
        true_positive = confusion[action][action]

        predicted_count = sum(
            confusion[actual][action]
            for actual in ACTIONS
        )

        actual_count = sum(confusion[action].values())

        precision = (
            true_positive / predicted_count
            if predicted_count else 0.0
        )

        recall = (
            true_positive / actual_count
            if actual_count else 0.0
        )

        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall else 0.0
        )

        f1_scores.append(f1)

        print(
            f"{action:<15}"
            f"{precision:>12.3f}"
            f"{recall:>12.3f}"
            f"{f1:>12.3f}"
            f"{actual_count:>10}"
        )

    print(f"\nMacro F1-score   : {sum(f1_scores) / len(f1_scores):.4f}")

    print("\n---------- CONFUSION MATRIX ----------")
    print("Rows = Actual, Columns = Predicted")

    print(f"{'Actual':<15}", end="")
    for action in ACTIONS:
        print(f"{action:>15}", end="")
    print()

    for actual in ACTIONS:
        print(f"{actual:<15}", end="")
        for predicted in ACTIONS:
            print(f"{confusion[actual][predicted]:>15}", end="")
        print()

    print("\n---------- INCORRECT PREDICTIONS ----------")

    failures = [
        result for result in results
        if result["expected"] != result["predicted"]
    ]

    if not failures:
        print("No incorrect predictions.")
    else:
        for result in failures:
            print(
                f"CSV row {result['row']}: {result['title']}\n"
                f"  Similarity : {result['similarity']:.4f}\n"
                f"  Expected   : {result['expected']}\n"
                f"  Predicted  : {result['predicted']}\n"
            )

    print("\n---------- SIMILARITY THRESHOLDS ----------")
    print(f"Auto-link threshold : {AUTO_LINK_THRESHOLD}")
    print(f"Review threshold    : {REVIEW_THRESHOLD}")

    print("\n====================================================")


if __name__ == "__main__":
    main()
