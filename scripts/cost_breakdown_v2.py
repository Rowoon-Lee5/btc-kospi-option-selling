"""2차 규칙(금요일 매도, 델타 0.1 폭 헤지)의 비용을 항목별로 나눈다. 항목을 하나씩 0으로 두고 손익이 얼마나 늘어나는지 잰다."""
import numpy as np
import analyze_v2 as a
base = dict(a.FEE); m = lambda G, slip=.015, **k: np.mean([a.pnl(r, slip, **k) for r in G])
for cur, end in (("BTC", "2025-12-26"), ("ETH", "2026-12-25")):
    G, _ = a.rows(cur, "2020-03-06", end, 7); net, gross = m(G), m(G, 0, cost=0); out = {"옵션 체결 비용": m(G, 0) - net}
    for n, k in (("선물 수수료", "perp"), ("옵션 수수료", "opt"), ("정산 수수료", "sett")): a.FEE[k] = 0; out[n] = m(G) - net; a.FEE.update(base)
    for r in G: r["fund"] = r["fund"] * 0
    out["자금조달"] = m(G) - net
    print(cur, len(G), "비용 전 %.2f 비용 뒤 %.2f 비용 %.2f 항목 합 %.2f" % tuple(100 * x for x in (gross, net, gross - net, sum(out.values()))), {k: round(100 * v, 2) for k, v in out.items()}, "받은 가격/기초가격 평균 %.2f%%" % (100 * np.mean([sum(r["prem"]) for r in G])), flush=True)
