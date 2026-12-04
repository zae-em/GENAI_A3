"""Deterministic work allocation and progress; assignments never grant acceptance."""
import json
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlencode

from app.review.records import blind_sample, item_hash, read_records, same_source

MEMBERS = {"23i-0684": "Muhammad Zaeem", "23i-0756": "Muhammad Abdullah Masood", "23i-0526": "Muhammad Musa Khan"}
SCOPES = {
    "permanent": "Always / permanent", "until_revoked": "Until the user cancels it",
    "today": "Today only", "tomorrow": "Tomorrow only", "date": "One stated date / until a stated date",
    "date_range": "A stated date range", "relative_days": "For a number of days",
    "weekday": "A named weekday", "conditional": "Only when a condition holds",
}
TOOLS = {"set_reminder": "Set a reminder", "add_task": "Add a task",
         "draft_email": "Prepare an email draft", "reply": "Reply / ask for missing information"}


def load_items(root):
    return [(path, item) for split in ("dev", "test")
            for path in sorted((Path(root) / "data" / split).glob("*.jsonl")) for item in read_records(path)]


def allocate(items, existing=None):
    """Keep translations together and distribute each component across the members."""
    assignments = dict(existing or {})
    groups = defaultdict(list)
    for _path, item in items:
        groups[item["id"].rsplit("-", 1)[0]].append(item)
    weights = {member: 0 for member in MEMBERS}
    component_counts = {member: defaultdict(int) for member in MEMBERS}
    for _path, item in items:
        owner = assignments.get(item["id"])
        if owner in weights:
            weights[owner] += len(item.get("review_units", [item["id"]]))
            component_counts[owner][item["component"]] += 1
    pending = sorted(groups.values(), key=lambda group: (-sum(len(x.get("review_units", [x["id"]])) for x in group), group[0]["id"]))
    for group in pending:
        owners = {assignments[item["id"]] for item in group if item["id"] in assignments}
        if len(owners) > 1 or any(owner not in MEMBERS for owner in owners):
            raise ValueError("Existing aligned assignments conflict; do not silently reassign human work")
        component = group[0]["component"]
        owner = next(iter(owners)) if owners else min(MEMBERS, key=lambda member: (component_counts[member][component], weights[member]))
        for item in group:
            if item["id"] not in assignments:
                assignments[item["id"]] = owner
                weights[owner] += len(item.get("review_units", [item["id"]]))
                component_counts[owner][item["component"]] += 1
    return assignments, weights


def member_links(hostname, access_key):
    return {member: hostname + "/?" + urlencode({"review": "team", "member": member, "key": access_key}) for member in MEMBERS}


def save_private_member_links(root, sharing):
    root = Path(root)
    sharing = sharing | {"member_links": member_links(sharing["hostname"], sharing["access_key"])}
    path = root / "private/review_links.json"
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(sharing, indent=2)+"\n", encoding="utf-8")
    temporary.replace(path)
    (root / "private/Member_Review_Links.txt").write_text(
        "Anchor private member review links - planned work, not completed reviews\n\n"+
        "\n\n".join(f"{MEMBERS[member]} ({member})\n{url}" for member, url in sharing["member_links"].items())+
        "\n\nKeep the hosting laptop awake and online. Confirm your own identity.\n"
        "Choose dropdown answers after reading, tick checked units, save, and repeat.\n"
        "This round uses the three students only. Old anonymous reader entries are not current-round checks.\n", encoding="utf-8")
    return sharing


def accepted_by(item, records, role, reviewer):
    units = set(item.get("review_units", [item["id"]]))
    for row in records:
        if not (row.get("item_id") == item["id"] and row.get("item_sha256") == item_hash(item)
                and row.get("role") == role and row.get("reviewer") == reviewer and row.get("accepted")
                and units.issubset(set(row.get("checked_units", [])))):
            continue
        checks = row.get("language_checks", {})
        if role == "independent_reader" and (not all(checks.get(key) for key in
                ("meaning_equivalent", "negation_correct", "time_limit_correct", "value_correct"))
                or checks.get("natural_wording") not in (1, 2, 3)):
            continue
        return True
    return False


def owns_blind(item, records, role, reviewer):
    return any(row.get("item_id") == item["id"] and row.get("role") == role
               and row.get("reviewer") == reviewer and same_source(row, item) for row in records)


def complete(item, group, reviews, blind, role, reviewer):
    return accepted_by(item, reviews, role, reviewer) and (not blind_sample(group, item) or owns_blind(item, blind, role, reviewer))


def has_issue(item, issues, role, reviewer):
    return any(row.get("item_id") == item["id"] and row.get("item_sha256") == item_hash(item)
               and row.get("role") == role and row.get("reviewer") == reviewer for row in issues)


def read_json(path, default):
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default
