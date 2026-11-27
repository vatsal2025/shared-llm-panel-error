#!/usr/bin/env bash
for name in grok-4-b grok-4-c; do
  az cognitiveservices account deployment create -n compass-hacks -g compass-hacks-rg \
    --deployment-name "$name" --model-name grok-4 --model-version 1 --model-format xAI \
    --sku-name GlobalStandard --sku-capacity 5000 \
    --query "{d:name,s:properties.provisioningState}" -o tsv || echo "FAILED $name"
done
for name in mai-thinking-1-b phi-4-reasoning-b; do
  base=${name%-b}
  case $base in
    mai-thinking-1) m=MAI-Thinking-1; v=2026-06-01 ;;
    phi-4-reasoning) m=Phi-4-reasoning; v=1 ;;
  esac
  az cognitiveservices account deployment create -n compass-hacks -g compass-hacks-rg \
    --deployment-name "$name" --model-name "$m" --model-version "$v" --model-format Microsoft \
    --sku-name GlobalStandard --sku-capacity 500 \
    --query "{d:name,s:properties.provisioningState}" -o tsv || echo "FAILED $name"
done
