"""코스피200 주간 만기 점검(손익 계산 없음): 매주 목요일 만기 7일 전에 다음 주 만기의 등가격 콜·풋이 있고 거래됐는지.
둘째 목요일은 위클리가 없으므로 월물을 쓴다."""
import sys
from pathlib import Path
import pandas as pd, pyarrow.parquet as pq
R = Path(r"D:\Projects\derivatives-portfolio"); sys.path[:0] = [str(R / "els-hedge-sim/src"), str(R / "weekly-option-expiry/src")]
from els_sim.vol.implied import parse
from wkopt.weekly import parse_day, rule_expiry
A = R / "els-hedge-sim/data/raw/krx_deriv"; M = A / "KRDRVOPK2I"; W = [R / "weekly-option-expiry/data/raw/krx_deriv/KRDRVOPWKI", A / "KRDRVOPWKI"]
days = pd.DatetimeIndex([p.stem for p in sorted(M.glob("*.parquet")) if p.stem >= "20190901" and pq.ParquetFile(p).metadata.num_rows > 0])
def wk(t):
    for b in W:
        f = b / f"{t:%Y%m%d}.parquet"
        if f.exists() and pq.ParquetFile(f).metadata.num_rows > 0: return parse_day(pd.read_parquet(f), t)
    return pd.DataFrame()
out = []
for th in pd.date_range("2023-01-05", "2026-12-24", freq="W-THU"):
    n = (th.day - 1) // 7 + 1; e = rule_expiry(th.year, th.month, "W", n, days); t = days[days > th - pd.Timedelta(days=7)][0]
    if n == 2:
        o = parse(pd.read_parquet(M / f"{t:%Y%m%d}.parquet"), days); o = o[(o.expiry.dt.year == th.year) & (o.expiry.dt.month == th.month)].rename(columns={"vol": "volume"}); k = "월물"
    else:
        o = wk(t); k = "위클리"
        if len(o): o = o[o.code == f"{th.year}{th.month:02d}W{n}"]
    r = dict(목요일=th.date(), 만기일=e.date(), 매도일=t.date(), 종류=k, 간격=(e - t).days, 행사가=None, 콜=0, 풋=0)
    if len(o):
        w = o.pivot_table(index="K", columns="cp", values=["settle", "volume"]).dropna(subset=[("settle", "C"), ("settle", "P")]); w = w[(w[("settle", "C")] > 0) & (w[("settle", "P")] > 0)]
        if len(w): x = (w[("settle", "C")] - w[("settle", "P")]).abs().idxmin(); r.update(행사가=x, 콜=w.loc[x, ("volume", "C")], 풋=w.loc[x, ("volume", "P")])
    out.append(r)
d = pd.DataFrame(out); d["콜"] = d.콜.fillna(0); d["풋"] = d.풋.fillna(0); d["년"] = pd.to_datetime(d.목요일).dt.year
print("주 수", len(d), "| 등가격 없음", int(d.행사가.isna().sum()), "| 콜 또는 풋 거래 0", int(((d.콜 == 0) | (d.풋 == 0)).sum())); print("간격", d.간격.value_counts().to_dict(), "종류", d.종류.value_counts().to_dict())
print(d.groupby(["년", "종류"])[["콜", "풋"]].median().unstack().round(0).to_string()); print(d[d.행사가.isna()].to_string()); d.to_csv(R / "btc-kospi-option-selling/data/processed/k200_weekly_entry_coverage_6d.csv", index=False, encoding="utf-8-sig")
