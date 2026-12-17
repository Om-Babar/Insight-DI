import pandas as pd
from app.integration import reconcile_inventory


def test_inventory_basis():
    lines = pd.DataFrame(dict(product_id=['A']*4+['B'],order_date=['2024-01-01']*5,
        order_status=['Delivered','Pending','Cancelled','Returned','Delivered'],quantity=[1,2,3,4,2]))
    stock = pd.DataFrame(dict(product_id=['A','B'],date=['2024-01-01']*2,units_sold=[10,2]))
    for units,basis in [(10,'ordered'),(7,'non_cancelled'),(1,'delivered')]:
        stock.loc[0,'units_sold']=units
        audit = reconcile_inventory(stock,lines)
        assert audit['basis']==basis and audit['mismatches']==0
    stock['units_sold']=[10,3]
    assert reconcile_inventory(stock,lines,'Original2024')['mismatches']==1
    assert reconcile_inventory(stock,lines)['mismatches']>0
