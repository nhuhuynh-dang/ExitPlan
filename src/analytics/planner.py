"""MILP rời rạc tính ngoài UI. Mô phỏng ba mức bid; không đặt lệnh.
A: min liquidity cost; B: min-max payoff-normalized cost + concentration proxy;
C: min concentration proxy; P: sale-share proximity to proportional benchmark.
HHI thật được báo sau nghiệm; proxy của MILP chỉ chính xác theo mục tiêu thiết kế.
"""
import math
import numpy as np
import pandas as pd
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import lil_matrix
from src.finance.engine import sell_preview, hhi, LOT

STRATEGIES={'A':'Chi phí thấp nhất','B':'Cân bằng','C':'Giảm tập trung','P':'Bán theo tỷ trọng'}

def _candidates(holdings,quotes,fee,tax,lot):
    rows=[]
    for sym,held in holdings.items():
        q=quotes[sym]; depth=sum(v for p,v in q.bids)
        max_qty=min((int(held)//lot)*lot,(int(depth)//lot)*lot)
        for qty in range(0,max_qty+1,lot):
            p=sell_preview(q,qty,fee,tax)
            rows.append(dict(symbol=sym,qty=qty,net=p['net'],gross=p['gross'],cost=p['cost'],
                             fee=p['fee'],tax=p['tax'],remaining=(held-qty)*q.last,held=held,last=q.last))
    return rows

def _solve(candidates,holdings,quotes,target,strategy,lamb,fee,tax,lot,time_limit=16,normalization=None):
    syms=list(holdings)
    by={s:[i for i,c in enumerate(candidates) if c['symbol']==s] for s in syms}
    if any(not a for a in by.values()): raise ValueError('Không có ứng viên cho một hoặc nhiều mã')
    total_value=sum(holdings[s]*quotes[s].last for s in syms)
    max_cash=sum(max(candidates[i]['net'] for i in idx) for idx in by.values())
    achievable=max_cash>=target-0.01
    scale=max(total_value,1.)
    proportional_fraction=min(1.,target/max(total_value,1.))
    max_lot=max((r['net'] for r in candidates if r['qty']==lot),default=0)
    costs=np.array([r['cost'] for r in candidates],dtype=float)
    concs=np.array([(r['remaining']/scale)**2 for r in candidates],dtype=float)
    nets=np.array([r['net']/scale for r in candidates],dtype=float)
    props=np.array([(r['qty']/max(r['held'],1)-proportional_fraction)**2 for r in candidates])
    # Scale each single objective for numerical conditioning, not by an arbitrary weight.
    cost_scale=max(sum(max(costs[i] for i in idx) for idx in by.values()),1.)
    conc_scale=max(sum(max(concs[i] for i in idx) for idx in by.values()),1e-12)
    c=costs/cost_scale; a=concs/conc_scale
    secondary=None
    if not achievable: vals=-nets
    elif strategy=='A': vals=c; secondary=a
    elif strategy=='C': vals=a; secondary=c
    elif strategy=='B':
        if normalization is None:raise ValueError('Thiếu thang chuẩn hóa A/C')
        dc,da=normalization
        vals=(1-lamb)*(costs/dc if dc>1e-8 else np.zeros_like(costs))+lamb*(concs/da if da>1e-12 else np.zeros_like(concs))
        # Multiplying the entire objective by a positive constant preserves its optimizer.
        for idx in by.values():vals[idx]-=float(np.min(vals[idx]))
        vals=vals/max(float(np.max(np.abs(vals))),1.)
    else: vals=props+0.0001*nets
    n=len(candidates); rows=len(syms)+(2 if achievable else 0)
    mat=lil_matrix((rows,n),dtype=float)
    lower=np.ones(rows); upper=np.ones(rows)
    for j,s in enumerate(syms):mat[j,by[s]]=1
    if achievable:
        mat[len(syms),:]=nets
        mat[len(syms)+1,:]=nets
        lower[len(syms)]=target/scale-1e-10; upper[len(syms)]=np.inf
        lower[len(syms)+1]=-np.inf; upper[len(syms)+1]=(target+max_lot+0.01)/scale
    base=LinearConstraint(mat.tocsr(),lower,upper)
    def solve(obj,constraints):
        res=milp(obj,integrality=np.ones(n),bounds=Bounds(np.zeros(n),np.ones(n)),
                 constraints=constraints,options={'time_limit':time_limit,'mip_rel_gap':1e-8})
        if res.x is None or not res.success:
            raise RuntimeError('MILP chưa tìm được nghiệm hợp lệ. Hãy giảm số mã/lượng nắm giữ hoặc thử lại.')
        return np.array([max(idx,key=lambda i:res.x[i]) for idx in by.values()])
    chosen=solve(vals,base)
    if secondary is not None:
        # Lexicographic tie-break: improve the other criterion without trading
        # away the primary optimum (up to numerical solver tolerance).
        best=float(vals[chosen].sum())
        fixed=LinearConstraint(vals.reshape(1,-1),-np.inf,best+1e-10)
        other=solve(secondary,[base,fixed])
        if vals[other].sum()<=best+1e-9:
            chosen=other
    selected={sym:candidates[i] for sym,i in zip(syms,chosen)}
    details=[]
    for s in syms:
        c=selected[s]; q=quotes[s]; p=sell_preview(q,int(c['qty']),fee,tax)
        details.append(dict(symbol=s,held=holdings[s],sold=c['qty'],remaining=holdings[s]-c['qty'],
                            last=q.last,before_value=holdings[s]*q.last,after_value=(holdings[s]-c['qty'])*q.last,
                            net=p['net'],gross=p['gross'],liquidity_cost=p['cost'],fee=p['fee'],tax=p['tax'],
                            uncovered=p['uncovered'],visible_depth=sum(v for _,v in q.bids),
                            avg_price=p['avg_price']))
    net=sum(d['net'] for d in details); after=[d['after_value'] for d in details]
    if achievable and (net<target-.01 or net>target+max_lot+.02):
        raise RuntimeError('Nghiệm MILP không đạt ràng buộc tiền ròng khi đối chiếu lại.')
    return dict(id=strategy,label=STRATEGIES[strategy],net=net,target=target,satisfied=net>=target-0.01,
                shortfall=max(0,target-net),cost=sum(d['liquidity_cost'] for d in details),
                gross=sum(d['gross'] for d in details),fee=sum(d['fee'] for d in details),
                tax=sum(d['tax'] for d in details),uncovered=sum(d['uncovered'] for d in details),
                hhi=hhi(after),max_weight=max(after)/sum(after) if sum(after)>0 else 0,
                cost_bps=(sum(d['liquidity_cost'] for d in details)/sum(d['gross'] for d in details)*10000
                          if sum(d['gross'] for d in details)>0 else 0),details=details,
                status='optimal',achievable=achievable,concentration_proxy=sum((v/scale)**2 for v in after))

def calculate(holdings,quotes,target_net,lamb=0.5,fee_rate=0.0015,tax_rate=0.001,lot=LOT):
    if not holdings or any(s not in quotes or not quotes[s].bids for s in holdings):
        raise ValueError('Mọi mã trong danh mục phải có dữ liệu bid hợp lệ')
    if target_net<=0 or not math.isfinite(target_net):raise ValueError('Mục tiêu phải dương')
    if not 0<=lamb<=1:raise ValueError('λ phải thuộc 0–1')
    if fee_rate<0 or tax_rate<0 or fee_rate+tax_rate>=1:raise ValueError('Phí/thuế không hợp lệ')
    if len(holdings)>12:raise ValueError('Bản nguyên mẫu hỗ trợ tối đa 12 mã để giới hạn bài toán MILP')
    if any(int(v)!=v or v<0 for v in holdings.values()):raise ValueError('Số cổ phiếu phải nguyên không âm')
    candidates=_candidates(holdings,quotes,fee_rate,tax_rate,lot)
    a=_solve(candidates,holdings,quotes,target_net,'A',lamb,fee_rate,tax_rate,lot)
    c=_solve(candidates,holdings,quotes,target_net,'C',lamb,fee_rate,tax_rate,lot)
    b=_balanced(candidates,holdings,quotes,target_net,lamb,fee_rate,tax_rate,lot,a,c)
    p=_solve(candidates,holdings,quotes,target_net,'P',lamb,fee_rate,tax_rate,lot)
    return {'A':a,'B':b,'C':c,'P':p}


def payoff_ranges(a,c):
    """Ranges of the two objectives from the lexicographic A/C anchors."""
    return (max(0.,c['cost']-a['cost']),
            max(0.,a['concentration_proxy']-c['concentration_proxy']))


def _balanced(candidates,holdings,quotes,target,lamb,fee,tax,lot,a,c):
    dc,da=payoff_ranges(a,c)
    # Exact endpoints; a constant objective cannot create a trade-off.
    if not a['achievable'] or lamb==0:p=a
    elif lamb==1:p=c
    elif da<=1e-12:p=a
    elif dc<=1e-8:p=c
    else:p=_solve(candidates,holdings,quotes,target,'B',lamb,fee,tax,lot,normalization=(dc,da))
    return dict(p,id='B',label=STRATEGIES['B'],cost_range=dc,proxy_range=da)


def summaries(plans):
    return pd.DataFrame([dict(phuong_an=k,ten=p['label'],net=p['net'],liquidity_cost=p['cost'],
                              cost_bps=p['cost_bps'],uncovered=p['uncovered'],hhi=p['hhi'],
                              max_weight=p['max_weight'],satisfied=p['satisfied']) for k,p in plans.items()])

def frontier(holdings,quotes,target,fee,tax,points=(0.,.2,.4,.6,.8,1.)):
    variants=_candidates(holdings,quotes,fee,tax,LOT)
    a=_solve(variants,holdings,quotes,target,'A',0.,fee,tax,LOT)
    c=_solve(variants,holdings,quotes,target,'C',1.,fee,tax,LOT)
    rows=[]
    for lam in points:
        p=_balanced(variants,holdings,quotes,target,lam,fee,tax,LOT,a,c)
        rows.append(dict(lamb=lam,net=p['net'],cost=p['cost'],hhi=p['hhi'],
                         max_weight=p['max_weight'],satisfied=p['satisfied']))
    return pd.DataFrame(rows)
