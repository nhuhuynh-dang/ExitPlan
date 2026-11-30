"""Audit recorded SSI units against raw events and optional official REST responses.
Never modify stored data or infer a conversion silently.
"""
from __future__ import annotations
import argparse
import json
import math
from pathlib import Path
import sys
import time
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.data.repository import normalize_book, portfolio_snapshot
from src.ingest.ssi_fastconnect_v3 import SSIReadOnlyClient


def timestamp(v):
    t=pd.Timestamp(v)
    return t.tz_localize('Asia/Ho_Chi_Minh') if t.tzinfo is None else t.tz_convert('Asia/Ho_Chi_Minh')


def number(v):
    try:
        x=float(v)
        return x if math.isfinite(x) else None
    except (ValueError,TypeError):return None


def ratio(a,b):
    a,b=number(a),number(b)
    return a/b if a is not None and b is not None and b>0 else None


def price_factor(low,high,trade,average):
    """Infer a candidate scale only when both reference prices agree with the OHLC range."""
    values=[number(v) for v in (low,high,trade,average)]
    if any(v is None or v<=0 for v in values):return None
    lo,hi,p,avg=values
    fits=[f for f in (1.,1000.,.001) if lo*f-1<=p<=hi*f+1 and lo*f-1<=avg<=hi*f+1]
    return fits[0] if len(fits)==1 else None


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--day',required=True,help='YYYY-MM-DD')
    p.add_argument('--symbols',nargs='+',default=['HPG','VPB','ACB'])
    p.add_argument('--online',action='store_true',help='Read official OHLC and securitiesSummary using operator API credentials')
    a=p.parse_args()
    day=pd.Timestamp(a.day).date()
    symbols=[v.upper() for v in a.symbols]
    d=normalize_book(pd.read_parquet(ROOT/'data/processed/ssi_book_snapshots.parquet'))
    d=d[d.ts_vn.dt.date.eq(day)]
    if d.empty or set(d.source)!={'ssi_fastconnect_v3_ws'}:p.error('Missing recorded SSI data for date')
    b=portfolio_snapshot(d,symbols)
    targets={}
    for _,r in b.iterrows():
        for event in ('quote','trade'):
            targets[(r.symbol,event,timestamp(r[event+'_received_at']))]=None
    paths=sorted((ROOT/'data/raw/ssi_ws').glob(day.strftime('%Y%m%d')+'*.jsonl'),reverse=True)
    for path in paths:
        with path.open(encoding='utf-8') as f:
            for line in f:
                try:
                    r=json.loads(line)
                    if (r.get('symbol'),r.get('event')) not in {(s,e) for s in symbols for e in ('quote','trade')}:continue
                    key=(r['symbol'],r['event'],timestamp(r['received_at']))
                    if key in targets and targets[key] is None:targets[key]=r['data']
                except (ValueError,KeyError,TypeError):continue
        if all(v is not None for v in targets.values()):break
    client=SSIReadOnlyClient() if a.online else None
    rows=[]
    try:
        for _,r in b.iterrows():
            q=targets[(r.symbol,'quote',timestamp(r.quote_received_at))]
            t=targets[(r.symbol,'trade',timestamp(r.trade_received_at))]
            # Normalized book uses highest bid; match corresponding raw level.
            bids=[(number(x[0]),number(x[1])) for x in (q.get('bids',[]) if q else []) if isinstance(x,(list,tuple)) and len(x)==2]
            bids=[(p,v) for p,v in bids if p is not None and v is not None and p>0 and v>0]
            bp,bv=max(bids,default=(None,None))
            raw_p=number(t.get('p')) if t else None
            raw_v=number(t.get('v')) if t else None
            row=dict(symbol=r.symbol,snapshot_ts=str(r.ts_vn),quote_received_at=str(r.quote_received_at),
                trade_received_at=str(r.trade_received_at),raw_quote_price=bp,raw_quote_quantity=bv,
                raw_trade_price=raw_p,raw_trade_quantity=number(t.get('q')) if t else None,
                raw_trade_total_volume=raw_v,stored_bid_price=r.bidPrice1,stored_bid_quantity=r.bidVol1,
                stored_trade_price=r.closePrice,stored_trade_total_volume=r.totalTradingVolume,
                observed_quote_price_factor=ratio(r.bidPrice1,bp),
                observed_quote_quantity_factor=ratio(r.bidVol1,bv),
                observed_trade_price_factor=ratio(r.closePrice,raw_p),
                observed_trade_volume_factor=ratio(r.totalTradingVolume,raw_v),
                quote_trade_price_ratio=ratio(r.bidPrice1,r.closePrice),
                raw_pair_found=q is not None and t is not None)
            if client:
                try:
                    bars=client.ohlc_daily(r.symbol,day,day,wait=1.)
                    bar=next((x for x in bars if pd.Timestamp(str(x['tradingDate']).replace('/','-')).date()==day),{})
                    time.sleep(1.)
                    body=client._get('/api/v3/data/securitiesSummary',
                        dict(symbol=r.symbol,**{'from':day.strftime('%Y/%m/%d'),'to':day.strftime('%Y/%m/%d')},
                             pageIndex=1,pageSize=10))
                    entries=body.get('data',[]) if isinstance(body,dict) else body
                    summ=next((x for x in entries if str(x.get('symbol','')).upper()==r.symbol and
                        pd.Timestamp(str(x['tradingDate']).replace('/','-')).date()==day),{})
                    avg=ratio(bar.get('value'),bar.get('volume'))
                    row.update(ohlc_low=number(bar.get('low')),ohlc_high=number(bar.get('high')),
                        ohlc_close=number(bar.get('close')),ohlc_volume=number(bar.get('volume')),
                        ohlc_value=number(bar.get('value')),ohlc_value_per_volume=avg,
                        inferred_ohlc_price_factor=price_factor(bar.get('low'),bar.get('high'),r.closePrice,avg),
                        summary_total_match=number(summ.get('totalMatch')),
                        summary_total_match_value=number(summ.get('totalMatchValue')),
                        summary_value_per_match=ratio(summ.get('totalMatchValue'),summ.get('totalMatch')),
                        ohlc_to_summary_volume_ratio=ratio(bar.get('volume'),summ.get('totalMatch')),
                        snapshot_to_summary_volume_ratio=ratio(r.totalTradingVolume,summ.get('totalMatch')),
                        online_status='received' if bar and summ else 'incomplete')
                    time.sleep(1.)
                except Exception as exc:
                    # Never dump response payloads, tokens or request headers.
                    row['online_status']='failed: '+type(exc).__name__
                    rows.append(row)
                    break  # do not hammer SSI after a request failure
            rows.append(row)
    finally:
        if client:client.session.close()
    out=ROOT/'outputs/tables'/f'ssi_unit_audit_{day:%Y%m%d}.csv'
    out.parent.mkdir(parents=True,exist_ok=True)
    df=pd.DataFrame(rows)
    df.to_csv(out,index=False,encoding='utf-8-sig')
    print(df.to_string(index=False))
    print('Saved:',out)
    print('Raw matching and REST reconciliation are evidence, not independent verification of bid quantity units.')
    print('Compare bid quantity with an official SSI display at the same timestamp before certifying shares.')
    print('No source data or conversion settings were changed.')


if __name__=='__main__':main()
