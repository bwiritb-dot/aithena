"""
Варианты правил: каждый = baseline + ОДНО изменение (кроме пакетов в конце).
challenge: overrides для фазы оценки; funded наследует только «механические» правила (DD, SL, сессии),
а правила оценки (target, min days, consistency, time limit) на funded не действуют.
"""

FUNDED_KEYS = {"dl", "dl_base", "dl_ref", "dl_soft", "ml", "ml_type", "ml_lock", "sl",
               "profit_cap", "overnight_ban", "weekend_ban", "lev_cap"}

# (id, группа, название, challenge overrides, funded-only overrides, phase2 target или None)
VARIANTS = [
    ("V00", "Baseline", "1-step: цель 10%, daily 5% от баланса на начало дня (с плавающим PnL), max loss 10% static", {}, {}, None),

    ("V01", "Daily loss: база", "Daily от equity на начало дня", dict(dl_base="equity"), {}, None),
    ("V02", "Daily loss: база", "Daily от max(balance, equity) на начало дня", dict(dl_base="max"), {}, None),
    ("V03", "Daily loss: база", "Daily только по закрытым сделкам (floating не считается)", dict(dl_base="realized"), {}, None),
    ("V04", "Daily loss: база", "Daily = 5% от текущего баланса (а не от стартового)", dict(dl_ref="current"), {}, None),
    ("V05", "Daily loss: тип нарушения", "Soft breach: позиции закрываются, счёт живёт", dict(dl_soft=True), {}, None),
    ("V06", "Daily loss: размер", "Нет daily loss limit", dict(dl=None), {}, None),
    ("V07", "Daily loss: размер", "Daily loss 4%", dict(dl=0.04), {}, None),
    ("V08", "Daily loss: размер", "Daily loss 3%", dict(dl=0.03), {}, None),

    ("V09", "Max loss: тип", "Trailing intraday (за пиком equity, вкл. плавающую прибыль)", dict(ml_type="trail_intraday"), {}, None),
    ("V10", "Max loss: тип", "Trailing EOD (за пиком по закрытию дня)", dict(ml_type="trail_eod"), {}, None),
    ("V11", "Max loss: тип", "Trailing intraday, замок на стартовом балансе", dict(ml_type="trail_intraday", ml_lock=True), {}, None),
    ("V12", "Max loss: тип", "Trailing EOD, замок на стартовом балансе", dict(ml_type="trail_eod", ml_lock=True), {}, None),
    ("V13", "Max loss: размер", "Max loss 8% static", dict(ml=0.08), {}, None),
    ("V14", "Max loss: размер", "Max loss 6% static", dict(ml=0.06), {}, None),

    ("V15", "Цель / оценка", "Цель 8%", dict(target=0.08), {}, None),
    ("V16", "Цель / оценка", "Цель 12%", dict(target=0.12), {}, None),
    ("V17", "Цель / оценка", "2-step: 10% затем 5%", {}, {}, 0.05),
    ("V18", "Цель / оценка", "Min trading days = 4", dict(min_days=4), {}, None),
    ("V19", "Цель / оценка", "Min trading days = 10", dict(min_days=10), {}, None),
    ("V20", "Цель / оценка", "Time limit 30 дней", dict(time_limit=30), {}, None),
    ("V21", "Цель / оценка", "Time limit 60 дней", dict(time_limit=60), {}, None),
    ("V22", "Цель / оценка", "Consistency: лучший день ≤ 50% прибыли", dict(consistency=0.5), {}, None),
    ("V23", "Цель / оценка", "Consistency: лучший день ≤ 30% прибыли", dict(consistency=0.3), {}, None),
    ("V24", "Цель / оценка", "Min 5 прибыльных дней (≥0.5%)", dict(min_profit_days=5), {}, None),

    ("V25", "Риск-менеджмент", "Обязательный SL: ≤2% на позицию", dict(sl=0.02), {}, None),
    ("V26", "Риск-менеджмент", "Обязательный SL: ≤1% на позицию", dict(sl=0.01), {}, None),
    ("V27", "Риск-менеджмент", "Daily profit cap 3% (дальше торговля стоп до завтра)", dict(profit_cap=0.03), {}, None),
    ("V28", "Сессии", "Запрет держать позицию overnight", dict(overnight_ban=True), {}, None),
    ("V29", "Сессии", "Нет торговли/позиций на выходных", dict(weekend_ban=True), {}, None),
    ("V30", "Размер позиции", "Leverage cap 1:1", dict(lev_cap=1.0), {}, None),

    ("V31", "Funded-only", "Payout consistency: лучший день ≤ 40% прибыли цикла", {}, dict(payout_consistency=0.4), None),
    ("V32", "Funded-only", "Payout раз в 30 дней (вместо 14)", {}, dict(payout_cycle=30), None),

    ("P01", "Пакет", "Futures-style: нет daily, trailing EOD 4%... цель 6%, consistency 50%",
     dict(dl=None, ml=0.04, ml_type="trail_eod", ml_lock=True, target=0.06, consistency=0.5), {}, None),
    ("P02", "Пакет", "Forex-style 2-step: 10%/5%, daily 5% max(bal,eq), min 4 дня",
     dict(dl_base="max", min_days=4), {}, 0.05),
    ("P03", "Пакет", "Crypto-style: SL 2% обязателен, daily 4%, max loss 8%, leverage 1:2",
     dict(sl=0.02, dl=0.04, ml=0.08, lev_cap=2.0), {}, None),
]

# короче и без многоточий для отчёта
VARIANTS[33] = ("P01", "Пакет", "Futures-style: нет daily, trailing EOD 4% c замком, цель 6%, consistency 50%",
                VARIANTS[33][3], VARIANTS[33][4], None)
