
import csv
import sys
from pathlib import Path
from collections import Counter

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_PATH = PROJECT_ROOT / "backend"
DATASET_PATH = PROJECT_ROOT / "ml" / "priority_test_cases.csv"

sys.path.insert(0, str(BACKEND_PATH))

from app.services.priority_prediction import predict_incident_priority


PRIORITIES = ["critical", "high", "medium", "low"]


def calculate_metrics(actual, predicted):
    total = len(actual)
    correct = sum(a == p for a, p in zip(actual, predicted))
    accuracy = correct / total if total else 0

    results = {}

    for label in PRIORITIES:
        tp = sum(a == label and p == label for a, p in zip(actual, predicted))
        fp = sum(a != label and p == label for a, p in zip(actual, predicted))
        fn = sum(a == label and p != label for a, p in zip(actual, predicted))

        precision = tp / (tp + fp) if tp + fp else 0
        recall = tp / (tp + fn) if tp + fn else 0

        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall
            else 0
        )

        results[label] = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "support": sum(a == label for a in actual),
        }

    macro_f1 = sum(results[label]["f1"] for label in PRIORITIES) / len(PRIORITIES)

    return accuracy, macro_f1, results


def main():
    if not DATASET_PATH.exists():
        print(f"Dataset not found: {DATASET_PATH}")
        return

    actual = []
    predicted = []
    failures = []

    with DATASET_PATH.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        required_columns = {
            "title", "description", "category", "expected_priority"
        }

        if not required_columns.issubset(reader.fieldnames or []):
            print("Dataset is missing required columns.")
            return

        for row_number, row in enumerate(reader, start=2):
            expected = row["expected_priority"].strip().lower()

            if expected not in PRIORITIES:
                print(f"Invalid expected priority on CSV row {row_number}")
                return

            result = predict_incident_priority(
                title=row["title"],
                description=row["description"],
                category=row["category"],
            )

            actual.append(expected)
            predicted.append(result["predicted_priority"])

            if expected != result["predicted_priority"]:
                failures.append({
                    "row": row_number,
                    "title": row["title"],
                    "expected": expected,
                    "predicted": result["predicted_priority"],
                    "reason": result["reason"],
                })

    accuracy, macro_f1, metrics = calculate_metrics(actual, predicted)

    print("\n========== PRIORITY PREDICTION EVALUATION ==========")
    print(f"Total test cases : {len(actual)}")
    print(f"Correct          : {len(actual) - len(failures)}")
    print(f"Incorrect        : {len(failures)}")
    print(f"Accuracy         : {accuracy:.4f} ({accuracy * 100:.2f}%)")
    print(f"Macro F1-score   : {macro_f1:.4f}")

    print("\n---------- CLASSIFICATION REPORT ----------")
    print(f"{'Priority':<12}{'Precision':>12}{'Recall':>12}{'F1-score':>12}{'Support':>10}")

    for label in PRIORITIES:
        metric = metrics[label]
        print(
            f"{label:<12}"
            f"{metric['precision']:>12.3f}"
            f"{metric['recall']:>12.3f}"
            f"{metric['f1']:>12.3f}"
            f"{metric['support']:>10}"
        )

    print("\n---------- CONFUSION MATRIX ----------")
    print("Rows = Actual, Columns = Predicted")
    print(f"{'Actual':<12}" + "".join(f"{p:>12}" for p in PRIORITIES))

    for label in PRIORITIES:
        counts = [
            sum(
                a == label and p == predicted_label
                for a, p in zip(actual, predicted)
            )
            for predicted_label in PRIORITIES
        ]

        print(f"{label:<12}" + "".join(f"{count:>12}" for count in counts))

    print("\n---------- INCORRECT PREDICTIONS ----------")

    if not failures:
        print("No incorrect predictions.")
    else:
        for item in failures:
            print(f"\nCSV row: {item['row']}")
            print(f"Title: {item['title']}")
            print(f"Expected: {item['expected']}")
            print(f"Predicted: {item['predicted']}")
            print(f"Reason: {item['reason']}")

    print("\n====================================================")


if __name__ == "__main__":
    main()
