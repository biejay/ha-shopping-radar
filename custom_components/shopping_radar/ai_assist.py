"""Optional on-demand Local-AI helper using Home Assistant AI Task / Conversation entities."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
import uuid
from collections.abc import Callable, Sequence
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
from .name_groups import different_variety, name_fits, similar_name_groups
from .store import MAX_AI_DISMISSED, ShoppingRadarStore

_LOGGER = logging.getLogger(__name__)

_RE_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_RE_CODE_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)
_RE_FLAT_OBJECT = re.compile(r"\{[^{}]*\}")
# Keys an answer entry has: a merge pair, or a set of names that are the same product.
_PAIR_KEYS = (("source_key", "source"), ("target_key", "target"))
_SET_KEYS = ("gleich", "same", "names")
_ENTRY_KEYS = {"source_key", "target_key", "source", "target", *_SET_KEYS}
# A pair whose own reason says "do not merge" is a decision against, not a suggestion.
_RE_DECLINED = re.compile(
    r"\b(?:keine?|nicht)\b[^.]{0,30}?zusammen(?:f(?:ü|ue)hr|fass|gef(?:ü|ue)hrt|gefasst)"
    r"|\bno merge|\b(?:do|should|must) not (?:be )?merge|\bnot (?:be )?merged"
    r"|\bnot the same\b",
    re.IGNORECASE,
)

# Lists up to this size go to the AI whole, in one round. Longer lists are cut
# into groups of similar names (see name_groups) and sent in rounds of at most
# this many products: a small local model reads short lists far better.
AI_ROUND_SIZE = 50
MAX_ANSWER_EXCERPT = 400
MAX_DISCARDED = 20
# A small local model needs a while per round; give up on a round after this.
AI_ROUND_TIMEOUT_S = 300

# Outcome of one AI run, shown as-is in the panel.
AI_STATUS_OK = "ok"  # at least one round answered with a readable JSON list
AI_STATUS_TOO_FEW = "too_few"  # fewer than two products: the AI was not asked
AI_STATUS_NO_GROUPS = "no_groups"  # long list without similar names: the AI was not asked
AI_STATUS_EMPTY = "empty"  # the AI answered with nothing usable at all
AI_STATUS_UNREADABLE = "unreadable"  # answers came back but no JSON list in them


@dataclass
class AiMergeResult:
    """What one AI merge scan produced, including why nothing came out of it."""

    status: str
    sent: int = 0  # products sent to the AI in the rounds that ran
    answered: int = 0  # of those, products in rounds with a readable answer
    suggestions: list[dict[str, str]] = field(default_factory=list)
    proposed: int = 0
    discarded: list[dict[str, str]] = field(default_factory=list)
    answer_excerpt: str = ""
    duration_s: float | None = None
    grouped: bool = False  # only groups of similar names were sent
    groups: int = 0
    rounds: int = 0  # rounds planned
    rounds_done: int = 0  # rounds that got an answer
    unreadable_rounds: int = 0  # of those, rounds without a readable answer
    unreadable_excerpt: str = ""  # start of the first unreadable answer
    error: str | None = None  # why the scan stopped before its last round
    error_code: str | None = None

    def as_dict(self) -> dict[str, Any]:
        """Serialize for the websocket result."""
        return asdict(self)


@dataclass
class AiScanPlan:
    """Which products go to the AI, in which groups and rounds."""

    checked: int  # products in the list (not ignored)
    grouped: bool
    rounds: list[list[list[ItemForecast]]]  # round -> groups -> products

    @property
    def sent(self) -> int:
        return sum(len(group) for groups in self.rounds for group in groups)

    @property
    def groups(self) -> int:
        return sum(len(groups) for groups in self.rounds) if self.grouped else 0


def plan_ai_scan(forecasts: Sequence[ItemForecast]) -> AiScanPlan:
    """Plan the rounds of a scan; long lists are reduced to groups of similar names.

    Runs the name comparison, so call it from an executor for long lists.
    """
    active = [f for f in forecasts if not f.ignored]
    if len(active) <= AI_ROUND_SIZE:
        rounds = [[active]] if len(active) >= 2 else []
        return AiScanPlan(checked=len(active), grouped=False, rounds=rounds)

    groups = [
        [active[idx] for idx in members]
        for members in similar_name_groups([[f.display_name, *f.raw_variants] for f in active])
    ]
    # Products bought most often first: if a scan stops early, those were checked.
    groups.sort(key=lambda g: (-sum(f.total_purchases for f in g), g[0].display_name.casefold()))
    rounds: list[list[list[ItemForecast]]] = []
    current: list[list[ItemForecast]] = []
    count = 0
    for group in groups:
        if current and count + len(group) > AI_ROUND_SIZE:
            rounds.append(current)
            current, count = [], 0
        current.append(group)
        count += len(group)
    if current:
        rounds.append(current)
    return AiScanPlan(checked=len(active), grouped=True, rounds=rounds)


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

    # Small models sometimes break one entry of an otherwise fine list
    # (e.g. a missing quote): keep the entries that still read as JSON.
    if start != -1:
        salvaged: list[Any] = []
        for chunk in _RE_FLAT_OBJECT.findall(text[start:]):
            try:
                obj = json.loads(chunk)
            except ValueError:
                continue
            if isinstance(obj, dict) and _ENTRY_KEYS & obj.keys():
                salvaged.append(obj)
        if salvaged:
            return salvaged, True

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


def _group_payload(groups: list[list[ItemForecast]], is_de: bool) -> list[dict[str, Any]]:
    group_key, names_key = ("gruppe", "namen") if is_de else ("group", "names")
    return [
        {group_key: number, names_key: [f.display_name for f in group]}
        for number, group in enumerate(groups, start=1)
    ]


def _build_group_prompt(groups: list[list[ItemForecast]], is_de: bool) -> str:
    """Prompt for one round of groups; a small model answers only the groups with duplicates."""
    groups_json = json.dumps(_group_payload(groups, is_de), ensure_ascii=False)
    if is_de:
        return (
            "Du hilfst beim Aufräumen einer Einkaufsliste in Home Assistant. "
            "Unten stehen Gruppen ähnlich geschriebener Produktnamen.\n"
            "Die Namen stammen oft von Kassenbons und sind abgekürzt, abgeschnitten oder "
            "zusammengeschrieben (z. B. 'Toilettenpap.' = 'Toilettenpapier', "
            "'Hähn.MiniSteaks' = 'Hähnchen Mini Steaks').\n"
            "Fasse NUR zusammen, was eindeutig derselbe Artikel ist und sich nur in der "
            "Schreibweise unterscheidet.\n"
            "NICHT zusammenfassen: verschiedene Geschmacksrichtungen oder Sorten "
            "(Kirsch/Vanille, Paprika/Chili), vegan und nicht vegan, laktosefrei und normal, "
            "verschiedene Fettstufen (1,5 %/3,5 %, Normal/Light), hell/dunkel, "
            "verschiedene Produkte mit gleichem Wortteil "
            "(Erdbeeren/Erdbeerjoghurt, Käse Scheiben/Schinken Scheiben).\n"
            'Beispiel: [{"gruppe":1,"namen":["Spülmittel","Spülm. Zitrone","Spülmit."]},'
            '{"gruppe":2,"namen":["Milch 1,5%","Milch 3,5%"]}] → '
            '[{"gruppe":1,"gleich":["Spülmittel","Spülmit."],"name":"Spülmittel"}] '
            "(Zitrone ist eine andere Sorte; die Milch hat verschiedene Fettstufen, "
            "daher kein Eintrag für Gruppe 2).\n"
            "Antworte AUSSCHLIESSLICH mit einem JSON-Array. Nur für Gruppen, in denen mindestens "
            "zwei Namen derselbe Artikel sind, ein Eintrag mit genau diesen Namen:\n"
            '[{"gruppe":<Nummer>,"gleich":["<Name>","<Name>"],"name":"<sauberer Anzeigename>"}]\n'
            "Gruppen ohne Doppelte lässt du weg. Ist nichts doppelt, antworte mit [].\n\n"
            f"Gruppen:\n{groups_json}"
        )
    return (
        "You help clean up a Home Assistant grocery list. "
        "Below are groups of similarly spelled product names.\n"
        "Names often come from receipts and are abbreviated, cut off or run together "
        "(e.g. 'Toilet pap.' = 'Toilet paper', 'Chick.MiniSteaks' = 'Chicken mini steaks').\n"
        "Merge ONLY what is clearly the same product and differs only in spelling.\n"
        "Do NOT merge: different flavours or varieties (cherry/vanilla, paprika/chili), "
        "vegan and regular, lactose-free and regular, different fat levels "
        "(1.5 %/3.5 %, regular/light), light/dark, different products sharing a word "
        "(strawberries/strawberry yogurt, cheese slices/ham slices).\n"
        'Example: [{"group":1,"names":["Dish soap","Dish soap lemon","Dish sp."]},'
        '{"group":2,"names":["Milk 1.5%","Milk 3.5%"]}] → '
        '[{"group":1,"same":["Dish soap","Dish sp."],"name":"Dish soap"}] '
        "(lemon is another variety; the milks differ in fat, so no entry for group 2).\n"
        "Reply EXCLUSIVELY with a JSON array. Only for groups in which at least two names are "
        "the same product, one entry with exactly those names:\n"
        '[{"group":<number>,"same":["<name>","<name>"],"name":"<clean display name>"}]\n'
        "Leave out groups without duplicates. If nothing is duplicated, reply with [].\n\n"
        f"Groups:\n{groups_json}"
    )


async def _async_ask_ai(hass: HomeAssistant, entity_id: str, prompt: str, is_de: bool) -> Any:
    """Send one prompt to an ai_task.* or conversation.* entity; return its raw answer."""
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
        return resp.get("data") if isinstance(resp, dict) else None
    if entity_id.startswith("conversation."):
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
        if not isinstance(resp, dict):
            return None
        response = resp.get("response") or {}
        raw_answer = ((response.get("speech") or {}).get("plain") or {}).get("speech")
        if response.get("response_type") == "error":
            # The agent itself reported a failure; its speech is the error text.
            raise ValueError(f"AI agent error: {raw_answer or 'unknown error'}")
        return raw_answer
    raise ValueError("AI entity must be an 'ai_task.*' or 'conversation.*' entity.")


def _compact(label: Any) -> str:
    return re.sub(r"\s+", "", str(label)).casefold()


def describe_ai_error(err: BaseException) -> tuple[str, str]:
    """Error code and text for a failed AI round, as kept in the scan job."""
    if isinstance(err, TimeoutError):
        minutes = max(1, round(AI_ROUND_TIMEOUT_S / 60))
        return "timeout", f"No answer within {minutes} minutes"
    if isinstance(err, (ValueError, HomeAssistantError)):
        return "ai_error", str(err) or type(err).__name__
    return "unexpected", str(err) or type(err).__name__


class _Tally:
    """Collects the outcome of all rounds of one scan."""

    def __init__(self) -> None:
        self.suggestions: list[dict[str, str]] = []
        self.discarded: list[dict[str, str]] = []
        self.proposed = 0
        self.sent = 0
        self.answered = 0
        self.rounds_done = 0
        self.unreadable_rounds = 0
        self.unreadable_excerpt = ""
        self.discard_excerpt = ""
        self.seen_pairs: set[frozenset[str]] = set()

    def discard(self, src_label: str, dst_label: str, why: str) -> None:
        if len(self.discarded) < MAX_DISCARDED:
            self.discarded.append({"source": src_label[:80], "target": dst_label[:80], "why": why})

    def add_answer(
        self,
        raw_answer: Any,
        groups: list[list[ItemForecast]],
        *,
        grouped: bool,
        entity_id: str,
        round_no: int,
        rounds: int,
    ) -> None:
        products = [f for group in groups for f in group]
        self.rounds_done += 1
        self.sent += len(products)
        entries, readable = parse_ai_answer(raw_answer)
        if not readable:
            excerpt = _answer_excerpt(raw_answer)
            _LOGGER.warning(
                "AI answer from %s (round %d of %d) held no JSON list, nothing was merged. "
                "Answer started with: %s",
                entity_id,
                round_no,
                rounds,
                excerpt or "(empty)",
            )
            self.unreadable_rounds += 1
            if excerpt and not self.unreadable_excerpt:
                self.unreadable_excerpt = excerpt
            return
        self.answered += len(products)

        by_key = {f.item_key: f for f in products}
        group_of = {
            f.item_key: number for number, group in enumerate(groups) for f in group
        }
        # The AI should answer with keys or the names shown, but small models also
        # use a spelling variant: accept all of them.
        by_label: dict[str, str] = {}
        by_compact: dict[str, str] = {}
        for f in products:
            for label in (f.item_key, f.display_name, *f.raw_variants):
                by_label.setdefault(str(label).strip().casefold(), f.item_key)
                by_compact.setdefault(_compact(label), f.item_key)

        def _resolve(value: str) -> str | None:
            if value in by_key:
                return value
            # Small models also copy names without their spaces ("MüllerMilchr.Kir.").
            return by_label.get(value.casefold()) or by_compact.get(_compact(value))

        def _group_or_variety(src: str, dst: str) -> str | None:
            """Why two products must not be merged, if they must not."""
            if grouped and group_of[src] != group_of[dst]:
                # Names too different to have been compared: most likely made up.
                return "group"
            src_fc, dst_fc = by_key[src], by_key[dst]
            if different_variety(
                [src_fc.display_name, *src_fc.raw_variants],
                [dst_fc.display_name, *dst_fc.raw_variants],
            ):
                # e.g. vegan and not vegan, 1,5 % and 3,5 %, cherry and vanilla
                return "variety"
            return None

        def _suggest(src: str, dst: str, sug_name: str, reason: str) -> bool:
            pair = frozenset((src, dst))
            if pair in self.seen_pairs:
                return False
            self.seen_pairs.add(pair)
            src_fc, dst_fc = by_key[src], by_key[dst]
            target_names = [dst_fc.display_name, *dst_fc.raw_variants]
            name = sug_name.strip()[:120]
            if name and not name_fits(
                name, target_names, [*target_names, src_fc.display_name, *src_fc.raw_variants]
            ):
                name = ""  # too general or made up: keep the target's name
            self.suggestions.append(
                {
                    "source_key": src,
                    "source_name": src_fc.display_name,
                    "target_key": dst,
                    "target_name": dst_fc.display_name,
                    "suggested_name": name or dst_fc.display_name,
                    "reason": reason.strip()[:240],
                }
            )
            return True

        found = 0
        for item in entries:
            if not isinstance(item, dict):
                self.proposed += 1
                self.discard("", "", "invalid")
                continue
            reason = str(item.get("reason") or "")
            names_raw = next((item[k] for k in _SET_KEYS if isinstance(item.get(k), list)), None)
            if names_raw is not None:
                found += self._add_name_set(
                    names_raw,
                    str(item.get("name") or item.get("suggested_name") or ""),
                    reason,
                    _resolve,
                    by_key,
                    _group_or_variety,
                    _suggest,
                )
                continue

            if reason and _RE_DECLINED.search(reason):
                continue  # the AI listed a pair it decided not to merge
            self.proposed += 1
            src_label = next((str(item[k]).strip() for k in _PAIR_KEYS[0] if item.get(k)), "")
            dst_label = next((str(item[k]).strip() for k in _PAIR_KEYS[1] if item.get(k)), "")
            if not src_label or not dst_label:
                self.discard(src_label, dst_label, "invalid")
                continue
            src = _resolve(src_label)
            dst = _resolve(dst_label)
            if src is None or dst is None:
                self.discard(src_label, dst_label, "unknown")
                continue
            if src == dst:
                # e.g. "Bio Bananen" -> "Bananen": both are already one product
                self.discard(src_label, dst_label, "same")
                continue
            why = _group_or_variety(src, dst)
            if why:
                self.discard(src_label, dst_label, why)
                continue
            found += _suggest(src, dst, str(item.get("suggested_name") or ""), reason)
        if entries and not found and not self.discard_excerpt:
            self.discard_excerpt = _answer_excerpt(raw_answer)

    def _add_name_set(
        self,
        names_raw: list[Any],
        sug_name: str,
        reason: str,
        resolve: Callable[[str], str | None],
        by_key: dict[str, ItemForecast],
        blocked: Callable[[str, str], str | None],
        suggest: Callable[[str, str, str, str], bool],
    ) -> int:
        """Turn a set of names the AI calls the same product into merge suggestions.

        The most bought product is the target. A name that must not join it (another
        variety) joins the next fitting product of the set instead, or becomes a
        target of its own: "Tortelloni Tomate", "Tortelloni Ricotta", "Tort. Ricotta"
        still yields the Ricotta pair.
        """
        names = list(dict.fromkeys(str(n).strip() for n in names_raw if str(n).strip()))
        if len(names) < 2:
            return 0  # one name alone: the AI found nothing to merge in that group
        self.proposed += len(names) - 1
        known: list[tuple[str, str]] = []
        for name in names:
            key = resolve(name)
            if key is None:
                self.discard(name, names[0], "unknown")
            elif any(key == k for _n, k in known):
                same_as = next(n for n, k in known if k == key)
                self.discard(name, same_as, "same")
            else:
                known.append((name, key))
        known.sort(key=lambda nk: -by_key[nk[1]].total_purchases)  # stable: AI order on ties

        found = 0
        anchors: list[tuple[str, str]] = []
        for name, key in known:
            fitting = next((a for a in anchors if blocked(key, a[1]) is None), None)
            if fitting is not None:
                # The AI's display name was meant for the main product of the set.
                name_for = sug_name if fitting is anchors[0] else ""
                found += suggest(key, fitting[1], name_for, reason)
                continue
            if anchors:
                why = blocked(key, anchors[0][1]) or "variety"
                self.discard(name, anchors[0][0], why)
            anchors.append((name, key))
        return found


async def async_run_ai_scan(
    hass: HomeAssistant,
    *,
    ai_entity_id: str,
    plan: AiScanPlan,
    language: str = "de",
    on_round: Callable[[int, int], None] | None = None,
) -> AiMergeResult:
    """Ask the AI round by round as planned and collect its merge suggestions.

    A round that fails (timeout, AI error) stops the scan. If it was the first
    round the error is raised; otherwise the result keeps what the finished
    rounds found and names the error.
    """
    entity_id = (ai_entity_id or "").strip()
    if not entity_id:
        raise ValueError("No AI entity selected.")
    rounds = len(plan.rounds)
    if not rounds:
        return AiMergeResult(
            status=AI_STATUS_NO_GROUPS if plan.grouped else AI_STATUS_TOO_FEW,
            sent=0 if plan.grouped else plan.checked,
            grouped=plan.grouped,
        )

    is_de = (language or "en").lower().startswith("de")
    tally = _Tally()
    error: str | None = None
    error_code: str | None = None
    started = time.monotonic()
    for round_no, groups in enumerate(plan.rounds, start=1):
        if on_round is not None:
            on_round(round_no, rounds)
        if plan.grouped:
            prompt = _build_group_prompt(groups, is_de=is_de)
        else:
            prompt = _build_ai_prompt(
                [
                    {
                        "key": f.item_key,
                        "name": f.display_name,
                        "variants": f.raw_variants[:5],
                        "buys": f.total_purchases,
                    }
                    for f in groups[0]
                ],
                is_de=is_de,
            )
        round_started = time.monotonic()
        try:
            async with asyncio.timeout(AI_ROUND_TIMEOUT_S):
                raw_answer = await _async_ask_ai(hass, entity_id, prompt, is_de)
        except Exception as err:
            if not tally.rounds_done:
                raise  # nothing to keep: the caller reports the error
            error_code, error = describe_ai_error(err)
            if error_code == "unexpected":
                _LOGGER.exception("AI round %d of %d with %s failed", round_no, rounds, entity_id)
            break
        tally.add_answer(
            raw_answer,
            groups,
            grouped=plan.grouped,
            entity_id=entity_id,
            round_no=round_no,
            rounds=rounds,
        )
        _LOGGER.debug(
            "AI round %d of %d with %s: %d products, %.1f s",
            round_no,
            rounds,
            entity_id,
            sum(len(g) for g in groups),
            time.monotonic() - round_started,
        )
    duration_s = round(time.monotonic() - started, 1)

    readable_rounds = tally.rounds_done - tally.unreadable_rounds
    if readable_rounds:
        status = AI_STATUS_OK
        # Everything the AI proposed was unusable: show what it said.
        excerpt = tally.discard_excerpt if not tally.suggestions else ""
    else:
        status = AI_STATUS_UNREADABLE if tally.unreadable_excerpt else AI_STATUS_EMPTY
        excerpt = tally.unreadable_excerpt
    return AiMergeResult(
        status=status,
        sent=tally.sent,
        answered=tally.answered,
        suggestions=tally.suggestions,
        proposed=tally.proposed,
        discarded=tally.discarded,
        answer_excerpt=excerpt,
        duration_s=duration_s,
        grouped=plan.grouped,
        groups=plan.groups,
        rounds=rounds,
        rounds_done=tally.rounds_done,
        unreadable_rounds=tally.unreadable_rounds if readable_rounds else 0,
        unreadable_excerpt=tally.unreadable_excerpt if readable_rounds else "",
        error=error,
        error_code=error_code,
    )


async def async_suggest_ai_merges(
    hass: HomeAssistant,
    *,
    ai_entity_id: str,
    forecasts: Sequence[ItemForecast],
    language: str = "de",
) -> AiMergeResult:
    """Plan and run a full AI merge scan of a list."""
    plan = await hass.async_add_executor_job(plan_ai_scan, list(forecasts))
    return await async_run_ai_scan(
        hass, ai_entity_id=ai_entity_id, plan=plan, language=language
    )


def auto_merged_products(forecasts: Sequence[ItemForecast]) -> list[dict[str, Any]]:
    """Products that already combine several spellings without any AI help."""
    return [
        {
            "item_key": f.item_key,
            "display_name": f.display_name,
            "variants": f.auto_variants,
            "ignored_words": sorted({w for ws in f.variant_notes.values() for w in ws}),
        }
        for f in forecasts
        if not f.ignored and len(f.auto_variants) > 1
    ]


class AiScanRunner:
    """Runs the AI merge scan of one list in the background and keeps its outcome.

    On a small local model a scan takes minutes. The panel only starts it and then
    reads the outcome from the list state, so a dropped connection, a locked phone
    or a closed page no longer loses the result. The outcome stays until the next
    scan (in memory only; a Home Assistant restart clears it). Suggestions the user
    turned down are stored and stay hidden in later scans, too.
    """

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, store: ShoppingRadarStore) -> None:
        self._hass = hass
        self._entry = entry
        self._store = store
        self.job: dict[str, Any] | None = None

    def _dismissed(self) -> set[frozenset[str]]:
        return {frozenset(pair) for pair in self._store.data.get("ai_dismissed", [])}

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
            # Known once the rounds are planned (a moment after the start).
            "sent": None,
            "grouped": None,
            "rounds": None,
            "round": 0,
            "timeout_s": AI_ROUND_TIMEOUT_S,
            "result": None,
            "error": None,
            "error_code": None,
        }
        self.job = job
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

        @callback
        def _on_round(round_no: int, rounds: int) -> None:
            if self.job is job:
                job["round"] = round_no
                self._notify()

        try:
            plan = await self._hass.async_add_executor_job(plan_ai_scan, forecasts)
            job["sent"] = plan.sent
            job["grouped"] = plan.grouped
            job["rounds"] = len(plan.rounds)
            self._notify()
            result = await async_run_ai_scan(
                self._hass,
                ai_entity_id=ai_entity_id,
                plan=plan,
                language=language,
                on_round=_on_round,
            )
        except Exception as err:  # noqa: BLE001
            error_code, error = describe_ai_error(err)
            if error_code == "unexpected":
                _LOGGER.exception(
                    "AI scan of '%s' with %s failed unexpectedly", title, ai_entity_id
                )
            else:
                _LOGGER.error("AI scan of '%s' with %s failed: %s", title, ai_entity_id, error)
        else:
            if result.error_code:
                error_code, error = result.error_code, result.error
                _LOGGER.error(
                    "AI scan of '%s' with %s stopped in round %d of %d: %s "
                    "(%d suggestions from the finished rounds kept)",
                    title,
                    ai_entity_id,
                    result.rounds_done + 1,
                    result.rounds,
                    error,
                    len(result.suggestions),
                )
            else:
                _LOGGER.info(
                    "AI scan of '%s' with %s finished after %s s: %s, %d of %d products sent "
                    "in %d rounds (%s), %d suggestions, %d discarded, %d unreadable rounds",
                    title,
                    ai_entity_id,
                    result.duration_s,
                    result.status,
                    result.sent,
                    job["checked"],
                    result.rounds,
                    f"{result.groups} groups of similar names" if result.grouped else "whole list",
                    len(result.suggestions),
                    len(result.discarded),
                    result.unreadable_rounds,
                )

        if self.job is not job:
            return
        job["state"] = "error" if error_code else "done"
        job["finished_at"] = dt_util.utcnow().isoformat()
        # A scan that stopped late still keeps what its finished rounds found.
        job["result"] = result.as_dict() if result is not None else None
        job["error"] = error
        job["error_code"] = error_code
        self._notify()

    @callback
    def async_dismiss(self, source_key: str, target_key: str) -> None:
        """Hide a suggestion now and in later scans, whichever way round the AI names it."""
        pairs: list[list[str]] = self._store.data.setdefault("ai_dismissed", [])
        if frozenset((source_key, target_key)) not in self._dismissed():
            pairs.append([source_key, target_key])
            del pairs[:-MAX_AI_DISMISSED]
            self._store.async_schedule_save()
        self._notify()

    @callback
    def async_reset_dismissed(self) -> None:
        """Show the suggestions again that the user has turned down."""
        self._store.data["ai_dismissed"] = []
        self._store.async_schedule_save()
        self._notify()

    def serialize(self, forecasts: Sequence[ItemForecast]) -> dict[str, Any] | None:
        """Current job for the panel; suggestions already merged or dismissed are left out."""
        if self.job is None:
            return None
        out = dict(self.job)
        if out["result"] is not None:
            keys = {f.item_key for f in forecasts if not f.ignored}
            dismissed = self._dismissed()
            res = dict(out["result"])
            shown, hidden = [], 0
            for sug in res["suggestions"]:
                pair = frozenset((sug["source_key"], sug["target_key"]))
                if not pair <= keys:
                    continue  # merged or ignored in the meantime
                if pair in dismissed:
                    hidden += 1
                else:
                    shown.append(sug)
            res["suggestions"] = shown
            res["hidden"] = hidden
            out["result"] = res
        out["auto_merged"] = auto_merged_products(forecasts)
        return out
