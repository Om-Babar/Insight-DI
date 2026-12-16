"""Indian geographic reference data: verified states and cities.

No PII is used. Data represents standard Indian geographic divisions.
"""

from typing import List, Dict

INDIAN_LOCATIONS: List[Dict[str, str]] = [
    # Tier 1 Metros
    {"city": "Mumbai", "state": "Maharashtra", "tier": "Tier-1"},
    {"city": "Delhi", "state": "Delhi", "tier": "Tier-1"},
    {"city": "Bengaluru", "state": "Karnataka", "tier": "Tier-1"},
    {"city": "Hyderabad", "state": "Telangana", "tier": "Tier-1"},
    {"city": "Chennai", "state": "Tamil Nadu", "tier": "Tier-1"},
    {"city": "Kolkata", "state": "West Bengal", "tier": "Tier-1"},
    {"city": "Pune", "state": "Maharashtra", "tier": "Tier-1"},
    {"city": "Ahmedabad", "state": "Gujarat", "tier": "Tier-1"},
    
    # Tier 2 Hubs
    {"city": "Jaipur", "state": "Rajasthan", "tier": "Tier-2"},
    {"city": "Lucknow", "state": "Uttar Pradesh", "tier": "Tier-2"},
    {"city": "Chandigarh", "state": "Punjab", "tier": "Tier-2"},
    {"city": "Indore", "state": "Madhya Pradesh", "tier": "Tier-2"},
    {"city": "Kochi", "state": "Kerala", "tier": "Tier-2"},
    {"city": "Coimbatore", "state": "Tamil Nadu", "tier": "Tier-2"},
    {"city": "Nagpur", "state": "Maharashtra", "tier": "Tier-2"},
    {"city": "Patna", "state": "Bihar", "tier": "Tier-2"},
    {"city": "Bhopal", "state": "Madhya Pradesh", "tier": "Tier-2"},
    {"city": "Vadodara", "state": "Gujarat", "tier": "Tier-2"},
    {"city": "Visakhapatnam", "state": "Andhra Pradesh", "tier": "Tier-2"},
    {"city": "Surat", "state": "Gujarat", "tier": "Tier-2"},
    {"city": "Guwahati", "state": "Assam", "tier": "Tier-2"},
    {"city": "Bhubaneswar", "state": "Odisha", "tier": "Tier-2"},
    
    # Tier 3 Cities
    {"city": "Mysuru", "state": "Karnataka", "tier": "Tier-3"},
    {"city": "Jodhpur", "state": "Rajasthan", "tier": "Tier-3"},
    {"city": "Varanasi", "state": "Uttar Pradesh", "tier": "Tier-3"},
    {"city": "Agra", "state": "Uttar Pradesh", "tier": "Tier-3"},
    {"city": "Nashik", "state": "Maharashtra", "tier": "Tier-3"},
    {"city": "Madurai", "state": "Tamil Nadu", "tier": "Tier-3"},
    {"city": "Raipur", "state": "Chhattisgarh", "tier": "Tier-3"},
    {"city": "Ranchi", "state": "Jharkhand", "tier": "Tier-3"},
    {"city": "Mangaluru", "state": "Karnataka", "tier": "Tier-3"},
    {"city": "Dehradun", "state": "Uttarakhand", "tier": "Tier-3"},
    {"city": "Udaipur", "state": "Rajasthan", "tier": "Tier-3"},
]

# Configurable location tier weights (assumed e-commerce distribution)
TIER_DISTRIBUTION = {
    "Tier-1": 0.50,
    "Tier-2": 0.35,
    "Tier-3": 0.15,
}
