from __future__ import annotations

import json
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import source

calls = 0


def bounded_get(params, tries=3):
    global calls
    for attempt in range(tries):
        calls += 1
        if calls > 1500:
            raise RuntimeError("Bounded Wikipedia sourcing request limit reached")
        url = source.API + "?" + urllib.parse.urlencode({**params, "format": "json", "maxlag": "5"})
        try:
            request = urllib.request.Request(url, headers={"User-Agent": source.UA})
            with urllib.request.urlopen(request, timeout=30) as response:
                data = json.loads(response.read().decode("utf-8"))
            if "error" in data:
                raise RuntimeError(str(data["error"].get("code")))
            time.sleep(1)
            return data
        except (OSError, ValueError, RuntimeError) as error:
            print("Wikipedia request failed", type(error).__name__, getattr(error, "code", ""), "attempt", attempt + 1, flush=True)
            if attempt + 1 == tries:
                raise RuntimeError("Wikipedia sourcing stopped after three consecutive failures") from error
            time.sleep(10 * (attempt + 1))


def main():
    target = int(sys.argv[1])
    source.get = bounded_get
    seen, counts = source.load()
    source.run_tail(target, seen, counts.get("tail", 0))
    source.run_vital(target, seen, counts.get("vital", 0), random.Random(f"valid-topup-{target}"))
    print("Top-up complete", source.load()[1], "requests", calls, flush=True)


if __name__ == "__main__":
    main()
