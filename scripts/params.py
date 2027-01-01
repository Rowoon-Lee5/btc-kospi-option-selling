"""비용 값은 모두 docs/params/costs_v3.json에서만 읽는다. 출처가 없거나 '가정'인 값이 하나라도 있으면 계산을 멈춘다.
사용: python params.py   점검하고 docs/params/PARAM_REGISTRY.md를 만든다"""
import json, re, sys
from pathlib import Path
import pandas as pd
P = Path(__file__).resolve().parents[1]; F = P / "docs/params/costs_v3.json"; KIND = {"공식", "실측", "문헌", "하한"}
def check(d):
    bad = []
    for k, v in d.items():
        s = v.get("source") or []
        if v.get("kind") not in KIND: bad.append(f"{k}: 근거 종류가 {v.get('kind')}")
        if not s or not any(re.search(r"https?://|docs/|scripts/|API|호가", x) for x in s): bad.append(f"{k}: 출처 없음")
        if not v.get("checked"): bad.append(f"{k}: 확인한 날짜 없음")
        if "gap" not in v: bad.append(f"{k}: 모르는 부분(gap)을 적지 않음")
        if v.get("kind") in ("문헌", "공식") and not any("http" in x for x in s): bad.append(f"{k}: {v['kind']}인데 링크 없음")
    return bad
def scan():
    """계산 코드에 수수료 숫자를 직접 적었는지 찾는다."""
    bad = []
    for f in ("analyze_v3.py",):
        g = P / "scripts" / f
        if g.exists(): bad += [f"{f}:{i} 비용 숫자를 코드에 직접 적음: {l.strip()[:80]}" for i, l in enumerate(g.read_text(encoding="utf-8").splitlines(), 1) if re.search(r"(fee|slip|cost|perp|opt|sett)\w*\s*=\s*0?\.\d*[1-9]", l)]
    return bad
def load():
    d = json.loads(F.read_text(encoding="utf-8")); bad = check(d) + scan()
    if bad: sys.exit("근거 없는 값이 있어 계산하지 않음:\n" + "\n".join(bad))
    return {k: ([(pd.Timestamp(t), x) for t, x in v["value"]] if isinstance(v["value"], list) else v["value"]) for k, v in d.items()}
def at(table, t): return [x for s, x in table if s <= t][-1]
if __name__ == "__main__":
    d = json.loads(F.read_text(encoding="utf-8")); load(); ok = check({"시험": {"value": .01, "kind": "가정", "source": []}}); assert len(ok) >= 3, "점검기가 가정값을 잡지 못함"
    L = ["# 비용 값과 근거", "", "`costs_v3.json`에서 자동으로 만든 표다. 직접 고치지 않는다. 출처가 없는 값이 있으면 `scripts/params.py`가 계산을 막는다.", "", "| 이름 | 값 | 단위 | 근거 종류 | 출처 | 모르는 부분 |", "|---|---|---|---|---|---|"]
    for k, v in d.items(): x = v["value"]; L.append(f"| {k} | {'<br>'.join(f'{t[:10]}부터 {y:g}' for t, y in x) if isinstance(x, list) else f'{x:g}'} | {v['unit']} | {v['kind']} | {'<br>'.join(v['source'])} | {v['gap'] or '없음'} |")
    (F.parent / "PARAM_REGISTRY.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n"); print("통과", len(d), "개, 가정값 차단 시험도 통과")
