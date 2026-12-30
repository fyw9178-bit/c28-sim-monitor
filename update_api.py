import json
import os
import re
import time
import requests
from datetime import datetime, timezone

URLS = ["https://28jg.net/", "http://28jg.net/"]
DATA_FILE = "data_live.json"
MAX_RECORDS = 5000

HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9",
}


def fetch_html():
    last = None
    for url in URLS:
        try:
            r = requests.get(url, headers=HEADERS, timeout=20)
            r.raise_for_status()
            r.encoding = r.apparent_encoding or "utf-8"
            print("抓取成功:", r.url, "状态:", r.status_code, "长度:", len(r.text))
            return r.text
        except Exception as e:
            last = e
            print("抓取失败:", url, e)
            time.sleep(1)
    raise RuntimeError(f"全部抓取失败: {last}")


def clean_text(s):
    s = re.sub(r"<script.*?</script>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<style.*?</style>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"&nbsp;|&#160;", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def parse_draws(html):
    text_all = clean_text(html)
    mnext = re.search(r"下一期[:：]?\s*(\d{5,9})", text_all)
    next_issue = int(mnext.group(1)) if mnext else None

    records = []

    def add(issue, s):
        try:
            issue_s = str(issue)
            if next_issue and int(issue_s) >= next_issue:
                return
            v = int(s)
            if 0 <= v <= 27:
                records.append({"issue": issue_s, "sum": v})
        except Exception:
            pass

    # 表格行解析
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, flags=re.S | re.I):
        t = clean_text(tr)
        if not t or re.search(r"下一期|倒计时|距开奖|投注|群聊|充值|提现", t):
            continue
        mi = re.search(r"\b(\d{5,10})\b", t)
        if not mi:
            continue
        issue = mi.group(1)

        mf = re.search(r"(\d)\s*\+\s*(\d)\s*\+\s*(\d)\s*=\s*(\d{1,2})", t)
        if mf:
            a, b, c, s = map(int, mf.groups())
            if a <= 9 and b <= 9 and c <= 9 and a + b + c == s:
                add(issue, s)
            continue

        tds = [clean_text(td) for td in re.findall(r"<td[^>]*>(.*?)</td>", tr, flags=re.S | re.I)]
        sums = []
        for td in tds:
            if re.fullmatch(r"\d{1,2}", td):
                v = int(td)
                if 0 <= v <= 27:
                    sums.append(v)
        if sums and not re.search(r"\d{1,2}\s*:\s*\d{1,2}", t):
            add(issue, sums[0])

    # 页面文本结果区解析
    for m in re.finditer(r"第\s*(\d{5,9})\s*期.{0,160}?(\d)\s*\+\s*(\d)\s*\+\s*(\d)\s*=\s*(\d{1,2})", text_all):
        issue = m.group(1)
        a, b, c, s = map(int, m.group(2, 3, 4, 5))
        if a <= 9 and b <= 9 and c <= 9 and a + b + c == s:
            add(issue, s)

    dedup = {}
    for r in records:
        dedup[r["issue"]] = r
    return list(dedup.values())


def main():
    html = fetch_html()
    new_records = parse_draws(html)

    if not new_records:
        print("未解析到开奖行，可能被反爬或页面是 JS 渲染。")
        print("页面片段:", clean_text(html)[:600])
        raise SystemExit(1)

    old = []
    if os.path.exists(DATA_FILE):
        try:
            old = json.load(open(DATA_FILE, "r", encoding="utf-8"))
            if not isinstance(old, list):
                old = []
        except Exception:
            old = []

    now = datetime.now(timezone.utc).isoformat()
    merged = {}

    for r in old:
        if isinstance(r, dict) and r.get("issue") is not None:
            try:
                v = int(r.get("sum"))
                if 0 <= v <= 27:
                    merged[str(r["issue"])] = {
                        "issue": str(r["issue"]),
                        "sum": v,
                        "time": r.get("time", now),
                    }
            except Exception:
                pass

    for r in new_records:
        issue = str(r["issue"])
        prev = merged.get(issue)
        merged[issue] = {
            "issue": issue,
            "sum": int(r["sum"]),
            "time": prev["time"] if prev and prev.get("time") else now,
        }

    def sort_key(x):
        try:
            return int(x["issue"])
        except Exception:
            return 0

    out = sorted(merged.values(), key=sort_key)[-MAX_RECORDS:]

    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print(f"解析到 {len(new_records)} 条，总 {len(out)} 条")
    print("最新:", out[-1] if out else None)


if __name__ == "__main__":
    main()
