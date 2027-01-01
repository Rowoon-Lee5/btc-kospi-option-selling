"""3차 결과 검산: analyze_v3.py의 계산 함수를 쓰지 않고 현금 장부로 다시 구한다. 비용 값은 costs_v3.json을 직접 읽는다."""
import json, math, pickle
from pathlib import Path
from statistics import NormalDist
import numpy as np, pandas as pd
import verify_v2 as V
P = Path(__file__).resolve().parents[1]; N = NormalDist().cdf; C = {k: v["value"] for k, v in json.loads((P / "docs/params/costs_v3.json").read_text(encoding="utf-8")).items()}; H = 3600000
def rate(name, t):
    out = None
    for s, v in C[name]:
        if pd.Timestamp(s).timestamp() * 1000 <= t: out = v
    return out
def d2(F, K, s, T): v = s * math.sqrt(T); return 2 * N(math.log(F / K) / v + v / 2) - 1
def ledger(px, fund, t0, hours, step, K, s, F0, prem, S, cur, slip, band):
    """t0부터 step시간마다 헤지를 확인하는 달러 장부. prem은 달러."""
    usd = sum(prem) * (1 - slip) - sum(min(rate("deribit_option", t0) * px[t0], C["deribit_cap"] * x) for x in prem); pos = 0.0; ht = C[cur + "_perp_halftick"]
    for i in range(0, hours, step):
        t, u = t0 + i * H, t0 + (i + step) * H; x, y = px[t], px[u]; F = x * (1 + (F0 / px[t0] - 1) * (hours - i) / hours); d = d2(F, K, s, (hours - i) / 8760)
        if band is None or i == 0 or abs(d - pos / x) > band: z = d * F; usd -= abs(z - pos) * (rate(cur + "_perp_taker", t) + ht / x); pos = z
        usd += pos * (y - x) / x - pos * sum(fund.get(t + j * H, 0.0) for j in range(1, step + 1))
    e = t0 + hours * H; pay = abs(S - K); usd -= abs(pos) * (rate(cur + "_perp_taker", e) + ht / px[e]) + pay + min(rate("deribit_settle", e) * S, C["deribit_cap"] * pay); return usd / sum(prem)
A = pd.read_csv(P / "results/pnl_v3.csv", encoding="utf-8-sig").set_index(["시장", "주기", "만기"]).iloc[:, 0]; B, K = (pickle.load(open(P / f"data/processed/inputs_{n}.pkl", "rb")) for n in ("btc", "k200")); q, f, dl = V.series("deribit_market"); px, fu = q.open.to_dict(), f.to_dict(); E = {"BTC": [], "K200": []}
for r in B:
    t0 = int(r["sale"].timestamp() * 1000); n = round(r["times"][0] * 365); w = r["kind"] == "매주"; x = ledger(px, fu, t0, n * 24, 24, r["K"], r["sigma"], r["Fw"], [p * px[t0] for p in r["prem"]], dl[f"{r['week']:%Y-%m-%d}"], "btc", C["slip_btc_week_sat"] if w else C["slip_btc_month"], None); E["BTC"].append(abs(x - A["BTC", r["kind"], f"{r['week']:%Y-%m-%d}" if w else f"{r['week']:%Y-%m}"]))
for r in K:
    g, S, tm, k, s = r["fut"], r["X"], r["times"], r["K"], r["sigma"]; tk = lambda p: .05 if p >= (3 if r["sale"] < pd.Timestamp("2015-07-20") else 10) else .01; cash = sum(r["prem"]) * (1 - C["k_option"]) - sum(C["k_slip_ticks"] * tk(p) for p in r["prem"]); m = 0.0
    for i in range(len(tm) - 1): F = S[i] * (1 + (r["Fw"] / S[0] - 1) * tm[i] / tm[0]); z = d2(F, k, s, tm[i]) * F / g[i]; cash -= (z - m) * g[i] + abs(z - m) * (g[i] * C["k_future"] + .05 * C["k_slip_ticks"]); m = z
    cash += m * g[-1] - abs(m) * (g[-1] * C["k_future"] + .05 * C["k_slip_ticks"]) - abs(r["settle"] - k) * (1 + C["k_assign"]); wk = pd.Timestamp(r["week"]) + pd.Timedelta(days=1 if r["kind"] == "매주" else 0); E["K200"].append(abs(cash / sum(r["prem"]) - A["K200", r["kind"], f"{wk:%Y-%m-%d}" if r["kind"] == "매주" else f"{wk:%Y-%m}"]))
for k, e in E.items(): print(k, len(e), "최대 차이 %.6f" % max(e), "0.0001 넘는 건", sum(x > 1e-4 for x in e))
import analyze_v2 as v2      # 입력(행사가·변동성)만 가져온다. 이 입력은 verify_v2.py에서 따로 검산했다
Z = pd.read_csv(P / "results/pnl_v3_friday.csv", encoding="utf-8-sig", index_col=0, parse_dates=True)
for col, cur, days, sl in (("ETH_금", "eth", 7, "slip_eth_fri"), ("ETH_토", "eth", 6, "slip_eth_sat"), ("BTC_금", "btc", 7, "slip_btc_week_fri")):
    q, f, dl = V.series("eth_market" if cur == "eth" else "deribit_market"); px, fu = q.open.to_dict(), f.to_dict(); G, _ = v2.rows(cur.upper(), "2020-03-06", "2026-12-25", days); e = []
    for r in G: t0 = int((r["week"].tz_localize("UTC") + pd.Timedelta(hours=8 - 24 * days)).timestamp() * 1000); e.append(abs(ledger(px, fu, t0, 24 * days, 1, r["K"], r["sigma"], r["Fw"], [p * px[t0] for p in r["prem"]], dl[f"{r['week']:%Y-%m-%d}"], cur, C[sl], .1) - Z[col][r["week"]]))
    print(col, len(e), "최대 차이 %.6f" % max(e), "0.0001 넘는 건", sum(x > 1e-4 for x in e), flush=True)
