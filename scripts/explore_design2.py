"""탐색: 금요일(만기 7일 전) 매도를 본 분석 계산기(engine.btc)로 계산해 토요일과 짝지어 비교한다."""
import io, contextlib
import numpy as np, pandas as pd
src = open(__file__.replace("explore_design2", "explore_design"), encoding="utf-8").read().split("def run(")[0]; exec(src)
from engine import btc
def full(r, zero=False, slip=.015, days=None):
    n = round((r["expiry"] - r["sale"]) / (24 * H)); ts = [r["sale"] + pd.Timedelta(days=i) for i in range(n + 1)]; X = q.open.reindex(ts).to_numpy(float); t = np.arange(n, -1, -1) / 365; fu = np.array([f.interest_1h[(f.index > a) & (f.index <= b)].sum() for a, b in zip(ts[:-1], ts[1:])])
    k = dict(funding=None) if zero else dict(funding=fu, fee_opt=c["btc_opt"], cap=c["btc_cap"], fee_set=c["btc_set"], fee_fut=c["btc_perp"], slip=slip); o = btc(X, X, t, r["K"], r["sigma"], r["prem"], r["settle"], U=X * (1 + (r["Fw"] / X[0] - 1) * t / t[0]), **k); return o["net"] / o["recv"]
G = [fri(r) for r in B]; s = lambda n, x: print(n, "평균 {:+.2f}% 구간 {:+.1f} ~ {:+.1f}".format(*[v * 100 for v in boot(x, 4)[:3]]), "p %.3f" % boot(x, 4)[3], "표준편차 %.0f%%" % (np.std(x, ddof=1) * 100), "샤프 %.2f" % (np.mean(x) / np.std(x, ddof=1) * 52**.5))
a0, a1 = np.array([full(r, True) for r in B]), np.array([full(r) for r in B]); b0, b1 = np.array([full(r, True) for r in G]), np.array([full(r) for r in G])
s("토요일 비용 전", a0); s("토요일 비용 뒤", a1); s("금요일 비용 전", b0); s("금요일 비용 뒤", b1); s("금-토 비용 뒤 차이", b1 - a1); y = np.array([r["week"].year for r in B]); print({int(k): (round(a1[y == k].mean() * 100, 1), round(b1[y == k].mean() * 100, 1)) for k in np.unique(y)})
m = y <= 2023; s("금요일 비용 뒤 2020~2023", b1[m]); s("금요일 비용 뒤 2024~2025", b1[~m])
print("내재변동성 평균 토", np.mean([r["sigma"] for r in B]).round(3), "금", np.mean([r["sigma"] for r in G]).round(3))
