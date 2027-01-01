"""3차 비용으로 다시 구한 추가 확인(판정에 쓰지 않음): 한 해씩 뺀 결과, 매도 가격을 정하는 시간 범위."""
import pandas as pd
import analyze_v3 as a, params
from analyze import boot
from engine import iv, price
P, O, HH = a.P, a.O, a.HH; b = lambda x: "평균 {:+.2f}% 구간 {:+.1f} ~ {:+.1f} p {:.3f}".format(*[v * 100 for v in boot(x, 4)[:3]], boot(x, 4)[3]) + f" n {len(x)}"
T = pd.read_parquet(O / "pnl_v3.parquet"); w = T[(T["var"] == "기본") & (T.kind == "매주") & (T.key <= "2025-12-26")].pivot(index="key", columns="mk", values="ret")
for y in range(2020, 2026): z = w[w.index.str[:4] != str(y)]; print(y, "빼면 BTC", b(z.BTC.dropna()), "K200", b(z.K200.dropna()), "차이", b((z.BTC - z.K200).dropna()))
C = params.load(); cb = a.deribit(C, "BTC"); q = pd.read_parquet(P / "data/raw/deribit_market/perp_1h.parquet").drop_duplicates("timestamp"); q.index = pd.to_datetime(q.timestamp, unit="ms", utc=True); D = [P / "data/raw/deribit_option_candles_weekly", P / "data/raw/deribit_option_candles_weekly_6d"]; R = {3: [], 12: [], 24: []}
for r in [r for r in a.inputs()[0] if r["kind"] == "매주" and r["week"] <= a.W0]:
    s = pd.concat([pd.read_parquet(f) for x in D if (f := x / f"{r['week']:%Y%m%d}.parquet").exists()]).drop_duplicates(["name", "ticks"]); s["t"] = pd.to_datetime(s.ticks, unit="ms", utc=True); t, e, k, X0, T0 = r["sale"], r["expiry"], r["K"], r["F0"], r["times"][0]
    s = s[(s.K == k) & (s.volume > 0) & (s.t < t) & (s.t >= t - 24 * HH)].copy(); F = q.close.reindex(s.t).to_numpy(); s["iv"] = [iv(p * f, f, k, (e - u - HH).total_seconds() / 31536000, 1 if c == "call" else -1) for p, f, u, c in zip(s.close, F, s.t, s.cp)]; s = s.dropna(subset=["iv"])
    for h in R:
        for hh in [x for x in (3, 6, 12, 24) if x >= h]:
            y = s[s.t >= t - hh * HH].groupby("cp").iv.median()
            if len(y) == 2: break
        cc, pp = price(X0, k, y["call"], T0, 1), price(X0, k, y["put"], T0, -1); Fw = k + cc - pp; R[h].append(a.btc(dict(r, sigma=iv(cc, Fw, k, T0, 1), prem=(cc / X0, pp / X0), U=r["X"] * (1 + (Fw / X0 - 1) * r["times"] / T0)), cb, C["slip_btc_week_sat"]))
for h, x in R.items(): print("BTC 시간 범위", h, b(x))
