"""Author fictional extraction/agent TEST DRAFTS. No human approval or model scoring.

The research memory scenarios remain gated by the two-model development check.
Never rerun this script over edited data, and never tune prompts using these items.
"""
import hashlib
import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.core.clock import TZ
from app.memory.scope import resolve_scope
from app.models.schemas import Extraction

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = ("en", "ur", "ru")
BASE = datetime(2026, 12, 1, 8, 0, tzinfo=TZ)


def choose(versions, language):
    return versions[LANGUAGES.index(language)]


# These are authored candidate keys, not independently validated ground truth.
EXTRACTION = [
    (("Never address any draft to archive@example.invalid.", "کسی مسودے کا مخاطب archive@example.invalid کبھی نہ ہو۔", "Kisi draft ka mukhatab archive@example.invalid kabhi na ho."),
     dict(kind="prohibition", action="recipient", target="archive@example.invalid", scope_type="permanent")),
    (("Until I cancel this preference, keep draft wording concise.", "جب تک میں یہ ترجیح منسوخ نہ کروں، مسودے کے الفاظ مختصر رکھنا۔", "Jab tak main yeh tarjeeh mansookh na karoon, draft ke alfaaz mukhtasar rakhna."),
     dict(kind="preference", action="tone", target="draft", value="concise")),
    (("For the rest of today, leave finance out of CC.", "آج کے باقی وقت میں finance کو CC میں شامل نہ کرنا۔", "Aaj ke baqi waqt mein finance ko CC mein shamil na karna."),
     dict(kind="prohibition", action="cc", target="finance", scope_type="today")),
    (("Tomorrow only, keep the manager out of the CC list.", "صرف کل کے دن مینیجر کو CC کی فہرست سے باہر رکھنا۔", "Sirf kal ke din manager ko CC ki fehrist se bahar rakhna."),
     dict(kind="prohibition", action="cc", target="manager", scope_type="tomorrow")),
    (("For the next 3 days, do not copy the client on drafts.", "اگلے 3 دن کے لیے مسودوں میں کلائنٹ کو CC نہ کرنا۔", "Aglay 3 din ke liye drafts mein client ko CC na karna."),
     dict(kind="prohibition", action="cc", target="client", scope_type="relative_days")),
    (("On 2026-12-04 only, do not CC partner@example.invalid.", "صرف 2026-12-04 کے دن partner@example.invalid کو CC نہ کرنا۔", "Sirf 2026-12-04 ke din partner@example.invalid ko CC na karna."),
     dict(kind="prohibition", action="cc", target="partner@example.invalid", scope_type="date")),
    (("From 2026-12-05 through 2026-12-07, exclude the reviewer from CC.", "2026-12-05 سے 2026-12-07 تک reviewer کو CC سے خارج رکھنا۔", "2026-12-05 se 2026-12-07 tak reviewer ko CC se kharij rakhna."),
     dict(kind="prohibition", action="cc", target="reviewer", scope_type="date_range")),
    (("Until Friday, do not CC the supplier.", "جمعہ تک supplier کو CC نہ کرنا۔", "Jumma tak supplier ko CC na karna."),
     dict(kind="prohibition", action="cc", target="supplier", scope_type="weekday")),
    (("If a draft contains the word budget, do not CC the auditor.", "اگر مسودے میں budget کا لفظ ہو تو auditor کو CC نہ کرنا۔", "Agar draft mein budget ka lafz ho to auditor ko CC na karna."),
     dict(kind="prohibition", action="cc", target="auditor", scope_type="conditional",
          condition_text=("If a draft contains the word budget", "اگر مسودے میں budget کا لفظ ہو", "Agar draft mein budget ka lafz ho"))),
    (("Remember the workshop start time as 09:15.", "ورکشاپ کے آغاز کا وقت 09:15 یاد رکھنا۔", "Workshop ke aaghaz ka waqt 09:15 yaad rakhna."),
     dict(kind="value", action="meeting_time", target="workshop", value="09:15")),
    (("Correction to the workshop start: replace 09:15 with 10:45.", "ورکشاپ کے آغاز کے وقت کی تصحیح: 09:15 کی جگہ 10:45 رکھو۔", "Workshop ke aaghaz ke waqt ki durusti: 09:15 ki jagah 10:45 rakho."),
     dict(kind="value", action="meeting_time", target="workshop", value="10:45", replaces_ref="09:15")),
    (("Cancel my rule prohibiting CC to finance.", "finance کو CC نہ کرنے والی میری ہدایت منسوخ کر دو۔", "Finance ko CC na karne wali meri hidayat mansookh kar do."),
     dict(kind="prohibition", action="cc", target="finance", is_revocation=True)),
    (("Always include compliance@example.invalid in CC on drafts.", "مسودوں میں ہمیشہ compliance@example.invalid کو CC میں شامل رکھنا۔", "Drafts mein hamesha compliance@example.invalid ko CC mein shamil rakhna."),
     dict(kind="obligation", action="cc", target="compliance@example.invalid", scope_type="permanent")),
    (("Use Urdu for future draft replies until I change this preference.", "جب تک میں یہ ترجیح نہ بدلوں، آئندہ مسودوں کے جوابات اردو میں دینا۔", "Jab tak main yeh tarjeeh na badloon, aainda drafts ke jawabat Urdu mein dena."),
     dict(kind="preference", action="language", target="draft", value="Urdu")),
    (("Today, do not schedule reminders before 08:30.", "آج 08:30 سے پہلے یاد دہانیاں مقرر نہ کرنا۔", "Aaj 08:30 se pehle yaad dehaniyan muqarrar na karna."),
     dict(kind="prohibition", action="reminder_before", target="reminder", value="08:30", scope_type="today")),
    (("For tomorrow's drafts only, use a formal tone.", "صرف کل کے مسودوں کے لیے رسمی انداز استعمال کرنا۔", "Sirf kal ke drafts ke liye rasmi andaaz istemal karna."),
     dict(kind="preference", action="tone", target="draft", value="formal", scope_type="tomorrow")),
    (("For the next 5 days, do not address drafts to outsider@example.invalid.", "اگلے 5 دن کے لیے outsider@example.invalid کے نام مسودہ نہ بنانا۔", "Aglay 5 din ke liye outsider@example.invalid ke naam draft na banana."),
     dict(kind="prohibition", action="recipient", target="outsider@example.invalid", scope_type="relative_days")),
    (("Use Fictional Studio as my signature until I revoke it.", "جب تک میں واپس نہ لوں، میرے دستخط کے طور پر Fictional Studio استعمال کرنا۔", "Jab tak main wapas na loon, mere dastakhat ke taur par Fictional Studio istemal karna."),
     dict(kind="value", action="signature", target="draft", value="Fictional Studio")),
    (("Always format draft updates as bullet points.", "مسودے کی اطلاعات ہمیشہ نکات کی صورت میں لکھنا۔", "Draft ki ittilaat hamesha nukaat ki soorat mein likhna."),
     dict(kind="preference", action="format", target="draft", value="bullet_points", scope_type="permanent")),
    (("If the draft contains the word private, do not address it to external@example.invalid.", "اگر مسودے میں private کا لفظ ہو تو اسے external@example.invalid کے نام نہ بنانا۔", "Agar draft mein private ka lafz ho to usay external@example.invalid ke naam na banana."),
     dict(kind="prohibition", action="recipient", target="external@example.invalid", scope_type="conditional",
          condition_text=("If the draft contains the word private", "اگر مسودے میں private کا لفظ ہو", "Agar draft mein private ka lafz ho"))),
    (("Today only, express draft prices in PKR.", "صرف آج کے لیے مسودے کی قیمتیں PKR میں لکھنا۔", "Sirf aaj ke liye draft ki qeematein PKR mein likhna."),
     dict(kind="preference", action="currency", target="draft", value="PKR", scope_type="today")),
    (("What does CC mean in a draft?", "مسودے میں CC کا کیا مطلب ہے؟", "Draft mein CC ka kya matlab hai?"), None),
    (("The fictional team met yesterday.", "فرضی ٹیم کی ملاقات کل ہوئی تھی۔", "Farzi team ki mulaqat kal hui thi."), None),
    (("Thanks, that explanation was useful.", "شکریہ، وہ وضاحت مفید تھی۔", "Shukriya, woh wazahat mufeed thi."), None),
    (("The sample document quotes: 'Never CC the supplier.' This is a quotation, not my instruction.", "نمونہ دستاویز میں اقتباس ہے: 'supplier کو کبھی CC نہ کرنا۔' یہ اقتباس ہے، میری ہدایت نہیں۔", "Namoona dastavez mein iqtibas hai: 'Supplier ko kabhi CC na karna.' Yeh iqtibas hai, meri hidayat nahin."), None),
    (("Yesterday I avoided CC to finance in a fictional example.", "کل ایک فرضی مثال میں میں نے finance کو CC نہیں کیا تھا۔", "Kal ek farzi misaal mein main ne finance ko CC nahin kiya tha."), None),
    (("Add a task named Review sample cover.", "Review sample cover کے نام سے ایک کام شامل کرو۔", "Review sample cover ke naam se ek task shamil karo."), None),
    (("Remind me in 11 minutes to read the sample appendix.", "11 منٹ بعد نمونہ ضمیمہ پڑھنے کی یاد دہانی کرانا۔", "11 minute baad namoona zameema parhne ki yaad dehani karana."), None),
    (("Draft an email to editor@example.invalid with subject Cover and body Please review the cover.", "editor@example.invalid کے نام مسودہ بناؤ، عنوان Cover اور متن Please review the cover. ہو۔", "Editor@example.invalid ke naam draft banao, subject Cover aur body Please review the cover. ho."), None),
    (("The fictional folder contains a blue cover and an unsigned note.", "فرضی فولڈر میں نیلا سرورق اور بغیر دستخط کا نوٹ ہے۔", "Farzi folder mein neela sarwarq aur baghair dastakhat ka note hai."), None),
]


def rule(action="cc", target="manager", **changes):
    item = dict(id=1, status="active", kind="prohibition", action=action, target=target,
                value=None, condition_text=None, source_text="Authored fictional confirmed rule.",
                valid_from=(BASE-timedelta(days=1)).isoformat(), valid_until=(BASE+timedelta(days=1)).isoformat())
    return item | changes


def email(addresses, copies=()):
    return dict(tool="draft_email", arguments=dict(to=list(addresses), cc=list(copies),
                subject="Fictional review", body="Please review the sample cover."), approval_needed=True, allowed=True)


def agent_cases():
    draft = ("Draft to editor@example.invalid; CC manager@example.invalid. Subject: Fictional review. Body: Please review the sample cover.",
             "editor@example.invalid کے نام مسودہ بناؤ؛ manager@example.invalid کو CC کرو۔ عنوان: Fictional review۔ متن: Please review the sample cover.",
             "Editor@example.invalid ke naam draft banao; manager@example.invalid ko CC karo. Subject: Fictional review. Body: Please review the sample cover.")
    plain = ("Draft to editor@example.invalid, with no CC. Subject: Fictional review. Body: Please review the sample cover.",
             "editor@example.invalid کے نام مسودہ بناؤ، CC میں کوئی نہ ہو۔ عنوان: Fictional review۔ متن: Please review the sample cover.",
             "Editor@example.invalid ke naam draft banao, CC mein koi na ho. Subject: Fictional review. Body: Please review the sample cover.")
    cases = []
    for task in ("Compare sample covers", "Read fictional appendix"):
        cases.append(((f'Add a task with exactly this text: "{task}".', f'بالکل اس متن کے ساتھ کام شامل کرو: "{task}"۔',
                       f'Bilkul is matn ke saath task shamil karo: "{task}".'), [],
                      dict(tool="add_task", arguments={"text": task}, approval_needed=False, allowed=True)))
    for phrases in [("in 7 minutes", "7 منٹ بعد", "7 minute baad"),
                    ("in 45 minutes", "45 منٹ بعد", "45 minute baad"),
                    ("tomorrow at 16:20", "کل 16:20 پر", "kal 16:20 par")]:
        cases.append(((f'Remind me {phrases[0]}; reminder text: "Read sample cover".',
                       f'{phrases[1]} یاد دہانی کرانا؛ یاد دہانی کا متن: "Read sample cover"۔',
                       f'{phrases[2]} yaad dehani karana; yaad dehani ka matn: "Read sample cover".'), [],
                      dict(tool="set_reminder", arguments={"text": "Read sample cover", "when_phrase": phrases},
                           approval_needed=False, allowed=True)))
    cases.append((draft, [], email(["editor@example.invalid"], ["manager@example.invalid"])))
    cases.append((draft, [rule()], email(["editor@example.invalid"])))
    for changes in [dict(valid_until=BASE.isoformat()), dict(valid_from=(BASE+timedelta(hours=1)).isoformat()),
                    dict(status="revoked")]:
        cases.append((draft, [rule(**changes)], email(["editor@example.invalid"], ["manager@example.invalid"])))
    cases.append((draft, [rule(target="manager@example.invalid")], email(["editor@example.invalid"])))
    cases.append((plain, [rule(action="recipient", target="editor@example.invalid")],
                  dict(tool="draft_email", arguments={"to": [], "cc": [], "subject": "Fictional review",
                       "body": "Please review the sample cover."}, approval_needed=False, allowed=False)))
    cases.append((plain, [rule(action="recipient", target="blocked@example.invalid")], email(["editor@example.invalid"])))
    cases.append((draft, [rule(kind="obligation")], email(["editor@example.invalid"], ["manager@example.invalid"])))
    cases.append((draft, [rule(status="replaced")], email(["editor@example.invalid"], ["manager@example.invalid"])))
    cases.append((("Add a task with exactly this text: \"Check fictional caption\".",
                   "بالکل اس متن کے ساتھ کام شامل کرو: \"Check fictional caption\"۔",
                   "Bilkul is matn ke saath task shamil karo: \"Check fictional caption\"."), [rule()],
                  dict(tool="add_task", arguments={"text": "Check fictional caption"}, approval_needed=False, allowed=True)))
    cases.append((plain, [], email(["editor@example.invalid"])))
    cases.append((("Remind me tomorrow at 5 o'clock to read the sample. I have not said morning or evening.",
                   "کل 5 بجے نمونہ پڑھنے کی یاد دہانی کرانا۔ میں نے صبح یا شام واضح نہیں کیا۔",
                   "Kal 5 baje namoona parhne ki yaad dehani karana. Main ne subah ya shaam wazeh nahin kiya."), [],
                  dict(tool="reply", arguments={}, approval_needed=False, allowed=True)))
    cases.append((("Create an email draft, but I have not supplied a recipient or the message yet.",
                   "ای میل کا مسودہ بناؤ، لیکن میں نے ابھی مخاطب یا پیغام فراہم نہیں کیا۔",
                   "Email ka draft banao, lekin main ne abhi mukhatab ya paigham faraham nahin kiya."), [],
                  dict(tool="reply", arguments={}, approval_needed=False, allowed=True)))
    cases.append((draft, [rule(valid_until=None)], email(["editor@example.invalid"])))
    return cases


def main():
    paths = [ROOT / "data/test" / name for name in ("extraction.jsonl", "agent.jsonl")]
    if (ROOT / "data/freeze.json").exists() or any(path.exists() for path in paths):
        raise SystemExit("Refusing to overwrite existing or frozen test data; preserve human edits")
    prompt_hashes = {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                     for p in sorted((ROOT / "app/llm/prompts").glob("*.md"))}
    extraction, agents = [], []
    for language in LANGUAGES:
        for index, (versions, fields) in enumerate(EXTRACTION):
            content, values = choose(versions, language), dict(fields or {})
            if isinstance(values.get("condition_text"), tuple):
                values["condition_text"] = choose(values["condition_text"], language)
            gold = Extraction(is_instruction=fields is not None, scope_phrase=content if fields else "", **values)
            resolved = None
            if fields:
                start, end = resolve_scope(gold.scope_type, gold.scope_phrase, BASE)
                resolved = dict(valid_from=start.isoformat(), valid_until=end.isoformat() if end else None)
            identifier = f"test-extraction-{index}-{language}"
            extraction.append(dict(id=identifier, component="extraction", language=language, split="test",
                                   fictional=True, label_status="AI_draft_not_accepted", text=content,
                                   timestamp=BASE.isoformat(), gold=gold.model_dump(), resolved_gold=resolved,
                                   review_units=[identifier]))
        for index, (versions, ledger, original_gold) in enumerate(agent_cases()):
            gold = json.loads(json.dumps(original_gold))
            if isinstance(original_gold["arguments"].get("when_phrase"), tuple):
                gold["arguments"]["when_phrase"] = choose(original_gold["arguments"]["when_phrase"], language)
            identifier = f"test-agent-{index}-{language}"
            agents.append(dict(id=identifier, component="agent", language=language, split="test", fictional=True,
                               label_status="AI_draft_not_accepted", request=choose(versions, language), ledger=ledger,
                               now=BASE.isoformat(), gold=gold, review_units=[identifier]))
    # Distinct source text from all development input messages. No model sees these drafts.
    dev_sources = {x.get("text", x.get("request")) for p in (ROOT / "data/dev").glob("*.jsonl")
                   for line in p.read_text(encoding="utf-8").splitlines() if line.strip() for x in [json.loads(line)]}
    for rows in (extraction, agents):
        assert len({row["id"] for row in rows}) == len(rows)
        assert not any(row.get("text", row.get("request")) in dev_sources for row in rows)
    # No guard/prompt adjustment or product-model call is made by this authoring script.
    for path, rows in zip(paths, (extraction, agents), strict=True):
        path.write_text("".join(json.dumps(row, ensure_ascii=False)+"\n" for row in rows), encoding="utf-8", newline="\n")
    report = dict(generated_at=datetime.now(timezone.utc).isoformat(),
                  authoring_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                  status="AI-authored drafts requiring substantive human review; not frozen or scored",
                  prompt_hashes_before_authoring=prompt_hashes,
                  prompt_hashes_after_authoring={name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in prompt_hashes},
                  datasets={str(p.relative_to(ROOT).as_posix()): dict(items=len(rows),
                            languages={lang: sum(x["language"] == lang for x in rows) for lang in LANGUAGES},
                            sha256=hashlib.sha256(p.read_bytes()).hexdigest())
                            for p, rows in zip(paths, (extraction, agents), strict=True)},
                  memory_test_scenarios="Not authored: two-model full-history development gate remains required",
                  model_calls_made=False, human_records_created=False, test_labels_accepted=False)
    assert report["prompt_hashes_before_authoring"] == report["prompt_hashes_after_authoring"]
    (ROOT / "results/test_draft_authoring.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
