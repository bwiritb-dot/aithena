"""results.json + rules_catalog -> prop_rules_sim.xlsx"""
import json
import sys

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from engine import BUCKETS
from rules_catalog import RULES

OUT = sys.argv[1] if len(sys.argv) > 1 else "prop_rules_sim.xlsx"
res = json.load(open("results.json"))
SC = res["scenarios"]
SK = list(SC.keys())  # A B C

F = "Arial"
f_base = Font(name=F, size=10)
f_bold = Font(name=F, size=10, bold=True)
f_head = Font(name=F, size=10, bold=True, color="FFFFFF")
f_title = Font(name=F, size=14, bold=True)
f_input = Font(name=F, size=10, color="0000FF")
f_link = Font(name=F, size=10, color="008000")
fill_head = PatternFill("solid", fgColor="1F3864")
fill_group = PatternFill("solid", fgColor="D9E1F2")
fill_input = PatternFill("solid", fgColor="FFFF00")
fill_base = PatternFill("solid", fgColor="E2EFDA")
thin = Side(style="thin", color="BFBFBF")
border = Border(left=thin, right=thin, top=thin, bottom=thin)
wrap = Alignment(wrap_text=True, vertical="top")
center = Alignment(horizontal="center", vertical="center", wrap_text=True)

PCT = '0.0%;-0.0%;"-"'
PCT2 = '0.00%;-0.00%;"-"'
NUM1 = '0.0;-0.0;"-"'
USD = '$#,##0;($#,##0);"-"'
MULT = '0.00"x"'

wb = Workbook()


def header(ws, row, cols, widths=None):
    for j, name in enumerate(cols, 1):
        c = ws.cell(row=row, column=j, value=name)
        c.font, c.fill, c.alignment, c.border = f_head, fill_head, center, border
    if widths:
        for j, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(j)].width = w


def style_cell(c, fmt=None, font=f_base, al=None):
    c.font = font
    c.border = border
    if fmt:
        c.number_format = fmt
    if al:
        c.alignment = al


# =========================================================================== README
ws = wb.active
ws.title = "Читать сначала"
ws.column_dimensions["A"].width = 130
m = res["meta"]
lines = [
    ("Prop-челленджи: каталог правил + Monte Carlo + экономика", f_title),
    ("", None),
    ("ЛИСТЫ", f_bold),
    ("• Правила — каталог правил. Каждый способ расчёта одного правила = отдельная строка. Список НЕ исчерпывающий: это всё, что известно на сейчас; новые правила добавляются строками.", None),
    ("• Симуляция A / B / C — результат Monte Carlo для каждого варианта правил (baseline + одно изменение). Δ дней считается формулами относительно V00.", None),
    ("• Распределение — когда челлендж проходят и когда сливают (доля путей по корзинам дней) + графики для baseline.", None),
    ("• Экономика — цена челленджа, «наклоны» (твоя логика линейного хеджа), вероятность выплаты, итоговый EV и ROI. Жёлтые ячейки редактируются.", None),
    ("", None),
    ("ДАННЫЕ", f_bold),
    (f"BTCUSDT 1h свечи (Binance public data API), {m['first']} → {m['last']}, {m['days']} полных дней. Медиана trailing-30d дневной σ = {m['median_sigma']:.2%}.", None),
    (f"Пути: block bootstrap реальных дней блоками по 10 дней, {m['n_paths']:,} путей на вариант. Одни и те же пути и направления для всех вариантов (common random numbers) → разница между вариантами = эффект правила, а не шум.", None),
    ("", None),
    ("МОДЕЛЬ ТРЕЙДЕРА (одинаковая для всех вариантов)", f_bold),
    ("• Направление каждой новой позиции случайное (±1). Edge = 0 в сценариях A и B → меряем чистую «жёсткость» правил, а не навык.", None),
    ("• Размер: бюджет риска = min(daily limit, max loss / 2). «Используем половину»: в A один σ-день BTC = 50% бюджета, в B два σ-дня = 50% бюджета (в 2 раза осторожнее). σ = trailing 30d realized vol на момент входа.", None),
    ("• Позиция открывается в начале дня (UTC), держится через ночь с вероятностью 50%. Take-profit ровно на цели. Своего стопа нет — только правила фирмы.", None),
    ("• Издержки: 0.08% от notional за round-trip (комиссия + спред + slippage), списываются при входе. Это даёт трейдеру с edge 0 небольшой отрицательный дрейф, как в реальности.", None),
    ("• Проверки внутри дня по часовым H/L. Если в одном часе задеты и стоп-уровень, и тейк — считаем, что сначала стоп (консервативно).", None),
    ("• Сценарий C = B + edge: ожидаемый дрейф позиции 0.1σ в день (daily Sharpe 0.1 ≈ 1.9 годовых). Нужен, чтобы увидеть, как правила режут именно прибыльного трейдера.", None),
    ("• Funded: те же «механические» правила (DD, SL, сессии), без цели. Выплата каждые 14 дней всего, что выше initial (для trailing — выше initial + DD, т.е. safety net). Горизонт 180 дней.", None),
    ("", None),
    ("КЛЮЧЕВЫЕ МЕТРИКИ", f_bold),
    ("• P(pass) — доля попыток, прошедших челлендж (все фазы).", None),
    ("• E[дней до funded] = E[длительность попытки] / P(pass). Это среднее время с перезапусками (тождество Вальда): провалился → купил новый → снова. Именно это число отвечает на «насколько правило удлиняет прохождение».", None),
    ("• Медиана / P90 дней до pass — только среди успешных попыток (без перезапусков).", None),
    ("", None),
    ("ПОЧЕМУ НЕ ВЗВЕШЕННЫЙ СЧЁТ", f_bold),
    ("Твои три переменные (время/вероятность прохождения, асимметрия цены vs выплат, вероятность выплаты) не нужно смешивать весами: они уже связаны арифметикой денег.", None),
    ("  EV на попытку = P(pass) × P(выплата) × (E[выплаты с funded] + возврат fee) − fee.", None),
    ("  Вероятность выплаты — множитель; P(pass) — множитель; асимметрия сидит в E[выплаты] и fee. Веса добавили бы произвольность и двойной счёт (время и вероятность уже внутри EV).", None),
    ("  Время учитывается отдельно как EV на день (сколько $ в день приносит конвейер «челлендж → funded»). Итог: ранжируем по ROI = EV / fee и по EV/день.", None),
    ("", None),
    ("ПРО ФОРМУЛУ «ДЕЛИМ ЦЕНУ НА 10 И УМНОЖАЕМ НА 12»", f_bold),
    ("Логика «цель 10% = DD 10% → funded стоит 2× цены» верна для чистого случайного блуждания: шанс дойти до +T раньше, чем до −D, = D/(T+D). Тогда стоимость funded = fee × (T+D)/D.", None),
    ("Для цели 12% при DD 10%: (12+10)/10 = 2.2×, а не 1.2× (fee/10×12). Колонка «Аналитический множитель» в «Экономике» считает (T+D)/D, рядом стоит множитель из симуляции = 1/P(pass).", None),
    ("Расхождение аналитики и симуляции — это цена daily-лимита и толстых хвостов BTC: внутридневной ход >4σ (от trailing vol) случается в ~1% дней вместо 0.006% у нормального распределения.", None),
    ("", None),
    ("ЦВЕТА", f_bold),
    ("Синий текст = вход/данные симуляции. Чёрный = формула. Зелёный = ссылка на другой лист. Жёлтая заливка = заполняешь ты (цена, вероятность выплаты по отзывам, сплит).", None),
    ("", None),
    ("ОГРАНИЧЕНИЯ", f_bold),
    ("• Правила без численной механики (news, HFT, IP, discretionary) не симулируются — они в каталоге с пометкой.", None),
    ("• Цена челленджа выдумана ($500 за $100k). Реальные цены вводятся в «Экономике».", None),
    ("• Трейдер не сжимает размер у дна и не меняет стиль под правило — эффект правила измерен «в лоб». Реальный трейдер частично адаптируется, значит реальный эффект ≤ показанного.", None),
    ("Код: propsim/ (engine.py — движок, variants.py — варианты, run.py — прогон, build_xlsx.py — этот файл).", None),
]
for i, (t, fnt) in enumerate(lines, 1):
    c = ws.cell(row=i, column=1, value=t)
    c.font = fnt or f_base
    c.alignment = Alignment(wrap_text=True, vertical="top")

# =========================================================================== RULES
ws = wb.create_sheet("Правила")
ws["A1"] = "Каталог правил prop firms (не исчерпывающий: всё известное на сейчас, дополняется строками)"
ws["A1"].font = f_title
cols = ["№", "Категория", "Правило", "Вариант / способ расчёта", "Механика (что реально происходит)",
        "Типичные параметры", "Последствие нарушения", "Симуляция (ID)"]
header(ws, 3, cols, [6, 20, 30, 42, 70, 16, 26, 14])
r = 4
prev = None
for i, (cat, rule, var, mech, par, cons, sim) in enumerate(RULES, 1):
    vals = [i, cat, rule, var, mech, par, cons, sim]
    for j, v in enumerate(vals, 1):
        c = ws.cell(row=r, column=j, value=v)
        style_cell(c, al=wrap)
        if cat != prev and j == 2:
            c.font = f_bold
        if sim:
            ws.cell(row=r, column=8).fill = fill_base
    prev = cat
    r += 1
ws.freeze_panes = "D4"
ws.auto_filter.ref = f"A3:H{r-1}"

# =========================================================================== SIM SHEETS
SIM_COLS = [
    ("ID", "id", None, 6), ("Группа", "group", None, 20), ("Вариант правила", "name", None, 52),
    ("P(pass)", "p_pass", PCT, 9),
    ("Ср. дней на попытку", "mean_days_attempt", NUM1, 10),
    ("Медиана дней до pass", "median_days_pass", NUM1, 10),
    ("P90 дней до pass", "p90_days_pass", NUM1, 10),
    ("Ср. дней до слива", "mean_days_fail", NUM1, 10),
    ("E[дней до funded] с перезапусками", "exp_days_to_funded", NUM1, 13),
    ("Δ дней vs V00", None, NUM1, 10),
    ("Δ% vs V00", None, PCT, 9),
    ("E[попыток] = 1/P", None, '0.00', 10),
    ("Funded: E[снято], % счёта", "funded_E_withdrawn", PCT2, 11),
    ("Funded: P(≥1 выплата)", "funded_p_any_payout", PCT, 11),
    ("Funded: E[кол-во выплат]", "funded_E_n_payouts", '0.00', 10),
    ("Funded: E[дней жизни]", "funded_E_days_alive", NUM1, 10),
    ("Цель", "target", PCT, 7), ("Max loss", "ml", PCT, 7), ("Цель фазы 2", "phase2", PCT, 8),
]
SIM_FIRST = 5
sim_names = {}
for sk in SK:
    name = f"Симуляция {sk}"
    sim_names[sk] = name
    ws = wb.create_sheet(name)
    ws["A1"] = f"Сценарий {sk}: {SC[sk]['label']}"
    ws["A1"].font = f_title
    ws["A2"] = (f"Источник: Monte Carlo (propsim/run.py), {res['meta']['n_paths']:,} путей на вариант, BTCUSDT 1h "
                f"{res['meta']['first']}→{res['meta']['last']}. Значения = выход симуляции (синие); Δ и 1/P — формулы.")
    ws["A2"].font = Font(name=F, size=9, italic=True)
    header(ws, 4, [c[0] for c in SIM_COLS], [c[3] for c in SIM_COLS])
    ws.row_dimensions[4].height = 54
    rows = SC[sk]["rows"]
    last = SIM_FIRST + len(rows) - 1
    for i, row in enumerate(rows):
        rr = SIM_FIRST + i
        for j, (lab, key, fmt, _) in enumerate(SIM_COLS, 1):
            c = ws.cell(row=rr, column=j)
            if key is not None:
                v = row.get(key)
                if key == "phase2" and v is None:
                    v = 0
                c.value = v
                style_cell(c, fmt, f_input if j > 3 else f_base, wrap if j <= 3 else None)
            else:
                if lab.startswith("Δ дней"):
                    c.value = f"=I{rr}-I${SIM_FIRST}"
                elif lab.startswith("Δ%"):
                    c.value = f"=IF(I${SIM_FIRST}=0,0,I{rr}/I${SIM_FIRST}-1)"
                else:
                    c.value = f"=IF(D{rr}=0,0,1/D{rr})"
                style_cell(c, fmt)
            if row["id"] == "V00":
                c.fill = fill_base
    ws.freeze_panes = "D5"
    ws.auto_filter.ref = f"A4:{get_column_letter(len(SIM_COLS))}{last}"

# =========================================================================== DISTRIBUTION
ws = wb.create_sheet("Распределение")
ws["A1"] = "Когда проходят и когда сливают: доля всех попыток, закончившихся в корзине дней"
ws["A1"].font = f_title
ws["A2"] = "pass X-Y = доля попыток, прошедших на днях X–Y; fail X-Y = слитых на днях X–Y. Сумма по строке = 100%. Источник: Monte Carlo."
ws["A2"].font = Font(name=F, size=9, italic=True)
blabs = [f"{lo}-{hi}" if hi < 10_000 else f"{lo}+" for lo, hi in BUCKETS]
dcols = ["Сценарий", "ID", "Вариант"] + [f"pass {b}" for b in blabs] + [f"fail {b}" for b in blabs]
header(ws, 4, dcols, [9, 6, 46] + [8] * (2 * len(blabs)))
ws.row_dimensions[4].height = 30
r = 5
base_rows = {}
for sk in SK:
    for row in SC[sk]["rows"]:
        vals = [sk, row["id"], row["name"]] + [row[f"pass_{b}"] for b in blabs] + [row[f"fail_{b}"] for b in blabs]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=r, column=j, value=v)
            style_cell(c, PCT if j > 3 else None, f_input if j > 3 else f_base)
            if row["id"] == "V00":
                c.fill = fill_base
        if row["id"] == "V00":
            base_rows[sk] = r
        r += 1
ws.freeze_panes = "D5"
ws.auto_filter.ref = f"A4:{get_column_letter(len(dcols))}{r-1}"

# helper table for charts
cr = r + 2
ws.cell(row=cr, column=1, value="Данные для графиков (baseline V00)").font = f_bold
for k, sk in enumerate(SK):
    top = cr + 1 + k * (len(blabs) + 3)
    ws.cell(row=top, column=1, value=f"Сценарий {sk}").font = f_bold
    for j, h in enumerate(["Дни", "Pass", "Fail"]):
        c = ws.cell(row=top + 1, column=1 + j, value=h)
        c.font, c.fill, c.border = f_head, fill_head, border
    br = base_rows[sk]
    for i, b in enumerate(blabs):
        rr = top + 2 + i
        ws.cell(row=rr, column=1, value=b).font = f_base
        c1 = ws.cell(row=rr, column=2, value=f"={get_column_letter(4 + i)}{br}")
        c2 = ws.cell(row=rr, column=3, value=f"={get_column_letter(4 + len(blabs) + i)}{br}")
        for c in (c1, c2):
            style_cell(c, PCT)
    ch = BarChart()
    ch.type = "col"
    ch.title = f"Baseline, сценарий {sk}: исход попытки по дням"
    ch.y_axis.title = "Доля попыток"
    ch.x_axis.title = "День окончания попытки"
    data_ref = Reference(ws, min_col=2, max_col=3, min_row=top + 1, max_row=top + 1 + len(blabs))
    cats = Reference(ws, min_col=1, min_row=top + 2, max_row=top + 1 + len(blabs))
    ch.add_data(data_ref, titles_from_data=True)
    ch.set_categories(cats)
    ch.y_axis.number_format = "0%"
    ch.height, ch.width = 7.5, 16
    ch.roundedCorners = False
    ch.legend.overlay = False
    ch.title.overlay = False
    ch.x_axis.title.overlay = False
    ch.y_axis.title.overlay = False
    ch.x_axis.delete = False
    ch.y_axis.delete = False
    ws.add_chart(ch, f"E{top}")

# =========================================================================== ECONOMICS
ws = wb.create_sheet("Экономика")
ws["A1"] = "Экономика челленджа: цена → стоимость funded → наклоны → EV"
ws["A1"].font = f_title
inputs = [
    ("Сценарий симуляции (1=A, 2=B, 3=C)", 2, "0", "1 = агрессивный, 2 = консервативный, 3 = консервативный + edge"),
    ("Размер счёта, $", 100000, USD, "Выдумано для симуляции"),
    ("Базовая цена челленджа, $", 500, USD, "Выдумано для симуляции. Переопределяется построчно в колонке C"),
    ("Profit split трейдера", 0.80, PCT, "Доля прибыли funded, которую забирает трейдер"),
    ("Возврат fee с первой выплатой (1 = да, 0 = нет)", 1, "0", "Многие forex-фирмы возвращают"),
    ("P(фирма реально платит) по умолчанию", 0.85, PCT, "Заглушка. Ставь по отзывам: 100% = точно платят, 0% = точно нет. Переопределяется построчно в колонке D"),
]
for i, (lab, val, fmt, note) in enumerate(inputs):
    rr = 3 + i
    ws.cell(row=rr, column=1, value=lab).font = f_bold
    ws.merge_cells(start_row=rr, start_column=1, end_row=rr, end_column=2)
    c = ws.cell(row=rr, column=3, value=val)
    style_cell(c, fmt, f_input)
    c.fill = fill_input
    ws.cell(row=rr, column=4, value=note).font = Font(name=F, size=9, italic=True)
dv = DataValidation(type="whole", operator="between", formula1="1", formula2="3", allow_blank=False)
ws.add_data_validation(dv)
dv.add("C3")
SEL, ACC, FEE, SPLIT, REFUND, PPAY = "$C$3", "$C$4", "$C$5", "$C$6", "$C$7", "$C$8"

ECON_HDR = 10
ecols = [
    ("ID", 6), ("Вариант правила", 46),
    ("Цена челленджа, $ (пусто = базовая)", 12), ("P(выплата) по отзывам (пусто = по умолчанию)", 13),
    ("Цель", 7), ("Max loss", 7), ("Цель фазы 2", 8),
    ("P(pass) из симуляции", 9), ("E[дней до funded]", 9),
    ("Стоимость funded (сим) = цена / P(pass)", 12),
    ("Аналитический множитель (T+D)/D", 11), ("Аналитическая стоимость funded", 12),
    ("Множитель из симуляции = 1/P", 10),
    ("$ теряем за 1% просадки = стоимость funded / D%", 12),
    ("$ получаем за 1% прибыли = split × счёт × 1%", 12),
    ("Наклон: выигрыш / проигрыш", 10),
    ("Funded: E[снято], % счёта", 10), ("Funded: P(≥1 выплата)", 10), ("Funded: E[дней жизни]", 10),
    ("Ср. дней на попытку", 9),
    ("E[выплата трейдеру | funded], $", 12), ("E[возврат fee | funded], $", 11),
    ("EV на попытку, $", 11), ("ROI = EV / цена", 9), ("EV на день конвейера, $", 10), ("Ранг по ROI", 7),
]
header(ws, ECON_HDR, [c[0] for c in ecols], [c[1] for c in ecols])
ws.row_dimensions[ECON_HDR].height = 80
rowsA = SC[SK[0]]["rows"]
E1 = ECON_HDR + 1
ELAST = E1 + len(rowsA) - 1
q = {sk: f"'{sim_names[sk]}'" for sk in SK}


def choose(col, srow):
    return "CHOOSE(" + SEL + "," + ",".join(f"{q[sk]}!{col}{srow}" for sk in SK) + ")"


for i, row in enumerate(rowsA):
    rr = E1 + i
    srow = SIM_FIRST + i
    cells = {
        "A": (row["id"], None, f_base),
        "B": (row["name"], None, f_base),
        "C": (None, USD, f_input),
        "D": (None, PCT, f_input),
        "E": (f"={q['A']}!Q{srow}", PCT, f_link),
        "F": (f"={q['A']}!R{srow}", PCT, f_link),
        "G": (f"={q['A']}!S{srow}", PCT, f_link),
        "H": ("=" + choose("D", srow), PCT, f_link),
        "I": ("=" + choose("I", srow), NUM1, f_link),
        "J": (f"=IF(H{rr}=0,0,IF(C{rr}=\"\",{FEE},C{rr})/H{rr})", USD, f_base),
        "K": (f"=IF(G{rr}>0,((E{rr}+F{rr})/F{rr})*((G{rr}+F{rr})/F{rr}),(E{rr}+F{rr})/F{rr})", MULT, f_base),
        "L": (f"=IF(C{rr}=\"\",{FEE},C{rr})*K{rr}", USD, f_base),
        "M": (f"=IF(H{rr}=0,0,1/H{rr})", MULT, f_base),
        "N": (f"=J{rr}/(F{rr}*100)", USD, f_base),
        "O": (f"={SPLIT}*{ACC}*0.01", USD, f_base),
        "P": (f"=IF(N{rr}=0,0,O{rr}/N{rr})", MULT, f_base),
        "Q": ("=" + choose("M", srow), PCT2, f_link),
        "R": ("=" + choose("N", srow), PCT, f_link),
        "S": ("=" + choose("P", srow), NUM1, f_link),
        "T": ("=" + choose("E", srow), NUM1, f_link),
        "U": (f"=Q{rr}*{ACC}*{SPLIT}*IF(D{rr}=\"\",{PPAY},D{rr})", USD, f_base),
        "V": (f"={REFUND}*IF(C{rr}=\"\",{FEE},C{rr})*R{rr}*IF(D{rr}=\"\",{PPAY},D{rr})", USD, f_base),
        "W": (f"=H{rr}*(U{rr}+V{rr})-IF(C{rr}=\"\",{FEE},C{rr})", USD, f_bold),
        "X": (f"=W{rr}/IF(C{rr}=\"\",{FEE},C{rr})", PCT, f_bold),
        "Y": (f"=IF(T{rr}+H{rr}*S{rr}=0,0,W{rr}/(T{rr}+H{rr}*S{rr}))", '$#,##0.00;($#,##0.00);"-"', f_base),
        "Z": (f"=RANK(X{rr},$X${E1}:$X${ELAST})", "0", f_base),
    }
    for col, (v, fmt, fnt) in cells.items():
        c = ws[f"{col}{rr}"]
        c.value = v
        style_cell(c, fmt, fnt, wrap if col == "B" else None)
        if col in ("C", "D"):
            c.fill = fill_input
        elif row["id"] == "V00":
            c.fill = fill_base
ws.freeze_panes = f"C{E1}"
ws.auto_filter.ref = f"A{ECON_HDR}:Z{ELAST}"
ws[f"J{ECON_HDR}"].comment = Comment("Сколько в среднем стоит получить funded с учётом перезапусков: каждая неудачная попытка = новая покупка.", "propsim")
ws[f"K{ECON_HDR}"].comment = Comment("Задача о разорении игрока: P(дойти до +T раньше −D) = D/(T+D) для симметричного блуждания. Для 2-step множители перемножаются. Без daily-лимита и толстых хвостов.", "propsim")
ws[f"P{ECON_HDR}"].comment = Comment("Твоя логика линейного хеджа: во сколько раз $ за 1% прибыли больше, чем $ за 1% просадки (с учётом цены получения funded). >1 = асимметрия в пользу трейдера.", "propsim")
ws[f"W{ECON_HDR}"].comment = Comment("EV = P(pass) × [E(выплаты трейдеру) + E(возврат fee)] − цена. P(фирма платит) уже внутри U и V.", "propsim")
ws[f"Y{ECON_HDR}"].comment = Comment("EV на попытку / (дни попытки + P(pass) × дни жизни funded). Сколько $ в день приносит один слот «челлендж → funded».", "propsim")

note_r = ELAST + 2
notes = [
    "Как пользоваться: меняй жёлтые ячейки. C3 — сценарий трейдера; C4–C8 — глобальные входы; колонки C и D — цена и P(выплата) для конкретной строки (пусто = глобальное значение).",
    "Строки V31–V32 (funded-only) отличаются от V00 только funded-частью: P(pass) совпадает, меняются выплаты.",
    "Пример заполнения: поставь в C (V00) реальную цену $540 и в D 0.9 → EV/ROI пересчитаются только для этой строки.",
]
for i, t in enumerate(notes):
    c = ws.cell(row=note_r + i, column=1, value=t)
    c.font = Font(name=F, size=9, italic=True)

wb.move_sheet("Экономика", offset=-(len(wb.sheetnames) - 2))
wb.save(OUT)
print("saved", OUT)
