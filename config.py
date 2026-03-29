"""
config.py — central configuration for AI Spend Anomaly Detector.
All thresholds, model names, and paths live here.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Amazon Bedrock — no API key needed, uses IAM role / AWS CLI credentials
# ---------------------------------------------------------------------------
BEDROCK_REGION   = os.getenv("BEDROCK_REGION",   "us-east-1")
# Full Bedrock model ID — update if you want a different Claude version
BEDROCK_MODEL_ID = os.getenv("BEDROCK_MODEL_ID", "anthropic.claude-3-haiku-20240307-v1:0")

AWS_PROFILE=os.getenv("AWS_PROFILE", "eesfinopsnonprod")

# ---------------------------------------------------------------------------
# Legacy Anthropic direct API (kept for reference — not used with Bedrock)
# ---------------------------------------------------------------------------
ANTHROPIC_API_KEY   = os.getenv("ANTHROPIC_API_KEY", "")   # not required for Bedrock
CLAUDE_MODEL        = BEDROCK_MODEL_ID                       # alias for backwards compat

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
DB_PATH             = os.getenv("DB_PATH", "data/spend.db")

# ---------------------------------------------------------------------------
# Anomaly detection thresholds
# ---------------------------------------------------------------------------
ZSCORE_THRESHOLD    = 2.5      # flag if |z| > this
IQR_MULTIPLIER      = 1.5      # flag if value > Q3 + multiplier * IQR
MIN_DATA_POINTS     = 5        # minimum rows before running stats

# ---------------------------------------------------------------------------
# Supported AI providers (used for normalisation)
# ---------------------------------------------------------------------------
SUPPORTED_PROVIDERS = ["openai", "anthropic", "bedrock", "azure_openai", "cohere"]

# ---------------------------------------------------------------------------
# Cost per 1K tokens (USD) — used when raw cost is not in the log
# Prices as of mid-2025; update as needed
# ---------------------------------------------------------------------------
COST_PER_1K_TOKENS = {
    "gpt-4o":                   {"input": 0.005,  "output": 0.015},
    "gpt-4o-mini":              {"input": 0.00015,"output": 0.0006},
    "gpt-3.5-turbo":            {"input": 0.0005, "output": 0.0015},
    "claude-3-5-sonnet":        {"input": 0.003,  "output": 0.015},
    "claude-3-haiku":           {"input": 0.00025,"output": 0.00125},
    "claude-haiku-4-5-20251001":{"input": 0.00025,"output": 0.00125},
    "amazon.titan-text-express":{"input": 0.0002, "output": 0.0006},
    "default":                  {"input": 0.001,  "output": 0.002},
}
