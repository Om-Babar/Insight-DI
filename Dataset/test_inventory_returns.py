"""Read-only regression tests for both inventory generators."""
from pathlib import Path
import numpy as np
import pandas as pd
from dataset_generator.config.parameters import DatasetConfig
from dataset_generator.generators.inventory import generate_inventory
from generate_scenarios import fulfill

def test_inventory():
    cfg = DatasetConfig(start_date="2021-01-01", end_date="2021-01-04")
    products = pd.DataFrame(dict(product_id=["A"], category=["Fashion"],
                                 current_stock=[5], reorder_level=[0]))
    orders = pd.DataFrame(dict(order_id=list("abcd"),order_date=["2021-01-01"]*4,
        order_status=["Cancelled","Returned","Pending","Returned"],
        return_date=[None,"2021-01-03",None,"2021-01-05"]))
    items = pd.DataFrame(dict(order_id=list("abcd"),product_id=["A"]*4,quantity=[99,2,1,1]))
    def run():
        return generate_inventory(cfg,products,orders,items,np.random.default_rng(42))[0]
    inv = run()
    assert inv.units_sold.tolist()==[4,0,0,0]
    assert inv.closing_stock.tolist()==[1,1,3,3]
    assert inv.restocked_units.tolist()==[0,0,2,0]
    def scenario():
        tables = dict(products=products.copy(),orders=orders,order_items=items)
        fulfill(tables)
        return tables
    tables = scenario()
    assert tables['inventory'].closing_stock.iloc[:4].tolist()==[1,1,3,3]
    assert 'a' in tables['orders'].order_id.values
    items.loc[1,'quantity']=8
    assert run().restocked_units.sum()==5
    assert scenario()['inventory'].restocked_units.sum()==1
    items.loc[1,'quantity']=2
    orders.loc[1,'return_date']='2021-01-01'
    assert run().closing_stock.iloc[0]==3
    orders.loc[1,'return_date']='2020-12-31'
    try:
        run()
    except ValueError:
        pass
    else:
        raise AssertionError('Early return accepted')


def test_original_replay():
    def read(name):
        return pd.read_csv(Path(__file__).parent/'output/final'/f'{name}.csv')
    products,orders,items = map(read,['products','orders','order_items'])
    opening = read('inventory').groupby('product_id').opening_stock.first()
    products['current_stock']=products.product_id.map(opening)
    inv,last = generate_inventory(DatasetConfig(start_date='2024-01-01',end_date='2024-12-31'),
                                products,orders,items,np.random.default_rng(42))
    lines = items.merge(orders,on='order_id')
    active = lines[lines.order_status!='Cancelled']
    issued = active.groupby(['product_id','order_date']).quantity.sum()
    due = lines[lines.order_status=='Returned'].groupby(['product_id','return_date']).quantity.sum()
    stock = inv.set_index(['product_id','date'])
    np.testing.assert_array_equal(stock.units_sold,issued.reindex(stock.index,fill_value=0))
    receipts = due.reindex(stock.index,fill_value=0)
    assert (stock.restocked_units>=receipts).all()
    assert (inv.opening_stock+inv.restocked_units-inv.units_sold==inv.closing_stock).all()
    assert (inv.closing_stock>=0).all()
    assert (inv.groupby('product_id').closing_stock.shift().fillna(inv.opening_stock)==inv.opening_stock).all()
    np.testing.assert_array_equal(last.current_stock,last.product_id.map(inv.groupby('product_id').closing_stock.last()))
    print(len(inv), 'balances;',inv.units_sold.sum(),'issued;',receipts.sum(),'returned;',due.sum()-receipts.sum(),'after cutoff')


if __name__=='__main__':
    test_inventory()
    test_original_replay()
