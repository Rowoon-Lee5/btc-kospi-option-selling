"""코스피200 자료 점검(손익 계산 없음): 매도일별 등가격 콜·풋 유무와 거래량, 자료가 빈 거래일, VKOSPI 기간."""
import sys
from pathlib import Path
import pandas as pd, pyarrow.parquet as pq
R = Path(r"D:\Projects\derivatives-portfolio"); sys.path.insert(0, str(R / "els-hedge-sim/src"))
from els_sim.vol.implied import parse, second_thursday
OP = R / "els-hedge-sim/data/raw/krx_deriv/KRDRVOPK2I"; FU = R / "els-hedge-sim/data/raw/krx_deriv/KRDRVFUK2I"
v = pd.read_excel(R / "weekly-option-expiry/data/raw/imported/vkospi.xlsx", header=None); print("VKOSPI", v.shape); print(v.head(4).to_string()); print(v.tail(2).to_string())
files = sorted(p for p in OP.glob("*.parquet") if "20091101" <= p.stem)
days = pd.DatetimeIndex([p.stem for p in files if pq.ParquetFile(p).metadata.num_rows > 0]); print("옵션 자료 있는 날", len(days), days[0].date(), days[-1].date())
gap = pd.Series(days).diff().dt.days; print("7일 이상 빈 구간", [(str(days[i-1].date()), str(days[i].date())) for i in gap[gap >= 7].index])
fu = {p.stem for p in FU.glob("*.parquet") if pq.ParquetFile(p).metadata.num_rows > 0}; print("옵션은 있고 선물은 없는 날", sum(d.strftime("%Y%m%d") not in fu for d in days))
out = []
for ym in pd.period_range("2010-01", "2026-12", freq="M"):
    e = second_thursday(ym.year, ym.month, days) if pd.Timestamp(ym.year, ym.month, 1) <= days[-1] and ym.end_time <= days[-1] + pd.Timedelta(days=30) else second_thursday(ym.year, ym.month)
    t = days[days <= e - pd.Timedelta(days=28)][-1]
    o = parse(pd.read_parquet(OP / f"{t:%Y%m%d}.parquet"), days); o = o[(o.expiry.dt.year == ym.year) & (o.expiry.dt.month == ym.month)]
    if o.empty: out.append((str(ym), t.date(), e.date(), None, 0, 0, 0)); continue
    w = o.pivot_table(index="K", columns="cp", values=["settle", "vol"]).dropna(subset=[("settle", "C"), ("settle", "P")])
    k = (w[("settle", "C")] - w[("settle", "P")]).abs().idxmin()      # 콜·풋 가격이 가장 비슷한 행사가 = 선도가에 가장 가까움
    out.append((str(ym), t.date(), e.date(), k, w.loc[k, ("vol", "C")], w.loc[k, ("vol", "P")], len(w)))
d = pd.DataFrame(out, columns=["만기월", "매도일", "만기일", "행사가", "콜거래량", "풋거래량", "행사가수"]); d["간격"] = (pd.to_datetime(d.만기일) - pd.to_datetime(d.매도일)).dt.days
print("월수", len(d), "| 옵션 없음", int(d.행사가.isna().sum()), "| 콜 또는 풋 거래 0", int(((d.콜거래량.fillna(0) == 0) | (d.풋거래량.fillna(0) == 0)).sum())); print("간격 분포", d.간격.value_counts().to_dict())
print("다음 매도일이 앞 만기보다 빠른 달", int((pd.to_datetime(d.매도일).shift(-1) < pd.to_datetime(d.만기일)).sum()))
d["연도"] = d.만기월.str[:4]; print(d.groupby("연도")[["콜거래량", "풋거래량"]].median().T.to_string()); print(d[(d.콜거래량.fillna(0) < 10) | (d.풋거래량.fillna(0) < 10)].to_string()); print(d.tail(3).to_string())
d.to_csv(R / "btc-kospi-option-selling/data/processed/k200_entry_coverage.csv", index=False, encoding="utf-8-sig")
