#!/usr/bin/env python3
"""Interactive CLI for the medical clinic LangGraph chatbot.

Usage
-----
1. Start the OpenAI-compatible model server (vLLM) on the configured base URL.
2. Run:  python chat.py
3. Type messages; exit with /quit.

Features exercised here:
  * Live token streaming (stream_mode=\"messages\") filtered to answer nodes
  * Intent tag printed after each turn
  * Human handoff via interrupt() → operator prompt → Command(resume=...)
"""

from __future__ import annotations

import uuid
from typing import Any

from langchain_core.messages import HumanMessage
from langgraph.types import Command

from bot.graph import build_graph

# Nodes whose LLM tokens we show to the user (never the classifier label).
_ANSWER_NODES = frozenset({"medical_answer", "general_answer", "human_handoff"})

# ANSI dim styling for the intent tag (no-op if terminal ignores codes).
_DIM = "\033[2m"
_RESET = "\033[0m"


def _chunk_text(chunk: Any) -> str:
    """Extract printable text from a streamed message chunk."""
    content = getattr(chunk, "content", None)
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    # Some providers stream list-of-blocks; join text parts.
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
            else:
                text = getattr(block, "text", None)
                if text:
                    parts.append(str(text))
        return "".join(parts)
    return str(content)


def _get_interrupt_payload(app: Any, config: dict) -> Any | None:
    """Return the first pending interrupt value, if the graph is paused."""
    snapshot = app.get_state(config)
    for task in getattr(snapshot, "tasks", ()) or ():
        interrupts = getattr(task, "interrupts", None) or ()
        if interrupts:
            return interrupts[0].value
    # Fallback: some versions expose interrupts on the snapshot itself.
    interrupts = getattr(snapshot, "interrupts", None) or ()
    if interrupts:
        return interrupts[0].value
    return None


def _print_intent_tag(app: Any, config: dict) -> None:
    """Print a dim intent tag from the latest checkpointed state."""
    snapshot = app.get_state(config)
    values = snapshot.values if snapshot else {}
    intent = (values.get("intent") or "?").lower()
    print(f"{_DIM}[intent: {intent}]{_RESET}")


def _stream_turn(app: Any, inputs: Any, config: dict) -> None:
    """Stream assistant tokens for one turn; only from answer nodes."""
    for item in app.stream(inputs, config=config, stream_mode="messages"):
        # stream_mode=\"messages\" yields (message_chunk, metadata) tuples.
        if not isinstance(item, tuple) or len(item) != 2:
            continue
        message_chunk, metadata = item
        node = (metadata or {}).get("langgraph_node", "")
        if node not in _ANSWER_NODES:
            continue
        text = _chunk_text(message_chunk)
        if text:
            print(text, end="", flush=True)


def main() -> None:
    app = build_graph()
    thread_id = str(uuid.uuid4())
    config: dict = {"configurable": {"thread_id": thread_id}}

    print("Medical clinic chatbot (LangGraph). Type /quit to exit.")
    print(f"thread_id={thread_id}\n")

    while True:
        try:
            user_line = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not user_line:
            continue
        if user_line.lower() in {"/quit", "/exit", "quit", "exit"}:
            break

        # --- normal user turn ------------------------------------------------
        _stream_turn(
            app,
            {"messages": [HumanMessage(content=user_line)]},
            config,
        )
        print()  # newline after streamed tokens (if any)

        # --- handoff interrupt? ----------------------------------------------
        payload = _get_interrupt_payload(app, config)
        if payload is not None:
            print(f"\n[handoff interrupt] {payload}")
            try:
                operator_reply = input("operator> ")
            except (EOFError, KeyboardInterrupt):
                print()
                break

            # Resume: operator text becomes the assistant message.
            # (AIMessage written by human_handoff is not an LLM stream, so print it.)
            _stream_turn(app, Command(resume=operator_reply), config)
            print(operator_reply)

        _print_intent_tag(app, config)
        print()


if __name__ == "__main__":
    main()
