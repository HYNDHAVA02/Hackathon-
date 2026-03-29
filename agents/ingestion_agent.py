"""
agents/ingestion_agent.py — Agent 1: Ingestion Agent.

Responsibilities:
  - Accept raw spend data (CSV, JSON, or dict list)
  - Normalise column names across providers
  - Compute cost_usd when not present using token counts
  - Store normalised records into SQLite
"""

import json
import logging
from io import StringIO
from typing import Union

import pandas as pd

from config import COST_PER_1K_TOKENS, SUPPORTED_PROVIDERS
from utils.database import get_connection, init_db

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Column alias map — maps provider-specific column names → canonical names
# ---------------------------------------------------------------------------
COLUMN_ALIASES = {
    # timestamps
    "created":           "timestamp",
    "date":              "timestamp",
    "datetime":          "timestamp",
    "time":              "timestamp",
    # provider
    "service":           "provider",
    "vendor":            "provider",
    # model
    "engine":            "model",
    "model_id":          "model",
    "deployment":        "model",
    # tokens
    "prompt_tokens":     "input_tokens",
    "completion_tokens": "output_tokens",
    "tokens_in":         "input_tokens",
    "tokens_out":        "output_tokens",
    "total_tokens":      "input_tokens",   # fallback — split later
    # cost
    "cost":              "cost_usd",
    "amount":            "cost_usd",
    "usd":               "cost_usd",
    "price":             "cost_usd",
    # team / use-case
    "department":        "team",
    "squad":             "team",
    "application":       "use_case",
    "feature":           "use_case",
}


class IngestionAgent:
    """Normalises raw AI spend data and persists it to SQLite."""

    REQUIRED_COLS = {"timestamp", "provider", "model"}

    def __init__(self):
        init_db()

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------
    def ingest_csv(self, csv_text: str) -> int:
        """Parse a CSV string and ingest. Returns number of rows inserted."""
        df = pd.read_csv(StringIO(csv_text))
        return self._ingest_dataframe(df)

    def ingest_json(self, json_text: str) -> int:
        """Parse a JSON array string and ingest."""
        records = json.loads(json_text)
        df      = pd.DataFrame(records)
        return self._ingest_dataframe(df)

    def ingest_dataframe(self, df: pd.DataFrame) -> int:
        """Ingest a pre-built DataFrame."""
        return self._ingest_dataframe(df.copy())

    # ------------------------------------------------------------------
    # Internal pipeline
    # ------------------------------------------------------------------
    def _ingest_dataframe(self, df: pd.DataFrame) -> int:
        df = self._rename_columns(df)
        df = self._validate(df)
        df = self._normalise_provider(df)
        df = self._compute_cost(df)
        df = self._select_columns(df)
        return self._persist(df)

    def _rename_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        df.columns = [c.lower().strip() for c in df.columns]
        return df.rename(columns=COLUMN_ALIASES)

    def _validate(self, df: pd.DataFrame) -> pd.DataFrame:
        missing = self.REQUIRED_COLS - set(df.columns)
        if missing:
            raise ValueError(f"IngestionAgent: missing required columns: {missing}")
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
        df = df.dropna(subset=["timestamp"])
        df["timestamp"] = df["timestamp"].dt.strftime("%Y-%m-%dT%H:%M:%S")
        return df

    def _normalise_provider(self, df: pd.DataFrame) -> pd.DataFrame:
        df["provider"] = df["provider"].str.lower().str.strip()
        return df

    def _compute_cost(self, df: pd.DataFrame) -> pd.DataFrame:
        """Fill missing cost_usd from token counts."""
        if "cost_usd" not in df.columns:
            df["cost_usd"] = 0.0

        df["input_tokens"]  = df.get("input_tokens",  pd.Series(0, index=df.index)).fillna(0).astype(int)
        df["output_tokens"] = df.get("output_tokens", pd.Series(0, index=df.index)).fillna(0).astype(int)

        mask = df["cost_usd"].isna() | (df["cost_usd"] == 0)
        if mask.any():
            def _calc_cost(row):
                rates = COST_PER_1K_TOKENS.get(row["model"],
                        COST_PER_1K_TOKENS["default"])
                return (row["input_tokens"]  / 1000 * rates["input"] +
                        row["output_tokens"] / 1000 * rates["output"])
            df.loc[mask, "cost_usd"] = df[mask].apply(_calc_cost, axis=1)

        df["cost_usd"] = df["cost_usd"].round(6)
        return df

    def _select_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        keep = ["timestamp", "provider", "model", "team", "use_case",
                "input_tokens", "output_tokens", "cost_usd", "request_id"]
        for col in keep:
            if col not in df.columns:
                df[col] = None
        return df[keep]

    def _persist(self, df: pd.DataFrame) -> int:
        with get_connection() as conn:
            df.to_sql("spend_logs", conn, if_exists="append", index=False)
        logger.info(f"IngestionAgent: inserted {len(df)} rows.")
        return len(df)
