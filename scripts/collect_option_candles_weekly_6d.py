"""만기 6일 전(토 08:00 UTC) 최근접 행사가 3개 중 7일 전 기준 수집에 빠진 것만 추가로 받는다.
먼저 도는 주간 수집이 DONE으로 끝난 뒤 시작한다(요청 겹침 방지). 요청 제한(403/429)이면 멈춘다. 이어받기 가능."""
import json, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
import pandas as pd
P = Path(__file__).resolve().parents[1]; A = P / "data/raw/deribit_option_candles_weekly"
OUT = P / "data/raw/deribit_option_candles_weekly_6d"; OUT.mkdir(exist_ok=True)
URL = "https://www.deribit.com/api/v2/public/get_tradingview_chart_data?"; LOG = P / "logs/candles_weekly.log"
def get(**k):
    for w in (5, 20, 60, None):
        try:
            with urllib.request.urlopen(URL + urllib.parse.urlencode(k), timeout=40) as r: j = json.load(r)
            time.sleep(0.35); return j["result"]
        except urllib.error.HTTPError as e:
            b = e.read()[:200]; print("HTTP", e.code, b, flush=True)
            if e.code in (403, 429) or b"too_many" in b or w is None: sys.exit(2)
        except Exception as e:
            print("retry", repr(e), flush=True)
            if w is None: sys.exit(2)
        time.sleep(w)
ms = lambda t: int(t.timestamp() * 1000)
t0 = time.time()
while "DONE" not in LOG.read_text(encoding="utf-8", errors="replace"):
    if time.time() - t0 > 7200: print("앞 수집이 2시간 안에 끝나지 않아 멈춤"); sys.exit(3)
    time.sleep(20)
print("앞 수집 완료 확인, 시작", flush=True)
d = pd.read_parquet(P / "data/raw/deribit_market/instruments_expired.parquet")
d["exp"] = pd.to_datetime(d.expiration_timestamp, unit="ms", utc=True); d["cre"] = pd.to_datetime(d.creation_timestamp, unit="ms", utc=True)
perp = pd.read_parquet(P / "data/raw/deribit_market/perp_1h.parquet"); perp.index = pd.to_datetime(perp.timestamp, unit="ms", utc=True)
R = []
for m in pd.date_range("2020-03-06", "2026-12-25", freq="W-FRI"):
    e = (m + pd.Timedelta(hours=8)).tz_localize("UTC"); t = e - pd.Timedelta(days=6); n = f"{m:%Y%m%d}"; f = OUT / f"{n}.parquet"
    s = perp.open[t]; x = d[(d.exp == e) & (d.cre <= t)]; c = x.groupby("strike").option_type.nunique()
    ks = sorted(c[c == 2].index, key=lambda k: abs(k - s))[:3]
    old = pd.read_parquet(A / f"{n}.parquet") if (A / f"{n}.parquet").exists() else pd.DataFrame(columns=["name", "K", "cp", "ticks", "volume"])
    need = x[x.strike.isin(ks) & ~x.instrument_name.isin(set(old.name))]
    if len(need) and not f.exists():
        a = []
        for _, i in need.iterrows():
            r = get(instrument_name=i.instrument_name, start_timestamp=ms(t - pd.Timedelta(days=2)), end_timestamp=ms(e), resolution=60)
            if r.get("ticks"):
                z = pd.DataFrame({k: r[k] for k in ("ticks", "open", "high", "low", "close", "volume")}); z["name"], z["K"], z["cp"] = i.instrument_name, i.strike, i.option_type; a.append(z)
        if a: pd.concat(a).to_parquet(f, index=False)
        print(n, "추가", len(a), "/", len(need), flush=True)
    z = pd.concat([old, pd.read_parquet(f)]) if f.exists() else old
    z = z[(z.volume > 0) & (z.K == ks[0])]; tt = pd.to_datetime(z.ticks, unit="ms", utc=True); r = {"만기": n, "연도": m.year, "K": ks[0], "거리%": abs(ks[0] / s - 1) * 100}
    for h in (6, 12, 24):
        w = z[(tt >= t - pd.Timedelta(hours=h)) & (tt < t)]; r[f"{h}h"] = w.cp.nunique() == 2
        if h == 24: r["콜24h"], r["풋24h"] = w[w.cp == "call"].volume.sum(), w[w.cp == "put"].volume.sum()
    R.append(r)
q = pd.DataFrame(R); q.to_csv(P / "data/processed/btc_weekly_6d_entry_coverage.csv", index=False, encoding="utf-8-sig")
print(q.groupby("연도").agg(주=("만기", "size"), h6=("6h", "sum"), h12=("12h", "sum"), h24=("24h", "sum"), 콜중앙=("콜24h", "median"), 풋중앙=("풋24h", "median"), 거리최대=("거리%", "max")).round(2).to_string())
print("24시간 안에 최근접 행사가 콜·풋 거래 없음:", q[~q["24h"].astype(bool)]["만기"].tolist()); print("DONE")
