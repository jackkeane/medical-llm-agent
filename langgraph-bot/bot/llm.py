"""LLM factory for the medical clinic bot.

Connects to a vLLM (or any OpenAI-compatible) server via langchain-openai.
Configuration is env-driven so the same code works against local or remote
endpoints without hard-coding secrets or hostnames.
"""

from __future__ import annotations

import os

from langchain_openai import ChatOpenAI

# Defaults match the local vLLM medical-7b-compressed deployment.
_DEFAULT_BASE_URL = "http://localhost:8801/v1"
_DEFAULT_MODEL = "medical-7b-compressed"
_DEFAULT_API_KEY = "EMPTY"

# Context window is 4096; keep generation short for snappy clinic replies.
_DEFAULT_MAX_TOKENS = 256


def get_llm(
    *,
    temperature: float = 0.0,
    max_tokens: int = _DEFAULT_MAX_TOKENS,
) -> ChatOpenAI:
    """Return a ChatOpenAI client configured from environment variables.

    Env vars
    --------
    MEDBOT_BASE_URL : OpenAI-compatible API base (default localhost:8801/v1)
    MEDBOT_MODEL    : model name served by vLLM (default medical-7b-compressed)
    MEDBOT_API_KEY  : API key (default "EMPTY" — vLLM does not validate keys)

    Parameters
    ----------
    temperature :
        Sampling temperature. 0 for deterministic classify / answer turns.
    max_tokens :
        Cap on generated tokens (keep <= 256 for this serving setup).
    """
    return ChatOpenAI(
        base_url=os.environ.get("MEDBOT_BASE_URL", _DEFAULT_BASE_URL),
        api_key=os.environ.get("MEDBOT_API_KEY", _DEFAULT_API_KEY),
        model=os.environ.get("MEDBOT_MODEL", _DEFAULT_MODEL),
        temperature=temperature,
        max_tokens=max_tokens,
    )
