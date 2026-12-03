"""
Сравнение двух реальных предложений (правила со скриншотов пользователя + help center фирм, 2026-12-03):
  BF   = BrightFunded 2-Step Bright $100K, €477 разово
  FTMO = FTMO Futures Growth $100K, $169 / месяц
Одна и та же модель трейдера и одни и те же пути BTC; сетка агрессивности (risk_frac) × edge.
"""
import json
import sys

import numpy as np

from engine import load_days, make_paths, simulate

N = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
EURUSD = 1.16          # допущение для пересчёта €477 в $; меняется в xlsx
ACC = 100_000

FIRMS = {
    "BF": dict(
        title="BrightFunded 2-Step Bright $100K",
        price=477 * EURUSD, billing="once", split=0.80,
        phases=[
            dict(target=0.08, dl=0.04, dl_base="max", ml=0.08, ml_type="static", min_profit_days=3, profit_day_thr=0.005),
            dict(target=0.05, dl=0.04, dl_base="max", ml=0.08, ml_type="static", min_profit_days=3, profit_day_thr=0.005),
        ],
        funded=dict(dl=0.04, dl_base="max", ml=0.08, ml_type="static", payout_mode="cycle", payout_cycle=14,
                    payout_frac=1.0, payout_safety=0.0),
    ),
    "FTMO": dict(
        title="FTMO Futures Growth $100K",
        price=169, billing="monthly", split=0.90,
        phases=[
            dict(target=0.06, dl=None, ml=0.03, ml_type="trail_eod", ml_lock=True, consistency=0.40),
        ],
        funded=dict(dl=0.02, dl_base="balance", dl_soft=True, ml=0.03, ml_type="trail_eod", ml_lock=True,
                    payout_mode="qualifying", payout_qual_days=4, payout_qual_thr=0.003,
                    payout_frac=0.5, payout_cap=0.03, payout_safety=0.0),
    ),
}
RISK = [0.10, 0.15, 0.25, 0.35, 0.50, 0.75, 1.00]
EDGES = [0.0, 0.1]

data = load_days("data/btcusdt_1h.csv")
paths = make_paths(len(data["sigma"]), N, 365)
rows = []
for fk, f in FIRMS.items():
    for edge in EDGES:
        for rf in RISK:
            trader = dict(risk_frac=rf, edge=edge)
            passed = np.ones(N, bool)
            days = np.zeros(N, np.int32)
            for i, ph in enumerate(f["phases"]):
                r = simulate({**trader, **ph}, data, paths, row_shift=(N // 2) * i)
                days = days + np.where(passed, r["days"], 0)
                passed &= r["passed"]
            months = np.ceil(days / 30.0)
            fr = simulate({**trader, **f["funded"]}, data, paths, mode="funded")
            fpd = fr["first_pay_day"]
            p = passed.mean()
            row = dict(
                firm=fk, title=f["title"], edge=edge, risk_frac=rf,
                p_pass=float(p),
                mean_days_attempt=float(days.mean()),
                median_days_pass=float(np.median(days[passed])) if passed.any() else None,
                exp_days_to_funded=float(days.mean() / p) if p > 0 else None,
                mean_months_attempt=float(months.mean()),
                funded_E_withdrawn=float(fr["withdrawn"].mean()),
                funded_p_any_payout=float((fr["n_pay"] > 0).mean()),
                funded_E_n_payouts=float(fr["n_pay"].mean()),
                funded_E_first_payout_day=float(fpd[fpd > 0].mean()) if (fpd > 0).any() else None,
                funded_E_days_alive=float(fr["days"].mean()),
            )
            rows.append(row)
            cost = f["price"] * (row["mean_months_attempt"] if f["billing"] == "monthly" else 1)
            pay = row["funded_E_withdrawn"] * ACC * f["split"]
            ev = p * pay - cost
            print(f"{fk:4} edge={edge} rf={rf:.2f} p={p:.3f} Tf={row['exp_days_to_funded']:.0f} "
                  f"cost={cost:.0f} pay|f={pay:.0f} npay={row['funded_E_n_payouts']:.2f} EV={ev:.0f} ROI={ev/cost:.0%}",
                  flush=True)

json.dump(dict(firms={k: {kk: vv for kk, vv in v.items() if kk in ("title", "price", "billing", "split")}
                      for k, v in FIRMS.items()}, eurusd=EURUSD, acc=ACC, n_paths=N, rows=rows),
          open("compare_results.json", "w"), ensure_ascii=False, indent=1)
print("done")
