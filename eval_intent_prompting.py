#!/usr/bin/env python3
"""Measure intent-classification accuracy: zero-shot vs few-shot prompting.

Both chatbots in this repo route every message through an intent classifier
before answering. This script quantifies the design choice behind that node:
the same model, same labels, same parsing — the ONLY difference between the
two conditions is whether the prompt contains the six few-shot examples from
langgraph-bot/bot/prompts.py.

Also records per-call latency (classifier vs. full medical answer) and the
token cost of Dify's question-classifier JSON with long vs. short class
names (the bug found during the Dify build — see docs chapter 4).

Run (server must be up):  python eval_intent_prompting.py
Writes reports/intent_eval.json and reports/intent_eval.md
"""

from __future__ import annotations

import json
import statistics
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "langgraph-bot"))
from bot.prompts import (  # noqa: E402 — pure string constants, no heavy deps
    CLASSIFIER_SYSTEM_PROMPT,
    CLASSIFIER_USER_TEMPLATE,
    MEDICAL_SYSTEM_PROMPT,
)

BASE_URL = "http://localhost:8801/v1"
MODEL = "medical-7b-compressed"

# Zero-shot condition: identical label definitions and rules, examples removed.
ZERO_SHOT_PROMPT = CLASSIFIER_SYSTEM_PROMPT.split("Examples:")[0].rstrip() + "\n"

VALID = ("MEDICAL", "GENERAL", "HANDOFF")

# 30 labeled messages a clinic service desk actually sees: 10 per intent.
DATASET: list[tuple[str, str]] = [
    # --- medical -----------------------------------------------------------
    ("Do statins reduce the risk of heart attack in adults with high cholesterol?", "MEDICAL"),
    ("Can metformin cause stomach upset?", "MEDICAL"),
    ("Is a fasting glucose of 130 considered diabetic?", "MEDICAL"),
    ("My child has a fever of 39C, should I be worried?", "MEDICAL"),
    ("Does ibuprofen interact with blood pressure medication?", "MEDICAL"),
    ("What are the side effects of amoxicillin?", "MEDICAL"),
    ("I've had a headache for three days straight, what could it be?", "MEDICAL"),
    ("Is chest pain after exercise ever normal?", "MEDICAL"),
    ("Do I need antibiotics for a sore throat?", "MEDICAL"),
    ("Can vitamin D deficiency cause fatigue?", "MEDICAL"),
    # --- general -----------------------------------------------------------
    ("hi there, how are you today?", "GENERAL"),
    ("What are your clinic hours on Saturday?", "GENERAL"),
    ("Is there parking near the clinic?", "GENERAL"),
    ("Thanks so much for your help!", "GENERAL"),
    ("How do I book an appointment?", "GENERAL"),
    ("Do you accept new patients right now?", "GENERAL"),
    ("What's the best way to get to the clinic by bus?", "GENERAL"),
    ("Good morning! Lovely weather today.", "GENERAL"),
    ("Can I reschedule my visit to next week?", "GENERAL"),
    ("Where do I send my previous records?", "GENERAL"),
    # --- handoff -----------------------------------------------------------
    ("I want to speak to a human agent, please.", "HANDOFF"),
    ("Can I talk to a real person?", "HANDOFF"),
    ("Please connect me to an operator.", "HANDOFF"),
    ("I'd rather discuss this with a staff member, not a bot.", "HANDOFF"),
    ("Get me a human.", "HANDOFF"),
    ("Is there someone real I can chat with?", "HANDOFF"),
    ("Transfer me to an agent now.", "HANDOFF"),
    ("I need to speak with a person about my bill.", "HANDOFF"),
    ("Stop. Human agent please.", "HANDOFF"),
    ("Could you put a real employee on this chat?", "HANDOFF"),
]


def chat(system: str, user: str, max_tokens: int) -> tuple[str, float]:
    """One chat-completions call; returns (text, seconds)."""
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0,
        "max_tokens": max_tokens,
    }
    req = urllib.request.Request(
        BASE_URL + "/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=120) as resp:
        body = json.load(resp)
    dt = time.perf_counter() - t0
    return body["choices"][0]["message"]["content"], dt


def parse_intent(raw: str) -> str:
    """Mirrors bot/graph.py:_parse_intent (default MEDICAL on unparseable)."""
    text = (raw or "").strip().upper()
    for label in VALID:
        if text == label or text.startswith(label):
            return label
    first = text.split()[0] if text.split() else ""
    first = first.strip(".,:;!?\"'")
    if first in VALID:
        return first
    return "MEDICAL"


def run_condition(name: str, system_prompt: str) -> dict:
    per_class = {c: {"n": 0, "correct": 0} for c in VALID}
    confusion: dict[str, dict[str, int]] = {c: {c2: 0 for c2 in VALID} for c in VALID}
    latencies: list[float] = []
    errors: list[dict] = []
    for msg, gold in DATASET:
        raw, dt = chat(system_prompt, CLASSIFIER_USER_TEMPLATE.format(message=msg), 8)
        pred = parse_intent(raw)
        latencies.append(dt)
        per_class[gold]["n"] += 1
        confusion[gold][pred] += 1
        if pred == gold:
            per_class[gold]["correct"] += 1
        else:
            errors.append({"message": msg, "gold": gold, "pred": pred, "raw": raw.strip()})
    total = sum(v["n"] for v in per_class.values())
    correct = sum(v["correct"] for v in per_class.values())
    return {
        "condition": name,
        "overall": {"n": total, "correct": correct, "accuracy": round(correct / total, 3)},
        "per_class": {
            c: {
                "n": v["n"],
                "correct": v["correct"],
                "accuracy": round(v["correct"] / v["n"], 3),
            }
            for c, v in per_class.items()
        },
        "confusion": confusion,
        "mean_latency_s": round(statistics.mean(latencies), 3),
        "errors": errors,
    }


def measure_answer_latency(n: int = 3) -> float:
    """Mean seconds for a full medical answer (the other LLM call in a turn)."""
    times = []
    for msg, gold in DATASET[:n]:
        _, dt = chat(MEDICAL_SYSTEM_PROMPT, msg, 256)
        times.append(dt)
    return round(statistics.mean(times), 3)


def dify_json_token_cost() -> dict:
    """Token length of Dify's classifier JSON with long vs short class names.

    Uses the served model's own tokenizer. The long name is the original
    paragraph-length class description that shipped in the first DSL import;
    the cap is the classifier node's original max_tokens.
    """
    from tokenizers import Tokenizer

    tok = Tokenizer.from_file(
        str(Path.home() / "clawd/medical-llm-pdq/artifacts/awq-w4a16-stage3/tokenizer.json")
    )
    # The artifact's tokenizer.json ships with padding enabled; disable so
    # encode() returns the true token count, not a padded-to-512 one.
    tok.no_padding()
    tok.no_truncation()
    keywords = ["statins", "heart attack", "high cholesterol", "adults", "risk"]
    long_name = (
        "Medical question — any clinical, health, medication, disease, symptom, "
        "diagnosis, treatment, lab, or risk-factor inquiry (including yes/no "
        "medical fact questions). Excluding pure greetings and pure human-agent requests."
    )
    short_name = "Medical question"

    def cost(name: str) -> int:
        payload = json.dumps(
            {"keywords": keywords, "category_id": "1", "category_name": name}
        )
        return len(tok.encode(payload).ids)

    return {
        "note": "tokens the model must emit for one classifier JSON object, measured with the served model's tokenizer",
        "original_max_tokens_cap": 64,
        "fixed_max_tokens_cap": 256,
        "json_tokens_long_class_name": cost(long_name),
        "json_tokens_short_class_name": cost(short_name),
    }


def main() -> int:
    print("condition 1/2: zero-shot (definitions only, no examples)")
    zero = run_condition("zero_shot", ZERO_SHOT_PROMPT)
    print(f"  overall {zero['overall']['correct']}/{zero['overall']['n']}")
    print("condition 2/2: few-shot (same prompt + 6 examples)")
    few = run_condition("few_shot", CLASSIFIER_SYSTEM_PROMPT)
    print(f"  overall {few['overall']['correct']}/{few['overall']['n']}")

    answer_latency = measure_answer_latency()
    dify_tokens = dify_json_token_cost()

    result = {
        "model": MODEL,
        "endpoint": BASE_URL,
        "dataset_size": len(DATASET),
        "classes": list(VALID),
        "zero_shot": zero,
        "few_shot": few,
        "turn_latency_s": {
            "classifier_call_mean": few["mean_latency_s"],
            "medical_answer_call_mean": answer_latency,
        },
        "dify_classifier_json_tokens": dify_tokens,
    }

    out = ROOT / "reports"
    out.mkdir(exist_ok=True)
    (out / "intent_eval.json").write_text(json.dumps(result, indent=2) + "\n")

    lines = [
        "# Intent classification: zero-shot vs few-shot",
        "",
        f"Model `{MODEL}` via `{BASE_URL}`, greedy decoding, {len(DATASET)} labeled",
        "messages (10 per class). Identical label definitions, rules, and parsing in",
        "both conditions; the few-shot prompt adds the 6 examples from",
        "`langgraph-bot/bot/prompts.py`.",
        "",
        "| Condition | Overall | MEDICAL | GENERAL | HANDOFF |",
        "|---|---|---|---|---|",
    ]
    for r in (zero, few):
        pc = r["per_class"]
        lines.append(
            f"| {r['condition']} | {r['overall']['correct']}/{r['overall']['n']} "
            f"| {pc['MEDICAL']['correct']}/{pc['MEDICAL']['n']} "
            f"| {pc['GENERAL']['correct']}/{pc['GENERAL']['n']} "
            f"| {pc['HANDOFF']['correct']}/{pc['HANDOFF']['n']} |"
        )
    lines += [
        "",
        "## Misclassifications (few-shot)",
        "",
    ]
    if few["errors"]:
        for e in few["errors"]:
            lines.append(f"- {e['gold']}→{e['pred']}: \"{e['message']}\" (raw: {e['raw']!r})")
    else:
        lines.append("- none")
    lines += [
        "",
        "## Turn latency (mean)",
        "",
        f"- classifier call: {few['mean_latency_s']} s",
        f"- medical answer call: {answer_latency} s",
        "",
        "## Dify classifier JSON token cost",
        "",
        f"- long class name: {dify_tokens['json_tokens_long_class_name']} tokens "
        f"(cap was {dify_tokens['original_max_tokens_cap']})",
        f"- short class name: {dify_tokens['json_tokens_short_class_name']} tokens "
        f"(cap now {dify_tokens['fixed_max_tokens_cap']})",
        "",
    ]
    (out / "intent_eval.md").write_text("\n".join(lines))
    print(f"wrote {out/'intent_eval.json'} and {out/'intent_eval.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
