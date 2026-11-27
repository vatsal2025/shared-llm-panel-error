import asyncio
import json
import os
from pathlib import Path

import aiohttp
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[3]


async def main():
    config = {**dotenv_values(ROOT / "project/.env"), **dotenv_values(ROOT / "eval/ftx/data/.endpoints")}
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as session:
        for name, endpoint, key in (("main", config["AZURE_AI_ENDPOINT"], config["AZURE_AI_KEY"]), ("W3", config["FTX_EP_W3"], config["FTX_KEY_W3"])):
            body = {"model": "kimi-k2-6", "messages": [{"role": "user", "content": "Reply OK."}], "max_completion_tokens": 20}
            try:
                async with session.post(endpoint, headers={"api-key": key}, json=body) as response:
                    data = await response.json()
                    print(json.dumps({"route": name, "status": response.status, "has_choices": bool(data.get("choices")), "error_code": data.get("error", {}).get("code")}), flush=True)
            except Exception as error:
                print(json.dumps({"route": name, "error": type(error).__name__, "detail": str(error)[:300]}), flush=True)


asyncio.run(main())
