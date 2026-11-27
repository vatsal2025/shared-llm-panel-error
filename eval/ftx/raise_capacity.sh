#!/usr/bin/env bash
up() {
  az cognitiveservices account deployment create -n compass-hacks -g compass-hacks-rg \
    --deployment-name "$1" --model-name "$2" --model-version "$3" --model-format "$4" \
    --sku-name GlobalStandard --sku-capacity "$5" \
    --query "{d:name,cap:sku.capacity,s:properties.provisioningState}" -o tsv || echo "FAILED $1 at $5"
}
up mai-thinking-1 MAI-Thinking-1 2026-06-01 Microsoft 5000 || up mai-thinking-1 MAI-Thinking-1 2026-06-01 Microsoft 2000
up phi-4-reasoning Phi-4-reasoning 1 Microsoft 5000 || up phi-4-reasoning Phi-4-reasoning 1 Microsoft 2000
up kimi-k2-6 Kimi-K2.6 2026-04-20 MoonshotAI 5000
