"""Shared features for direct six- and twelve-month sales models."""
from datetime import timedelta
from statistics import median
from calendar import monthrange
from math import sin,cos,pi,exp


def first(last,offset):
    y,m = divmod(last.month-1+offset,12)
    return last.replace(year=last.year+y,month=m+1,day=1)


def level(history,promos,last):
    days = [last-timedelta(days=i) for i in range(90)]
    if any(history.get(d,0)<=0 for d in days):
        raise ValueError("Monthly models require 90 consecutive days of positive revenue.")
    clean = [history[d] for d in days if not any(p.start_date<=d<=p.end_date for p in promos)]
    return median(clean or [history[d] for d in days])


def features(start,lead,promos):
    n = monthrange(start.year,start.month)[1]
    days = [start+timedelta(days=i) for i in range(n)]
    angle = start.month*pi/6
    x = dict(q4=int(start.month>=10),early=int(start.month<=2),sin=sin(angle),
             cos=cos(angle),weekends=sum(d.weekday()>=5 for d in days)/n,
             lead=lead,lead_squared=lead**2,discount=0,diwali=0,other_sale=0)
    for d in days:
        active = [p for p in promos if p.start_date<=d<=p.end_date]
        if active:
            key = 'diwali' if any(p.festival=='diwali' for p in active) else 'other_sale'
            x[key]+=1/n
            x['discount']+=max(float(p.discount_pct or 0) for p in active)/n
    return x


def estimate(model,start,lead,promos,base):
    x=features(start,lead,promos)
    return base*monthrange(start.year,start.month)[1]*exp(
        model['intercept']+sum(x[k]*v for k,v in model['weights'].items()))
