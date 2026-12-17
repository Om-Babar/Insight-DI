"""Retrospective store-wide net sales analysis. Run python -m app.services.rca_model to train."""
from pathlib import Path
import json

import numpy as np
import pandas as pd
from sqlalchemy import text
import xgboost as xgb

MODEL = Path(__file__).with_name("rca_sales.json")
REPORT = MODEL.with_suffix(".metrics.json")
SQL = """
WITH daily AS (
 SELECT order_date AS day, count(*) AS orders,
 count(*) FILTER (WHERE lower(trim(order_status))='returned') AS returns,
 count(*) FILTER (WHERE lower(trim(order_status)) IN ('cancelled','canceled')) AS cancellations,
 sum(CASE WHEN lower(trim(order_status)) IN ('completed','delivered','returned')
 THEN coalesce(total_amount,0)-coalesce(refund_amount,0) ELSE 0 END) AS revenue
 FROM orders WHERE order_date BETWEEN :a AND :b GROUP BY order_date
), baskets AS (
 SELECT o.order_date AS day, sum(i.quantity) AS units,
 avg(i.discount_pct) AS discount, avg(p.selling_price) AS product_mix,
 sum(CASE WHEN lower(trim(o.order_status)) IN ('completed','delivered') THEN i.quantity ELSE 0 END) AS retained_units,
 sum(CASE WHEN lower(trim(o.order_status)) IN ('completed','delivered') THEN i.quantity*p.selling_price ELSE 0 END)*1.0 /
 nullif(sum(CASE WHEN lower(trim(o.order_status)) IN ('completed','delivered') THEN i.quantity ELSE 0 END),0) AS retained_price_mix
 FROM orders o JOIN order_items i ON i.order_id=o.order_id
 JOIN products p ON p.product_id=i.product_id
 WHERE o.order_date BETWEEN :a AND :b GROUP BY o.order_date
)
SELECT d.*, b.units,b.discount,b.product_mix,b.retained_units,b.retained_price_mix,
 (SELECT max(discount_pct) FROM promotions WHERE d.day BETWEEN start_date AND end_date) AS promotion,
 (SELECT sum(spend) FROM marketing WHERE date=d.day) AS marketing
 FROM daily d JOIN baskets b USING(day) ORDER BY d.day
"""


def data(db, start, end):
    df = pd.read_sql(text(SQL), db.connection(), params=dict(a=start,b=end), index_col="day")
    df.index = pd.to_datetime(df.index)
    df["weekend"] = (df.index.day_of_week>=5).astype(int)
    df["promotion"] = df.promotion.fillna(0)
    df = df.astype(float)
    df["units_per_order"] = df.units / df.orders
    df["return_rate"] = df.returns / df.orders
    df["cancellation_rate"] = df.cancellations / df.orders
    df["retained_share"] = df.retained_units / df.units.replace(0,np.nan)
    return df


def offline(folder):
    """Use exactly the serving SQL on a disposable in-memory snapshot."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    engine = create_engine("sqlite://")
    with engine.begin() as conn:
        for table in ("orders","order_items","products","marketing","promotions"):
            for chunk in pd.read_csv(Path(folder)/(table+".csv"), chunksize=50000):
                chunk.to_sql(table,conn,index=False,if_exists="append")
        for table,column in [("orders","order_id"),("products","product_id"),("marketing","date")]:
            conn.execute(text(f"CREATE INDEX idx_{table} ON {table}({column})"))
        with Session(conn) as session:
            return data(session,"2021-01-01","2023-12-31")


def scores(y, pred):
    err = np.abs(y-pred)
    return dict(mae=float(err.mean()), wape=float(100*err.sum()/np.abs(y).sum()),
                r2=float(1-(err**2).sum()/((y-y.mean())**2).sum()))


def train(df, extra=None):
    if len(df)<120 or not df.index.is_monotonic_increasing or not (df.index.diff()[1:]==pd.Timedelta(days=1)).all():
        raise ValueError("Need at least 120 consecutive days")
    y = df.revenue
    x = df.drop(columns="revenue")
    cut = int(len(df)*.8)
    val = int(len(df)*.65)
    n = 0
    if extra is not None:
        if extra.empty or extra.index.max() >= df.index.min() or not extra.columns.equals(df.columns):
            raise ValueError("Expected matching historical scenarios before the target year")
        n = len(extra)
        combined = pd.concat([extra,df])
        x, y = combined.drop(columns="revenue"), combined.revenue
        val += n
        cut += n
    params = dict(seed=42,nthread=2,objective="reg:squarederror",eval_metric="mae")
    def matrix(a,b):
        return xgb.DMatrix(x.iloc[a:b],label=y.iloc[a:b])
    training, validation = matrix(0,val), matrix(val,cut)
    trials = []
    for depth in (2,3,5):
        for eta in (.04,.1):
            for sample in (.8,1.0):
                config = dict(params,max_depth=depth,eta=eta,subsample=sample)
                tune = xgb.train(config,training,450,evals=[(validation,"validation")],
                                 early_stopping_rounds=30,verbose_eval=False)
                trials.append((tune.best_score,tune.best_iteration+1,config))
    loss,rounds,best = min(trials,key=lambda t:t[0])
    model = xgb.train(best,matrix(0,cut),rounds)
    test = matrix(cut,None)
    pred = model.predict(test)
    shap = model.predict(test,pred_contribs=True)
    np.testing.assert_allclose(shap.sum(axis=1,dtype=float),pred,atol=5,rtol=1e-5)
    target = y.iloc[cut:]
    unit_rate = y.iloc[:cut].sum()/x.units.iloc[:cut].sum()
    report = dict(extra_days=n,params=best,trials=len(trials),validation_mae=loss,training=val,validation=cut-val,test=len(target),rounds=rounds,
                  test_start=str(target.index[0].date()),test_end=str(target.index[-1].date()),
                  xgboost=scores(target,pred),weekly=scores(target,y.shift(7).iloc[cut:]),
                  unit_baseline=scores(target,x.units.iloc[cut:]*unit_rate),
                  max_shap_error=float(abs(shap.sum(axis=1,dtype=float)-pred).max()))
    return model,report


def explain(db, day):
    if not MODEL.exists():
        return None
    df = data(db,day,day)
    if df.empty:
        return None
    model = xgb.Booster()
    model.load_model(MODEL)
    features = df[model.feature_names]
    matrix = xgb.DMatrix(features)
    values = model.predict(matrix,pred_contribs=True)[0]
    pred = float(model.predict(matrix)[0])
    factors = [dict(name=k.replace("_"," "),impact=float(v)) for k,v in zip(features.columns,values[:-1])]
    return dict(base=float(values[-1]), estimate=pred, residual=float(df.revenue.iloc[0])-pred,
                factors=sorted(factors,key=lambda f:-abs(f["impact"])))


if __name__ == "__main__":
    from app.db.session import SessionLocal
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("scenarios", nargs="+", type=Path, help="Historical raw CSV folders")
    args = parser.parse_args()
    extra = pd.concat([offline(folder) for folder in args.scenarios])
    with SessionLocal() as db:
        model,report = train(data(db,"2024-01-01","2024-12-31"),extra)
    model.save_model(MODEL)
    REPORT.write_text(json.dumps(report,indent=2))
    print(report)
