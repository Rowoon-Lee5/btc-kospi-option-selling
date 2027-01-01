"""탐색(판정에 쓰지 않음): 코스피200 매도 변동성과 VKOSPI 비교, 선행연구 기간의 비용별 샤프."""
import io, contextlib, pickle
from pathlib import Path
import numpy as np, pandas as pd
P = Path(__file__).resolve().parents[1]; O = P / "data/processed"
x = pd.read_excel(P.parent / "weekly-option-expiry/data/raw/imported/vkospi.xlsx", header=None); print(x.head(8).to_string())
best = None
for c in x.columns:
    d = pd.to_datetime(x[c], errors="coerce")
    if d.notna().sum() > 500 and d.dt.year.between(2000, 2030).mean() > .8: best = c; break
val = [c for c in x.columns if c != best and pd.to_numeric(x[c], errors="coerce").between(5, 150).mean() > .8][0]
v = pd.Series(pd.to_numeric(x[val], errors="coerce").to_numpy(), index=pd.to_datetime(x[best], errors="coerce")).dropna().sort_index(); v = v[v.index.notna()]; print("VKOSPI", v.index[0].date(), v.index[-1].date(), len(v), v.tail(2).to_dict())
K = pickle.load(open(O / "inputs_k200.pkl", "rb")); T = pd.read_parquet(O / "pnl_v1.parquet"); T = T[(T["var"] == "기본") & (T.mk == "K200")]
R = pd.DataFrame([dict(kind=r["kind"], y=r["week"].year, sale=r["sale"], key=f"{r['week'] + pd.Timedelta(days=1):%Y-%m-%d}" if r["kind"] == "매주" else f"{r['week']:%Y-%m}", series=r["series"], iv=r["sigma"] * 100, vk=v.get(r["sale"], np.nan), vol=min(r["vol"])) for r in K]).merge(T[["kind", "key", "ret"]], on=["kind", "key"])
R["비율"] = R.iv / R.vk; R = R.dropna(subset=["vk"]); print(R[R.y >= 2020].groupby(["kind", "series", "y"]).agg(n=("iv", "size"), 우리=("iv", "median"), VKOSPI=("vk", "median"), 비율중앙=("비율", "median"), 비율최소=("비율", "min"), 손익=("ret", "mean")).round(2).to_string())
w = R[(R.kind == "매주")].copy(); w["거래"] = pd.cut(w.vol, [-1, 0, 50, 500, 1e9], labels=["0", "1~50", "51~500", "500 초과"]); print(w.groupby([w.y == 2026, "거래"], observed=True).agg(n=("iv", "size"), 비율중앙=("비율", "median"), 손익=("ret", "mean")).round(2).to_string())
m = w[w.y < 2026]; print("주 분석: 비율 0.8 미만", (m["비율"] < .8).sum(), "/", len(m)); 
with contextlib.redirect_stdout(io.StringIO()): import explore_gap as g
print("선행연구 기간, 매시간 헤지")
for n, L in (("2020-03~2023-10", g.ls), ("2020-03~2024-04", g.l24), ("2023-11~2025-12", [r for r in g.main if r["week"] > pd.Timestamp("2023-10-06")])):
    for lab, k in (("비용 0", g.Z), ("옵션 비용만(선물 수수료 0)", dict(g.lo, fee_fut=0)), ("선물 0.05% 포함", g.lo)): print(" ", n, lab, g.sh(g.A(L, **dict(k, step=1))))
