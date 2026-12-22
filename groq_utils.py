"""Shared Groq helpers for the Flask app and the Streamlit demo.

Keeping the model ID in one place means the next retirement is a config change
(set GROQ_MODEL) instead of an edit in several files.
"""

import os
import unicodedata

DEFAULT_MODEL = "openai/gpt-oss-120b"

# gpt-oss models spend part of max_tokens on hidden reasoning. Without extra
# headroom the visible JSON can come back empty or cut off.
REASONING_HEADROOM = 1500


def get_model():
    return os.environ.get("GROQ_MODEL") or DEFAULT_MODEL


def completion_kwargs(max_tokens, temperature):
    """Keyword arguments for client.chat.completions.create()."""
    model = get_model()
    kwargs = {
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens + REASONING_HEADROOM,
    }
    if model.startswith("openai/gpt-oss"):
        kwargs["extra_body"] = {"reasoning_effort": "low"}
    return kwargs


def message_text(response):
    """Return the reply text, or "" if the model produced none."""
    try:
        content = response.choices[0].message.content
    except (AttributeError, IndexError, TypeError):
        return ""
    return content.strip() if isinstance(content, str) else ""


def strip_fences(raw):
    raw = raw.strip()
    if raw.startswith("```"):
        parts = raw.split("```")
        raw = parts[1] if len(parts) > 1 else ""
        if raw.startswith("json"):
            raw = raw[4:]
    return raw.strip()


def _str_list(value):
    if not isinstance(value, list):
        return []
    return [str(item) for item in value if item is not None]


def normalize_analysis(data):
    """Make a model reply safe to render: right keys, right types, score 0-100."""
    if not isinstance(data, dict):
        raise ValueError("analysis is not a JSON object")
    try:
        score = int(round(float(data.get("match_score", 0))))
    except (TypeError, ValueError):
        raise ValueError("analysis has no numeric match_score") from None
    return {
        "match_score": max(0, min(100, score)),
        "summary": str(data.get("summary", "")),
        "matched_keywords": _str_list(data.get("matched_keywords")),
        "missing_keywords": _str_list(data.get("missing_keywords")),
        "strengths": _str_list(data.get("strengths")),
        "improvements": _str_list(data.get("improvements")),
        "verdict": str(data.get("verdict", "Partial Match")),
    }


_PDF_REPLACEMENTS = {
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-", "\u2212": "-",
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u2026": "...", "\u2022": "-",
}


def pdf_safe(text):
    """Make text safe for the built-in PDF fonts, which only support latin-1.

    gpt-oss replies often use non-breaking hyphens (U+2011) and narrow
    no-break spaces (U+202F). Dropping those silently glues words together
    ("cutting-edge" -> "cuttingedge"), so they are mapped to plain ASCII first.
    """
    if not isinstance(text, str):
        text = str(text)
    text = unicodedata.normalize("NFKC", text)  # U+202F, U+00A0 etc. -> plain space
    for bad, good in _PDF_REPLACEMENTS.items():
        text = text.replace(bad, good)
    return text.encode("latin-1", "ignore").decode("latin-1")


def plain_text(text):
    """Remove Markdown emphasis the model sometimes adds to plain-text output."""
    import re
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text, flags=re.S)
    text = re.sub(r"__(.+?)__", r"\1", text, flags=re.S)
    text = re.sub(r"(?m)^\s{0,3}#{1,6}\s+", "", text)
    return text.replace("**", "").strip()
