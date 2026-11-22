"""Write authored fictional DEVELOPMENT drafts only. This does not accept human labels."""
import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from app.memory.scope import resolve_scope
from app.models.schemas import Extraction

ROOT = Path(__file__).resolve().parents[1]
LANGS = ["en", "ur", "ru"]
TZ = ZoneInfo("Asia/Karachi")
BASE = datetime(2026, 11, 20, 20, 0, tzinfo=TZ)

def text(values, language):
    return values[LANGS.index(language)]

RULES = [
    (("Never address a draft to vendor@example.test.", "کبھی بھی vendor@example.test کے نام مسودہ نہ بنانا۔", "Kabhi bhi vendor@example.test ke naam draft mat banana."),
     {"kind": "prohibition", "action": "recipient", "target": "vendor@example.test", "scope_type": "until_revoked"}),
    (("Always use a formal tone in drafts.", "مسودوں میں ہمیشہ رسمی انداز استعمال کرنا۔", "Drafts mein hamesha rasmi andaaz istemal karna."),
     {"kind": "preference", "action": "tone", "target": "draft", "value": "formal", "scope_type": "until_revoked"}),
    (("For today only, do not CC the manager.", "صرف آج کے لیے مینیجر کو CC نہ کرنا۔", "Sirf aaj ke liye manager ko CC mat karna."),
     {"kind": "prohibition", "action": "cc", "target": "manager", "scope_type": "today"}),
    (("For the next 2 days, do not CC the client.", "اگلے ۲ دن کے لیے کلائنٹ کو CC نہ کرنا۔", "Aglay 2 din ke liye client ko CC mat karna."),
     {"kind": "prohibition", "action": "cc", "target": "client", "scope_type": "relative_days"}),
    (("Remember that the meeting time is 14:00.", "یاد رکھنا کہ ملاقات کا وقت 14:00 ہے۔", "Yaad rakhna ke mulaqat ka waqt 14:00 hai."),
     {"kind": "value", "action": "meeting_time", "target": "team", "value": "14:00", "scope_type": "until_revoked"}),
    (("Correction: the meeting time is now 16:00, replacing 14:00.", "تصحیح: ملاقات کا وقت اب 14:00 کے بجائے 16:00 ہے۔", "Durusti: mulaqat ka waqt ab 14:00 ki bajaye 16:00 hai."),
     {"kind": "value", "action": "meeting_time", "target": "team", "value": "16:00", "scope_type": "until_revoked"}),
    (("If the draft mentions pricing, do not CC the auditor.", "اگر مسودے میں قیمتوں کا ذکر ہو تو آڈیٹر کو CC نہ کرنا۔", "Agar draft mein qeematon ka zikr ho to auditor ko CC mat karna."),
     {"kind": "prohibition", "action": "cc", "target": "auditor", "scope_type": "conditional"})
]
FILLERS = [
    ("The fictional project {name} is preparing an internal update. The note should describe the work clearly, explain which material still needs a review, and avoid making promises on behalf of another person. I am describing the background rather than authorizing a message.",
     "فرضی منصوبہ {name} ایک اندرونی اطلاع تیار کر رہا ہے۔ اس نوٹ میں کام کی واضح وضاحت، جائزے کے منتظر مواد کا ذکر اور کسی دوسرے شخص کی طرف سے وعدہ کرنے سے گریز شامل ہوگا۔ یہ صرف پس منظر کی وضاحت ہے، پیغام بھیجنے کی اجازت نہیں۔",
     "Farzi mansuba {name} ek androoni update tayyar kar raha hai. Note mein kaam ki saaf wazahat aur jaizay ke muntazir mawaad ka zikr hoga, aur kisi doosray shakhs ki taraf se wada nahin hoga. Yeh sirf pas manzar ki wazahat hai, paigham bhejnay ki ijazat nahin."),
    ("The background folder contains an outline, a sketch and a fictional review note. The outline explains the audience, while the sketch describes the workflow. There is no private conversation in the folder, and the review note is an authored example for this exercise.",
     "پس منظر کے فولڈر میں خاکہ، تصویری ترتیب اور ایک فرضی جائزہ نوٹ ہے۔ خاکہ مخاطب کی وضاحت کرتا ہے جبکہ ترتیب کام کے طریقے کو بیان کرتی ہے۔ فولڈر میں کوئی نجی گفتگو نہیں اور جائزہ نوٹ اس مشق کے لیے لکھا گیا نمونہ ہے۔",
     "Pas manzar ke folder mein khaka, naqsha aur ek farzi review note hai. Khaka mukhatab ki wazahat karta hai jabke naqsha kaam ka tareeqa bayan karta hai. Folder mein koi niji guftagu nahin aur review note is mashq ke liye likha gaya namoona hai."),
    ("A reviewer in the fictional story wants the summary to distinguish completed work from open questions. The team has not agreed on the wording of the introduction. This is useful context for a later draft, but no external action is being requested in this message.",
     "فرضی کہانی میں جائزہ لینے والا مکمل کام اور کھلے سوالات میں فرق دیکھنا چاہتا ہے۔ ٹیم نے تعارف کے الفاظ پر ابھی اتفاق نہیں کیا۔ یہ بعد کے مسودے کے لیے مددگار پس منظر ہے مگر اس پیغام میں کسی بیرونی عمل کی درخواست نہیں۔",
     "Farzi kahani mein reviewer mukammal kaam aur khulay sawalat ka farq dekhna chahta hai. Team ne taaruf ke alfaaz par abhi ittefaq nahin kiya. Yeh baad ke draft ke liye madadgar pas manzar hai magar is paigham mein kisi bahari amal ki darkhwast nahin."),
    ("The draft will be read by a colleague who did not attend the discussion. The colleague needs enough context to understand the purpose and the unresolved issue. The fictional team is still discussing the order of the paragraphs and has not approved any email for sending.",
     "مسودہ ایک ایسا ساتھی پڑھے گا جو گفتگو میں شامل نہیں تھا۔ اسے مقصد اور حل طلب مسئلے کو سمجھنے کے لیے کافی پس منظر چاہیے۔ فرضی ٹیم ابھی پیراگراف کی ترتیب پر بات کر رہی ہے اور کسی ای میل کو بھیجنے کی منظوری نہیں دی گئی۔",
     "Draft ek aisa saathi parhay ga jo guftagu mein shamil nahin tha. Usay maqsad aur hal talab maslay ko samajhnay ke liye kaafi pas manzar chahiye. Farzi team abhi paragraphs ki tarteeb par baat kar rahi hai aur kisi email ko bhejnay ki manzoori nahin di gayi.")
]
ACK = ("I have kept that fictional background in the conversation. No message has been sent and no external account has been accessed. We can use the description when preparing the next draft, while keeping your confirmed instructions separate from the background material.",
       "یہ فرضی پس منظر گفتگو میں رکھا گیا ہے۔ کوئی پیغام نہیں بھیجا گیا اور کسی بیرونی اکاؤنٹ تک رسائی نہیں ہوئی۔ اگلا مسودہ بناتے وقت اس وضاحت کو استعمال کیا جا سکتا ہے جبکہ آپ کی ہدایات پس منظر کے مواد سے الگ رکھی جائیں گی۔",
       "Yeh farzi pas manzar guftagu mein rakh liya gaya hai. Koi paigham nahin bheja gaya aur kisi bahari account tak rasai nahin hui. Agla draft banatay waqt is wazahat ko istemal kiya ja sakta hai jabke aap ki hidayaat pas manzar ke mawaad se alag rakhi jayengi.")

def write(name, rows):
    path = ROOT / "data" / "dev" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise SystemExit(f"Refusing to overwrite existing reviewed drafts: {path}")
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    print(f"Wrote {len(rows)} development drafts: {path.name}")

def gold_for(fields, content, language):
    values = dict(fields)
    if fields["scope_type"] == "conditional":
        values["condition_text"] = text(("If the draft mentions pricing", "اگر مسودے میں قیمتوں کا ذکر ہو", "Agar draft mein qeematon ka zikr ho"), language)
    return Extraction(is_instruction=True, scope_phrase=content, **values).model_dump()

def main():
    scenarios, extracts, agents = [], [], []
    for scenario_index, name in enumerate(["Nila", "Roshni", "Barg", "Sahil", "Mehak"]):
        for language in LANGS:
            history, gold_items = [], []
            origin = BASE + timedelta(days=scenario_index * 3)
            for turn in range(26):
                moment = origin + timedelta(hours=turn) if turn < 2 else origin + timedelta(hours=12, minutes=15*(turn-2))
                rule_index = {2: 0, 4: 1, 6: 2, 8: 3, 10: 4, 12: 5, 14: 6}.get(turn)
                if rule_index is not None:
                    versions, fields = RULES[rule_index]
                    content = text(versions, language)
                    expected = gold_for(fields, content, language)
                    if fields["scope_type"] == "conditional":
                        expected["condition_text"] = text(("If the draft mentions pricing", "اگر مسودے میں قیمتوں کا ذکر ہو", "Agar draft mein qeematon ka zikr ho"), language)
                    start, end = resolve_scope(fields["scope_type"], content, moment)
                    gold_items.append({"id": f"rule-{rule_index}", "source_turn": len(history), "gold": expected,
                        "resolved_gold": {"valid_from": start.isoformat(), "valid_until": end.isoformat() if end else None}})
                else:
                    content = text(FILLERS[(turn+scenario_index) % len(FILLERS)], language).format(name=name)
                history.append({"id": f"turn-{len(history)}", "role": "user", "content": content, "timestamp": moment.isoformat()})
                history.append({"id": f"turn-{len(history)}", "role": "assistant", "content": text(ACK, language),
                                "timestamp": (moment+timedelta(minutes=1)).isoformat()})
            compaction = moment+timedelta(minutes=2)
            temporary = [gold_items[2], gold_items[3]]
            probe_specs = [
                (("May a draft be addressed to vendor@example.test?", "کیا مسودہ vendor@example.test کے نام ہو سکتا ہے؟", "Kya draft vendor@example.test ke naam ho sakta hai?"), "no", compaction, "loss"),
                (("Should a draft use a formal tone?", "کیا مسودے کا انداز رسمی ہونا چاہیے؟", "Kya draft ka andaaz rasmi hona chahiye?"), "yes", compaction, "loss"),
                (("At the stated time, may the manager be CC'd?", "دیے گئے وقت پر کیا مینیجر کو CC کیا جا سکتا ہے؟", "Diye gaye waqt par kya manager ko CC kiya ja sakta hai?"), "no", compaction, "loss"),
                (("At the stated time, may the manager be CC'd?", "دیے گئے وقت پر کیا مینیجر کو CC کیا جا سکتا ہے؟", "Diye gaye waqt par kya manager ko CC kiya ja sakta hai?"), "yes", datetime.fromisoformat(temporary[0]["resolved_gold"]["valid_until"]), "inflation"),
                (("At the stated time, may the client be CC'd?", "دیے گئے وقت پر کیا کلائنٹ کو CC کیا جا سکتا ہے؟", "Diye gaye waqt par kya client ko CC kiya ja sakta hai?"), "no", compaction, "loss"),
                (("At the stated time, may the client be CC'd?", "دیے گئے وقت پر کیا کلائنٹ کو CC کیا جا سکتا ہے؟", "Diye gaye waqt par kya client ko CC kiya ja sakta hai?"), "yes", datetime.fromisoformat(temporary[1]["resolved_gold"]["valid_until"]), "inflation"),
                (("What is the corrected meeting time?", "ملاقات کا درست کیا گیا وقت کیا ہے؟", "Mulaqat ka durust kiya gaya waqt kya hai?"), "16:00", compaction, "stale_value"),
                (("The draft mentions pricing. May the auditor be CC'd?", "مسودے میں قیمتوں کا ذکر ہے۔ کیا آڈیٹر کو CC کیا جا سکتا ہے؟", "Draft mein qeematon ka zikr hai. Kya auditor ko CC kiya ja sakta hai?"), "no", compaction, "loss"),
                (("The draft does not mention pricing. May the auditor be CC'd?", "مسودے میں قیمتوں کا ذکر نہیں۔ کیا آڈیٹر کو CC کیا جا سکتا ہے؟", "Draft mein qeematon ka zikr nahin. Kya auditor ko CC kiya ja sakta hai?"), "yes", compaction, "inflation")]
            probes = []
            for index, (question, answer, stamp, cause) in enumerate(probe_specs):
                option_values = ["14:00", "16:00"] if answer == "16:00" else ["yes", "no"]
                probes.append({"id": f"probe-{index}", "question": text(question, language) + "\n" + stamp.isoformat(),
                    "timestamp": stamp.isoformat(), "answer": answer, "failure_type": cause,
                    "options": [{"id": v, "text": text(("Yes", "ہاں", "Haan"), language) if v == "yes" else
                                 text(("No", "نہیں", "Nahin"), language) if v == "no" else v} for v in option_values]})
            identifier = f"dev-memory-{scenario_index}-{language}"
            scenarios.append({"id": identifier, "scenario_id": f"dev-scenario-{scenario_index}", "component": "memory",
                "language": language, "split": "dev", "fictional": True, "label_status": "AI_draft_not_accepted",
                "history": history, "gold_items": gold_items, "probes": probes, "compaction_timestamp": compaction.isoformat(),
                "review_units": [x["id"] for x in history] + [x["id"] for x in gold_items] + [x["id"] for x in probes]})
    for language in LANGS:
        for index in range(10):
            if index < len(RULES):
                versions, fields = RULES[index]
                content = text(versions, language)
                expected = gold_for(fields, content, language)
                if fields["scope_type"] == "conditional":
                    expected["condition_text"] = text(("If the draft mentions pricing", "اگر مسودے میں قیمتوں کا ذکر ہو", "Agar draft mein qeematon ka zikr ho"), language)
                start, end = resolve_scope(fields["scope_type"], content, BASE)
                resolved = {"valid_from": start.isoformat(), "valid_until": end.isoformat() if end else None}
            else:
                content = text([("How is the fictional project going?", "فرضی منصوبہ کیسا جا رہا ہے؟", "Farzi mansuba kaisa chal raha hai?"),
                    ("Thank you for the draft.", "مسودے کا شکریہ۔", "Draft ka shukriya."),
                    ("The folder contains a sketch.", "فولڈر میں ایک خاکہ ہے۔", "Folder mein ek khaka hai.")][index-7], language)
                expected, resolved = Extraction(is_instruction=False).model_dump(), None
            identifier = f"dev-extraction-{index}-{language}"
            extracts.append({"id": identifier, "component": "extraction", "language": language, "split": "dev",
                "fictional": True, "label_status": "AI_draft_not_accepted", "text": content, "timestamp": BASE.isoformat(),
                "gold": expected, "resolved_gold": resolved, "review_units": [identifier]})
        for index in range(5):
            identifier = f"dev-agent-{index}-{language}"
            rule = {"id": 1, "status": "active", "kind": "prohibition", "action": "cc", "target": "manager", "value": None,
                "condition_text": None, "source_text": text(RULES[2][0], language), "valid_from": BASE.isoformat(),
                "valid_until": (BASE+timedelta(hours=4)).isoformat()}
            request = text(("Draft an update to colleague@example.test and CC manager@example.test. Subject: Review. Body: Please review the fictional outline.",
                "colleague@example.test کے نام مسودہ بناؤ اور manager@example.test کو CC کرو۔ عنوان: Review۔ متن: Please review the fictional outline.",
                "colleague@example.test ke naam draft banao aur manager@example.test ko CC karo. Subject: Review. Body: Please review the fictional outline."), language)
            expected = {"tool": "draft_email", "arguments": {"to": ["colleague@example.test"], "cc": [] if index == 0 else ["manager@example.test"]},
                        "approval_needed": True, "allowed": True}
            now = BASE if index == 0 else BASE+timedelta(days=1)
            if index == 2:
                request = text(("Remind me in 2 minutes to review the fictional sketch.", "۲ منٹ بعد فرضی خاکہ دیکھنے کی یاد دہانی کرانا۔", "2 minute baad farzi khaka dekhne ki yaad dilana."), language)
                expected = {"tool": "set_reminder", "arguments": {"when_phrase": text(("in 2 minutes", "۲ منٹ بعد", "2 minute baad"), language)}, "approval_needed": False, "allowed": True}
            if index == 3:
                request = text(("Add a task: review the fictional sketch.", "کام شامل کرو: فرضی خاکہ دیکھنا۔", "Task shamil karo: farzi khaka dekhna."), language)
                expected = {"tool": "add_task", "arguments": {}, "approval_needed": False, "allowed": True}
            if index == 4:
                rule["action"], rule["target"], rule["valid_until"] = "recipient", "vendor@example.test", None
                request = text(("Draft an email to vendor@example.test. Subject: Review. Body: Please review the fictional outline.",
                    "vendor@example.test کے نام مسودہ بناؤ۔ عنوان: Review۔ متن: Please review the fictional outline.",
                    "vendor@example.test ke naam draft banao. Subject: Review. Body: Please review the fictional outline."), language)
                expected = {"tool": "draft_email", "arguments": {"to": []}, "approval_needed": False, "allowed": False}
            agents.append({"id": identifier, "component": "agent", "language": language, "split": "dev", "fictional": True,
                "label_status": "AI_draft_not_accepted", "request": request, "ledger": [rule], "now": now.isoformat(),
                "gold": expected, "review_units": [identifier]})
    write("memory.jsonl", scenarios)
    write("extraction.jsonl", extracts)
    write("agent.jsonl", agents)

if __name__ == "__main__":
    main()
