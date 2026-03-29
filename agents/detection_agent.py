"""
agents/detection_agent.py — Agent 2: Anomaly Detection Agent.

Uses a two-pass approach:
  Pass 1 — Statistical:  Z-score + IQR on daily spend per (provider, model, team)
  Pass 2 — LLM review:   Claude confirms and ranks the flagged anomalies

Returns a list of anomaly dicts ready for the Root Cause Agent.
"""

import json
import logging
from typing import List, Dict, Any

import numpy as np
import pandas as pd

from config import ZSCORE_THRESHOLD, IQR_MULTIPLIER, MIN_DATA_POINTS
from utils.bedrock_client import call_claude
from utils.database import fetch_spend_df

logger = logging.getLogger(__name__)


class DetectionAgent:

    def __init__(self):
        pass   # Bedrock uses IAM credentials — no client init needed

    # ------------------------------------------------------------------
    # Main entry point
    # ------------------------------------------------------------------
    def detect(self, days: int = 30) -> List[Dict[str, Any]]:
        """
        Run anomaly detection over the last `days` of spend data.
        Returns a list of anomaly records.
        """
        df = fetch_spend_df(days=days)
        if df.empty:
            logger.warning("DetectionAgent: no spend data found.")
            return []

        daily = self._aggregate_daily(df)
        candidates = self._statistical_pass(daily)

        if not candidates:
            logger.info("DetectionAgent: no statistical anomalies found.")
            return []

        confirmed = self._llm_review_pass(candidates, daily)
        logger.info(f"DetectionAgent: {len(confirmed)} anomalies confirmed.")
        return confirmed

    # ------------------------------------------------------------------
    # Pass 1 — statistical
    # ------------------------------------------------------------------
    def _aggregate_daily(self, df: pd.DataFrame) -> pd.DataFrame:
        df["date"] = pd.to_datetime(df["timestamp"]).dt.date
        daily = (
            df.groupby(["date", "provider", "model", "team"])
            .agg(
                total_cost    = ("cost_usd",      "sum"),
                total_tokens  = ("input_tokens",  "sum"),
                request_count = ("id",            "count"),
            )
            .reset_index()
        )
        daily["date"] = daily["date"].astype(str)
        return daily

    def _statistical_pass(self, daily: pd.DataFrame) -> List[Dict[str, Any]]:
        candidates = []
        groups = daily.groupby(["provider", "model", "team"])

        for (provider, model, team), grp in groups:
            if len(grp) < MIN_DATA_POINTS:
                continue

            for metric in ["total_cost", "total_tokens", "request_count"]:
                series = grp[metric].values
                anomaly_rows = self._flag_anomalies(series, grp, metric)
                for row, z_score, expected in anomaly_rows:
                    candidates.append({
                        "period":         row["date"],
                        "provider":       provider,
                        "model":          model,
                        "team":           team,
                        "metric":         metric,
                        "actual_value":   float(row[metric]),
                        "expected_value": round(float(expected), 4),
                        "z_score":        round(float(z_score), 2),
                        "severity":       self._severity(abs(z_score)),
                    })

        return candidates

    def _flag_anomalies(self, series, grp, metric):
        """Return (row, z_score, expected) for rows that breach either threshold."""
        mean, std = np.mean(series), np.std(series)
        q1, q3    = np.percentile(series, 25), np.percentile(series, 75)
        iqr       = q3 - q1
        flagged   = []

        for _, row in grp.iterrows():
            val    = row[metric]
            z      = (val - mean) / std if std > 0 else 0
            iqr_hi = q3 + IQR_MULTIPLIER * iqr
            if abs(z) > ZSCORE_THRESHOLD or val > iqr_hi:
                flagged.append((row, z, mean))

        return flagged

    @staticmethod
    def _severity(abs_z: float) -> str:
        if abs_z >= 4:   return "critical"
        if abs_z >= 3:   return "high"
        if abs_z >= 2.5: return "medium"
        return "low"

    # ------------------------------------------------------------------
    # Pass 2 — LLM review
    # ------------------------------------------------------------------
    def _llm_review_pass(
        self,
        candidates: List[Dict],
        daily: pd.DataFrame,
    ) -> List[Dict]:
        """
        Ask Claude to review the candidate anomalies and return only
        the ones it agrees are genuinely anomalous.
        """
        summary = self._build_summary(candidates, daily)
        prompt  = f"""You are an AI cost analyst reviewing flagged spend anomalies.

Here is the statistical summary:
{summary}

For each flagged anomaly, assess whether it is a genuine concern or a false positive.
Return a JSON array. Each element must have:
  - period, provider, model, team, metric, actual_value, expected_value, z_score, severity
  - confirmed: true or false
  - confidence: "high" | "medium" | "low"

Return ONLY valid JSON, no markdown.
"""
        try:
            text     = call_claude(prompt=prompt, max_tokens=1500)
            reviewed = json.loads(text.strip())
            return [r for r in reviewed if r.get("confirmed", False)]
        except Exception as e:
            logger.warning(f"DetectionAgent LLM pass failed ({e}). Using statistical results.")
            return candidates

    def _build_summary(self, candidates: List[Dict], daily: pd.DataFrame) -> str:
        lines = [f"Total flagged: {len(candidates)}", ""]
        for c in candidates[:15]:   # cap to avoid token bloat
            lines.append(
                f"- {c['period']} | {c['provider']}/{c['model']} | team={c['team']} | "
                f"{c['metric']}={c['actual_value']:.4f} (expected ~{c['expected_value']:.4f}, "
                f"z={c['z_score']}, severity={c['severity']})"
            )
        return "\n".join(lines)
