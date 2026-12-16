"""Customer segmentation utility benchmarking for InsightDI."""

from typing import Dict, Any
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score


def benchmark_segmentation_utility(datasets: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
    """Evaluate K-Means clustering utility on customer behavioral features (RFM).
    
    Verifies that customer spending and frequency patterns support segmentation models.
    """
    customers_df = datasets["customers"]
    orders_df = datasets["orders"]
    
    # Calculate RFM per customer
    max_date = pd.to_datetime(orders_df["order_date"]).max()
    
    cust_orders = orders_df.groupby("customer_id").agg({
        "order_date": lambda x: (max_date - pd.to_datetime(x).max()).days,  # Recency
        "order_id": "count",                                                # Frequency
        "total_amount": "sum",                                              # Monetary
    }).reset_index().rename(columns={
        "order_date": "recency_days",
        "order_id": "frequency",
        "total_amount": "monetary",
    })
    
    # Average Order Value
    cust_orders["aov"] = cust_orders["monetary"] / np.maximum(1, cust_orders["frequency"])
    
    features = cust_orders[["recency_days", "frequency", "monetary", "aov"]]
    
    if len(features) < 10:
        return {
            "status": "SKIPPED",
            "message": "Insufficient customer purchase records."
        }
        
    scaler = StandardScaler()
    scaled_feats = scaler.fit_transform(features)
    
    # Fit K-Means with 4 clusters
    k = min(4, len(features) - 1)
    kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
    labels = kmeans.fit_predict(scaled_feats)
    
    sil_score = float(silhouette_score(scaled_feats, labels)) if len(np.unique(labels)) > 1 else 0.0
    inertia = float(kmeans.inertia_)
    
    return {
        "status": "COMPLETED",
        "task": "Customer Behavioral Segmentation (K-Means)",
        "k_clusters": k,
        "evaluated_customers": len(cust_orders),
        "metrics": {
            "silhouette_score": round(sil_score, 4),
            "inertia": round(inertia, 2),
        },
        "cluster_separation_viable": bool(sil_score > 0.20),
    }
