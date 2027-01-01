"""독립 재계산(코스피200): 원자료에서 바로. engine/build_inputs/els_sim/wkopt 를 쓰지 않는다."""
import math, re, pickle
from pathlib import Path
import numpy as np, pandas as pd
from rebuild_btc import bs, ivol, Phi
P = Path(__file__).resolve().parents[2]; G = P.parent
E = G / "els-hedge-sim/data/raw/krx_deriv"; WD = [G / "weekly-option-expiry/data/raw/krx_deriv/KRDRVOPWKI", E / "KRDRVOPWKI"]
def f_(x):
    x = str(x).replace(",", "").strip()
    try: return float(x)
    except ValueError: return float("nan")
C = {}
def rd(p):
    if p not in C: C[p] = pd.read_parquet(p) if p.exists() else pd.DataFrame()
    return C[p]
def tday(d): return len(rd(E / "KRDRVFUK2I" / f"{d:%Y%m%d}.parquet")) > 0
ONE = pd.Timedelta(days=1)
def back(d):
    while not tday(d): d -= ONE
    return d
def nth_thu(y, m, n):
    d = pd.Timestamp(y, m, 1)
    while d.dayofweek != 3: d += ONE
    return d + (n - 1) * 7 * ONE
def fut(d):
    o, sp = {}, None
    for r in rd(E / "KRDRVFUK2I" / f"{d:%Y%m%d}.parquet").itertuples():
        m = re.fullmatch(r"\S+(?: 200)?\s*F\s*(\d{4,6})\s*\(주간\)", r.ISU_NM.strip())
        if m: o[m[1] if len(m[1]) == 6 else "20" + m[1]] = f_(r.SETL_PRC), f_(r.TDD_CLSPRC); sp = f_(r.SPOT_PRC)
    return o, sp
def opts(d, monthly, y, m, n):
    o = {}; src = [E / "KRDRVOPK2I"] if monthly else WD
    for b in src:
        q = rd(b / f"{d:%Y%m%d}.parquet")
        if len(q): break
    for r in q.itertuples():
        nm = r.ISU_NM
        if "주간" not in nm: continue
        if monthly: g = re.search(r"200\s*(C|P|콜옵션|풋옵션)\s*(\d{4,6})\s+([\d.,]+)", nm); ok = g and g[2][-4:] == f"{y % 100:02d}{m:02d}"
        else: g = re.search(r"위클리\s*(C|P)\s*(\d{4}W\d)\s+([\d.,]+)", nm); ok = g and g[2] == f"{y % 100:02d}{m:02d}W{n}"
        if ok: o[(f_(g[3]), g[1] in ("C", "콜옵션"))] = f_(r.SETL_PRC), f_(r.TDD_CLSPRC), f_(r.ACC_TRDVOL), f_(r.SPOT_PRC)
    return o
def one(kind, y, m, n, lastday, close=False, fclose=False):
    th = nth_thu(y, m, n); e = back(th); wk = e + (3 - e.dayofweek) * ONE
    if kind == "매주":
        t = wk - 6 * ONE
        while not tday(t): t += ONE
    else: t = back(e - 28 * ONE)
    base = dict(kind=kind, th=th, e=e, t=t, key=f"{wk + ONE:%Y-%m-%d}" if kind == "매주" else f"{y}-{m:02d}")
    if (e - t).days <= 1: return {**base, "why": "1일"}
    o = opts(t, n == 2, y, m, n); j = 1 if close else 0
    ks = [k for k, c in o if c and (k, False) in o and o[(k, True)][j] > 0 and o[(k, False)][j] > 0]
    if not ks: return {**base, "why": "가격 없음"}
    K = min(sorted(ks), key=lambda k: abs(round(o[(k, True)][j] - o[(k, False)][j], 6))); c, p = o[(K, True)][j], o[(K, False)][j]; F0 = K + c - p; T0 = (e - t).days / 365; sg = ivol(c, F0, K, T0, True); rec = c + p
    qy, qm = e.year, (e.month + 2) // 3 * 3
    if nth_thu(qy, qm, 2) < e and back(nth_thu(qy, qm, 2)) < e: qy, qm = (qy, qm + 3) if qm < 12 else (qy + 1, 3)
    ym = f"{qy}{qm:02d}"; same = nth_thu(qy, qm, 2) <= lastday and back(nth_thu(qy, qm, 2)) == e
    ds = [d for d in pd.date_range(t, e) if tday(d)]; Z = [fut(d) for d in ds]; S = [z[1] for z in Z]; f = [z[0].get(ym, (np.nan,) * 2)[1 if fclose else 0] for z in Z]
    if same: f[-1] = S[-1]
    b = F0 / S[0] - 1; hedge = turn = 0.; q = fc = 0.
    for i in range(len(ds) - 1):
        r = (e - ds[i]).days / 365; F = S[i] * (1 + b * r / T0); x = sg * math.sqrt(r); w = (2 * Phi(math.log(F / K) / x + x / 2) - 1) * F / f[i]; fc += abs(w - q) * (f[i] * .00002 + .025); q = w; hedge += q * (f[i + 1] - f[i])
    last = abs(q) * (f[-1] * .00002 + .025); fc += last
    tk = lambda p: .05 if p >= (3 if t < pd.Timestamp("2015-07-20") else 10) else .01
    slip = .5 * (tk(c) + tk(p)); g = rec - abs(S[-1] - K) + hedge
    return {**base, "K": K, "c": c, "p": p, "cc": o[(K, True)][1], "pc": o[(K, False)][1], "vol": min(o[(K, True)][2], o[(K, False)][2]), "sg": sg, "ym": ym, "ST": S[-1], "S0": S[0], "gross": g / rec, "fee": .0015, "slip": slip / rec, "fcost": fc / rec, "lastfut": last / rec if same else 0, "net": (g - .0015 * rec - slip - fc) / rec, "days": len(ds) - 1, "nstk": len(ks), "nanf": np.isnan(f).any(), "tdist": sum(o[(K, x)][0] for x in (True, False)) }
def jobs():
    for th in pd.date_range("2020-03-05", "2026-12-24", freq="W-THU"): yield "매주", th.year, th.month, (th.day - 1) // 7 + 1
    for m in pd.date_range("2010-01-01", "2026-12-01", freq="MS"): yield "매월", m.year, m.month, 2
if __name__ == "__main__":
    LAST = pd.Timestamp("2026-12-29"); A = pd.DataFrame([one(*j, LAST) for j in jobs()]); A.to_pickle(Path(__file__).parent / "k200_rebuilt.pkl")
    print("제외"); print(A[A.why.notna()][["kind", "th", "e", "t", "why"]].to_string()); A = A[A.why.isna()]
    T = pd.read_parquet(P / "data/processed/pnl_v1.parquet"); T = T[(T["var"] == "기본") & (T.mk == "K200")]
    m = A.merge(T[["kind", "key", "ret", "gross", "vol0"]], on=["kind", "key"], how="outer", suffixes=("", "_e"), indicator=True); m["d"] = (m.net - m.ret).abs()
    print("짝", m._merge.value_counts().to_dict(), "순손익 최대차", m.d.max(), "0.001 초과", int((m.d > .001).sum())); print(m[m.d > .001][["kind", "key", "K", "c", "p", "sg", "net", "ret"]].to_string())
    print(m[m.key.isin(["2024-08-09"]) | (m.index % 45 == 7)][["kind", "key", "t", "e", "K", "sg", "ym", "net", "ret"]].round(5).to_string())
    q = m[(m.kind == "매월") | (m.key <= "2025-12-26")]
    for k, g in q.groupby("kind"): print(k, len(g), g[["gross", "fee", "slip", "fcost", "lastfut", "net"]].mean().round(5).to_dict())
    print("최악"); print(q.sort_values("net").head(8)[["kind", "key", "t", "K", "c", "p", "cc", "pc", "vol", "ST", "sg", "gross", "net"]].to_string())
    print("거래0(2025까지 매주)"); print(q[(q.kind == "매주") & q.vol0][["key", "t", "K", "c", "p", "cc", "pc", "vol", "sg", "net"]].to_string())
    q = q.assign(prem_close=(q.cc + q.pc) / (q.c + q.p) - 1); print("종가합/정산가합-1"); print(q[q.vol > 0].groupby("kind").prem_close.describe().round(4).to_string())
    print("날짜 간격(매주)", q[q.kind == "매주"].assign(g=lambda x: (x.e - x.t).dt.days).g.value_counts().to_dict())
