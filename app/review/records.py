import hashlib
import hmac
import json
import math
import threading

IO_LOCK = threading.RLock()


def authorized(presented_key, expected_digest):
    return bool(presented_key) and hmac.compare_digest(hashlib.sha256(presented_key.encode()).hexdigest(), expected_digest)


def item_hash(item):
    return hashlib.sha256(json.dumps(item, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def source_hash(item):
    # Adjudicating a proposed key must not erase the original independent source labels.
    source = {k: v for k, v in item.items() if k not in {"gold", "resolved_gold", "label_status"}}
    return item_hash(source)


def same_source(record, item):
    if record.get("source_sha256"):
        return record["source_sha256"] == source_hash(item)
    return record.get("item_sha256") == item_hash(item)


def blind_sample(items, item):
    if item["component"] not in {"extraction", "agent"}:
        return False
    group = [x for x in items if x["language"] == item["language"] and x["component"] == item["component"]]
    selected = sorted(group, key=lambda x: hashlib.sha256(x["id"].encode()).hexdigest())[:math.ceil(len(group)/4)]
    return item["id"] in {x["id"] for x in selected}


def read_records(path):
    with IO_LOCK:
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.exists() else []


def append_record(path, record):
    with IO_LOCK, path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(record, ensure_ascii=False)+"\n")


def save_correction(path, original, changed):
    with IO_LOCK:
        items = read_records(path)
        current = next(x for x in items if x["id"] == original["id"])
        if item_hash(current) != item_hash(original):
            raise ValueError("Another reviewer changed this item. Reload and review the latest version.")
        items[items.index(current)] = changed
        temporary = path.with_suffix(".jsonl.tmp")
        temporary.write_text("".join(json.dumps(x, ensure_ascii=False)+"\n" for x in items), encoding="utf-8", newline="\n")
        temporary.replace(path)


def record_acceptance(data_path, original, record, review_path):
    with IO_LOCK:
        current = next(x for x in read_records(data_path) if x["id"] == original["id"])
        if item_hash(current) != item_hash(original):
            raise ValueError("This item changed since you opened it. Reload before accepting.")
        append_record(review_path, record)


def record_blind(path, record, paired_path):
    with IO_LOCK:
        append_record(path, record)
        existing = read_records(paired_path)
        keys = {(r["item_id"], r.get("source_sha256", r.get("item_sha256"))) for r in existing}
        for pair in pair_labels(read_records(path)):
            if (pair["item_id"], pair.get("source_sha256", pair["item_sha256"])) not in keys:
                append_record(paired_path, pair)


def resolve_pair(path, identifier, source_digest, note, reviewer, when):
    if not note.strip() or not reviewer:
        raise ValueError("Record who resolved the disagreement and the substantive reason")
    with IO_LOCK:
        rows = read_records(path)
        row = next(r for r in rows if r["item_id"] == identifier and r.get("source_sha256", r["item_sha256"]) == source_digest)
        row.update(resolution=note.strip(), resolved_by=reviewer, resolved_at=when)
        temporary = path.with_suffix(".jsonl.tmp")
        temporary.write_text("".join(json.dumps(r, ensure_ascii=False)+"\n" for r in rows), encoding="utf-8", newline="\n")
        temporary.replace(path)


def pair_labels(records):
    """Only pair labels actually recorded by distinct humans for the same item version."""
    grouped = {}
    for row in records:
        grouped.setdefault((row["item_id"], row.get("source_sha256", row["item_sha256"])), []).append(row)
    result = []
    for (identifier, digest), rows in grouped.items():
        students = [r for r in rows if r["role"] == "student"]
        readers = [r for r in rows if r["role"] == "independent_reader"]
        if not students or not readers:
            continue
        student, reader = students[0], readers[0]
        if not student["reviewer"] or not reader["reviewer"] or student["reviewer"] == reader["reviewer"]:
            continue
        result.append({"item_id": identifier, "item_sha256": student["item_sha256"], "language": student["language"],
                       **({"source_sha256": digest} if student.get("source_sha256") else {}),
                       "split": student.get("split", "test"),
                       "component": student["component"], "student": student["reviewer"], "reader": reader["reviewer"],
                       "student_labels": student["labels"], "reader_labels": reader["labels"], "resolution": None})
    return result
