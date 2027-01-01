"""독립 재계산(BTC): 원자료에서 바로. engine/build_inputs 를 쓰지 않는다."""
import math, sys
from pathlib import Path
import numpy as np, pandas as pd
P = Path(__file__).resolve().parents[2]; R = P / "data/raw"
Phi = lambda x: .5 * math.erfc(-x / math.sqrt(2))
def bs(F, K, s, T, c):
    a = s * math.sqrt(T); d = (math.log(F / K) + a * a / 2) / a
    v = F * Phi(d) - K * Phi(d - a)
    return v if c else v - F + K
def ivol(p, F, K, T, c):
    lo, hi = 1e-4, 20.
    if not (bs(F, K, lo, T, c) < p < bs(F, K, hi, T, c)): return float("nan")
    for _ in range(100):
        m = (lo + hi) / 2
        if bs(F, K, m, T, c) < p: lo = m
        else: hi = m
    return (lo + hi) / 2
H = 3600000; D = 24 * H; Y = 365 * D
def msi(d): return int((pd.Timestamp(d) - pd.Timestamp("1970-01-01")).total_seconds() * 1000)
pp = pd.read_parquet(R / "deribit_market/perp_1h.parquet").drop_duplicates("timestamp").set_index("timestamp")
fd = pd.read_parquet(R / "deribit_market/funding_1h.parquet").drop_duplicates("timestamp").set_index("timestamp")
dl = pd.read_parquet(R / "deribit_market/delivery.parquet").drop_duplicates("date").set_index("date").delivery_price; dl.index = [str(x)[:10] for x in dl.index]
po, pc, fr = pp.open.to_dict(), pp.close.to_dict(), fd.interest_1h.to_dict()
def raw(kind, e):
    d = pd.Timestamp(e, unit="ms")
    fs = [R / "deribit_option_candles_weekly" / f"{d:%Y%m%d}.parquet", R / "deribit_option_candles_weekly_6d" / f"{d:%Y%m%d}.parquet"] if kind == "매주" else [R / "deribit_option_candles" / f"{d:%Y-%m}.parquet"]
    z = pd.concat([pd.read_parquet(f) for f in fs if f.exists()])
    tag = f"BTC-{d.day}{d:%b%y}-".upper(); assert z.name.str.startswith(tag).all(), (tag, z.name.unique()[:3])   # 다른 만기 섞임 점검
    return z.drop_duplicates(["name", "ticks"])
def one(kind, e, wins=(12, 24), fshift=0, prem=None):
    n = 6 if kind == "매주" else 28; t = e - n * D; z = raw(kind, e); z = z[(z.volume > 0) & (z.ticks + H <= t) & (z.ticks >= t - 24 * H)]
    s0 = po[t]; best = None
    for K in sorted(z.K.unique(), key=lambda k: abs(k - s0)):
        for h in wins:
            y = z[(z.K == K) & (z.ticks >= t - h * H)]; v = {}
            for c in ("call", "put"):
                q = [ivol(p * pc[a], pc[a], K, (e - a - H) / Y, c == "call") for p, a in zip(y[y.cp == c].close, y[y.cp == c].ticks)]; q = [x for x in q if x == x]
                v[c] = float(np.median(q)) if q else float("nan")
            if all(x == x for x in v.values()): best = K, h, v; break
        if best: break
    K, h, v = best; T0 = n * D / Y; c0, p0 = bs(s0, K, v["call"], T0, True), bs(s0, K, v["put"], T0, False)
    if prem is not None: c0, p0 = prem[0] * s0, prem[1] * s0
    F0 = K + c0 - p0; sg = ivol(c0, F0, K, T0, True); b = F0 / s0 - 1; rec = c0 + p0; ST = dl[f"{pd.Timestamp(e, unit='ms'):%Y-%m-%d}"]
    hedge = fund = turn = 0.; pos = 0.
    for i in range(n):
        a = t + i * D; f = po[a]; F = f * (1 + b * (n - i) / n); tau = (n - i) * D / Y; x = sg * math.sqrt(tau); w = F * (2 * Phi(math.log(F / K) / x + x / 2) - 1)
        turn += abs(w - pos); pos = w; f1 = po[a + D]; hedge += w * (f1 - f) / f; fund += w * sum(fr.get(a + j * H + fshift * H, 0.) for j in range(1, 25))
    turn += abs(pos); pay = abs(ST - K)
    fee = sum(min(.0003, .125 * q / s0) * s0 for q in (c0, p0)); fset = min(.00015 * ST, .125 * pay); slip = .015 * rec; perp = turn * .0005
    ds = f"{pd.Timestamp(e, unit='ms'):%Y-%m-%d}"
    return dict(kind=kind, key=ds if kind == "매주" else ds[:7], e=e, K=K, h=h, sg=sg, rec=rec, s0=s0, c=c0/s0, p=p0/s0, ST=ST, pl=po[e], gross=(rec - pay + hedge) / rec, fund=fund / rec, fee=fee / rec, fset=fset / rec, slip=slip / rec, perp=perp / rec, net=(rec - pay + hedge - fund - fee - fset - slip - perp) / rec, end=pos / rec * (ST / po[e] - 1))
def expiries():
    for d in pd.date_range("2020-03-06", "2026-12-25", freq="W-FRI"): yield "매주", msi(d) + 8 * H
    for m in pd.date_range("2020-03-01", "2026-12-01", freq="MS"):
        d = m + pd.offsets.MonthEnd(0)
        while d.dayofweek != 4: d -= pd.Timedelta(days=1)
        yield "매월", msi(d) + 8 * H
if __name__ == "__main__":
    A = pd.DataFrame([one(k, e) for k, e in expiries()]); A.to_csv(Path(__file__).parent / "btc_rebuilt.csv", index=False, encoding="utf-8-sig")
    T = pd.read_parquet(P / "data/processed/pnl_v1.parquet"); T = T[(T["var"] == "기본") & (T.mk == "BTC")]
    m = A.merge(T[["kind", "key", "ret", "gross"]], on=["kind", "key"], how="outer", suffixes=("", "_e"), indicator=True)
    print("짝", m._merge.value_counts().to_dict(), "순손익 최대차", (m.net - m.ret).abs().max(), "gross 최대차", (m.gross - m.gross_e).abs().max())
    print(m[m.key.isin(["2025-03-07"]) | (m.index % 37 == 5)][["kind", "key", "K", "sg", "net", "ret"]].round(5).to_string())
    for k, g in m[(m.kind == "매월") | (m.key <= "2025-12-26")].groupby("kind"): print(k, len(g), g[["gross", "fund", "fee", "fset", "slip", "perp", "net", "end"]].mean().round(5).to_dict())
    print(m.sort_values("net").head(6)[["kind", "key", "K", "ST", "pl", "sg", "gross", "net", "ret"]].to_string())
    j = fd.join(pp[["open", "close"]], how="inner"); print(fd.columns.tolist())
    print("펀딩 index_price(t) vs perp open(t)", (j.index_price / j.open - 1).abs().median(), "perp close(=t+1h)", (j.index_price / j.close - 1).abs().median())
    print("prev_index_price(t) vs open(t-1h)", (j.prev_index_price / j.open.shift(1) - 1).abs().median(), "open(t)", (j.prev_index_price / j.open - 1).abs().median())
    B = pd.DataFrame([one(k, e, fshift=-1) for k, e in expiries() if k == "매주" and e < msi("2025-12-27")]); print("펀딩 1시간 이동 시 주간 평균", B.net.mean())
