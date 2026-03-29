"""
orchestrator.py — wires the four agents into a single pipeline.

Usage (Python):
    from orchestrator import run_pipeline
    results = run_pipeline(days=30)

Usage (CLI):
    python orchestrator.py --days 30
"""

import argparse
import json
import logging
from typing import List, Dict, Any

from agents.ingestion_agent      import IngestionAgent
from agents.detection_agent      import DetectionAgent
from agents.root_cause_agent     import RootCauseAgent
from agents.recommendation_agent import RecommendationAgent

logging.basicConfig(
    level   = logging.INFO,
    format  = "%(asctime)s | %(name)-30s | %(levelname)-8s | %(message)s",
    datefmt = "%H:%M:%S",
)
logger = logging.getLogger("orchestrator")


def run_pipeline(days: int = 30) -> List[Dict[str, Any]]:
    """
    Full agentic pipeline:
      1. DetectionAgent  — find statistical + LLM-confirmed anomalies
      2. RootCauseAgent  — explain each anomaly
      3. RecommendationAgent — suggest fixes and persist

    Returns the final list of enriched anomaly records.
    """
    logger.info("=" * 60)
    logger.info("AI Spend Anomaly Detector — pipeline starting")
    logger.info(f"Analysis window: {days} days")

    # Step 1 — Detect
    logger.info("[1/3] Running DetectionAgent ...")
    anomalies = DetectionAgent().detect(days=days)
    logger.info(f"      Found {len(anomalies)} anomalies.")

    if not anomalies:
        logger.info("No anomalies detected. Pipeline complete.")
        return []

    # Step 2 — Root cause
    logger.info("[2/3] Running RootCauseAgent ...")
    anomalies = RootCauseAgent().analyse(anomalies)

    # Step 3 — Recommend
    logger.info("[3/3] Running RecommendationAgent ...")
    anomalies = RecommendationAgent().recommend(anomalies)

    logger.info("=" * 60)
    logger.info(f"Pipeline complete. {len(anomalies)} anomalies fully analysed.")
    return anomalies


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the AI Spend Anomaly Detection pipeline.")
    parser.add_argument("--days",   type=int, default=30,   help="Look-back window in days")
    parser.add_argument("--seed",   action="store_true",    help="Seed demo data first")
    parser.add_argument("--json",   action="store_true",    help="Print results as JSON")
    args = parser.parse_args()

    if args.seed:
        from utils.data_generator import generate_spend_logs
        generate_spend_logs()

    results = run_pipeline(days=args.days)

    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            print(f"\n{'='*50}")
            print(f"Period:         {r.get('period')}")
            print(f"Provider/Model: {r.get('provider')}/{r.get('model')}")
            print(f"Team:           {r.get('team')}")
            print(f"Severity:       {r.get('severity').upper()}")
            print(f"Metric:         {r.get('metric')} = {r.get('actual_value'):.4f} (expected {r.get('expected_value'):.4f})")
            print(f"Root cause:     {r.get('root_cause')}")
            print(f"Recommendation: {r.get('recommendation')}")
            print(f"Priority:       {r.get('priority')}")
