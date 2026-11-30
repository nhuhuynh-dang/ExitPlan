"""Independent synthetic checks of payoff-normalized MILP and forward evaluation."""
import itertools
import pandas as pd
import pytest
from src.finance.engine import Quote, sell_preview
from src.analytics.planner import calculate, frontier, payoff_ranges
from src.analytics.validation import evaluate_fixed_plan, invariant_check
from scripts.validate_robustness import later_stamp
from scripts.audit_ssi_units import price_factor


def market():
    holdings={'A':600,'B':400,'C':300}
    quotes={'A':Quote('A',20000.,((20000.,200),(19950.,400))),
            'B':Quote('B',25000.,((24950.,200),(24900.,200))),
            'C':Quote('C',30000.,((29900.,100),(29800.,200)))}
    return holdings,quotes


def test_minmax_matches_independent_exhaustive_enumeration():
    h,q=market()
    target=10000000.; fee=.0015; tax=.001
    plans=calculate(h,q,target,.5,fee,tax)
    dc,da=payoff_ranges(plans['A'],plans['C'])
    assert dc>0 and da>0
    assert not invariant_check(plans,h,fee,tax)
    v0=sum(h[s]*q[s].last for s in h)
    cap=max(sell_preview(q[s],100,fee,tax)['net'] for s in h)
    feasible=[]
    for quantities in itertools.product(*(range(0,v+1,100) for v in h.values())):
        net=sum(sell_preview(q[s],x,fee,tax)['net'] for s,x in zip(h,quantities))
        if target-.01<=net<=target+cap+.01:
            cost=sum(sell_preview(q[s],x,fee,tax)['cost'] for s,x in zip(h,quantities))
            proxy=sum(((h[s]-x)*q[s].last/v0)**2 for s,x in zip(h,quantities))
            feasible.append((cost,proxy))
    assert plans['A']['cost']==pytest.approx(min(c for c,a in feasible))
    assert plans['C']['concentration_proxy']==pytest.approx(min(a for c,a in feasible))
    objective=lambda c,a:.5*(c-plans['A']['cost'])/dc+.5*(a-plans['C']['concentration_proxy'])/da
    assert objective(plans['B']['cost'],plans['B']['concentration_proxy'])==pytest.approx(min(objective(c,a) for c,a in feasible),abs=1e-8)


def test_frontier_endpoints_and_scale_invariance():
    h,q=market()
    p=calculate(h,q,1e7)
    f=frontier(h,q,1e7,.0015,.001)
    assert f.iloc[0].cost==p['A']['cost']
    assert f.iloc[-1].hhi==pytest.approx(p['C']['hhi'])
    scaled={s:Quote(s,v.last*1000,tuple((price*1000,vol) for price,vol in v.bids)) for s,v in q.items()}
    pp=calculate(h,scaled,1e10)
    assert pp['B']['cost']/1000==pytest.approx(p['B']['cost'])
    assert pp['B']['concentration_proxy']==pytest.approx(p['B']['concentration_proxy'])


def test_constant_cost_and_infeasible_target():
    h={'A':500}
    q={'A':Quote('A',20000.,((20000.,500),))}
    p=calculate(h,q,4e6)
    assert all(v['satisfied'] for v in p.values())
    assert p['B']['cost_range']==0
    p=calculate(h,q,20e6)
    assert all(not v['satisfied'] and v['details'][0]['sold']==500 for v in p.values())


def test_fixed_plan_does_not_reoptimize_and_rounds_later_depth():
    plan={'details':[{'symbol':'HPG','sold':500}], 'net':10000000.,'target':9500000.}
    result=evaluate_fixed_plan(plan,{'HPG':Quote('HPG',19000.,((19000.,350),))},0.,0.)
    assert result['planned_shares']==500
    assert result['covered_shares']==300
    assert result['net_later']==5700000
    assert result['coverage_pct']==60
    assert not result['target_later'] and not result['full_coverage']


def test_forward_window_and_unit_candidates():
    ts=lambda x:pd.Timestamp('2026-11-30 '+x,tz='Asia/Ho_Chi_Minh')
    times=[ts('10:00:30'),ts('10:01:15'),ts('11:29:50'),ts('13:00:00')]
    assert later_stamp(times,ts('10:00:00'),60,30)==times[1]
    assert later_stamp(times,ts('11:29:00'),60,30) is None
    assert later_stamp(times,ts('10:00:00'),60,10) is None
    assert price_factor(19.,21.,20000.,20500.)==1000.
    assert price_factor(19000.,21000.,20000.,20500.)==1.
    assert price_factor(19.,21.,20000.,5000.) is None
