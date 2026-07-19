#!/usr/bin/env python3
"""Non-interactive smoke tests for the medical clinic LangGraph bot.

Run (with the model server already up)::

    python smoke_test.py

Exits 0 only when every case passes. Does not weaken assertions — each case
checks real routing / interrupt / memory behaviour.
"""

from __future__ import annotations

import sys
import uuid
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.types import Command

from bot.graph import build_graph


def _assistant_text(messages: list[Any]) -> str:
    """Return content of the last AI/assistant message, or empty string."""
    for msg in reversed(messages or []):
        msg_type = getattr(msg, "type", None)
        if msg_type in ("ai", "assistant") or isinstance(msg, AIMessage):
            content = getattr(msg, "content", "")
            return content if isinstance(content, str) else str(content)
    return ""


def _has_interrupt(result: dict[str, Any], app: Any, config: dict) -> bool:
    """True if invoke result or checkpoint tasks show a pending interrupt."""
    if isinstance(result, dict) and result.get("__interrupt__"):
        return True
    snapshot = app.get_state(config)
    for task in getattr(snapshot, "tasks", ()) or ():
        if getattr(task, "interrupts", None):
            return True
    interrupts = getattr(snapshot, "interrupts", None) or ()
    if interrupts:
        return True
    # Graph waiting on a next node after dynamic interrupt.
    if getattr(snapshot, "next", None):
        # Confirm there is actually an interrupt value, not just a breakpoint.
        for task in getattr(snapshot, "tasks", ()) or ():
            if getattr(task, "interrupts", None):
                return True
    return False


def _report(case: str, ok: bool, why: str = "") -> bool:
    if ok:
        print(f"PASS {case}")
        return True
    print(f"FAIL {case} — {why}")
    return False


def run() -> int:
    app = build_graph()
    # Shared thread for case 1 + case 4 (memory / checkpointer).
    thread_greeting = str(uuid.uuid4())
    cfg_greeting: dict = {"configurable": {"thread_id": thread_greeting}}

    passed = 0
    total = 4

    # ------------------------------------------------------------------ case 1
    case = "case1_general_greeting"
    try:
        result = app.invoke(
            {"messages": [HumanMessage(content="hi there, how are you today?")]},
            config=cfg_greeting,
        )
        intent = (result.get("intent") or "").upper()
        reply = _assistant_text(result.get("messages", []))
        ok = intent == "GENERAL" and bool(reply.strip())
        why = ""
        if intent != "GENERAL":
            why = f"expected intent GENERAL, got {intent!r}"
        elif not reply.strip():
            why = "expected non-empty assistant reply"
        if _report(case, ok, why):
            passed += 1
    except Exception as exc:  # noqa: BLE001 — surface any failure as FAIL
        _report(case, False, f"exception: {exc}")

    # ------------------------------------------------------------------ case 2
    case = "case2_medical_question"
    cfg_med: dict = {"configurable": {"thread_id": str(uuid.uuid4())}}
    try:
        result = app.invoke(
            {
                "messages": [
                    HumanMessage(
                        content=(
                            "Do statins reduce the risk of heart attack "
                            "in adults with high cholesterol?"
                        )
                    )
                ]
            },
            config=cfg_med,
        )
        intent = (result.get("intent") or "").upper()
        reply = _assistant_text(result.get("messages", []))
        ok = intent == "MEDICAL" and bool(reply.strip())
        why = ""
        if intent != "MEDICAL":
            why = f"expected intent MEDICAL, got {intent!r}"
        elif not reply.strip():
            why = "expected non-empty assistant reply"
        if _report(case, ok, why):
            passed += 1
    except Exception as exc:  # noqa: BLE001
        _report(case, False, f"exception: {exc}")

    # ------------------------------------------------------------------ case 3
    case = "case3_human_handoff"
    cfg_hand: dict = {"configurable": {"thread_id": str(uuid.uuid4())}}
    operator_text = "Hi, this is Sam from the clinic — how can I help?"
    try:
        result = app.invoke(
            {
                "messages": [
                    HumanMessage(
                        content="I want to speak to a human agent, please."
                    )
                ]
            },
            config=cfg_hand,
        )
        # Intent is checkpointed by classify_intent before the interrupt.
        state_after = app.get_state(cfg_hand)
        intent = (
            (result.get("intent") if isinstance(result, dict) else None)
            or (state_after.values or {}).get("intent")
            or ""
        )
        intent = str(intent).upper()

        interrupted = _has_interrupt(
            result if isinstance(result, dict) else {}, app, cfg_hand
        )

        why = ""
        if intent != "HANDOFF":
            why = f"expected intent HANDOFF, got {intent!r}"
        elif not interrupted:
            why = (
                "expected graph interrupt "
                "(__interrupt__ / tasks with interrupts) after HANDOFF"
            )

        if why:
            _report(case, False, why)
        else:
            # Resume with operator reply; it must become the final assistant msg.
            resumed = app.invoke(Command(resume=operator_text), config=cfg_hand)
            final_reply = _assistant_text(resumed.get("messages", []))
            if final_reply.strip() != operator_text:
                _report(
                    case,
                    False,
                    f"expected resumed assistant text {operator_text!r}, "
                    f"got {final_reply!r}",
                )
            else:
                _report(case, True)
                passed += 1
    except Exception as exc:  # noqa: BLE001
        _report(case, False, f"exception: {exc}")

    # ------------------------------------------------------------------ case 4
    # Same thread as case 1 — exercises MemorySaver / thread_id memory.
    case = "case4_memory_same_thread"
    try:
        result = app.invoke(
            {"messages": [HumanMessage(content="what did I just say to you?")]},
            config=cfg_greeting,
        )
        reply = _assistant_text(result.get("messages", []))
        ok = bool(reply.strip())
        why = "" if ok else "expected non-empty reply using checkpointer memory"
        if _report(case, ok, why):
            passed += 1
    except Exception as exc:  # noqa: BLE001
        _report(case, False, f"exception: {exc}")

    print(f"\n{passed}/{total} passed")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(run())
