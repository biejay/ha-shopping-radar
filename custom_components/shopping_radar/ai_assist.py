"""Optional on-demand Local-AI helper using Home Assistant AI Task / Conversation entities."""

from __future__ import annotations

import json
import re
from typing import Any

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant

from .forecast import ItemForecast

_RE_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_RE_CODE_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)

MAX_AI_PRODUCTS = 150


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


def extract_json_array(raw_output: Any) -> list[dict[str, Any]]:
    """Robustly extract a JSON list of suggestion dicts from local LLM output."""
    if isinstance(raw_output, list):
        return [x for x in raw_output if isinstance(x, dict)]
    if isinstance(raw_output, dict):
        inner = raw_output.get("suggestions") or raw_output.get("merges") or raw_output.get("items")
        if isinstance(inner, list):
            return [x for x in inner if isinstance(x, dict)]
        return []

    text = str(raw_output or "").strip()
    if not text:
        return []

    # Strip reasoning blocks (<think>...</think>) emitted by local reasoning models
    text = _RE_THINK_BLOCK.sub("", text).strip()

    fence_match = _RE_CODE_FENCE.search(text)
    if fence_match:
        text = fence_match.group(1).strip()

    # Try direct JSON parse first
    for candidate in (text,):
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, list):
                return [x for x in parsed if isinstance(x, dict)]
            if isinstance(parsed, dict):
                for key in ("suggestions", "merges", "items", "data"):
                    if isinstance(parsed.get(key), list):
                        return [x for x in parsed[key] if isinstance(x, dict)]
        except ValueError:
            pass

    # Fallback: locate outermost [...] bracket span
    start = text.find("[")
    end = text.rfind("]")
    if start != -1 and end > start:
        try:
            parsed = json.loads(text[start : end + 1])
            if isinstance(parsed, list):
                return [x for x in parsed if isinstance(x, dict)]
        except ValueError:
            pass

    return []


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
) -> list[dict[str, str]]:
    """Query a linked Home Assistant ai_task.* or conversation.* entity for merge suggestions."""
    entity_id = (ai_entity_id or "").strip()
    if not entity_id:
        raise ValueError("No AI entity selected.")

    active_forecasts = [f for f in forecasts if not f.ignored][:MAX_AI_PRODUCTS]
    if len(active_forecasts) < 2:
        return []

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
            raw_answer = (
                resp.get("response", {})
                .get("speech", {})
                .get("plain", {})
                .get("speech")
            )
    else:
        raise ValueError("AI entity must be an 'ai_task.*' or 'conversation.*' entity.")

    parsed_list = extract_json_array(raw_answer)
    validated: list[dict[str, str]] = []
    seen_pairs: set[frozenset[str]] = set()

    for item in parsed_list:
        src = str(item.get("source_key") or "").strip()
        dst = str(item.get("target_key") or "").strip()
        if not src or not dst or src == dst:
            continue
        if src not in by_key or dst not in by_key:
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

    return validated
