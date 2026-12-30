import json
import os
import re
import time
import requests
from datetime import datetime, timezone

API_URL = os.environ.get("API_URL", "https://example.com/public/latest.json")
DATA_FILE = "data_live.json"
MAX_RECORDS = 5000
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; C28StatsBot/1.0)"}


def fetch_json(url, retries=3):
    last_err = None
    for i in range(retries):
        try:
            r = requests.get(url, headers=HEADERS, timeout=15)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            last_err = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"请求 API 失败: {last_err}")


def pick_first(d, keys):
    for k in keys:
        if k in d and d[k] not in (None, ""):
            return d[k]
    return None


def parse_numbers_sum(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        v = int(value)
        return v if 0 <= v <= 27 else None
    if isinstance(value, list):
        nums = []
        for x in value:
            try:
                nums.append(int(x))
            except Exception:
                pass
        if len(nums) == 3 and all(0 <= x <= 9 for x in nums):
            return sum(nums)
        if len(nums) == 1 and 0 <= nums[0] <= 27:
            return nums[0]
        return None
    if isinstance(value, str):
        s = value.strip()
        # 直接和值字符串
        if s.isdigit():
            v = int(s)
            if 0 <= v <= 27:
                return v
        # 形如 "3+8+2" / "3,8,2" / "3 8 2"
        parts = [p for p in re.split(r"[+\-,\s|/]+", s) if p != ""]
        if len(parts) == 3:
            try:
                nums = [int(p) for p in parts]
                if all(0 <= x <= 9 for x in nums):
                    return sum(nums)
            except Exception:
                return None
    return None


def parse_item(item):
    if not isinstance(item, dict):
        return None

    issue = pick_first(item, ["issue", "expect", "period", "qihao", "id", "no", "number"])
    sum_val = pick_first(item, ["sum", "he", "total", "hezhi", "value"])

    if sum_val is None:
        code_val = pick_first(item, ["nums", "numbers", "code", "openCode", "open_code", "result"])
        sum_val = parse_numbers_sum(code_val)
    else:
        sum_val = parse_numbers_sum(sum_val)

    if sum_val is None or not (0 <= int(sum_val) <= 27):
        return None

    ts = pick_first(item, ["time", "openTime", "opentime", "timestamp", "created_at"])
    if ts is None:
        ts = datetime.now(timezone.utc).isoformat()

    return {
        "issue": str(issue) if issue is not None else "",
        "sum": int(sum_val),
        "time": str(ts),
        "source": "api"
    }


def extract_records(payload):
    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict):
        items = None
        for k in ["data", "result", "list", "items", "records", "rows"]:
            if isinstance(payload.get(k), list):
                items = payload[k]
                break
            if isinstance(payload.get(k), dict):
                nested = payload[k]
                for k2 in ["list", "items", "records", "rows", "data"]:
                    if isinstance(nested.get(k2), list):
                        items = nested[k2]
                        break
            if items is not None:
                break
        if items is None:
            items = [payload]
    else:
        return []

    out = []
    for it in items:
        rec = parse_item(it)
        if rec:
            out.append(rec)
    return out


def load_old():
    if not os.path.exists(DATA_FILE):
        return []
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            arr = json.load(f)
        return arr if isinstance(arr, list) else []
    except Exception:
        return []


def save_data(records):
    records.sort(key=lambda r: (str(r.get("issue", "")), str(r.get("time", ""))))
    records = records[-MAX_RECORDS:]
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)


def main():
    payload = fetch_json(API_URL)
    new_records = extract_records(payload)
    if not new_records:
        print("API 返回中没有识别到有效记录，保持原数据不变。")
        print(json.dumps(payload, ensure_ascii=False)[:500])
        return

    old = load_old()
    merged = {}
    for r in old + new_records:
        if not isinstance(r, dict):
            continue
        if "sum" not in r:
            continue
        key = str(r.get("issue") or f"{r.get('time')}_{r.get('sum')}")
        merged[key] = r

    records = list(merged.values())
    save_data(records)

    print(f"识别新增/更新 {len(new_records)} 条，总记录 {len(records)} 条")
    print("最新记录:", records[-1] if records else None)


if __name__ == "__main__":
    main()
