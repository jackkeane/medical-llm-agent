#!/usr/bin/env bash
# Serve the compressed medical model for the chatbots in this repo.
#
# Same model + flags as medical-llm-pdq/serve_vllm.sh, plus a custom chat
# template: the fine-tune's own template rejects the system role, which
# LangGraph and Dify both rely on. Ours folds system messages into the
# first [INST] block instead.
set -euo pipefail
cd "$(dirname "$0")"

MODEL_DIR="${MODEL_DIR:-$HOME/clawd/medical-llm-pdq/artifacts/awq-w4a16-stage3}"

exec vllm serve "$MODEL_DIR" \
  --served-model-name medical-7b-compressed \
  --port "${PORT:-8801}" \
  --max-model-len 4096 \
  --chat-template "$(pwd)/chat_template_system.jinja"
