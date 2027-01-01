"""매도 가격을 정하는 시간 범위 비교(3·6·12시간, 최근 봉 n개). 정답은 매도 직전 1시간 안 마지막 체결 때의 이론가. 손익은 계산하지 않는다."""
import pickle
from pathlib import Path
import numpy as np, pandas as pd
from engine import iv, price
P = Path(__file__).resolve().parents[1]; T = P / "data/raw/deribit_trades"; B = pickle.load(open(P / "data/processed/inputs_btc.pkl", "rb")); C = P / "data/raw"; H = pd.Timedelta(hours=1)
perp = pd.read_parquet(C / "deribit_market/perp_1h.parquet").drop_duplicates("timestamp"); perp.index = pd.to_datetime(perp.timestamp, unit="ms", utc=True); R = []; cov = []
def bars(r):
    e = r["expiry"]; fs = [C / "deribit_option_candles_weekly" / f"{e:%Y%m%d}.parquet", C / "deribit_option_candles_weekly_6d" / f"{e:%Y%m%d}.parquet"] if r["kind"] == "매주" else [C / "deribit_option_candles" / f"{e:%Y-%m}.parquet"]
    z = pd.concat([pd.read_parquet(f) for f in fs if f.exists()]).drop_duplicates(["name", "ticks"]); z["t"] = pd.to_datetime(z.ticks, unit="ms", utc=True); t = r["sale"]; z = z[(z.K == r["K"]) & (z.volume > 0) & (z.t < t) & (z.t >= t - 24 * H)].copy()
    F = perp.close.reindex(z.t).to_numpy(); z["iv"] = [iv(c * f, f, r["K"], (e - a - H).total_seconds() / 31536000, 1 if q == "call" else -1) for c, f, a, q in zip(z.close, F, z.t, z.cp)]; return z.dropna(subset=["iv"]).sort_values("t")
def est(z, r, m):
    v = []
    for q, k in (("call", 1), ("put", -1)):
        g = z[z.cp == q]
        if m[0] == "h":
            for h in [x for x in (3, 6, 12, 24) if x >= m[1]]:
                w = g[g.t >= r["sale"] - h * H]
                if len(w): break
        else: w = g.tail(m[1])
        if not len(w): return np.nan
        v.append(price(r["F0"], r["K"], w.iv.median(), r["times"][0], k) / r["F0"])
    return sum(v)
M = {"3시간": ("h", 3), "6시간": ("h", 6), "12시간": ("h", 12), "최근 1봉": ("n", 1), "최근 3봉": ("n", 3), "최근 5봉": ("n", 5)}
for r in B:
    z = bars(r); t = r["sale"]; cov.append(dict(kind=r["kind"], y=r["expiry"].year, **{f"{h}h": z[z.t >= t - h * H].cp.nunique() == 2 for h in (3, 6, 12)}))
    f = T / f"{t:%Y%m%d}.parquet"
    if not f.exists(): continue
    x = pd.read_parquet(f); x["t"] = pd.to_datetime(x.timestamp, unit="ms", utc=True); v = []
    for c, k in (("C", 1), ("P", -1)):
        g = x[(x.instrument_name == f"BTC-{r['expiry'].day}{r['expiry']:%b%y}-{int(r['K'])}-{c}".upper()) & (x.t < t) & (x.t >= t - H)].sort_values(["timestamp", "trade_seq"])
        if not len(g): break
        g = g.iloc[-1]; q = iv(g.mark_price * g.index_price, g.index_price, r["K"], (r["expiry"] - g.t).total_seconds() / 31536000, k); v.append(price(r["F0"], r["K"], q, r["times"][0], k) / r["F0"])
    if len(v) == 2 and np.isfinite(sum(v)): R.append(dict(kind=r["kind"], 만기=f"{r['expiry']:%Y-%m-%d}", 정답=sum(v), **{n: est(z, r, m) for n, m in M.items()}))
d = pd.DataFrame(R); print("정답 있는 횟수", d.groupby("kind").size().to_dict())
for k, g in [("매주", d[d.kind == "매주"]), ("전체", d)]: E = (g[list(M)].div(g["정답"], axis=0) - 1) * 100; print(k); print(pd.DataFrame({"평균오차": E.mean(), "평균절대오차": E.abs().mean(), "제곱평균오차": (E**2).mean()**.5, "최대": E.abs().max()}).round(2).to_string())
print(d[d["만기"] == "2026-12-11"].round(4).to_string()); print(pd.DataFrame(cov).groupby(["kind", "y"]).mean().round(2).to_string())
