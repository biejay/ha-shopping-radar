"""Tests for the AI merge scan: every outcome must be visible, never a silent "nothing found"."""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from typing import Any

import pytest
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.shopping_radar import ai_assist
from custom_components.shopping_radar.ai_assist import (
    AI_STATUS_EMPTY,
    AI_STATUS_NO_GROUPS,
    AI_STATUS_OK,
    AI_STATUS_TOO_FEW,
    AI_STATUS_UNREADABLE,
    MAX_ANSWER_EXCERPT,
    AiScanRunner,
    async_run_ai_scan,
    async_suggest_ai_merges,
    extract_json_array,
    parse_ai_answer,
    plan_ai_scan,
)
from custom_components.shopping_radar.const import DOMAIN
from custom_components.shopping_radar.store import ShoppingRadarStore


@dataclass
class _Fc:
    """The few ItemForecast fields the AI scan reads."""

    item_key: str
    display_name: str
    raw_variants: list[str] = field(default_factory=list)
    total_purchases: int = 3
    ignored: bool = False
    variant_notes: dict[str, list[str]] = field(default_factory=dict)

    @property
    def auto_variants(self) -> list[str]:
        return self.raw_variants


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
        # One broken entry no longer loses the whole answer
        ('[{"gleich":["a","b]","name":"a"},{"gleich":["c","d"],"name":"c"}]', True, 1),
        ('[{"source_key":"a","target_key":"b"}, {kaputt}]', True, 1),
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
    return AiScanRunner(hass, entry, ShoppingRadarStore(hass, entry.entry_id))


async def test_runner_keeps_outcome_after_the_scan(hass: HomeAssistant) -> None:
    _register_ai(hass, '[{"source_key":"spüli","target_key":"spülmittel"}]')
    runner = _runner(hass)
    job = runner.async_start(
        ai_entity_id="ai_task.ollama_lokal", forecasts=_PRODUCTS, language="de"  # type: ignore[arg-type]
    )
    assert job["checked"] == 3
    await hass.async_block_till_done(wait_background_tasks=True)

    out = runner.serialize(_PRODUCTS)  # type: ignore[arg-type]
    assert out is not None
    assert out["state"] == "done"
    assert out["finished_at"]
    # A short list goes to the AI whole, in one round
    assert (out["sent"], out["grouped"], out["rounds"], out["round"]) == (3, False, 1, 1)
    assert out["result"]["rounds_done"] == 1
    assert [s["source_key"] for s in out["result"]["suggestions"]] == ["spüli"]
    assert out["auto_merged"][0]["ignored_words"] == ["Bio"]

    # Merged away: the suggestion disappears from the kept outcome
    without_source = [f for f in _PRODUCTS if f.item_key != "spüli"]
    assert runner.serialize(without_source)["result"]["suggestions"] == []  # type: ignore[arg-type,index]
    # Dismissed: hidden as well
    runner.async_dismiss("spüli", "spülmittel")
    assert runner.serialize(_PRODUCTS)["result"]["suggestions"] == []  # type: ignore[arg-type,index]


async def test_dismissed_suggestion_stays_hidden_in_the_next_scan(hass: HomeAssistant) -> None:
    """Turning a suggestion down is an answer: the next scan must not ask again."""
    _register_ai(hass, '[{"source_key":"spüli","target_key":"spülmittel"}]')
    runner = _runner(hass)

    async def _scan() -> dict[str, Any]:
        runner.async_start(
            ai_entity_id="ai_task.ollama_lokal", forecasts=_PRODUCTS, language="de"  # type: ignore[arg-type]
        )
        await hass.async_block_till_done(wait_background_tasks=True)
        out = runner.serialize(_PRODUCTS)  # type: ignore[arg-type]
        assert out is not None
        return out["result"]

    first = await _scan()
    assert (len(first["suggestions"]), first["hidden"]) == (1, 0)
    # named the other way round: still the same pair
    runner.async_dismiss("spülmittel", "spüli")
    runner.async_dismiss("spüli", "spülmittel")
    assert runner._store.data["ai_dismissed"] == [["spülmittel", "spüli"]]

    second = await _scan()
    assert (second["suggestions"], second["hidden"]) == ([], 1)

    runner.async_reset_dismissed()
    out = runner.serialize(_PRODUCTS)  # type: ignore[arg-type]
    assert out is not None
    assert (len(out["result"]["suggestions"]), out["result"]["hidden"]) == (1, 0)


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
    monkeypatch.setattr(ai_assist, "AI_ROUND_TIMEOUT_S", 0.05)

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
    assert out["result"] is None  # the first round failed: nothing to keep
    assert "failed: No answer within 1 minutes" in caplog.text


async def test_runner_logs_success(hass: HomeAssistant, caplog: pytest.LogCaptureFixture) -> None:
    _register_ai(hass, "[]")
    runner = _runner(hass)
    with caplog.at_level(logging.INFO):
        runner.async_start(
            ai_entity_id="ai_task.ollama_lokal", forecasts=_PRODUCTS, language="de"  # type: ignore[arg-type]
        )
        await hass.async_block_till_done(wait_background_tasks=True)
    assert "AI scan of 'Wocheneinkauf' with ai_task.ollama_lokal finished after" in caplog.text


# ---- long lists: groups of similar names, sent in rounds ---------------------

# With rounds of 4 products, these 8 products make a long list: three groups of
# similar names in two rounds; the two products without a similar name stay out.
_LONG = [
    _Fc("toilettenpapi xxl", "Toilettenpapier XXL", ["Toilettenpapier XXL"], total_purchases=9),
    _Fc("toilettenpap", "Toilettenpap.", ["Toilettenpap."], total_purchases=1),
    _Fc("nutella", "Nutella", ["Nutella"], total_purchases=20),
    _Fc("soft chunkycook", "Soft ChunkyCook", ["Soft ChunkyCook"], total_purchases=5),
    _Fc("soft chunky co", "Soft Chunky Co", ["Soft Chunky Co"], total_purchases=4),
    _Fc("alpenvollmilchschoko", "Alpenvollmilchschoko", ["Alpenvollmilchschoko"]),
    _Fc("mineralwass still", "Mineralwasser still", ["Mineralwasser still"], total_purchases=2),
    _Fc("wass still", "Wasser still", ["Wasser still"], total_purchases=1),
]


@pytest.fixture
def small_rounds(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ai_assist, "AI_ROUND_SIZE", 4)


def _groups_in(prompt: str) -> list[list[str]]:
    """Product names per group, read back from a group prompt."""
    payload = json.loads(prompt.split("Gruppen:\n", 1)[1])
    return [group["namen"] for group in payload]


def _register_rounds(hass: HomeAssistant, answer_for) -> list[list[list[str]]]:
    """AI mock that answers each round via answer_for(round_no, groups)."""
    seen: list[list[list[str]]] = []

    async def _generate(call: ServiceCall) -> dict[str, Any]:
        groups = _groups_in(call.data["instructions"])
        seen.append(groups)
        return {"data": answer_for(len(seen), groups)}

    hass.services.async_register(
        "ai_task", "generate_data", _generate, supports_response=SupportsResponse.ONLY
    )
    return seen


def _merge_each_group(_round_no: int, groups: list[list[str]]) -> str:
    # Listed least bought first: the most bought product must still be the target.
    return json.dumps(
        [{"gruppe": n, "gleich": list(reversed(g)), "name": g[0]} for n, g in enumerate(groups, 1)]
    )


def test_short_list_is_sent_whole_in_one_round() -> None:
    plan = plan_ai_scan(_PRODUCTS)  # type: ignore[arg-type]
    assert not plan.grouped
    assert plan.checked == plan.sent == 3
    assert len(plan.rounds) == 1


@pytest.mark.usefixtures("small_rounds")
def test_long_list_is_cut_into_rounds_of_similar_names() -> None:
    plan = plan_ai_scan(_LONG)  # type: ignore[arg-type]
    assert plan.grouped
    assert (plan.checked, plan.sent, plan.groups) == (8, 6, 3)
    names = [[[f.display_name for f in g] for g in groups] for groups in plan.rounds]
    # Most bought first; a group is never split across rounds
    assert names == [
        [["Toilettenpapier XXL", "Toilettenpap."], ["Soft ChunkyCook", "Soft Chunky Co"]],
        [["Mineralwasser still", "Wasser still"]],
    ]


@pytest.mark.usefixtures("small_rounds")
async def test_rounds_collect_all_suggestions(hass: HomeAssistant) -> None:
    seen = _register_rounds(hass, _merge_each_group)
    progress: list[tuple[int, int]] = []
    res = await async_run_ai_scan(
        hass,
        ai_entity_id="ai_task.ollama_lokal",
        plan=plan_ai_scan(_LONG),  # type: ignore[arg-type]
        language="de",
        on_round=lambda n, total: progress.append((n, total)),
    )
    assert progress == [(1, 2), (2, 2)]
    assert len(seen) == 2
    assert "nutella" not in json.dumps(seen)
    assert res.status == AI_STATUS_OK
    assert (res.grouped, res.groups, res.rounds, res.rounds_done) == (True, 3, 2, 2)
    assert (res.sent, res.answered) == (6, 6)
    assert [(s["source_key"], s["target_key"]) for s in res.suggestions] == [
        ("toilettenpap", "toilettenpapi xxl"),
        ("soft chunky co", "soft chunkycook"),
        ("wass still", "mineralwass still"),
    ]
    assert res.suggestions[0]["suggested_name"] == "Toilettenpapier XXL"
    assert res.error is None


@pytest.mark.usefixtures("small_rounds")
async def test_suggestion_across_groups_is_discarded(hass: HomeAssistant) -> None:
    def _answer(round_no: int, groups: list[list[str]]) -> str:
        if round_no == 1:
            return json.dumps([{"source_key": groups[0][1], "target_key": groups[1][0]}])
        return "[]"

    _register_rounds(hass, _answer)
    res = await async_run_ai_scan(
        hass, ai_entity_id="ai_task.ollama_lokal", plan=plan_ai_scan(_LONG)  # type: ignore[arg-type]
    )
    assert res.suggestions == []
    assert res.discarded == [
        {"source": "Toilettenpap.", "target": "Soft ChunkyCook", "why": "group"}
    ]


@pytest.mark.usefixtures("small_rounds")
async def test_unreadable_round_is_reported_next_to_readable_ones(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    def _answer(round_no: int, groups: list[list[str]]) -> str:
        return "Ich finde nichts." if round_no == 2 else _merge_each_group(round_no, groups)

    _register_rounds(hass, _answer)
    with caplog.at_level(logging.WARNING):
        res = await async_run_ai_scan(
            hass, ai_entity_id="ai_task.ollama_lokal", plan=plan_ai_scan(_LONG)  # type: ignore[arg-type]
        )
    assert res.status == AI_STATUS_OK
    assert len(res.suggestions) == 2
    assert (res.rounds_done, res.unreadable_rounds) == (2, 1)
    assert (res.sent, res.answered) == (6, 4)
    assert res.unreadable_excerpt == "Ich finde nichts."
    assert "(round 2 of 2) held no JSON list" in caplog.text


@pytest.mark.usefixtures("small_rounds")
async def test_all_rounds_unreadable(hass: HomeAssistant) -> None:
    _register_rounds(hass, lambda _n, _g: "Keine Ahnung.")
    res = await async_run_ai_scan(
        hass, ai_entity_id="ai_task.ollama_lokal", plan=plan_ai_scan(_LONG)  # type: ignore[arg-type]
    )
    assert res.status == AI_STATUS_UNREADABLE
    assert res.answer_excerpt == "Keine Ahnung."
    assert (res.unreadable_rounds, res.unreadable_excerpt) == (0, "")


@pytest.mark.usefixtures("small_rounds")
async def test_failing_later_round_keeps_earlier_suggestions(hass: HomeAssistant) -> None:
    def _answer(round_no: int, groups: list[list[str]]) -> str:
        if round_no == 2:
            raise HomeAssistantError("Ollama nicht erreichbar")
        return _merge_each_group(round_no, groups)

    _register_rounds(hass, _answer)
    res = await async_run_ai_scan(
        hass, ai_entity_id="ai_task.ollama_lokal", plan=plan_ai_scan(_LONG)  # type: ignore[arg-type]
    )
    assert (res.rounds, res.rounds_done) == (2, 1)
    assert len(res.suggestions) == 2
    assert res.error_code == "ai_error"
    assert res.error == "Ollama nicht erreichbar"


@pytest.mark.usefixtures("small_rounds")
async def test_failing_first_round_raises(hass: HomeAssistant) -> None:
    def _answer(_round_no: int, _groups: list[list[str]]) -> str:
        raise HomeAssistantError("Ollama nicht erreichbar")

    _register_rounds(hass, _answer)
    with pytest.raises(HomeAssistantError, match="nicht erreichbar"):
        await async_run_ai_scan(
            hass, ai_entity_id="ai_task.ollama_lokal", plan=plan_ai_scan(_LONG)  # type: ignore[arg-type]
        )


@pytest.mark.usefixtures("small_rounds")
async def test_long_list_without_similar_names_does_not_ask_the_ai(hass: HomeAssistant) -> None:
    calls = _register_ai(hass, "[]")
    distinct = [
        _LONG[2],
        _LONG[5],
        _Fc("gurk", "Gurken"),
        _Fc("kiwi", "Kiwi Gold"),
        _Fc("mang", "Mango"),
    ]
    res = await _scan(hass, distinct)
    assert res.status == AI_STATUS_NO_GROUPS
    assert (res.sent, res.rounds) == (0, 0)
    assert calls == []


@pytest.mark.usefixtures("small_rounds")
async def test_runner_reports_rounds_and_keeps_partial_result(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    def _answer(round_no: int, groups: list[list[str]]) -> str:
        if round_no == 2:
            raise HomeAssistantError("Ollama nicht erreichbar")
        return _merge_each_group(round_no, groups)

    _register_rounds(hass, _answer)
    runner = _runner(hass)
    with caplog.at_level(logging.ERROR):
        runner.async_start(
            ai_entity_id="ai_task.ollama_lokal", forecasts=_LONG, language="de"  # type: ignore[arg-type]
        )
        await hass.async_block_till_done(wait_background_tasks=True)
    out = runner.serialize(_LONG)  # type: ignore[arg-type]
    assert out is not None
    assert out["state"] == "error"
    assert (out["checked"], out["sent"], out["grouped"], out["rounds"], out["round"]) == (
        8,
        6,
        True,
        2,
        2,
    )
    assert out["error"] == "Ollama nicht erreichbar"
    assert len(out["result"]["suggestions"]) == 2
    assert "stopped in round 2 of 2: Ollama nicht erreichbar (2 suggestions" in caplog.text


@pytest.mark.usefixtures("small_rounds")
async def test_runner_logs_rounds_on_success(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    _register_rounds(hass, _merge_each_group)
    runner = _runner(hass)
    with caplog.at_level(logging.INFO):
        runner.async_start(
            ai_entity_id="ai_task.ollama_lokal", forecasts=_LONG, language="de"  # type: ignore[arg-type]
        )
        await hass.async_block_till_done(wait_background_tasks=True)
    assert (
        "6 of 8 products sent in 2 rounds (3 groups of similar names), 3 suggestions"
        in caplog.text
    )


async def test_name_set_is_merged_into_the_most_bought_product(hass: HomeAssistant) -> None:
    products = [
        _Fc("spülmit", "Spülmit.", total_purchases=1),
        _Fc("spülmittel", "Spülmittel", total_purchases=7),
        _Fc("spülm zitron", "Spülm. Zitrone", total_purchases=2),
    ]
    _register_ai(
        hass,
        '[{"gruppe":1,"gleich":["Spülmit.","Spülmittel","spülm."],"name":"Spülmittel"},'
        '{"gruppe":1,"gleich":["Spülm. Zitrone"]}]',
    )
    res = await _scan(hass, products)
    assert [(s["source_key"], s["target_key"], s["suggested_name"]) for s in res.suggestions] == [
        ("spülmit", "spülmittel", "Spülmittel")
    ]
    # an unknown name in the set is listed; a "set" of one name means nothing to merge
    assert [d["why"] for d in res.discarded] == ["unknown"]
    assert res.proposed == 2


async def test_names_copied_without_spaces_are_found(hass: HomeAssistant) -> None:
    products = [
        _Fc("müller milchr kirsch", "Müller Milchr.Kirsch", total_purchases=5),
        _Fc("müller milchr kir", "Müller Milchr. Kir.", total_purchases=1),
    ]
    _register_ai(hass, '[{"gleich":["MüllerMilchr.Kirsch","MüllerMilchr.Kir."]}]')
    res = await _scan(hass, products)
    assert [s["source_key"] for s in res.suggestions] == ["müller milchr kir"]
    assert res.discarded == []


async def test_different_varieties_are_never_suggested(hass: HomeAssistant) -> None:
    products = [
        _Fc("joghurt mild 1,5%", "Joghurt mild 1,5%"),
        _Fc("joghurt mild 3,5%", "Joghurt mild 3,5%"),
        _Fc("rostbratwurst", "Mini Rostbratwurst"),
        _Fc("vegan rostbratwürst", "Vegan.Rostbratwürst."),
    ]
    _register_ai(
        hass,
        '[{"source_key":"Joghurt mild 1,5%","target_key":"Joghurt mild 3,5%"},'
        '{"gleich":["Mini Rostbratwurst","Vegan.Rostbratwürst."]}]',
    )
    res = await _scan(hass, products)
    assert res.suggestions == []
    assert [d["why"] for d in res.discarded] == ["variety", "variety"]


async def test_pairs_the_ai_itself_declines_are_skipped(hass: HomeAssistant) -> None:
    _register_ai(
        hass,
        '[{"source_key":"spüli","target_key":"spülmittel","reason":"Abkürzung"},'
        '{"source_key":"Bananen","target_key":"spüli",'
        '"reason":"Verschiedene Produkte, keine Zusammenführung."}]',
    )
    res = await _scan(hass)
    assert [s["source_key"] for s in res.suggestions] == ["spüli"]
    assert res.proposed == 1
    assert res.discarded == []


async def test_name_set_with_two_varieties_keeps_the_fitting_pair(hass: HomeAssistant) -> None:
    products = [
        _Fc("tortelloni tom mozz", "Tortelloni Tom-Mozz.", total_purchases=4),
        _Fc("tort ricotta spinat", "Tort. Ricotta-Spinat", total_purchases=2),
        _Fc("tortelloniricott sp", "TortelloniRicott-Sp.", total_purchases=1),
    ]
    _register_ai(
        hass,
        '[{"gleich":["Tortelloni Tom-Mozz.","Tort. Ricotta-Spinat","TortelloniRicott-Sp."],'
        '"name":"Tortelloni"}]',
    )
    res = await _scan(hass, products)
    assert [(s["source_key"], s["target_key"], s["suggested_name"]) for s in res.suggestions] == [
        ("tortelloniricott sp", "tort ricotta spinat", "Tort. Ricotta-Spinat")
    ]
    assert res.discarded == [
        {"source": "Tort. Ricotta-Spinat", "target": "Tortelloni Tom-Mozz.", "why": "variety"}
    ]


async def test_too_general_ai_name_keeps_the_target_name(hass: HomeAssistant) -> None:
    products = [
        _Fc("müller milchr kirsch", "Müller Milchr.Kirsch", total_purchases=5),
        _Fc("müller milchr kir", "Müller Milchr. Kir.", total_purchases=1),
    ]
    _register_ai(hass, '[{"gleich":["Müller Milchr.Kirsch","Müller Milchr. Kir."],"name":"Milch"}]')
    res = await _scan(hass, products)
    assert [(s["source_key"], s["suggested_name"]) for s in res.suggestions] == [
        ("müller milchr kir", "Müller Milchr.Kirsch")
    ]
