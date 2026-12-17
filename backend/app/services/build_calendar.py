"""Regenerate the bundled holiday schedule with python-holidays 0.111."""
from pathlib import Path
import json
import holidays

keys = {'Republic Day':'republic_day','Independence Day':'independence_day',
        'Holi':'holi','Dussehra':'navratri_dussehra','Diwali':'diwali','Diwali (Deepavali)':'diwali',
        'Raksha Bandhan':'raksha_bandhan'}
dates = {}
for year in range(2021,2036):
    for day,names in holidays.IN(years=year,subdiv='UP',language='en_US').items():
        for name in names.split('; '):
            if name in keys:
                dates[day.isoformat()] = keys[name]
    dates[f'{year}-12-31']='year_end'
Path(__file__).with_name('festival_dates.json').write_text(json.dumps(dates,sort_keys=True,indent=2))

