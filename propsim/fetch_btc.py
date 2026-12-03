"""Download BTCUSDT 1h klines from Binance public data API (data-api.binance.vision)."""
import json, time, urllib.request, csv, sys
from datetime import datetime, timezone

URL = "https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=1000&startTime={}"
start = int(datetime(2019, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
end = int(time.time() * 1000)
rows = []
t = start
while t < end:
    for attempt in range(4):
        try:
            with urllib.request.urlopen(URL.format(t), timeout=30) as r:
                batch = json.load(r)
            break
        except Exception as e:
            time.sleep(2 ** attempt)
    else:
        sys.exit("download failed at %d" % t)
    if not batch:
        break
    rows.extend(batch)
    t = batch[-1][0] + 3600_000
out = sys.argv[1] if len(sys.argv) > 1 else "data/btcusdt_1h.csv"
with open(out, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["open_time", "open", "high", "low", "close"])
    for k in rows:
        w.writerow([k[0], k[1], k[2], k[3], k[4]])
print(len(rows), "rows", datetime.fromtimestamp(rows[0][0]/1000, timezone.utc), "->", datetime.fromtimestamp(rows[-1][0]/1000, timezone.utc))
