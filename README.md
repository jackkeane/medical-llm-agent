# medical-llm-agent — two service chatbots on one compressed model

Third walkthrough in a series that follows one medical 7B model from raw
finetuning data to a deployed application:

1. [medical-llm](https://github.com/jackkeane/medical-llm) — *Finetuning, visualized*
2. [medical-llm-pdq](https://github.com/jackkeane/medical-llm-pdq) — *Compression, visualized* (ends with the model behind a vLLM API)
3. **this repo** — *Chatbots, visualized*: that API becomes a clinic customer-service
   chatbot, built twice — once in code with **LangGraph**, once visually with **Dify**.

Both builds center on the same idea: **query intent recognition**. Every message is
classified — medical question, general chat, or a request for a human — *before* it is
answered, and each intent gets its own policy.

## 📖 Start with the walkthrough

Open **[`docs/index.html`](docs/index.html)** in a browser. Five chapters explain the
serving layer, the intent-recognition ablation (measured against the live endpoint),
both builds, and every bug hit along the way — all numbers reproducible from the
scripts in this repo.

## Layout

| Path | What it is |
|---|---|
| `serving/` | vLLM launcher + the system-folding chat template both bots require |
| `langgraph-bot/` | code-first bot: StateGraph, checkpointer memory, streaming CLI, `interrupt()` handoff |
| `dify-bot/` | visual bot: importable Chatflow DSL, setup guide, API smoke test |
| `eval_intent_prompting.py` | zero-shot vs few-shot classifier ablation → `reports/` |
| `docs/` | the visual walkthrough (start at `index.html`) |

## Quickstart

```bash
# 1. serve the model (needs the medical-llm-pdq repo checked out alongside)
bash serving/serve_vllm.sh

# 2. chat with the LangGraph bot (env with langgraph>=1.2, langchain>=1.3)
cd langgraph-bot && python chat.py

# 3. verify everything the docs claim
python langgraph-bot/smoke_test.py       # 4/4 against the live server
python eval_intent_prompting.py          # the chapter-2 ablation
```

The Dify build needs a running Dify CE instance — `dify-bot/README.md` walks through it
from zero.

## Requirements

- The compressed model artifact from `medical-llm-pdq` (AWQ W4A16, ~4 GB)
- A GPU that fits it (built and measured on a single RTX 4090)
- vLLM ≥ 0.15 for serving; Python 3.12 with langgraph 1.2.x / langchain 1.3.x for the bot
- Docker for the Dify half

**Education and research only — never for clinical use.** The subject of this repo is
chatbot architecture; the model's answers are not medical advice.
