"""탐색(판정에 쓰지 않음): (1) 비트코인 비용 구성 (2) Lucic·Sepp 조건에 맞춰 갈 때 샤프지수 변화 (3) 2026년 코스피200 주별 확인."""
import json, pickle
from pathlib import Path
import numpy as np, pandas as pd
from engine import btc, k200, delta, price, iv
P = Path(__file__).resolve().parents[1]; O = P / "data/processed"; C = json.loads((P / "docs/costs_v1.json").read_text(encoding="utf-8")); c = C["base"]
B = [r for r in pickle.load(open(O / "inputs_btc.pkl", "rb")) if r["kind"] == "매주"]; K = [r for r in pickle.load(open(O / "inputs_k200.pkl", "rb")) if r["kind"] == "매주"]
q = pd.read_parquet(P / "data/raw/deribit_market/perp_1h.parquet").drop_duplicates("timestamp"); q.index = pd.to_datetime(q.timestamp, unit="ms", utc=True); op = q.open
f = pd.read_parquet(P / "data/raw/deribit_market/funding_1h.parquet").drop_duplicates("timestamp"); f.index = pd.to_datetime(f.timestamp, unit="ms", utc=True); fd = f.interest_1h
main = [r for r in B if r["week"] <= pd.Timestamp("2025-12-26")]
def run(r, step=24, **k):
    n = round(r["times"][0] * 8760 / step); ts = pd.DatetimeIndex([r["sale"] + pd.Timedelta(hours=step * i) for i in range(n + 1)]); X = op.reindex(ts).to_numpy(float); t = np.arange(n, -1, -1) * step / 8760
    s = fd.reindex(pd.date_range(ts[0] + pd.Timedelta(hours=1), ts[-1], freq="h")).fillna(0).to_numpy()[:n * step].reshape(n, step).sum(1) if k.pop("fund", True) else None
    return btc(X, X, t, r["K"], r["sigma"], r["prem"], r["settle"], s, U=X * (1 + (r["Fw"] / X[0] - 1) * t / t[0]), **k)
Z = dict(fee_opt=0, cap=1, fee_set=0, fee_fut=0, slip=0); A = lambda L, **k: np.array([(lambda z: z["net"] / z["recv"])(run(r, **k)) for r in L])
print("(1) 비용 구성, 받은 가격 대비 평균 %"); g = A(main, fund=False, **Z).mean(); full = dict(fee_opt=c["btc_opt"], cap=c["btc_cap"], fee_set=c["btc_set"], fee_fut=c["btc_perp"], slip=c["slip_week"]); print("비용 전", round(g * 100, 2))
for n, k in (("자금조달", dict(Z, fund=True)), ("옵션 수수료", dict(Z, fund=False, fee_opt=c["btc_opt"], cap=c["btc_cap"])), ("정산 수수료", dict(Z, fund=False, fee_set=c["btc_set"], cap=c["btc_cap"])), ("선물 수수료", dict(Z, fund=False, fee_fut=c["btc_perp"])), ("옵션 체결 비용", dict(Z, fund=False, slip=c["slip_week"]))): print(" ", n, round((g - A(main, **k).mean()) * 100, 2))
print("  비용 뒤", round(A(main, **full).mean() * 100, 2))
def sh(x): x = np.asarray(x); return f"n {len(x)} 평균 {x.mean()*100:+.2f}% 표준편차 {x.std(ddof=1)*100:.1f}% 샤프 {x.mean()/x.std(ddof=1)*np.sqrt(52):+.2f} t {x.mean()/x.std(ddof=1)*np.sqrt(len(x)):+.2f}"
print("(2) 샤프 변화"); lo = dict(full, slip=.005); ls = [r for r in main if r["week"] <= pd.Timestamp("2023-10-06")]; l24 = [r for r in main if r["week"] <= pd.Timestamp("2024-04-30")]
for n, L, k in (("기본", main, full), ("+ 매시간 헤지", main, dict(full, step=1)), ("+ 체결 비용 0.5%", main, dict(lo, step=1)), ("+ 기간 2023-10까지", ls, dict(lo, step=1)), ("+ 기간 2024-04까지", l24, dict(lo, step=1)), ("하루 헤지·0.5%·2023-10까지", ls, lo), ("매시간·비용 0 전체", main, dict(Z, step=1))): print(" ", n, sh(A(L, **k)))
def coin(r, k):      # 명목 1코인당 손익(코인 수익률에 가깝게): 달러 손익 / 매도 시점 가격
    z = run(r, **k); return z["net"] / r["F0"]
for n, L in (("명목 대비, 매시간·0.5%·2023-10까지", ls), ("명목 대비, 매시간·0.5%·2024-04까지", l24), ("명목 대비, 매시간·0.5%·전체", main)): x = np.array([coin(r, dict(lo, step=1)) for r in L]); print(" ", n, sh(x), f"연 {x.mean()*5200:.1f}%")
print("(3) 코스피200 2026"); T = pd.read_parquet(O / "pnl_v1.parquet"); R = []
for r in K:
    if r["week"].year != 2026: continue
    z = k200(r["U"], r["fut"], r["times"], r["K"], r["sigma"], r["prem"], r["settle"], c["k_opt"], c["k_fut"], .02, .025); lr = np.diff(np.log(r["X"])); R.append(dict(만기=str(r["expiry"].date()), 매도=str(r["sale"].date()), 종류=r["series"], 지수=r["X"][0], 정산=r["settle"], 이동=(r["settle"] / r["X"][0] - 1) * 100, 내재=r["sigma"] * 100, 실현=np.sqrt((lr**2).sum() / r["times"][0]) * 100, 하루최대=np.abs(lr).max() * 100, 콜=r["vol"][0], 풋=r["vol"][1], 손익=z["net"] / z["recv"] * 100))
d = pd.DataFrame(R); print(d.round(1).to_string()); d["거래"] = np.where(d[["콜", "풋"]].min(axis=1) == 0, "거래 0", np.where(d[["콜", "풋"]].min(axis=1) < 50, "50 미만", "50 이상"))
print(d.groupby("거래")[["손익", "내재", "실현"]].agg(["size", "mean", "median"]).round(1).to_string()); print(d.groupby("종류")[["손익", "내재", "실현"]].agg(["size", "mean", "median"]).round(1).to_string()); print("전체", d[["손익", "내재", "실현"]].agg(["mean", "median"]).round(1).to_string(), "실현>내재", (d["실현"] > d["내재"]).sum(), "/", len(d)); print("최악 5주 뺀 평균", round(d["손익"].sort_values().iloc[5:].mean(), 1))
