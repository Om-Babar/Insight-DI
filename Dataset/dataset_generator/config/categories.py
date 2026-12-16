"""Product categories, brand pools, and price parameters.

Prices are specified in Indian Rupees (INR).
All distributions are configurable assumptions documented in assumptions.md.
"""

from typing import Dict, List, Any

PRODUCT_CATEGORIES: Dict[str, Dict[str, Any]] = {
    "Electronics": {
        "brands": ["VoltMax", "AuraTech", "ZephyrGadgets", "NexAudio", "IndiCore", "ElectraPlus"],
        "cost_range": (800.0, 15000.0),
        "markup_range": (1.15, 1.40),  # selling_price = cost_price * markup
        "reorder_level_range": (10, 30),
        "initial_stock_range": (40, 120),
        "base_daily_demand_lambda": 1.8,
        "price_elasticity": -1.35,  # Moderate-high price sensitivity
    },
    "Fashion": {
        "brands": ["UrbanDesi", "KalaKriti", "VogueBharat", "TrendNest", "SutraStyle", "ChicFab"],
        "cost_range": (250.0, 3500.0),
        "markup_range": (1.30, 1.85),
        "reorder_level_range": (15, 45),
        "initial_stock_range": (60, 200),
        "base_daily_demand_lambda": 2.5,
        "price_elasticity": -1.50,  # High price sensitivity
    },
    "Home & Kitchen": {
        "brands": ["RasoiKing", "GrihaComfort", "PureLiving", "SteelCraft", "UrbanNest", "KitchenPro"],
        "cost_range": (300.0, 5500.0),
        "markup_range": (1.25, 1.55),
        "reorder_level_range": (10, 35),
        "initial_stock_range": (50, 150),
        "base_daily_demand_lambda": 1.6,
        "price_elasticity": -1.10,
    },
    "Beauty & Personal Care": {
        "brands": ["AyurGlow", "DermaBliss", "NaturalEssence", "VedaRoots", "LuxeOrganics"],
        "cost_range": (150.0, 1800.0),
        "markup_range": (1.35, 1.90),
        "reorder_level_range": (20, 50),
        "initial_stock_range": (80, 250),
        "base_daily_demand_lambda": 2.2,
        "price_elasticity": -1.05,
    },
    "Grocery": {
        "brands": ["DesiHarvest", "FarmPristine", "SwadOrganics", "DailyPantry", "GramShree"],
        "cost_range": (60.0, 800.0),
        "markup_range": (1.10, 1.30),
        "reorder_level_range": (30, 80),
        "initial_stock_range": (100, 350),
        "base_daily_demand_lambda": 3.2,
        "price_elasticity": -0.85,  # Low price elasticity (necessity)
    },
    "Sports": {
        "brands": ["StaminaX", "AgileFit", "DronaActive", "ProGear", "AeroTrack"],
        "cost_range": (400.0, 6000.0),
        "markup_range": (1.25, 1.60),
        "reorder_level_range": (10, 30),
        "initial_stock_range": (35, 110),
        "base_daily_demand_lambda": 1.2,
        "price_elasticity": -1.20,
    },
    "Books": {
        "brands": ["VidyaPublishing", "AksharGranth", "HorizonPress", "GyanKosh", "IndoPrints"],
        "cost_range": (120.0, 900.0),
        "markup_range": (1.20, 1.50),
        "reorder_level_range": (15, 40),
        "initial_stock_range": (50, 160),
        "base_daily_demand_lambda": 1.4,
        "price_elasticity": -0.90,
    },
    "Accessories": {
        "brands": ["OrnoCraft", "UrbanChic", "LeatherCraft", "SparkleGem", "Modish"],
        "cost_range": (180.0, 2200.0),
        "markup_range": (1.35, 1.80),
        "reorder_level_range": (15, 40),
        "initial_stock_range": (60, 180),
        "base_daily_demand_lambda": 1.9,
        "price_elasticity": -1.40,
    },
}
