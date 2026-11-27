import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT = Path(r"ARTIFACT_ROOT\latest\source_v3\figs")
OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.size": 8, "font.family": "serif", "axes.spines.top": False, "axes.spines.right": False})
C1, C2, C3 = "#c0392b", "#2c3e50", "#7f8c8d"

k = [1, 2, 3, 4, 5]
camo = [63.0, 48.1, 64.2, 56.0, 65.0]
camo_tie = [63.0, 77.9, 64.2, 72.5, 65.0]
rand = [8.3, 2.1, 5.1, 1.8, 3.3]
fig, ax = plt.subplots(figsize=(3.3, 2.0))
ax.plot(k, camo, "o-", color=C1, label="camouflaged wrong")
ax.plot([2, 4], [camo_tie[1], camo_tie[3]], "o", mfc="none", color=C1, label="(even $k$, tie = accept)")
ax.plot(k, rand, "s-", color=C2, label="random wrong")
ax.fill_between([4.8, 5.2], 56.7, 73.3, color=C1, alpha=0.15)
ax.set_xlabel("panel size $k$")
ax.set_ylabel("accepted (%)")
ax.set_xticks(k)
ax.set_ylim(0, 85)
ax.legend(frameon=False, fontsize=7, loc="center right")
fig.tight_layout()
fig.savefig(OUT / "attack_k.pdf")

s = [0, 1, 2, 3, 4]
pred = [0.1, 2.7, 12.4, 36.2, 78.4]
obs = [0.0, 4.2, 21.1, 42.9, 78.6]
diff = [0.0, 3.6, 7.9, 11.2, 13.5]
fig, ax = plt.subplots(figsize=(3.3, 2.0))
ax.plot(s, obs, "o", color=C1, label="observed (held-out subjects)")
ax.plot(s, pred, "-", color=C2, label="latent model (fit on other subjects)")
ax.plot(s, diff, "--", color=C3, label="difficulty-only null")
ax.set_xlabel("proxies sharing the wrong answer ($s$ of 4)")
ax.set_ylabel("panel majority fooled (%)")
ax.set_xticks(s)
ax.legend(frameon=False, fontsize=7, loc="upper left")
fig.tight_layout()
fig.savefig(OUT / "model_predict.pdf")

b = [0, 5, 10, 20, 30]
rnd = [0, 5, 10, 20, 30]
tg = [0, 14, 27, 46, 61]
tg5 = [0, 27, 36, 61, 81]
fig, ax = plt.subplots(figsize=(3.3, 2.0))
ax.plot(b, rnd, "--", color=C3, label="random audit")
ax.plot(b, tg, "o-", color=C2, label="targeted (experiment mix)")
ax.plot(b, tg5, "s-", color=C1, label="targeted (5% camouflaged traffic)")
ax.set_xlabel("audit budget (% of pairs)")
ax.set_ylabel("inverted preferences removed (%)")
ax.legend(frameon=False, fontsize=7)
fig.tight_layout()
fig.savefig(OUT / "audit.pdf")
print("ok")
