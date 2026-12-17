"""RCA regression tests using a private in-memory database."""
import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.services.rca_metrics import diagnose


@pytest.fixture
def db():
    with Session(create_engine("sqlite://")) as session:
        session.connection().connection.driver_connection.executescript("""
        CREATE TABLE customers(customer_id TEXT, customer_segment TEXT);
        CREATE TABLE orders(order_id TEXT,order_date TEXT,customer_id TEXT,order_status TEXT,total_amount REAL,refund_amount REAL,channel TEXT);
        CREATE TABLE products(product_id TEXT,category TEXT,product_name TEXT,selling_price REAL);
        CREATE TABLE order_items(order_id TEXT,product_id TEXT,order_item_id TEXT,quantity INT,unit_price REAL,final_price REAL,cost_price REAL);
        CREATE TABLE inventory(date TEXT,product_id TEXT,closing_stock INT);
        CREATE TABLE marketing(date TEXT,spend REAL);
        CREATE TABLE competitors(date TEXT,product_id TEXT,competitor_price REAL);
        CREATE TABLE promotions(promotion_id TEXT,start_date TEXT,end_date TEXT,festival TEXT);
        INSERT INTO customers VALUES('C','New');
        INSERT INTO products VALUES('A','Shoes','Alpha',70),('B','Shoes','Beta',40);
        INSERT INTO orders VALUES
          ('0','2024-01-01','C','Cancelled',100,0,'Web'),
          ('1','2024-01-02','C','Delivered',100,0,'Web'),
          ('2','2024-01-02','C','Returned',100,100,'Web'),
          ('3','2024-01-02','C','Cancelled',100,0,'Web'),
          ('4','2024-01-02','C','Pending',100,0,'Web');
        INSERT INTO order_items SELECT order_id,'A',order_id||'A',1,70,60,30 FROM orders;
        INSERT INTO order_items SELECT order_id,'B',order_id||'B',2,20,20,10 FROM orders;
        INSERT INTO inventory VALUES('2024-01-02','A',1),('2024-01-02','B',0);
        """)
        yield session


def test_status_and_reconciliation(db):
    result=diagnose(db,period="1d")
    m=result.metrics["current"]
    assert (m["order_count"],m["fulfilled"],m["gross_revenue"],m["revenue"],m["gross_profit"])==(4,2,220,100,50)
    assert (m["aov"],m["return_rate"],m["cancellation_rate"],m["availability"])==(50,50,25,50)
    assert result.financial_impact.reconciliation_verified
    assert result.summary.percent_change is None
    assert result.advanced_analysis is None
    assert m["marketing_spend"] is None


def test_multiline_filter(db):
    r=diagnose(db,period="1d",metric="aov",filter_category="Shoes",filter_segment="New",filter_channel="Web")
    assert r.summary.current_value==50 and r.summary.previous_value is None
    assert r.metrics["current"]["availability"] is None
    p=diagnose(db,period="1d",filter_product_id="B")
    assert p.summary.current_value==40 and p.metrics["current"]["refunds"]==40
    assert p.metrics["current"]["gross_profit"]==20


@pytest.mark.parametrize("params",[dict(period="custom"),dict(metric="unknown"),dict(filter_product_id="X",period="1d"),
                                    dict(metric="marketing_spend",period="1d")])
def test_unavailable(db,params):
    with pytest.raises(HTTPException) as error:
        diagnose(db,**params)
    assert error.value.status_code==422


def test_short_history(db):
    r=diagnose(db,period="2d")
    assert r.summary.previous_value is None and not r.unusual_activity
    assert r.financial_impact.reconciliation_verified is False

