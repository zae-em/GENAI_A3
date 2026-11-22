import numpy as np


def rate(values):
    return float(np.mean(values)) if len(values) else None

def detection(gold, predicted):
    tp = sum(bool(g) and bool(p) for g, p in zip(gold, predicted, strict=True))
    fp = sum(not bool(g) and bool(p) for g, p in zip(gold, predicted, strict=True))
    fn = sum(bool(g) and not bool(p) for g, p in zip(gold, predicted, strict=True))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {"precision": precision, "recall": recall,
            "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
            "tp": tp, "fp": fp, "fn": fn}

def latency(values):
    if not values:
        return {"requests": 0, "median_ms": None, "p95_ms": None}
    return {"requests": len(values), "median_ms": float(np.median(values)),
            "p95_ms": float(np.percentile(values, 95, method="linear"))}

def agreement(gold, other):
    if not gold or len(gold) != len(other):
        return {"n": len(gold), "agreement": None, "kappa": None}
    labels = set(gold) | set(other)
    observed = sum(a == b for a, b in zip(gold, other, strict=True)) / len(gold)
    chance = sum((gold.count(x) / len(gold)) * (other.count(x) / len(other)) for x in labels)
    return {"n": len(gold), "agreement": observed,
            "kappa": (observed-chance)/(1-chance) if chance < 1 else None}
