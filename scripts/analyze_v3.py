"""3차 재계산(docs/rules_v3.md): 비용을 근거 있는 값(costs_v3.json)으로 바꿔 1차와 2차 분석을 다시 구한다.
사용: python analyze_v3.py --same  이전 비용을 넣어 이전 결과가 그대로 나오는지 확인
      python analyze_v3.py         재계산"""
import hashlib, json, pickle, sys
import numpy as np, pandas as pd
import analyze_v2 as v2, params
from analyze import boot, holm, summ, tick
from engine import delta, iv, k200, price
P = v2.P; O = P / "data/processed"; RES = P / "results"; D1 = pd.Timedelta(days=1); HH = pd.Timedelta(hours=1); W0 = pd.Timestamp("2025-12-26")
def flat(x): return [(pd.Timestamp("2000-01-01", tz="UTC"), x)]
def deribit(C, cur, now=False):
    k = "btc" if cur == "BTC" else "eth"; z = lambda t: flat(t[-1][1]) if now else t
    return dict(perp=z(C[k + "_perp_taker"]), opt=z(C["deribit_option"]), sett=z(C["deribit_settle"]), cap=C["deribit_cap"], half=C[k + "_perp_halftick"])
def coin(r, t0, step, X, U, T, fund, c, slip, band=None, sgx=1.0, parts=False):
    """코인 옵션 1쌍의 비용 뒤 손익 비율. step: 헤지를 확인하는 간격. c가 None이면 비용 0."""
    n = len(X) - 1; pos = g = fd = ff = ht = 0.0
    for i in range(n):
        d = delta(U[i], r["K"], r["sigma"] * sgx, T[i])
        if band is None or i == 0 or abs(d - pos / X[i]) > band:
            m = d * U[i]
            if c: ff += abs(m - pos) * params.at(c["perp"], t0 + i * step); ht += abs(m - pos) * c["half"] / X[i]
            pos = m
        g += pos * (X[i + 1] / X[i] - 1); fd += pos * fund[i]
    S = r.get("settle", r.get("S")); pay = abs(S - r["K"]); rc = sum(r["prem"]) * X[0]; gross = rc - pay + g
    if not c: return gross / rc
    e = t0 + n * step; ff += abs(pos) * params.at(c["perp"], e); ht += abs(pos) * c["half"] / X[-1]; of = sum(min(params.at(c["opt"], t0), c["cap"] * p) for p in r["prem"]) * X[0]; st = min(params.at(c["sett"], e) * S, c["cap"] * pay); q = dict(선물수수료=ff, 선물호가=ht, 옵션체결=slip * rc, 옵션수수료=of, 정산=st, 자금조달=fd)
    return ((gross - sum(q.values())) / rc, {k: v / rc for k, v in q.items()}) if parts else (gross - sum(q.values())) / rc
def btc(r, c, slip, **k): return coin(r, r["sale"], D1, r["X"], r["U"], r["times"], r["funding"], c, slip, **k)
def hourly(r, c, slip, band, daily=False):
    n = len(r["X"]) - 1; t0 = r["week"].tz_localize("UTC") + 8 * HH - n * HH; i = np.arange(n, -1, -1); return coin(r, t0, HH, r["X"], r["X"] * (1 + (r["Fw"] / r["X"][0] - 1) * i / n), i / 8760, r["fund"][1:], c, slip, band=band)
def kospi(r, o, a, f, ticks, half=None, sgx=1.0, parts=False):
    s = np.mean([tick(p, pd.Timestamp(r["sale"])) for p in r["prem"]]) * ticks if half is None else half * sum(r["prem"]) / 2; q = k200(r["U"], r["fut"], r["times"], r["K"], r["sigma"] * sgx, r["prem"], r["settle"], o, f, s, .05 * ticks); x = a * abs(r["settle"] - r["K"])
    return ((q["net"] - x) / q["recv"], dict(배정=x / q["recv"], 옵션수수료=o, 옵션체결=2 * s / q["recv"], 선물=(q["cost"] - 2 * s) / q["recv"] - o)) if parts else (q["net"] - x) / q["recv"]
def key(r, k): w = pd.Timestamp(r["week"]) + pd.Timedelta(days=1 if k and r["kind"] == "매주" else 0); return f"{w:%Y-%m-%d}" if r["kind"] == "매주" else f"{w:%Y-%m}"
def inputs(): return [pickle.load(open(O / f"inputs_{n}.pkl", "rb")) for n in ("btc", "k200")]
def same():
    B, K = inputs(); T = pd.read_parquet(O / "pnl_v1.parquet"); T = T[T["var"] == "기본"].set_index(["mk", "kind", "key"]).ret; C = json.loads((P / "docs/costs_v1.json").read_text(encoding="utf-8"))["base"]; c = dict(perp=flat(C["btc_perp"]), opt=flat(C["btc_opt"]), sett=flat(C["btc_set"]), cap=C["btc_cap"], half=0)
    print("1차 비트코인 최대 차이", max(abs(btc(r, c, C["slip_week"]) - T["BTC", r["kind"], key(r, 0)]) for r in B)); print("1차 코스피200 최대 차이", max(abs(kospi(r, C["k_opt"], 0, C["k_fut"], C["k_ticks"]) - T["K200", r["kind"], key(r, 1)]) for r in K))
    o = pd.read_csv(RES / "pnl_v2.csv", encoding="utf-8-sig", index_col=0, parse_dates=True); G, _ = v2.rows("ETH", "2020-03-06", "2026-12-25", 7); print("2차 이더리움 금요일 최대 차이", max(abs(hourly(r, c, .015, v2.BAND) - o["ETH_금"][r["week"]]) for r in G))
def main():
    D = P / "docs"; want = (D / "rules_v3.sha256").read_text().split(); got = [hashlib.sha256((D / f).read_bytes()).hexdigest() for f in ("rules_v3.md", "params/costs_v3.json")]
    if want != got: sys.exit("규칙 해시가 다름: 계산하지 않음")
    C = params.load(); B, K = inputs(); cb = deribit(C, "BTC"); now = deribit(C, "BTC", True); sl = lambda r: C["slip_btc_week_sat"] if r["kind"] == "매주" else C["slip_btc_month"]; kb = (C["k_option"], C["k_assign"], C["k_future"], C["k_slip_ticks"]); q = v2.load("BTC"); fu = q[1]; px = q[0].open
    def h8(r): n = round(r["times"][0] * 365) * 3; ts = [r["sale"] + 8 * i * HH for i in range(n + 1)]; X = px.reindex(ts).to_numpy(float); t = np.arange(n, -1, -1) / 1095; return coin(r, r["sale"], 8 * HH, X, X * (1 + (r["Fw"] / r["X"][0] - 1) * t / t[0]), t, [fu[(fu.index > a) & (fu.index <= b)].sum() for a, b in zip(ts[:-1], ts[1:])], cb, sl(r))
    V = {"기본": (lambda r: btc(r, cb, sl(r)), lambda r: kospi(r, *kb)), "비용 0": (lambda r: btc(r, None, 0), lambda r: kospi(r, 0, 0, 0, 0)), "체결 비용을 문헌 값으로": (lambda r: btc(r, cb, C["alt_slip_btc"]), lambda r: kospi(r, *kb, half=C["alt_slip_k"])), "코스피200 영업점 계좌 요율": (None, lambda r: kospi(r, C["alt_k_option"], C["k_assign"], C["alt_k_future"], C["k_slip_ticks"])), "비트코인 8시간 헤지": (h8, None), "데리빗 현재 요율": (lambda r: btc(r, now, sl(r)), None), "헤지 변동성 +20%": (lambda r: btc(r, cb, sl(r), sgx=1.2), lambda r: kospi(r, *kb, sgx=1.2)), "헤지 변동성 -20%": (lambda r: btc(r, cb, sl(r), sgx=.8), lambda r: kospi(r, *kb, sgx=.8))}
    T = []
    for v, fs in V.items():
        for j, (mk, L) in enumerate((("BTC", B), ("K200", K))): fn = fs[j] or V["기본"][j]; T += [dict(var=v, mk=mk, kind=r["kind"], key=key(r, j), ret=fn(r), recv=sum(r["prem"]) * (1 if mk == "BTC" else 1 / r["X"][0]), vol=min(r.get("vol", (1e9, 1e9)))) for r in L]
    T = pd.DataFrame(T); T.to_parquet(O / "pnl_v3.parquet", index=False); S = []
    def add(v, kind, lab, a, b, f=None):
        y = T[(T["var"] == v) & (T.kind == kind) & (T.key >= a) & (T.key <= b)]; y = y if f is None else y[f(y)]; z = y.pivot(index="key", columns="mk", values="ret"); blk, per = (4, 52) if kind == "매주" else (3, 12)
        for w, x in (("BTC", z.get("BTC")), ("K200", z.get("K200")), ("차이", z.BTC - z.K200 if {"BTC", "K200"} <= set(z) else None)):
            if x is not None and len(x.dropna()) > 5: S.append(dict(var=v, kind=kind, sample=lab, what=w, **summ(x.dropna(), blk, per)))
    for v in V: add(v, "매주", "주 분석 2020-03~2025-12", "2020-03-06", "2025-12-26"); add(v, "매월", "매월 2020-03~2026-12", "2020-03", "2026-12")
    for lab, a, b in [("2020-03~2023-12", "2020-03", "2023-12-31"), ("2024-01~2025-12", "2024-01", "2025-12-26"), ("2026", "2026-01", "2026-12-31"), ("2020-03~2026-12", "2020-03", "2026-12-31")] + [(str(y) + "년", str(y), f"{y}-12-31") for y in range(2020, 2026)]: add("기본", "매주", lab, a, b)
    add("기본", "매월", "2010-01~2026-12", "2010-01", "2026-12"); add("체결 비용을 문헌 값으로", "매월", "2010-01~2026-12", "2010-01", "2026-12")
    for m in (1, 100): add("기본", "매주", f"코스피200 거래 {m}계약 이상", "2020-03-06", "2025-12-26", lambda y, m=m: y.vol >= m)
    y = T[(T["var"] == "기본") & (T.kind == "매주") & (T.key <= "2025-12-26")]
    for mk, g in y.groupby("mk"): S.append(dict(var="기본", kind="매주", sample="기초자산 금액이 같다고 볼 때", what=mk, **summ(g.sort_values("key").ret * g.sort_values("key").recv / g.recv.mean(), 4, 52)))
    S = pd.DataFrame(S); m = (S["var"] == "기본") & S["sample"].str.startswith("주 분석"); S.loc[m, "p_holm"] = holm(S[m].p.to_numpy()); S.round(5).to_csv(RES / "summary_v3.csv", index=False, encoding="utf-8-sig"); print(S[["var", "kind", "sample", "what", "n", "mean", "lo", "hi", "p", "p_holm", "sd", "sharpe", "win", "worst", "tail5", "maxdd"]].round(4).to_string())
    for mk, L, fn in (("BTC", B, lambda r: btc(r, cb, sl(r), parts=True)[1]), ("K200", K, lambda r: kospi(r, *kb, parts=True)[1])): print("비용 구성 %p", mk, (pd.DataFrame([fn(r) for r in L if r["kind"] == "매주" and r["week"] <= W0]).mean() * 100).round(2).to_dict())
    z = T[(T["var"] == "기본") & (T.kind == "매주") & (T.mk == "K200") & (T.key >= "2026")]; print("2026 코스피200 거래 0인 주", (z.vol == 0).sum(), round(z[z.vol == 0].ret.mean(), 3), "거래 있는 주", (z.vol > 0).sum(), round(z[z.vol > 0].ret.mean(), 3)); print("중앙값", y.groupby("mk").ret.median().round(4).to_dict(), "최악", {k: (g.key[g.ret.idxmin()], round(g.ret.min(), 3)) for k, g in y.groupby("mk")})
    A = ["2020-03-06", "2026-12-25"]; E7, _ = v2.rows("ETH", *A, 7); E6, _ = v2.rows("ETH", *A, 6); B7, _ = v2.rows("BTC", *A, 7); ce, cn = deribit(C, "ETH"), deribit(C, "ETH", True); idx = lambda G: [r["week"] for r in G]; h = lambda G, c, s, b=v2.BAND: pd.Series([hourly(r, c, s, b) for r in G], idx(G)); R = []
    def ad(n, x): a, lo, hi, p = boot(x, 4); x = np.asarray(x); R.append(dict(항목=n, 횟수=len(x), 평균=a, 하한=lo, 상한=hi, p=p, 표준편차=x.std(ddof=1), 샤프=a / x.std(ddof=1) * 52**.5, 이익비율=(x > 0).mean(), 최악=x.min()))
    e7, e6, b7 = h(E7, ce, C["slip_eth_fri"]), h(E6, ce, C["slip_eth_sat"]), h(B7, cb, C["slip_btc_week_fri"]); b26, bo = b7[b7.index > W0], b7[b7.index <= W0]; ad("V1 이더리움 금요일", e7); ad("V2 이더리움 금요일-토요일", e7 - e6); ad("V3 비트코인 2026 금요일", b26); H3 = holm(np.array([x["p"] for x in R]))
    for x, v in zip(R, H3): x["홀름p"] = v
    ad("이더리움 토요일", e6); ad("이더리움 금요일 비용 0", h(E7, None, 0)); ad("이더리움 금요일 데리빗 현재 요율", h(E7, cn, C["slip_eth_fri"])); ad("비트코인 2026 금요일 비용 0", h([r for r in B7 if r["week"] > W0], None, 0)); ad("비트코인 금요일 2020~2025(이미 본 기간)", bo); ad("비트코인 금요일 2020~2025 비용 0", h([r for r in B7 if r["week"] <= W0], None, 0)); ad("비트코인 금요일 2020~2025 데리빗 현재 요율", h([r for r in B7 if r["week"] <= W0], now, C["slip_btc_week_fri"]))
    for yy, g in e7.groupby(e7.index.year): ad(f"이더리움 금요일 {yy}", g)
    F7 = []
    for r in B7:
        if r["week"] > W0: continue
        t = r["week"].tz_localize("UTC") + 8 * HH - 7 * D1; ts = [t + i * D1 for i in range(8)]; X = r["X"][::24]; T_ = np.arange(7, -1, -1) / 365; F7.append((coin(r, t, D1, X, X * (1 + (r["Fw"] / X[0] - 1) * T_ / T_[0]), T_, [r["fund"][24 * i + 1:24 * i + 25].sum() for i in range(7)], cb, C["slip_btc_week_fri"]), r["week"]))
    f7 = pd.Series([a for a, _ in F7], [b for _, b in F7]); ad("비트코인 금요일 매일 헤지 2020~2025", f7); sat = T[(T["var"] == "기본") & (T.mk == "BTC") & (T.kind == "매주") & (T.key <= "2025-12-26")].set_index("key").ret; sat.index = pd.to_datetime(sat.index); ad("비트코인 금-토 차이(매일 헤지)", f7 - sat)
    R = pd.DataFrame(R); R.round(5).to_csv(RES / "summary_v3_friday.csv", index=False, encoding="utf-8-sig"); print(R.round(4).to_string())
    T[T["var"] == "기본"][["mk", "kind", "key", "ret"]].round(4).rename(columns={"mk": "시장", "kind": "주기", "key": "만기", "ret": "비용뒤_손익비율"}).to_csv(RES / "pnl_v3.csv", index=False, encoding="utf-8-sig"); pd.concat([e7.rename("ETH_금"), e6.rename("ETH_토"), b7.rename("BTC_금")], axis=1).round(4).to_csv(RES / "pnl_v3_friday.csv", encoding="utf-8-sig", index_label="만기")
if __name__ == "__main__": same() if "--same" in sys.argv else main()
