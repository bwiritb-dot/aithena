"""compare_results.json -> compare_ftmo_vs_bf.xlsx (значения симуляции + формулы экономики)"""
import json
import sys

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

OUT = sys.argv[1] if len(sys.argv) > 1 else "compare_ftmo_vs_bf.xlsx"
res = json.load(open("compare_results.json"))
F = "Arial"
fb, fbold = Font(name=F, size=10), Font(name=F, size=10, bold=True)
fin, flink = Font(name=F, size=10, color="0000FF"), Font(name=F, size=10, color="008000")
fhead = Font(name=F, size=10, bold=True, color="FFFFFF")
hfill, yfill = PatternFill("solid", fgColor="1F3864"), PatternFill("solid", fgColor="FFFF00")
bf_fill, ft_fill = PatternFill("solid", fgColor="FCE4D6"), PatternFill("solid", fgColor="DDEBF7")
thin = Side(style="thin", color="BFBFBF")
bd = Border(left=thin, right=thin, top=thin, bottom=thin)
center = Alignment(horizontal="center", vertical="center", wrap_text=True)
PCT, USD, NUM = '0.0%;-0.0%;"-"', '$#,##0;($#,##0);"-"', '0.0;-0.0;"-"'

wb = Workbook()
ws = wb.active
ws.title = "Сравнение"
ws["A1"] = "FTMO Futures Growth $100K vs BrightFunded 2-Step Bright $100K"
ws["A1"].font = Font(name=F, size=14, bold=True)
ws["A2"] = (f"Monte Carlo: {res['n_paths']:,} путей BTC 1h на строку, одинаковые пути для обеих фирм. "
            "Синие = выход симуляции, чёрные = формулы, жёлтые = входы.")
ws["A2"].font = Font(name=F, size=9, italic=True)

inputs = [
    ("Размер счёта, $", res["acc"], USD, "C4"),
    ("EUR/USD (допущение)", res["eurusd"], "0.0000", "C5"),
    ("BrightFunded: цена, € (разово)", 477, '€#,##0', "C6"),
    ("FTMO: подписка, $ в месяц", 169, USD, "C7"),
    ("BrightFunded: profit split", 0.80, PCT, "C8"),
    ("FTMO: profit split", 0.90, PCT, "C9"),
    ("BrightFunded: P(реально платят)", 1.0, PCT, "C10"),
    ("FTMO: P(реально платят)", 1.0, PCT, "C11"),
]
for lab, val, fmt, ref in inputs:
    r = int(ref[1:])
    ws.cell(row=r, column=1, value=lab).font = fbold
    c = ws[ref]
    c.value, c.number_format, c.font, c.fill, c.border = val, fmt, fin, yfill, bd
ws["D5"] = "Источник цен и правил: скриншоты пользователя + help center фирм (2026-12-03). EUR/USD — допущение."
ws["D5"].font = Font(name=F, size=9, italic=True)

H = 13
cols = [
    ("Фирма", 8, None), ("Edge", 6, "0.0"), ("Агрессивность risk_frac", 10, "0.00"),
    ("P(pass)", 9, PCT), ("Ср. дней на попытку", 10, NUM), ("Медиана дней до pass", 10, NUM),
    ("E[дней до funded]", 10, NUM), ("Ср. месяцев подписки на попытку", 10, "0.00"),
    ("Funded: E[снято], % счёта", 10, '0.00%'), ("Funded: P(≥1 выплата)", 10, PCT),
    ("Funded: E[кол-во выплат]", 10, "0.00"), ("Funded: ср. день 1-й выплаты", 10, NUM),
    ("Funded: E[дней жизни]", 10, NUM),
    ("Цена попытки, $", 11, USD), ("Стоимость funded = цена / P", 11, USD),
    ("E[выплаты трейдеру | funded], $", 12, USD), ("E[$ на одну выплату]", 11, USD),
    ("EV на попытку, $", 11, USD), ("ROI = EV / цена", 9, PCT), ("EV на день конвейера, $", 10, '$#,##0.00;($#,##0.00);"-"'),
]
for j, (name, w, _) in enumerate(cols, 1):
    c = ws.cell(row=H, column=j, value=name)
    c.font, c.fill, c.alignment, c.border = fhead, hfill, center, bd
    ws.column_dimensions[c.column_letter].width = w
ws.column_dimensions["A"].width = 34
ws.row_dimensions[H].height = 66

keys = ["firm", "edge", "risk_frac", "p_pass", "mean_days_attempt", "median_days_pass", "exp_days_to_funded",
        "mean_months_attempt", "funded_E_withdrawn", "funded_p_any_payout", "funded_E_n_payouts",
        "funded_E_first_payout_day", "funded_E_days_alive"]
first = H + 1
for i, row in enumerate(res["rows"]):
    r = first + i
    for j, k in enumerate(keys, 1):
        c = ws.cell(row=r, column=j, value=row[k])
        c.font, c.border = (fb if j <= 3 else fin), bd
        if cols[j - 1][2]:
            c.number_format = cols[j - 1][2]
    bf = f'A{r}="BF"'
    f = {
        14: f"=IF({bf},$C$6*$C$5,$C$7*H{r})",
        15: f"=IF(D{r}=0,0,N{r}/D{r})",
        16: f"=I{r}*$C$4*IF({bf},$C$8*$C$10,$C$9*$C$11)",
        17: f"=IF(K{r}=0,0,P{r}/K{r})",
        18: f"=D{r}*P{r}-N{r}",
        19: f"=IF(N{r}=0,0,R{r}/N{r})",
        20: f"=IF(E{r}+D{r}*M{r}=0,0,R{r}/(E{r}+D{r}*M{r}))",
    }
    for j, formula in f.items():
        c = ws.cell(row=r, column=j, value=formula)
        c.font, c.border, c.number_format = (fbold if j in (18, 19) else fb), bd, cols[j - 1][2]
    for j in range(1, 21):
        ws.cell(row=r, column=j).fill = bf_fill if row["firm"] == "BF" else ft_fill
last = first + len(res["rows"]) - 1

# сводка: лучшая точка по ROI для каждой фирмы и edge
S = last + 3
ws.cell(row=S, column=1, value="Сводка: лучший размер позиции для каждой фирмы (выбор по ROI)").font = Font(name=F, size=12, bold=True)
sh = ["Фирма", "Edge", "Лучший ROI", "risk_frac при лучшем ROI", "EV на попытку, $", "E[дней до funded]",
      "Стоимость funded, $", "E[кол-во выплат]", "EV на день, $"]
for j, name in enumerate(sh, 1):
    c = ws.cell(row=S + 1, column=j, value=name)
    c.font, c.fill, c.alignment, c.border = fhead, hfill, center, bd
rng = lambda col: f"${col}${first}:${col}${last}"
for i, (firm, edge) in enumerate([("BF", 0.0), ("FTMO", 0.0), ("BF", 0.1), ("FTMO", 0.1)]):
    r = S + 2 + i
    ws.cell(row=r, column=1, value=firm)
    ws.cell(row=r, column=2, value=edge)
    ws.cell(row=r, column=3, value=f'=_xlfn.MAXIFS({rng("S")},{rng("A")},A{r},{rng("B")},B{r})')
    # строка лучшей точки: MATCH по составному ключу через SUMPRODUCT
    key = f'SUMPRODUCT(({rng("A")}=A{r})*({rng("B")}=B{r})*({rng("S")}=C{r})*(ROW({rng("S")})))'
    for j, col in zip(range(4, 10), ["C", "R", "G", "O", "K", "T"]):
        ws.cell(row=r, column=j, value=f"=INDEX(${col}:${col},{key})")
    fmts = [None, "0.0", PCT, "0.00", USD, NUM, USD, "0.00", '$#,##0.00;($#,##0.00);"-"']
    for j in range(1, 10):
        c = ws.cell(row=r, column=j)
        c.border, c.font = bd, (fbold if j in (3, 5) else fb)
        if fmts[j - 1]:
            c.number_format = fmts[j - 1]
        c.fill = bf_fill if firm == "BF" else ft_fill

N0 = S + 8
notes = [
    "Правила в модели. BF: фаза 1 = 8%, фаза 2 = 5%; daily 4% от max(balance, equity) на начало дня, hard; max loss 8% static; 3 прибыльных дня (≥0.5%) в каждой фазе; "
    "funded: те же лимиты, выплата каждые 14 дней 100% прибыли × 80%, без буфера, fee не возвращается.",
    "FTMO Growth: 1 фаза 6%; daily нет; trailing EOD $3k с замком на $100k; consistency 40%. "
    "Funded: soft daily $2k, тот же trailing; выплата после 4 дней с прибылью ≥$300; за раз до 50% прибыли, кэп $3k, × 90%.",
    "Цена FTMO = $169 × число начатых месяцев попытки (новая подписка на каждую попытку; reset fee не моделировался).",
    "risk_frac: 1σ дневного движения BTC = risk_frac × бюджет риска, бюджет = min(daily, max loss / 2). BF: 4%, FTMO eval: 1.5%.",
    "Не моделировалось: news-окно BF на funded (±5 мин), scaling контрактов FTMO, правило «≥50% запроса из прибыли текущего цикла» у FTMO, swap BF.",
    "Модель цены BTC одинаковая для обеих фирм. Реально FTMO = CME futures, BF = CFD: издержки и часы торговли разные.",
]
for i, t in enumerate(notes):
    c = ws.cell(row=N0 + i, column=1, value=t)
    c.font = Font(name=F, size=9, italic=True)
ws.freeze_panes = f"D{first}"
wb.save(OUT)
print("saved", OUT)
