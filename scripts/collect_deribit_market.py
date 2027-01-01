"""데리빗 시장 자료 수집: 변동성 지수(DVOL), 무기한 선물 시간별 시세, 자금조달 비율, 정산 가격. 요청 제한이면 멈춘다."""
import datetime as dt, json, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
import pandas as pd

OUT = Path(__file__).resolve().parents[1] / "data/raw/deribit_market"; W = "https://www.deribit.com/api/v2/public/"
U = dt.timezone.utc; ms = lambda *a: int(dt.datetime(*a, tzinfo=U).timestamp() * 1000); H = 3_600_000; END = ms(2026, 12, 30)


def get(m, **k):
    for wait in (5, 20, 60, None):
        try:
            with urllib.request.urlopen(W + m + "?" + urllib.parse.urlencode(k), timeout=40) as r: j = json.load(r)
            time.sleep(0.6); return j["result"]
        except urllib.error.HTTPError as e:
            b = e.read()[:200]; print("HTTP", e.code, b, flush=True)
            if e.code in (403, 429) or b"too_many" in b or wait is None: sys.exit(2)
        except Exception as e:
            print("retry", repr(e), flush=True)
            if wait is None: sys.exit(2)
        time.sleep(wait)


def save(name, df, key):
    df = df.drop_duplicates(key).sort_values(key).reset_index(drop=True); df.to_parquet(OUT / f"{name}.parquet", index=False)
    t = df[key]; msg = f"{name} rows {len(df)} {t.iloc[0]} ~ {t.iloc[-1]}"
    if key == "timestamp":
        g = t.diff().dropna(); msg += f" | {dt.datetime.fromtimestamp(t.iloc[0]/1000,U)} ~ {dt.datetime.fromtimestamp(t.iloc[-1]/1000,U)} | 1시간 초과 간격 {(g > H).sum()}곳, 최대 {g.max()/H:.0f}시간"
    print(msg, flush=True)


rows = []; s = ms(2021, 3, 1)
while s < END:
    r = get("get_volatility_index_data", currency="BTC", start_timestamp=s, end_timestamp=min(s + 30 * 24 * H, END), resolution=3600)
    rows += r["data"]
    if r.get("continuation"): print("DVOL 이어받기 표시 있음", s, r["continuation"], flush=True)
    s += 30 * 24 * H
save("dvol_1h", pd.DataFrame(rows, columns=["timestamp", "open", "high", "low", "close"]), "timestamp")

rows = []; s = ms(2018, 8, 1)
while s < END:
    r = get("get_tradingview_chart_data", instrument_name="BTC-PERPETUAL", start_timestamp=s, end_timestamp=min(s + 90 * 24 * H, END), resolution=60)
    if r.get("ticks"): rows.append(pd.DataFrame({k: r[k] for k in ("ticks", "open", "high", "low", "close", "volume", "cost")}))
    s += 90 * 24 * H
save("perp_1h", pd.concat(rows).rename(columns={"ticks": "timestamp"}), "timestamp")

rows = []; s = ms(2019, 4, 1)
while s < END:
    rows += get("get_funding_rate_history", instrument_name="BTC-PERPETUAL", start_timestamp=s, end_timestamp=min(s + 25 * 24 * H, END)); s += 25 * 24 * H
save("funding_1h", pd.DataFrame(rows), "timestamp")

rows = []; o = 0
while True:
    r = get("get_delivery_prices", index_name="btc_usd", offset=o, count=500); rows += r["data"]; o += len(r["data"])
    if not r["data"] or o >= r["records_total"]: break
save("delivery", pd.DataFrame(rows), "date")
print("DONE", flush=True)
