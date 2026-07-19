# Adversarial fact-check: `docs/` vs primary sources

Scope: six walkthrough pages under `docs/` checked against `reports/intent_eval.{json,md}`, `eval_intent_prompting.py`, `langgraph-bot/`, `dify-bot/`, `serving/`, root `README.md`, plus the provided external facts. Only mismatches and overclaims are listed.

---

## `docs/index.html`

- **[MINOR] index.html — routing-overhead tile shows `0.04 s`** — claim: “0.04 s / one extra LLM call per turn.” — source: `reports/intent_eval.json` → `turn_latency_s.classifier_call_mean` is **0.039** (not 0.04). Chapter 2 uses the exact value; overview silently rounds and diverges from the chapter it teases. — evidence: `reports/intent_eval.json` L137–138; `docs/02-intent.html` tile “0.039 s”.

- **[NITPICK] index.html — smoke-test subtitle order** — claim: “routing · memory · interrupt · resume.” — source: `langgraph-bot/smoke_test.py` case order is routing, routing, interrupt+resume, memory. Not wrong, but inconsistent with Ch. 3’s tile (“routing · routing · interrupt · memory”). — evidence: `langgraph-bot/smoke_test.py` cases 1–4; `docs/03-langgraph.html` smoke tile.

*(Accuracy tiles 28/30, 26/30, medical 6/10→9/10, charts/aria-label/table, 4/4 and 3/3 smoke claims match sources/external facts — not listed.)*

---

## `docs/01-serving.html`

- **[MAJOR] 01-serving.html — deployed size tile `3.9 GiB`** — claim: “3.9 GiB · AWQ 4-bit · medical-7b-compressed.” — external fact: deployed artifact is **3.79 GB** (fp16 13.51 GB → 3.79 GB, −72%). **3.9 GiB ≈ 4.19 GB**, not 3.79 GB; even as a decimal “GB” rounding, the unit **GiB** is wrong (3.79 GB ≈ **3.53 GiB**). Root README says “~4 GB” (also loose, but not GiB). — evidence: task external facts; root `README.md` L51; tile at `docs/01-serving.html` L47–48.

- **[MINOR] 01-serving.html — “20-line Jinja chat template” (twice)** — claim: fix is a “20-line” / “20-line variant” template. — source: `serving/chat_template_system.jinja` is **21 lines**. — evidence: `wc`/file length of `serving/chat_template_system.jinja`.

- **[MAJOR] 01-serving.html — post-fix live answer quote unsupported in-repo** — claim: system+user request now answers in character with *“I am fine, thank you. How can I assist you today?”*. — source: no log, smoke test, or report in this repo records that string; external live-answer list does not include it either. Presented as verified measurement without an artifact. — evidence: absence from `reports/`, `langgraph-bot/smoke_test.py`, `dify-bot/smoke_test.py`; quote at `docs/01-serving.html` L133–134.

- **[NITPICK] 01-serving.html — `serve_vllm.sh` code block path** — claim: `--chat-template serving/chat_template_system.jinja`. — source: script uses `"$(pwd)/chat_template_system.jinja"` after `cd` into `serving/`. Semantically equivalent when launched as documented; path as printed is not the file’s literal flag value. — evidence: `serving/serve_vllm.sh` L9–17 vs `docs/01-serving.html` L127–131.

*(Port 8801, model name, max-model-len 4096, system-folding idea, strict Mistral template behavior vs external facts — consistent enough; not listed.)*

---

## `docs/02-intent.html`

- **[MAJOR] 02-intent.html — ablation accuracy/latency attributed to `max_tokens 16`, but the measured run used 8** — claim: tile “Output budget · 1 word · max_tokens 16”; latency table “Intent classification · 0.039 s · **16 tokens** (uses 1–8)”; body “sixteen tokens of output budget.” — source: production classifier in `langgraph-bot/bot/graph.py` uses `max_tokens=16`, but `eval_intent_prompting.py` measures **both** zero-shot and few-shot with `chat(..., 8)` (L123). Reported accuracies (26/30, 28/30), confusion, raw miss strings, and **0.039 s** all come from that **max_tokens=8** run (`reports/intent_eval.json`). The page never discloses the eval/production cap mismatch and places “16” next to the measured latency. — evidence: `eval_intent_prompting.py` L123; `langgraph-bot/bot/graph.py` L96; `reports/intent_eval.json` L136–138, L10–147.

- **[MINOR] 02-intent.html — “uses 1–8” / medical answer “uses ~30–60” tokens** — claim: table output budgets with implied actual usage ranges. — source: `reports/intent_eval.json` records **no** completion-token counts—only latencies and label correctness. “1–8” and “~30–60” are unsourced. — evidence: `reports/intent_eval.json` schema (no usage fields); table at `docs/02-intent.html` L157–160.

- **[NITPICK] 02-intent.html — zero-shot raw miss whitespace** — claim: model said ``GENERAL — no, your``. — source: `raw` is `"GENERAL  \u2014 no, your"` (**two** spaces before the em dash). Display collapses to one space. — evidence: `reports/intent_eval.json` L63.

*(Overall/per-class fractions, both few-shot miss quotes including `no I am a chatbot.`, fail-open-to-MEDICAL interpretation, 0.039/0.222 s, six examples, chart values/aria-labels/tables — match `reports/intent_eval.json` / `prompts.py`.)*

---

## `docs/03-langgraph.html`

- **[MAJOR] 03-langgraph.html — streaming filter code quote drops `human_handoff`** — claim:
  ```text
  if metadata["langgraph_node"] not in {"medical_answer", "general_answer"}:
      continue
  ```
  — source: `langgraph-bot/chat.py` filters with
  `_ANSWER_NODES = frozenset({"medical_answer", "general_answer", "human_handoff"})`
  and `if node not in _ANSWER_NODES`. The quoted set is incomplete relative to the real CLI. — evidence: `langgraph-bot/chat.py` L26–27, L87–88; `docs/03-langgraph.html` L161–163.

- **[MAJOR] 03-langgraph.html — “~200 lines” attributed to graph + prompts + llm** — claim: lede “walks the ~200 lines that implement it”; sources list `graph.py`, `prompts.py`, `llm.py` as “the **~200-line** implementation.” — source line counts: `graph.py` 198, `prompts.py` 91, `llm.py` 49 → **338** for those three; with `chat.py` (142) much larger. “~200” only fits **`graph.py` alone**, not the cited trio. Same undercount repeats on Ch. 4/5. — evidence: line counts under `langgraph-bot/`; `docs/03-langgraph.html` L30, L187–189.

- **[MAJOR] 03-langgraph.html — memory smoke case overstated** — claim: case 4 “non-empty reply **drawn from checkpointed history**.” — source: `smoke_test.py` case 4 only asserts `bool(reply.strip())` on the same `thread_id`; it does **not** assert that the reply content uses prior turns. “Drawn from history” is stronger than the test. — evidence: `langgraph-bot/smoke_test.py` L177–189; table row at `docs/03-langgraph.html` L175.

- **[MINOR] 03-langgraph.html — “All four passed on first run after the build”** — claim: first-run 4/4 after build. — source: no run log or timestamped artifact in-repo; only that the script *can* exit 0. External fact confirms 4/4 passed, not “first run.” — evidence: absence of pass log; `docs/03-langgraph.html` L167–168.

*(Node names, conditional-edge map, interrupt payload keys, resume operator text in smoke, 4 nodes, CVE-2026-28277 ≤1.0.9 / fixed 1.0.10, requirements `langgraph>=1.2` consistent with “1.2.9” narrative — OK.)*

---

## `docs/04-dify.html`

- **[CRITICAL] 04-dify.html — medical smoke answer presented as verbatim is wrong** — claim: answer *“yes — Statins reduce the risk… [Based on published research. Consult healthcare provider.]”* (em dash after “yes”). — external live answer (verbatim): *“yes Statins reduce the risk of heart attack in adults with high cholesterol. [Based on published research. Consult healthcare provider.]”* — **no em dash** after “yes”; spacing is `yes Statins`. Table header says “verbatim excerpts.” — evidence: task external live Dify smoke answers; `docs/04-dify.html` L176–179.

- **[MAJOR] 04-dify.html — “every model-bearing node” `max_tokens: 256`** — claim: code block for `medical-service-bot.yml` — every model-bearing node uses `completion_params: { temperature: 0, max_tokens: 256 }`. — source: **General Chat LLM** has `max_tokens: 128` (classifier and medical are 256). — evidence: `dify-bot/medical-service-bot.yml` L177, L219, L291; `docs/04-dify.html` L123–128.

- **[MAJOR] 04-dify.html — “40-word” class descriptions** — claim: “first DSL used **40-word** class descriptions as the names”; table “40-word description as name (original)” → 100 tokens. — source: the measured `long_name` in `eval_intent_prompting.py` (the string whose JSON is counted as 100 tokens) is **27 words**, not 40. The script comment also says “40-word,” but the **actual measured string** is 27 words—pages restate the false count as fact. — evidence: `eval_intent_prompting.py` L177–181, L164–165; word count of that `long_name`; `docs/04-dify.html` L140–141, L159.

- **[MAJOR] 04-dify.html — classifier HTTP 400 error string not in primary sources** — claim: `HTTP 400 — "got invalid json object… Expecting ',' delimiter"`. — source: not present in `reports/`, `dify-bot/NOTES.md`, `dify-bot/README.md`, or smoke tests. In-repo evidence for the bug is **token counts 100 vs cap 64** (`dify_classifier_json_tokens`), not this error text. — evidence: grep of repo; `reports/intent_eval.json` L140–146; quote at `docs/04-dify.html` L131–132.

- **[MAJOR] 04-dify.html — truncation mechanism stated beyond 100>64** — claim: “100 > 64: generation stops mid-object, the JSON never closes, the node throws”; tip “JSON truncated mid-object → HTTP 400”; “the short greeting had squeaked under the cap.” — source: measurement proves long-name JSON needs **100** tokens vs original cap **64**. There is **no** logged `finish_reason`, truncated completion, or per-intent JSON size for the greeting in-repo. Mid-object stop and “greeting squeaked under” are causal narrative beyond the artifact. — evidence: `reports/intent_eval.json` L140–146; `eval_intent_prompting.py` L160–196 (single payload shape, statin keywords only); `docs/04-dify.html` L152–154, L214.

- **[MAJOR] 04-dify.html — handoff “byte-identical … proving no LLM ran”** — claim: handoff answer is “byte-identical to the DSL text, proving no LLM ran.” — source: (1) DSL structure is the real proof (class 3 → Answer node, no LLM); (2) `smoke_test.py` compares **whitespace-normalized** strings and explicitly allows non-exact text with a WARN if the handoff phrase is present. It does not assert byte identity. — evidence: `dify-bot/smoke_test.py` L44–45, L132–165; `dify-bot/medical-service-bot.yml` L122–133, L348–352; `docs/04-dify.html` L180.

- **[MAJOR] 04-dify.html — Dify CE version** — claim: NOTES/provenance against **Dify 1.16.0**; README pin `1.16.0`. — external fact: the CE version actually used was docker tag **`1.16.0-rc1`**. Pages never mention the rc1 tag. — evidence: task external facts; `dify-bot/README.md` L5, L34; `dify-bot/NOTES.md` L7–9; `docs/04-dify.html` L197–198.

*(7 nodes / 6 edges, DSL `version: "0.7.0"`, provider `langgenius/openai_api_compatible/openai_api_compatible`, token chart 100/47 and caps 64/256, general-answer substring, 3/3 smoke — match sources/external where applicable.)*

---

## `docs/05-patterns.html`

- **[MAJOR] 05-patterns.html — “~200 vs 0” Python lines** — claim: tile “Python for the bot · ~200 vs 0.” — source: same as Ch. 3—`bot/graph.py` alone is 198; full bot package (`graph`+`prompts`+`llm`+`__init__`) is **346**; plus `chat.py` 142. “~200” is only defensible for `graph.py` alone, but the series repeatedly pairs it with the multi-file implementation (Ch. 3/4). — evidence: line counts; `docs/05-patterns.html` L50–52; `docs/04-dify.html` L67.

- **[MINOR] 05-patterns.html — failure museum #2 root cause stronger than evidence** — claim: root cause of zero-shot medical misses is “**no examples anchoring the category boundary**.” — source: ablation shows examples are the only changed variable and MEDICAL accuracy rises 6/10→9/10, but does **not** isolate “category boundary” vs format anchoring vs other prompt effects. Ch. 2 is more careful (“anchor the output format”); Ch. 5 states a single mechanism as root cause. — evidence: `eval_intent_prompting.py` L4–8, L38–39; `reports/intent_eval.json` zero_shot/few_shot; `docs/05-patterns.html` L85 vs `docs/02-intent.html` L127–129.

- **[MINOR] 05-patterns.html — failure museum #5 restates mid-object truncation as fact** — claim: root cause “100 tokens of echo-JSON under a 64-token cap” is fine; the Ch. 4 mechanism overclaim is inherited as settled fact. — evidence: same as Ch. 4 token section; `docs/05-patterns.html` L88.

*(5 exhibits count, 7 verified behaviors = 4+3, −72% compression vs external, pattern comparison qualitative claims — OK or not disproven.)*

---

## Cross-page / nav

- **[MINOR] Cross-page latency display** — Overview **0.04 s** vs Chapter 2 **0.039 s** (and stacked-bar label “0.04 s” with tip “0.039 s”). Same underlying number, inconsistent presentation for a “measured, not claimed” series. — evidence: `docs/index.html` L43; `docs/02-intent.html` L47–48, L204.

- **[MAJOR] Cross-page “~200 lines”** — Ch. 3, Ch. 4 table, and Ch. 5 tile all use ~200 for the LangGraph bot; only `graph.py`≈198 supports it; cited multi-file totals do not. — evidence: above.

- **Nav/pager:** all six pages share the same six-item nav (`index`, `01`–`05`); previous/next pagers form a correct chain Overview → 1 → 2 → 3 → 4 → 5 → Overview. No broken internal chapter links found.

---

## VERDICT

| Severity | Count |
|---|---|
| CRITICAL | 1 |
| MAJOR | 14 |
| MINOR | 7 |
| NITPICK | 4 |

### Top items to fix (priority)

1. **CRITICAL — Ch. 4 medical “verbatim” answer:** replace `yes — Statins` with the live string `yes Statins …` (no em dash).
2. **Ch. 4 code sample:** stop claiming every model node uses `max_tokens: 256`; General Chat LLM is **128**.
3. **Ch. 4 “40-word”:** measured long class name is **27 words** (fix label or re-measure with a true 40-word string).
4. **Ch. 1 size tile:** `3.9 GiB` → **3.79 GB** (or honest rounding with correct unit).
5. **Ch. 2 measurement honesty:** state eval classifier used **`max_tokens=8`** while the bot uses **16**; don’t put “16” on the measured latency row without that caveat.
6. **Ch. 3 streaming quote:** include `human_handoff` in the allowed node set (match `chat.py`).
7. **“~200 lines”:** either mean **`graph.py` only** (~198) or recount (~338 for graph+prompts+llm).
8. **Ch. 4 bug narrative:** keep **100 > 64** as measured; demote exact HTTP error text, “mid-object,” and “greeting squeaked under” unless those artifacts are added to the repo.
9. **Handoff “byte-identical”:** align language with whitespace-normalized smoke asserts (or strengthen the test).
10. **Dify version:** document **1.16.0-rc1** docker tag if that is what was run; don’t only say 1.16.0.
11. **Memory case 4 / unsupported live quotes:** don’t claim content-level memory proof or in-character answers without recorded outputs.

**Stop.** Review only; no other files modified.
