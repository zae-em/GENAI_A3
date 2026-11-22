import hashlib
import json

from app.core.config import Settings
from eval.common import check_reviews


def test_web_access_requires_an_allowlisted_user():
    settings = Settings(allowed_web_users="demo")
    assert settings.permits_user("demo")
    assert not settings.permits_user("not-allowed")
    assert not settings.permits_user("tg:123")

def test_unreviewed_or_partial_language_check_cannot_pass_freeze_gate():
    item = {"id": "fixture-ru", "language": "ru", "fictional": True, "review_units": ["rule", "probe"]}
    assert check_reviews([item], [], {"independent_reader": None})
    records = [{"item_id": item["id"], "role": "student", "reviewer": "Student", "accepted": True,
                "item_sha256": hashlib.sha256(json.dumps(item, sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
                "checked_units": ["rule", "probe"]}]
    assert check_reviews([item], records, {"independent_reader": "Reader"})
    records.append({"item_id": item["id"], "role": "independent_reader", "reviewer": "Reader", "accepted": True,
                    "item_sha256": records[0]["item_sha256"],
                    "checked_units": ["rule"], "language_checks": {"meaning_equivalent": True,
                    "negation_correct": True, "time_limit_correct": True, "value_correct": True, "natural_wording": 3}})
    assert check_reviews([item], records, {"independent_reader": "Reader"})
    records[-1]["checked_units"].append("probe")
    assert check_reviews([item], records, {"independent_reader": "Reader"}) == []
