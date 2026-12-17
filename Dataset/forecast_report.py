"""Render a shareable offline dataset guide from the benchmark results."""
from pathlib import Path
import pandas as pd
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit

root = Path(__file__).parent / 'forecast_offline'
bench = root / 'benchmark'
c = Canvas(str(root / 'InsightDI-Forecast-Dataset.pdf'),pagesize=(595,842))
c.setTitle('InsightDI | Three years of synthetic sales')
navy,teal,muted,pale = '#112D48','#007D76','#455D70','#EBF5F5'


def box(x,y,w,h,color):
    c.setFillColor(HexColor(color))
    c.rect(x,842-y-h,w,h,fill=1,stroke=0)


def text(x,y,s,size=11,bold=False,color=navy):
    font = 'Helvetica-Bold' if bold else 'Helvetica'
    assert x+c.stringWidth(s,font,size)<587, s
    c.setFont(font,size)
    c.setFillColor(HexColor(color))
    c.drawString(x,842-y,s)


def para(y,s,x=42,w=510,size=11):
    for line in simpleSplit(s,'Helvetica',size,w):
        text(x,y,line,size,False,muted)
        y+=16
    return y


def page(n,title,section):
    box(0,0,595,6,teal)
    text(42,43,'INSIGHTDI    /    SALES FORECASTING',10,True,teal)
    text(440,43,section,9,True,muted)
    text(42,91,title,25,True)
    box(42,795,511,1,pale)
    text(42,815,'SYNTHETIC DATA     /     OFFLINE MODEL DEVELOPMENT',8,True,muted)
    text(513,815,f'0{n} / 03',9,True,teal)


def table(y,cols,rows,step=29):
    for i,row in enumerate(rows):
        top = y+i*step
        box(42,top,511,step,navy if i==0 else ('#F0F5F8' if i%2 else '#FFFFFF'))
        for x,item in zip(cols,row,strict=True):
            text(x,top+step*.65,str(item),10,i==0 or x==cols[0],'#FFFFFF' if i==0 else navy)

page(1,'Three years of synthetic sales','01    DATA GUIDE')
para(121,'We generated a separate business history for model development. It covers every day from 1 January 2021 through 31 December 2023. The platform still uses its original 2024 simulation.')
for x,label,value in [(42,'ORDERS','300,000'),(215,'CUSTOMERS','5,000'),(388,'PRODUCTS','500')]:
    box(x,169,165,73,pale)
    text(x+13,193,label,9,True,teal)
    text(x+13,223,value,21,True)
text(42,281,'How the eight source tables fit together',16,True)
table(299,[53,179,254],[
    ['Table','Rows','What one row represents'],
    ['Customers','5,000','A shopper, registration date and segment'],
    ['Products','500','A product, category, price and rating'],
    ['Orders','300,000','A checkout with its customer, date and total'],
    ['Order items','477,549','One product line in an order'],
    ['Inventory','547,500','Stock movements for one product on one day'],
    ['Marketing','5,475','One channel on one day, including spend and clicks'],
    ['Promotions','27','A planned sales event and discount window'],
    ['Competitors','367,500','A competitor offer for a product on a sampled date']])
text(42,604,'From an order to the forecast target',16,True)
para(634,'We add total_amount once per order on its order date. For example, two orders worth INR 800 and INR 1,200 give a daily target of INR 2,000, even if each contains several items.')
box(42,693,511,75,pale)
text(55,716,'What counts as revenue?',11,True,teal)
para(737,'The target matches the current dashboard calculation. It includes all order statuses and does not subtract refunds. It measures booked order value, not net receipts.',55,478,10)
c.showPage()

page(2,'How the simulation works','02    GENERATION')
para(122,'The original generator creates one continuous business history using random seed 137. It allocates 300,000 orders across 1,095 days according to relative demand.')
for i,label in enumerate(['Calendar','Daily demand','Orders','Daily totals']):
    x=42+i*132
    box(x,166,114,44,navy)
    text(x+12,193,label,11,True,'#FFFFFF')
    if i<3:
        text(x+117,193,'>',12,True,teal)
for i,(heading,detail) in enumerate([
    ('Timing changes the chance of an order','The generator raises weekend demand weights by 20% and October to December weights by 25%. January and February get a 10% reduction. Random variation keeps similar days from looking identical.'),
    ('Campaigns affect traffic','Each year includes seven calendar events and two flash sales. Event weights, discounts and marketing spend influence daily demand. Extra spending has a diminishing effect.'),
    ('Customer and product choices shape the basket','Registered shoppers are sampled by segment and response to offers. Product ratings, category preferences and competitor prices influence the items selected. Inventory is reconciled after orders are generated.'),
    ('Checks on the generated files','Schema, relationship and business rule checks passed. Average daily order value across the business was 73.2% higher on promotion days. Other factors also vary, so this comparison cannot isolate the effect of a campaign.')]):
    y=253+i*108
    text(42,y,f'0{i+1}',12,True,teal)
    text(72,y,heading,13,True)
    assert para(y+21,detail,72,469,10.5)<y+107
box(42,686,511,88,pale)
text(55,708,'Calendar assumption',11,True,teal)
para(729,'Sale dates repeat the 2024 calendar every year. For example, the Diwali campaign runs from 25 October to 3 November in all three years. Live forecasting needs the actual upcoming schedule because many festival dates move.',55,478,10)
c.showPage()

page(3,'Testing future sales','03    BENCHMARK')
para(121,'Each daily row contains a date, revenue, weekday, month, weekend flag and planned discount. We split the data by date so every forecast looks forward.')
table(165,[53,160,328],[
    ['File','Dates','Role'],
    ['train.csv','2021 and 2022','730 days to learn patterns'],
    ['validation.csv','January to June 2023','181 days to compare models'],
    ['test.csv','July to December 2023','184 days for the final check']],26)
text(42,300,'What the model knows',15,True)
para(325,'For a 30-day forecast, each target day uses history ending 30 days earlier. The regression models use 7- and 28-day averages of revenue, orders and marketing spend, plus volatility, trend, weekday history and scheduled sales. This avoids using future sales as inputs.')
text(42,402,'Daily revenue error on the test period',15,True)
para(425,'WAPE divides total absolute daily error by total actual revenue. Lower is better.',size=10)
scores = pd.read_csv(bench/'test_scores.csv').pivot(index='model',columns='days',values='wape_pct')
rows = [['Model','7 days','30 days','90 days']]
for name,row in scores.sort_values(7).iterrows():
    rows.append([name]+[f'{v:.2f}%' for v in row])
table(442,[53,235,341,449],rows,24)
para(655,'Ridge had the lowest test error. It combines inputs with a penalty on large weights. Harmonic regression uses repeating weekly and annual cycles. Weekly repeat copies the previous week.',size=10)
box(42,697,511,81,pale)
text(55,717,'Why the ranking needs another season of testing',11,True,teal)
para(736,'Validation favored LightGBM for 7 and 30 days and XGBoost for 90 days. We refit through June and tested on 26 weekly, six 30-day and two 90-day windows. Only two long forecasts and a repeating calendar limit how far we can generalize.',55,478,10)
c.showPage()
c.save()
