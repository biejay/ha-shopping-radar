"""Pure helpers for the CSV import: date/quantity parsing, row validation and grouping.

The browser parses the file and only sends the *chosen* columns, compacted into lookup tables
(unique strings) plus integer index rows.  Everything here re-validates every row on the server;
nothing the browser says about a row is trusted.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta, timezone
from typing import Any

from .matching import (
    ParsedItem,
    ignored_label_words,
    normalize_and_extract,
    resolve_canonical_key,
)

MAX_CSV_ROWS = 50_000
MAX_NAME_LEN = 250
MAX_FILENAME_LEN = 120
MAX_MAPPINGS = 10
MAX_IMPORT_RECORDS = 100
MAX_ARTICLES_RETURNED = 3000
MAX_FILTER_VALUES = 500
SAMPLE_ROWS = 20
SKIPPED_EXAMPLES_PER_REASON = 5
SKIPPED_EXAMPLES_TOTAL = 30

DATE_FORMATS: tuple[str, ...] = (
    "iso",  # YYYY-MM-DD (+ optional time / T / Z / offset)
    "ymd_slash",  # YYYY/MM/DD
    "dmy_dot",  # DD.MM.YYYY / DD.MM.YY
    "dmy_slash",  # DD/MM/YYYY
    "dmy_dash",  # DD-MM-YYYY
    "mdy_slash",  # MM/DD/YYYY
    "excel",  # Excel serial number
)
DATE_FORMAT_CHOICES: tuple[str, ...] = ("auto", *DATE_FORMATS)

EXCEL_EPOCH = date(1899, 12, 30)
EXCEL_MIN, EXCEL_MAX = 20_000, 80_000

QTY_MIN, QTY_MAX = 0.1, 999.0

# Article names that are almost never real purchases (compared on canonical keys).
_SUGGESTED_EXCLUDE_WORDS = (
    "pfand",
    "leergut",
    "summe",
    "gesamt",
    "rabatt",
    "tragetasche",
    "total",
    "discount",
    "deposit",
)
SUGGESTED_EXCLUDE_KEYS: frozenset[str] = frozenset(
    normalize_and_extract(w).canonical_key for w in _SUGGESTED_EXCLUDE_WORDS
)

SKIP_REASONS: tuple[str, ...] = (
    "filter",
    "empty_date",
    "bad_date",
    "future",
    "before_from",
    "empty_article",
    "no_key",
    "qty_nonpositive",
    "qty_too_large",
    "excluded",
)


class CsvImportError(ValueError):
    """Invalid CSV import request (carries a machine-readable code)."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


# --------------------------------------------------------------------------------------
# Dates
# --------------------------------------------------------------------------------------

_TAIL = r"(?:[\sT,]+\d{1,2}:\d{2}.*)?"
_Y4_OR_2 = r"(\d{4}|\d{2})"
_RE_ISO = re.compile(
    r"^\s*(\d{4})-(\d{1,2})-(\d{1,2})"
    r"(?:[T\s]+(\d{1,2}):(\d{2})(?::(\d{2})(?:[.,]\d+)?)?\s*(Z|z|[+-]\d{2}(?::?\d{2})?)?)?\s*$"
)
_RE_YMD_SLASH = re.compile(rf"^\s*(\d{{4}})/(\d{{1,2}})/(\d{{1,2}}){_TAIL}\s*$")
_RE_DMY_DOT = re.compile(rf"^\s*(\d{{1,2}})\.(\d{{1,2}})\.{_Y4_OR_2}{_TAIL}\s*$")
_RE_DMY_SLASH = re.compile(rf"^\s*(\d{{1,2}})/(\d{{1,2}})/{_Y4_OR_2}{_TAIL}\s*$")
_RE_DMY_DASH = re.compile(rf"^\s*(\d{{1,2}})-(\d{{1,2}})-{_Y4_OR_2}{_TAIL}\s*$")
_RE_EXCEL = re.compile(r"^\s*(\d{4,6})(?:[.,]\d+)?\s*$")

ToLocalDate = Callable[[datetime], date]


def _safe_date(y: int, m: int, d: int) -> date | None:
    try:
        return date(y, m, d)
    except ValueError:
        return None


def _year(raw: str) -> int:
    return 2000 + int(raw) if len(raw) == 2 else int(raw)


def _parse_tz(tz: str) -> timezone | None:
    if tz in ("Z", "z"):
        return UTC
    sign = -1 if tz[0] == "-" else 1
    digits = tz[1:].replace(":", "")
    hours = int(digits[:2])
    minutes = int(digits[2:4]) if len(digits) >= 4 else 0
    if hours > 14 or minutes > 59:
        return None
    return timezone(sign * timedelta(hours=hours, minutes=minutes))


def parse_date(value: str, fmt: str, to_local: ToLocalDate) -> date | None:
    """Parse one cell with an explicit format id; return None when it does not fit."""
    text = value.strip()
    if not text:
        return None

    if fmt == "iso":
        m = _RE_ISO.match(text)
        if not m:
            return None
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        day = _safe_date(y, mo, d)
        if day is None:
            return None
        if m.group(4) is not None and m.group(7):
            tz = _parse_tz(m.group(7))
            hour, minute = int(m.group(4)), int(m.group(5))
            if tz is None or hour > 23 or minute > 59:
                return None
            second = int(m.group(6) or 0)
            if second > 59:
                return None
            aware = datetime(y, mo, d, hour, minute, second, tzinfo=tz)
            # Timestamps with a zone belong to the *local* calendar day of the household.
            return to_local(aware)
        return day

    if fmt == "excel":
        m = _RE_EXCEL.match(text)
        if not m:
            return None
        serial = int(m.group(1))
        if not EXCEL_MIN <= serial <= EXCEL_MAX:
            return None
        return EXCEL_EPOCH + timedelta(days=serial)

    pattern, order = {
        "ymd_slash": (_RE_YMD_SLASH, "ymd"),
        "dmy_dot": (_RE_DMY_DOT, "dmy"),
        "dmy_slash": (_RE_DMY_SLASH, "dmy"),
        "dmy_dash": (_RE_DMY_DASH, "dmy"),
        "mdy_slash": (_RE_DMY_SLASH, "mdy"),
    }.get(fmt, (None, ""))
    if pattern is None:
        return None
    m = pattern.match(text)
    if not m:
        return None
    a, b, c = m.group(1), m.group(2), m.group(3)
    if order == "ymd":
        return _safe_date(int(a), int(b), int(c))
    if order == "dmy":
        return _safe_date(_year(c), int(b), int(a))
    return _safe_date(_year(c), int(a), int(b))  # mdy


@dataclass
class DateDetection:
    """Result of format auto-detection across all non-empty date cells."""

    format: str | None
    ambiguous: bool
    valid: int
    total: int
    per_format: dict[str, int] = field(default_factory=dict)


def detect_date_format(values: Counter[str], to_local: ToLocalDate) -> DateDetection:
    """Pick the format that parses the most (occurrence-weighted) non-empty values."""
    items = [(v.strip(), n) for v, n in values.items() if v.strip()]
    total = sum(n for _, n in items)
    if total == 0:
        return DateDetection(None, False, 0, 0)

    counts: dict[str, int] = {}
    for fmt in DATE_FORMATS:
        counts[fmt] = sum(n for v, n in items if parse_date(v, fmt, to_local) is not None)

    # Excel serials are only plausible if the column is (almost) purely such numbers.
    if counts["excel"] < total * 0.9:
        counts["excel"] = 0

    best = max(counts.values())
    if best == 0:
        return DateDetection(None, False, 0, total, counts)

    candidates = [f for f in DATE_FORMATS if counts[f] == best]
    # Tie-break: day-first (German) beats month-first.
    chosen = next((f for f in candidates if f != "mdy_slash"), candidates[0])
    ambiguous = "dmy_slash" in candidates and "mdy_slash" in candidates
    return DateDetection(chosen, ambiguous, best, total, counts)


# --------------------------------------------------------------------------------------
# Quantity
# --------------------------------------------------------------------------------------

_NUM = r"\d[\d.,]*"
_UNITS = (
    "kg|g|mg|ml|cl|dl|l|ltr|liter|litre|gramm|gram|kilo|kilogramm|oz|lb|lbs|"
    "gr|kgs|mgs|mls|liters|litres"
)
_RE_QTY_PLAIN = re.compile(rf"^([+-]?)({_NUM})$")
_RE_QTY_PIECES = re.compile(
    rf"^(?:({_NUM})\s*(?:[x×]|stk\.?|st\.?|stück|stueck|pcs?\.?|pieces?|pack(?:ung)?(?:en|s)?)"
    rf"|[x×]\s*({_NUM}))$",
    re.IGNORECASE,
)
_RE_QTY_UNIT = re.compile(rf"^([+-]?{_NUM})\s*(?:{_UNITS})\.?$", re.IGNORECASE)


def _to_float(raw: str) -> float | None:
    """Parse '1,5' / '1.5' / '1.000,5' / '1,000.5'; None if it is not a sane number."""
    s = raw
    has_dot, has_comma = "." in s, "," in s
    if has_dot and has_comma:
        decimal = "," if s.rfind(",") > s.rfind(".") else "."
        thousands = "." if decimal == "," else ","
        s = s.replace(thousands, "").replace(decimal, ".")
    elif has_dot or has_comma:
        sep = "." if has_dot else ","
        parts = s.split(sep)
        if len(parts) > 2:
            # only thousands groups allowed: 1.000.000
            if not all(len(p) == 3 for p in parts[1:]):
                return None
            s = "".join(parts)
        else:
            s = f"{parts[0]}.{parts[1]}"
    if not re.fullmatch(r"\d+(?:\.\d+)?", s):
        return None
    try:
        return float(s)
    except ValueError:
        return None


@dataclass(frozen=True)
class QtyResult:
    """Outcome of reading one quantity cell."""

    status: str  # ok | empty | unit | text | nonpositive | too_large
    value: float | None


def parse_quantity(value: str) -> QtyResult:
    """Interpret a quantity cell (German/English decimals, '2x', '2 Stk', units, negatives)."""
    text = value.strip().replace("−", "-")
    if not text:
        return QtyResult("empty", None)

    m = _RE_QTY_PLAIN.match(text)
    if m:
        num = _to_float(m.group(2))
        if num is None:
            return QtyResult("text", 1.0)
        return _finish_qty(-num if m.group(1) == "-" else num)

    m = _RE_QTY_PIECES.match(text)
    if m:
        num = _to_float(m.group(1) or m.group(2))
        if num is None:
            return QtyResult("text", 1.0)
        return _finish_qty(num)

    m = _RE_QTY_UNIT.match(text)
    if m:
        # A weight/volume is not a count: 500 g must never become quantity 500.
        return QtyResult("unit", 1.0)

    return QtyResult("text", 1.0)


def _finish_qty(num: float) -> QtyResult:
    if num <= 0:
        return QtyResult("nonpositive", None)
    if num > QTY_MAX:
        return QtyResult("too_large", None)
    return QtyResult("ok", round(max(QTY_MIN, num), 2))


# --------------------------------------------------------------------------------------
# Request / context / analysis
# --------------------------------------------------------------------------------------


@dataclass
class CsvRequest:
    """Validated compact CSV payload."""

    dates: list[str]
    names: list[str]
    qtys: list[str]
    filters: list[str]
    rows: list[tuple[int, int, int, int]]
    date_format: str = "auto"
    date_from: date | None = None
    excluded: frozenset[str] = frozenset()
    filter_selected: frozenset[str] | None = None
    filename: str = ""


def _str_table(raw: Any, name: str, max_len: int) -> list[str]:
    if not isinstance(raw, list):
        raise CsvImportError("invalid_input", f"'{name}' must be a list.")
    if len(raw) > MAX_CSV_ROWS:
        raise CsvImportError("too_many_rows", f"Too many rows (max {MAX_CSV_ROWS}).")
    out: list[str] = []
    for item in raw:
        if not isinstance(item, str):
            raise CsvImportError("invalid_input", f"'{name}' must contain only strings.")
        out.append(item[:max_len])
    return out


def build_request(msg: dict[str, Any]) -> CsvRequest:
    """Validate and normalize the websocket payload (raises CsvImportError)."""
    dates = _str_table(msg.get("dates", []), "dates", 60)
    names = _str_table(msg.get("names", []), "names", 2000)
    qtys = _str_table(msg.get("qtys", []), "qtys", 60)
    filters = _str_table(msg.get("filters", []), "filters", 2000)

    raw_rows = msg.get("rows")
    if not isinstance(raw_rows, list):
        raise CsvImportError("invalid_input", "'rows' must be a list.")
    if len(raw_rows) > MAX_CSV_ROWS:
        raise CsvImportError("too_many_rows", f"Too many rows (max {MAX_CSV_ROWS}).")

    rows: list[tuple[int, int, int, int]] = []
    limits = (len(dates), len(names), len(qtys), len(filters))
    for idx, row in enumerate(raw_rows):
        if not isinstance(row, list) or len(row) != 4:
            raise CsvImportError(
                "invalid_input", f"Row {idx + 1} must be [date, name, qty, filter]."
            )
        for pos, (val, lim) in enumerate(zip(row, limits, strict=True)):
            if isinstance(val, bool) or not isinstance(val, int) or not -1 <= val < lim:
                raise CsvImportError(
                    "invalid_input", f"Row {idx + 1}: bad index at position {pos}."
                )
        rows.append((row[0], row[1], row[2], row[3]))

    fmt = msg.get("date_format") or "auto"
    if fmt not in DATE_FORMAT_CHOICES:
        raise CsvImportError("invalid_input", "Unknown date format.")

    date_from: date | None = None
    if msg.get("date_from"):
        try:
            date_from = date.fromisoformat(str(msg["date_from"]).strip()[:10])
        except ValueError as err:
            raise CsvImportError("invalid_date", "'date_from' must be YYYY-MM-DD.") from err

    excluded_raw = msg.get("excluded") or []
    if not isinstance(excluded_raw, list) or not all(isinstance(x, str) for x in excluded_raw):
        raise CsvImportError("invalid_input", "'excluded' must be a list of strings.")

    selected_raw = msg.get("filter_selected")
    filter_selected: frozenset[str] | None = None
    if selected_raw is not None:
        if not isinstance(selected_raw, list) or not all(isinstance(x, str) for x in selected_raw):
            raise CsvImportError("invalid_input", "'filter_selected' must be a list of strings.")
        filter_selected = frozenset(x.strip() for x in selected_raw)

    return CsvRequest(
        dates=dates,
        names=names,
        qtys=qtys,
        filters=filters,
        rows=rows,
        date_format=fmt,
        date_from=date_from,
        excluded=frozenset(x.strip() for x in excluded_raw),
        filter_selected=filter_selected,
        filename=str(msg.get("filename") or "").strip()[:MAX_FILENAME_LEN],
    )


class CsvContext:
    """Everything the analysis needs to know about the target list."""

    def __init__(
        self,
        purchases: list[dict[str, Any]],
        aliases: dict[str, str],
        today: date,
        to_local: ToLocalDate,
    ) -> None:
        self.today = today
        self.aliases = aliases
        self.to_local = to_local
        self._name_cache: dict[str, ParsedItem] = {}
        self.existing_index: set[tuple[str, str]] = set()
        self.existing_keys: set[str] = set()
        for p in purchases:
            if p.get("status", "active") != "active":
                continue
            summary = str(p.get("raw_summary") or "").strip()
            datum = str(p.get("datum") or "").strip()[:10]
            if not summary or not datum:
                continue
            parsed = self.parse_name(summary, p.get("raw_description"))
            if not parsed.canonical_key:
                continue
            key = resolve_canonical_key(parsed.canonical_key, aliases)
            self.existing_keys.add(key)
            self.existing_index.add((key, datum))

    def parse_name(self, name: str, description: str | None = None) -> ParsedItem:
        """Cached normalize_and_extract (names repeat a lot in big files)."""
        cache_key = name if description is None else f"{name}\x00{description}"
        cached = self._name_cache.get(cache_key)
        if cached is None:
            cached = normalize_and_extract(name, description)
            self._name_cache[cache_key] = cached
        return cached


@dataclass
class _Group:
    key: str
    day: date
    qty: float
    raw_name: str
    rows: int = 1


@dataclass
class _ArticleStat:
    key: str
    names: Counter[str] = field(default_factory=Counter)
    count: int = 0
    first: date | None = None
    last: date | None = None


@dataclass
class RowInfo:
    """Per-row decision (kept for the sample / skipped-example tables)."""

    status: str  # ok | skipped | duplicate
    reason: str | None = None
    day: date | None = None
    key: str | None = None
    qty: float | None = None


@dataclass
class CsvAnalysis:
    """Complete result of validating a CSV payload against a list."""

    request: CsvRequest
    detection: DateDetection
    used_format: str | None
    rows_total: int = 0
    skipped: Counter[str] = field(default_factory=Counter)
    duplicates: int = 0
    merged_rows: int = 0
    hints: Counter[str] = field(default_factory=Counter)
    groups: dict[tuple[str, date], _Group] = field(default_factory=dict)
    imported_groups: list[_Group] = field(default_factory=list)
    articles: dict[str, _ArticleStat] = field(default_factory=dict)
    infos: list[RowInfo] = field(default_factory=list)
    filter_counts: Counter[str] = field(default_factory=Counter)

    @property
    def purchases(self) -> int:
        return len(self.imported_groups)

    @property
    def skipped_total(self) -> int:
        return sum(self.skipped.values())

    @property
    def date_range(self) -> tuple[date, date] | None:
        if not self.imported_groups:
            return None
        days = [g.day for g in self.imported_groups]
        return min(days), max(days)


def analyze(req: CsvRequest, ctx: CsvContext) -> CsvAnalysis:  # noqa: C901
    """Validate every row, group same-day rows, and detect duplicates against the list."""
    # --- 1. filter column ------------------------------------------------------------
    use_filter = req.filter_selected is not None
    active: list[int] = []
    infos: list[RowInfo | None] = [None] * len(req.rows)
    skipped: Counter[str] = Counter()
    filter_counts: Counter[str] = Counter()
    for i, (_di, _ni, _qi, fi) in enumerate(req.rows):
        if fi >= 0:
            filter_counts[req.filters[fi].strip()] += 1
        if use_filter:
            val = req.filters[fi].strip() if fi >= 0 else ""
            if val not in (req.filter_selected or frozenset()):
                skipped["filter"] += 1
                infos[i] = RowInfo("skipped", "filter")
                continue
        active.append(i)

    # --- 2. date format ----------------------------------------------------------------
    date_counts: Counter[str] = Counter(
        req.dates[req.rows[i][0]] for i in active if req.rows[i][0] >= 0
    )
    detection = detect_date_format(date_counts, ctx.to_local)
    used_format = detection.format if req.date_format == "auto" else req.date_format
    parsed_dates: dict[int, date | None] = {}

    def day_for(di: int) -> date | None:
        if di not in parsed_dates:
            parsed_dates[di] = (
                parse_date(req.dates[di], used_format, ctx.to_local) if used_format else None
            )
        return parsed_dates[di]

    result = CsvAnalysis(
        request=req,
        detection=detection,
        used_format=used_format,
        rows_total=len(req.rows),
        skipped=skipped,
        infos=[],
        filter_counts=filter_counts,
    )

    # --- 3. per-row checks ------------------------------------------------------------
    groups: dict[tuple[str, date], _Group] = {}
    articles: dict[str, _ArticleStat] = {}
    row_group: dict[int, tuple[str, date]] = {}
    row_hints: dict[int, str] = {}

    for i in active:
        di, ni, qi, _fi = req.rows[i]

        if di < 0 or not req.dates[di].strip():
            skipped["empty_date"] += 1
            infos[i] = RowInfo("skipped", "empty_date")
            continue
        day = day_for(di)
        if day is None:
            skipped["bad_date"] += 1
            infos[i] = RowInfo("skipped", "bad_date")
            continue

        name = req.names[ni].strip()[:MAX_NAME_LEN] if ni >= 0 else ""
        if not name:
            skipped["empty_article"] += 1
            infos[i] = RowInfo("skipped", "empty_article", day)
            continue
        parsed = ctx.parse_name(name)
        if not parsed.canonical_key:
            skipped["no_key"] += 1
            infos[i] = RowInfo("skipped", "no_key", day)
            continue
        key = resolve_canonical_key(parsed.canonical_key, ctx.aliases)

        qty_text = req.qtys[qi] if qi >= 0 else ""
        qres = parse_quantity(qty_text)
        hint: str | None = None
        if qres.status == "empty":
            qty = parsed.quantity  # no cell value: a quantity inside the name ("2x Milch") wins
        elif qres.status in ("nonpositive", "too_large"):
            reason = "qty_nonpositive" if qres.status == "nonpositive" else "qty_too_large"
            skipped[reason] += 1
            infos[i] = RowInfo("skipped", reason, day, key)
            continue
        else:
            qty = qres.value or 1.0
            if qres.status == "unit":
                hint = "unit"
            elif qres.status == "text":
                hint = "qty_unreadable"

        if day > ctx.today:
            skipped["future"] += 1
            infos[i] = RowInfo("skipped", "future", day, key, qty)
            continue
        if req.date_from is not None and day < req.date_from:
            skipped["before_from"] += 1
            infos[i] = RowInfo("skipped", "before_from", day, key, qty)
            continue

        stat = articles.get(key)
        if stat is None:
            stat = articles[key] = _ArticleStat(key)
        stat.names[parsed.clean_display or name] += 1
        stat.count += 1
        stat.first = day if stat.first is None or day < stat.first else stat.first
        stat.last = day if stat.last is None or day > stat.last else stat.last

        if key in req.excluded:
            skipped["excluded"] += 1
            infos[i] = RowInfo("skipped", "excluded", day, key, qty)
            continue

        gkey = (key, day)
        grp = groups.get(gkey)
        if grp is None:
            groups[gkey] = _Group(key, day, qty, name)
        else:
            grp.qty += qty
            grp.rows += 1
        infos[i] = RowInfo("ok", None, day, key, qty)
        row_group[i] = gkey
        if hint:
            row_hints[i] = hint

    # --- 4. duplicates vs. the existing list ------------------------------------------
    imported: list[_Group] = []
    dup_groups: set[tuple[str, date]] = set()
    for gkey, grp in groups.items():
        if (grp.key, grp.day.isoformat()) in ctx.existing_index:
            dup_groups.add(gkey)
            result.duplicates += grp.rows
        else:
            grp.qty = round(min(QTY_MAX, grp.qty), 2)
            result.merged_rows += grp.rows - 1
            imported.append(grp)
    imported.sort(key=lambda g: (g.day, g.key))

    for i, gkey in row_group.items():
        info = infos[i]
        assert info is not None
        if gkey in dup_groups:
            info.status = "duplicate"
            info.reason = "duplicate"
        elif i in row_hints:
            result.hints[row_hints[i]] += 1

    result.groups = groups
    result.imported_groups = imported
    result.articles = articles
    result.infos = [x if x is not None else RowInfo("skipped", "bad_date") for x in infos]
    return result


# --------------------------------------------------------------------------------------
# Serialization of the analysis for the preview
# --------------------------------------------------------------------------------------


def _row_view(req: CsvRequest, idx: int, info: RowInfo) -> dict[str, Any]:
    di, ni, qi, _fi = req.rows[idx]
    return {
        "row": idx + 1,
        "raw_date": req.dates[di] if di >= 0 else "",
        "raw_name": req.names[ni] if ni >= 0 else "",
        "raw_qty": req.qtys[qi] if qi >= 0 else "",
        "date": info.day.isoformat() if info.day else None,
        "qty": info.qty,
        "status": info.status,
        "reason": info.reason,
    }


def serialize_preview(an: CsvAnalysis, ctx: CsvContext) -> dict[str, Any]:
    """Compact JSON-able preview for the panel."""
    req = an.request
    sample = [_row_view(req, i, an.infos[i]) for i in range(min(SAMPLE_ROWS, len(an.infos)))]

    per_reason: Counter[str] = Counter()
    examples: list[dict[str, Any]] = []
    for i, info in enumerate(an.infos):
        if info.status == "ok":
            continue
        reason = info.reason or "bad_date"
        if per_reason[reason] >= SKIPPED_EXAMPLES_PER_REASON:
            continue
        per_reason[reason] += 1
        examples.append(_row_view(req, i, info))
        if len(examples) >= SKIPPED_EXAMPLES_TOTAL:
            break

    article_rows = sorted(an.articles.values(), key=lambda a: (-a.count, a.key))
    articles = [
        {
            "key": a.key,
            "name": a.names.most_common(1)[0][0] if a.names else a.key,
            "count": a.count,
            "date_from": a.first.isoformat() if a.first else None,
            "date_to": a.last.isoformat() if a.last else None,
            "variants": [n for n, _ in a.names.most_common(6)],
            "variant_words": sorted({w for n in a.names for w in ignored_label_words(n)}),
            "known": a.key in ctx.existing_keys,
            "suggest_exclude": a.key in SUGGESTED_EXCLUDE_KEYS,
        }
        for a in article_rows[:MAX_ARTICLES_RETURNED]
    ]

    rng = an.date_range
    filter_values = [
        {"value": v, "count": n}
        for v, n in sorted(an.filter_counts.items(), key=lambda kv: (-kv[1], kv[0]))[
            :MAX_FILTER_VALUES
        ]
    ]
    new_keys = {g.key for g in an.imported_groups} - ctx.existing_keys

    return {
        "date": {
            "format": an.used_format,
            "detected": an.detection.format,
            "ambiguous": an.detection.ambiguous and req.date_format == "auto",
            "valid": an.detection.valid,
            "total": an.detection.total,
        },
        "totals": {
            "rows": an.rows_total,
            "purchases": an.purchases,
            "merged_rows": an.merged_rows,
            "new_articles": len(new_keys),
            "duplicates": an.duplicates,
            "skipped": dict(an.skipped),
            "skipped_total": an.skipped_total,
            "hints": dict(an.hints),
            "date_from": rng[0].isoformat() if rng else None,
            "date_to": rng[1].isoformat() if rng else None,
        },
        "articles": articles,
        "articles_total": len(an.articles),
        "filter_values": filter_values,
        "sample": sample,
        "skipped_examples": examples,
    }


# --------------------------------------------------------------------------------------
# Stored import records and remembered column mappings
# --------------------------------------------------------------------------------------


def sanitize_import_records(raw: Any) -> list[dict[str, Any]]:
    """Validate the persisted/backup list of CSV import records."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError("'csv_imports' must be a list.")
    out: list[dict[str, Any]] = []
    for item in raw[-MAX_IMPORT_RECORDS:]:
        if not isinstance(item, dict):
            continue
        rid = str(item.get("id") or "").strip()[:36]
        if not rid:
            continue
        try:
            count = max(0, int(item.get("count", 0)))
        except (TypeError, ValueError):
            count = 0
        rec: dict[str, Any] = {
            "id": rid,
            "filename": str(item.get("filename") or "").strip()[:MAX_FILENAME_LEN],
            "imported_at": str(item.get("imported_at") or "").strip()[:40],
            "count": count,
            "date_from": None,
            "date_to": None,
        }
        for k in ("date_from", "date_to"):
            val = item.get(k)
            if val:
                try:
                    rec[k] = date.fromisoformat(str(val).strip()[:10]).isoformat()
                except ValueError:
                    rec[k] = None
        out.append(rec)
    return out


def _clean_str(val: Any, limit: int = 250) -> str | None:
    if val is None:
        return None
    text = str(val).strip()[:limit]
    return text or None


def sanitize_mapping(raw: Any) -> dict[str, Any] | None:
    """Validate a remembered column mapping sent by the browser."""
    if not isinstance(raw, dict):
        return None
    key = _clean_str(raw.get("key"), 500)
    date_col = _clean_str(raw.get("date"))
    article_col = _clean_str(raw.get("article"))
    if not key or not date_col or not article_col:
        return None
    fmt = raw.get("date_format") or "auto"
    if fmt not in DATE_FORMAT_CHOICES:
        fmt = "auto"
    values_raw = raw.get("filter_values")
    filter_values: list[str] | None = None
    if isinstance(values_raw, list):
        filter_values = [str(v).strip()[:250] for v in values_raw[:MAX_FILTER_VALUES]]
    return {
        "key": key,
        "date": date_col,
        "article": article_col,
        "qty": _clean_str(raw.get("qty")),
        "filter": _clean_str(raw.get("filter")),
        "filter_values": filter_values if _clean_str(raw.get("filter")) else None,
        "date_format": fmt,
        "has_header": bool(raw.get("has_header", True)),
    }
