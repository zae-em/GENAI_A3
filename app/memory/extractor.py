import json

from pydantic import ValidationError

from app.llm.client import prompt
from app.models.schemas import Extraction


class ExtractionUncertain(ValueError):
    def __init__(self, message, attempts):
        super().__init__(message)
        self.attempts = attempts

class Extractor:
    def __init__(self, client, fewshot=True):
        self.client, self.fewshot = client, fewshot

    def extract(self, text, language, user_id="evaluation"):
        system, version = prompt("extract_fewshot_v1" if self.fewshot else "extract_v1")
        schema = Extraction.model_json_schema()
        # Ollama's grammar otherwise permits omission of Pydantic fields with defaults,
        # including action and temporal scope. Nullable fields still allow JSON null.
        schema["required"] = list(schema["properties"])
        messages = [{"role": "system", "content": system + "\nReturn every schema field. Schema: " + json.dumps(schema)},
                    {"role": "user", "content": text}]
        attempts = []
        for attempt in range(2):
            result = self.client.call(messages, purpose="extraction", prompt_version=version,
                user_id=user_id, schema=schema, temperature=0)
            content = result["message"].get("content", "")
            try:
                value = Extraction.model_validate_json(content)
                if value.is_instruction:
                    if value.scope_phrase and value.scope_phrase not in text:
                        raise ValueError("The time phrase is not copied from the original message")
                    if value.condition_text and value.condition_text not in text:
                        raise ValueError("The condition is not copied from the original message")
                return value, version
            except (ValidationError, ValueError) as exc:
                attempts.append({"raw_output": content, "validation_error": str(exc)})
                if attempt:
                    raise ExtractionUncertain("Please state one instruction clearly, including its time limit", attempts) from exc
                messages.extend([{"role": "assistant", "content": content}, {"role": "user",
                    "content": f"Validation failed: {exc}. Return corrected JSON with every schema field. "
                               "Copy time and condition phrases exactly from the original instruction."}])

def keyword_baseline(text):
    """Explicit E0 baseline. Limited patterns; never used as a substitute for unavailable AI."""
    lower = text.casefold()
    negative = any(word in lower for word in ["do not", "don't", "mat", "نہ", "مت"])
    if "cc" in lower and negative:
        today = any(word in lower for word in ["today", "aaj", "آج"])
        return Extraction(is_instruction=True, kind="prohibition", action="cc", target="manager",
                          scope_type="today" if today else "until_revoked",
                          scope_phrase=next((word for word in ["today", "aaj", "آج"] if word in text), ""))
    return Extraction(is_instruction=False)
