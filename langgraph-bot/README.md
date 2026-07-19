# Medical Clinic LangGraph Chatbot (Educational)

A small customer-service chatbot for a medical clinic built with **LangGraph**. Every user message is classified first (**query intent recognition**), then routed to a medical answer path, a general front-desk path, or a human handoff via `interrupt()`.

## Quickstart

1. **Start the model server** (vLLM or any OpenAI-compatible API) first, for example on `http://localhost:8801/v1` serving `medical-7b-compressed`.
2. (Optional) install deps if needed: `pip install -r requirements.txt`
3. Run the interactive CLI (activate the env first — `conda run` captures stdin, so the prompt would exit immediately):

```bash
conda activate py312   # or your env with the requirements installed
python chat.py
```

4. Or run the non-interactive smoke tests (server must be up):

```bash
python smoke_test.py
```

Type messages in the CLI; use `/quit` to exit. When a user asks for a human agent, the graph pauses and you answer at the `operator>` prompt.

## Graph overview

```mermaid
flowchart TD
    START([START]) --> classify_intent
    classify_intent -->|MEDICAL| medical_answer
    classify_intent -->|GENERAL| general_answer
    classify_intent -->|HANDOFF| human_handoff
    medical_answer --> END([END])
    general_answer --> END
    human_handoff --> END
```

## What each node teaches

**`classify_intent`** — The educational centerpiece. Before any reply is drafted, a dedicated LLM call maps the latest user utterance to exactly one of `MEDICAL`, `GENERAL`, or `HANDOFF`. Parsing is defensive (strip / uppercase / prefix match) and fails open to `MEDICAL` so uncertain cases still get a disclaimer-bearing answer. This is **intent recognition as a first-class graph step**, not an afterthought buried inside one mega-prompt.

**`medical_answer` / `general_answer`** — **Conditional edges** read `state["intent"]` and send the conversation down one of two answer nodes. Each node injects a different system prompt over the same message history: medical answers lead with a concise fact plus a mandatory “not a substitute for professional medical advice” line; general answers stay in a friendly front-desk persona and avoid clinical claims. Same model, different policy — routing is what makes that possible.

**Checkpointing / memory** — The graph is compiled with `MemorySaver` (or any checkpointer you pass in). Callers supply `config={"configurable": {"thread_id": ...}}`. Reusing a `thread_id` reloads prior messages so follow-ups like “what did I just say?” work without rebuilding history client-side. Smoke test case 4 exercises this on the same thread as the greeting.

**`human_handoff`** — When the user explicitly asks for a person, the node calls `langgraph.types.interrupt({reason, last_user_message})`. Execution suspends until the host resumes with `Command(resume=<operator text>)`; that text becomes the assistant message. This is the standard LangGraph pattern for **human-in-the-loop** without spinning a second process inside the node.

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `MEDBOT_BASE_URL` | `http://localhost:8801/v1` | OpenAI-compatible API base URL |
| `MEDBOT_MODEL` | `medical-7b-compressed` | Model name on the server |
| `MEDBOT_API_KEY` | `EMPTY` | API key (vLLM typically ignores this) |

## Project layout

```
bot/
  __init__.py
  llm.py          # ChatOpenAI factory (env-configured)
  prompts.py      # Classifier + medical + general prompts
  graph.py        # State, nodes, edges, build_graph()
chat.py           # Interactive streaming CLI
smoke_test.py     # Four routing / interrupt / memory cases
requirements.txt
README.md
```

## Smoke tests (what they assert)

| Case | Input | Expectation |
|---|---|---|
| 1 | Greeting | `intent == GENERAL`, non-empty reply |
| 2 | Statin / heart-attack question | `intent == MEDICAL`, non-empty reply |
| 3 | “Speak to a human agent” | `intent == HANDOFF`, interrupt raised, resume text becomes assistant message |
| 4 | Follow-up on case 1’s thread | Non-empty reply (checkpointer memory) |
