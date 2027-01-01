"""규정 확인(손익 계산 없음): 비트코인 월물 상장 시점·행사가, 과거 이론가 제공 여부, 코스피200 호가 단위 변경일, 최종 결제가격."""
import datetime as dt, json, re, time, urllib.parse, urllib.request
from pathlib import Path
import numpy as np, pandas as pd
R = Path(r"D:\Projects\derivatives-portfolio"); P = R / "btc-kospi-option-selling"; U = dt.timezone.utc
def get(base, m, **k):
    try:
        with urllib.request.urlopen(f"https://{base}.deribit.com/api/v2/public/{m}?" + urllib.parse.urlencode(k), timeout=90) as r: return json.load(r)["result"]
    except Exception as e: return "ERR " + repr(e)[:150]
f = P / "data/raw/deribit_market/instruments_expired.parquet"
if not f.exists():
    d = pd.DataFrame(get("history", "get_instruments", currency="BTC", kind="option", expired="true"))
    d[[c for c in d.columns if d[c].map(lambda x: not isinstance(x, (list, dict))).all()]].to_parquet(f, index=False)
d = pd.read_parquet(f); d["exp"] = pd.to_datetime(d.expiration_timestamp, unit="ms", utc=True); d["cre"] = pd.to_datetime(d.creation_timestamp, unit="ms", utc=True)
perp = pd.read_parquet(P / "data/raw/deribit_market/perp_1h.parquet"); perp["t"] = pd.to_datetime(perp.timestamp, unit="ms", utc=True); perp = perp.set_index("t").open
rows = []
for m in pd.period_range("2020-03", "2026-12", freq="M"):
    e = pd.Timestamp(m.end_time.date()); e -= pd.Timedelta(days=(e.weekday() - 4) % 7); e = (e + pd.Timedelta(hours=8)).tz_localize("UTC"); t = e - pd.Timedelta(days=28)
    x = d[d.exp == e]; live = x[x.cre <= t]; s = perp.get(t, np.nan); ks = live.groupby("strike").option_type.nunique(); ks = ks[ks == 2].index.values
    rows.append((str(m), len(x), len(live), round((e - x.cre.min()).days) if len(x) else None, s, min(abs(ks - s)) / s * 100 if len(ks) else np.nan))
c = pd.DataFrame(rows, columns=["만기월", "종목수", "28일전상장", "최초상장(일전)", "가격", "최근접행사가거리%"])
print("비트코인 월물", len(c), "| 만기 종목 없음", int((c.종목수 == 0).sum()), "| 28일 전 등가격 없음", int(c["최근접행사가거리%"].isna().sum())); print(c[["28일전상장", "최초상장(일전)", "최근접행사가거리%"]].describe().round(2).to_string()); print(c[(c["최근접행사가거리%"] > 2) | c["최근접행사가거리%"].isna()].to_string())
c.to_csv(P / "data/processed/btc_entry_listing.csv", index=False, encoding="utf-8-sig")
s = int(dt.datetime(2022, 6, 3, 8, tzinfo=U).timestamp() * 1000)
for b in ("www", "history"): print("과거 이론가", b, str(get(b, "get_mark_price_history", instrument_name="BTC-24JUN22-30000-P", start_timestamp=s, end_timestamp=s + 3600000))[:160]); time.sleep(.5); print("과거 봉", b, str(get(b, "get_tradingview_chart_data", instrument_name="BTC-24JUN22-30000-P", start_timestamp=s - 86400000 * 3, end_timestamp=s + 86400000 * 3, resolution=60))[:260]); time.sleep(.5)
# 코스피200: 프리미엄 3~10 구간의 호가 단위가 언제 바뀌었는지
OP = R / "els-hedge-sim/data/raw/krx_deriv/KRDRVOPK2I"; num = lambda x: pd.to_numeric(x.astype(str).str.replace(",", ""), errors="coerce"); out = []
for p in sorted(OP.glob("*.parquet"))[::5]:
    if p.stem < "20091101": continue
    o = pd.read_parquet(p)
    if "TDD_CLSPRC" not in o: continue
    o = o[num(o.ACC_TRDVOL) > 0]; q = num(o.TDD_CLSPRC)
    r = {"d": p.stem}
    for a, b in ((0, 3), (3, 10), (10, 99)):
        z = q[(q >= a + (.05 if a else 0)) & (q < b)]; r[f"{a}-{b}"] = float((np.abs(z * 20 - (z * 20).round()) > 1e-6).mean()) if len(z) else np.nan
    out.append(r)
k = pd.DataFrame(out); k["y"] = k.d.str[:4]; print("0.05 배수가 아닌 종가 비율(연평균)"); print(k.groupby("y")[["0-3", "3-10", "10-99"]].mean().round(3).to_string()); h = k[k["3-10"] > .2]; print("3~10 구간에서 0.01 단위 첫 관측", h.d.min() if len(h) else None, "| 끝", h.d.max() if len(h) else None)
# 만기일: 만기 선물 결제가격 = 현물 종가인지
FU = R / "els-hedge-sim/data/raw/krx_deriv/KRDRVFUK2I"; g = []
for y in range(2010, 2027):
    for m in (3, 6, 9, 12):
        th = pd.date_range(f"{y}-{m:02d}-01", periods=21, freq="D"); e = th[th.weekday == 3][1]
        for b in range(4):
            p = FU / f"{(e - pd.Timedelta(days=b)):%Y%m%d}.parquet"
            if p.exists():
                q = pd.read_parquet(p)
                if "ISU_NM" in q and len(q): break
        else: continue
        z = q[q.ISU_NM.str.contains(f"{y}{m:02d}") & q.ISU_NM.str.contains("주간")]
        if len(z): g.append((p.stem, float(num(z.SETL_PRC).iloc[0]), float(num(z.SPOT_PRC).iloc[0])))
g = pd.DataFrame(g, columns=["만기일", "결제", "현물"]); g["차"] = (g.결제 - g.현물).abs(); print("만기 선물", len(g), "결제가격=현물 종가", int((g.차 < .011).sum())); print(g[g.차 >= .011].to_string())
