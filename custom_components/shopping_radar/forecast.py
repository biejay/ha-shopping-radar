"""Statistical purchase interval forecast engine (pure Python standard library)."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any

from .const import (
    CONF_AUTO_PUSH_ENABLED,
    CONF_AUTO_PUSH_MIN_CONFIDENCE,
    CONF_AUTO_PUSH_SCOPE,
    CONF_IGNORE_LONG_GAPS,
    CONF_MAX_DUE_SOON_DAYS,
    CONF_MAX_IQR_RATIO,
    CONF_MAX_MISSED_CYCLES,
    CONF_QUANTITY_FACTOR_ENABLED,
    DEFAULT_AUTO_PUSH_ENABLED,
    DEFAULT_AUTO_PUSH_MIN_CONFIDENCE,
    DEFAULT_AUTO_PUSH_SCOPE,
    DEFAULT_IGNORE_LONG_GAPS,
    DEFAULT_MAX_DUE_SOON_DAYS,
    DEFAULT_MAX_IQR_RATIO,
    DEFAULT_MAX_MISSED_CYCLES,
    DEFAULT_QUANTITY_FACTOR_ENABLED,
    GAP_ABSOLUTE_DAYS,
    GAP_MEDIAN_FACTOR,
    GAP_MIN_DAYS,
    MIN_CYCLE_DAYS,
    MIN_INACTIVE_DAYS_FLOOR,
    ONE_OFF_AGING_DAYS,
    QUANTITY_STRETCH_DAMPENING,
    QUANTITY_STRETCH_MAX,
    TWO_PURCHASE_MAX_INACTIVE_DAYS,
    VALID_CONFIDENCE_TIERS,
    VALID_PUSH_SCOPES,
)
from .matching import ignored_label_words, normalize_and_extract, resolve_canonical_key


def round_half_up(val: float) -> int:
    """Deterministic commercial half-up rounding (avoids Python banker's rounding)."""
    return math.floor(val + 0.5)


def percentile_linear(sorted_vals: list[float], q: float) -> float:
    """Linear interpolation percentile matching standard quantile(q) behavior."""
    if not sorted_vals:
        raise ValueError("Cannot compute percentile of empty list")
    n = len(sorted_vals)
    if n == 1:
        return float(sorted_vals[0])
    pos = q * (n - 1)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return float(sorted_vals[lo])
    frac = pos - lo
    return float(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * frac)


@dataclass
class ForecastOptions:
    """Resolved forecast & auto-push configuration from ConfigEntry.options."""

    auto_push_enabled: bool = DEFAULT_AUTO_PUSH_ENABLED
    auto_push_scope: str = DEFAULT_AUTO_PUSH_SCOPE
    auto_push_min_confidence: str = DEFAULT_AUTO_PUSH_MIN_CONFIDENCE
    max_due_soon_days: int = DEFAULT_MAX_DUE_SOON_DAYS
    max_missed_cycles: float = DEFAULT_MAX_MISSED_CYCLES
    max_iqr_ratio: float = DEFAULT_MAX_IQR_RATIO
    quantity_factor_enabled: bool = DEFAULT_QUANTITY_FACTOR_ENABLED
    ignore_long_gaps: bool = DEFAULT_IGNORE_LONG_GAPS

    @classmethod
    def from_mapping(cls, raw: dict[str, Any] | None) -> ForecastOptions:
        data = raw or {}
        scope = str(data.get(CONF_AUTO_PUSH_SCOPE, DEFAULT_AUTO_PUSH_SCOPE)).strip().lower()
        if scope not in VALID_PUSH_SCOPES:
            scope = DEFAULT_AUTO_PUSH_SCOPE

        min_conf = (
            str(data.get(CONF_AUTO_PUSH_MIN_CONFIDENCE, DEFAULT_AUTO_PUSH_MIN_CONFIDENCE))
            .strip()
            .lower()
        )
        if min_conf not in VALID_CONFIDENCE_TIERS:
            min_conf = DEFAULT_AUTO_PUSH_MIN_CONFIDENCE

        return cls(
            auto_push_enabled=bool(data.get(CONF_AUTO_PUSH_ENABLED, DEFAULT_AUTO_PUSH_ENABLED)),
            auto_push_scope=scope,
            auto_push_min_confidence=min_conf,
            max_due_soon_days=max(
                1, min(30, int(data.get(CONF_MAX_DUE_SOON_DAYS, DEFAULT_MAX_DUE_SOON_DAYS)))
            ),
            max_missed_cycles=max(
                1.5, float(data.get(CONF_MAX_MISSED_CYCLES, DEFAULT_MAX_MISSED_CYCLES))
            ),
            max_iqr_ratio=max(0.0, float(data.get(CONF_MAX_IQR_RATIO, DEFAULT_MAX_IQR_RATIO))),
            quantity_factor_enabled=bool(
                data.get(CONF_QUANTITY_FACTOR_ENABLED, DEFAULT_QUANTITY_FACTOR_ENABLED)
            ),
            ignore_long_gaps=bool(data.get(CONF_IGNORE_LONG_GAPS, DEFAULT_IGNORE_LONG_GAPS)),
        )


@dataclass
class ItemForecast:
    """Computed forecast and status metadata for a canonical product."""

    item_key: str
    display_name: str
    raw_variants: list[str]
    merged_aliases: list[str]
    status: (
        str  # overdue | due_soon | ok | learning | one_off | snoozed | erratic | inactive | ignored
    )
    due_today: bool
    ignored: bool
    snoozed_until: str | None
    purchase_days: int
    effective_purchase_days: int
    total_purchases: int
    purchase_dates: list[str]
    first_purchase: str
    last_purchase: str
    days_since_last: int
    cycle_median: float | None
    p25: float | None
    p75: float | None
    iqr: float | None
    iqr_ratio: float | None
    median_qty: float
    last_qty: float
    quantity_factor: float
    effective_cycle: float | None
    due_soon_window_days: int | None
    cycle_progress_pct: int | None
    confidence: str  # low | medium | high
    next_due: str | None
    days_until_due: int | None
    cooldown_days: int
    in_cooldown: bool
    on_open_list: bool = False
    open_list_match: str | None = None
    ignored_gaps: int = 0
    # spelling -> label words ignored when matching it (e.g. "Bio Bananen" -> ["Bio"])
    variant_notes: dict[str, list[str]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def split_long_gaps(deltas: list[float]) -> tuple[list[float], int]:
    """
    Drop long pauses from a chronological list of day intervals.

    An interval is a pause if it exceeds GAP_ABSOLUTE_DAYS, or - when other intervals exist -
    if it exceeds max(GAP_MIN_DAYS, GAP_MEDIAN_FACTOR x median of all *other* intervals).
    Returns (remaining_intervals, number_of_ignored_pauses).
    """
    if not deltas:
        return [], 0
    kept: list[float] = []
    for idx, delta in enumerate(deltas):
        if delta > GAP_ABSOLUTE_DAYS:
            continue
        others = sorted(deltas[:idx] + deltas[idx + 1 :])
        if others:
            limit = max(float(GAP_MIN_DAYS), GAP_MEDIAN_FACTOR * percentile_linear(others, 0.5))
            if delta > limit:
                continue
        kept.append(delta)
    return kept, len(deltas) - len(kept)


def compute_cooldown_days(effective_cycle: float | None) -> int:
    """Cycle-proportional cooldown: max(1, floor(0.5 * cycle))."""
    if effective_cycle is None or effective_cycle <= 0:
        return 1
    return max(1, math.floor(effective_cycle * 0.5))


def is_item_in_cooldown(
    push_entry: dict[str, Any] | None,
    last_purchase_iso: str,
    cooldown_days: int,
    now_utc: datetime,
) -> bool:
    """Check whether auto-push cooldown is active for the current purchase cycle."""
    if not push_entry:
        return False
    # A new purchase resets cooldown immediately
    if push_entry.get("last_purchase_date") != last_purchase_iso:
        return False
    pushed_at_raw = push_entry.get("last_pushed_at")
    if not pushed_at_raw:
        return False
    try:
        pushed_dt = datetime.fromisoformat(str(pushed_at_raw))
        if pushed_dt.tzinfo is None:
            pushed_dt = pushed_dt.replace(tzinfo=UTC)
        elapsed_days = (now_utc - pushed_dt).total_seconds() / 86400.0
        return elapsed_days < float(cooldown_days)
    except ValueError:
        return False


def compute_forecasts(
    purchases: list[dict[str, Any]],
    aliases: dict[str, str] | None,
    item_settings: dict[str, dict[str, Any]] | None,
    auto_push_state: dict[str, dict[str, Any]] | None,
    options: ForecastOptions,
    today: date,
    now_utc: datetime | None = None,
) -> list[ItemForecast]:
    """
    Compute forecasts dynamically from immutable raw purchase records.

    Deriving canonical keys on the fly from raw_summary/raw_description guarantees
    that alias merges and future matching refinements retroactively apply to all history.
    """
    alias_map = aliases or {}
    settings_map = item_settings or {}
    push_map = auto_push_state or {}
    ref_now_utc = now_utc or datetime.now(UTC)

    # Reverse alias map to display which source keys were merged into a canonical key
    reverse_aliases: dict[str, list[str]] = defaultdict(list)
    for src, dst in alias_map.items():
        resolved_dst = resolve_canonical_key(dst, alias_map)
        if src != resolved_dst:
            reverse_aliases[resolved_dst].append(src)

    grouped_records: dict[str, list[tuple[date, float, str]]] = defaultdict(list)

    for rec in purchases:
        if rec.get("status", "active") != "active":
            continue
        raw_summary = str(rec.get("raw_summary") or "").strip()
        datum_str = str(rec.get("datum") or "").strip()
        if not raw_summary or not datum_str:
            continue
        try:
            d = date.fromisoformat(datum_str[:10])
        except ValueError:
            continue

        parsed = normalize_and_extract(raw_summary, rec.get("raw_description"))
        if not parsed.canonical_key:
            continue
        canon = resolve_canonical_key(parsed.canonical_key, alias_map)

        stored_qty = rec.get("quantity")
        if stored_qty is not None:
            try:
                qty = max(0.1, float(stored_qty))
            except (TypeError, ValueError):
                qty = parsed.quantity
        else:
            qty = parsed.quantity

        grouped_records[canon].append((d, qty, parsed.clean_display))

    results: list[ItemForecast] = []

    for item_key, entries in grouped_records.items():
        setting = settings_map.get(item_key, {})
        ignored = bool(setting.get("ignored", False))

        snoozed_until_raw = setting.get("snoozed_until")
        snoozed_until: str | None = None
        is_snoozed = False
        if snoozed_until_raw:
            try:
                sn_date = date.fromisoformat(str(snoozed_until_raw)[:10])
                if sn_date > today:
                    is_snoozed = True
                    snoozed_until = sn_date.isoformat()
            except ValueError:
                snoozed_until = None

        # Aggregate same-day purchases into one purchase day with summed quantity
        qty_by_day: dict[date, float] = defaultdict(float)
        display_counts: Counter[str] = Counter()
        for d, q, clean_disp in entries:
            qty_by_day[d] += q
            if clean_disp:
                display_counts[clean_disp] += 1

        unique_dates = sorted(qty_by_day.keys())
        purchase_days = len(unique_dates)
        first_date = unique_dates[0]
        last_date = unique_dates[-1]
        days_since_last = max(0, (today - last_date).days)

        raw_variants = [disp for disp, _ in display_counts.most_common()]
        custom_name = str(setting.get("custom_display_name") or "").strip()
        display_name = custom_name or (raw_variants[0] if raw_variants else item_key.title())

        day_qtys = sorted(qty_by_day.values())
        median_qty = round(percentile_linear(day_qtys, 0.5), 2)
        last_qty = round(qty_by_day[last_date], 2)

        cycle_median: float | None = None
        p25: float | None = None
        p75: float | None = None
        iqr: float | None = None
        iqr_ratio: float | None = None
        quantity_factor = 1.0
        effective_cycle: float | None = None
        due_soon_window_days: int | None = None
        cycle_progress_pct: int | None = None
        next_due_str: str | None = None
        days_until_due: int | None = None
        due_today = False

        ignored_gaps = 0
        used_deltas: list[float] = []
        if purchase_days > 1:
            raw_deltas = [
                float((unique_dates[i] - unique_dates[i - 1]).days) for i in range(1, purchase_days)
            ]
            if options.ignore_long_gaps:
                used_deltas, ignored_gaps = split_long_gaps(raw_deltas)
            else:
                used_deltas = raw_deltas

        # Purchase days that actually contribute an interval. Without pauses this equals
        # purchase_days; a pause must not make a thin history look more trustworthy
        # (confidence tiers, the n=2 cold-start cap and the never-auto-push-n<3 rule use this).
        effective_days = len(used_deltas) + 1

        if effective_days >= 8:
            confidence = "high"
        elif effective_days >= 4:
            confidence = "medium"
        else:
            confidence = "low"

        if not used_deltas:
            # Single purchase day, or every interval was a long pause: no cycle to learn from.
            if ignored:
                status = "ignored"
            elif is_snoozed:
                status = "snoozed"
            elif days_since_last > ONE_OFF_AGING_DAYS:
                status = "one_off"
            else:
                status = "learning"
        else:
            deltas = sorted(used_deltas)
            raw_med = percentile_linear(deltas, 0.5)
            cycle_median = round(max(MIN_CYCLE_DAYS, raw_med), 2)
            p25 = round(percentile_linear(deltas, 0.25), 2)
            p75 = round(percentile_linear(deltas, 0.75), 2)
            iqr = round(p75 - p25, 2)
            iqr_ratio = round(iqr / cycle_median, 2) if cycle_median > 0 else None

            if options.quantity_factor_enabled and median_qty > 0 and last_qty > median_qty * 1.25:
                ratio = last_qty / median_qty
                quantity_factor = round(
                    min(
                        1.0 + QUANTITY_STRETCH_DAMPENING * (ratio - 1.0),
                        QUANTITY_STRETCH_MAX,
                    ),
                    2,
                )

            effective_cycle = round(max(MIN_CYCLE_DAYS, cycle_median * quantity_factor), 2)
            cycle_days_int = round_half_up(effective_cycle)
            next_due_date = last_date + timedelta(days=cycle_days_int)
            next_due_str = next_due_date.isoformat()
            days_until_due = (next_due_date - today).days
            due_today = days_until_due == 0
            cycle_progress_pct = round_half_up((days_since_last / effective_cycle) * 100.0)
            due_soon_window_days = min(
                options.max_due_soon_days,
                max(1, math.floor(effective_cycle * 0.30)),
            )

            # Long-cycle-safe inactivity formula (§3.4.4)
            inactive_threshold = max(
                effective_cycle * options.max_missed_cycles,
                MIN_INACTIVE_DAYS_FLOOR,
            )
            is_inactive = days_since_last > inactive_threshold or (
                effective_days == 2 and days_since_last > TWO_PURCHASE_MAX_INACTIVE_DAYS
            )

            is_erratic = (
                effective_days >= 4
                and options.max_iqr_ratio > 0
                and iqr_ratio is not None
                and iqr_ratio > options.max_iqr_ratio
            )

            if ignored:
                status = "ignored"
            elif is_snoozed:
                status = "snoozed"
            elif is_inactive:
                status = "inactive"
            elif is_erratic:
                status = "erratic"
            elif effective_days == 2:
                # Cold-start safeguard: n=2 caps at due_soon ("Erste Tendenz"), never overdue
                if days_until_due <= due_soon_window_days:
                    status = "due_soon"
                else:
                    status = "ok"
            else:
                if days_until_due < 0:
                    status = "overdue"
                elif days_until_due <= due_soon_window_days:
                    status = "due_soon"
                else:
                    status = "ok"

        cooldown_days = compute_cooldown_days(effective_cycle)
        in_cooldown = is_item_in_cooldown(
            push_map.get(item_key),
            last_date.isoformat(),
            cooldown_days,
            ref_now_utc,
        )

        results.append(
            ItemForecast(
                item_key=item_key,
                display_name=display_name,
                raw_variants=raw_variants,
                merged_aliases=sorted(reverse_aliases.get(item_key, [])),
                status=status,
                due_today=due_today,
                ignored=ignored,
                snoozed_until=snoozed_until,
                purchase_days=purchase_days,
                effective_purchase_days=effective_days,
                total_purchases=len(entries),
                purchase_dates=[d.isoformat() for d in unique_dates],
                first_purchase=first_date.isoformat(),
                last_purchase=last_date.isoformat(),
                days_since_last=days_since_last,
                cycle_median=cycle_median,
                p25=p25,
                p75=p75,
                iqr=iqr,
                iqr_ratio=iqr_ratio,
                median_qty=median_qty,
                last_qty=last_qty,
                quantity_factor=quantity_factor,
                effective_cycle=effective_cycle,
                due_soon_window_days=due_soon_window_days,
                cycle_progress_pct=cycle_progress_pct,
                confidence=confidence,
                next_due=next_due_str,
                days_until_due=days_until_due,
                cooldown_days=cooldown_days,
                in_cooldown=in_cooldown,
                ignored_gaps=ignored_gaps,
                variant_notes={
                    v: words for v in raw_variants if (words := ignored_label_words(v))
                },
            )
        )

    status_order = {
        "overdue": 0,
        "due_soon": 1,
        "ok": 2,
        "learning": 3,
        "snoozed": 4,
        "erratic": 5,
        "inactive": 6,
        "one_off": 7,
        "ignored": 8,
    }
    results.sort(
        key=lambda f: (
            status_order.get(f.status, 99),
            -f.purchase_days,  # frequency: most often bought first
            f.iqr_ratio if f.iqr_ratio is not None else 999.0,  # precision: stablest cycle first
            f.days_until_due if f.days_until_due is not None else 999999,
            f.display_name.lower(),
        )
    )
    return results
