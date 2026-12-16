"""Product generator module for InsightDI.

Generates category-stratified products with plausible cost, selling price,
brand associations, initial stock, reorder levels, and ratings.
"""

from typing import Dict, Any, List
import numpy as np
import pandas as pd

from dataset_generator.config.parameters import DatasetConfig
from dataset_generator.config.categories import PRODUCT_CATEGORIES

CATEGORY_ITEM_TYPES: Dict[str, List[str]] = {
    "Electronics": ["Wireless Earbuds", "Bluetooth Speaker", "Smartwatch", "Power Bank", "Fast Charger", "USB-C Hub", "Neckband"],
    "Fashion": ["Cotton Kurta", "Slim-fit Chinos", "Printed Saree", "Denim Jacket", "Linen Shirt", "Casual Hoodie", "Polo T-Shirt"],
    "Home & Kitchen": ["Non-Stick Fry Pan", "Stainless Steel Kadhai", "Mixer Grinder 750W", "Glass Water Bottle Set", "Cotton Bedsheet", "Pressure Cooker 3L"],
    "Beauty & Personal Care": ["Herbal Face Wash", "Vitamin C Serum", "Organic Shampoo", "Moisturizing Cream", "Sunscreen Gel SPF 50", "Hair Oil"],
    "Grocery": ["Organic Green Tea", "Cold Pressed Mustard Oil", "Whole Wheat Flour 5kg", "Raw Honey 500g", "Almonds 500g", "Basmati Rice 5kg"],
    "Sports": ["Yoga Mat 6mm", "Resistance Bands Set", "Badminton Racket Set", "Adjustable Dumbbells", "Running Shoes", "Hydration Bottle"],
    "Books": ["Financial Freedom Handbook", "Modern Indian History", "Data Analytics Essentials", "Mindful Living", "Vedic Mathematics Guide"],
    "Accessories": ["Genuine Leather Wallet", "Aviator Sunglasses", "Classic Analog Watch", "Canvas Laptop Backpack", "Stainless Steel Bracelet"],
}


def generate_products(config: DatasetConfig, rng: np.random.Generator) -> pd.DataFrame:
    """Generate synthetic product catalog.
    
    Args:
        config: DatasetConfig instance.
        rng: Deterministic numpy random generator.
        
    Returns:
        pd.DataFrame containing products table.
    """
    n = config.num_products
    categories = list(PRODUCT_CATEGORIES.keys())
    
    # Stratified distribution across categories
    cat_indices = rng.choice(len(categories), size=n)
    
    product_ids = [f"PROD{i+1:04d}" for i in range(n)]
    product_names = []
    chosen_categories = []
    brands = []
    cost_prices = []
    selling_prices = []
    current_stocks = []
    reorder_levels = []
    ratings = []
    
    for i in range(n):
        cat_name = categories[cat_indices[i]]
        cat_info = PRODUCT_CATEGORIES[cat_name]
        
        # Brand & Item Name
        brand = rng.choice(cat_info["brands"])
        item_pool = CATEGORY_ITEM_TYPES.get(cat_name, ["Standard Item"])
        item_type = rng.choice(item_pool)
        prod_name = f"{brand} {item_type}"
        
        # Cost and Selling Price (Log-uniform within category cost range for realistic distribution)
        c_min, c_max = cat_info["cost_range"]
        cost = float(np.exp(rng.uniform(np.log(c_min), np.log(c_max))))
        cost = round(cost, 2)
        
        # Markup (selling_price >= cost_price)
        m_min, m_max = cat_info["markup_range"]
        markup = float(rng.uniform(m_min, m_max))
        selling_price = round(cost * markup, 2)
        
        # Reorder level & Initial stock
        r_min, r_max = cat_info["reorder_level_range"]
        reorder_lvl = int(rng.integers(r_min, r_max + 1))
        
        s_min, s_max = cat_info["initial_stock_range"]
        # Stock initialized above reorder level
        stock = int(rng.integers(max(reorder_lvl + 10, s_min), s_max + 1))
        
        # Rating (Truncated normal around 4.1, range 1.0 to 5.0)
        raw_rating = float(rng.normal(4.1, 0.45))
        rating = round(min(5.0, max(1.0, raw_rating)), 1)
        
        product_names.append(prod_name)
        chosen_categories.append(cat_name)
        brands.append(brand)
        cost_prices.append(cost)
        selling_prices.append(selling_price)
        current_stocks.append(stock)
        reorder_levels.append(reorder_lvl)
        ratings.append(rating)
        
    df = pd.DataFrame({
        "product_id": product_ids,
        "product_name": product_names,
        "category": chosen_categories,
        "brand": brands,
        "cost_price": cost_prices,
        "selling_price": selling_prices,
        "current_stock": current_stocks,
        "reorder_level": reorder_levels,
        "rating": ratings,
    })
    
    return df
