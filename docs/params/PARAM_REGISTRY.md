# 비용 값과 근거

`costs_v3.json`에서 자동으로 만든 표다. 직접 고치지 않는다. 출처가 없는 값이 있으면 `scripts/params.py`가 계산을 막는다.

| 이름 | 값 | 단위 | 근거 종류 | 출처 | 모르는 부분 |
|---|---|---|---|---|---|
| btc_perp_taker | 2019-01-01부터 0.00075<br>2020-08-24부터 0.0005<br>2026-08-01부터 0.00035 | 거래 금액 대비 | 공식 | https://t.me/s/deribit_notifications?before=352 (데리빗 공지: 2020-08-24 12:00 UTC에 0.075%에서 0.05%로)<br>docs/params/deribit_fee_history.csv (데리빗 API가 상품마다 남긴 요율: 2026-08-01 만기까지 0.05%, 2026-08-02 만기부터 0.035%)<br>https://support.deribit.com/hc/en-us/articles/25944746248989 (현재 0.035%) | 2026년 변경 시각은 8월 1일 08시와 2일 08시 사이로만 좁혔다 |
| eth_perp_taker | 2019-09-01부터 0.0005<br>2026-08-01부터 0.00035 | 거래 금액 대비 | 공식 | https://t.me/s/deribit_notifications?before=352 (비트코인 요율을 당시 이더리움 요율에 맞춘다는 공지)<br>docs/params/deribit_fee_history.csv | 없음 |
| deribit_option | 2019-01-01부터 0.0004<br>2020-08-24부터 0.0003 | 기초자산 대비 | 공식 | https://t.me/s/deribit_notifications?before=352 (0.04%에서 0.03%로)<br>docs/params/deribit_fee_history.csv (2020-08-24 만기까지 0.04%, 다음 날부터 0.03%) | 없음 |
| deribit_settle | 2019-01-01부터 0.0002<br>2020-08-24부터 0.00015 | 기초자산 대비 | 공식 | https://t.me/s/deribit_notifications?before=352 (0.02%에서 0.015%로)<br>https://support.deribit.com/hc/en-us/articles/25944746248989 | 없음 |
| deribit_cap | 0.125 | 옵션 가격 대비 상한 | 공식 | https://legacy.deribit.com/pages/information/fees<br>https://masterthecrypto.com/deribit/ (2019년 말 안내도 12.5%) | 2020년 이전 20%였던 시기의 변경일은 모르지만 등가격 옵션은 상한에 걸리지 않는다 |
| btc_perp_halftick | 0.25 | 달러 | 하한 | 데리빗 API get_instrument: 호가 단위 0.5달러의 절반<br>https://arxiv.org/pdf/2212.06888 (바이낸스 비트코인 무기한 선물은 호가 차이가 대부분 1단위) | 데리빗 자체의 호가 차이는 재지 못했다 |
| eth_perp_halftick | 0.025 | 달러 | 하한 | 데리빗 API get_instrument: 호가 단위 0.05달러의 절반 | 위와 같음 |
| slip_btc_week_sat | 0.013 | 받은 옵션 가격 대비 | 실측 | scripts/check_trades_full.py: 토요일 07~09시, 만기 5~7일, 등가격 3% 이내 매도 체결 2,258건 평균 1.30% | 2024-11-21 이후 자료뿐이라 그 전에도 같은 값을 쓴다 |
| slip_btc_week_fri | 0.0108 | 받은 옵션 가격 대비 | 실측 | scripts/explore_design.py: 금요일 07~09시, 만기 7일 매도 체결 평균 1.08% | 위와 같음 |
| slip_btc_month | 0.0025 | 받은 옵션 가격 대비 | 실측 | scripts/check_trades_full.py: 만기 21~35일 매도 체결 78,085건 평균 0.25% | 위와 같음 |
| slip_eth_fri | 0.010606 | 받은 옵션 가격 대비 | 실측 | docs/costs_v2.json: 금요일 매도 체결 3,729건 평균 1.0606% | 위와 같음 |
| slip_eth_sat | 0.00492 | 받은 옵션 가격 대비 | 실측 | docs/costs_v2.json: 토요일 매도 체결 1,401건 평균 0.492% | 위와 같음 |
| k_option | 0.0009 | 옵션 가격 대비 | 공식 | https://securities.miraeasset.com/hki/hki7000/v05.do?cs_ecis_id=202104013&strEnd=S (미래에셋 다이렉트 계좌 온라인 0.09%)<br>https://securities.miraeasset.com/hki/hki3099/n03.do | 과거 요율 변경 이력은 찾지 못했다 |
| k_assign | 0.01 | 행사로 지급하는 금액 대비 | 공식 | https://securities.miraeasset.com/hki/hki7000/v05.do?cs_ecis_id=202104013&strEnd=S (권리행사, 배정, 만기 청산은 오프라인 요율과 같고 오프라인 옵션은 1.0%)<br>https://www.kbsec.com/go.able?linkcd=m06030007 (KB증권은 행사대금의 0.5956%) | 현금결제 옵션의 행사대금을 행사로 주고받는 차액으로 해석했다 |
| k_future | 1.8e-05 | 거래 금액 대비 | 공식 | https://securities.miraeasset.com/hki/hki7000/v05.do?cs_ecis_id=202104013&strEnd=S (다이렉트 계좌 온라인 0.0018%) | 과거 요율 변경 이력은 찾지 못했다 |
| k_slip_ticks | 0.5 | 최소 호가 단위 | 하한 | 호가 차이는 1단위보다 작을 수 없으므로 절반이 가능한 가장 작은 비용이다<br>https://www.efmaefm.org/0efmameetings/efma%20annual%20meetings/2018-Milan/papers/EFMA2018_0344_fullpaper.pdf (코스피200 선물의 호가 차이는 평소 1단위 이하) | 코스피200 옵션의 실제 호가 차이 자료가 없다. 비트코인은 실측, 코스피200은 하한이라 비교가 코스피200에 유리할 수 있다 |
| alt_slip_btc | 0.015 | 받은 옵션 가격 대비 | 문헌 | https://www.sciencedirect.com/science/article/pii/S1544612325012619 (등가격 호가 차이 약 3%의 절반) | 민감도에만 쓴다 |
| alt_slip_k | 0.01275 | 옵션 가격 대비 | 문헌 | https://www.fma.org/assets/docs/Derivatives2025/Muravyev.pdf (2010-01~2014-06 코스피200 옵션 유효 호가 차이 평균 2.55%의 절반) | 모든 행사가 평균이라 등가격보다 클 수 있다. 민감도에만 쓴다 |
| alt_k_option | 0.002 | 옵션 가격 대비 | 공식 | https://securities.miraeasset.com/hki/hki3097/n03.do (미래에셋 영업점 계좌 온라인 0.20%) | 민감도에만 쓴다 |
| alt_k_future | 3e-05 | 거래 금액 대비 | 공식 | https://www.kiwoom.com/h/help/fee/VHelpFuopFeeView (키움 0.003%)<br>https://securities.miraeasset.com/hki/hki3097/n08.do (미래에셋 0.003%) | 민감도에만 쓴다 |
