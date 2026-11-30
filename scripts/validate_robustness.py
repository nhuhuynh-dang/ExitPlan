"""Offline validation: payoff-normalized MILP, fixed-quantity forward replay,
lambda/fee sensitivity and observed staleness. No real trades or API calls.
"""
from __future__ import annotations
import argparse
from bisect import bisect_left
import json
from pathlib import Path
import sys
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.data.repository import normalize_book
from src.data.equity_universe import equity_symbols
from src.finance.engine import quote_from_row
from src.analytics.planner import calculate, frontier
from src.analytics.validation import evaluate_fixed_plan, invariant_check
from src.ingest.ssi_books import session


def common_quotes(books, holdings):
    wanted=set(holdings)
    result={}
    for ts,g in books[books.symbol.isin(wanted)].groupby('ts_vn',sort=True):
        g=g.drop_duplicates('symbol',keep='last')
        if set(g.symbol)!=wanted:continue
        try:
            q={r['symbol']:quote_from_row(r) for _,r in g.iterrows()}
            if all(v.bids for v in q.values()):result[ts]=q
        except (ValueError,TypeError,KeyError):
            continue
    return result


def later_stamp(times, origin, delay, tolerance):
    """First recorded complete book at or after t+delay, within tolerance.
    No forward fill; never cross a session boundary or trading date.
    """
    if session(origin) is None:return None
    requested=origin+pd.Timedelta(seconds=delay)
    i=bisect_left(times,requested)
    if i==len(times):return None
    t=times[i]
    if session(t)!=session(origin) or (t-requested).total_seconds()>tolerance:return None
    return t


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',default='data/processed/ssi_book_snapshots.parquet')
    p.add_argument('--day',default=None,help='Optional YYYY-MM-DD; default all saved trading dates')
    p.add_argument('--holdings',nargs='+',default=['HPG:5000','VPB:4000','ACB:3000'])
    p.add_argument('--target',type=float,default=100000000)
    p.add_argument('--fee',type=float,default=.0015)
    p.add_argument('--tax',type=float,default=.001)
    p.add_argument('--lambda-weight',type=float,default=.5)
    p.add_argument('--interval-seconds',type=int,default=60)
    p.add_argument('--tolerance-seconds',type=int,default=30)
    p.add_argument('--out',default='outputs/tables')
    a=p.parse_args()
    if a.interval_seconds<1 or a.tolerance_seconds<0:p.error('Invalid interval/tolerance')
    holdings={s.upper():int(q) for s,q in (v.split(':',1) for v in a.holdings)}
    d=normalize_book(pd.read_parquet(ROOT/a.input))
    if a.day:d=d[d.ts_vn.dt.strftime('%Y-%m-%d')==a.day]
    if d.empty or set(d.source)!={'ssi_fastconnect_v3_ws'} or set(d.data_kind)!={'live'}:
        p.error('Expected recorded SSI live data, not synthetic')
    allowed=set(equity_symbols(pd.read_parquet(ROOT/'data/processed/ssi_securities.parquet')))
    if set(holdings)-allowed:p.error('Unsupported holdings')
    d=d[d.symbol.isin(allowed)]
    complete=common_quotes(d,holdings)
    times=sorted(complete)
    sampled=d[['ts_vn']].drop_duplicates().sort_values('ts_vn')
    origins=sampled.groupby(sampled.ts_vn.dt.floor(f'{a.interval_seconds}s')).first().ts_vn.tolist()
    details=[]; delayed=[]; missing=[]; lambdas=[]; fees=[]; failed=0; incomplete=0
    latest=None; latest_front=None
    fee_levels=sorted(set([.0005,a.fee,.003]))
    for ix,ts in enumerate(origins,1):
        q=complete.get(ts)
        if q is None:
            incomplete+=1
            continue
        try:
            plans=calculate(holdings,q,a.target,a.lambda_weight,a.fee,a.tax)
        except (ValueError,RuntimeError) as exc:
            failed+=1
            print(f'{ts}: optimization failed: {exc}',flush=True)
            continue
        if invariant_check(plans,holdings,a.fee,a.tax):raise RuntimeError('Invariant violation')
        stamp=ts.isoformat()
        latest=plans; latest_stamp=stamp
        for sid,plan in plans.items():
            row=dict(snapshot_ts=stamp,strategy=sid,net=plan['net'],cost=plan['cost'],
                     cost_bps=plan['cost_bps'],hhi=plan['hhi'],
                     proxy=plan['concentration_proxy'],satisfied=plan['satisfied'],
                     shortfall=plan['shortfall'])
            row.update({f'sold_{r["symbol"]}':r['sold'] for r in plan['details']})
            details.append(row)
        for lag in (60,120,300):
            later=later_stamp(times,ts,lag,a.tolerance_seconds)
            if later is None:
                missing.append(dict(snapshot_ts=stamp,delay_seconds=lag))
                continue
            for sid,plan in plans.items():
                row=evaluate_fixed_plan(plan,complete[later],a.fee,a.tax)
                delayed.append(dict(snapshot_ts=stamp,later_ts=later.isoformat(),
                                    strategy=sid,delay_seconds=lag,
                                    actual_delay_seconds=(later-ts).total_seconds(),
                                    initial_target=plan['satisfied'],**row))
        try:
            f=frontier(holdings,q,a.target,a.fee,a.tax,points=(0.,.25,.5,.75,1.))
            f['snapshot_ts']=stamp
            latest_front=f.copy()
            lambdas.extend(f.to_dict('records'))
        except (ValueError,RuntimeError) as exc:
            print(f'{ts}: lambda sensitivity skipped: {exc}',flush=True)
            latest_front=None
        for fee in fee_levels:
            try:
                b=plans['B'] if fee==a.fee else calculate(holdings,q,a.target,a.lambda_weight,fee,a.tax)['B']
                fees.append(dict(snapshot_ts=stamp,fee_rate=fee,net=b['net'],cost=b['cost'],
                                 fee=b['fee'],hhi=b['hhi'],satisfied=b['satisfied'],shortfall=b['shortfall']))
            except (ValueError,RuntimeError) as exc:
                print(f'{ts}: fee {fee} skipped: {exc}',flush=True)
        if ix%10==0 or ix==len(origins):print(f'Checked {ix}/{len(origins)} origin timestamps',flush=True)
    if latest is None:raise SystemExit('No successful optimization; old outputs not replaced.')
    out=ROOT/a.out
    out.mkdir(parents=True,exist_ok=True)
    def save(name,frame):
        frame.to_csv(out/f'robustness_{name}.csv',index=False,encoding='utf-8-sig')
    strategy=pd.DataFrame(details)
    save('strategy_detail',strategy)
    summary=strategy.groupby('strategy').agg(n=('net','size'),net_mean=('net','mean'),
        cost_mean=('cost','mean'),hhi_mean=('hhi','mean'),target_rate=('satisfied','mean'),
        net_cv_pct=('net',lambda x:100*x.std(ddof=0)/x.mean() if x.mean()>0 else float('nan')),
        hhi_range=('hhi',lambda x:x.max()-x.min())).reset_index()
    save('strategy_summary',summary)
    latest_table=strategy[strategy.snapshot_ts.eq(latest_stamp)]
    save('latest_snapshot',latest_table)
    forward=pd.DataFrame(delayed)
    if forward.empty:
        forward=pd.DataFrame(columns=['snapshot_ts','later_ts','strategy','delay_seconds','actual_delay_seconds',
          'initial_target','planned_shares','covered_shares','coverage_pct','full_coverage','net_later',
          'cost_later','net_change','shortfall_later','target_later'])
    save('forward_detail',forward)
    save('missing_pairs',pd.DataFrame(missing,columns=['snapshot_ts','delay_seconds']))
    # Report paired sample size, and conditional results for initially feasible plans.
    fs=forward[forward.initial_target.eq(True)].groupby(['delay_seconds','strategy']).agg(
        n=('net_later','size'),actual_delay_mean=('actual_delay_seconds','mean'),
        coverage_mean_pct=('coverage_pct','mean'),full_coverage_rate=('full_coverage','mean'),
        target_later_rate=('target_later','mean'),net_later_mean=('net_later','mean'),
        net_change_mean=('net_change','mean'),shortfall_mean=('shortfall_later','mean')).reset_index()
    save('forward_summary',fs)
    for name,rows,key in [('lambda',lambdas,'lamb'),('fee',fees,'fee_rate')]:
        x=pd.DataFrame(rows,columns=None if rows else ['snapshot_ts',key,'net','cost','hhi','satisfied'])
        save(name+'_detail',x)
        # Compare sensitivities only on a common successful sample across all parameter levels.
        expected=5 if name=='lambda' else len(fee_levels)
        counts=x.groupby('snapshot_ts')[key].nunique()
        x=x[x.snapshot_ts.isin(counts[counts==expected].index)]
        z=x.groupby(key).agg(n=('net','size'),net_mean=('net','mean'),cost_mean=('cost','mean'),
            hhi_mean=('hhi','mean'),target_rate=('satisfied','mean')).reset_index()
        save(name+'_summary',z)
    if latest_front is not None:save('latest_frontier',latest_front)
    else:save('latest_frontier',pd.DataFrame(columns=['lamb','net','cost','hhi','snapshot_ts']))
    meta=dict(model='payoff_minmax_v1',input=a.input,day=a.day,holdings=holdings,target=a.target,
        fee=a.fee,tax=a.tax,lambda_weight=a.lambda_weight,interval_seconds=a.interval_seconds,
        tolerance_seconds=a.tolerance_seconds,observed_dates=int(d.ts_vn.dt.date.nunique()),
        snapshot_rows=len(d),symbols=int(d.symbol.nunique()),origin_count=len(origins),
        solved=len(strategy)//4,incomplete=incomplete,failed=failed,
        latest_snapshot=latest_stamp,paired_origins_by_delay={str(lag):int(forward.loc[
            forward.delay_seconds.eq(lag),'snapshot_ts'].nunique()) for lag in (60,120,300)},
        cost_range=latest['B']['cost_range'],proxy_range=latest['B']['proxy_range'],
        caveat='Observed round-lot depth, no realized execution; ratios in CSV are fractions except coverage_mean_pct.')
    (out/'robustness_summary.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps(meta,indent=2,ensure_ascii=False))
    print('\nLATEST SNAPSHOT\n'+latest_table.to_string(index=False))
    print('\nSTRATEGY SUMMARY\n'+summary.to_string(index=False))
    print('\nFORWARD SUMMARY (initial target met)\n'+fs.to_string(index=False))
    # An exact report figure from recomputed results, not an AI-redrawn screenshot.
    import plotly.graph_objects as go
    fig=go.Figure()
    if latest_front is not None:
        fig.add_scatter(x=latest_front.cost/1000,y=latest_front.hhi,mode='lines+markers',
            name='Các mức λ',customdata=latest_front.lamb,hovertemplate='λ=%{customdata:.2f}<extra></extra>')
    colors={'A':'#2563EB','B':'#0D9488','C':'#8B5CF6','P':'#D97706'}
    for _,row in latest_table.iterrows():
        fig.add_scatter(x=[row.cost/1000],y=[row.hhi],mode='markers+text',name=row.strategy,
            text=[row.strategy],textposition='top center',marker=dict(color=colors[row.strategy],size=12))
    fig.update_layout(template='plotly_white',title='Đánh đổi chi phí – tập trung',
                      xaxis_title='Chi phí thanh khoản (nghìn đồng)',yaxis_title='HHI sau thanh lý')
    fig.write_html(out/'robustness_tradeoff.html',include_plotlyjs=True)
    print('Saved robustness_*.csv/json and robustness_tradeoff.html in',out)


if __name__=='__main__':main()
