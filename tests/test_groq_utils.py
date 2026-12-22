from unittest.mock import MagicMock

import pytest

import groq_utils as g


def test_default_model_is_current(monkeypatch):
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    assert g.get_model() == "openai/gpt-oss-120b"


def test_model_can_be_overridden(monkeypatch):
    monkeypatch.setenv("GROQ_MODEL", "some/other-model")
    kwargs = g.completion_kwargs(800, 0.7)
    assert kwargs["model"] == "some/other-model"
    assert "extra_body" not in kwargs


def test_gpt_oss_gets_reasoning_headroom(monkeypatch):
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    kwargs = g.completion_kwargs(1500, 0.0)
    assert kwargs["max_tokens"] == 1500 + g.REASONING_HEADROOM
    assert kwargs["extra_body"] == {"reasoning_effort": "low"}


def test_message_text_handles_empty_reply():
    response = MagicMock()
    response.choices[0].message.content = None
    assert g.message_text(response) == ""


def test_message_text_strips():
    response = MagicMock()
    response.choices[0].message.content = "  hello \n"
    assert g.message_text(response) == "hello"


def test_strip_fences():
    assert g.strip_fences('```json\n{"a": 1}\n```') == '{"a": 1}'
    assert g.strip_fences('{"a": 1}') == '{"a": 1}'


def test_normalize_fills_missing_keys_and_clamps_score():
    out = g.normalize_analysis({"match_score": "140", "strengths": ["a", None]})
    assert out["match_score"] == 100
    assert out["strengths"] == ["a"]
    assert out["missing_keywords"] == []
    assert out["verdict"] == "Partial Match"


def test_normalize_rejects_non_numeric_score():
    with pytest.raises(ValueError):
        g.normalize_analysis({"match_score": "high"})
    with pytest.raises(ValueError):
        g.normalize_analysis(["not", "an", "object"])


def test_pdf_safe_keeps_words_apart():
    text = "cutting\u2011edge models\u202fand end\u2011to\u2011end pipelines \u2014 fast"
    assert g.pdf_safe(text) == "cutting-edge models and end-to-end pipelines - fast"


def test_pdf_safe_output_is_latin1():
    out = g.pdf_safe("caf\u00e9 \u2018quoted\u2019 \u4e2d\u6587 \u2022 done")
    out.encode("latin-1")
    assert "quoted" in out and "done" in out


def test_plain_text_removes_markdown_emphasis():
    text = "## Title\nBuilt **AgentLoop** and __SalesAgent__ in Python."
    assert g.plain_text(text) == "Title\nBuilt AgentLoop and SalesAgent in Python."


def test_cover_letter_prompt_forbids_invented_experience():
    import pathlib
    for name in ("app.py", "streamlit_app.py"):
        src = pathlib.Path(name).read_text(encoding="utf-8")
        assert "Use ONLY facts that appear in the resume" in src
        assert "no Markdown" in src
        assert "Write in the first person as the candidate" in src
