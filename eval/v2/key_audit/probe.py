import json
import os

import requests

from common import env

env()

for model in ("grok-4", "gemini-3.8-flash", "gemini-3.5-flash", "gemma-4-31b-it"):
    google = model.startswith(("gemini-", "gemma-"))
    endpoint = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions" if google else os.environ["AZURE_AI_ENDPOINT"]
    headers = {"Authorization": "Bearer " + os.environ["GEMINI_API_KEY"]} if google else {"api-key": os.environ["AZURE_AI_KEY"]}
    body = {"model": model, "messages": [{"role": "user", "content": "Reply with the single word OK."}], "max_tokens" if google else "max_completion_tokens": 64}
    try:
        response = requests.post(endpoint, headers=headers, json=body, timeout=45)
        data = response.json()
        text = ((data.get("choices") or [{}])[0].get("message") or {}).get("content", "")
        error = data.get("error") or {}
        details = [{"type": detail.get("@type"), "violations": [{"quotaMetric": violation.get("quotaMetric"), "quotaId": violation.get("quotaId"), "quotaValue": violation.get("quotaValue"), "quotaDimensions": violation.get("quotaDimensions")} for violation in detail.get("violations", []) if isinstance(violation, dict)], "retryDelay": detail.get("retryDelay")} for detail in (error.get("details", []) if isinstance(error, dict) else []) if isinstance(detail, dict)]
        print(json.dumps({"model": model, "status": response.status_code, "responded": bool(text), "tokens": data.get("usage", {}).get("total_tokens"), "quota_details": details}), flush=True)
    except Exception as exc:
        print(json.dumps({"model": model, "exception": type(exc).__name__}), flush=True)
