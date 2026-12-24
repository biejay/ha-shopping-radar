"""Constants for the Shopping Radar integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final[str] = "shopping_radar"
VERSION: Final[str] = "0.6.0"

STATIC_URL_BASE: Final[str] = "/shopping_radar_static"
PANEL_URL_PATH: Final[str] = "shopping-radar"
PANEL_COMPONENT_NAME: Final[str] = "shopping-radar-panel"
PANEL_ICON: Final[str] = "mdi:radar"
PANEL_TITLE_DE: Final[str] = "Shopping Radar"
PANEL_TITLE_EN: Final[str] = "Shopping Radar"

SIGNAL_UPDATED: Final[str] = f"{DOMAIN}_updated"

STORAGE_VERSION: Final[int] = 1
STORAGE_MINOR_VERSION: Final[int] = 2

# Config Entry Data keys
CONF_TODO_ENTITY_ID: Final[str] = "todo_entity_id"
CONF_ENTITY_REGISTRY_ID: Final[str] = "entity_registry_id"

# Config Entry Options keys
CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE: Final[str] = "disappearance_counts_as_purchase"
CONF_AUTO_PUSH_ENABLED: Final[str] = "auto_push_enabled"
CONF_AUTO_PUSH_SCOPE: Final[str] = "auto_push_scope"
CONF_AUTO_PUSH_MIN_CONFIDENCE: Final[str] = "auto_push_min_confidence"
CONF_MAX_DUE_SOON_DAYS: Final[str] = "max_due_soon_days"
CONF_MAX_MISSED_CYCLES: Final[str] = "max_missed_cycles"
CONF_MAX_IQR_RATIO: Final[str] = "max_iqr_ratio"
CONF_QUANTITY_FACTOR_ENABLED: Final[str] = "quantity_factor_enabled"
CONF_APPEND_SOURCE_TAG: Final[str] = "append_source_tag"
CONF_AI_ENTITY_ID: Final[str] = "ai_entity_id"
CONF_IGNORE_LONG_GAPS: Final[str] = "ignore_long_gaps"

# Option defaults
DEFAULT_DISAPPEARANCE_COUNTS_AS_PURCHASE: Final[bool] = False
DEFAULT_AUTO_PUSH_ENABLED: Final[bool] = False
DEFAULT_AUTO_PUSH_SCOPE: Final[str] = "due_or_overdue"
DEFAULT_AUTO_PUSH_MIN_CONFIDENCE: Final[str] = "medium"
DEFAULT_MAX_DUE_SOON_DAYS: Final[int] = 5
DEFAULT_MAX_MISSED_CYCLES: Final[float] = 3.5
DEFAULT_MAX_IQR_RATIO: Final[float] = 1.5
DEFAULT_QUANTITY_FACTOR_ENABLED: Final[bool] = True
DEFAULT_APPEND_SOURCE_TAG: Final[bool] = False
DEFAULT_AI_ENTITY_ID: Final[str] = ""
DEFAULT_IGNORE_LONG_GAPS: Final[bool] = True

SOURCE_SUFFIX_DE: Final[str] = " (von Shopping Radar)"
SOURCE_SUFFIX_EN: Final[str] = " (from Shopping Radar)"

# Fixed engine constants
UNDO_WINDOW_SECONDS: Final[int] = 600  # 10 minutes
SNAPSHOT_RETENTION_DAYS: Final[int] = 30
BULK_UNKNOWN_COMPLETED_MIN_COUNT: Final[int] = 5
BULK_UNKNOWN_COMPLETED_MIN_RATIO: Final[float] = 0.30
ONE_OFF_AGING_DAYS: Final[int] = 60
MIN_CYCLE_DAYS: Final[float] = 2.0
TWO_PURCHASE_MAX_INACTIVE_DAYS: Final[int] = 365
MIN_INACTIVE_DAYS_FLOOR: Final[float] = 14.0
QUANTITY_STRETCH_DAMPENING: Final[float] = 0.5
QUANTITY_STRETCH_MAX: Final[float] = 2.0
# Long-pause filter: an interval counts as a pause (and is ignored for cycle statistics) when it is
# longer than GAP_ABSOLUTE_DAYS, or - if other intervals exist - longer than
# max(GAP_MIN_DAYS, GAP_MEDIAN_FACTOR x median of the other intervals).
GAP_ABSOLUTE_DAYS: Final[int] = 365
GAP_MIN_DAYS: Final[int] = 60
GAP_MEDIAN_FACTOR: Final[float] = 4.0
# A receipt and the shopping list often record the same purchase a day apart. Within this many days
# one entry of each side counts as one purchase.
RECEIPT_MATCH_DAYS: Final[int] = 2

# Suggestions: the short list shown first in the panel, the card, the sensors and automations.
RECENT_DAYS: Final[int] = 120  # purchases within this many days decide the order
SUGGEST_MIN_PURCHASE_DAYS: Final[int] = 3  # fewer: "still unsure"
SUGGEST_AHEAD_DAYS: Final[int] = 7  # not due yet: only if due within a week ...
SUGGEST_MIN_PROGRESS: Final[float] = 0.5  # ... and half of the cycle is over
SUGGEST_ERRATIC_MIN_RECENT: Final[int] = 3  # irregular: only if bought often lately
TRIP_MIN_PRODUCTS: Final[int] = 5  # a day with this many different products is a shopping trip
MAX_SKIPPED_TRIPS: Final[int] = 4  # due, but not bought on this many trips: no longer suggested

VALID_PUSH_SCOPES: Final[tuple[str, ...]] = (
    "overdue",
    "due_or_overdue",
    "overdue_and_due_soon",
)
VALID_CONFIDENCE_TIERS: Final[tuple[str, ...]] = ("low", "medium", "high")
CONFIDENCE_RANK: Final[dict[str, int]] = {"low": 1, "medium": 2, "high": 3}

# Service names
SERVICE_ADD_TO_LIST: Final[str] = "add_to_list"
SERVICE_PUSH_DUE_ITEMS: Final[str] = "push_due_items"
SERVICE_SNOOZE_ITEM: Final[str] = "snooze_item"
SERVICE_RECORD_PURCHASE: Final[str] = "record_purchase"
SERVICE_GET_SUGGESTIONS: Final[str] = "get_suggestions"
