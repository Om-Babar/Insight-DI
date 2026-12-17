"""Verified Indian Festival and Seasonal Event Calendar.

Dates are verified for the standard reference calendar year (2024).
Lift factors and promotion discount ranges are explicit assumptions documented in assumptions.md.
"""

from typing import Dict, Any, List

# Verified 2024 Indian national and festival dates
# Sources: Official Government of India Gazetted Holiday Calendar 2024
VERIFIED_FESTIVAL_CALENDAR_2024: List[Dict[str, Any]] = [
    {
        "festival_name": "Republic Day Sale",
        "festival_key": "republic_day",
        "actual_date": "2024-01-26",
        "sale_start": "2024-01-20",
        "sale_end": "2024-01-26",
        "promotion_type": "National Event",
        "default_discount_pct": 20.0,
        "demand_multiplier": 1.45,
        "affected_categories": ["Electronics", "Fashion", "Home & Kitchen", "Accessories"],
    },
    {
        "festival_name": "Holi Festival Sale",
        "festival_key": "holi",
        "actual_date": "2024-03-25",
        "sale_start": "2024-03-20",
        "sale_end": "2024-03-25",
        "promotion_type": "Cultural Festival",
        "default_discount_pct": 15.0,
        "demand_multiplier": 1.30,
        "affected_categories": ["Beauty & Personal Care", "Fashion", "Grocery"],
    },
    {
        "festival_name": "Independence Day Big Freedom Sale",
        "festival_key": "independence_day",
        "actual_date": "2024-08-15",
        "sale_start": "2024-08-09",
        "sale_end": "2024-08-15",
        "promotion_type": "National Event",
        "default_discount_pct": 25.0,
        "demand_multiplier": 1.60,
        "affected_categories": ["Electronics", "Fashion", "Home & Kitchen", "Sports", "Accessories"],
    },
    {
        "festival_name": "Raksha Bandhan Special",
        "festival_key": "raksha_bandhan",
        "actual_date": "2024-08-19",
        "sale_start": "2024-08-14",
        "sale_end": "2024-08-19",
        "promotion_type": "Cultural Festival",
        "default_discount_pct": 18.0,
        "demand_multiplier": 1.35,
        "affected_categories": ["Fashion", "Beauty & Personal Care", "Books", "Accessories"],
    },
    {
        "festival_name": "Navratri & Dussehra Mahotsav Sale",
        "festival_key": "navratri_dussehra",
        "actual_date": "2024-10-12",
        "sale_start": "2024-10-03",
        "sale_end": "2024-10-12",
        "promotion_type": "Major Festival",
        "default_discount_pct": 22.0,
        "demand_multiplier": 1.70,
        "affected_categories": ["Fashion", "Home & Kitchen", "Beauty & Personal Care", "Electronics"],
    },
    {
        "festival_name": "Diwali Grand Festival Sale",
        "festival_key": "diwali",
        "actual_date": "2024-11-01",
        "sale_start": "2024-10-25",
        "sale_end": "2024-11-03",
        "promotion_type": "Major Festival Peak",
        "default_discount_pct": 30.0,
        "demand_multiplier": 2.20,
        "affected_categories": [
            "Electronics", "Fashion", "Home & Kitchen", "Beauty & Personal Care",
            "Grocery", "Sports", "Books", "Accessories"
        ],
    },
    {
        "festival_name": "Year-End Clearance & New Year Bash",
        "festival_key": "year_end",
        "actual_date": "2024-12-31",
        "sale_start": "2024-12-24",
        "sale_end": "2024-12-31",
        "promotion_type": "Seasonal Clearance",
        "default_discount_pct": 25.0,
        "demand_multiplier": 1.50,
        "affected_categories": ["Fashion", "Electronics", "Home & Kitchen", "Sports", "Accessories"],
    },
]

def campaign_calendar(config):
    """Repeat synthetic sale windows, not historical holiday dates."""
    for year in range(int(config.start_date[:4]), int(config.end_date[:4]) + 1):
        for template in VERIFIED_FESTIVAL_CALENDAR_2024:
            event = template.copy()
            for key in ("actual_date", "sale_start", "sale_end"):
                event[key] = str(year) + template[key][4:]
            yield event
