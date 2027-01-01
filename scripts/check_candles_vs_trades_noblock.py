"""시간별 시세(봉)가 실제 체결과 같은지 대조하고, 매도 체결이 이론가(mark)보다 얼마나 낮은지 잰다. 손익 계산 없음."""
from pathlib import Path
import numpy as np, pandas as pd
P = Path(__file__).resolve().parents[1]; T = P / "data/raw/deribit_trades"; tot = []
for f in sorted((P / "data/raw/deribit_option_candles").glob("*.parquet")):
    if f.stem < "2024-12": continue
    z = pd.read_parquet(f); z = z[z.volume > 0]; days = pd.to_datetime(z.ticks, unit="ms").dt.strftime("%Y%m%d").unique(); ok = [x for x in days if (T / f"{x}.parquet").exists()]
    if not ok: continue
    t = pd.concat([pd.read_parquet(T / f"{x}.parquet", columns=["timestamp", "trade_seq", "instrument_name", "price", "amount", "block_trade_id", "combo_id"]) for x in ok]); t = t[t.instrument_name.isin(z.name.unique())].sort_values(["timestamp", "trade_seq"]); t = t[t.block_trade_id.isna()]; t["ticks"] = t.timestamp // 3600000 * 3600000
    g = t.groupby(["instrument_name", "ticks"]).agg(c=("price", "last"), hi=("price", "max"), lo=("price", "min"), v=("amount", "sum")).reset_index()
    z = z[pd.to_datetime(z.ticks, unit="ms").dt.strftime("%Y%m%d").isin(ok)]; j = z.merge(g, left_on=["name", "ticks"], right_on=["instrument_name", "ticks"], how="outer", indicator=True)
    b = j[j._merge == "both"]; tot.append((f.stem, len(j), int((j._merge == "left_only").sum()), int((j._merge == "right_only").sum()), int((abs(b.close - b.c) > 1e-9).sum()), int((abs(b.high - b.hi) > 1e-9).sum() + (abs(b.low - b.lo) > 1e-9).sum()), int((abs(b.volume - b.v) > 1e-6).sum())))
print(pd.DataFrame(tot, columns=["만기월", "시간봉수", "봉에만", "체결에만", "종가다름", "고저다름", "수량다름"]).to_string())
