"""매도일을 만기 6일 전(토 08:00 UTC)으로 할 때: 7일 전 기준으로 받은 행사가 3개에 6일 전 최근접 행사가가 들어 있는지, 매도 전 거래가 있는지 확인. 손익은 계산하지 않는다."""
from pathlib import Path
import pandas as pd
P = Path(__file__).resolve().parents[1]; D = P / "data/raw/deribit_option_candles_weekly"
d = pd.read_parquet(P / "data/raw/deribit_market/instruments_expired.parquet")
d["exp"] = pd.to_datetime(d.expiration_timestamp, unit="ms", utc=True); d["cre"] = pd.to_datetime(d.creation_timestamp, unit="ms", utc=True)
perp = pd.read_parquet(P / "data/raw/deribit_market/perp_1h.parquet"); perp.index = pd.to_datetime(perp.timestamp, unit="ms", utc=True)
def near(x, s, n):
    c = x.groupby("strike").option_type.nunique(); return sorted(c[c == 2].index, key=lambda k: abs(k - s))[:n]
R = []
for m in pd.date_range("2020-03-06", "2026-12-25", freq="W-FRI"):
    e = (m + pd.Timedelta(hours=8)).tz_localize("UTC"); r = {"만기": f"{m:%Y%m%d}", "연도": m.year}; x = d[d.exp == e]
    for n in (7, 6):
        t = e - pd.Timedelta(days=n); r[f"S{n}"] = perp.open[t]; r[f"K{n}"] = near(x[x.cre <= t], r[f"S{n}"], 3)
    r["최근접포함"] = r["K6"][0] in r["K7"]; r["거리%"] = abs(r["K6"][0] / r["S6"] - 1) * 100
    r["받은것거리%"] = min(abs(k / r["S6"] - 1) for k in r["K7"]) * 100
    f = D / f"{r['만기']}.parquet"; r["수집"] = f.exists()
    if r["수집"]:
        z = pd.read_parquet(f); z["t"] = pd.to_datetime(z.ticks, unit="ms", utc=True); z = z[z.volume > 0]
        for n in (7, 6):
            t = e - pd.Timedelta(days=n); k = min(r["K7"], key=lambda k: abs(k - r[f"S{n}"]))
            for h in (6, 12, 24):
                w = z[(z.K == k) & (z.t >= t - pd.Timedelta(hours=h)) & (z.t < t)]; r[f"{n}일전_{h}h"] = w.cp.nunique() == 2
                if h == 24: r[f"{n}일전_24h거래량"] = w.volume.sum()
    R.append(r)
q = pd.DataFrame(R); q.to_csv(P / "data/processed/btc_weekly_6d_check.csv", index=False, encoding="utf-8-sig")
print("전체 주", len(q), "| 6일 전 최근접 행사가가 받은 3개에 없음:", (~q["최근접포함"]).sum())
print(q.groupby("연도").agg(주=("만기", "size"), 포함=("최근접포함", "sum"), 거리평균=("거리%", "mean"), 거리최대=("거리%", "max"), 받은것평균=("받은것거리%", "mean"), 받은것최대=("받은것거리%", "max")).round(2).to_string())
c = q[q["수집"]]; b = [f"{n}일전_{h}h" for n in (7, 6) for h in (6, 12, 24)]
print("수집된 주", len(c), "콜·풋 모두 거래 있는 주(받은 것 중 최근접)"); print(c[b].astype(bool).sum().to_string())
print("24h 거래량 중앙값", c["7일전_24h거래량"].median(), c["6일전_24h거래량"].median())
