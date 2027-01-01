"""코스피200 옵션 호가 단위(0.05 적용 하한 3 -> 10) 변경일을 하루 단위로 찾는다. 가격 3 이상 10 미만의 실제 거래 종가가 0.05의 배수인 비율."""
from pathlib import Path
import pandas as pd, pyarrow.parquet as pq
M = Path(r"D:\Projects\derivatives-portfolio\els-hedge-sim\data\raw\krx_deriv\KRDRVOPK2I")
fs = [p for p in sorted(M.glob("*.parquet")) if "20150701" <= p.stem <= "20150814" and pq.ParquetFile(p).metadata.num_rows > 0]
d0 = pd.read_parquet(fs[0]); print(len(fs), list(d0.columns)); print(d0.head(2).to_string())
num = lambda s: pd.to_numeric(s.astype(str).str.replace(",", ""), errors="coerce")
C = next(c for c in ("TDD_CLSPRC", "close", "종가") if c in d0); V = next(c for c in ("ACC_TRDVOL", "volume", "거래량") if c in d0)
for p in fs:
    d = pd.read_parquet(p); c, v = num(d[C]), num(d[V]); x = c[(v > 0) & (c >= 3) & (c < 10)]
    y = (x * 100).round().astype(int); print(p.stem, "건수", len(x), "0.05 배수 비율", round(float((y % 5 == 0).mean()), 3))
