"""만기 지난 비트코인 월물 옵션의 시간별 시세(체결 기준 봉) 수집: 매도일 기준 가장 가까운 행사가 5개의 콜·풋, 매도 3일 전~만기.
거래량이 0인 봉은 체결이 아니라 앞 값을 이어 쓴 것이므로 가격으로 쓰지 않는다. 요청 제한이면 멈춘다."""
import json, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
import numpy as np, pandas as pd
P = Path(__file__).resolve().parents[1]; OUT = P / "data/raw/deribit_option_candles"; OUT.mkdir(exist_ok=True)
URL = "https://www.deribit.com/api/v2/public/get_tradingview_chart_data?"
def get(**k):
    for w in (5, 20, 60, None):
        try:
            with urllib.request.urlopen(URL + urllib.parse.urlencode(k), timeout=40) as r: j = json.load(r)
            time.sleep(0.5); return j["result"]
        except urllib.error.HTTPError as e:
            b = e.read()[:200]; print("HTTP", e.code, b, flush=True)
            if e.code in (403, 429) or b"too_many" in b or w is None: sys.exit(2)
        except Exception as e:
            print("retry", repr(e), flush=True)
            if w is None: sys.exit(2)
        time.sleep(w)
d = pd.read_parquet(P / "data/raw/deribit_market/instruments_expired.parquet"); d["exp"] = pd.to_datetime(d.expiration_timestamp, unit="ms", utc=True); d["cre"] = pd.to_datetime(d.creation_timestamp, unit="ms", utc=True)
perp = pd.read_parquet(P / "data/raw/deribit_market/perp_1h.parquet"); perp.index = pd.to_datetime(perp.timestamp, unit="ms", utc=True); ms = lambda t: int(t.timestamp() * 1000); rep = []
for m in pd.period_range("2020-03", "2026-12", freq="M"):
    e = pd.Timestamp(m.end_time.date()); e -= pd.Timedelta(days=(e.weekday() - 4) % 7); e = (e + pd.Timedelta(hours=8)).tz_localize("UTC"); t = e - pd.Timedelta(days=28); f = OUT / f"{m}.parquet"
    if not f.exists():
        s = perp.open[t]; x = d[(d.exp == e) & (d.cre <= t)]; n = x.groupby("strike").option_type.nunique(); ks = np.array(sorted(n[n == 2].index, key=lambda k: abs(k - s))[:5]); a = []
        for _, i in x[x.strike.isin(ks)].iterrows():
            r = get(instrument_name=i.instrument_name, start_timestamp=ms(t - pd.Timedelta(days=3)), end_timestamp=ms(e), resolution=60)
            if r.get("ticks"): z = pd.DataFrame({k: r[k] for k in ("ticks", "open", "high", "low", "close", "volume")}); z["name"], z["K"], z["cp"] = i.instrument_name, i.strike, i.option_type; a.append(z)
        if not a: print(m, "자료 없음", flush=True); continue
        pd.concat(a).to_parquet(f, index=False)
    z = pd.read_parquet(f); z["t"] = pd.to_datetime(z.ticks, unit="ms", utc=True); z = z[z.volume > 0]; r = {"만기월": str(m)}
    for h in (2, 6, 12, 24):
        w = z[(z.t >= t - pd.Timedelta(hours=h)) & (z.t < t + pd.Timedelta(hours=h))]; g = w.groupby("K").cp.nunique(); r[f"같은행사가_콜풋_{h}h"] = int((g == 2).sum()); r[f"콜풋모두_{h}h"] = int(w.cp.nunique() == 2)
    rep.append(r); print(r, flush=True)
q = pd.DataFrame(rep); q.to_csv(P / "data/processed/btc_entry_candle_coverage.csv", index=False, encoding="utf-8-sig"); c = [x for x in q if x != "만기월"]
print("월수", len(q)); print((q[c] > 0).sum().to_string()); print("12시간 안에 같은 행사가 콜·풋 없음:", q[q["같은행사가_콜풋_12h"] == 0].만기월.tolist()); print("DONE")
