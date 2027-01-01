"""사후 추가 표(판정에 쓰지 않음): 자금조달까지 뺀 비용 전 평균, 거래량 기준별 코스피200, 매도 가격 시간 범위별 비트코인, 최악 주 제외, 연도별."""
import json, pickle
from pathlib import Path
import numpy as np, pandas as pd
from engine import btc, iv, price
from analyze import boot
P = Path(__file__).resolve().parents[1]; O = P / "data/processed"; c = json.loads((P / "docs/costs_v1.json").read_text(encoding="utf-8"))["base"]; T = pd.read_parquet(O / "pnl_v1.parquet"); T = T[T["var"] == "기본"]
b = lambda x, k: "평균 {:+.2f}% 구간 {:+.1f} ~ {:+.1f} p {:.3f}".format(*[v * 100 for v in boot(x, k)[:3]], boot(x, k)[3]) + f" n {len(x)}"
w = T[(T.kind == "매주") & (T.key <= "2025-12-26")].sort_values("key"); g = w.pivot(index="key", columns="mk", values="gross")
print("비용 전(자금조달도 안 뺌) BTC", b(g.BTC.dropna(), 4)); print("  K200", b(g.K200.dropna(), 4)); d = g.dropna(); print("  차이", b(d.BTC - d.K200, 4)); m = T[T.kind == "매월"].pivot(index="key", columns="mk", values="gross"); print("  매월 BTC", b(m.BTC.dropna(), 3), "K200 204", b(m.K200.dropna(), 3))
K = {f"{r['week'] + pd.Timedelta(days=1):%Y-%m-%d}": min(r["vol"]) for r in pickle.load(open(O / "inputs_k200.pkl", "rb")) if r["kind"] == "매주"}
k = T[(T.kind == "매주") & (T.mk == "K200")].assign(v=lambda x: x.key.map(K)); a = k[k.key <= "2025-12-26"]
for q in (0, 1, 10, 100, 1000): print("K200 최소 거래량", q, b(a[a.v >= q].sort_values("key").ret, 4))
z = k[k.key > "2025-12-26"]; print("2026 거래 0", (z.v == 0).sum(), z[z.v == 0].ret.mean().round(3), "50 이상", (z.v >= 50).sum(), z[z.v >= 50].ret.mean().round(3))
print(w.assign(y=w.key.str[:4]).pivot_table(index="y", columns="mk", values="ret", aggfunc=["mean", "size"]).round(3).to_string())
q = pd.read_parquet(P / "data/raw/deribit_market/perp_1h.parquet").drop_duplicates("timestamp"); q.index = pd.to_datetime(q.timestamp, unit="ms", utc=True); H = pd.Timedelta(hours=1); D = [P / "data/raw/deribit_option_candles_weekly", P / "data/raw/deribit_option_candles_weekly_6d"]; R = {3: [], 12: [], 24: []}
for r in [r for r in pickle.load(open(O / "inputs_btc.pkl", "rb")) if r["kind"] == "매주" and r["week"] <= pd.Timestamp("2025-12-26")]:
    s = pd.concat([pd.read_parquet(f) for x in D if (f := x / f"{r['week']:%Y%m%d}.parquet").exists()]).drop_duplicates(["name", "ticks"]); s["t"] = pd.to_datetime(s.ticks, unit="ms", utc=True); t, e, k0, X0, T0 = r["sale"], r["expiry"], r["K"], r["F0"], r["times"][0]
    s = s[(s.K == k0) & (s.volume > 0) & (s.t < t) & (s.t >= t - 24 * H)].copy(); F = q.close.reindex(s.t).to_numpy(); s["iv"] = [iv(p * f, f, k0, (e - u - H).total_seconds() / 31536000, 1 if cp == "call" else -1) for p, f, u, cp in zip(s.close, F, s.t, s.cp)]; s = s.dropna(subset=["iv"])
    for h in R:
        for hh in [x for x in (3, 6, 12, 24) if x >= h]:
            y = s[s.t >= t - hh * H].groupby("cp").iv.median()
            if len(y) == 2: break
        cc, pp = price(X0, k0, y["call"], T0, 1), price(X0, k0, y["put"], T0, -1); Fw = k0 + cc - pp; o = btc(r["X"], r["X"], r["times"], k0, iv(cc, Fw, k0, T0, 1), (cc / X0, pp / X0), r["settle"], r["funding"], c["btc_opt"], c["btc_cap"], c["btc_set"], c["btc_perp"], c["slip_week"], U=r["X"] * (1 + (Fw / X0 - 1) * r["times"] / T0)); R[h].append(o["net"] / o["recv"])
for h, x in R.items(): print("BTC 시간 범위", h, b(x, 4))
