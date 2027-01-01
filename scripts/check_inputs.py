"""본 분석 입력의 이상값 점검(손익 계산 없음)."""
import pickle
from pathlib import Path
import numpy as np, pandas as pd
O = Path(__file__).resolve().parents[1] / "data/processed"; b, k = (pickle.load(open(O / f"inputs_{n}.pkl", "rb")) for n in ("btc", "k200"))
f = lambda r: dict(kind=r["kind"], 만기=str(pd.Timestamp(r["expiry"]).date()), 매도=str(pd.Timestamp(r["sale"]).date()), K=r["K"], sigma=round(r["sigma"], 3))
B = pd.DataFrame([{**f(r), "선도차%": (r["Fw"] / r["X"][0] - 1) * 100, "정산차%": (r["settle"] / r["X"][-1] - 1) * 100, "봉": r["n_bars"], "시간": r["hours"]} for r in b])
K = pd.DataFrame([{**f(r), "선물": r["fut_ym"], "선도/지수%": (r["Fw"] / r["X"][0] - 1) * 100, "선물/지수 매도일%": (r["fut"][0] / r["X"][0] - 1) * 100, "선물/지수 만기%": (r["fut"][-1] / r["settle"] - 1) * 100, "하루최대변동%": np.abs(np.diff(np.log(r["X"]))).max() * 100, "거래": r["vol"]} for r in k])
for kd, q in (("매주", 1.0), ("매월", 4)): x = B[(B.kind == kd) & (B["선도차%"].abs() > q)]; print("비트코인", kd, f"선도차 {q}% 초과", len(x)); print(x.sort_values("선도차%", key=abs, ascending=False).head(8).round(2).to_string())
print("비트코인 정산차 큰 것"); print(B.sort_values("정산차%", key=abs, ascending=False).head(4).round(2).to_string()); print("봉 수 5 미만", int((B["봉"] < 5).sum()), "최소", B["봉"].min())
for c in ("선도/지수%", "선물/지수 매도일%", "선물/지수 만기%"): print("코스피200", c); print(K.sort_values(c, key=abs, ascending=False).head(6).round(2).to_string())
print(K[["선도/지수%", "선물/지수 매도일%", "선물/지수 만기%"]].abs().quantile([.5, .9, .99]).round(2).to_string())
u = {id(r) for r in k if np.isnan(r["U"]).any()}; print("U 빈 값", len(u), "비트코인 U 빈 값", sum(np.isnan(r["U"]).any() for r in b))
