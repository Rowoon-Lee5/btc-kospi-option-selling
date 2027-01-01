"""공개 분석 LeonB1501/crypto-variance-risk-premium(커밋 d5a8ec6, 2026-12-20)의 발표값 재현. 공개 코드는 실행하지 않고 방법 설명대로 따로 계산한다.
발표값 재현과 계산기 대조가 목적이며, 우리 규칙(실제 옵션 가격, 6일·28일)의 손익은 계산하지 않는다."""
from pathlib import Path
import numpy as np, pandas as pd
from engine import btc, price
P = Path(__file__).resolve().parents[1]; D = P / "data/raw/deribit_market"; H = 720
f = pd.read_parquet(D / "funding_1h.parquet").drop_duplicates("timestamp"); f.index = pd.to_datetime(f.timestamp, unit="ms", utc=True)
v = pd.read_parquet(D / "dvol_1h.parquet").drop_duplicates("timestamp"); v.index = pd.to_datetime(v.timestamp, unit="ms", utc=True) + pd.Timedelta(hours=1)
h = pd.DataFrame({"S": f.index_price, "f": f.interest_1h}).sort_index().asfreq("1h").join(v.close.rename("iv")); h = h[(h.index >= "2021-03-24") & (h.index <= "2026-12-20 00:00")]
def nw(x, L=30):
    x = np.asarray(x, float); n = len(x); e = x - x.mean(); s = e @ e + 2 * sum((1 - k / (L + 1)) * (e[k:] @ e[:-k]) for k in range(1, L + 1)); return x.mean(), x.mean() / np.sqrt(s / n**2)
out = []
def show(name, got, pub, tol): ok = abs(got - pub) <= tol; out.append((name, got, pub, ok)); print(f"{'맞음' if ok else '다름'} {name}: 재현 {got:.2f} / 발표 {pub}")
r2 = np.log(h.S).diff()**2; tr = r2.rolling(H, min_periods=H).sum() * 8760 / H; q = pd.DataFrame({"iv": h.iv / 100, "rv": tr.shift(-H), "tr": tr}); q = q[q.index.hour == 0].dropna()
x = 100 * (q.iv**2 - q.rv) / (2 * q.iv); m, t = nw(x); print("분산 매도 표본", q.index[0].date(), q.index[-1].date(), len(q), "(발표 2,037일)")
show("분산 매도 평균(포인트)", m, 5.2, 1.0); show("t값", t, 3.6, .3); show("내재가 높았던 날 비율(%)", 100 * (q.iv**2 > q.rv).mean(), 73, 1); show("최악(포인트)", x.min(), -76.5, 1)
for y, p in zip(range(2021, 2027), (13.36, 9.23, 5.94, 5.05, 2.74, -3.84)): show(f"{y}년 평균", x[x.index.year == y].mean(), p, .3)
S, F, V = h.S.to_numpy(), h.f.fillna(0).to_numpy(), h.iv.to_numpy(); st = [i for i in np.flatnonzero((h.index.hour == 0) & ~np.isnan(V)) if i + H < len(S) and not np.isnan(S[i:i + H + 1]).any()]
def run(step, cut, cost):
    R = []
    for i in st:
        s0 = S[i]; sg = max((V[i] - cut) / 100, .01); j = np.arange(0, H + 1, step); X = S[i + j]; T = (H - j) / 8760; p = price(s0, s0, sg, H / 8760, 1) / s0
        fu = [sum(F[i + a + 1:i + b + 1] * S[i + a:i + b]) / S[i + a] for a, b in zip(j[:-1], j[1:])]
        k = dict(funding=fu, fee_opt=.0003, cap=.125, fee_set=.00015, fee_fut=.0005) if cost else {}
        d = 0.5 * sg * np.sqrt(H / 8760); vega = 2 * s0 * np.exp(-d * d / 2) / np.sqrt(2 * np.pi) * np.sqrt(H / 8760) / 100
        R.append(btc(X, X, T, s0, sg, (p, p), X[-1], **k)["net"] / vega)
    return np.array(R)
print("스트래들 표본", len(st), "(발표 2,067일)")
a = run(24, 3.3, True); m, t = nw(a); show("비용 뒤 24시간 헤지(포인트)", m, 4.29, .3); show("  t값", t, 2.79, .2); show("  표준편차", a.std(ddof=1), 18.18, .3)
a = run(8, 3.3, True); m, t = nw(a); show("비용 뒤 8시간 헤지(포인트)", m, 5.49, .3); show("  t값", t, 3.98, .2); show("  표준편차", a.std(ddof=1), 15.64, .3)
pd.DataFrame(out, columns=["항목", "재현", "발표", "맞음"]).to_csv(P / "data/processed/reproduce_leonb1501.csv", index=False, encoding="utf-8-sig"); print("맞음", sum(o[3] for o in out), "/", len(out))
