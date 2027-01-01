"""시간별 시세(봉)가 실제 체결과 같은지 대조하고, 매도 체결이 이론가(mark)보다 얼마나 낮은지 잰다. 손익 계산 없음."""
from pathlib import Path
import numpy as np, pandas as pd
P = Path(__file__).resolve().parents[1]; T = P / "data/raw/deribit_trades"; tot = []
for f in sorted((P / "data/raw/deribit_option_candles").glob("*.parquet")):
    if f.stem < "2024-12": continue
    z = pd.read_parquet(f); z = z[z.volume > 0]; days = pd.to_datetime(z.ticks, unit="ms").dt.strftime("%Y%m%d").unique(); ok = [x for x in days if (T / f"{x}.parquet").exists()]
    if not ok: continue
    t = pd.concat([pd.read_parquet(T / f"{x}.parquet", columns=["timestamp", "trade_seq", "instrument_name", "price", "amount"]) for x in ok]); t = t[t.instrument_name.isin(z.name.unique())].sort_values(["timestamp", "trade_seq"]); t["ticks"] = t.timestamp // 3600000 * 3600000
    g = t.groupby(["instrument_name", "ticks"]).agg(c=("price", "last"), hi=("price", "max"), lo=("price", "min"), v=("amount", "sum")).reset_index()
    z = z[pd.to_datetime(z.ticks, unit="ms").dt.strftime("%Y%m%d").isin(ok)]; j = z.merge(g, left_on=["name", "ticks"], right_on=["instrument_name", "ticks"], how="outer", indicator=True)
    b = j[j._merge == "both"]; tot.append((f.stem, len(j), int((j._merge == "left_only").sum()), int((j._merge == "right_only").sum()), int((abs(b.close - b.c) > 1e-9).sum()), int((abs(b.high - b.hi) > 1e-9).sum() + (abs(b.low - b.lo) > 1e-9).sum()), int((abs(b.volume - b.v) > 1e-6).sum())))
print(pd.DataFrame(tot, columns=["만기월", "시간봉수", "봉에만", "체결에만", "종가다름", "고저다름", "수량다름"]).to_string())
s = []
for f in sorted(T.glob("*.parquet")):
    d = pd.read_parquet(f, columns=["timestamp", "instrument_name", "price", "mark_price", "iv", "index_price", "direction"]); n = d.instrument_name.str.split("-", expand=True); d["K"] = n[2].astype(float); e = pd.to_datetime(n[1], format="%d%b%y"); d["dte"] = (e - pd.to_datetime(d.timestamp, unit="ms")).dt.days
    d = d[d.dte.between(21, 35) & (abs(d.K / d.index_price - 1) < .03) & (d.mark_price > 0)]; d["gap"] = (d.price / d.mark_price - 1) * 100; s.append(d[["direction", "gap"]].assign(m=f.stem[:6]))
s = pd.concat(s); print("이론가 대비 체결가 차이(%) 중앙값·평균·건수"); print(s.groupby("direction").gap.agg(["median", "mean", "count"]).round(2).to_string()); print(s.groupby(["m", "direction"]).gap.median().unstack().round(2).to_string())
