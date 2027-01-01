"""데리빗 상품 기록에 남은 수수료율이 바뀐 시점을 만기일로 좁히고, 무기한 선물의 호가 단위를 확인한다. 결과 표는 docs/params/deribit_fee_history.csv."""
import json, time, urllib.parse, urllib.request
from pathlib import Path
import pandas as pd
HI, W = "https://history.deribit.com/api/v2/public/", "https://www.deribit.com/api/v2/public/"
def get(m, base=HI, **k):
    with urllib.request.urlopen(base + m + "?" + urllib.parse.urlencode(k), timeout=90) as r: time.sleep(1); return json.load(r)["result"]
T = []
for cur in ("BTC", "ETH"):
    p = get("get_instrument", W, instrument_name=f"{cur}-PERPETUAL"); print(cur, {k: p.get(k) for k in ("tick_size", "tick_size_steps", "maker_commission", "taker_commission", "creation_timestamp")})
    for kind in ("future", "option"):
        x = pd.DataFrame(get("get_instruments", currency=cur, kind=kind, expired="true", include_old="true")); x = x[x.expiration_timestamp > 1577836800000].sort_values("expiration_timestamp"); x["exp"] = pd.to_datetime(x.expiration_timestamp, unit="ms")
        g = x.groupby(["maker_commission", "taker_commission"]).agg(처음만기=("exp", "min"), 마지막만기=("exp", "max"), 개수=("exp", "size"), 호가단위=("tick_size", lambda v: sorted(set(v))[:4]), 예=("instrument_name", "last")).reset_index(); g.insert(0, "상품", f"{cur} {kind}"); T.append(g); print(g.to_string())
        if kind == "future": print(x[x.exp > "2026-07-01"][["instrument_name", "exp", "taker_commission"]].query("taker_commission==0.0005 or instrument_name.str.contains('26')").head(45).to_string())
D = Path(__file__).resolve().parents[1] / "docs/params"; D.mkdir(exist_ok=True); pd.concat(T).to_csv(D / "deribit_fee_history.csv", index=False, encoding="utf-8-sig")
