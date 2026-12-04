
import csv
from pathlib import Path

path = Path(__file__).with_name("duplicate_test_cases.csv")

with path.open("r", encoding="utf-8-sig", newline="") as f:
    reader = csv.DictReader(f)
    fieldnames = reader.fieldnames
    rows = list(reader)

changes = {
    ("Garbage overflow", "auto_link"): "review",
    ("Water leakage", "review"): "auto_link",
    ("Network problem", "review"): "auto_link",
    ("Dirty corridor", "review"): "auto_link",
    ("Drainage smell", "review"): "auto_link",
    ("Damaged desk", "review"): "auto_link",
}

for row in rows:
    key = (row["query_title"], row["expected_action"])
    if key in changes:
        row["expected_action"] = changes[key]

with path.open("w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)

print("Updated evaluation labels:")
for row in rows:
    print(f"{row['query_title']:<25} {row['expected_action']}")
