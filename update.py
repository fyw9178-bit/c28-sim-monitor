import json
import os
import random
from datetime import datetime, timezone

DATA_FILE = "data.json"

def draw_one():
    return random.randint(0, 9) + random.randint(0, 9) + random.randint(0, 9)

def load_data():
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_data(records):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)

def main():
    records = load_data()
    now = datetime.now(timezone.utc).isoformat()

    for _ in range(50):
        records.append({
            "time": now,
            "sum": draw_one()
        })

    records = records[-5000:]
    save_data(records)

    counts = [0] * 28
    for r in records:
        counts[r["sum"]] += 1

    print(f"更新时间(UTC): {now}")
    print(f"总记录数: {len(records)}")
    print(f"最新和值: {records[-1]['sum']}")
    for s in range(28):
        print(f"{s:2d}: {counts[s]}")

if __name__ == "__main__":
    main()
