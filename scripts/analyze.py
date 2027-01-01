"""본 분석. docs/rules_v1.md와 docs/costs_v1.json의 해시가 docs/rules_v1.sha256과 같을 때만 손익을 계산한다.
사용: python analyze.py            본 분석
      python analyze.py --selftest  통계 함수 점검(가짜 숫자만)"""
import hashlib, json, pickle, sys
from pathlib import Path
import numpy as np, pandas as pd
from engine import btc, k200
P = Path(__file__).resolve().parents[1]; O = P / "data/processed"; DOC = P / "docs"; NB = 10000

def se_nw(x, L=3):
    n = x.shape[-1]; e = x - x.mean(-1, keepdims=True); v = (e * e).sum(-1)
    for k in range(1, L + 1): v = v + 2 * (1 - k / (L + 1)) * (e[..., k:] * e[..., :-k]).sum(-1)
    return np.sqrt(np.maximum(v, 1e-12)) / n
def boot(x, block, nb=NB, seed=20261230):
    """정상 부트스트랩(평균 묶음 길이 block), t형: 재표본마다 (평균 차이 / 뉴이-웨스트 표준오차)의 분포로 95% 구간과 양쪽 p값을 구한다."""
    x = np.asarray(x, float); n = len(x); r = np.random.default_rng(seed); idx = np.empty((nb, n), int); idx[:, 0] = r.integers(n, size=nb); new = r.random((nb, n)) < 1 / block; st = r.integers(n, size=(nb, n))
    for j in range(1, n): idx[:, j] = np.where(new[:, j], st[:, j], (idx[:, j - 1] + 1) % n)
    X = x[idx]; m = x.mean(); S = se_nw(x); t = (X.mean(1) - m) / se_nw(X); q1, q2 = np.quantile(t, [.025, .975])
    return m, m - q2 * S, m - q1 * S, (1 + (np.abs(t) >= abs(m / S)).sum()) / (nb + 1)
def holm(p):
    o = np.argsort(p); q = np.empty(len(p)); c = 0
    for i, j in enumerate(o): c = max(c, (len(p) - i) * p[j]); q[j] = min(c, 1)
    return q
def summ(x, block, per):
    m, lo, hi, p = boot(x, block); x = np.asarray(x); lo13, hi13 = boot(x, 13)[1:3]; cum = np.cumsum(x); dd = (cum - np.maximum.accumulate(np.r_[0, cum])[1:]).min()
    return dict(n=len(x), mean=m, lo=lo, hi=hi, p=p, lo13=lo13, hi13=hi13, sd=x.std(ddof=1), sharpe=m / x.std(ddof=1) * np.sqrt(per), win=(x > 0).mean(), worst=x.min(), tail5=np.sort(x)[:max(1, int(np.ceil(.05 * len(x))))].mean(), maxdd=dd, ex_worst=np.sort(x)[1:].mean())

def tick(p, d): return .05 if p >= (3 if d < pd.Timestamp("2015-07-20") else 10) else .01
def pnl_btc(r, c, h8=None, sgx=1.0):
    X, U, t, f = r["X"], r["U"], r["times"], r["funding"]
    if h8 is not None: X, U, t, f = h8(r)
    slip = c["slip_week"] if r["kind"] == "매주" else c["slip_month"]
    return btc(X, X, t, r["K"], r["sigma"] * sgx, r["prem"], r["settle"], f, c["btc_opt"], c["btc_cap"], c["btc_set"], c["btc_perp"], slip, U=U)
def pnl_k(r, c, sgx=1.0):
    d = pd.Timestamp(r["sale"]); so = np.mean([tick(p, d) for p in r["prem"]]) * c["k_ticks"]; return k200(r["U"], r["fut"], r["times"], r["K"], r["sigma"] * sgx, r["prem"], r["settle"], c["k_opt"], c["k_fut"], so, .05 * c["k_ticks"])

def selftest():
    r = np.random.default_rng(1); hit = rej = 0
    for i in range(400):
        e = r.standard_normal(301); x = .3 * (e[1:] + .2 * e[:-1]); m, lo, hi, p = boot(x, 4, 800, i); hit += lo <= 0 <= hi; rej += p < .05
    print(f"참 평균 0일 때 95% 구간 적중 {hit/4:.1f}%, 5% 수준 기각 {rej/4:.1f}%"); print("홀름", holm(np.array([.01, .04, .03])), "기대 [.03 .06 .06]"); print("호가", tick(5, pd.Timestamp("2015-07-17")), tick(5, pd.Timestamp("2015-07-20")), tick(10, pd.Timestamp("2020-01-01")))

def main():
    want = (DOC / "rules_v1.sha256").read_text().split(); got = [hashlib.sha256((DOC / f).read_bytes()).hexdigest() for f in ("rules_v1.md", "costs_v1.json")]
    if want != got: sys.exit("규칙 해시가 다름: 손익을 계산하지 않음")
    C = json.loads((DOC / "costs_v1.json").read_text(encoding="utf-8")); B, K = (pickle.load(open(O / f"inputs_{n}.pkl", "rb")) for n in ("btc", "k200"))
    perp = pd.read_parquet(P / "data/raw/deribit_market/perp_1h.parquet").drop_duplicates("timestamp"); perp.index = pd.to_datetime(perp.timestamp, unit="ms", utc=True)
    fd = pd.read_parquet(P / "data/raw/deribit_market/funding_1h.parquet").drop_duplicates("timestamp"); fd.index = pd.to_datetime(fd.timestamp, unit="ms", utc=True)
    def h8(r):
        n = round(r["times"][0] * 365) * 3; ts = [r["sale"] + pd.Timedelta(hours=8 * i) for i in range(n + 1)]; X = perp.open.reindex(ts).to_numpy(float); t = np.arange(n, -1, -1) / 1095
        return X, X * (1 + (r["Fw"] / r["X"][0] - 1) * t / t[0]), t, np.array([fd.interest_1h[(fd.index > a) & (fd.index <= b)].sum() for a, b in zip(ts[:-1], ts[1:])])
    var = {"기본": ("base", {}, {}), "비용 0": ("zero", {}, {}), "비용 낮음": ("low", {}, {}), "비용 높음": ("high", {}, {}), "비트코인 8시간 헤지": ("base", dict(h8=h8), {}), "헤지 변동성 +20%": ("base", dict(sgx=1.2), dict(sgx=1.2)), "헤지 변동성 -20%": ("base", dict(sgx=.8), dict(sgx=.8))}
    T = []
    for v, (lv, kb, kk) in var.items():
        for mk, L, fn, kw in (("BTC", B, pnl_btc, kb), ("K200", K, pnl_k, kk)):
            for r in L:
                q = fn(r, C[lv], **kw); wk = pd.Timestamp(r["week"]) + pd.Timedelta(days=1 if mk == "K200" and r["kind"] == "매주" else 0); T.append(dict(var=v, mk=mk, kind=r["kind"], key=f"{wk:%Y-%m-%d}" if r["kind"] == "매주" else f"{wk:%Y-%m}", ret=q["net"] / q["recv"], gross=q["gross"] / q["recv"], recv=q["recv"] / r["X"][0], sigma=r["sigma"], vol0=min(r.get("vol", (1, 1))) == 0))
    T = pd.DataFrame(T); T.to_parquet(O / "pnl_v1.parquet", index=False); S = []
    def add(v, kind, lab, a, b):
        blk, per = (4, 52) if kind == "매주" else (3, 12)
        for nm, s, y in (("BTC", T[(T["var"] == v) & (T.mk == "BTC") & (T.kind == kind)], "x"), ("K200", T[(T["var"] == v) & (T.mk == "K200") & (T.kind == kind)], "x")):
            s = s[(s.key >= a) & (s.key <= b)].sort_values("key"); S.append(dict(var=v, kind=kind, sample=lab, what=nm, **summ(s.ret, blk, per)))
        x = T[(T["var"] == v) & (T.kind == kind) & (T.key >= a) & (T.key <= b)].pivot(index="key", columns="mk", values="ret").dropna(); S.append(dict(var=v, kind=kind, sample=lab, what="차이", **summ(x.BTC - x.K200, blk, per)))
    for v in var: add(v, "매주", "주 분석 2020-03~2025-12", "2020-03-06", "2025-12-26"); add(v, "매월", "매월 2020-03~2026-12", "2020-03", "2026-12")
    for lab, a, b in (("2020-03~2023-12", "2020-03-06", "2023-12-31"), ("2024-01~2025-12", "2024-01-01", "2025-12-26"), ("2026", "2026-01-01", "2026-12-31")): add("기본", "매주", lab, a, b)
    x = T[(T["var"] == "기본") & (T.mk == "K200") & (T.kind == "매월")].sort_values("key"); S.append(dict(var="기본", kind="매월", sample="2010-01~2026-12", what="K200", **summ(x.ret, 3, 12)))
    x = T[(T["var"] == "기본") & (T.mk == "K200") & (T.kind == "매주") & (T.key <= "2025-12-26") & ~T.vol0].sort_values("key"); S.append(dict(var="기본", kind="매주", sample="거래 0 제외", what="K200", **summ(x.ret, 4, 52)))
    S = pd.DataFrame(S); m = (S["var"] == "기본") & (S["sample"].str.startswith("주 분석")); S.loc[m, "p_holm"] = holm(S[m].p.to_numpy()); S.to_csv(O / "summary_v1.csv", index=False, encoding="utf-8-sig"); print(S.round(4).to_string())
if __name__ == "__main__": selftest() if "--selftest" in sys.argv else main()
