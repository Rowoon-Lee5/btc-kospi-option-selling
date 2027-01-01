"""매도 가격 규칙을 정하기 위한 점검(손익 계산 없음): 매도 시점(08시) '이전' 체결만 써도 되는지, 가장 가까운 행사가에 콜·풋이 있는지."""
from pathlib import Path
import pandas as pd
P = Path(__file__).resolve().parents[1]; perp = pd.read_parquet(P / "data/raw/deribit_market/perp_1h.parquet"); perp.index = pd.to_datetime(perp.timestamp, unit="ms", utc=True); out = []
for f in sorted((P / "data/raw/deribit_option_candles").glob("*.parquet")):
    m = pd.Period(f.stem); e = pd.Timestamp(m.end_time.date()); e -= pd.Timedelta(days=(e.weekday() - 4) % 7); t = (e + pd.Timedelta(hours=8)).tz_localize("UTC") - pd.Timedelta(days=28)
    z = pd.read_parquet(f); z["t"] = pd.to_datetime(z.ticks, unit="ms", utc=True); s = perp.open[t]; ks = sorted(z.K.unique(), key=lambda k: abs(k - s)); z = z[z.volume > 0]; r = {"m": f.stem, "n봉": len(z)}
    for h in (6, 12, 24, 48):
        w = z[(z.t >= t - pd.Timedelta(hours=h)) & (z.t < t)]; r[f"최근접1개_콜풋_{h}"] = w[w.K == ks[0]].cp.nunique() == 2; r[f"최근접3개중_{h}"] = any(w[w.K == k].cp.nunique() == 2 for k in ks[:3]); r[f"콜또는풋_최근접3_{h}"] = w[w.K.isin(ks[:3])].cp.nunique() >= 1
    out.append(r)
q = pd.DataFrame(out).set_index("m"); print("월수", len(q)); print(q.drop(columns="n봉").sum().to_string()); print("24시간 이전 최근접3 없음", q.index[~q["최근접3개중_24"]].tolist()); print("6시간 이전 콜/풋 하나도 없음", q.index[~q["콜또는풋_최근접3_6"]].tolist())
