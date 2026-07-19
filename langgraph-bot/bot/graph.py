"""LangGraph definition for the medical clinic chatbot.

Graph topology
--------------
    START → classify_intent → (conditional)
                ├─ MEDICAL  → medical_answer  → END
                ├─ GENERAL  → general_answer  → END
                └─ HANDOFF  → human_handoff   → END

Educational points packed into this module:
  * Intent recognition as a first-class graph node
  * Conditional edges driven by structured state
  * Checkpointing (MemorySaver) for multi-turn memory via thread_id
  * interrupt() + Command(resume=...) for human handoff
"""

from __future__ import annotations

from typing import Any, Literal, Optional

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.types import interrupt

from bot.llm import get_llm
from bot.prompts import (
    CLASSIFIER_SYSTEM_PROMPT,
    CLASSIFIER_USER_TEMPLATE,
    GENERAL_SYSTEM_PROMPT,
    MEDICAL_SYSTEM_PROMPT,
)

# Valid intent labels produced by the classifier (and fallback).
Intent = Literal["MEDICAL", "GENERAL", "HANDOFF"]
_VALID_INTENTS: tuple[str, ...] = ("MEDICAL", "GENERAL", "HANDOFF")


class BotState(MessagesState):
    """Conversation state: message history (add_messages) + classified intent."""

    intent: str  # MEDICAL | GENERAL | HANDOFF


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _latest_user_text(messages: list[Any]) -> str:
    """Return the text of the most recent human/user message."""
    for msg in reversed(messages):
        msg_type = getattr(msg, "type", None)
        if msg_type in ("human", "user"):
            content = msg.content
            if isinstance(content, str):
                return content
            # Multimodal / list content — flatten to string for classification.
            return str(content)
    return ""


def _parse_intent(raw: str) -> Intent:
    """Robustly map model output to one of the three intent labels.

    Strategy: strip, uppercase, then startswith-match so trailing punctuation
    or a short explanation still classifies correctly. Unparseable output
    defaults to MEDICAL — the safer path, because the medical answer node
    always attaches a professional-advice disclaimer.
    """
    text = (raw or "").strip().upper()
    # Prefer exact / prefix matches in a stable order.
    for label in _VALID_INTENTS:
        if text == label or text.startswith(label):
            return label  # type: ignore[return-value]
    # Also accept the label appearing as the first token.
    first = text.split()[0] if text.split() else ""
    first = first.strip(".,:;!?\"'")
    if first in _VALID_INTENTS:
        return first  # type: ignore[return-value]
    return "MEDICAL"


# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------


def classify_intent(state: BotState) -> dict[str, Any]:
    """Classify the latest user message into MEDICAL / GENERAL / HANDOFF.

    Uses a short, few-shot classifier prompt. max_tokens is kept tiny because
    the expected output is a single label word.
    """
    user_text = _latest_user_text(state["messages"])
    llm = get_llm(max_tokens=16)

    response = llm.invoke(
        [
            SystemMessage(content=CLASSIFIER_SYSTEM_PROMPT),
            HumanMessage(content=CLASSIFIER_USER_TEMPLATE.format(message=user_text)),
        ]
    )
    raw = response.content if isinstance(response.content, str) else str(response.content)
    intent = _parse_intent(raw)
    return {"intent": intent}


def medical_answer(state: BotState) -> dict[str, Any]:
    """Answer a medical question with the medical system prompt + history."""
    llm = get_llm(max_tokens=256)
    messages = [SystemMessage(content=MEDICAL_SYSTEM_PROMPT), *state["messages"]]
    response = llm.invoke(messages)
    return {"messages": [response]}


def general_answer(state: BotState) -> dict[str, Any]:
    """Answer a non-medical front-desk / small-talk turn."""
    llm = get_llm(max_tokens=256)
    messages = [SystemMessage(content=GENERAL_SYSTEM_PROMPT), *state["messages"]]
    response = llm.invoke(messages)
    return {"messages": [response]}


def human_handoff(state: BotState) -> dict[str, Any]:
    """Pause the graph and wait for a human operator.

    ``interrupt(payload)`` suspends execution and surfaces ``payload`` to the
    caller (under ``__interrupt__`` on ``invoke``, or via state tasks).
    When the caller resumes with ``Command(resume=<operator text>)``, that
    text becomes the return value of ``interrupt()`` and is stored as the
    assistant reply.
    """
    last_user = _latest_user_text(state["messages"])
    operator_text = interrupt(
        {
            "reason": "User requested a human agent",
            "last_user_message": last_user,
        }
    )
    # Operator text may arrive as str (or occasionally other JSON types).
    content = operator_text if isinstance(operator_text, str) else str(operator_text)
    return {"messages": [AIMessage(content=content)]}


def route_by_intent(state: BotState) -> Intent:
    """Conditional-edge router: read intent from state, default MEDICAL."""
    intent = (state.get("intent") or "MEDICAL").upper()
    if intent not in _VALID_INTENTS:
        return "MEDICAL"
    return intent  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Graph builder
# ---------------------------------------------------------------------------


def build_graph(checkpointer: Optional[Any] = None):
    """Construct and compile the clinic chatbot graph.

    Parameters
    ----------
    checkpointer :
        LangGraph checkpointer. Defaults to an in-memory ``MemorySaver`` so
        each ``thread_id`` keeps its own multi-turn history.

    Returns
    -------
    CompiledStateGraph
        Ready for ``invoke`` / ``stream`` with a config that includes
        ``configurable.thread_id``.
    """
    if checkpointer is None:
        checkpointer = MemorySaver()

    graph = StateGraph(BotState)

    graph.add_node("classify_intent", classify_intent)
    graph.add_node("medical_answer", medical_answer)
    graph.add_node("general_answer", general_answer)
    graph.add_node("human_handoff", human_handoff)

    graph.add_edge(START, "classify_intent")
    graph.add_conditional_edges(
        "classify_intent",
        route_by_intent,
        {
            "MEDICAL": "medical_answer",
            "GENERAL": "general_answer",
            "HANDOFF": "human_handoff",
        },
    )
    graph.add_edge("medical_answer", END)
    graph.add_edge("general_answer", END)
    graph.add_edge("human_handoff", END)

    return graph.compile(checkpointer=checkpointer)
