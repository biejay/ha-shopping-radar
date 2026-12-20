"""Unit tests for statistical purchase interval forecasting and edge cases."""

from __future__ import annotations

from datetime import UTC, date, datetime

from custom_components.shopping_radar.forecast import (
    ForecastOptions,
    compute_forecasts,
    round_half_up,
)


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
