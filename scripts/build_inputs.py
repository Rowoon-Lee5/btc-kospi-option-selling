"""본 분석 입력 만들기: 매도 1회마다 행사가, 받은 가격, 변동성, 헤지일 가격, 만기 정산값. 손익은 계산하지 않는다.
출력: data/processed/inputs_btc.pkl, inputs_k200.pkl (목록, 1회 = dict)"""
import pickle, re, sys
from pathlib import Path
import numpy as np, pandas as pd, pyarrow.parquet as pq
from engine import iv, price
P = Path(__file__).resolve().parents[1]; R = P.parent; sys.path[:0] = [str(R / "els-hedge-sim/src"), str(R / "weekly-option-expiry/src")]
from els_sim.vol.implied import parse
from wkopt.weekly import parse_day, rule_expiry
OUT = P / "data/processed"; MK = P / "data/raw/deribit_market"; D1 = pd.Timedelta(days=1); HH = pd.Timedelta(hours=1)
utc = lambda s: pd.to_datetime(s, unit="ms", utc=True)

def build_btc():
    perp = pd.read_parquet(MK / "perp_1h.parquet").drop_duplicates("timestamp"); perp.index = utc(perp.timestamp)
    f = pd.read_parquet(MK / "funding_1h.parquet").drop_duplicates("timestamp"); f.index = utc(f.timestamp); fund = f.interest_1h
    dl = pd.read_parquet(MK / "delivery.parquet"); dl = dl.assign(date=pd.to_datetime(dl.date)).drop_duplicates("date").set_index("date").delivery_price
    W = [P / "data/raw/deribit_option_candles_weekly", P / "data/raw/deribit_option_candles_weekly_6d"]; M = [P / "data/raw/deribit_option_candles"]; out, skip = [], []
    wk = [("매주", d, 6, W) for d in pd.date_range("2020-03-06", "2026-12-25", freq="W-FRI")]
    mo = [("매월", pd.date_range(m, m + pd.offsets.MonthEnd(0), freq="W-FRI")[-1], 28, M) for m in pd.date_range("2020-03-01", "2026-12-01", freq="MS")]
    for kind, e0, n, dirs in wk + mo:
        fs = [f for d in dirs for nm in (f"{e0:%Y%m%d}", f"{e0:%Y%m}", f"{e0:%Y-%m}") if (f := d / f"{nm}.parquet").exists()]
        if not fs: skip.append((kind, str(e0.date()), "시세 파일 없음")); continue
        z = pd.concat([pd.read_parquet(x) for x in fs]); z = z.drop_duplicates(["name", "ticks"]) if "name" in z else z.drop_duplicates(["K", "cp", "ticks"])
        e = (e0 + 8 * HH).tz_localize("UTC"); t = e - n * D1; z["t"] = utc(z.ticks); z = z[(z.volume > 0) & (z.t < t) & (z.t >= t - 24 * HH)].copy(); s0 = perp.open[t]
        z["T"] = (e - z.t - HH).dt.total_seconds() / 86400 / 365; z["F"] = perp.close.reindex(z.t).to_numpy()
        z["iv"] = [iv(c * F, F, K, T, 1 if cp == "call" else -1) for c, F, K, T, cp in zip(z.close, z.F, z.K, z["T"], z.cp)]; z = z.dropna(subset=["iv"])
        pick = None
        for K in sorted(z.K.unique(), key=lambda k: abs(k - s0)):
            for h in (12, 24):
                w = z[(z.K == K) & (z.t >= t - h * HH)].groupby("cp").iv.agg(["median", "size"])
                if len(w) == 2: pick = (K, h, w); break
            if pick: break
        if not pick: skip.append((kind, str(e0.date()), "콜·풋 거래 없음")); continue
        K, h, w = pick; T0 = n / 365; sc, sp = w.loc["call", "median"], w.loc["put", "median"]; ts = [t + i * D1 for i in range(n + 1)]
        c0, p0 = price(s0, K, sc, T0, 1), price(s0, K, sp, T0, -1); Fw = K + c0 - p0; sg = iv(c0, Fw, K, T0, 1); XX = perp.open.reindex(ts).to_numpy(float); tm = np.arange(n, -1, -1) / 365
        fr = [fund[(fund.index > a) & (fund.index <= b)] for a, b in zip(ts[:-1], ts[1:])]
        out.append(dict(kind=kind, week=e0, sale=t, expiry=e, K=float(K), F0=s0, iv_c=sc, iv_p=sp, sigma=sg, Fw=Fw, prem=(c0 / s0, p0 / s0),
            X=XX, U=XX * (1 + (Fw / s0 - 1) * tm / T0), times=tm, settle=float(dl.get(e0, np.nan)), funding=np.array([x.sum() for x in fr]), fund_n=[len(x) for x in fr], hours=h, n_bars=int(w["size"].sum())))
    return out, skip

num = lambda s: pd.to_numeric(s.astype(str).str.replace(",", ""), errors="coerce")
def build_k200():
    A = R / "els-hedge-sim/data/raw/krx_deriv"; MO, FU = A / "KRDRVOPK2I", A / "KRDRVFUK2I"; WK = [R / "weekly-option-expiry/data/raw/krx_deriv/KRDRVOPWKI", A / "KRDRVOPWKI"]
    days = pd.DatetimeIndex([p.stem for p in sorted(MO.glob("*.parquet")) if p.stem >= "20091001" and pq.ParquetFile(p).metadata.num_rows > 0]); fc = {}
    def fut(t):
        if t not in fc:
            d = pd.read_parquet(FU / f"{t:%Y%m%d}.parquet"); m = d.ISU_NM.str.extract(r"F\s*(\d{6}|\d{4})\s*\(주간\)")[0]; d = d.assign(ym=m, px=num(d.SETL_PRC), cl=num(d.TDD_CLSPRC), spot=num(d.SPOT_PRC)).dropna(subset=["ym"])
            d["ym"] = [x if len(x) == 6 else "20" + x for x in d.ym]; fc[t] = d.set_index("ym")[["px", "cl"]], float(d.spot.dropna().iloc[0])
        return fc[t]
    slots = {}
    for th in pd.date_range("2020-03-05", "2026-12-24", freq="W-THU"):
        n = (th.day - 1) // 7 + 1; e = rule_expiry(th.year, th.month, "W", n, days); sl = e + pd.Timedelta(days=3 - e.dayofweek); slots.setdefault(th, []); slots.setdefault(sl, []).append((th, n, e))
    jobs = [("매주", sl, th, n, e, days[days > sl - 7 * D1][0]) for sl, v in sorted(slots.items()) for th, n, e in v if sl >= pd.Timestamp("2020-03-05")]
    for m in pd.date_range("2010-01-01", "2026-12-01", freq="MS"):
        e = rule_expiry(m.year, m.month, "W", 2, days); jobs.append(("매월", e, e, 2, e, days[days <= e - 28 * D1][-1]))
    out, skip = [], []
    for kind, sl, th, n, e, t in jobs:
        lab = (kind, str(sl.date()), f"{th:%Y%m}W{n}")
        if (e - t).days <= 1: skip.append((*lab, f"매도일 {t.date()} 만기 {e.date()}: 헤지할 날 없음")); continue
        if n == 2:
            o = parse(pd.read_parquet(MO / f"{t:%Y%m%d}.parquet"), days); o = o[(o.expiry.dt.year == th.year) & (o.expiry.dt.month == th.month)].rename(columns={"vol": "volume"})
        else:
            fs = [f for b in WK if (f := b / f"{t:%Y%m%d}.parquet").exists() and pq.ParquetFile(f).metadata.num_rows > 0]; o = parse_day(pd.read_parquet(fs[0]), t) if fs else pd.DataFrame()
            if len(o): o = o[o.code == f"{th.year}{th.month:02d}W{n}"]
        w = o.pivot_table(index="K", columns="cp", values=["settle", "volume"]) if len(o) else pd.DataFrame()
        if len(w): w = w[(w[("settle", "C")] > 0) & (w[("settle", "P")] > 0)]
        if not len(w): skip.append((*lab, f"매도일 {t.date()} 정산가 없음")); continue
        K = float((w[("settle", "C")] - w[("settle", "P")]).abs().idxmin()); c, p = float(w.loc[K, ("settle", "C")]), float(w.loc[K, ("settle", "P")]); F0 = K + c - p; T0 = (e - t).days / 365
        ts = [x for x in days if t <= x <= e]; ym = min(f"{y}{q:02d}" for y in (e.year, e.year + 1) for q in (3, 6, 9, 12) if rule_expiry(y, q, "W", 2, days if f"{y}{q:02d}" <= f"{days[-1]:%Y%m}" else pd.date_range("2027-01-01", "2028-12-31")) >= e)
        sp = [fut(x)[1] for x in ts]; fp = [float(fut(x)[0].px.get(ym, np.nan)) for x in ts]
        if ts[-1] == rule_expiry(int(ym[:4]), int(ym[4:]), "W", 2, days): fp[-1] = sp[-1]      # 선물도 이날 만기: 최종결제는 코스피200 종가
        vc, vp = iv(c, F0, K, T0, 1), iv(p, F0, K, T0, -1)
        out.append(dict(kind=kind, week=sl, sale=t, expiry=e, K=K, F0=F0, iv_c=vc, iv_p=vp, sigma=np.nanmean([vc, vp]), prem=(c, p), fut=np.array(fp), X=np.array(sp), U=np.array(sp) * (1 + (F0 / sp[0] - 1) * np.array([(e - x).days for x in ts]) / 365 / T0), Fw=F0, times=np.array([(e - x).days for x in ts]) / 365,
            settle=sp[-1], vol=(float(w.loc[K, ("volume", "C")]), float(w.loc[K, ("volume", "P")])), series="월물" if n == 2 else "위클리", fut_ym=ym))
    return out, skip

if __name__ == "__main__":
    for nm, fn in (("btc", build_btc), ("k200", build_k200)):
        o, s = fn(); pickle.dump(o, open(OUT / f"inputs_{nm}.pkl", "wb")); d = pd.DataFrame(o); print("=====", nm, d.groupby("kind").size().to_dict(), "제외", len(s)); [print("  제외", x) for x in s]
        d["거리%"] = abs(d.K / d.F0 - 1) * 100; d["받은가격%"] = [sum(p) * (1 if nm == "btc" else 1 / f) * 100 for p, f in zip(d.prem, d.F0)]; d["콜풋차"] = (d.Fw / [x[0] for x in d.X] - 1) * 100; d["년"] = pd.to_datetime(d.week).dt.year
        print(d.groupby(["kind", "년"]).agg(건=("K", "size"), 변동성=("sigma", "median"), 최소=("sigma", "min"), 최대=("sigma", "max"), 거리최대=("거리%", "max"), 받은가격=("받은가격%", "median"), 선도차이중앙=("콜풋차", "median"), 선도차이최대=("콜풋차", lambda x: x.abs().max())).round(3).to_string())
        print("빈 값: 정산", int(d.settle.isna().sum()), "헤지가격", int(sum(np.isnan(x).any() for x in d.X)), "변동성", int(d.sigma.isna().sum()), "중복 주", int(d.duplicated(["kind", "week"]).sum()))
        if nm == "btc": print("자금조달 24시간이 아닌 날:", [(str(r.week.date()), r.fund_n) for r in d.itertuples() if set(r.fund_n) != {24}]); print("사용 시간", d.groupby(["kind", "hours"]).size().to_dict(), "행사가가 정산과 비교해 이상한 것", int((abs(d.settle / [x[-1] for x in d.X] - 1) > .02).sum()))
        else: print("만기 전일 대비 선물-지수 차이 최대 %", round(max(abs(f[-1] / s - 1) for f, s in zip(d.fut, d.settle)) * 100, 3), "매도일 선물/패리티 선도 차이 최대 %", round(max(abs(f[0] / F - 1) for f, F in zip(d.fut, d.F0)) * 100, 3)); print("거래 0", int(sum(min(v) == 0 for v in d.vol)), d.groupby(["kind", "series"]).size().to_dict())
