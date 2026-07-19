# Notes — Dify version & DSL schema verification

Research date: **2026-07-19**. No local Dify instance was run in this sandbox (python/docker unavailable); schema was taken from current upstream source and real exported examples.

## Dify Community Edition version

| Item | Value | Source |
| --- | --- | --- |
| Latest CE tag (stable 1.x) | **1.16.0** | [GitHub Releases · langgenius/dify](https://github.com/langgenius/dify/releases) — release `v1.16.0` published **2026-07-17** (marked Latest) |
| Main branch version bump | `chore: bump version to 1.16.0` | [langgenius/dify commit / tree](https://github.com/langgenius/dify) |

Secondary (stale blog) references still mentioning 1.14.x were ignored in favor of the official release page.

## App DSL version constant

| Item | Value | Source |
| --- | --- | --- |
| `CURRENT_APP_DSL_VERSION` | **`"0.7.0"`** | [`api/constants/dsl_version.py` @ tag 1.16.0](https://raw.githubusercontent.com/langgenius/dify/1.16.0/api/constants/dsl_version.py) |
| Export always writes this version | `export_data["version"] = CURRENT_DSL_VERSION`, `kind: app` | [`api/services/app_dsl_service.py` @ 1.16.0](https://raw.githubusercontent.com/langgenius/dify/1.16.0/api/services/app_dsl_service.py) |
| Import requires string version | Non-string `version` raises; missing version defaults to `"0.1.0"` | same `import_app` path |
| Import requires `kind: app` | Filled as `"app"` if missing | same |

**This repo’s DSL uses `version: "0.7.0"`** to match CE 1.16.0 exports.

Note: third-party DSL authoring guides (e.g. yzmw123 skill docs) still recommend `"0.6.0"` as a “new DSL” target from mid-2026 source snapshots; upstream has since moved to **0.7.0**. Older minor versions generally import with warnings; major skew may require Studio confirmation.

## Top-level DSL shape (advanced-chat / Chatflow)

Verified from official export path + real exports:

```yaml
version: "0.7.0"   # string
kind: app
app:
  name: ...
  mode: advanced-chat   # Chatflow
  icon: ...
  icon_type: emoji
  icon_background: "#..."
  description: ...
  use_icon_as_answer_icon: false
dependencies: []        # optional; plugin-backed providers list here when present
workflow:
  conversation_variables: []
  environment_variables: []
  features: { ... }
  graph:
    nodes: [ ... ]
    edges: [ ... ]
```

Evidence:

- Export structure in [`app_dsl_service.py`](https://raw.githubusercontent.com/langgenius/dify/1.16.0/api/services/app_dsl_service.py) (`export_dsl` / `_append_workflow_export_data`)
- Real advanced-chat export sample: [infranodus generate-questions DSL](https://raw.githubusercontent.com/infranodus/dify-infranodus/main/generate-questions-infranodus-only.yml) (`mode: advanced-chat`, `kind: app`, graph nodes/edges)
- Recommended-app fixtures with `mode: advanced-chat` including Question Classifier template name in [`api/constants/recommended_apps.json` @ 1.16.0](https://raw.githubusercontent.com/langgenius/dify/1.16.0/api/constants/recommended_apps.json) (“Question Classifier + Knowledge + Chatbot”)
- Docs: [Key Concepts — Dify DSL](https://docs.dify.ai/en/learn/key-concepts), [CLI export → `kind: app` + `version`](https://docs.dify.ai/en/cli/reference/apps)

## Node schemas used in this app

### `start`

- `data.type: start`
- `data.variables: []` for chat-only Chatflow (`sys.query` is built-in)
- Wrapper: `type: custom`, string `id`, `position` / `positionAbsolute`, `sourcePosition: right`, `targetPosition: left`

### `question-classifier`

Fields modeled from:

- Real export snippets in [Winson-030/dify-DSL `DifyDocumentQueryWorkflow.yml`](https://raw.githubusercontent.com/Winson-030/dify-DSL/main/DifyDocumentQueryWorkflow.yml)
- Official recommended-app “Automated Email Reply” graph (classifier `classes` + edges with `sourceHandle: "1"` / `"2"`) embedded in `recommended_apps.json`
- Product docs: [Question Classifier](https://docs.dify.ai/en/cloud/use-dify/nodes/question-classifier) (class title vs description / class_name)
- Cross-check: [yzmw123 node-schemas.md](https://raw.githubusercontent.com/yzmw123/dify-workflow-dsl-skill/main/references/node-schemas.md)

Schema used:

```yaml
type: question-classifier
query_variable_selector: [sys, query]
classes:
  - id: "1"   # becomes edge sourceHandle
    name: "<class description read by the classifier LLM>"
model:
  provider: openai_api_compatible
  name: medical-7b-compressed
  mode: chat
  completion_params: { temperature: 0, max_tokens: 64 }
instruction: "..."
vision: { enabled: false }
```

Edges from classifier: `sourceHandle` equals class `id` (`"1"`, `"2"`, `"3"`).

### `llm`

```yaml
type: llm
model:
  provider: openai_api_compatible
  name: medical-7b-compressed
  mode: chat
  completion_params: { temperature: 0, max_tokens: <= 256 }
prompt_template:
  - id: <uuid-or-string>
    role: system | user
    text: "..."   # {{#sys.query#}} for user message
context: { enabled: false, variable_selector: [] }
memory:
  window: { enabled: true, size: 6 }
  role_prefix: { user: "", assistant: "" }
  query_prompt_template: "{{#sys.query#}}"
vision: { enabled: false }
```

Output field referenced by Answer nodes: `text` → `{{#<node_id>.text#}}`.

### `answer`

```yaml
type: answer
answer: "{{#llm_node_id.text#}}"   # or fixed plain string for handoff
variables: []
```

Chatflow terminals use **answer** (not workflow **end**). Documented distinction also appears in Dify teaching materials / QA content (Answer vs Output).

### Edges

```yaml
data:
  isInIteration: false
  sourceType: <data.type of source>
  targetType: <data.type of target>
id: <source>-<handle>-<target>-target
source: "<node id>"
sourceHandle: source | "<class id>"
target: "<node id>"
targetHandle: target
type: custom
zIndex: 0
```

## Model provider string

Task requirement: provider **`openai_api_compatible`**, model type LLM, completion mode Chat, model name **`medical-7b-compressed`**.

In pluginized Dify workspaces, marketplace exports use the longer identifier `langgenius/openai_api_compatible/openai_api_compatible` (org / plugin / provider namespace).

**Post-review update (2026-07-19):** the DSL now uses that full plugin ID in all three model-bearing nodes — Dify 1.x (including CE 1.16.0) is fully pluginized, so the short key `openai_api_compatible` is the legacy 0.x identifier and would likely leave models unbound on import. If your workspace still fails to resolve the provider, re-bind the three nodes in Studio after configuring the OpenAI-API-compatible provider (see README step 3).

## Service API (smoke test)

- Endpoint: `POST {DIFY_BASE_URL}/chat-messages`
- Auth: `Authorization: Bearer <app API key>`
- Body: `inputs`, `query`, `response_mode: "blocking"`, `user`
- Blocking JSON includes `answer` (string)

Docs: [Get Started with the Dify API](https://docs.dify.ai/en/guides/application-publishing/developing-with-apis), [Send Chat Message](https://docs.dify.ai/api-reference/chatflows/send-chat-message) (checked 2026-07).

Known historical issue: some 1.4–1.13 builds ignored `response_mode=blocking` and returned SSE for Chatflow; 1.16.0 is the pin used here. `smoke_test.py` fails clearly if `answer` is missing.

## Fields left slightly uncertain

| Field | Uncertainty | Mitigation |
| --- | --- | --- |
| `instruction` vs `instructions` on classifier | Older exports include both (`instruction: ''` and `instructions: ''`); newer UI docs emphasize class description + optional instruction | Set both; `instruction` carries the routing guidance |
| Class `name` vs separate `class_label` | 2026 docs describe title vs body separately; many exports still put the full description in `name` only | Full distinguishing text in `name` (works with historical exports) |
| `provider: openai_api_compatible` exact marketplace id | Depends on whether the workspace uses built-in vs plugin marketplace install | README instructs pre-import provider setup and re-select |
| DSL `0.7.0` on older CE | 1.15.x may still export 0.6.x | Pin README to 1.16.0; import confirmation may appear on minor skew |
| Optional node `height` / `width` / `viewport` | UI chrome; not required for execution | Included for sensible canvas layout on import |
| `memory.query_prompt_template` | Present on newer LLM node exports; older graphs omit it | Included for chat context; safe if ignored by older runtimes |

## Incident log — classifier JSON truncation (2026-07-19)

Live instance: Dify CE docker tag **`1.16.0-rc1`** (schema above verified against tag
1.16.0; the DSL imported and ran on rc1 without issue).

First smoke run against the freshly published app (`smoke_test.py`, blocking mode):

1. `general_chat` ("hi there, how are you today?") — **succeeded**, LLM answer returned.
2. `medical_question` ("Do statins reduce the risk of heart attack in adults with high
   cholesterol?") — **failed** with this exact response body:

```json
{"code": "invalid_param", "message": "Run failed: got invalid json object. error: Expecting ',' delimiter: line 1 column 83 (char 82)", "status": 400}
```

Root cause: the Question Classifier node makes the model emit a JSON object that echoes
the chosen class **name**; the original DSL used the paragraph-length class descriptions
as names and capped the node at `max_tokens: 64`. The full echo needs **100 tokens**
(measured with the served model's tokenizer — see `reports/intent_eval.json` →
`dify_classifier_json_tokens`), so generation stopped mid-object and the JSON parse died
at column 83. Fix applied to the DSL: short class names ("Medical question" etc., 47
tokens), routing guidance moved to `instruction`, cap raised to 256. After re-import and
publish, `smoke_test.py` passed 3/3.

## Files produced

1. `medical-service-bot.yml` — importable Chatflow DSL  
2. `README.md` — setup, mermaid diagram, LangGraph comparison  
3. `smoke_test.py` — three-intent blocking API check  
4. `NOTES.md` — this file  
