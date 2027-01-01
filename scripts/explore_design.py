"""탐색(판정에 쓰지 않음): 설계 선택이 비트코인에 불리했는지. 매도일(토요일 6일 전 / 금요일 7일 전)과 헤지 방식(매일 / 델타가 일정 폭 벗어날 때만)."""
import json, pickle
from pathlib import Path
import numpy as np, pandas as pd
from engine import iv, price, delta
from analyze import boot
P = Path(__file__).resolve().parents[1]; O = P / "data/processed"; c = json.loads((P / "docs/costs_v1.json").read_text(encoding="utf-8"))["base"]; H = pd.Timedelta(hours=1)
q = pd.read_parquet(P / "data/raw/deribit_market/perp_1h.parquet").drop_duplicates("timestamp"); q.index = pd.to_datetime(q.timestamp, unit="ms", utc=True)
f = pd.read_parquet(P / "data/raw/deribit_market/funding_1h.parquet").drop_duplicates("timestamp"); f.index = pd.to_datetime(f.timestamp, unit="ms", utc=True)
B = [r for r in pickle.load(open(O / "inputs_btc.pkl", "rb")) if r["kind"] == "매주" and r["week"] <= pd.Timestamp("2025-12-26")]
def fri(r):
    e = r["expiry"]; t = e - 168 * H; s0 = q.open[t]; z = pd.read_parquet(P / f"data/raw/deribit_option_candles_weekly/{r['week']:%Y%m%d}.parquet").drop_duplicates(["name", "ticks"]); z["t"] = pd.to_datetime(z.ticks, unit="ms", utc=True); z = z[(z.volume > 0) & (z.t < t) & (z.t >= t - 24 * H)].copy(); F = q.close.reindex(z.t).to_numpy()
    z["iv"] = [iv(p * x, x, K, (e - u - H).total_seconds() / 31536000, 1 if cp == "call" else -1) for p, x, K, u, cp in zip(z.close, F, z.K, z.t, z.cp)]; z = z.dropna(subset=["iv"]); T = 7 / 365
    for K in sorted(z.K.unique(), key=lambda k: abs(k - s0)):
        for h in (12, 24):
            w = z[(z.K == K) & (z.t >= t - h * H)].groupby("cp").iv.median()
            if len(w) == 2: a, b = price(s0, K, w["call"], T, 1), price(s0, K, w["put"], T, -1); Fw = K + a - b; return dict(sale=t, expiry=e, K=K, F0=s0, Fw=Fw, sigma=iv(a, Fw, K, T, 1), prem=(a / s0, b / s0), settle=r["settle"])
def run(r, band=None, slip=.015, cost=True):
    n = int((r["expiry"] - r["sale"]) / H); ts = pd.date_range(r["sale"], r["expiry"], freq="h"); X = q.open.reindex(ts).to_numpy(float); fu = f.interest_1h.reindex(ts).fillna(0).to_numpy(); pos = tgt = pnl = fee = fnd = 0.0
    for i in range(n):
        U = X[i] * (1 + (r["Fw"] / X[0] - 1) * (n - i) / n)
        if i == 0 or (i % 24 == 0 if band is None else True):
            d = delta(U, r["K"], r["sigma"], (n - i) / 8760)
            if i == 0 or band is None or abs(d - pos * 1.0 / X[i]) > band: w = d * U; fee += abs(w - pos) * c["btc_perp"]; pos = w
        pnl += pos * (1 / X[i] - 1 / X[i + 1]) * X[i + 1]; fnd += pos * fu[i + 1]
    fee += abs(pos) * c["btc_perp"]; rc = sum(r["prem"]) * X[0]; S = r["settle"]; pay = abs(S - r["K"]); g = rc - pay + pnl
    o = sum(min(c["btc_opt"], c["btc_cap"] * p) for p in r["prem"]) * X[0] + min(c["btc_set"] * S, c["btc_cap"] * pay) + slip * rc
    return (g - fnd - fee - o) / rc if cost else g / rc
def show(n, x): m, lo, hi, p = boot(x, 4); x = np.array(x); print(f"{n}: 평균 {m*100:+.2f}% 구간 {lo*100:+.1f} ~ {hi*100:+.1f} 표준편차 {x.std(ddof=1)*100:.0f}% n {len(x)}")
G = [x for x in map(fri, B) if x]; print("금요일 입력", len(G))
for nm, L in (("토요일(현재)", B), ("금요일", G)):
    show(nm + " 매일 비용 전", [run(r, cost=False) for r in L]); show(nm + " 매일 비용 뒤", [run(r) for r in L])
    for b in (.1, .2, .3): show(f"{nm} 델타 {b} 벗어날 때만, 비용 뒤", [run(r, b) for r in L])
R = []
for fl in sorted((P / "data/raw/deribit_trades").glob("*.parquet")):
    if pd.Timestamp(fl.stem).dayofweek != 4: continue
    d = pd.read_parquet(fl); t = pd.to_datetime(d.timestamp, unit="ms", utc=True); d = d[t.dt.hour.between(7, 8) & d.block_trade_id.isna() & d.combo_id.isna() & (d.direction == "sell") & (d.mark_price > 0)]; e = f"BTC-{(pd.Timestamp(fl.stem) + pd.Timedelta(days=7)).day}{pd.Timestamp(fl.stem) + pd.Timedelta(days=7):%b%y}-".upper(); d = d[d.instrument_name.str.startswith(e)]
    k = pd.to_numeric(d.instrument_name.str.split("-").str[2], errors="coerce"); d = d[abs(k / d.index_price - 1) < .03]; R.append(d.price / d.mark_price - 1)
x = pd.concat(R); print("금요일 07~09시 7일물 매도 체결의 이론가 대비 평균 %", round(x.mean() * 100, 2), "건", len(x))
