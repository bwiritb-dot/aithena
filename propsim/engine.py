"""
Prop-challenge Monte Carlo engine.

Модель трейдера (одна и та же для всех вариантов правил, чтобы изолировать эффект правила):
  * Цена: block-bootstrap реальных дней BTCUSDT (24 часовых свечи, H/L внутри часа), блоки по 10 дней.
  * Направление: случайное (+1/-1) на каждую новую позицию -> нулевой edge (если edge=0).
  * Размер: 1 sigma дневного движения BTC (trailing 30d realized vol) = risk_frac * budget,
    budget = min(daily loss limit, max loss / 2). risk_frac = 0.5 ("используем половину просадки").
  * Позиция открывается в начале дня, держится через ночь с вероятностью p_hold (по умолчанию 0.5).
  * Take-profit на уровне цели челленджа. Своего стопа у трейдера нет (только правила фирмы).
Все величины в долях стартового баланса (E0 = 1.0).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

E0 = 1.0
BIG = 99  # "событие не произошло" для индекса часа


# --------------------------------------------------------------------------- data
def load_days(csv_path: str, vol_window: int = 30):
    df = pd.read_csv(csv_path)
    df["ts"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
    df = df.drop_duplicates("ts").set_index("ts").sort_index()
    full = pd.date_range(df.index[0].floor("D"), df.index[-1].floor("D") + pd.Timedelta(hours=23), freq="h", tz="UTC")
    df = df.reindex(full)
    df["prev_close"] = df["close"].shift(1)
    df["c"] = df["close"] / df["prev_close"]
    df["h"] = df["high"] / df["prev_close"]
    df["l"] = df["low"] / df["prev_close"]
    nd = len(df) // 24
    c = df["c"].to_numpy()[: nd * 24].reshape(nd, 24)
    h = df["h"].to_numpy()[: nd * 24].reshape(nd, 24)
    l = df["l"].to_numpy()[: nd * 24].reshape(nd, 24)
    days = df.index[: nd * 24 : 24]
    daily_lr = np.log(c).sum(axis=1)            # NaN, если в дне есть дыра
    sig = pd.Series(daily_lr).rolling(vol_window, min_periods=vol_window - 5).std().shift(1).to_numpy()
    keep = ~np.isnan(sig) & ~np.isnan(daily_lr)
    days = days[keep]
    return dict(
        c=c[keep], h=np.maximum(h[keep], c[keep]), l=np.minimum(l[keep], c[keep]),
        sigma=sig[keep], weekday=np.array([d.weekday() for d in days]),
        dates=days, daily_lr=daily_lr[keep],
    )


def make_paths(n_days_data: int, n_paths: int, max_days: int, block: int = 10, seed: int = 7):
    """Common random numbers: одни и те же пути/направления для всех вариантов."""
    rng = np.random.default_rng(seed)
    n_blocks = int(np.ceil(max_days / block))
    starts = rng.integers(0, n_days_data - block, size=(n_paths, n_blocks))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(n_paths, -1)[:, :max_days]
    dir_rand = np.where(rng.random((n_paths, max_days)) < 0.5, -1.0, 1.0)
    hold_rand = rng.random((n_paths, max_days))
    return dict(idx=idx, dir=dir_rand, hold=hold_rand)


# --------------------------------------------------------------------------- config
BASE = dict(
    # цель / оценка
    target=0.10, min_days=0, time_limit=None, consistency=None,
    min_profit_days=0, profit_day_thr=0.005,
    # daily loss
    dl=0.05,              # None = нет дневного лимита
    dl_base="balance",    # balance | equity | max | realized
    dl_ref="initial",     # initial: лимит = dl * E0 ; current: dl * база на начало дня
    dl_soft=False,        # True: позиции закрываются, счёт живёт
    # max loss
    ml=0.10, ml_type="static",   # static | trail_intraday | trail_eod
    ml_lock=False,               # trailing floor останавливается на E0
    # риск-ограничения
    sl=None,              # обязательный SL: макс. убыток на позицию (доля E0)
    profit_cap=None,      # дневной лимит прибыли (доля E0)
    overnight_ban=False, weekend_ban=False, lev_cap=None,
    # трейдер
    risk_frac=0.5, p_hold=0.5, edge=0.0,
    cost=0.0008,          # round-trip издержки (комиссия+спред+slippage) в долях notional, списываются при входе
    # funded
    payout_cycle=14, payout_consistency=None, horizon=180,
    payout_mode="cycle",      # cycle: каждые payout_cycle дней | qualifying: после N дней с прибылью ≥ порога
    payout_qual_days=4, payout_qual_thr=0.003,
    payout_frac=1.0,          # какую долю доступной прибыли можно вывести за раз
    payout_cap=None,          # кэп на одну выплату (доля E0)
    payout_safety=None,       # сколько выше E0 должно остаться; None = 0 для static, ml для trailing
)


def _first(mask):
    """Индекс первого True по оси часов, BIG если нет."""
    any_ = mask.any(axis=1)
    return np.where(any_, mask.argmax(axis=1), BIG)


# --------------------------------------------------------------------------- engine
def simulate(cfg: dict, data: dict, paths: dict, mode: str = "challenge", target=None, row_shift: int = 0):
    cfg = {**BASE, **cfg}
    tgt = cfg["target"] if target is None else target
    idx_all, dir_all, hold_all = paths["idx"], paths["dir"], paths["hold"]
    if row_shift:
        idx_all, dir_all, hold_all = (np.roll(a, row_shift, axis=0) for a in (idx_all, dir_all, hold_all))
    N = idx_all.shape[0]
    max_days = cfg["horizon"] if mode == "funded" else idx_all.shape[1]
    C_all, H_all, L_all, SIG, WD = data["c"], data["h"], data["l"], data["sigma"], data["weekday"]

    dl, ml = cfg["dl"], cfg["ml"]
    budget = min(dl if dl is not None else np.inf, ml / 2)
    lock_lvl = E0 if cfg["ml_lock"] else np.inf
    hours = np.arange(1, 25)[None, :]

    status = np.zeros(N, np.int8)          # 0 active, 1 pass, 2 fail
    end_day = np.full(N, max_days, np.int32)
    cash = np.full(N, E0)
    pos = np.zeros(N, bool)
    dirn = np.zeros(N)
    notional = np.zeros(N)
    sig_e = np.zeros(N)
    R = np.ones(N)
    held = np.zeros(N)
    floor = np.full(N, E0 - ml)
    best_day = np.zeros(N)
    trading_days = np.zeros(N, np.int32)
    profit_days = np.zeros(N, np.int32)
    # funded
    withdrawn = np.zeros(N)
    n_pay = np.zeros(N, np.int32)
    first_pay_day = np.full(N, -1, np.int32)
    cyc_best = np.zeros(N)
    cyc_start = np.full(N, E0)
    qual = np.zeros(N, np.int32)

    def open_pnl():
        return np.where(pos, dirn * notional * (R - 1) + notional * sig_e * cfg["edge"] * held / 24, 0.0)

    for k in range(max_days):
        act = status == 0
        if not act.any():
            break
        d = idx_all[:, k]
        wd = WD[d]
        nxt_wd = WD[idx_all[:, min(k + 1, idx_all.shape[1] - 1)]]
        trade_ok = act & ~(cfg["weekend_ban"] & (wd >= 5))

        eq_sod = cash + open_pnl()
        bal_sod = cash.copy()
        if dl is None:
            dl_level = np.full(N, -np.inf)
        else:
            base = {"balance": bal_sod, "realized": bal_sod, "equity": eq_sod,
                    "max": np.maximum(bal_sod, eq_sod)}[cfg["dl_base"]]
            amt = dl * (E0 if cfg["dl_ref"] == "initial" else base)
            dl_level = base - amt

        # --- требуемая прибыль (consistency поднимает планку)
        req = np.full(N, tgt)
        if mode == "challenge" and cfg["consistency"]:
            req = np.maximum(req, best_day / cfg["consistency"])
        tp_active = (profit_days >= cfg["min_profit_days"]) if mode == "challenge" else np.zeros(N, bool)
        tp_level = np.where(tp_active, E0 + req, np.inf)

        # --- открыть новые позиции
        new = trade_ok & ~pos
        s = SIG[d]
        nn = cfg["risk_frac"] * budget * E0 / s
        if cfg["lev_cap"]:
            nn = np.minimum(nn, cfg["lev_cap"] * cash)
        notional = np.where(new, nn, notional)
        sig_e = np.where(new, s, sig_e)
        dirn = np.where(new, dir_all[:, k], dirn)
        R = np.where(new, 1.0, R)
        held = np.where(new, 0.0, held)
        cash = np.where(new, cash - notional * cfg["cost"], cash)
        entry_cash = cash.copy()
        pos = pos | new
        had_pos = pos & act

        # --- внутридневной путь
        C, H, L = C_all[d], H_all[d], L_all[d]
        Rc = R[:, None] * np.cumprod(C, axis=1)
        Rp = np.concatenate([R[:, None], Rc[:, :-1]], axis=1)
        Rh, Rl = Rp * H, Rp * L
        sg = dirn[:, None]
        drift = (notional * sig_e * cfg["edge"] / 24)[:, None] * (held[:, None] + hours)
        nt = notional[:, None]
        pnl_c = sg * nt * (Rc - 1) + drift
        pnl_f = sg * nt * (np.where(sg > 0, Rh, Rl) - 1) + drift
        pnl_a = sg * nt * (np.where(sg > 0, Rl, Rh) - 1) + drift
        pm = had_pos[:, None]
        cash_c = cash[:, None]
        eq_c = np.where(pm, cash_c + pnl_c, cash_c)
        eq_f = np.where(pm, cash_c + pnl_f, cash_c)
        eq_a = np.where(pm, cash_c + pnl_a, cash_c)

        # floor по часам
        if cfg["ml_type"] == "trail_intraday":
            M = np.maximum.accumulate(eq_f, axis=1)
            Mprev = np.maximum(np.concatenate([eq_sod[:, None], M[:, :-1]], axis=1), eq_sod[:, None])
            floor_h = np.maximum(floor[:, None], np.minimum(Mprev - ml, lock_lvl))
        else:
            floor_h = np.repeat(floor[:, None], 24, axis=1)

        hard_dl = (dl is not None) and (not cfg["dl_soft"]) and cfg["dl_base"] != "realized"
        fail_lvl = np.maximum(floor_h, dl_level[:, None]) if hard_dl else floor_h
        h_fail = _first(eq_a <= fail_lvl)

        close_lvl_adv = np.full((N, 24), -np.inf)
        if dl is not None and cfg["dl_soft"]:
            close_lvl_adv = np.maximum(close_lvl_adv, dl_level[:, None])
        if cfg["sl"] is not None:
            close_lvl_adv = np.maximum(close_lvl_adv, (entry_cash - cfg["sl"])[:, None])
        h_adv = _first(pm & (eq_a <= close_lvl_adv))

        fav_lvl = np.repeat(tp_level[:, None], 24, axis=1)
        if cfg["profit_cap"] is not None:
            fav_lvl = np.minimum(fav_lvl, (eq_sod + cfg["profit_cap"])[:, None])
        h_fav = _first(pm & (eq_f >= fav_lvl))

        # приоритет в одном часе: adverse раньше favorable (консервативно);
        # среди adverse — выше стоящий уровень срабатывает первым
        rows = np.arange(N)
        hf_c = np.minimum(h_fail, 23)
        fail_tie_lvl = fail_lvl[rows, hf_c]
        adv_tie_lvl = close_lvl_adv[rows, np.minimum(h_adv, 23)]
        fail_first = (h_fail < BIG) & ((h_fail < h_adv) | ((h_fail == h_adv) & (fail_tie_lvl >= adv_tie_lvl))) & (h_fail <= h_fav)
        adv_first = ~fail_first & (h_adv < BIG) & (h_adv <= h_fav)
        fav_first = ~fail_first & ~adv_first & (h_fav < BIG)
        fail_first &= act
        adv_first &= act & had_pos
        fav_first &= act & had_pos

        h_evt = np.where(fail_first, h_fail, np.where(adv_first, h_adv, np.where(fav_first, h_fav, 23)))
        # итоговый floor для trailing intraday (до часа события)
        if cfg["ml_type"] == "trail_intraday":
            Mevt = M[rows, h_evt]
            floor = np.where(act, np.maximum(floor, np.minimum(Mevt - ml, lock_lvl)), floor)

        status = np.where(fail_first, 2, status)
        end_day = np.where(fail_first, k + 1, end_day)

        cl_adv = adv_first
        cash = np.where(cl_adv, close_lvl_adv[rows, np.minimum(h_adv, 23)], cash)
        cash = np.where(fav_first, fav_lvl[rows, np.minimum(h_fav, 23)], cash)
        closed_intraday = cl_adv | fav_first
        pos = np.where(closed_intraday | fail_first, False, pos)

        # без события: конец дня
        cont = act & ~fail_first & ~closed_intraday & had_pos
        R = np.where(cont, Rc[:, 23], R)
        held = np.where(cont, held + 24, held)
        eod_eq_open = eq_c[:, 23]
        payout_day = (mode == "funded") and cfg["payout_mode"] == "cycle" and ((k + 1) % cfg["payout_cycle"] == 0)
        close_eod = cont & (cfg["overnight_ban"] | (hold_all[:, k] > cfg["p_hold"]) | payout_day
                            | (cfg["weekend_ban"] & (nxt_wd >= 5)))
        cash = np.where(close_eod, eod_eq_open, cash)
        pos = np.where(close_eod, False, pos)

        live = act & ~fail_first
        eq_end = np.where(pos, cash + open_pnl(), cash)

        # realized-only daily loss: проверка по закрытиям
        if dl is not None and cfg["dl_base"] == "realized" and not cfg["dl_soft"]:
            bad = live & (closed_intraday | close_eod) & (cash < dl_level)
            status = np.where(bad, 2, status); end_day = np.where(bad, k + 1, end_day)
            live &= ~bad
        # trailing EOD
        if cfg["ml_type"] == "trail_eod":
            floor = np.where(live, np.maximum(floor, np.minimum(eq_end - ml, lock_lvl)), floor)
        bad = live & (eq_end < floor - 1e-12)
        status = np.where(bad, 2, status); end_day = np.where(bad, k + 1, end_day)
        live &= ~bad

        day_pnl = eq_end - eq_sod
        best_day = np.where(live, np.maximum(best_day, day_pnl), best_day)
        trading_days += (live & had_pos)
        profit_days += (live & (day_pnl >= cfg["profit_day_thr"]))

        if mode == "challenge":
            req2 = np.full(N, tgt)
            if cfg["consistency"]:
                req2 = np.maximum(req2, best_day / cfg["consistency"])
            ok = live & ~pos & (cash - E0 >= req2 - 1e-9) & (profit_days >= cfg["min_profit_days"])
            pday = np.maximum(k + 1, cfg["min_days"])
            if cfg["time_limit"]:
                late = ok & (pday > cfg["time_limit"])
                status = np.where(late, 2, status); end_day = np.where(late, cfg["time_limit"], end_day)
                ok &= ~late
            status = np.where(ok, 1, status)
            end_day = np.where(ok, pday, end_day)
            if cfg["time_limit"]:
                tl = (status == 0) & (k + 1 >= cfg["time_limit"])
                status = np.where(tl, 2, status); end_day = np.where(tl, k + 1, end_day)
        else:
            cyc_best = np.where(live, np.maximum(cyc_best, day_pnl), cyc_best)
            qual += live & (day_pnl >= cfg["payout_qual_thr"])
            if cfg["payout_mode"] == "cycle":
                elig = np.full(N, payout_day)
            else:
                elig = qual >= cfg["payout_qual_days"]
            if elig.any():
                if cfg["payout_safety"] is None:
                    safety = E0 + (ml if cfg["ml_type"] != "static" else 0.0)
                else:
                    safety = E0 + cfg["payout_safety"]
                W = np.where(elig & live & ~pos, np.maximum(0.0, cash - safety), 0.0) * cfg["payout_frac"]
                if cfg["payout_cap"] is not None:
                    W = np.minimum(W, cfg["payout_cap"])
                if cfg["payout_consistency"]:
                    cyc_profit = cash - cyc_start
                    W = np.where(cyc_best <= cfg["payout_consistency"] * np.maximum(cyc_profit, 1e-12), W, 0.0)
                paid = W > 0
                first_pay_day = np.where(paid & (first_pay_day < 0), k + 1, first_pay_day)
                withdrawn += W
                n_pay += paid
                cash = cash - W
                reset = paid if cfg["payout_mode"] == "qualifying" else elig
                cyc_best = np.where(reset, 0.0, cyc_best)
                cyc_start = np.where(reset, cash, cyc_start)
                qual = np.where(reset, 0, qual)

    if mode == "challenge":
        unresolved = status == 0
        status = np.where(unresolved, 2, status)
        return dict(passed=status == 1, days=end_day)
    return dict(withdrawn=withdrawn, n_pay=n_pay, first_pay_day=first_pay_day,
                survived=status == 0, days=end_day)


# --------------------------------------------------------------------------- summaries
BUCKETS = [(1, 5), (6, 10), (11, 15), (16, 20), (21, 30), (31, 45), (46, 60), (61, 90), (91, 120), (121, 10_000)]


def summarize_challenge(passed, days):
    p = passed.mean()
    t_all = days.mean()
    out = dict(
        p_pass=float(p),
        mean_days_attempt=float(t_all),
        mean_days_pass=float(days[passed].mean()) if passed.any() else np.nan,
        median_days_pass=float(np.median(days[passed])) if passed.any() else np.nan,
        p90_days_pass=float(np.quantile(days[passed], 0.9)) if passed.any() else np.nan,
        mean_days_fail=float(days[~passed].mean()) if (~passed).any() else np.nan,
        exp_days_to_funded=float(t_all / p) if p > 0 else np.inf,   # Wald: E[T]/p с перезапусками
        exp_attempts=float(1 / p) if p > 0 else np.inf,
    )
    for lo, hi in BUCKETS:
        m = (days >= lo) & (days <= hi)
        lab = f"{lo}-{hi}" if hi < 10_000 else f"{lo}+"
        out[f"pass_{lab}"] = float((m & passed).mean())
        out[f"fail_{lab}"] = float((m & ~passed).mean())
    return out


def summarize_funded(res):
    return dict(
        funded_E_withdrawn=float(res["withdrawn"].mean()),
        funded_p_any_payout=float((res["n_pay"] > 0).mean()),
        funded_E_n_payouts=float(res["n_pay"].mean()),
        funded_p_survive=float(res["survived"].mean()),
        funded_E_days_alive=float(res["days"].mean()),
    )
