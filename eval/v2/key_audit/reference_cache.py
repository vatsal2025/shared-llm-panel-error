import gzip
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path
from urllib.parse import quote

from common import E, KD, norm


class ReferenceCache:
    def __init__(self):
        self.pages = {}
        self.source = E / "v2/r6_defense/data/wiki_cache.jsonl"
        if self.source.exists():
            for line in self.source.open(encoding="utf-8"):
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get("t") == "p" and isinstance(row.get("v"), str) and len(row["v"]) > 200:
                    self.pages[row["k"]] = row["v"]
        self.lower = {norm(title): title for title in self.pages}
        self.words = {title: Counter(re.findall(r"[a-z0-9]+", norm(title))) for title in self.pages}
        self.frequency = Counter(word for words in self.words.values() for word in words)

    def select(self, row, titles, limit=5):
        query = Counter(re.findall(r"[a-z0-9]+", norm(row["question"] + " " + " ".join(row["options"]))))
        stop = set("the a an of to in and or is are was were which what who for on with by as at from that this be it its not following best most does do did can could would should has have had been than there their they them he she his her you your i if so all any each both more other some only also may might must will shall one two true false statement statements".split())
        count = max(1, len(self.pages))
        scores = []
        for title, words in self.words.items():
            score = sum(math.log(1 + count / self.frequency[word]) for word in words if word in query and word not in stop)
            if score > 0:
                scores.append((score / math.sqrt(len(words)), title))
        scores.sort(key=lambda entry: (-entry[0], entry[1]))
        selected = [self.lower[norm(title)] for title in titles if isinstance(title, str) and norm(title) in self.lower]
        selected += [title for _, title in scores[:limit]]
        return list(dict.fromkeys(selected))

    def copy_page(self, title):
        text = self.pages[title]
        url = "https://en.wikipedia.org/wiki/" + quote(title.replace(" ", "_"))
        path = KD / "pages" / (hashlib.sha1(url.encode()).hexdigest() + ".txt.gz")
        if not path.exists() or not gzip.open(path, "rt", encoding="utf-8").read():
            with gzip.open(path, "wt", encoding="utf-8") as stream:
                stream.write(text)
            record = {"url": url, "title": title, "text_sha256": hashlib.sha256(text.encode()).hexdigest(), "retrieval": "cached_wikipedia_revisions", "upstream_cache": str(self.source.relative_to(E.parent)), "selection": "question_and_all_options_without_answer_labels"}
            with (KD / "page_provenance.jsonl").open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        return url, text
