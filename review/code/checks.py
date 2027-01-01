"""추가 점검: 만기일 실측, 제외 주, 정산값, 실제 체결 기준 매도 가격, 선도가격 대안, 구간 적중률."""
import math, re, sys
from pathlib import Path
import numpy as np, pandas as pd
import rebuild_btc as rb
D0 = Path(__file__).parent; P = rb.P; H, D = rb.H, rb.D; part = sys.argv[1]
if part == "k":
    import rebuild_k200 as rk
    A = pd.read_pickle(D0 / "k200_rebuilt.pkl"); W = A[(A.kind == "매주")]
    def codes(d):
        for b in rk.WD:
            q = rk.rd(b / f"{d:%Y%m%d}.parquet")
            if len(q): return q.ISU_NM.str.extract(r"위클리(M?\s*[CP]\s*\d{4}W\d)")[0].str.replace(r"[CP]\s*", "", regex=True).str.strip().value_counts().to_dict()
        return "빈 파일/없음"
    print("제외 주의 위클리 원자료 종목코드")
    for a, b in (("2023-09-25", "2023-10-06"), ("2024-09-11", "2024-09-20"), ("2025-01-16", "2025-01-31"), ("2025-09-25", "2025-10-13"), ("2026-02-12", "2026-02-20")):
        for d in pd.date_range(a, b):
            if rk.tday(d): print(f"{d:%Y-%m-%d %a}", codes(d))
    bad = []; n = 0
    for r in W[W.why.isna()].itertuples():
        k = (r.th.day - 1) // 7 + 1; nx = r.e + rk.ONE
        if nx > pd.Timestamp("2026-12-29"): continue
        while not rk.tday(nx): nx += rk.ONE
        a, b = rk.opts(r.e, k == 2, r.th.year, r.th.month, k), rk.opts(nx, k == 2, r.th.year, r.th.month, k); n += 1
        if not len(a) or len(b): bad.append((r.key, r.e.date(), len(a), len(b)))
    print("만기일 실측(만기일에 종목 있고 다음 거래일에 없음): 검사", n, "어긋남", bad)
    # 선도가격을 옵션 대신 선물로 바꿨을 때
    R = []
    for r in A[A.why.isna()].itertuples():
        ds = [d for d in pd.date_range(r.t, r.e) if rk.tday(d)]; Z = [rk.fut(d) for d in ds]; S = [z[1] for z in Z]; f = [z[0][r.ym][0] for z in Z]; fc = [z[0][r.ym][1] for z in Z]
        if r.lastfut: f[-1] = S[-1]
        T0 = (r.e - r.t).days / 365; rec = r.c + r.p; lo, hi = 1e-3, 5.
        for _ in range(80):
            m = (lo + hi) / 2
            if rb.bs(f[0], r.K, m, T0, True) + rb.bs(f[0], r.K, m, T0, False) < rec: lo = m
            else: hi = m
        q = h = c = 0.
        for i in range(len(ds) - 1):
            x = lo * math.sqrt((r.e - ds[i]).days / 365); w = 2 * rb.Phi(math.log(f[i] / r.K) / x + x / 2) - 1; c += abs(w - q) * (f[i] * .00002 + .025); q = w; h += q * (f[i + 1] - f[i])
        c += abs(q) * (f[-1] * .00002 + .025)
        R.append(dict(kind=r.kind, key=r.key, vol=r.vol, net=r.net, alt=(rec - abs(S[-1] - r.K) + h - c) / rec - .0015 - r.slip, gap=r.K + r.c - r.p - f[0], setcl=max(abs(a - b) for a, b in zip(f[:-1], fc[:-1]))))
    R = pd.DataFrame(R); R = R[(R.kind == "매월") | (R.key <= "2025-12-26")]; print("선물 기준 선도가격으로 바꿈"); print(R.groupby("kind")[["net", "alt"]].mean().round(5)); print("선물 정산가-종가 최대차", R.setcl.max())
    w = R[R.kind == "매주"]
    for v in (1, 10, 100, 1000): print("매주 콜·풋 최소 거래량 >=", v, int((w.vol >= v).sum()), round(w[w.vol >= v].net.mean(), 5))
    print("거래량<100 연도별", w[w.vol < 100].key.str[:4].value_counts().to_dict())
    o = rk.opts(pd.Timestamp("2021-07-15"), True, 2021, 8, 2); print("2021-08 매도일", A[(A.kind == "매월") & (A.key == "2021-08")].t.tolist())
    t = A[(A.kind == "매월") & (A.key == "2021-08")].t.iloc[0]; o = rk.opts(t, True, 2021, 8, 2); print(sorted([(k, o[(k, True)][0], o[(k, False)][0], o[(k, True)][0] - o[(k, False)][0]) for k, c in o if c and (k, False) in o and abs(o[(k, True)][0] - o[(k, False)][0]) < 4]))
if part == "b":
    T = P / "data/raw/deribit_trades"; X = pd.read_csv(D0 / "btc_rebuilt.csv"); L = []; S = []
    for r in X.itertuples():
        n = 6 if r.kind == "매주" else 28; t = r.e - n * D; d = pd.Timestamp(t, unit="ms"); f = T / f"{d:%Y%m%d}.parquet"; g = T / f"{pd.Timestamp(r.e, unit='ms'):%Y%m%d}.parquet"
        if r.kind == "매주" and g.exists():
            q = pd.read_parquet(g, columns=["timestamp", "index_price"]); q = q[(q.timestamp >= r.e - H // 2) & (q.timestamp < r.e)]
            if len(q): q = q.assign(m=q.timestamp // 60000).groupby("m").index_price.last(); S.append(q.mean() / r.ST - 1)
        if not f.exists(): continue
        q = pd.read_parquet(f); ex = pd.Timestamp(r.e, unit="ms"); v = {}
        for c in "CP":
            z = q[(q.instrument_name == f"BTC-{ex.day}{ex:%b%y}-{int(r.K)}-{c}".upper()) & (q.timestamp >= t - H) & (q.timestamp < t + H)]
            if not len(z): break
            z = z.assign(gap=(z.timestamp - t).abs()).sort_values("gap").iloc[0]; s = rb.ivol(z.mark_price * z.index_price, z.index_price, r.K, (r.e - z.timestamp) / rb.Y, c == "C"); v[c] = rb.bs(r.s0, r.K, s, n / 365, c == "C") / r.s0
        if len(v) == 2 and all(x == x for x in v.values()):
            o = rb.one(r.kind, r.e, prem=(v["C"], v["P"])); L.append(dict(kind=r.kind, key=r.key, prem=(v["C"] + v["P"]) / (r.c + r.p) - 1, net=r.net, net_mark=o["net"], gross=r.gross, gross_mark=o["gross"]))
    L = pd.DataFrame(L); print("이론가(매도 시각 앞뒤 1시간)로 바꾼 매도 가격", L.groupby("kind").agg(n=("net", "size"), 가격차평균=("prem", "mean"), 중앙=("prem", "median"), net=("net", "mean"), net_mark=("net_mark", "mean"), g=("gross", "mean"), gm=("gross_mark", "mean")).round(4).to_string())
    S = np.array(S); print("정산값 vs 체결 기록 지수의 30분 평균: 건", len(S), "평균", S.mean(), "최대", np.abs(S).max())
    w = X[(X.kind == "매주") & (X.key <= "2025-12-26")]; print("시간 범위 바꿈(매주 평균)", {k: round(np.mean([rb.one("매주", e, wins=v)["net"] for e in w.e]), 5) for k, v in {"3h": (3, 6, 12, 24), "24h": (24,)}.items()})
if part == "s":
    sys.path.insert(0, str(P / "scripts")); from analyze import boot       # 통계 함수만 점검(기존 파일은 읽기만)
    T = pd.read_parquet(P / "data/processed/pnl_v1.parquet"); T = T[(T["var"] == "기본") & (T.kind == "매주") & (T.key <= "2025-12-26")]; rng = np.random.default_rng(3)
    for mk in ("BTC", "K200"):
        x = T[T.mk == mk].sort_values("key").ret.to_numpy(); y = x - x.mean(); hit = []; low = []
        for i in range(400): s = rng.choice(y, len(y)); m, lo, hi, p = boot(s, 4, 800, i); hit.append(lo <= 0 <= hi); low.append(p < .05)
        print(mk, "실제 분포(비대칭)에서 95% 구간 적중률", np.mean(hit), "p<.05 비율", np.mean(low), "왜도", pd.Series(x).skew(), "sd", x.std(ddof=1), "80% 검정력 최소 평균", 2.8 * x.std(ddof=1) / len(x)**.5)
    a = T.pivot(index="key", columns="mk", values="ret"); print("짝", len(a.dropna()), a[a.K200.isna()].index.tolist(), "상관", a.corr().iloc[0, 1])
