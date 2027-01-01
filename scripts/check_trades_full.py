"""체결 원자료 점검: 빠진 날, 중복, 날짜 경계, 등가격 매도 체결이 이론가(mark)보다 얼마나 불리했는지(만기 5~7일, 21~35일). 손익은 계산하지 않는다."""
from pathlib import Path
import numpy as np, pandas as pd
P = Path(__file__).resolve().parents[1]; D = P / "data/raw/deribit_trades"; fs = sorted(D.glob("*.parquet"))
want = pd.date_range("2024-11-21", "2026-12-29"); have = {f.stem.replace("-", "") for f in fs}; miss = [f"{d:%Y%m%d}" for d in want if f"{d:%Y%m%d}" not in have]
print("파일", len(fs), "/", len(want), "빠진 날", len(miss), miss[:3])
R, n, dup, zero, bad = [], 0, 0, [], 0; prev = set()
for f in fs:
    d = pd.read_parquet(f)
    if n == 0: print(list(d.columns))
    if not len(d): zero.append(f.stem); continue
    n += len(d); ids = set(d.trade_id); dup += len(d) - len(ids) + len(ids & prev); prev = ids
    t = pd.to_datetime(d.timestamp, unit="ms", utc=True); bad += int((t.dt.strftime("%Y%m%d") != f.stem.replace("-", "")).sum())
    d = d.assign(t=t); d = d[d.instrument_name.str.startswith("BTC-")]
    for c in ("block_trade_id", "combo_id", "block_rfq_id"):
        if c in d: d = d[d[c].isna()]
    p = d.instrument_name.str.split("-", expand=True); d["K"] = pd.to_numeric(p[2].str.replace("d", "."), errors="coerce"); e = pd.to_datetime(p[1], format="%d%b%y", utc=True) + pd.Timedelta(hours=8)
    d["tau"] = (e - d.t).dt.total_seconds() / 86400; d = d[(abs(d.K / d.index_price - 1) < .03) & (d.mark_price > 0) & (((d.tau >= 5) & (d.tau <= 7)) | ((d.tau >= 21) & (d.tau <= 35)))]
    R.append(d[["t", "direction", "price", "mark_price", "amount", "tau"]])
print("체결", n, "중복", dup, "거래 없는 날", zero, "날짜가 다른 체결", bad)
q = pd.concat(R); q["차이%"] = (q.price / q.mark_price - 1) * 100; q["만기"] = np.where(q.tau <= 7, "5~7일", "21~35일"); q["반기"] = q.t.dt.year.astype(str) + np.where(q.t.dt.month <= 6, "상", "하")
q["토요일7~9시"] = (q.t.dt.dayofweek == 5) & q.t.dt.hour.between(7, 8)
g = lambda x: pd.Series({"건수": len(x), "중앙": x["차이%"].median(), "평균": x["차이%"].mean(), "하위10%": x["차이%"].quantile(.1), "수량가중": np.average(x["차이%"], weights=x.amount)})
s = q[q.direction == "sell"]
print("매도 체결의 이론가 대비 차이(%)"); print(s.groupby("만기")[["차이%", "amount"]].apply(g).round(2).to_string()); print(s.groupby(["만기", "반기"])[["차이%", "amount"]].apply(g).round(2).to_string())
x = s[(s["만기"] == "5~7일") & s["토요일7~9시"]]; print("토요일 07~09시 UTC, 5~7일물"); print(g(x).round(2).to_dict() if len(x) else "없음")
b = q[q.direction == "buy"]; print("매수 체결"); print(b.groupby("만기")[["차이%", "amount"]].apply(g).round(2).to_string())
