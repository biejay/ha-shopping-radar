"""Tests for the AI merge scan: every outcome must be visible, never a silent "nothing found"."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any

import pytest
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.shopping_radar import ai_assist
from custom_components.shopping_radar.ai_assist import (
    AI_STATUS_EMPTY,
    AI_STATUS_OK,
    AI_STATUS_TOO_FEW,
    AI_STATUS_UNREADABLE,
    MAX_ANSWER_EXCERPT,
    AiScanRunner,
    async_suggest_ai_merges,
    extract_json_array,
    parse_ai_answer,
)
from custom_components.shopping_radar.const import DOMAIN


@dataclass
class _Fc:
    """The few ItemForecast fields the AI scan reads."""

    item_key: str
    display_name: str
    raw_variants: list[str] = field(default_factory=list)
    total_purchases: int = 3
    ignored: bool = False
    variant_notes: dict[str, list[str]] = field(default_factory=dict)


_PRODUCTS = [
    _Fc("banan", "Bananen", ["Bananen", "Bio Bananen"], variant_notes={"Bio Bananen": ["Bio"]}),
    _Fc("spüli", "Spüli", ["Spüli"]),
    _Fc("spülmittel", "Spülmittel", ["Spülmittel"]),
]


def _register_ai(hass: HomeAssistant, answer: Any) -> list[ServiceCall]:
    calls: list[ServiceCall] = []

    async def _generate(call: ServiceCall) -> dict[str, Any]:
        calls.append(call)
        return {"conversation_id": "c-1", "data": answer}

    hass.services.async_register(
        "ai_task", "generate_data", _generate, supports_response=SupportsResponse.ONLY
    )
    return calls


async def _scan(hass: HomeAssistant, products: list[_Fc] | None = None):
    return await async_suggest_ai_merges(
        hass,
        ai_entity_id="ai_task.ollama_lokal",
        forecasts=products if products is not None else _PRODUCTS,  # type: ignore[arg-type]
        language="de",
    )


@pytest.mark.parametrize(
    ("raw", "readable", "count"),
    [
        ([{"source_key": "a", "target_key": "b"}], True, 1),
        ("[]", True, 0),
        ('<think>hm</think>\n```json\n[{"source_key":"a","target_key":"b"}]\n```', True, 1),
        ('Hier das Ergebnis: [{"source_key":"a","target_key":"b"}] fertig.', True, 1),
        ('{"suggestions": []}', True, 0),
        ({"merges": [{"source_key": "a", "target_key": "b"}]}, True, 1),
        ("Ich habe keine doppelten Artikel gefunden.", False, 0),
        ("[Bananen] und [Spüli] sind verschieden", False, 0),
        ({"answer": "nichts"}, False, 0),
        ('{"result": "none"}', False, 0),
        ("", False, 0),
        (None, False, 0),
    ],
)
def test_parse_ai_answer_tells_empty_list_from_unreadable(
    raw: Any, readable: bool, count: int
) -> None:
    entries, is_readable = parse_ai_answer(raw)
    assert is_readable is readable
    assert len(entries) == count


def test_extract_json_array_still_drops_non_dicts() -> None:
    assert extract_json_array('[{"source_key":"a"}, "x", 3]') == [{"source_key": "a"}]
    assert extract_json_array("kein json") == []


async def test_too_few_products_does_not_ask_the_ai(hass: HomeAssistant) -> None:
    calls = _register_ai(hass, "[]")
    res = await _scan(hass, [_Fc("banan", "Bananen", ["Bananen", "Bio Bananen"])])
    assert res.status == AI_STATUS_TOO_FEW
    assert res.sent == 1
    assert calls == []


async def test_valid_empty_list_is_ok_without_excerpt(hass: HomeAssistant) -> None:
    _register_ai(hass, "```json\n[]\n```")
    res = await _scan(hass)
    assert res.status == AI_STATUS_OK
    assert res.sent == 3
    assert res.suggestions == []
    assert res.proposed == 0
    assert res.answer_excerpt == ""
    assert res.duration_s is not None


async def test_prose_answer_is_reported_unreadable_with_excerpt(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    _register_ai(hass, "<think>Ich prüfe…</think>Alle Artikel sind verschieden, nichts zu tun.")
    with caplog.at_level(logging.WARNING):
        res = await _scan(hass)
    assert res.status == AI_STATUS_UNREADABLE
    assert res.suggestions == []
    # The reasoning block is not what the user needs to see
    assert res.answer_excerpt == "Alle Artikel sind verschieden, nichts zu tun."
    assert "held no JSON list" in caplog.text


async def test_long_unreadable_answer_is_cut(hass: HomeAssistant) -> None:
    _register_ai(hass, "x" * 5000)
    res = await _scan(hass)
    assert res.status == AI_STATUS_UNREADABLE
    assert len(res.answer_excerpt) <= MAX_ANSWER_EXCERPT + 2
    assert res.answer_excerpt.endswith("…")


@pytest.mark.parametrize("answer", [None, "", "   "])
async def test_empty_answer_is_reported_empty(hass: HomeAssistant, answer: Any) -> None:
    _register_ai(hass, answer)
    res = await _scan(hass)
    assert res.status == AI_STATUS_EMPTY
    assert res.answer_excerpt == ""


async def test_names_instead_of_keys_are_accepted(hass: HomeAssistant) -> None:
    _register_ai(
        hass,
        '[{"source_key":"Spüli","target_key":"spülmittel","reason":"Abkürzung"}]',
    )
    res = await _scan(hass)
    assert res.status == AI_STATUS_OK
    assert [(s["source_key"], s["target_key"]) for s in res.suggestions] == [
        ("spüli", "spülmittel")
    ]
    assert res.discarded == []
    assert res.answer_excerpt == ""


async def test_unusable_suggestions_are_listed_not_hidden(hass: HomeAssistant) -> None:
    _register_ai(
        hass,
        "["
        '{"source_key":"Bio Bananen","target_key":"Bananen"},'
        '{"source_key":"gibts_nicht","target_key":"spülmittel"},'
        '{"source_key":"spüli"},'
        '"kaputt"'
        "]",
    )
    res = await _scan(hass)
    assert res.status == AI_STATUS_OK
    assert res.suggestions == []
    assert res.proposed == 4
    assert [d["why"] for d in res.discarded] == ["same", "unknown", "invalid", "invalid"]
    assert res.discarded[0] == {"source": "Bio Bananen", "target": "Bananen", "why": "same"}
    # Nothing usable came back: the panel shows what the AI said
    assert res.answer_excerpt.startswith('[{"source_key":"Bio Bananen"')


async def test_usable_and_unusable_mixed(hass: HomeAssistant) -> None:
    _register_ai(
        hass,
        '[{"source_key":"spüli","target_key":"spülmittel"},'
        '{"source_key":"spülmittel","target_key":"spüli"},'
        '{"source_key":"milch","target_key":"spülmittel"}]',
    )
    res = await _scan(hass)
    assert len(res.suggestions) == 1  # the reversed pair is the same merge
    assert [d["why"] for d in res.discarded] == ["unknown"]
    assert res.answer_excerpt == ""


async def test_conversation_agent_error_is_raised(hass: HomeAssistant) -> None:
    async def _process(call: ServiceCall) -> dict[str, Any]:
        return {
            "response": {
                "response_type": "error",
                "speech": {"plain": {"speech": "Modell nicht geladen"}},
                "data": {"code": "unknown"},
            }
        }

    hass.services.async_register(
        "conversation", "process", _process, supports_response=SupportsResponse.ONLY
    )
    with pytest.raises(ValueError, match="Modell nicht geladen"):
        await async_suggest_ai_merges(
            hass,
            ai_entity_id="conversation.ollama",
            forecasts=_PRODUCTS,  # type: ignore[arg-type]
            language="de",
        )


async def test_conversation_answer_without_speech_is_empty(hass: HomeAssistant) -> None:
    async def _process(call: ServiceCall) -> dict[str, Any]:
        return {"response": {"response_type": "action_done", "speech": {"plain": None}}}

    hass.services.async_register(
        "conversation", "process", _process, supports_response=SupportsResponse.ONLY
    )
    res = await async_suggest_ai_merges(
        hass,
        ai_entity_id="conversation.ollama",
        forecasts=_PRODUCTS,  # type: ignore[arg-type]
        language="de",
    )
    assert res.status == AI_STATUS_EMPTY


# ---- background runner -------------------------------------------------------


def _runner(hass: HomeAssistant) -> AiScanRunner:
    entry = MockConfigEntry(domain=DOMAIN, title="Wocheneinkauf")
    entry.add_to_hass(hass)
    return AiScanRunner(hass, entry)


async def test_runner_keeps_outcome_after_the_scan(hass: HomeAssistant) -> None:
    _register_ai(hass, '[{"source_key":"spüli","target_key":"spülmittel"}]')
    runner = _runner(hass)
    job = runner.async_start(
        ai_entity_id="ai_task.ollama_lokal", forecasts=_PRODUCTS, language="de"  # type: ignore[arg-type]
    )
    assert job["sent"] == 3
    await hass.async_block_till_done(wait_background_tasks=True)

    out = runner.serialize(_PRODUCTS)  # type: ignore[arg-type]
    assert out is not None
    assert out["state"] == "done"
    assert out["finished_at"]
    assert [s["source_key"] for s in out["result"]["suggestions"]] == ["spüli"]
    assert out["auto_merged"][0]["ignored_words"] == ["Bio"]

    # Merged away: the suggestion disappears from the kept outcome
    without_source = [f for f in _PRODUCTS if f.item_key != "spüli"]
    assert runner.serialize(without_source)["result"]["suggestions"] == []  # type: ignore[arg-type,index]
    # Dismissed: hidden as well
    runner.async_dismiss("spüli", "spülmittel")
    assert runner.serialize(_PRODUCTS)["result"]["suggestions"] == []  # type: ignore[arg-type,index]


async def test_runner_does_not_start_twice(hass: HomeAssistant) -> None:
    release = asyncio.Event()
    calls: list[ServiceCall] = []

    async def _held(call: ServiceCall) -> dict[str, Any]:
        calls.append(call)
        await release.wait()
        return {"data": "[]"}

    hass.services.async_register(
        "ai_task", "generate_data", _held, supports_response=SupportsResponse.ONLY
    )
    runner = _runner(hass)
    first = runner.async_start(
        ai_entity_id="ai_task.ollama_lokal", forecasts=_PRODUCTS, language="de"  # type: ignore[arg-type]
    )
    await asyncio.sleep(0)
    assert runner.running
    assert runner.serialize(_PRODUCTS)["state"] == "running"  # type: ignore[arg-type,index]
    second = runner.async_start(
        ai_entity_id="ai_task.ollama_lokal", forecasts=_PRODUCTS, language="de"  # type: ignore[arg-type]
    )
    assert second is first
    release.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(calls) == 1
    assert not runner.running


async def test_runner_logs_and_keeps_ai_errors(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    async def _process(call: ServiceCall) -> dict[str, Any]:
        return {
            "response": {
                "response_type": "error",
                "speech": {"plain": {"speech": "Modell nicht geladen"}},
            }
        }

    hass.services.async_register(
        "conversation", "process", _process, supports_response=SupportsResponse.ONLY
    )
    runner = _runner(hass)
    with caplog.at_level(logging.ERROR):
        runner.async_start(
            ai_entity_id="conversation.ollama", forecasts=_PRODUCTS, language="de"  # type: ignore[arg-type]
        )
        await hass.async_block_till_done(wait_background_tasks=True)
    out = runner.serialize(_PRODUCTS)  # type: ignore[arg-type]
    assert out is not None
    assert out["state"] == "error"
    assert out["error_code"] == "ai_error"
    assert "Modell nicht geladen" in out["error"]
    assert "AI scan of 'Wocheneinkauf' with conversation.ollama failed" in caplog.text
    assert "Modell nicht geladen" in caplog.text


async def test_runner_gives_up_after_timeout(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ai_assist, "AI_SCAN_TIMEOUT_S", 0.05)

    async def _slow(call: ServiceCall) -> dict[str, Any]:
        await asyncio.sleep(5)
        return {"data": "[]"}

    hass.services.async_register(
        "ai_task", "generate_data", _slow, supports_response=SupportsResponse.ONLY
    )
    runner = _runner(hass)
    with caplog.at_level(logging.ERROR):
        runner.async_start(
            ai_entity_id="ai_task.ollama_lokal", forecasts=_PRODUCTS, language="de"  # type: ignore[arg-type]
        )
        await hass.async_block_till_done(wait_background_tasks=True)
    out = runner.serialize(_PRODUCTS)  # type: ignore[arg-type]
    assert out is not None
    assert out["state"] == "error"
    assert out["error_code"] == "timeout"
    assert "failed: No answer within" in caplog.text


async def test_runner_logs_success(hass: HomeAssistant, caplog: pytest.LogCaptureFixture) -> None:
    _register_ai(hass, "[]")
    runner = _runner(hass)
    with caplog.at_level(logging.INFO):
        runner.async_start(
            ai_entity_id="ai_task.ollama_lokal", forecasts=_PRODUCTS, language="de"  # type: ignore[arg-type]
        )
        await hass.async_block_till_done(wait_background_tasks=True)
    assert "AI scan of 'Wocheneinkauf' with ai_task.ollama_lokal finished after" in caplog.text
