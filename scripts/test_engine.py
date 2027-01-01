"""계산기 검증(가짜 가격만 사용). 실제 자료의 손익은 계산하지 않는다."""
import sys
import numpy as np
from engine import price, iv, delta, btc, k200
rng = np.random.default_rng(20261230); ok = []
def chk(name, cond, msg=""): ok.append(bool(cond)); print("통과" if cond else "실패", name, msg)
e = max(abs(iv(price(100, K, s, T, c), 100, K, T, c) - s) for K in (90, 100, 110) for s in (.15, .6, 1.2) for T in (6/365, 28/365) for c in (1, -1) if price(100, K, s, T, c) - max((100 - K) * c, 0) > 1e-6)
chk("내재변동성 되돌리기", e < 1e-5, f"최대 오차 {e:.1e}")
h = 1e-3; num = sum(price(100 + h, 103, .6, .05, c) - price(100 - h, 103, .6, .05, c) for c in (1, -1)) / (2 * h)
chk("델타 = 가격의 기울기", abs(num - delta(100, 103, .6, .05)) < 1e-6)
def sim(kind, days, rv, imp, mu=0.0, N=int(sys.argv[1]) if len(sys.argv)>1 else 40000, X0=50000.0, K=50500.0):
    dt = 1 / 365; Z = rng.standard_normal((N // 2, days)); Z = np.vstack([Z, -Z]); P = X0 * np.exp(np.cumsum(np.c_[np.zeros(N), (mu - rv**2 / 2) * dt + rv * np.sqrt(dt) * Z], 1))
    t = np.arange(days, -1, -1) * dt; p = [price(X0, K, imp, days * dt, c) for c in (1, -1)]
    r = np.array([(btc(x, x, t, K, imp, [q / X0 for q in p], x[-1]) if kind == "btc" else k200(x, x, t, K, imp, p, x[-1]))["gross"] for x in P]) / sum(p)
    a = (r[:N // 2] + r[N // 2:]) / 2; th = 1 - sum(price(X0, K, rv, days * dt, c) for c in (1, -1)) / sum(p); return r.mean(), a.std() / np.sqrt(N // 2), th, r.std()
for kind in ("btc", "k200"):
    for days in (6, 28):
        rv = .6 if kind == "btc" else .2
        m, s, th, sd = sim(kind, days, rv, rv); chk(f"{kind} {days}일 내재=실현 → 평균 0", abs(m) < 3 * s, f"평균 {m:+.4f} 표준오차 {s:.4f} 한 번의 표준편차 {sd:.2f}")
        m, s, th, sd = sim(kind, days, rv, rv * 1.1); chk(f"{kind} {days}일 내재가 10% 높음 → 이론값", abs(m - th) < 3 * s, f"평균 {m:+.4f} 이론 {th:+.4f}")
m, s, th, sd = sim("btc", 28, .6, .6, mu=.5); print(f"참고: 연 50% 상승 추세 28일 평균 {m:+.4f} (표준오차 {s:.4f})")
# 손 계산: 이틀, 비용 포함
X = [100.0, 110.0, 121.0]; t = [2/365, 1/365, 0.0]; K = 100.0; sg = .6
r = btc(X, X, t, K, sg, [.02, .02], 121.0, funding=[.001, .002], fee_opt=.0003, cap=.125, fee_set=.00015, fee_fut=.0005, slip=.015)
d0, d1 = delta(100, K, sg, 2/365), delta(110, K, sg, 1/365); n0, n1 = 100 * d0, 110 * d1
g = 4 - 21 + d0 * 10 + d1 * 11; f = n0 * .001 + n1 * .002; c = 2 * .0003 * 100 + .015 * 4 + .00015 * 121 + .0005 * (n0 + abs(n1 - n0) + n1)
chk("비트코인 손 계산(수수료·자금조달)", abs(r["net"] - (g - f - c)) < 1e-9, f"{r['net']:.6f}")
r = btc(X, X, t, K, sg, [.001, .001], 121.0, fee_opt=.0003, cap=.125); chk("수수료 상한 12.5%", abs(r["cost"] - 2 * .000125 * 100) < 1e-12)
r = k200(X, X, t, K, sg, [2, 2], 121.0, fee_opt=.0015, fee_fut=.00002, slip_opt=.025, slip_fut=.025)
c = 4 * .0015 + .05 + d0 * (100 * .00002 + .025) + (d1 - d0) * (110 * .00002 + .025) + d1 * (121 * .00002 + .025)
chk("코스피200 손 계산", abs(r["net"] - (g - c)) < 1e-9, f"{r['net']:.6f}")
print("전체", sum(ok), "/", len(ok))
