"""
utils/bedrock_client.py — shared Amazon Bedrock client wrapper.

Provides a single call_claude() function that mirrors the Anthropic SDK's
messages.create() interface so the agents need minimal changes.

Bedrock model IDs for Claude:
  claude-3-5-sonnet  → anthropic.claude-3-5-sonnet-20241022-v2:0
  claude-3-haiku     → anthropic.claude-3-haiku-20240307-v1:0
  claude-3-opus      → anthropic.claude-3-opus-20240229-v1:0

No API key is needed — Bedrock uses the Lambda execution role credentials
(or your local AWS CLI profile) automatically via boto3.
"""

import json
import logging
import boto3
from config import BEDROCK_REGION, BEDROCK_MODEL_ID, AWS_PROFILE

logger = logging.getLogger(__name__)

_bedrock_client = None


def get_bedrock_client():
    """Return a cached boto3 Bedrock runtime client."""
    global _bedrock_client
    if _bedrock_client is None:
         session = boto3.Session(profile_name=AWS_PROFILE) 
         _bedrock_client = session.client(
            service_name='bedrock-runtime',
            region_name=BEDROCK_REGION,
        )
    return _bedrock_client


def call_claude(
    prompt: str,
    system: str = "",
    max_tokens: int = 1000,
    model_id: str = None,
) -> str:
    """
    Invoke Claude on Bedrock using the Messages API (Anthropic format).

    Args:
        prompt:     User message content.
        system:     Optional system prompt.
        max_tokens: Maximum tokens in the response.
        model_id:   Bedrock model ID — defaults to BEDROCK_MODEL_ID from config.

    Returns:
        The assistant's reply as a plain string.

    Raises:
        RuntimeError if the Bedrock call fails.
    """
    model_id = model_id or BEDROCK_MODEL_ID
    client   = get_bedrock_client()

    body = {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens":        max_tokens,
        "messages": [
            {"role": "user", "content": prompt}
        ],
    }
    if system:
        body["system"] = system

    try:
        response = client.invoke_model(
            modelId     = model_id,
            body        = json.dumps(body),
            contentType = "application/json",
            accept      = "application/json",
        )
        result = json.loads(response["body"].read())
        return result["content"][0]["text"]
    except Exception as e:
        logger.error(f"Bedrock invoke_model failed (model={model_id}): {e}")
        raise RuntimeError(f"Bedrock call failed: {e}") from e
