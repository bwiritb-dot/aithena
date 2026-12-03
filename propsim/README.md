# propsim — правила prop firms + Monte Carlo

```
python3 fetch_btc.py data/btcusdt_1h.csv   # BTCUSDT 1h с Binance public data API
python3 run.py 20000                       # все варианты правил × 3 сценария трейдера -> results.json
python3 build_xlsx.py prop_rules_sim.xlsx  # каталог правил + симуляция + экономика
```

- `engine.py`: движок (block bootstrap реальных дней BTC, часовые H/L, все механики drawdown/цели/выплат)
- `variants.py`: baseline и варианты «baseline + одно правило», плюс пакеты правил
- `rules_catalog.py`: каталог правил; каждый способ расчёта записан отдельной строкой
- `prop_rules_sim.xlsx`: итог; лист «Читать сначала» описывает модель
