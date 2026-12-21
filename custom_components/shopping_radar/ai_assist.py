"""Optional on-demand Local-AI helper using Home Assistant AI Task / Conversation entities."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
import uuid
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util

from .const import SIGNAL_UPDATED
from .forecast import ItemForecast

_LOGGER = logging.getLogger(__name__)

_RE_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_RE_CODE_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)

MAX_AI_PRODUCTS = 150
MAX_ANSWER_EXCERPT = 400
MAX_DISCARDED = 20
# A small local model needs minutes for a long list; give up after this.
AI_SCAN_TIMEOUT_S = 600

# Outcome of one AI run, shown as-is in the panel.
AI_STATUS_OK = "ok"  # answer was a readable JSON list (possibly empty)
AI_STATUS_TOO_FEW = "too_few"  # fewer than two products: the AI was not asked
AI_STATUS_EMPTY = "empty"  # the AI answered with nothing usable at all
AI_STATUS_UNREADABLE = "unreadable"  # an answer came back but no JSON list in it


@dataclass
class AiMergeResult:
    """What one AI merge scan produced, including why nothing came out of it."""

    status: str
    sent: int = 0
    suggestions: list[dict[str, str]] = field(default_factory=list)
    proposed: int = 0
    discarded: list[dict[str, str]] = field(default_factory=list)
    answer_excerpt: str = ""
    duration_s: float | None = None

    def as_dict(self) -> dict[str, Any]:
        """Serialize for the websocket result."""
        return asdict(self)


def list_available_ai_agents(hass: HomeAssistant) -> list[dict[str, str]]:
    """Return available Home Assistant ai_task.* and LLM conversation.* entities."""
    agents: list[dict[str, str]] = []

    for state in hass.states.async_all("ai_task"):
        if state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            continue
        agents.append(
            {
                "entity_id": state.entity_id,
                "name": f"{state.name or state.entity_id} (AI Task)",
                "kind": "ai_task",
            }
        )

    for state in hass.states.async_all("conversation"):
        # Skip built-in rule-based Assist parser; we only want linked LLM agents (e.g. Ollama)
        if state.entity_id == "conversation.home_assistant":
            continue
        if state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            continue
        agents.append(
            {
                "entity_id": state.entity_id,
                "name": f"{state.name or state.entity_id} (Conversation)",
                "kind": "conversation",
            }
        )

    return agents


_LIST_KEYS = ("suggestions", "merges", "items", "data")


def _list_from_dict(obj: dict[str, Any]) -> list[Any] | None:
    for key in _LIST_KEYS:
        if isinstance(obj.get(key), list):
            return obj[key]
    return None


def parse_ai_answer(raw_output: Any) -> tuple[list[Any], bool]:
    """Find the JSON list in local LLM output.

    Returns (entries, readable). readable is False when the answer held no JSON
    list at all, so the caller can tell "the AI found nothing" apart from
    "the AI answered something we could not read".
    """
    if isinstance(raw_output, list):
        return raw_output, True
    if isinstance(raw_output, dict):
        inner = _list_from_dict(raw_output)
        return (inner, True) if inner is not None else ([], False)

    text = str(raw_output or "").strip()
    # Strip reasoning blocks (<think>...</think>) emitted by local reasoning models
    text = _RE_THINK_BLOCK.sub("", text).strip()
    if not text:
        return [], False

    fence_match = _RE_CODE_FENCE.search(text)
    if fence_match:
        text = fence_match.group(1).strip()

    try:
        parsed = json.loads(text)
    except ValueError:
        parsed = None
    if isinstance(parsed, list):
        return parsed, True
    if isinstance(parsed, dict):
        inner = _list_from_dict(parsed)
        if inner is not None:
            return inner, True

    # Fallback: locate outermost [...] bracket span
    start = text.find("[")
    end = text.rfind("]")
    if start != -1 and end > start:
        try:
            parsed = json.loads(text[start : end + 1])
        except ValueError:
            parsed = None
        if isinstance(parsed, list):
            return parsed, True

    return [], False


def extract_json_array(raw_output: Any) -> list[dict[str, Any]]:
    """Robustly extract a JSON list of suggestion dicts from local LLM output."""
    entries, _readable = parse_ai_answer(raw_output)
    return [x for x in entries if isinstance(x, dict)]


def _answer_excerpt(raw_output: Any) -> str:
    """Start of the AI answer as text, for showing what came back."""
    if raw_output is None:
        return ""
    if isinstance(raw_output, (dict, list)):
        try:
            text = json.dumps(raw_output, ensure_ascii=False)
        except (TypeError, ValueError):
            text = str(raw_output)
    else:
        text = str(raw_output)
    cleaned = _RE_THINK_BLOCK.sub("", text).strip()
    text = cleaned or text.strip()
    if len(text) > MAX_ANSWER_EXCERPT:
        return text[:MAX_ANSWER_EXCERPT].rstrip() + " …"
    return text


def _build_ai_prompt(items_payload: list[dict[str, Any]], is_de: bool) -> str:
    items_json = json.dumps(items_payload, ensure_ascii=False)
    if is_de:
        return (
            "Du hilfst beim Aufräumen einer Einkaufsliste in Home Assistant. "
            "Unten folgt eine JSON-Liste gelernter Produkte mit `key`, `name` und `variants`.\n"
            "Finde NUR Paare, die eindeutig denselben Alltagsartikel meinen "
            "(z. B. Tippfehler, Abkürzungen, Synonyme oder Varianten wie 'Spüli'/'Spülmittel', "
            "'Vollmilch' und 'Frische Vollmilch').\n"
            "WICHTIG: Fasse NIEMALS bewusst unterschiedliche Sorten zusammen "
            "(NICHT vegan mit nicht-vegan, NICHT laktosefrei mit normal, NICHT hell mit dunkel, "
            "NICHT unterschiedliche Fettstufen oder verschiedene Obst-/Gemüsesorten).\n"
            "Wenn nichts zusammengefasst werden sollte, antworte mit `[]`.\n"
            "Antworte AUSSCHLIESSLICH mit einem validen JSON-Array ohne Markdown im Format:\n"
            '[{"source_key":"<wird_aufgeloest>","target_key":"<bleibt_bestehen>",'
            '"suggested_name":"<Anzeigename>","reason":"<kurze Begründung auf Deutsch>"}]\n\n'
            f"Produkte:\n{items_json}"
        )
    return (
        "You help clean up a Home Assistant grocery list. "
        "Below is a JSON list of tracked products with `key`, `name`, and `variants`.\n"
        "Identify ONLY pairs that clearly refer to the exact same grocery product "
        "(typos, abbreviations, or synonyms).\n"
        "IMPORTANT: NEVER merge intentionally distinct varieties "
        "(do NOT merge vegan with regular, lactose-free with regular, dark with white, "
        "or different fat percentages).\n"
        "If no merges are appropriate, reply with `[]`.\n"
        "Reply EXCLUSIVELY with a valid JSON array (no extra prose) in this format:\n"
        '[{"source_key":"<key_to_merge>","target_key":"<key_to_keep>",'
        '"suggested_name":"<clean display name>","reason":"<short explanation>"}]\n\n'
        f"Products:\n{items_json}"
    )


async def async_suggest_ai_merges(
    hass: HomeAssistant,
    *,
    ai_entity_id: str,
    forecasts: list[ItemForecast],
    language: str = "de",
) -> AiMergeResult:
    """Query a linked Home Assistant ai_task.* or conversation.* entity for merge suggestions."""
    entity_id = (ai_entity_id or "").strip()
    if not entity_id:
        raise ValueError("No AI entity selected.")

    active_forecasts = [f for f in forecasts if not f.ignored][:MAX_AI_PRODUCTS]
    if len(active_forecasts) < 2:
        return AiMergeResult(status=AI_STATUS_TOO_FEW, sent=len(active_forecasts))

    by_key = {f.item_key: f for f in active_forecasts}
    items_payload = [
        {
            "key": f.item_key,
            "name": f.display_name,
            "variants": f.raw_variants[:5],
            "buys": f.total_purchases,
        }
        for f in active_forecasts
    ]
    is_de = (language or "en").lower().startswith("de")
    prompt = _build_ai_prompt(items_payload, is_de=is_de)

    raw_answer: Any = None
    started = time.monotonic()
    if entity_id.startswith("ai_task."):
        if not hass.services.has_service("ai_task", "generate_data"):
            raise ValueError("Home Assistant service 'ai_task.generate_data' is not available.")
        resp = await hass.services.async_call(
            "ai_task",
            "generate_data",
            {
                "task_name": "Shopping Radar Artikel-Gruppierung",
                "entity_id": entity_id,
                "instructions": prompt,
            },
            blocking=True,
            return_response=True,
        )
        if isinstance(resp, dict):
            raw_answer = resp.get("data")
    elif entity_id.startswith("conversation."):
        if not hass.services.has_service("conversation", "process"):
            raise ValueError("Home Assistant service 'conversation.process' is not available.")
        resp = await hass.services.async_call(
            "conversation",
            "process",
            {
                "text": prompt,
                "agent_id": entity_id,
                "language": "de" if is_de else "en",
            },
            blocking=True,
            return_response=True,
        )
        if isinstance(resp, dict):
            response = resp.get("response") or {}
            raw_answer = ((response.get("speech") or {}).get("plain") or {}).get("speech")
            if response.get("response_type") == "error":
                # The agent itself reported a failure; its speech is the error text.
                raise ValueError(f"AI agent error: {raw_answer or 'unknown error'}")
    else:
        raise ValueError("AI entity must be an 'ai_task.*' or 'conversation.*' entity.")
    duration_s = round(time.monotonic() - started, 1)

    entries, readable = parse_ai_answer(raw_answer)
    if not readable:
        excerpt = _answer_excerpt(raw_answer)
        _LOGGER.warning(
            "AI answer from %s held no JSON list, nothing was merged. Answer started with: %s",
            entity_id,
            excerpt or "(empty)",
        )
        return AiMergeResult(
            status=AI_STATUS_UNREADABLE if excerpt else AI_STATUS_EMPTY,
            sent=len(active_forecasts),
            answer_excerpt=excerpt,
            duration_s=duration_s,
        )

    # The AI should answer with keys, but small models often use the product
    # name or a spelling variant instead: accept those too.
    by_label: dict[str, str] = {}
    for f in active_forecasts:
        for label in (f.item_key, f.display_name, *f.raw_variants):
            by_label.setdefault(str(label).strip().casefold(), f.item_key)

    def _resolve(value: str) -> str | None:
        if value in by_key:
            return value
        return by_label.get(value.casefold())

    validated: list[dict[str, str]] = []
    discarded: list[dict[str, str]] = []
    seen_pairs: set[frozenset[str]] = set()

    def _discard(src_label: str, dst_label: str, why: str) -> None:
        if len(discarded) < MAX_DISCARDED:
            discarded.append({"source": src_label[:80], "target": dst_label[:80], "why": why})

    for item in entries:
        if not isinstance(item, dict):
            _discard("", "", "invalid")
            continue
        src_label = str(item.get("source_key") or "").strip()
        dst_label = str(item.get("target_key") or "").strip()
        if not src_label or not dst_label:
            _discard(src_label, dst_label, "invalid")
            continue
        src = _resolve(src_label)
        dst = _resolve(dst_label)
        if src is None or dst is None:
            _discard(src_label, dst_label, "unknown")
            continue
        if src == dst:
            # e.g. "Bio Bananen" -> "Bananen": both are already one product
            _discard(src_label, dst_label, "same")
            continue
        pair = frozenset((src, dst))
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)

        src_fc = by_key[src]
        dst_fc = by_key[dst]
        sug_name = str(item.get("suggested_name") or dst_fc.display_name).strip()[:120]
        reason = str(item.get("reason") or "").strip()[:240]
        validated.append(
            {
                "source_key": src,
                "source_name": src_fc.display_name,
                "target_key": dst,
                "target_name": dst_fc.display_name,
                "suggested_name": sug_name or dst_fc.display_name,
                "reason": reason,
            }
        )

    return AiMergeResult(
        status=AI_STATUS_OK,
        sent=len(active_forecasts),
        suggestions=validated,
        proposed=len(entries),
        discarded=discarded,
        # Everything the AI proposed was unusable: show what it said.
        answer_excerpt=_answer_excerpt(raw_answer) if entries and not validated else "",
        duration_s=duration_s,
    )


def auto_merged_products(forecasts: Sequence[ItemForecast]) -> list[dict[str, Any]]:
    """Products that already combine several spellings without any AI help."""
    return [
        {
            "item_key": f.item_key,
            "display_name": f.display_name,
            "variants": list(f.raw_variants),
            "ignored_words": sorted({w for ws in f.variant_notes.values() for w in ws}),
        }
        for f in forecasts
        if not f.ignored and len(f.raw_variants) > 1
    ]


class AiScanRunner:
    """Runs the AI merge scan of one list in the background and keeps its outcome.

    On a small local model a scan takes minutes. The panel only starts it and then
    reads the outcome from the list state, so a dropped connection, a locked phone
    or a closed page no longer loses the result. The outcome stays until the next
    scan (in memory only; a Home Assistant restart clears it).
    """

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self._hass = hass
        self._entry = entry
        self.job: dict[str, Any] | None = None
        self._dismissed: set[tuple[str, str]] = set()

    @property
    def running(self) -> bool:
        return bool(self.job and self.job["state"] == "running")

    @callback
    def _notify(self) -> None:
        async_dispatcher_send(self._hass, SIGNAL_UPDATED, self._entry.entry_id)

    @callback
    def async_start(
        self,
        *,
        ai_entity_id: str,
        forecasts: Sequence[ItemForecast],
        language: str,
    ) -> dict[str, Any]:
        """Start a scan unless one is already running; return the current job."""
        if self.running:
            assert self.job is not None
            return self.job
        active = [f for f in forecasts if not f.ignored]
        job: dict[str, Any] = {
            "id": uuid.uuid4().hex[:10],
            "state": "running",
            "ai_entity_id": ai_entity_id,
            "started_at": dt_util.utcnow().isoformat(),
            "finished_at": None,
            "checked": len(active),
            "sent": min(len(active), MAX_AI_PRODUCTS),
            "result": None,
            "error": None,
            "error_code": None,
        }
        self.job = job
        self._dismissed = set()
        self._entry.async_create_background_task(
            self._hass,
            self._async_run(job, list(forecasts), language),
            name=f"shopping_radar_ai_scan_{self._entry.entry_id}",
        )
        self._notify()
        return job

    async def _async_run(
        self, job: dict[str, Any], forecasts: list[ItemForecast], language: str
    ) -> None:
        ai_entity_id = job["ai_entity_id"]
        title = self._entry.title
        result: AiMergeResult | None = None
        error: str | None = None
        error_code: str | None = None
        try:
            async with asyncio.timeout(AI_SCAN_TIMEOUT_S):
                result = await async_suggest_ai_merges(
                    self._hass,
                    ai_entity_id=ai_entity_id,
                    forecasts=forecasts,
                    language=language,
                )
        except TimeoutError:
            error_code = "timeout"
            error = f"No answer within {AI_SCAN_TIMEOUT_S // 60} minutes"
            _LOGGER.error("AI scan of '%s' with %s failed: %s", title, ai_entity_id, error)
        except (ValueError, HomeAssistantError) as err:
            error_code = "ai_error"
            error = str(err) or type(err).__name__
            _LOGGER.error("AI scan of '%s' with %s failed: %s", title, ai_entity_id, error)
        except Exception as err:  # noqa: BLE001
            error_code = "unexpected"
            error = str(err) or type(err).__name__
            _LOGGER.exception("AI scan of '%s' with %s failed unexpectedly", title, ai_entity_id)
        else:
            _LOGGER.info(
                "AI scan of '%s' with %s finished after %s s: %s, %d of %d products sent, "
                "%d suggestions, %d discarded",
                title,
                ai_entity_id,
                result.duration_s,
                result.status,
                result.sent,
                job["checked"],
                len(result.suggestions),
                len(result.discarded),
            )

        if self.job is not job:
            return
        job["state"] = "error" if error_code else "done"
        job["finished_at"] = dt_util.utcnow().isoformat()
        job["result"] = result.as_dict() if result is not None else None
        job["error"] = error
        job["error_code"] = error_code
        self._notify()

    @callback
    def async_dismiss(self, source_key: str, target_key: str) -> None:
        """Hide one suggestion of the current outcome."""
        self._dismissed.add((source_key, target_key))
        self._notify()

    def serialize(self, forecasts: Sequence[ItemForecast]) -> dict[str, Any] | None:
        """Current job for the panel; suggestions already merged or dismissed are left out."""
        if self.job is None:
            return None
        out = dict(self.job)
        if out["result"] is not None:
            keys = {f.item_key for f in forecasts if not f.ignored}
            res = dict(out["result"])
            res["suggestions"] = [
                s
                for s in res["suggestions"]
                if s["source_key"] in keys
                and s["target_key"] in keys
                and (s["source_key"], s["target_key"]) not in self._dismissed
            ]
            out["result"] = res
        out["auto_merged"] = auto_merged_products(forecasts)
        return out
