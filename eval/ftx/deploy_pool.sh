#!/usr/bin/env bash
dep() {
  for sku in GlobalStandard DataZoneStandard DeveloperTier Standard; do
    if az cognitiveservices account deployment create -n compass-hacks -g compass-hacks-rg \
      --deployment-name "$1" --model-name "$2" --model-version "$3" --model-format "$4" \
      --sku-name "$sku" --sku-capacity 500 \
      --query "{d:name,s:properties.provisioningState}" -o tsv 2>/tmp/dep_err.txt; then
      echo "OK $1 ($sku)"
      return 0
    fi
  done
  echo "FAILED $1: $(tail -c 300 /tmp/dep_err.txt)"
}
dep qwen3-32b qwen3-32b 1 Alibaba
dep phi-4-reasoning Phi-4-reasoning 1 Microsoft
dep gpt-oss-120b gpt-oss-120b 1 OpenAI-OSS
dep llama-4-maverick Llama-4-Maverick-17B-128E-Instruct-FP8 1 Meta
dep mai-thinking-1 MAI-Thinking-1 2026-06-01 Microsoft
