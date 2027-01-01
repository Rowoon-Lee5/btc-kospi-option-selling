"""빠진 주 확인: 코스피200 2025-10 월물(최종거래일 2025-10-02)을 9월 26일에 매도할 수 있는지, 비트코인 2020-05-29 만기의 이웃 행사가 거래. 손익은 계산하지 않는다."""
import sys
from pathlib import Path
import pandas as pd, pyarrow.parquet as pq
P = Path(__file__).resolve().parents[1]; R = P.parent; sys.path[:0] = [str(R / "els-hedge-sim/src"), str(R / "weekly-option-expiry/src")]
from els_sim.vol.implied import parse
M = R / "els-hedge-sim/data/raw/krx_deriv/KRDRVOPK2I"
days = pd.DatetimeIndex([p.stem for p in sorted(M.glob("*.parquet")) if p.stem >= "20190901" and pq.ParquetFile(p).metadata.num_rows > 0])
print("2025-09-24~10-15 거래일:", [f"{x:%m-%d}" for x in days if "2025-09-24" <= str(x.date()) <= "2025-10-15"])
for t in ("20250926", "20251001", "20251002", "20251010"):
    if not (M / f"{t}.parquet").exists(): print(t, "파일 없음"); continue
    o = parse(pd.read_parquet(M / f"{t}.parquet"), days); e = o.groupby("expiry").size(); print(t, "만기별 종목 수", {str(k.date()): int(v) for k, v in list(e.items())[:3]})
    x = o[(o.expiry.dt.year == 2025) & (o.expiry.dt.month == 10)]
    if len(x):
        w = x.pivot_table(index="K", columns="cp", values=["settle", "vol"]).dropna(); k = (w[("settle", "C")] - w[("settle", "P")]).abs().idxmin(); print("  10월물 등가격", k, w.loc[k].to_dict())
z = pd.concat([pd.read_parquet(f) for d in ("deribit_option_candles_weekly", "deribit_option_candles_weekly_6d") if (f := P / f"data/raw/{d}/20200529.parquet").exists()]).drop_duplicates(["name", "ticks"])
z["t"] = pd.to_datetime(z.ticks, unit="ms", utc=True); t = pd.Timestamp("2020-05-23 08:00", tz="UTC")
perp = pd.read_parquet(P / "data/raw/deribit_market/perp_1h.parquet"); perp.index = pd.to_datetime(perp.timestamp, unit="ms", utc=True); print("비트코인 매도 시점 가격", perp.open[t])
for h in (12, 24, 48):
    w = z[(z.volume > 0) & (z.t >= t - pd.Timedelta(hours=h)) & (z.t < t)]; print(h, "시간", w.groupby(["K", "cp"]).volume.agg(["size", "sum"]).round(1).to_dict("index"))
