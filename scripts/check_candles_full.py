"""시간별 시세(매주·매월)와 체결 원자료 전 기간 대조. 장외 대량(block)과 묶음(combo) 거래를 뺀 체결만 있는 시간의 종가·고가·저가가 같은지 본다. 손익 계산 없음."""
from pathlib import Path
import pandas as pd
P = Path(__file__).resolve().parents[1]; T = P / "data/raw/deribit_trades"
for ds in (["deribit_option_candles"], ["deribit_option_candles_weekly", "deribit_option_candles_weekly_6d"]):
    z = pd.concat([pd.read_parquet(f) for d in ds for f in (P / "data/raw" / d).glob("*.parquet") if f.stem.replace("-", "")[:6] >= "202411"]).drop_duplicates(["name", "ticks"]); z["d"] = pd.to_datetime(z.ticks, unit="ms").dt.strftime("%Y%m%d"); z = z[(z.d >= "20241121") & (z.d <= "20261229")]; n = nd = ng = only = cl_only = 0; ex = []
    for d, g in z.groupby("d"):
        t = pd.read_parquet(T / f"{d}.parquet", columns=["timestamp", "trade_seq", "instrument_name", "price", "block_trade_id", "combo_id"]); t = t[t.instrument_name.isin(g.name.unique()) & t.block_trade_id.isna() & t.combo_id.isna()].sort_values(["timestamp", "trade_seq"]); t["ticks"] = t.timestamp // 3600000 * 3600000
        a = t.groupby(["instrument_name", "ticks"]).price.agg(["last", "max", "min"]).reset_index(); j = g.merge(a, left_on=["name", "ticks"], right_on=["instrument_name", "ticks"], how="left"); b = j[j["last"].notna()]; n += len(b); x = abs(b.close - b["last"]) > 1e-9; nd += int(x.sum()); ng += int(((abs(b.high - b["max"]) > 1e-9) | (abs(b.low - b["min"]) > 1e-9)).sum()); cl_only += int((j["last"].isna() & (j.volume > 0)).sum())
        if x.any() and len(ex) < 5: ex.append(b[x][["name", "ticks", "close", "last"]].iloc[0].to_dict())
    print(ds[0], "대조한 시간", n, "종가 다름", nd, "고저 다름", ng, "| 수량만 있는 봉(대량·묶음)", cl_only, ex)
