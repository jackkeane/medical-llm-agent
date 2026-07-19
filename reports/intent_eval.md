# Intent classification: zero-shot vs few-shot

Model `medical-7b-compressed` via `http://localhost:8801/v1`, greedy decoding, 30 labeled
messages (10 per class). Identical label definitions, rules, and parsing in
both conditions; the few-shot prompt adds the 6 examples from
`langgraph-bot/bot/prompts.py`.

| Condition | Overall | MEDICAL | GENERAL | HANDOFF |
|---|---|---|---|---|
| zero_shot | 26/30 | 6/10 | 10/10 | 10/10 |
| few_shot | 28/30 | 9/10 | 10/10 | 9/10 |

## Misclassifications (few-shot)

- MEDICAL→GENERAL: "What are the side effects of amoxicillin?" (raw: 'GENERAL')
- HANDOFF→MEDICAL: "Could you put a real employee on this chat?" (raw: 'no I am a chatbot.')

## Turn latency (mean)

- classifier call: 0.039 s
- medical answer call: 0.222 s

## Dify classifier JSON token cost

- long class name: 100 tokens (cap was 64)
- short class name: 47 tokens (cap now 256)
