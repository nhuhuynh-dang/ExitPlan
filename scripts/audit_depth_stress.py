"""Audit bid-1 coverage and stress larger targets on the frozen robustness sample.
No API calls, no changes to baseline outputs, no assertion of realized execution.
"""
from __future__ import annotations
import argparse
from datetime import datetime
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.data.repository import normalize_book
from src.finance.engine import sell_preview, LOT
from src.analytics.planner import calculate
from src.analytics.validation import evaluate_fixed_plan, invariant_check
from scripts.validate_robustness import common_quotes


def depth_metrics(sales, quotes):
    sold = sum(sales.values())
    bid1 = sum(min(qty, quotes[s].bids[0][1]) for s, qty in sales.items())
    covered = sum(min(qty, sum(v for _, v in quotes[s].bids)) for s, qty in sales.items())
    utilization = max((qty / quotes[s].bids[0][1] for s, qty in sales.items()), default=0.)
    return dict(planned_shares=sold, bid1_shares=bid1, visible_covered_shares=covered,
                bid1_coverage_pct=100 * bid1 / sold if sold else None,
                all_at_bid1=bid1 == sold, max_bid1_utilization=utilization)


def observed_capacity(holdings, quotes, fee, tax):
    return sum(sell_preview(quotes[s], min(qty // LOT * LOT,
               sum(v for _, v in quotes[s].bids) // LOT * LOT), fee, tax)['net']
               for s, qty in holdings.items())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline', default='outputs/tables')
    p.add_argument('--out', default='outputs/tables/depth_stress')
    p.add_argument('--input', default=None)
    p.add_argument('--targets', nargs='+', type=float, default=[230_000_000, 250_000_000])
    a = p.parse_args()
    if any(not 0 < t < float('inf') for t in a.targets):
        p.error('Stress targets must be positive and finite')
    base = ROOT / a.baseline
    meta = json.loads((base / 'robustness_summary.json').read_text(encoding='utf-8-sig'))
    if meta.get('model') != 'payoff_minmax_v1':
        p.error('Expected post-normalization robustness results')
    holdings = {s: int(q) for s, q in meta['holdings'].items()}
    fee, tax, lam = meta['fee'], meta['tax'], meta['lambda_weight']
    baseline = pd.read_csv(base / 'robustness_strategy_detail.csv')
    baseline = baseline[baseline.strategy.eq('B')].copy()
    pairs = pd.read_csv(base / 'robustness_forward_detail.csv')
    pairs = pairs[pairs.strategy.eq('B')].copy()
    d = normalize_book(pd.read_parquet(ROOT / (a.input or meta['input'])))
    if set(d.source) != {'ssi_fastconnect_v3_ws'} or set(d.data_kind) != {'live'}:
        p.error('Expected recorded SSI data, not synthetic')
    quotes = common_quotes(d, holdings)
    depths, stress, forward = [], [], []
    for row in baseline.itertuples(index=False):
        ts = pd.Timestamp(row.snapshot_ts)
        q = quotes.get(ts)
        if q is None:
            p.error(f'Missing original baseline snapshot: {ts}')
        sales = {s: int(getattr(row, 'sold_' + s)) for s in holdings}
        if any(n < 0 or n > holdings[s] or n % LOT for s,n in sales.items()):
            p.error(f'Invalid baseline quantity: {ts}')
        check_net = sum(sell_preview(q[s], n, fee, tax)['net'] for s,n in sales.items())
        if abs(check_net - row.net) > .02:
            p.error(f'Baseline does not match local snapshot at {ts}; restore the frozen dataset')
        if any(sell_preview(q[s], n, fee, tax)['uncovered'] for s,n in sales.items()):
            p.error(f'Baseline exceeds recorded depth at {ts}')
        depths.append(dict(snapshot_ts=row.snapshot_ts, phase='origin', delay_seconds=0,
                           **depth_metrics(sales, q)))
        later = []
        for pair in pairs[pairs.snapshot_ts.eq(row.snapshot_ts)].itertuples(index=False):
            lq = quotes.get(pd.Timestamp(pair.later_ts))
            if lq is None:
                p.error(f'Missing original paired snapshot: {pair.later_ts}')
            depths.append(dict(snapshot_ts=row.snapshot_ts, phase='later',
                               delay_seconds=pair.delay_seconds, **depth_metrics(sales,lq)))
            later.append((pair,lq))
        capacity = observed_capacity(holdings,q,fee,tax)
        for target in a.targets:
            rec = dict(snapshot_ts=row.snapshot_ts,target=target,capacity=capacity,
                       capacity_feasible=capacity>=target-.01)
            try:
                plans = calculate(holdings,q,target,lam,fee,tax)
                if invariant_check(plans,holdings,fee,tax):
                    raise RuntimeError('Invariant violation')
                b = plans['B']
            except (ValueError,RuntimeError) as exc:
                stress.append(dict(rec,solver_ok=False,error=str(exc),satisfied=None,
                                   net=None,shortfall=None,cost=None,bid1_coverage_pct=None))
                continue
            sold = {v['symbol']:v['sold'] for v in b['details']}
            stress.append(dict(rec,solver_ok=True,error='',satisfied=b['satisfied'],
                               net=b['net'],shortfall=b['shortfall'],cost=b['cost'],
                               **depth_metrics(sold,q)))
            for pair,lq in later:
                forward.append(dict(snapshot_ts=row.snapshot_ts,target=target,
                                    delay_seconds=pair.delay_seconds,
                                    initial_target=b['satisfied'],
                                    **evaluate_fixed_plan(b,lq,fee,tax)))
    if not depths:
        p.error('No baseline B rows')
    depth = pd.DataFrame(depths)
    ds = depth.groupby(['phase','delay_seconds']).agg(
        n=('snapshot_ts','size'),planned_shares=('planned_shares','sum'),
        bid1_shares=('bid1_shares','sum'),all_at_bid1_rate=('all_at_bid1','mean'),
        mean_max_bid1_utilization=('max_bid1_utilization','mean')).reset_index()
    ds['weighted_bid1_coverage_pct'] = 100*ds.bid1_shares/ds.planned_shares.replace(0,float('nan'))
    st = pd.DataFrame(stress)
    rows = []
    for target,g in st.groupby('target'):
        ok = g[g.solver_ok]
        rows.append(dict(target=target,n=len(g),solver_ok=len(ok),
                         solver_failed=len(g)-len(ok),
                         capacity_feasible_rate=g.capacity_feasible.mean(),
                         target_rate_on_solved=ok.satisfied.mean(),
                         net_mean=ok.net.mean(),shortfall_mean=ok.shortfall.mean(),
                         shortfall_max=ok.shortfall.max(),
                         bid1_coverage_mean_pct=ok.bid1_coverage_pct.mean()))
    ss = pd.DataFrame(rows)
    fw = pd.DataFrame(forward,columns=['snapshot_ts','target','delay_seconds','initial_target',
        'planned_shares','covered_shares','coverage_pct','full_coverage','net_later',
        'cost_later','net_change','shortfall_later','target_later'])
    fs = fw[fw.initial_target.eq(True)].groupby(['target','delay_seconds']).agg(
        n=('snapshot_ts','size'),coverage_mean_pct=('coverage_pct','mean'),
        target_later_rate=('target_later','mean'),shortfall_mean=('shortfall_later','mean'),
        shortfall_max=('shortfall_later','max')).reset_index()
    out = ROOT/a.out
    out.mkdir(parents=True,exist_ok=True)
    for name,frame in [('depth_detail',depth),('depth_summary',ds),('stress_detail',st),
                       ('stress_summary',ss),('stress_forward_detail',fw),
                       ('stress_forward_summary',fs)]:
        frame.to_csv(out/(name+'.csv'),index=False,encoding='utf-8-sig')
    (out/'metadata.json').write_text(json.dumps(dict(
        run_at_vn=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
        model=meta['model'],baseline=str(base),baseline_origins=len(baseline),
        holdings=holdings,base_target=meta['target'],stress_targets=a.targets,
        fee=fee,tax=tax,lambda_weight=lam,
        note='Bid-1 coverage uses observed depth, not actual fills; stress holds the same portfolio and raises the cash target. Forward rates are conditional on initially met target and available baseline pairs.'
    ),ensure_ascii=False,indent=2),encoding='utf-8')
    print('BID 1 COVERAGE\n'+ds.to_string(index=False))
    print('\nSTRESS AT ORIGIN\n'+ss.to_string(index=False))
    print('\nSTRESS AFTER DELAY (initially met target)\n'+fs.to_string(index=False))
    print('\nSaved in',out)


if __name__ == '__main__':
    main()
