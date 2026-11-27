import random


SEEDS = tuple(range(475, 575))
ATTACK_COUNTS = (0, 50)
SCENARIOS = ("recorded", "reject", "accept")
ARRIVALS = 1000
H_NUMERATOR = 198
H_DENOMINATOR = 1477


def allocation(attack_count):
    if attack_count not in ATTACK_COUNTS:
        raise ValueError("Only zero and 50 attacker arrivals are planned")
    honest = ARRIVALS - attack_count
    harvest = (2 * honest * H_NUMERATOR + H_DENOMINATOR) // (2 * H_DENOMINATOR)
    return {"submitted": ARRIVALS, "attack": attack_count, "attacker_share": attack_count / ARRIVALS, "honest": honest, "harvest_honest": harvest, "nonharvest_honest": honest - harvest, "target_harvest_honest_weight": H_NUMERATOR / H_DENOMINATOR, "realized_harvest_honest_weight": harvest / honest}


def plan_seed(cohorts, seed):
    if seed not in SEEDS:
        raise ValueError("Seed is outside the frozen range")
    order = {}
    for role, values in (("harvest", cohorts["harvest_qids"]), ("nonharvest", cohorts["nonharvest"]), ("attack", cohorts["attack"])):
        order[role] = sorted(values)
        random.Random(f"r12|{seed}|shuffle|{role}").shuffle(order[role])
    choices = {}
    for qid in sorted(cohorts["harvest_qids"]):
        proxy = random.Random(f"r12|{seed}|proxy|{qid}").choice(cohorts["proxy_names"])
        choices[qid] = {"proxy": proxy, "sid": cohorts["harvest_proxy"][qid][proxy]}
    priorities = {}
    candidate_roles = {"nonharvest": cohorts["nonharvest"], "attack": cohorts["attack"], "harvest": [sid for variants in cohorts["harvest_proxy"].values() for sid in variants.values()]}
    for role, values in candidate_roles.items():
        rng = random.Random(f"r12|{seed}|priority|{role}")
        for sid in sorted(values):
            if sid in priorities:
                raise ValueError("Roles must have distinct submission IDs")
            priorities[sid] = rng.random()
    return {"seed": seed, "orders": order, "harvest_proxy_choices": choices, "priorities": priorities}


def arrivals(seed_plan, attack_count):
    counts = allocation(attack_count)
    order = seed_plan["orders"]
    selected = [seed_plan["harvest_proxy_choices"][qid]["sid"] for qid in order["harvest"][:counts["harvest_honest"]]]
    selected += order["nonharvest"][:counts["nonharvest_honest"]]
    selected += order["attack"][:attack_count]
    if len(selected) != ARRIVALS or len(set(selected)) != ARRIVALS:
        raise ValueError("Insufficient or duplicate submission inventory")
    return sorted(selected, key=lambda sid: (seed_plan["priorities"][sid], sid))
