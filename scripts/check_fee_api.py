"""데리빗 공개 API의 상품 목록에 적힌 수수료율(maker_commission, taker_commission)을 만기 시기별로 확인한다.
만기 지난 상품의 값이 그때 요율인지, 지금 요율로 채워진 것인지 구분하려는 것이다. 요청 제한이 나오면 바로 멈춘다."""
import json, time, urllib.parse, urllib.request
import pandas as pd
W, HI = "https://www.deribit.com/api/v2/public/", "https://history.deribit.com/api/v2/public/"
def get(m, base=W, **k):
    with urllib.request.urlopen(base + m + "?" + urllib.parse.urlencode(k), timeout=90) as r: time.sleep(1); return json.load(r)["result"]
pd.set_option("display.width", 200)
for cur in ("BTC", "ETH"):
    r = [get("get_instrument", instrument_name=f"{cur}-PERPETUAL")]; print({k: r[0].get(k) for k in ("instrument_name", "maker_commission", "taker_commission", "max_liquidation_commission")})
    for base, kind in ((HI, "option"), (HI, "future"), (W, "option"), (W, "future")):
        x = pd.DataFrame(get("get_instruments", base, currency=cur, kind=kind, expired="true", include_old="true")); x["y"] = pd.to_datetime(x.expiration_timestamp, unit="ms").dt.to_period("Q"); c = [v for v in ("maker_commission", "taker_commission") if v in x]
        print(cur, kind, base[8:20], len(x), c); print(x.groupby(["y"] + c).size().to_string() if c else list(x.columns), flush=True)
