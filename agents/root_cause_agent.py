

"""
agents/root_cause_agent.py — Agent 3: Root Cause Agent.

Uses Claude to reason over confirmed anomalies and produce a plain-English
root cause explanation for each one.
"""

import json
import logging
from typing import List, Dict, Any

from utils.bedrock_client import call_claude
from utils.database import fetch_spend_df

logger = logging.getLogger(__name__)


class RootCauseAgent:

    SYSTEM_PROMPT = """You are a senior FinOps engineer specialising in AI/LLM cost management.
Given an anomaly in AI token spend, identify the most likely root cause.
Be specific and concise. Avoid generic statements.
Format: return a single JSON object with keys:
  - root_cause  (string, ≤2 sentences)
  - evidence    (string, what data points support this)
  - category    (one of: model_misuse | volume_spike | pricing_change | runaway_job | new_integration | unknown)
Return ONLY valid JSON, no markdown."""

    def __init__(self):
        pass   # Bedrock uses IAM credentials — no client init needed

    # ------------------------------------------------------------------
    def analyse(self, anomalies: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Enrich each anomaly dict with root_cause, evidence, and category.
        Returns the enriched list.
        """
        enriched = []
        for anomaly in anomalies:
            context  = self._build_context(anomaly)
            analysis = self._call_claude(context)
            enriched.append({**anomaly, **analysis})
        return enriched

    # ------------------------------------------------------------------
    def _build_context(self, anomaly: Dict) -> str:
        """Pull surrounding data to give Claude more context."""
        df = fetch_spend_df(days=14)
        if df.empty:
            surrounding = "No historical data available."
        else:
            df["date"] = df["timestamp"].str[:10]
            mask = (
                (df["provider"] == anomaly.get("provider")) &
                (df["model"]    == anomaly.get("model"))    &
                (df["team"]     == anomaly.get("team"))
            )
            subset = df[mask].groupby("date")["cost_usd"].sum().reset_index()
            surrounding = subset.to_string(index=False) if not subset.empty else "No matching rows."

        return f"""Anomaly details:
  Period:         {anomaly.get('period')}
  Provider:       {anomaly.get('provider')}
  Model:          {anomaly.get('model')}
  Team:           {anomaly.get('team')}
  Metric:         {anomaly.get('metric')}
  Actual value:   {anomaly.get('actual_value')}
  Expected value: {anomaly.get('expected_value')}
  Z-score:        {anomaly.get('z_score')}
  Severity:       {anomaly.get('severity')}

Historical daily cost for this provider/model/team (last 14 days):
{surrounding}
"""

    def _call_claude(self, context: str) -> Dict[str, str]:
        """Call Claude and return parsed root cause fields."""
        try:
            text = call_claude(
                prompt     = context,
                system     = self.SYSTEM_PROMPT,
                max_tokens = 400,
            )
            data = json.loads(text.strip())
            return {
                "root_cause": data.get("root_cause", "Unknown"),
                "evidence":   data.get("evidence",   ""),
                "category":   data.get("category",   "unknown"),
            }
        except Exception as e:
            logger.warning(f"RootCauseAgent: Claude call failed ({e}).")
            return {
                "root_cause": "Analysis unavailable.",
                "evidence":   str(e),
                "category":   "unknown",
            }
