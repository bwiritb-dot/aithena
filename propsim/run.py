"""Прогон всех вариантов правил по сценариям трейдера -> results.json"""
import json
import sys
import time

import numpy as np

from engine import load_days, make_paths, simulate, summarize_challenge, summarize_funded
from variants import VARIANTS, FUNDED_KEYS

N = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
SCENARIOS = {
    "A": dict(label="Агрессивный, edge 0: 1σ дня = 50% бюджета риска", risk_frac=0.5, edge=0.0),
    "B": dict(label="Консервативный, edge 0: 2σ дня = 50% бюджета риска", risk_frac=0.25, edge=0.0),
    "C": dict(label="Консервативный + edge (daily Sharpe 0.1 ≈ 1.9 годовых)", risk_frac=0.25, edge=0.1),
}

data = load_days("data/btcusdt_1h.csv")
paths = make_paths(len(data["sigma"]), N, 365)
out = dict(meta=dict(n_paths=N, days=len(data["sigma"]), first=str(data["dates"][0].date()),
                     last=str(data["dates"][-1].date()), median_sigma=float(np.median(data["sigma"]))),
           scenarios={})

for sk, sc in SCENARIOS.items():
    trader = dict(risk_frac=sc["risk_frac"], edge=sc["edge"])
    rows = []
    for vid, grp, name, ch, fo, ph2 in VARIANTS:
        t = time.time()
        cfg = {**trader, **ch}
        r1 = simulate(cfg, data, paths)
        if ph2 is not None:
            r2 = simulate(cfg, data, paths, target=ph2, row_shift=N // 2)
            passed = r1["passed"] & r2["passed"]
            days = r1["days"] + np.where(r1["passed"], r2["days"], 0)
        else:
            passed, days = r1["passed"], r1["days"]
        s = summarize_challenge(passed, days)
        fcfg = {**trader, **{k: v for k, v in ch.items() if k in FUNDED_KEYS}, **fo}
        s.update(summarize_funded(simulate(fcfg, data, paths, mode="funded")))
        s.update(id=vid, group=grp, name=name, ml=cfg.get("ml", 0.10), target=cfg.get("target", 0.10),
                 phase2=ph2)
        rows.append(s)
        print(sk, vid, f"p={s['p_pass']:.3f} T={s['exp_days_to_funded']:.1f} W={s['funded_E_withdrawn']:.4f}",
              f"{time.time()-t:.1f}s", flush=True)
    out["scenarios"][sk] = dict(**sc, rows=rows)

with open("results.json", "w") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print("done")
