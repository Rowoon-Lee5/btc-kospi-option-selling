"""코스피200 옵션 호가 단위가 해마다 규칙과 맞는지: 거래된 종가 중 가격 3 미만 / 3~10 / 10 이상에서 0.05 배수 비율. 매월 15일 무렵 하루씩."""
from pathlib import Path
import pandas as pd, pyarrow.parquet as pq
M = Path(r"D:\Projects\derivatives-portfolio\els-hedge-sim\data\raw\krx_deriv\KRDRVOPK2I"); R = []
num = lambda s: pd.to_numeric(s.astype(str).str.replace(",", ""), errors="coerce")
fs = [p for p in sorted(M.glob("*.parquet")) if p.stem >= "20100101"]; seen = set()
for p in fs:
    k = p.stem[:6]
    if k in seen or p.stem[6:] < "12" or pq.ParquetFile(p).metadata.num_rows == 0: continue
    seen.add(k); d = pd.read_parquet(p); c = num(d.TDD_CLSPRC)[num(d.ACC_TRDVOL) > 0].dropna(); R.append(pd.DataFrame({"년": p.stem[:4], "구간": pd.cut(c, [0, 3, 10, 1e9], right=False, labels=["3미만", "3~10", "10이상"]), "m": (c * 100).round().astype(int) % 5 == 0}))
d = pd.concat(R); print(d.groupby(["년", "구간"], observed=True).m.agg(["size", "mean"]).unstack().round(3).to_string())
