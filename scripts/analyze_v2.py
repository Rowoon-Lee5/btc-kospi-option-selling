"""2차 분석(docs/rules_v2_draft.md): 금요일 매도 + 델타 폭 헤지를 이더리움과 비트코인 2026년에서 시험한다.
사용: python analyze_v2.py --check  입력 점검과 체결 비용 측정(손익 계산 없음)
      python analyze_v2.py --test   가짜 가격으로 계산기 점검
      python analyze_v2.py --known  이미 본 비트코인 2020~2025 금요일 값을 다시 구해 1차 계산기(explore_design.py)와 대조
      python analyze_v2.py --freeze 체결 비용을 재서 규칙과 비용을 고정(손익 계산 없음)
      python analyze_v2.py          본 분석(결과가 이미 있으면 덮어쓰지 않고 멈춤)"""
import hashlib, json, math, sys
from pathlib import Path
import numpy as np, pandas as pd
from engine import delta, iv, price
from analyze import boot, holm
P = Path(__file__).resolve().parents[1]; RW = P / "data/raw"; O = P / "data/processed"; RES = P / "results"; H = pd.Timedelta(hours=1); utc = lambda s: pd.to_datetime(s, unit="ms", utc=True); BAND = .1
FEE = dict(opt=.0003, cap=.125, sett=.00015, perp=.0005)
def load(cur):
    m = RW / ("eth_market" if cur == "ETH" else "deribit_market"); q = pd.read_parquet(m / "perp_1h.parquet").drop_duplicates("timestamp"); q.index = utc(q.timestamp); f = pd.read_parquet(m / "funding_1h.parquet").drop_duplicates("timestamp"); f.index = utc(f.timestamp); d = pd.read_parquet(m / "delivery.parquet"); d.index = pd.to_datetime(d.date)
    return q, f.interest_1h, d.delivery_price[~d.index.duplicated()], [RW / x for x in (["eth_option_candles_weekly"] if cur == "ETH" else ["deribit_option_candles_weekly", "deribit_option_candles_weekly_6d"])]
def entry(mk, m, n):
    q, f, dl, dirs = mk; e = m.tz_localize("UTC") + 8 * H; t = e - n * 24 * H; fs = [x for d in dirs if (x := d / f"{m:%Y%m%d}.parquet").exists()]
    if not fs: return "시세 없음"
    z = pd.concat([pd.read_parquet(x) for x in fs]).drop_duplicates(["name", "ticks"]); z["t"] = utc(z.ticks); z = z[(z.volume > 0) & (z.t < t) & (z.t >= t - 24 * H)].copy(); s0 = q.open.get(t, np.nan); F = q.close.reindex(z.t).to_numpy(); T = n / 365
    z["iv"] = [iv(p * x, x, K, (e - u - H).total_seconds() / 31536000, 1 if cp == "call" else -1) for p, x, K, u, cp in zip(z.close, F, z.K, z.t, z.cp)]; z = z.dropna(subset=["iv"])
    for K in sorted(z.K.unique(), key=lambda k: abs(k - s0)):
        for h in (12, 24):
            w = z[(z.K == K) & (z.t >= t - h * H)].groupby("cp").iv.median()
            if len(w) == 2:
                a, b = price(s0, K, w["call"], T, 1), price(s0, K, w["put"], T, -1); Fw = K + a - b; ts = pd.date_range(t, e, freq="h"); X = q.open.reindex(ts).to_numpy(float); S = float(dl.get(m, np.nan))
                if np.isnan(X).any() or np.isnan(S): return "헤지 가격 또는 정산값 없음"
                return dict(week=m, K=K, sigma=iv(a, Fw, K, T, 1), Fw=Fw, prem=(a / s0, b / s0), X=X, fund=f.reindex(ts).fillna(0).to_numpy(), gap=int(f.reindex(ts[1:]).isna().sum()), S=S, dist=abs(K / s0 - 1))
    return "콜·풋 거래 없음"
def pnl(r, slip, band=BAND, cost=1.0):
    """무기한 선물은 달러 금액으로 보유하고 손익은 매시간 달러로 바꾼다. band=None이면 24시간마다 헤지."""
    X, n = r["X"], len(r["X"]) - 1; pos = g = fee = fd = 0.0
    for i in range(n):
        if i == 0 or band is not None or i % 24 == 0:
            U = X[i] * (1 + (r["Fw"] / X[0] - 1) * (n - i) / n); d = delta(U, r["K"], r["sigma"], (n - i) / 8760)
            if i == 0 or band is None or abs(d - pos / X[i]) > band: fee += abs(d * U - pos) * FEE["perp"]; pos = d * U
        g += pos * (X[i + 1] / X[i] - 1); fd += pos * r["fund"][i + 1]
    rc = sum(r["prem"]) * X[0]; pay = abs(r["S"] - r["K"]); fee += abs(pos) * FEE["perp"] + sum(min(FEE["opt"], FEE["cap"] * p) for p in r["prem"]) * X[0] + min(FEE["sett"] * r["S"], FEE["cap"] * pay) + slip * rc
    return (rc - pay + g - cost * (fee + fd)) / rc
def slip_eth(dow):
    R = []
    for p in sorted((RW / "eth_trades_entry").glob("*.parquet")):
        day = pd.Timestamp(p.stem)
        if day.dayofweek != dow: continue
        d = pd.read_parquet(p); d = d[(d.direction == "sell") & (d.mark_price > 0)]
        for c in ("block_trade_id", "combo_id"):
            if c in d: d = d[d[c].isna()]
        x = d.instrument_name.str.split("-", expand=True); e = pd.to_datetime(x[1], format="%d%b%y", utc=True) + 8 * H; tau = (e - utc(d.timestamp)).dt.total_seconds() / 86400; k = pd.to_numeric(x[2], errors="coerce"); d = d[(tau.between(6, 8) if dow == 4 else tau.between(5, 7)) & (abs(k / d.index_price - 1) < .03)]; R.append(d.price / d.mark_price - 1)
    r = pd.concat(R); return -r.mean() * 100, len(r)
def test():
    r = np.random.default_rng(7)
    for imp, lab in ((.8, "내재=실현"), (.88, "내재 10% 높음")):
        v = []; n = 168; s = .8
        for _ in range(3000):
            z = r.standard_normal(n); X = 2000 * np.exp(np.r_[0, np.cumsum(-s * s / 2 / 8760 + s * z / math.sqrt(8760))]); p = [price(2000, 2000, imp, 7 / 365, c) for c in (1, -1)]; v.append(pnl(dict(X=X, K=2000, sigma=imp, Fw=2000, prem=(p[0] / 2000, p[1] / 2000), fund=np.zeros(n + 1), S=X[-1]), 0, cost=0))
        th = 1 - sum(price(2000, 2000, s, 7 / 365, c) for c in (1, -1)) / sum(p); print(lab, "평균 %.4f 이론 %.4f 표준오차 %.4f" % (np.mean(v), th, np.std(v) / 3000**.5), "통과" if abs(np.mean(v) - th) < 3 * np.std(v) / 3000**.5 else "실패")
def rows(cur, a, b, n):
    mk = load(cur); G, bad = [], []
    for m in pd.date_range(a, b, freq="W-FRI"): x = entry(mk, m, n); (bad.append((f"{m:%Y-%m-%d}", x)) if isinstance(x, str) else G.append(x))
    return G, bad
def known():
    G, b = rows("BTC", "2020-03-06", "2025-12-26", 7); print("주", len(G), "빠짐", b)
    for n, k in (("델타 0.1 폭, 비용 뒤", {}), ("델타 0.1 폭, 비용 0", dict(cost=0)), ("매일, 비용 뒤", dict(band=None)), ("매일, 비용 0", dict(band=None, cost=0))): x = np.array([pnl(r, .015, **k) for r in G]); print(n, "평균 %.4f 표준편차 %.4f" % (x.mean(), x.std(ddof=1)))
D = P / "docs"
def freeze():
    if (D / "rules_v2.sha256").exists(): sys.exit("이미 고정됨")
    C = {}
    for n, w in (("fri", 4), ("sat", 5)): m, k = slip_eth(w); C["eth_" + n] = dict(measured_pct=round(float(m), 4), trades=k, slip=max(1.5, math.ceil(round(float(m), 4) / .5) * .5) / 100)
    C.update(btc_fri=dict(slip=.015), fees=FEE, band=BAND); (D / "costs_v2.json").write_text(json.dumps(C, indent=1), encoding="utf-8"); (D / "rules_v2.md").write_bytes((D / "rules_v2_draft.md").read_bytes()); h = [hashlib.sha256((D / f).read_bytes()).hexdigest() for f in ("rules_v2.md", "costs_v2.json")]; (D / "rules_v2.sha256").write_text("\n".join(h)); print("고정", C, h)
def main(check):
    if not check:
        if (D / "rules_v2.sha256").read_text().split() != [hashlib.sha256((D / f).read_bytes()).hexdigest() for f in ("rules_v2.md", "costs_v2.json")]: sys.exit("규칙 해시가 다름: 손익을 계산하지 않음")
        C = json.loads((D / "costs_v2.json").read_text(encoding="utf-8")); sl, sl6 = C["eth_fri"]["slip"], C["eth_sat"]["slip"]
    E7, b7 = rows("ETH", "2020-03-06", "2026-12-25", 7); E6, b6 = rows("ETH", "2020-03-06", "2026-12-25", 6); B7, bb = rows("BTC", "2026-01-02", "2026-12-25", 7)
    for n, G, b in (("ETH 금", E7, b7), ("ETH 토", E6, b6), ("BTC 2026 금", B7, bb)): print(n, len(G), "빠진 주", len(b), b[:12], "행사가 거리 최대 %.1f%%" % (max(r["dist"] for r in G) * 100), "자금조달 빈 시간", sum(r["gap"] for r in G), "변동성 %.2f~%.2f" % (min(r["sigma"] for r in G), max(r["sigma"] for r in G)))
    if check: return
    if (RES / "summary_v2.csv").exists(): sys.exit("결과가 이미 있음: 다시 계산하지 않음")
    S = []; key = lambda G: [r["week"] for r in G]
    def add(n, x): a, lo, hi, p = boot(x, 4); x = np.asarray(x); S.append(dict(항목=n, 횟수=len(x), 평균=a, 하한=lo, 상한=hi, p=p, 표준편차=x.std(ddof=1), 샤프=a / x.std(ddof=1) * 52**.5, 이익비율=(x > 0).mean(), 최악=x.min()))
    e7 = pd.Series([pnl(r, sl) for r in E7], key(E7)); e6 = pd.Series([pnl(r, sl6) for r in E6], key(E6)); b7_ = pd.Series([pnl(r, .015) for r in B7], key(B7)); df = pd.concat([e7, e6], axis=1, keys=["f", "s"]).dropna()
    add("V1 이더리움 금요일", e7); add("V2 이더리움 금요일-토요일", df.f - df.s); add("V3 비트코인 2026 금요일", b7_); h = holm(np.array([s["p"] for s in S]))
    for s, v in zip(S, h): s["홀름p"] = v
    add("이더리움 토요일", e6); add("이더리움 금요일 비용 0", [pnl(r, 0, cost=0) for r in E7]); add("이더리움 금요일 체결 비용 2배", [pnl(r, 2 * sl) for r in E7]); add("이더리움 금요일 매일 헤지", [pnl(r, sl, None) for r in E7]); add("비트코인 2026 금요일 비용 0", [pnl(r, 0, cost=0) for r in B7])
    for y, g in e7.groupby(e7.index.year): add(f"이더리움 금요일 {y}", g)
    BA, _ = rows("BTC", "2020-03-06", "2026-12-25", 7); ba = pd.Series([pnl(r, .015) for r in BA], key(BA)); add("비트코인 금요일 2020~2026(이미 본 기간 포함)", ba); j = pd.concat([e7, ba], axis=1).dropna(); print("이더리움·비트코인 주간 손익 상관 %.2f" % j.corr().iloc[0, 1], "최악의 주", e7.idxmin().date())
    d = pd.DataFrame(S); d.round(5).to_csv(RES / "summary_v2.csv", index=False, encoding="utf-8-sig"); pd.concat([e7.rename("ETH_금"), e6.rename("ETH_토"), ba.rename("BTC_금")], axis=1).round(4).to_csv(RES / "pnl_v2.csv", encoding="utf-8-sig", index_label="만기"); print(d.round(4).to_string())
if __name__ == "__main__":
    m = sys.argv[1] if len(sys.argv) > 1 else ""; {"--test": test, "--known": known, "--freeze": freeze, "--check": lambda: main(True), "": lambda: main(False)}[m]()
