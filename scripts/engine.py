"""등가격 콜·풋 매도 + 하루 1번 선물 헤지 손익 계산기. 이자율 0, 헤지 변동성은 매도 시점 값으로 고정.
비트코인(역방향)과 코스피200(일반)을 같은 틀로 계산한다. 금액은 달러 또는 지수 포인트, 옵션 1쌍 기준."""
import numpy as np
from scipy.optimize import brentq
from scipy.stats import norm

def price(F, K, s, T, cp):
    if T <= 0 or s <= 0: return max((F - K) * cp, 0.0)
    v = s * np.sqrt(T); d = np.log(F / K) / v + v / 2
    return cp * (F * norm.cdf(cp * d) - K * norm.cdf(cp * (d - v)))

def iv(p, F, K, T, cp):
    lo = max((F - K) * cp, 0.0)
    if not (lo < p < (F if cp == 1 else K)): return np.nan
    return brentq(lambda s: price(F, K, s, T, cp) - p, 1e-4, 20)

def delta(F, K, s, T):
    """콜+풋 한 쌍의 델타 = 2N(d1) - 1"""
    if T <= 0: return float(np.sign(F - K))
    v = s * np.sqrt(T); return 2 * norm.cdf(np.log(F / K) / v + v / 2) - 1

def btc(X, fut, times, K, sigma, prem, settle, funding=None, fee_opt=0.0, cap=1.0, fee_set=0.0, fee_fut=0.0, slip=0.0, U=None):
    """X, fut: times(연 단위 남은 만기)마다의 지수와 무기한 선물. 마지막 칸은 만기. prem=(콜, 풋) 코인 가격. funding: 구간별 자금조달 비율(매수자가 냄).
    무기한 선물은 달러 금액 n으로 거래: 코인 손익 n(1/f0-1/f1)을 만기까지 매번 달러로 바꾼다."""
    U = X if U is None else U      # 델타 계산용 선도가격. 달러 선물 금액 = 델타 x 선도가격
    recv = sum(prem) * X[0]; pay = abs(settle - K); hedge = fund = fut_cost = 0.0; n = 0.0
    for i in range(len(times) - 1):
        m = U[i] * delta(U[i], K, sigma, times[i]); fut_cost += abs(m - n) * fee_fut; n = m
        hedge += n * (1 / fut[i] - 1 / fut[i + 1]) * X[i + 1]
        if funding is not None: fund += n * funding[i]
    fut_cost += abs(n) * fee_fut
    opt_cost = sum(min(fee_opt, cap * p) for p in prem) * X[0] + slip * recv
    c = max(settle - K, 0) / settle, max(K - settle, 0) / settle
    set_cost = sum(min(fee_set, cap * p) for p in c) * settle
    gross = recv - pay + hedge
    return dict(recv=recv, gross=gross, funding=-fund, cost=opt_cost + set_cost + fut_cost, net=gross - fund - opt_cost - set_cost - fut_cost)

def k200(S, fut, times, K, sigma, prem, settle, fee_opt=0.0, fee_fut=0.0, slip_opt=0.0, slip_fut=0.0):
    """S: 델타 계산용 선도가격. prem=(콜, 풋) 포인트. slip_*: 1회 거래당 불리한 포인트."""
    recv = sum(prem); hedge = fut_cost = 0.0; q = 0.0
    for i in range(len(times) - 1):
        m = delta(S[i], K, sigma, times[i]) * S[i] / fut[i]; fut_cost += abs(m - q) * (fut[i] * fee_fut + slip_fut); q = m
        hedge += q * (fut[i + 1] - fut[i])
    fut_cost += abs(q) * (fut[-1] * fee_fut + slip_fut)
    cost = recv * fee_opt + 2 * slip_opt + fut_cost; gross = recv - abs(settle - K) + hedge
    return dict(recv=recv, gross=gross, cost=cost, net=gross - cost)
