"""공개용 결과 파일을 만든다: 요약표와 1회별 손익 비율만. 옵션 가격, 변동성, 행사가, 거래량은 넣지 않는다."""
from pathlib import Path
import pandas as pd
P = Path(__file__).resolve().parents[1]; R = P / "results"; R.mkdir(exist_ok=True)
pd.read_csv(P / "data/processed/summary_v1.csv", encoding="utf-8-sig").round(5).to_csv(R / "summary_v1.csv", index=False, encoding="utf-8-sig")
t = pd.read_parquet(P / "data/processed/pnl_v1.parquet"); t = t[t["var"] == "기본"][["mk", "kind", "key", "ret"]]; t["ret"] = t.ret.round(4)
t.rename(columns={"mk": "시장", "kind": "주기", "key": "만기", "ret": "비용뒤_손익비율"}).to_csv(R / "pnl_v1.csv", index=False, encoding="utf-8-sig"); print(len(t))
