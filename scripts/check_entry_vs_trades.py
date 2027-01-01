"""시간별 시세로 정한 매도 가격을, 같은 시간대 실제 체결(장외 대량·묶음 거래 제외)과 이론가(mark)로 구한 값과 비교한다. 손익은 계산하지 않는다."""
import pickle
from pathlib import Path
import numpy as np, pandas as pd
from engine import iv, price
P = Path(__file__).resolve().parents[1]; T = P / "data/raw/deribit_trades"; B = pickle.load(open(P / "data/processed/inputs_btc.pkl", "rb"))
perp = pd.read_parquet(P / "data/raw/deribit_market/perp_1h.parquet").drop_duplicates("timestamp"); perp.index = pd.to_datetime(perp.timestamp, unit="ms", utc=True); R = []
for r in B:
    t, h = r["sale"], pd.Timedelta(hours=r["hours"]); fs = [T / f"{d:%Y%m%d}.parquet" for d in pd.date_range((t - h).normalize(), t.normalize())]
    if not all(f.exists() for f in fs): continue
    nm = [f"BTC-{r['expiry'].day}{r['expiry']:%b%y}-{int(r['K'])}-{c}".upper() for c in "CP"]; x = pd.concat([pd.read_parquet(f) for f in fs]); x = x[x.instrument_name.isin(nm)]; x["t"] = pd.to_datetime(x.timestamp, unit="ms", utc=True); x = x[(x.t >= t - h) & (x.t < t)]
    s = x[x.block_trade_id.isna() & x.combo_id.isna()]; o = dict(kind=r["kind"], 만기=f"{r['expiry']:%Y-%m-%d}", 봉=sum(r["prem"]), 체결수=len(s), 제외=len(x) - len(s)); T0 = r["times"][0]; F0 = r["F0"]
    for lab, c in (("체결", "price"), ("이론가", "mark_price")):
        v = []
        for n, k in zip(nm, (1, -1)):
            g = s[s.instrument_name == n]; F = perp.close.reindex(g.t.dt.floor("h")).to_numpy(); q = [iv(p * f, f, r["K"], (r["expiry"] - a).total_seconds() / 31536000, k) for p, f, a in zip(g[c], F, g.t)]; q = np.nanmedian(q) if len(q) else np.nan; v.append(price(F0, r["K"], q, T0, k) / F0 if q == q else np.nan)
        o[lab] = sum(v)
    R.append(o)
d = pd.DataFrame(R); d["체결대비%"] = (d["봉"] / d["체결"] - 1) * 100; d["이론가대비%"] = (d["봉"] / d["이론가"] - 1) * 100; d.to_csv(P / "data/processed/btc_entry_vs_trades.csv", index=False, encoding="utf-8-sig")
for k, g in d.groupby("kind"): print(k, "비교", len(g), "체결 없음", int(g["체결"].isna().sum())); print(g[["체결대비%", "이론가대비%"]].describe(percentiles=[.05, .5, .95]).round(2).to_string())
print(d.sort_values("이론가대비%", key=abs, ascending=False).head(8).round(4).to_string())
