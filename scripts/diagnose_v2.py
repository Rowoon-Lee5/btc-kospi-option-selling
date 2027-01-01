"""2차 결과를 본 뒤의 점검(판정에는 쓰지 않음): 금요일-토요일 차이가 매도 가격을 정하는 방식 때문에 생긴 것인지 확인한다.
1) 비용을 모두 뺐을 때의 금-토 차이  2) 우리가 쓴 매도 가격과 그 시각 실제 체결에 찍힌 이론가의 비교(2024-11 이후)  3) 금·토 내재변동성"""
import numpy as np, pandas as pd
from analyze_v2 import RW, H, boot, pnl, price, rows, utc
A, _ = rows("ETH", "2020-03-06", "2026-12-25", 7); B, _ = rows("ETH", "2020-03-06", "2026-12-25", 6)
a, b = [np.array([pnl(r, 0, cost=0) for r in G]) for G in (A, B)]; print("비용 0: 금 %.4f 토 %.4f" % (a.mean(), b.mean()), "차이 평균·구간·p", [round(float(v), 4) for v in boot(a - b, 4)])
print("변동성 평균: 금 %.4f 토 %.4f, 토가 낮은 주 %.0f%%" % (np.mean([r["sigma"] for r in A]), np.mean([r["sigma"] for r in B]), 100 * np.mean([y["sigma"] < x["sigma"] for x, y in zip(A, B)])))
for n, G, d in (("금", A, 7), ("토", B, 6)):
    E = []
    for r in G:
        t = r["week"].tz_localize("UTC") + 8 * H - d * 24 * H; f = RW / "eth_trades_entry" / f"{t:%Y%m%d}.parquet"
        if not f.exists(): continue
        z = pd.read_parquet(f); z["t"] = utc(z.timestamp); x = z.instrument_name.str.split("-", expand=True); e = pd.to_datetime(x[1], format="%d%b%y"); k = pd.to_numeric(x[2], errors="coerce"); z = z[(e == r["week"]) & (k == r["K"]) & (abs(z.t - t) <= .5 * H) & (z.iv > 0)]
        if len(z): E.append((r["sigma"] / (z.iv / 100).median() - 1, r["sigma"] / 1))
    e = np.array([v[0] for v in E]); print(n, "실제 체결과 비교한 주", len(e), "우리 변동성이 체결 변동성보다 높은 폭 평균 %.2f%% 중앙 %.2f%% 표준오차 %.2f%%" % (e.mean() * 100, np.median(e) * 100, e.std(ddof=1) / len(e)**.5 * 100))
