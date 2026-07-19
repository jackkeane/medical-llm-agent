#!/usr/bin/env python3
"""Smoke-test the Medical Clinic Service Bot via Dify Service API.

Stdlib only (urllib.request, json, os). Does not require third-party packages.

Environment:
  DIFY_BASE_URL  default http://localhost/v1
  DIFY_API_KEY   required (app API key from Studio → API Access)
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

# Must match the fixed text on the Human Handoff Answer node in medical-service-bot.yml
HANDOFF_FIXED_MESSAGE = (
    "You are being connected to a human agent. Please hold while we "
    "transfer your conversation. A clinic staff member will assist you "
    "shortly."
)

CASES = [
    {
        "name": "general_chat",
        "query": "hi there, how are you today?",
    },
    {
        "name": "medical_question",
        "query": (
            "Do statins reduce the risk of heart attack in adults with high cholesterol?"
        ),
    },
    {
        "name": "human_handoff",
        "query": "I want to speak to a human agent, please.",
    },
]


def _normalize_whitespace(text: str) -> str:
    return " ".join(text.split())


def chat_message(base_url: str, api_key: str, query: str) -> str:
    url = base_url.rstrip("/") + "/chat-messages"
    payload = {
        "inputs": {},
        "query": query,
        "response_mode": "blocking",
        "user": "smoke-test",
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code} from {url}: {err_body}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"Failed to reach {url}: {e}") from e

    try:
        parsed = json.loads(body)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"Non-JSON response from {url}: {body[:500]}") from e

    answer = parsed.get("answer")
    if answer is None:
        # Some streaming-bug versions still wrap content; surface keys for debug.
        raise RuntimeError(
            "Response missing 'answer' field. Keys: "
            + ", ".join(sorted(parsed.keys()))
            + f" Body preview: {body[:500]}"
        )
    return str(answer).strip()


def main() -> int:
    base_url = os.environ.get("DIFY_BASE_URL", "http://localhost/v1").strip()
    api_key = os.environ.get("DIFY_API_KEY", "").strip()

    if not api_key:
        print(
            "ERROR: DIFY_API_KEY is not set.\n\n"
            "1. Open the published Medical Clinic Service Bot in Dify Studio.\n"
            "2. Open API Access / Develop / API and create an app API key.\n"
            "3. Export it and re-run:\n\n"
            '   export DIFY_BASE_URL="http://localhost/v1"\n'
            '   export DIFY_API_KEY="app-xxxxxxxx"\n'
            "   python3 smoke_test.py\n",
            file=sys.stderr,
        )
        return 2

    print(f"DIFY_BASE_URL={base_url}")
    print(f"Posting {len(CASES)} blocking /chat-messages requests...\n")

    answers: dict[str, str] = {}
    for case in CASES:
        name = case["name"]
        query = case["query"]
        print(f"=== {name} ===")
        print(f"Q: {query}")
        try:
            answer = chat_message(base_url, api_key, query)
        except Exception as e:
            print(f"FAIL: {e}", file=sys.stderr)
            return 1
        answers[name] = answer
        print(f"A: {answer}\n")

    # Sanity: all three non-empty
    empty = [n for n, a in answers.items() if not a]
    if empty:
        print(f"FAIL: empty answer(s) for: {', '.join(empty)}", file=sys.stderr)
        return 1

    # Handoff must be the fixed Answer-node text (no LLM medical content)
    handoff = answers["human_handoff"]
    if _normalize_whitespace(handoff) != _normalize_whitespace(HANDOFF_FIXED_MESSAGE):
        # Allow minor trailing whitespace / single-line collapse, but reject LLM prose
        if "being connected to a human agent" not in handoff.lower():
            print(
                "FAIL: handoff answer does not contain the fixed handoff phrase.\n"
                f"Expected (normalized):\n  {HANDOFF_FIXED_MESSAGE}\n"
                f"Got:\n  {handoff}",
                file=sys.stderr,
            )
            return 1
        # Guard against accidental medical LLM content on this branch
        medical_markers = (
            "statin",
            "cholesterol",
            "heart attack",
            "not medical advice",
            "yes,",
            "no,",
            "maybe,",
        )
        lower = handoff.lower()
        if any(m in lower for m in medical_markers):
            print(
                "FAIL: handoff answer looks like LLM medical content, not the fixed message.\n"
                f"Got:\n  {handoff}",
                file=sys.stderr,
            )
            return 1
        print(
            "WARN: handoff text differs slightly from the DSL fixed message "
            "but still looks like a handoff (accepted)."
        )

    print("OK: all three intents returned non-empty answers; handoff is non-LLM fixed path.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
