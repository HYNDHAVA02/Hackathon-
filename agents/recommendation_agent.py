"""
agents/recommendation_agent.py — Agent 4: Recommendation Agent.

Takes enriched anomalies (with root cause) and produces
prioritised, actionable cost-optimisation recommendations.
Persists the final anomaly records to the database.
"""

import json
import logging
from typing import List, Dict, Any

from utils.bedrock_client import call_claude
from utils.database import insert_anomaly

logger = logging.getLogger(__name__)

# Category → hint to steer Claude toward relevant recommendations
CATEGORY_HINTS = {
    "model_misuse":      "Consider whether a cheaper model (e.g. haiku/mini) can handle this use case.",
    "volume_spike":      "Check for runaway batch jobs, retry loops, or sudden user growth.",
    "pricing_change":    "Verify provider pricing page; consider locking in committed-use discounts.",
    "runaway_job":       "Implement per-job token budget caps and circuit breakers.",
    "new_integration":   "Ensure the new integration has rate limits and max_token guards.",
    "unknown":           "Investigate logs for the anomalous period and add token budget alerts.",
}


class RecommendationAgent:

    SYSTEM_PROMPT = """You are a FinOps cost optimisation expert for AI/LLM workloads.
Given an anomaly with its root cause, produce a concise, actionable recommendation.
Return a JSON object with:
  - recommendation  (string, ≤3 sentences, specific and actionable)
  - priority        ("immediate" | "this-week" | "backlog")
  - estimated_saving (string, rough % or $ range, or "unknown")
Return ONLY valid JSON, no markdown."""

    def __init__(self):
        pass   # Bedrock uses IAM credentials — no client init needed

    # ------------------------------------------------------------------
    def recommend(self, anomalies: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Add recommendation fields to each anomaly and persist to DB.
        Returns the final enriched anomaly list.
        """
        finalised = []
        for anomaly in anomalies:
            rec_data  = self._call_claude(anomaly)
            full_rec  = {**anomaly, **rec_data}
            self._persist(full_rec)
            finalised.append(full_rec)

        logger.info(f"RecommendationAgent: finalised {len(finalised)} anomalies.")
        return finalised

    # ------------------------------------------------------------------
    def _call_claude(self, anomaly: Dict) -> Dict[str, str]:
        category = anomaly.get("category", "unknown")
        hint     = CATEGORY_HINTS.get(category, "")

        prompt = f"""Anomaly:
  Provider:       {anomaly.get('provider')}
  Model:          {anomaly.get('model')}
  Team:           {anomaly.get('team')}
  Metric:         {anomaly.get('metric')}
  Actual value:   {anomaly.get('actual_value')}
  Expected value: {anomaly.get('expected_value')}
  Severity:       {anomaly.get('severity')}
  Root cause:     {anomaly.get('root_cause')}
  Category:       {category}

Hint: {hint}
"""
        try:
            text = call_claude(
                prompt     = prompt,
                system     = self.SYSTEM_PROMPT,
                max_tokens = 300,
            )
            data = json.loads(text.strip())
            return {
                "recommendation":   data.get("recommendation",   "No recommendation generated."),
                "priority":         data.get("priority",         "backlog"),
                "estimated_saving": data.get("estimated_saving", "unknown"),
            }
        except Exception as e:
            logger.warning(f"RecommendationAgent: Claude call failed ({e}).")
            return {
                "recommendation":   "Unable to generate recommendation.",
                "priority":         "backlog",
                "estimated_saving": "unknown",
            }

    def _persist(self, anomaly: Dict):
        record = {
            "period":          anomaly.get("period"),
            "provider":        anomaly.get("provider"),
            "model":           anomaly.get("model"),
            "team":            anomaly.get("team"),
            "metric":          anomaly.get("metric"),
            "actual_value":    anomaly.get("actual_value"),
            "expected_value":  anomaly.get("expected_value"),
            "z_score":         anomaly.get("z_score"),
            "severity":        anomaly.get("severity"),
            "root_cause":      anomaly.get("root_cause"),
            "recommendation":  anomaly.get("recommendation"),
        }
        try:
            insert_anomaly(record)
        except Exception as e:
            logger.warning(f"RecommendationAgent: DB insert failed ({e}).")
