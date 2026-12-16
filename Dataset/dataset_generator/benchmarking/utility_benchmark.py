"""Unified Utility Benchmarking Suite for InsightDI."""

from typing import Dict, Any
from pathlib import Path
import json
import pandas as pd

from dataset_generator.benchmarking.forecasting_utility import benchmark_forecasting_utility
from dataset_generator.benchmarking.segmentation_utility import benchmark_segmentation_utility


def run_utility_benchmarks(
    datasets: Dict[str, pd.DataFrame],
    output_dir: Path = None
) -> Dict[str, Any]:
    """Execute all downstream analytical utility benchmarks.
    
    Args:
        datasets: Dict of dataframes.
        output_dir: Optional directory to persist utility_report.json.
        
    Returns:
        Dict report of all utility benchmarks.
    """
    forecasting_res = benchmark_forecasting_utility(datasets)
    segmentation_res = benchmark_segmentation_utility(datasets)
    
    report = {
        "benchmark_suite": "InsightDI Analytical Utility Benchmarks",
        "benchmarks": {
            "demand_forecasting": forecasting_res,
            "customer_segmentation": segmentation_res,
        },
        "utility_summary": {
            "forecasting_signal_detected": forecasting_res.get("learnable_signal", False),
            "segmentation_viable": segmentation_res.get("cluster_separation_viable", False),
        }
    }
    
    if output_dir:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        with open(output_dir / "utility_report.json", "w") as f:
            json.dump(report, f, indent=2)
            
    return report
