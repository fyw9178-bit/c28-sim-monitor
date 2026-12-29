import json
import os
import random
import statistics
from datetime import datetime, timezone

DATA_FILE = "data.json"
PAYOUT = 1.95
KEEP_LAST = 5000


def draw_one():
    return random.randint(0, 9) + random.randint(0, 9) + random.randint(0, 9)


def load_data():
    if not os.path.exists(DATA_FILE):
        return []
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_data(records):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)


def theory_counts():
    counts = [0] * 28
    for a in range(10):
        for b in range(10):
            for c in range(10):
                counts[a + b + c] += 1
    return counts


def simulate_group(paths=200, rounds=1000, initial=1000.0, stake=1.0, payout=PAYOUT):
    finals = []
    mdds = []
    bankrupt_count = 0
    profitable_count = 0
    total_wins = 0
    total_played = 0

    for _ in range(paths):
        equity = initial
        peak = initial
        max_dd = 0.0
        bankrupt = False

        for _ in range(rounds):
            if equity < stake:
                bankrupt = True
                break

            s = draw_one()
            if s >= 14:
                equity += stake * (payout - 1)
                total_wins += 1
            else:
                equity -= stake
            total_played += 1

            if equity > peak:
                peak = equity
            if peak > 0:
                dd = (peak - equity) / peak
                if dd > max_dd:
                    max_dd = dd
            if equity <= 0:
                bankrupt = True
                break

        finals.append(equity)
        mdds.append(max_dd)
        if bankrupt:
            bankrupt_count += 1
        if equity > initial:
            profitable_count += 1

    return {
        "avg_final": sum(finals) / paths,
        "median_final": statistics.median(finals),
        "profitable_rate": profitable_count / paths,
        "bankrupt_rate": bankrupt_count / paths,
        "avg_mdd": sum(mdds) / paths,
        "worst_mdd": max(mdds),
        "avg_win_rate": total_wins / total_played if total_played else 0,
    }


def main():
    records = load_data()
    now = datetime.now(timezone.utc).isoformat()

    for _ in range(50):
        records.append({"time": now, "sum": draw_one()})

    records = records[-KEEP_LAST:]
    save_data(records)

    tc = theory_counts()
    big_theory = sum(tc[14:28])
    small_theory = sum(tc[0:14])
    p_win = big_theory / 1000
    ev = p_win * (PAYOUT - 1) + (1 - p_win) * (-1)
    breakeven = 1 / PAYOUT

    print("=== 合并版模拟与统计报告 ===")
    print(f"更新时间(UTC): {now}")
    print(f"总记录数: {len(records)}")
    print(f"最新和值: {records[-1]['sum']}")
    print(f"理论大(14~27): {big_theory}/1000 = {big_theory / 1000:.2%}")
    print(f"理论小(0~13): {small_theory}/1000 = {small_theory / 1000:.2%}")
    print(f"赔率 {PAYOUT} 保本胜率: {breakeven:.2%}")
    print(f"单注理论期望: {ev:+.4f}")

    low = simulate_group(200, 1000, 1000.0, 1.0)
    high = simulate_group(200, 1000, 100.0, 10.0)

    for title, res in [("低风险(1000本金/每注1)", low), ("高风险(100本金/每注10)", high)]:
        print(f"\n=== 蒙特卡洛: {title} ===")
        print(f"平均最终资金: {res['avg_final']:.2f}")
        print(f"最终资金中位数: {res['median_final']:.2f}")
        print(f"赚钱路径占比: {res['profitable_rate']:.2%}")
        print(f"破产路径占比: {res['bankrupt_rate']:.2%}")
        print(f"平均最大回撤: {res['avg_mdd']:.2%}")
        print(f"最差最大回撤: {res['worst_mdd']:.2%}")
        print(f"平均胜率: {res['avg_win_rate']:.2%}")


if __name__ == "__main__":
    main()
