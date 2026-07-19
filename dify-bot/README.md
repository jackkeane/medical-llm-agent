# Medical Clinic Service Bot (Dify Chatflow)

Importable Dify **advanced-chat** (Chatflow) app that demonstrates **query intent recognition** with a **Question Classifier** node: medical questions, general chat, and human handoff each take a different path.

Target platform: **Dify Community Edition 1.16.0** (current stable 1.x as of July 2026). DSL file: `medical-service-bot.yml`.

---

## Prerequisites

- Docker Engine or Docker Desktop
- A chat-completions model already running **outside** Dify (this guide uses vLLM with an OpenAI-compatible API)
- Git

**Model endpoint (environment facts):**

| Where you call from | Base URL | API key | Model name |
| --- | --- | --- | --- |
| Host / non-Docker clients | `http://localhost:8801/v1` | `EMPTY` | `medical-7b-compressed` |
| Inside Dify Docker containers (Docker Desktop / WSL2) | `http://host.docker.internal:8801/v1` | `EMPTY` | `medical-7b-compressed` |
| Inside Dify on native Linux docker-engine | Prefer `extra_hosts: host.docker.internal:host-gateway` and the host.docker.internal URL, **or** `http://172.17.0.1:8801/v1` | `EMPTY` | `medical-7b-compressed` |

The model supports the system role, context length 4096, and short medical yes/no/maybe answers.

---

## Setup walkthrough (never run Dify before)

### (1) Clone Dify and start Docker Compose

```bash
git clone https://github.com/langgenius/dify.git
cd dify
git checkout 1.16.0   # pin to the version this DSL was written for
cd docker
cp .env.example .env
docker compose up -d
```

Wait until containers are healthy (`docker compose ps`). Web UI is typically at [http://localhost](http://localhost).

On **native Linux** (not Docker Desktop), so containers can reach the host vLLM:

```bash
# Option A: add to the api / worker / plugin_daemon services in docker-compose
# extra_hosts:
#   - "host.docker.internal:host-gateway"

# Option B: use http://172.17.0.1:8801/v1 as the provider base URL
```

### (2) First-run admin setup

1. Open [http://localhost/install](http://localhost/install)
2. Create the admin account and workspace when prompted
3. Sign in at [http://localhost](http://localhost)

### (3) Add the OpenAI-API-compatible model provider **before** import

Dify must already know the model, or every LLM / classifier node will show a missing model after import.

1. Go to **Settings → Model Providers** (or **Plugins / Model Providers**, depending on UI labels in 1.x)
2. Add / configure **OpenAI-API-compatible**
3. Set:
   - **API Base URL**: from the table above (from *inside* Docker: `http://host.docker.internal:8801/v1` or `http://172.17.0.1:8801/v1`)
   - **API Key**: `EMPTY`
   - **Model type**: LLM
   - **Model name**: `medical-7b-compressed`
   - **Completion mode**: Chat
4. Save and run the provider’s connection test if available

If you import the DSL *before* this step, re-open each **Query Intent Classifier**, **Medical Answer LLM**, and **General Chat LLM** node and re-select model `medical-7b-compressed` under provider `openai_api_compatible`.

### (4) Import the DSL

1. Open **Studio**
2. **Import DSL** (or **Create from DSL**)
3. Choose `medical-service-bot.yml` from this directory
4. Confirm the import (if Dify warns about DSL version, accept the migration for 0.7.0 ↔ your instance)

You should see a Chatflow named **Medical Clinic Service Bot**.

### (5) Test in Preview, then Publish

1. Open the app → **Preview** (debug chat)
2. Try the three intents:
   - General: `hi there, how are you today?`
   - Medical: `Do statins reduce the risk of heart attack in adults with high cholesterol?`
   - Handoff: `I want to speak to a human agent, please.`
3. Confirm the classifier routes correctly (handoff must show the fixed transfer text, not an LLM medical answer)
4. **Publish** the app when satisfied

### (6) Get the app API key for the smoke test

1. In the published app, open **API Access** / **Develop** / **API** (label varies slightly by version)
2. Create an API key
3. Self-hosted base URL for the Service API is usually `http://localhost/v1`

Run the smoke test (stdlib only; requires a host Python interpreter — not needed to import the YAML):

```bash
export DIFY_BASE_URL="http://localhost/v1"
export DIFY_API_KEY="app-xxxxxxxx"   # the key you just created
python3 smoke_test.py
```

Exit code `0` means all three branches returned non-empty answers and the handoff path matched the fixed message.

---

## Chatflow diagram

```mermaid
flowchart LR
  S[Start] --> QC[Question Classifier]
  QC -->|"1 Medical question"| LM[Medical Answer LLM]
  LM --> AM[Medical Answer]
  QC -->|"2 General chat"| LG[General Chat LLM]
  LG --> AG[General Chat Answer]
  QC -->|"3 Human handoff request"| AH[Human Handoff Answer<br/>fixed text, no LLM]
```

**Canvas layout (left → right):** Start → Classifier → three parallel branches (medical LLM+answer on top, general LLM+answer in the middle, handoff answer at the bottom).

---

## What this teaches

| Concern | This Dify Chatflow | Typical LangGraph |
| --- | --- | --- |
| Intent recognition | **Question Classifier** node: LLM classifies `sys.query` into named classes; each class is an outgoing edge handle (`"1"`, `"2"`, `"3"`) | You write a node that returns a label, then use **conditional edges** (`add_conditional_edges`) with a routing function |
| Branch targets | Visual nodes: LLM → Answer, or a pure **Answer** node with static text | Python callables / subgraphs per branch |
| No-code handoff | Handoff branch skips LLM entirely — fixed message in an Answer node | Same idea: a node that returns a constant string without calling a model |
| Memory | Optional LLM **memory window** on chat nodes | Checkpointer / message state on the graph |
| Ops surface | Importable YAML DSL, Studio canvas, built-in Preview + Service API | Code-first graph, deploy your own HTTP layer |

The pedagogical centerpiece is **intent recognition without hand-written if/else on keywords**: the classifier is a first-class workflow node, analogous to LangGraph’s conditional edge router, but configured in the Studio UI and exported as DSL.

---

## Files

| File | Purpose |
| --- | --- |
| `medical-service-bot.yml` | Dify DSL export — import via Studio |
| `smoke_test.py` | Blocking `/chat-messages` checks for three intents |
| `NOTES.md` | Version / schema sources and uncertainties |
| `README.md` | This guide |

---

## Troubleshooting

- **Model not found after import** — complete step (3), then re-select the model on each LLM/classifier node.
- **Connection refused from Dify to vLLM** — containers cannot see `localhost` on the host; use `host.docker.internal` or `172.17.0.1` as above.
- **Classifier always picks one class** — lower temperature is already `0`; tighten class descriptions in the classifier node if needed.
- **Handoff answer looks “medical”** — the handoff branch must stay a plain Answer node (no LLM). Re-check edges from class `"3"`.
