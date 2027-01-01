"""본 분석 결과 검산: engine.py를 쓰지 않고 다른 방식으로 다시 계산한다.
비트코인: 코인 장부(매일 코인 손익을 바로 달러로 바꿈). 코스피200: 누적 현금 장부. 내재·실현변동성 차이로도 방향을 확인한다."""
import json, math, pickle
from pathlib import Path
from statistics import NormalDist
import numpy as np, pandas as pd
P = Path(__file__).resolve().parents[1]; O = P / "data/processed"; N = NormalDist().cdf; C = json.loads((P / "docs/costs_v1.json").read_text(encoding="utf-8"))["base"]
T = pd.read_parquet(O / "pnl_v1.parquet"); T = T[T["var"] == "기본"]; B, K = (pickle.load(open(O / f"inputs_{n}.pkl", "rb")) for n in ("btc", "k200"))
perp = pd.read_parquet(P / "data/raw/deribit_market/perp_1h.parquet").drop_duplicates("timestamp"); perp.index = pd.to_datetime(perp.timestamp, unit="ms", utc=True); dl = pd.read_parquet(P / "data/raw/deribit_market/delivery.parquet"); dl.index = pd.to_datetime(dl.date)
fd = pd.read_parquet(P / "data/raw/deribit_market/funding_1h.parquet").drop_duplicates("timestamp"); fd.index = pd.to_datetime(fd.timestamp, unit="ms", utc=True)
def dlt(F, k, s, T): v = s * math.sqrt(T); return 2 * N(math.log(F / k) / v + v / 2) - 1
R = []
for r in B:
    n = round(r["times"][0] * 365); t = r["sale"]; px = [float(perp.at[t + pd.Timedelta(days=i), "open"]) for i in range(n + 1)]; ST = float(dl.at[r["week"], "delivery_price"]); k, s = r["K"], r["sigma"]; b0 = r["Fw"] / px[0] - 1
    usd = sum(r["prem"]) * px[0] * (1 - C["slip_week"]) - sum(min(C["btc_opt"], C["btc_cap"] * p) * px[0] for p in r["prem"]); con = 0.0
    for i in range(n):
        F = px[i] * (1 + b0 * (n - i) / n); w = F * dlt(F, k, s, (n - i) / 365); usd -= abs(w - con) * C["btc_perp"]; con = w; a, z = t + pd.Timedelta(days=i), t + pd.Timedelta(days=i + 1)
        coin = con / px[i] - con / px[i + 1]; usd += coin * px[i + 1] - con * float(fd.interest_1h[(fd.index > a) & (fd.index <= z)].sum())
    usd -= abs(con) * C["btc_perp"]; coin_pay = abs(ST - k) / ST; usd -= coin_pay * ST + min(C["btc_set"], C["btc_cap"] * coin_pay) * ST; h = perp.open[(perp.index >= t) & (perp.index <= r["expiry"])]; lr = np.diff(np.log(px)); R.append(("BTC", r["kind"], f"{r['week']:%Y-%m-%d}" if r["kind"] == "매주" else f"{r['week']:%Y-%m}", usd / (sum(r["prem"]) * px[0]), s, math.sqrt((lr**2).sum() / r["times"][0]), math.sqrt((np.diff(np.log(h))**2).sum() / r["times"][0])))
for r in K:
    f, S, tm, k, s = r["fut"], r["X"], r["times"], r["K"], r["sigma"]; b0 = r["Fw"] / S[0] - 1; tk = lambda p: .05 if p >= (3 if r["sale"] < pd.Timestamp("2015-07-20") else 10) else .01
    cash = sum(r["prem"]) * (1 - C["k_opt"]) - sum(.5 * tk(p) for p in r["prem"]); q = 0.0
    for i in range(len(tm) - 1): F = S[i] * (1 + b0 * tm[i] / tm[0]); w = dlt(F, k, s, tm[i]) * F / f[i]; cash -= (w - q) * f[i] + abs(w - q) * (f[i] * C["k_fut"] + .025); q = w
    cash += q * f[-1] - abs(q) * (f[-1] * C["k_fut"] + .025) - abs(r["settle"] - k); wk = pd.Timestamp(r["week"]) + pd.Timedelta(days=1 if r["kind"] == "매주" else 0); lr = np.diff(np.log(S)); rv = math.sqrt((lr**2).sum() / tm[0]); R.append(("K200", r["kind"], f"{wk:%Y-%m-%d}" if r["kind"] == "매주" else f"{wk:%Y-%m}", cash / sum(r["prem"]), s, rv, rv))
d = pd.DataFrame(R, columns=["mk", "kind", "key", "re", "iv", "rv", "rvh"]).merge(T[["mk", "kind", "key", "ret", "gross"]], on=["mk", "kind", "key"], how="outer", indicator=True); print("짝 안 맞음", int((d._merge != "both").sum()), "손익 비율 최대 차이", (d.re - d.ret).abs().max())
d["이론"] = 1 - d.rv / d.iv; m = d[(d.kind == "매월") | (d.key <= "2025-12-26")]
print(m.groupby(["mk", "kind"]).apply(lambda g: pd.Series({"건": len(g), "내재 평균": g.iv.mean(), "실현 평균(일별)": g.rv.mean(), "실현 평균(시간별)": g.rvh.mean(), "비용 전 평균": g.gross.mean(), "비용 전과 1-실현/내재 상관": g.gross.corr(g["이론"]), "실현>내재 비율": (g.rv > g.iv).mean()})).round(3).to_string())
for k in ("BTC", "K200"): x = m[(m.mk == k) & (m.kind == "매주")].sort_values("ret"); print(k, "최악 5주"); print(x[["key", "ret", "gross", "iv", "rv", "rvh"]].head(5).round(3).to_string())
x = m[(m.kind == "매주")].copy(); x["y"] = x.key.str[:4]; print(x.pivot_table(index="y", columns="mk", values=["gross", "ret"]).round(3).to_string())
