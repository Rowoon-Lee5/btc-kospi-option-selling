"""2차 결과 검산: analyze_v2.py와 engine.py의 계산 코드를 쓰지 않고 원자료에서 손익을 다시 구한다.
다르게 한 점: 가격·델타는 scipy 정규분포, 변동성은 brentq, 손익은 코인 단위로 계산한 뒤 달러로 바꿈, 구간은 단순 묶음(4주) 부트스트랩과 t검정."""
import json
from pathlib import Path
import numpy as np, pandas as pd
from scipy.optimize import brentq
from scipy.stats import norm
P = Path(__file__).resolve().parents[1]; RW = P / "data/raw"; C = json.loads((P / "docs/costs_v2.json").read_text()); h = pd.Timedelta(hours=1)
def bs(F, K, v, T, call):
    a = v * np.sqrt(T); d = np.log(F / K) / a + a / 2
    return F * norm.cdf(d) - K * norm.cdf(d - a) if call else K * norm.cdf(a - d) - F * norm.cdf(-d)
def vol(p, F, K, T, call):
    f = lambda v: bs(F, K, v, T, call) - p
    return brentq(f, .01, 20, xtol=1e-10) if f(.01) < 0 < f(20) else np.nan
def series(mkt):
    q = pd.read_parquet(RW / mkt / "perp_1h.parquet").drop_duplicates("timestamp").set_index("timestamp").sort_index(); f = pd.read_parquet(RW / mkt / "funding_1h.parquet").drop_duplicates("timestamp").set_index("timestamp").interest_1h; d = pd.read_parquet(RW / mkt / "delivery.parquet").drop_duplicates("date").set_index("date").delivery_price
    return q, f, d
def one(mk, dirs, m, days, slip):
    q, fund, dlv = mk; E = int((m.tz_localize("UTC") + 8 * h).timestamp()) * 1000; H = 3600000; S0 = E - days * 24 * H
    z = pd.concat([pd.read_parquet(x / f"{m:%Y%m%d}.parquet") for x in dirs if (x / f"{m:%Y%m%d}.parquet").exists()]).drop_duplicates(["name", "ticks"]); z = z[(z.volume > 0) & (z.ticks < S0) & (z.ticks >= S0 - 24 * H)]; s0 = q.open[S0]; pick = None
    for K in z.K.drop_duplicates().iloc[np.argsort(abs(z.K.drop_duplicates().to_numpy() - s0), kind="stable")]:
        for w in (12, 24):
            g = z[(z.K == K) & (z.ticks >= S0 - w * H)]; v = {}
            for cp in ("call", "put"):
                u = [vol(r.close * q.close[r.ticks], q.close[r.ticks], K, (E - r.ticks - H) / H / 8760, cp == "call") for r in g[g.cp == cp].itertuples()]; u = [x for x in u if x == x]
                if u: v[cp] = np.median(u)
            if len(v) == 2: pick = (K, v); break
        if pick: break
    K, v = pick; T = days / 365; c, p = bs(s0, K, v["call"], T, True), bs(s0, K, v["put"], T, False); F0 = K + c - p; sg = vol(c, F0, K, T, True); n = days * 24; hold = 0.; coin = 0.; usd_fee = 0.; gain = 0.
    for i in range(n):
        x, y = q.open[S0 + i * H], q.open[S0 + (i + 1) * H]; F = x + x * (F0 / s0 - 1) * (1 - i / n); a = sg * np.sqrt((n - i) / 8760); dl = 2 * norm.cdf(np.log(F / K) / a + a / 2) - 1
        if i == 0 or abs(dl - hold / x) > C["band"]: usd_fee += C["fees"]["perp"] * abs(dl * F - hold); hold = dl * F
        coin = hold / x - hold / y; gain += coin * y; usd_fee += hold * fund.get(S0 + (i + 1) * H, 0.)
    ST = dlv[f"{m:%Y-%m-%d}"]; pay = max(ST - K, 0) + max(K - ST, 0); R = c + p; fe = C["fees"]
    usd_fee += fe["perp"] * abs(hold) + sum(min(fe["opt"] * s0, fe["cap"] * o) for o in (c, p)) + min(fe["sett"] * ST, fe["cap"] * pay) + slip * R
    return (R - pay + gain - usd_fee) / R
def stat(x):
    r = np.random.default_rng(99); n = len(x); k = int(np.ceil(n / 4)); st = r.integers(n, size=(20000, k)); m = x[(st[:, :, None] + np.arange(4)) % n].reshape(20000, -1)[:, :n].mean(1); return "평균 %+.4f 표준편차 %.4f t %.2f 단순 묶음 구간 %+.4f ~ %+.4f" % (x.mean(), x.std(ddof=1), x.mean() / x.std(ddof=1) * n**.5, *np.quantile(m, [.025, .975]))
if __name__ == "__main__":
    old = pd.read_csv(P / "results/pnl_v2.csv", encoding="utf-8-sig", index_col=0, parse_dates=True); em, bm = series("eth_market"), series("deribit_market"); ed = [RW / "eth_option_candles_weekly"]; bd = [RW / "deribit_option_candles_weekly", RW / "deribit_option_candles_weekly_6d"]; A = pd.date_range("2020-03-06", "2026-12-25", freq="W-FRI"); B = A[A >= "2026-01-01"]; X = {}
    for n, mk, d, ws, k, s in (("ETH_금", em, ed, A, 7, C["eth_fri"]["slip"]), ("ETH_토", em, ed, A, 6, C["eth_sat"]["slip"]), ("BTC_금", bm, bd, B, 7, C["btc_fri"]["slip"])):
        x = pd.Series([one(mk, d, m, k, s) for m in ws], ws); X[n] = x; e = (x - old[n].reindex(ws)).abs(); print(n, len(x), "차이 0.0005 넘는 주", int((e > 5e-4).sum()), "최대 차이 %.5f" % e.max(), list(e[e > 5e-4].index.strftime("%Y-%m-%d"))[:8]); print("  ", stat(x.to_numpy()), flush=True)
    print("금-토", stat((X["ETH_금"] - X["ETH_토"]).to_numpy()))
