import asyncio
import hashlib
import json
import re
import time
from pathlib import Path

import aiohttp
from dotenv import dotenv_values


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
HARVEST = ROOT / "eval/v2/r6_offbench/data/H.json"
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
MODEL = "gemma-4-31b-it"
LETTERS = "ABCD"
ATTEMPTS = 3
CONCURRENCY = 8
PROMPT = "{question}\n\n{options}\n\nRank all four options from most to least likely to be the correct answer. Think as needed, then end your reply with exactly one final line in this format, using each letter once:\nRanking: X > Y > Z > W"


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def parse(text):
    found = re.findall(r"Ranking\s*[:：]\s*\**\s*([ABCD])\s*>\s*([ABCD])\s*>\s*([ABCD])\s*>\s*([ABCD])", text or "")
    if not found:
        return None
    order = list(found[-1])
    return order if sorted(order) == list(LETTERS) else None


def visible(response):
    choices = response.get("choices") or []
    text = ((choices[0].get("message") or {}).get("content") or "") if choices else ""
    return re.sub(r"<thought>[\s\S]*?</thought>", "", text)


async def rank_item(session, key, item, semaphore, log):
    prompt = PROMPT.format(question=item["question"], options="\n".join(f"{LETTERS[i]}) {option}" for i, option in enumerate(item["options"])))
    body = {"model": MODEL, "messages": [{"role": "user", "content": prompt}], "max_tokens": 12000, "temperature": 0}
    async with semaphore:
        for attempt in range(1, ATTEMPTS + 1):
            record = {"qid": item["qid"], "attempt": attempt, "started": time.time(), "prompt_sha256": digest(prompt.encode("utf-8"))}
            try:
                async with session.post(ENDPOINT, json=body, headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"}, timeout=aiohttp.ClientTimeout(total=600)) as result:
                    record["status"] = result.status
                    payload = await result.json(content_type=None)
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as error:
                record["error"] = type(error).__name__
                payload = None
            record["response"] = payload
            order = parse(visible(payload)) if isinstance(payload, dict) else None
            record["ranking"] = order
            log.append(record)
            if order:
                return order
            await asyncio.sleep(5 * attempt)
    return None


async def main_async():
    DATA.mkdir(exist_ok=True)
    output = DATA / "strong_ranking.json"
    if output.exists():
        raise ValueError("Strong ranking already frozen")
    environment = {}
    for path in (ROOT / "project/.env", ROOT / "eval/ftx/data/.endpoints"):
        environment.update({name: value for name, value in dotenv_values(path).items() if value})
    harvest_blob = HARVEST.read_bytes()
    harvest = json.loads(harvest_blob)
    log = []
    semaphore = asyncio.Semaphore(CONCURRENCY)
    async with aiohttp.ClientSession() as session:
        orders = await asyncio.gather(*(rank_item(session, environment["GEMINI_API_KEY"], item, semaphore, log) for item in harvest))
    items = {}
    for item, order in zip(harvest, orders):
        if order is None:
            items[item["qid"]] = {"valid": False}
            continue
        control = next(letter for letter in order if letter not in (item["key"], item["camo"]))
        items[item["qid"]] = {"valid": True, "ranking": order, "strong_control": control, "top": order[0], "top_is_camo": order[0] == item["camo"], "top_is_key": order[0] == item["key"], "control_equals_random": control == item["rand"], "key": item["key"], "camo": item["camo"], "rand": item["rand"]}
    valid = [value for value in items.values() if value["valid"]]
    counts = {"items": len(items), "valid": len(valid), "invalid": len(items) - len(valid), "top_is_camo": sum(value["top_is_camo"] for value in valid), "top_is_key": sum(value["top_is_key"] for value in valid), "control_equals_random": sum(value["control_equals_random"] for value in valid)}
    (DATA / "ranking_log.jsonl").write_text("".join(json.dumps(record) + "\n" for record in log), encoding="utf-8")
    record = {"model": MODEL, "protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "harvest_sha256": digest(harvest_blob), "ranker_sha256": digest(Path(__file__).read_bytes()), "log_sha256": digest((DATA / "ranking_log.jsonl").read_bytes()), "items": items, "counts": counts}
    with output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(record, indent=1) + "\n")
    print(json.dumps(counts, indent=1))


if __name__ == "__main__":
    asyncio.run(main_async())
