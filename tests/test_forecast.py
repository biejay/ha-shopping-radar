"""Unit tests for statistical purchase interval forecasting and edge cases."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from custom_components.shopping_radar.forecast import (
    ForecastOptions,
    compute_forecasts,
    round_half_up,
)
from custom_components.shopping_radar.matching import normalize_and_extract


def _purchase(summary: str, datum: str, qty: float = 1.0) -> dict[str, object]:
    return {
        "id": f"p-{datum}-{summary}",
        "datum": datum,
        "recorded_at": f"{datum}T10:00:00+00:00",
        "raw_summary": summary,
        "raw_description": None,
        "quantity": qty,
        "status": "active",
    }


def test_round_half_up_avoids_bankers_rounding() -> None:
    """2.5 and 3.5 must both round half-up deterministically (3 and 4)."""
    assert round_half_up(2.5) == 3
    assert round_half_up(3.5) == 4


def test_single_purchase_learning_and_60_day_one_off_aging() -> None:
    """1st purchase shows 'learning' up to 60 days, then ages out into 'one_off'."""
    opts = ForecastOptions()
    purchases = [_purchase("Geburtstagskerzen", "2026-10-01")]

    fc_recent = compute_forecasts(purchases, None, None, None, opts, today=date(2026, 11, 15))[0]
    assert fc_recent.status == "learning"
    assert fc_recent.purchase_days == 1

    fc_aged = compute_forecasts(purchases, None, None, None, opts, today=date(2026, 12, 5))[0]
    assert fc_aged.status == "one_off"


def test_two_purchases_cold_start_clamps_cycle_and_caps_at_due_soon() -> None:
    """Consecutive-day buys (n=2) clamp cycle to >=2d and cap status at due_soon (never overdue)."""
    opts = ForecastOptions()
    purchases = [
        _purchase("Milch", "2026-12-01"),
        _purchase("Milch", "2026-12-02"),  # 1-day gap clamped to 2.0 days -> due 2026-12-04
    ]

    # On 2026-12-02 (day of 2nd buy): 2 days until due, due_soon_window=1 -> 'ok'
    fc_day0 = compute_forecasts(purchases, None, None, None, opts, today=date(2026, 12, 2))[0]
    assert fc_day0.effective_cycle == 2.0
    assert fc_day0.status == "ok"

    # On 2026-12-06 (2 days past due): n=2 caps at 'due_soon', never 'overdue'!
    fc_past = compute_forecasts(purchases, None, None, None, opts, today=date(2026, 12, 6))[0]
    assert fc_past.status == "due_soon"
    assert fc_past.confidence == "low"


def test_short_cycle_item_proportional_due_soon_and_14_day_inactivity() -> None:
    """A 4-day staple is 'ok' on buy day, 'due_soon' -1d, 'overdue' +5d, 'inactive' >14d."""
    opts = ForecastOptions()
    purchases = [
        _purchase("Brot", "2026-12-01"),
        _purchase("Brot", "2026-12-05"),
        _purchase("Brot", "2026-12-09"),
        _purchase("Brot", "2026-12-13"),  # 4-day cycle -> next due 2026-12-17
    ]

    # Buy day (2026-12-13): days_until_due=+4 > window(1) -> ok!
    assert (
        compute_forecasts(purchases, None, None, None, opts, today=date(2026, 12, 13))[0].status
        == "ok"
    )
    # 1 day before due (2026-12-16): due_soon
    assert (
        compute_forecasts(purchases, None, None, None, opts, today=date(2026, 12, 16))[0].status
        == "due_soon"
    )
    # Past due (2026-12-18): overdue
    assert (
        compute_forecasts(purchases, None, None, None, opts, today=date(2026, 12, 18))[0].status
        == "overdue"
    )
    # 15 days after last buy (> max(4 * 3.5, 14) == 14): inactive!
    assert (
        compute_forecasts(purchases, None, None, None, opts, today=date(2026, 12, 28))[0].status
        == "inactive"
    )


def test_long_cycle_90_day_item_does_not_go_inactive_before_due() -> None:
    """90-day staples (dishwasher salt, detergent) become due/overdue at ~90d, not inactive!"""
    opts = ForecastOptions()
    purchases = [
        _purchase("Spülmaschinensalz", "2026-01-01"),
        _purchase("Spülmaschinensalz", "2026-04-01"),  # 90d
        _purchase("Spülmaschinensalz", "2026-06-30"),  # 90d -> next due 2026-09-28
    ]

    # At 90 days (2026-09-28): due_soon (due_today=True)
    fc_due = compute_forecasts(purchases, None, None, None, opts, today=date(2026, 9, 28))[0]
    assert fc_due.status == "due_soon"
    assert fc_due.due_today is True

    # At 100 days (2026-10-08): overdue (NOT inactive!)
    fc_overdue = compute_forecasts(purchases, None, None, None, opts, today=date(2026, 10, 8))[0]
    assert fc_overdue.status == "overdue"

    # At 320 days (> 90 * 3.5 = 315d): finally inactive
    fc_inactive = compute_forecasts(purchases, None, None, None, opts, today=date(2027, 5, 17))[0]
    assert fc_inactive.status == "inactive"


def test_quantity_stretch_snooze_and_cycle_proportional_cooldown() -> None:
    """Buying 2x stretches cycle; snooze pauses without mutating history; cooldown scales."""
    opts = ForecastOptions()
    purchases = [
        _purchase("Haferdrink", "2026-11-01", qty=1.0),
        _purchase("Haferdrink", "2026-11-11", qty=1.0),
        _purchase("Haferdrink", "2026-11-21", qty=1.0),
        _purchase(
            "Haferdrink", "2026-12-01", qty=2.0
        ),  # 2x buy on 10d median -> factor 1.5 -> 15d cycle!
    ]

    fc = compute_forecasts(purchases, None, None, None, opts, today=date(2026, 12, 12))[0]
    assert fc.cycle_median == 10.0
    assert fc.quantity_factor == 1.5
    assert fc.effective_cycle == 15.0
    assert fc.next_due == "2026-12-16"
    assert fc.cooldown_days == 7  # floor(15 * 0.5)

    # Snooze until 2026-12-20
    snoozed_fc = compute_forecasts(
        purchases,
        None,
        {fc.item_key: {"snoozed_until": "2026-12-20"}},
        None,
        opts,
        today=date(2026, 12, 17),
    )[0]
    assert snoozed_fc.status == "snoozed"
    assert snoozed_fc.effective_cycle == 15.0  # statistical cycle untouched!

    # Cooldown active within 7 days of push on same last_purchase, reset once new purchase occurs
    push_state = {
        fc.item_key: {
            "last_pushed_at": "2026-12-16T08:00:00+00:00",
            "last_purchase_date": "2026-12-01",
            "push_count": 1,
        }
    }
    fc_cd = compute_forecasts(
        purchases,
        None,
        None,
        push_state,
        opts,
        today=date(2026, 12, 18),
        now_utc=datetime(2026, 12, 18, 12, 0, tzinfo=UTC),
    )[0]
    assert fc_cd.in_cooldown is True


# --------------------------------------------------------------------------------------
# Long-pause filter (ignore_long_gaps)
# --------------------------------------------------------------------------------------


def _series(summary: str, start: date, gaps: list[int]) -> list[dict[str, object]]:
    from datetime import timedelta

    day = start
    out = [_purchase(summary, day.isoformat())]
    for g in gaps:
        day = day + timedelta(days=g)
        out.append(_purchase(summary, day.isoformat()))
    return out


def test_gap_filter_split_helper() -> None:
    """Pauses: > 365 d, or > max(60, 4 x median of the other intervals)."""
    from custom_components.shopping_radar.forecast import split_long_gaps

    assert split_long_gaps([7.0, 900.0]) == ([7.0], 1)
    assert split_long_gaps([900.0]) == ([], 1)
    assert split_long_gaps([7.0, 7.0, 200.0, 7.0]) == ([7.0, 7.0, 7.0], 1)
    # long-cycle article (detergent, 90-120 days) is NOT a pause
    assert split_long_gaps([90.0, 120.0, 100.0, 110.0]) == ([90.0, 120.0, 100.0, 110.0], 0)
    # below the 60-day floor nothing counts as a pause, even if > 4x the median
    assert split_long_gaps([7.0, 7.0, 40.0]) == ([7.0, 7.0, 40.0], 0)
    assert split_long_gaps([]) == ([], 0)


def test_gap_filter_cycle_ignores_pause_and_reports_it() -> None:
    """[7, 900] -> cycle 7 (not 453), one ignored pause, purchase days unchanged."""
    today = date(2026, 12, 20)
    purchases = _series("Milch", date(2023, 1, 1), [7, 900])
    on = compute_forecasts(purchases, None, None, None, ForecastOptions(), today=today)[0]
    off = compute_forecasts(
        purchases, None, None, None, ForecastOptions(ignore_long_gaps=False), today=today
    )[0]
    assert on.cycle_median == 7.0
    assert on.ignored_gaps == 1
    assert on.purchase_days == 3
    assert on.confidence == off.confidence == "low"
    assert off.ignored_gaps == 0
    assert off.cycle_median == 453.5


def test_gap_filter_only_pause_behaves_like_single_purchase() -> None:
    """Only [900] -> no cycle at all: learning / one_off by days since last."""
    purchases = _series("Kaffee", date(2022, 1, 1), [900])
    recent = compute_forecasts(
        purchases, None, None, None, ForecastOptions(), today=date(2024, 6, 20)
    )[0]
    assert recent.status == "learning"
    assert recent.cycle_median is None and recent.next_due is None
    assert recent.ignored_gaps == 1 and recent.purchase_days == 2
    old = compute_forecasts(
        purchases, None, None, None, ForecastOptions(), today=date(2026, 12, 20)
    )[0]
    assert old.status == "one_off"


def test_gap_filter_series_without_pause_is_identical_to_before() -> None:
    """Regression guard: without a pause the filter must not change any forecast field."""
    today = date(2026, 12, 20)
    series = {
        "Milch": [7, 7, 8, 6, 7, 7, 9, 7],
        "Waschmittel": [90, 120, 100, 110, 95],
        "Salz": [30, 45, 60],
        "Reis": [14, 15, 13, 16, 14, 14],
        "Zahnpasta": [55, 60],
        "Brot": [3, 4, 3, 3, 4, 3, 5],
    }
    purchases: list[dict[str, object]] = []
    for name, gaps in series.items():
        purchases += _series(name, date(2025, 10, 1) if name == "Brot" else date(2024, 3, 1), gaps)
    on = compute_forecasts(purchases, None, None, None, ForecastOptions(), today=today)
    off = compute_forecasts(
        purchases, None, None, None, ForecastOptions(ignore_long_gaps=False), today=today
    )
    assert [f.to_dict() for f in on] == [f.to_dict() for f in off]
    assert all(f.ignored_gaps == 0 for f in on)


def test_gap_filter_switch_off_restores_old_behaviour() -> None:
    """With the option off an old import pause skews the cycle exactly like before."""
    purchases = _series("Tee", date(2023, 1, 1), [10, 10, 10, 500])
    today = date(2026, 12, 20)
    on = compute_forecasts(purchases, None, None, None, ForecastOptions(), today=today)[0]
    off = compute_forecasts(
        purchases, None, None, None, ForecastOptions(ignore_long_gaps=False), today=today
    )[0]
    assert on.cycle_median == 10.0 and on.ignored_gaps == 1
    assert off.cycle_median == 10.0 and off.ignored_gaps == 0
    assert off.iqr != on.iqr  # pause still inflated the spread


def test_gap_filter_does_not_defeat_cold_start_protection() -> None:
    """A pause must not make a thin history look trustworthy (n=2 cap, confidence, auto-push)."""
    from custom_components.shopping_radar.coordinator import is_push_candidate

    today = date(2026, 12, 20)
    opts = ForecastOptions()

    # one real interval + an old purchase before a long pause -> still "n=2": capped at due_soon
    one = [_purchase("Milch", d) for d in ("2024-01-01", "2026-12-01", "2026-12-08")]
    fc = compute_forecasts(one, None, None, None, opts, today=today)[0]
    ref = compute_forecasts(one[1:], None, None, None, opts, today=today)[0]
    assert fc.purchase_days == 3 and fc.effective_purchase_days == 2
    assert fc.status == ref.status == "due_soon"
    assert fc.confidence == ref.confidence == "low"
    assert not is_push_candidate(fc, scope="overdue_and_due_soon", min_confidence="low")

    # two real intervals around an old pause -> only 3 effective days: low, not medium
    two = [
        _purchase("Milch", d) for d in ("2024-01-01", "2024-01-08", "2026-12-01", "2026-12-08")
    ]
    fc2 = compute_forecasts(two, None, None, None, opts, today=today)[0]
    assert fc2.purchase_days == 4 and fc2.effective_purchase_days == 3
    assert fc2.confidence == "low"

    # without a pause nothing changes: effective == purchase days
    plain = [_purchase("Milch", f"2026-11-{d:02d}") for d in (1, 8, 15, 22)]
    fc3 = compute_forecasts(plain, None, None, None, opts, today=today)[0]
    assert fc3.effective_purchase_days == fc3.purchase_days == 4
    assert fc3.confidence == "medium"


def test_sorting_is_status_then_frequency_then_precision_then_due() -> None:
    """Within a status group the most-bought item comes first, not the soonest due."""
    opts = ForecastOptions()
    today = date(2026, 12, 20)

    def weekly(name: str, n: int, last: date) -> list[dict[str, object]]:
        return [
            _purchase(name, (last - timedelta(days=7 * i)).isoformat()) for i in range(n)
        ]

    # Both overdue; "Selten" is overdue longer, yet the more frequent "Oft" ranks first.
    purchases = weekly("Selten", 4, date(2026, 12, 3)) + weekly("Oft", 10, date(2026, 12, 6))
    results = compute_forecasts(purchases, None, None, None, opts, today=today)
    overdue = [f.display_name for f in results if f.status == "overdue"]
    assert overdue[:2] == ["Oft", "Selten"]


# --------------------------------------------------------------------------------------
# The same purchase on the list and on a receipt
# --------------------------------------------------------------------------------------


def _every(
    name: str, days: int, count: int, last: date, source: str = "auto", qty: float = 1.0
) -> list[dict[str, object]]:
    """``count`` purchases, one every ``days`` days, the newest one on ``last``."""
    return [
        {**_purchase(name, (last - timedelta(days=days * i)).isoformat(), qty), "source": source}
        for i in range(count)
    ]


def test_receipt_and_list_record_one_purchase_once() -> None:
    """Checked off a day after the receipt: one purchase, on the day of the receipt."""
    today = date(2026, 12, 20)
    receipts = _every("Butter", 14, 4, date(2026, 12, 10), "csv")
    listed = _every("Butter", 14, 3, date(2026, 12, 11), "auto", qty=2.0)
    only = compute_forecasts(receipts, None, None, None, ForecastOptions(), today=today)[0]
    both = compute_forecasts(receipts + listed, None, None, None, ForecastOptions(), today=today)[0]

    assert both.purchase_dates == only.purchase_dates
    assert both.cycle_median == 14.0
    assert both.total_purchases == 4
    assert both.last_qty == 2.0  # the larger quantity counts, not the sum
    assert both.receipt_days == 4


def test_purchases_near_a_receipt_are_paired_one_to_one() -> None:
    """A second purchase next to a receipt stays a purchase of its own."""
    opts = ForecastOptions()
    today = date(2026, 12, 20)
    receipts = _every("Brot", 7, 1, date(2026, 12, 10), "csv")
    listed = [
        *_every("Brot", 7, 1, date(2026, 12, 10)),  # the receipt
        *_every("Brot", 7, 1, date(2026, 12, 12)),  # bought again two days later
        *_every("Brot", 7, 1, date(2026, 12, 15)),  # too far away for the receipt
    ]
    fc = compute_forecasts(receipts + listed, None, None, None, opts, today=today)[0]
    assert fc.purchase_dates == ["2026-12-10", "2026-12-12", "2026-12-15"]
    assert fc.total_purchases == 3


# --------------------------------------------------------------------------------------
# The short list of suggestions
# --------------------------------------------------------------------------------------


def _suggested(purchases: list[dict[str, object]], today: date, **settings: object) -> list[str]:
    found = [
        f
        for f in compute_forecasts(
            purchases, None, settings, None, ForecastOptions(), today=today  # type: ignore[arg-type]
        )
        if f.suggested
    ]
    found.sort(key=lambda f: f.suggestion_rank or 0)
    assert [f.suggestion_rank for f in found] == list(range(len(found)))
    return [f.display_name for f in found]


def test_suggestions_put_what_was_bought_often_lately_first() -> None:
    """Neither the status nor purchases of last year decide the order."""
    today = date(2026, 12, 20)
    purchases = [
        # Bought weekly a year ago, now rarely (overdue)
        *_every("Müsli", 7, 20, date(2025, 11, 20)),
        *_every("Müsli", 30, 3, date(2026, 11, 18)),
        # Bought weekly these months, due tomorrow
        *_every("Brot", 7, 10, date(2026, 12, 14)),
    ]
    status = {
        f.display_name: f.status
        for f in compute_forecasts(purchases, None, None, None, ForecastOptions(), today=today)
    }
    assert status["Brot"] == "due_soon"
    assert _suggested(purchases, today)[0] == "Brot"


def test_two_purchases_are_not_enough_for_a_suggestion() -> None:
    today = date(2026, 12, 20)
    twice = _every("Honig", 20, 2, date(2026, 11, 30))
    fc = compute_forecasts(twice, None, None, None, ForecastOptions(), today=today)[0]
    assert (fc.status, fc.group) == ("due_soon", "unsure")
    assert _suggested(twice, today) == []
    assert _suggested(_every("Honig", 20, 3, date(2026, 11, 30)), today) == ["Honig"]


def test_product_left_out_on_four_shopping_trips_is_no_longer_suggested() -> None:
    """Due, but not bought four times in a row: it is not needed at the moment."""
    basket = ("Brot", "Käse", "Eier", "Reis", "Apfel")
    honey = _every("Honig", 21, 4, date(2026, 11, 1))  # due on 22 November

    def trips(count: int) -> list[dict[str, object]]:
        last = date(2026, 11, 22) + timedelta(days=3 * (count - 1))
        return [rec for name in basket for rec in _every(name, 3, count, last)]

    today = date(2026, 12, 4)
    for count, expected in ((3, True), (4, False)):
        found = compute_forecasts(
            honey + trips(count), None, None, None, ForecastOptions(), today=today
        )
        fc = next(f for f in found if f.display_name == "Honig")
        assert (fc.status, fc.skipped_trips, fc.suggested) == ("overdue", count, expected)
        assert fc.group == ("suggested" if expected else "skipped")

    # A few things picked up in between are not a shopping trip, and today is not over yet.
    small = [rec for name in basket[:4] for rec in _every(name, 3, 4, date(2026, 12, 1))]
    now = [rec for name in basket for rec in _every(name, 3, 1, today)]
    found = compute_forecasts(honey + small + now, None, None, None, ForecastOptions(), today=today)
    assert next(f for f in found if f.display_name == "Honig").skipped_trips == 0


def test_not_yet_due_is_suggested_only_within_a_week_and_after_half_the_cycle() -> None:
    last = date(2026, 12, 1)
    soap = _every("Seife", 40, 4, last)  # due on 10 January
    assert _suggested(soap, date(2026, 12, 30)) == []
    assert _suggested(soap, date(2027, 1, 3)) == ["Seife"]
    bread = _every("Brot", 7, 6, last)  # due on 8 December
    assert _suggested(bread, date(2026, 12, 2)) == []
    assert _suggested(bread, date(2026, 12, 5)) == ["Brot"]


def test_irregular_product_is_suggested_if_bought_often_lately() -> None:
    def purchases(first: date) -> list[dict[str, object]]:
        return _series("Paprika", first, [2, 2, 40, 2, 30, 2, 3, 28])

    recent = purchases(date(2026, 8, 25))
    today = date(2026, 12, 20)
    fc = compute_forecasts(recent, None, None, None, ForecastOptions(), today=today)[0]
    assert fc.status == "erratic"
    assert fc.suggested is True

    long_ago = purchases(date(2026, 5, 1))
    fc = compute_forecasts(long_ago, None, None, None, ForecastOptions(), today=today)[0]
    assert fc.suggested is False


def test_paused_and_ignored_products_are_not_suggested() -> None:
    today = date(2026, 12, 20)
    milk = _every("Milch", 7, 6, date(2026, 12, 10))
    assert _suggested(milk, today) == ["Milch"]
    assert _suggested(milk, today, milch={"snoozed_until": "2026-12-24"}) == []
    assert _suggested(milk, today, milch={"ignored": True}) == []


def test_merged_names_are_told_apart_from_automatic_spellings() -> None:
    """The panel explains both differently: only what the user has merged can be separated."""
    purchases = [
        _purchase(name, day)
        for name, day in (
            ("Bananen", "2026-12-01"),
            ("Bio Bananen", "2026-12-08"),
            ("Kochbananen", "2026-12-10"),
        )
    ]
    banana, plantain = (normalize_and_extract(n).canonical_key for n in ("Banane", "Kochbanane"))
    aliases = {plantain: banana, "obst": banana}
    fc = compute_forecasts(
        purchases, aliases, None, None, ForecastOptions(), today=date(2026, 12, 20)
    )[0]
    assert fc.merged_names == {plantain: ["Kochbananen"], "obst": []}
    assert sorted(fc.auto_variants) == ["Bananen", "Bio Bananen"]
    assert fc.purchase_days == 3
