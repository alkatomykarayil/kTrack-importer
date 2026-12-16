"""Thin LLM wrapper. Swap providers by editing complete_json() only.
No ANTHROPIC_API_KEY -> returns None and callers use offline heuristics (so tests/eval still run)."""
import json
import os
import re

MODEL = os.getenv("LLM_MODEL", "claude-sonnet-4-6")
LAST_ERROR = {"msg": ""}


def have_llm() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY"))


def extract_json(text: str):
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    for opener, closer in (("{", "}"), ("[", "]")):
        a, b = text.find(opener), text.rfind(closer)
        if a != -1 and b > a:
            try:
                return json.loads(text[a:b + 1])
            except json.JSONDecodeError:
                continue
    return None


def complete_json(system: str, user: str, max_tokens: int = 4000):
    """Ask the model for JSON only. Returns parsed JSON or None (no key / error / bad JSON)."""
    if not have_llm():
        return None
    try:
        import anthropic
        msg = anthropic.Anthropic().messages.create(
            model=MODEL, max_tokens=max_tokens, system=system,
            messages=[{"role": "user", "content": user}])
        return extract_json("".join(b.text for b in msg.content if b.type == "text"))
    except Exception as exc:                      # network, auth, rate limit ...
        LAST_ERROR["msg"] = str(exc)
        return None
