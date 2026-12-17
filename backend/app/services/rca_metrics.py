"""Measured order-cohort metrics. All monetary aggregation uses integer paise."""
from datetime import date, timedelta
from uuid import uuid4
import pandas as pd
from sqlalchemy import text
from fastapi import HTTPException

LABELS = dict(revenue="Net revenue", gross_revenue="Gross sales", order_count="Orders placed",
              aov="Net average order value", gross_profit="Gross profit", return_rate="Return rate",
              cancellation_rate="Cancellation rate", availability="Inventory availability",
              marketing_spend="Marketing spend")
RATES = {"return_rate","cancellation_rate","availability"}
ALIASES = dict(daily_revenue="revenue",sales="revenue",net_revenue="revenue",orders="order_count",
               volume="order_count",order_volume="order_count",average_order_value="aov",
               returns="return_rate",profit="gross_profit",gross_sales="gross_revenue")
DIMS = dict(product_id="product",category="category",channel="channel",customer_segment="segment")


def ratio(a,b):
    return round(100*float(a)/float(b), 4) if b else None


def change(a,b):
    return ratio(a-b,abs(b)) if a is not None and b is not None else None


def load(db, start, end, filters):
    sql = """SELECT o.order_id, o.order_date AS day, o.order_status, o.total_amount, o.refund_amount,
        o.channel, c.customer_segment, oi.product_id,p.category,p.product_name,
        oi.unit_price,oi.final_price,oi.cost_price,oi.quantity,oi.order_item_id
        FROM orders o LEFT JOIN customers c ON o.customer_id=c.customer_id
        LEFT JOIN order_items oi ON o.order_id=oi.order_id
        LEFT JOIN products p ON p.product_id=oi.product_id
        WHERE o.order_date BETWEEN :start AND :end ORDER BY o.order_id,oi.order_item_id"""
    df = pd.read_sql(text(sql),db.connection(),params=dict(start=start,end=end))
    df["day"] = pd.to_datetime(df.day).dt.date
    status = df.order_status.astype(str).str.strip().str.lower()
    done = status.isin(["delivered","completed","returned"])
    df["fulfilled"] = done
    df["returned"] = status.eq("returned")
    df["cancelled"] = status.isin(["cancelled","canceled"])
    df["missing"] = df.order_item_id.isna()
    for key in ("unit_price","final_price","cost_price","total_amount","refund_amount"):
        df[key] = (df[key].fillna(0)*100).round().astype("int64")
    qty = df.quantity.fillna(0).astype("int64")
    line = df.final_price*qty
    # Allocate order-level totals and refunds before applying SKU filters.
    # Differences of cumulative rounded shares preserve the full order to a paisa.
    sums = line.groupby(df.order_id).transform("sum")
    weight = line.where(sums>0,1)
    share = weight.groupby(df.order_id).cumsum()/weight.groupby(df.order_id).transform("sum")
    def allocate(value):
        cumulative = (value*share).round().astype("int64")
        return (cumulative-cumulative.groupby(df.order_id).shift(fill_value=0)).where(done,0)
    df["paid"] = allocate(df.total_amount)
    df["refund"] = allocate(df.refund_amount)
    df["gross"] = (qty*df.unit_price).where(done,0)
    df["cost"] = (qty*df.cost_price).where(done & ~df.returned,0)
    df["discount"] = df.gross-line.where(done,0)
    for key,value in filters.items():
        if value:
            df = df[df[key]==value]
    return df


def measures(frame):
    count = frame.order_id.nunique()
    def orders(col):
        return frame.loc[frame[col],"order_id"].nunique()
    fulfilled = orders("fulfilled")
    net = int(frame.paid.sum()-frame.refund.sum())
    complete = not (frame.missing & frame.fulfilled).any()
    gross = int(frame.gross.sum()) if complete else None
    return dict(order_count=count,fulfilled=fulfilled,returned=orders("returned"),cancelled=orders("cancelled"),
                revenue=net/100,gross_revenue=gross/100 if complete else None,
                discounts=int(frame.discount.sum())/100 if complete else None,
                adjustment=(int(frame.paid.sum()+frame.discount.sum())-gross)/100 if complete else None,
                refunds=int(frame.refund.sum())/100,cost=int(frame.cost.sum())/100 if complete else None,
                gross_profit=(net-int(frame.cost.sum()))/100 if complete else None,
                aov=round(net/100/fulfilled,2) if fulfilled else None,
                return_rate=ratio(orders("returned"),fulfilled), cancellation_rate=ratio(orders("cancelled"),count))


def context(db,start,end,filters):
    values=dict(marketing_spend=None,availability=None)
    sku,cat=filters["product_id"],filters["category"]
    args=dict(start=start,end=end)
    if not any(filters.values()):
        spend=db.scalar(text("SELECT SUM(spend) FROM marketing WHERE date BETWEEN :start AND :end"),args)
        if spend is not None:
            values["marketing_spend"]=round(float(spend),2)
        rows=db.execute(text("""SELECT COUNT(*), SUM(CASE WHEN c.competitor_price<p.selling_price THEN 1 ELSE 0 END)
            FROM competitors c JOIN products p ON p.product_id=c.product_id WHERE c.date BETWEEN :start AND :end"""),args).one()
        values["undercut_rate"]=ratio(rows[1],rows[0])
    if not filters["channel"] and not filters["customer_segment"]:
        sql="""SELECT SUM(CASE WHEN i.closing_stock>0 THEN 1 ELSE 0 END),COUNT(i.closing_stock)
            FROM inventory i LEFT JOIN products p ON i.product_id=p.product_id WHERE i.date BETWEEN :start AND :end"""
        if sku:
            sql+=" AND i.product_id=:sku"
            args["sku"]=sku
        if cat:
            sql+=" AND p.category=:cat"
            args["cat"]=cat
        values["availability"]=ratio(*db.execute(text(sql),args).one())
    return values


def breakdown(frame,metric,split):
    result={}
    frame=frame.copy()
    for col in ("returned","fulfilled","cancelled"):
        frame[col]=frame.order_id.where(frame[col])
    frame["current"]=frame.day>=split
    for key,dim in DIMS.items():
        groups=frame.groupby([key,"current"],dropna=False,observed=True)
        money=groups[["paid","refund","gross","cost"]].sum()
        n=groups[["order_id","fulfilled","returned","cancelled"]].nunique()
        net=(money.paid-money.refund)/100
        values=dict(revenue=net, gross_profit=(net-money.cost/100).round(2),
                    gross_revenue=money.gross/100, order_count=n.order_id,
                    aov=(net/n.fulfilled).round(2),return_rate=(100*n.returned/n.fulfilled).round(4),
                    cancellation_rate=(100*n.cancelled/n.order_id).round(4))[metric]
        if metric in ("gross_profit","gross_revenue"):
            values=values.mask(groups["missing"].any())
        paired=values.unstack("current")
        titles=frame.groupby(key).product_name.first() if dim=="product" else {}
        items=[]
        for name,row in paired.iterrows():
            def amount(current):
                value=row.get(current)
                if pd.notna(value):
                    return float(value)
                if metric not in RATES and metric!="aov" and (name,current) not in values.index:
                    return 0.0
                return None
            a,b=amount(True),amount(False)
            if a is None and b is None:
                continue
            label=str(name) if pd.notna(name) else "Unassigned"
            title=titles.get(name,label)
            items.append(dict(id=label,name=str(title) if pd.notna(title) else label,current_val=a,previous_val=b,
                abs_change=round(a-b,4) if None not in (a,b) else None,pct_change=change(a,b),share_pct=None))
        result["by_"+dim]=sorted(items,key=lambda i:abs(i["abs_change"] or 0),reverse=True)
    return result


def daily(db, frame, metric, split, end, filters):
    from app.services.rca_anomaly import detect
    if metric in {"availability","marketing_spend"}:
        args=dict(start=split-timedelta(days=182),end=end)
        sql="SELECT date, SUM(spend) FROM marketing WHERE date BETWEEN :start AND :end GROUP BY date"
        if metric=="availability":
            sql="""SELECT i.date, 100.0*SUM(CASE WHEN i.closing_stock>0 THEN 1 ELSE 0 END)
                /NULLIF(COUNT(i.closing_stock),0) FROM inventory i LEFT JOIN products p
                ON i.product_id=p.product_id WHERE i.date BETWEEN :start AND :end"""
            for key in ("product_id","category"):
                if filters[key]:
                    sql+=(" AND i." if key=="product_id" else " AND p.")+key+"=:"+key
                    args[key]=filters[key]
            sql+=" GROUP BY i.date"
        values={date.fromisoformat(str(d)[:10]):round(float(v),4)
                for d,v in db.execute(text(sql),args) if v is not None}
    else:
        values={day:v for day,group in frame.groupby("day") if (v:=measures(group)[metric]) is not None}
    return detect(values,split,rate=metric in RATES,allow_negative=metric=="gross_profit")


def diagnose(db, metric="revenue", target_date=None, lookback_days=None, period="30d", start_date=None,
             end_date=None, filter_product_id=None, filter_category=None, filter_channel=None, filter_segment=None):
    low,high=db.execute(text("SELECT MIN(order_date),MAX(order_date) FROM orders")).one()
    if not high:
        raise HTTPException(422,"Upload orders before running RCA.")
    low,high=map(lambda x:date.fromisoformat(str(x)[:10]),(low,high))
    metric=ALIASES.get(metric.lower(),metric.lower())
    if metric not in LABELS:
        raise HTTPException(422,"Unsupported RCA metric.")
    try:
        end=date.fromisoformat(end_date or target_date or str(high))
        if period=="custom" and not (start_date and end_date):
            raise ValueError
        n=(lookback_days or int(period.removesuffix("d"))) if not start_date else None
        start=date.fromisoformat(start_date) if start_date else end-timedelta(days=n-1)
        days=(end-start).days+1
        if not 1<=days<=366 or end>high or start<low:
            raise ValueError
    except (ValueError,OverflowError):
        raise HTTPException(422,f"Choose 1–366 days within {low} to {high}.")
    prev=start-timedelta(days=days)
    last=start-timedelta(days=1)
    filters={k:v if v and v!="all" else None for k,v in zip(DIMS,[filter_product_id,filter_category,filter_channel,filter_segment])}
    history=prev if metric in {"availability","marketing_spend"} else min(prev,start-timedelta(days=182))
    df=load(db,max(low,history),end,filters)
    window=df[df.day>=prev]
    if window.empty and metric not in ("availability","marketing_spend"):
        raise HTTPException(422,"No matching orders for these dates and filters.")
    def aggregate(a,b):
        subset=window[(window.day>=a)&(window.day<=b)]
        return {**measures(subset),**context(db,a,b,filters)}
    cur=aggregate(start,end)
    old=aggregate(prev,last) if prev>=low else {}
    x,y=cur[metric],old.get(metric)
    if x is None:
        raise HTTPException(422,"Metric unavailable for this scope. Check source coverage, filters and denominators.")
    delta=round(x-y,4) if y is not None else None
    pct=change(x,y)
    unit="percent" if metric in RATES else "number" if metric=="order_count" else "currency"
    label=LABELS[metric]
    current=f"{start} to {end}"
    previous=f"{prev} to {last}"
    scope=" / ".join(v for v in filters.values() if v) or "Store-wide"
    explanation=f"{label} is {x:,.2f} for {current}. "
    explanation+=f"Previous value was {y:,.2f}." if y is not None else "A comparable baseline is unavailable."
    severity="unavailable" if pct is None else "critical_drop" if pct<=-15 else "moderate_drop" if pct<-5 else "surge" if pct>5 else "stable"
    controls=dict(metric=metric,metric_label=label,period=period,start_date=str(start),end_date=str(end),
        comparison_period=previous,comparison_start_date=str(prev),comparison_end_date=str(last),
        filter_product_id=filter_product_id,filter_category=filter_category,filter_channel=filter_channel,filter_segment=filter_segment)
    summary=dict(metric_key=metric,metric_label=label,unit=unit,current_value=x,previous_value=y,
        absolute_change=delta,percent_change=pct,severity=severity,period_current_label=current,
        period_previous_label=previous,simple_explanation=explanation,investigation_scope=scope)
    steps=[]
    if metric in ("revenue","gross_profit") and y is not None and None not in (cur["gross_revenue"],old["gross_revenue"]):
        for k,title,sign in [("gross_revenue","Gross sales",1),("discounts","Discounts",-1),
                             ("adjustment","Order adjustments",1),("refunds","Refunds",-1),("cost","Cost of retained goods",-1)]:
            if k=="cost" and metric!="gross_profit":
                continue
            amount=round(sign*(cur[k]-old[k]),2)
            steps.append(dict(category=k,name=title,value=amount,formatted_value=f"INR {amount:+,.2f}",
                              note="Signed change from previous period"))
    residual=round(delta-sum(i["value"] for i in steps),2) if steps else None
    financial=dict(is_additive_waterfall=bool(steps),title="Change reconciliation",subtitle="Recorded amounts",
                   baseline_value=y,final_value=x,total_change=delta,steps=steps,unexplained_residual=residual,
                   reconciliation_verified=residual==0,reconciliation_note="Accounting changes do not establish causation.")
    groups=breakdown(window,metric,start) if metric not in ("availability","marketing_spend") and old else {
        "by_"+dim:[] for dim in DIMS.values()}
    focus="Review the largest observed changes by product and channel."
    legacy=dict(analysis_id=str(uuid4()),metric=metric,analysis_date=str(end),root_cause_summary=explanation,
        recommended_focus_area=focus,data_evidence_points=[i["name"]+" "+i["formatted_value"] for i in steps],
        contributing_factors=[],anomaly=dict(metric=metric,period_current=current,period_baseline=previous,
        current_value=x,baseline_value=y,absolute_change=delta,percent_change=pct,status=severity))
    events=[dict(event_id="promo-"+str(r[0]),date=str(r[1]),title=str(r[2] or "Promotion"),event_type="promotion",
        description=f"Scheduled through {r[3]}",impact_level="unassessed") for r in db.execute(text(
        "SELECT promotion_id,start_date,festival,end_date FROM promotions WHERE start_date<=:b AND end_date>=:a ORDER BY start_date"),
        dict(a=start,b=end))] if not any(filters.values()) else []
    from app.schemas.rca import ComprehensiveRCAResponse
    return ComprehensiveRCAResponse(controls=controls,summary=summary,metrics=dict(current=cur,previous=old),
        factors=[],financial_impact=financial,business_impact=groups,unusual_activity=daily(db,df,metric,start,end,filters),
        event_timeline=events,next_steps=[dict(step_number=1,title="Investigate changes",action_type="review",
        description=focus,link_module="Analytics",link_path="/analytics")],advanced_analysis=None,legacy=legacy)

