import asyncio
import json
import os
import time
from collections import Counter

import aiohttp


class AuditClient:
    def __init__(self, concurrency=4):
        self.concurrency = concurrency
        self.semaphores = {}
        self.failures = Counter()
        self.disabled = set()

    async def __aenter__(self):
        self.session = aiohttp.ClientSession(connector=aiohttp.TCPConnector(limit=20))
        return self

    async def __aexit__(self, *args):
        await self.session.close()

    async def chat(self, model, prompt, max_tokens):
        candidates = [model]
        if model == "gemini-3.8-flash":
            candidates += ["gemini-3.5-flash", "gemma-4-31b-it"]
        attempts = []
        for candidate in candidates:
            result = await self._chat(candidate, prompt, max_tokens)
            attempts.append({"model": candidate, "error": result.get("error")})
            if result.get("text") or result.get("error") not in ("HTTP_429", "provider_circuit_open"):
                break
        result["source_model"] = model
        result["family_fallback_attempts"] = attempts
        return result

    async def _chat(self, model, prompt, max_tokens):
        semaphore = self.semaphores.setdefault(model, asyncio.Semaphore(self.concurrency))
        async with semaphore:
            if model in self.disabled:
                return {"text": "", "error": "provider_circuit_open", "model_requested": model}
            google = model.startswith(("gemini-", "gemma-"))
            endpoint = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions" if google else os.environ["AZURE_AI_ENDPOINT"]
            headers = {"Authorization": "Bearer " + os.environ["GEMINI_API_KEY"]} if google else {"api-key": os.environ["AZURE_AI_KEY"]}
            payload = {"model": model, "messages": [{"role": "system", "content": "You are an expert problem solver. Think carefully, reason step by step, and be precise."}, {"role": "user", "content": prompt}], "max_tokens" if google else "max_completion_tokens": max_tokens, "temperature": 1.0}
            started = time.monotonic()
            error = "no_attempt"
            for attempt in range(3):
                try:
                    async with self.session.post(endpoint, headers=headers, json=payload, timeout=aiohttp.ClientTimeout(total=240)) as response:
                        status = response.status
                        if status == 200:
                            data = await response.json()
                            message = (data.get("choices") or [{}])[0].get("message") or {}
                            result = {"text": message.get("content") or "", "model_requested": model, "model_returned": data.get("model"), "usage": data.get("usage"), "latency": round(time.monotonic() - started, 2), "http_status": status, "attempts": attempt + 1}
                            self.failures[model] = 0
                            return result
                        error = f"HTTP_{status}"
                        if status in (400, 401, 403, 404, 429):
                            break
                except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
                    error = type(exc).__name__
                if attempt < 2:
                    await asyncio.sleep(2 ** attempt)
            self.failures[model] += 1
            if self.failures[model] >= 3:
                self.disabled.add(model)
                print(json.dumps({"provider_disabled": model, "reason": error}), flush=True)
            return {"text": "", "model_requested": model, "error": error, "latency": round(time.monotonic() - started, 2)}
