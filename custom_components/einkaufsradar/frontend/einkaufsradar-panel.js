/**
 * Einkaufsradar Full-Screen Sidebar Panel (<einkaufsradar-panel>)
 *
 * Security & Performance Guarantees:
 * - Zero dynamic innerHTML interpolation: all user/list strings rendered strictly via textContent.
 * - set hass() stores the reference without re-rendering on unrelated household state changes.
 * - Live updates driven exclusively by domain WebSocket subscription (einkaufsradar/subscribe).
 */

const PANEL_STYLES = `
  :host {
    display: block;
    min-height: 100vh;
    background: var(--primary-background-color, #f5f7fa);
    color: var(--primary-text-color, #1c1e21);
    font-family: var(--paper-font-body1_-_font-family, Roboto, system-ui, -apple-system, sans-serif);
    box-sizing: border-box;
  }
  *, *::before, *::after {
    box-sizing: inherit;
  }
  .topbar {
    position: sticky;
    top: 0;
    z-index: 10;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 10px 20px;
    background: var(--app-header-background-color, var(--card-background-color, #ffffff));
    color: var(--app-header-text-color, var(--primary-text-color, #1c1e21));
    border-bottom: 1px solid var(--divider-color, rgba(0, 0, 0, 0.1));
    flex-wrap: wrap;
  }
  .topbar-left {
    display: flex;
    align-items: center;
    gap: 10px;
    min-width: 0;
  }
  .menu-btn-fallback {
    background: transparent;
    border: none;
    color: inherit;
    font-size: 22px;
    cursor: pointer;
    padding: 6px 8px;
    border-radius: 8px;
    line-height: 1;
  }
  .brand-title {
    font-size: 20px;
    font-weight: 600;
    margin: 0;
    white-space: nowrap;
  }
  .topbar-right {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
  }
  .select-input, .text-input {
    background: var(--card-background-color, #ffffff);
    color: var(--primary-text-color, #1c1e21);
    border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.18));
    border-radius: 8px;
    padding: 7px 11px;
    font-size: 14px;
    font-family: inherit;
  }
  .status-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 500;
    background: rgba(16, 185, 129, 0.15);
    color: var(--success-color, #059669);
  }
  .status-pill.offline {
    background: rgba(239, 68, 68, 0.15);
    color: var(--error-color, #dc2626);
  }
  .container {
    max-width: 1180px;
    margin: 0 auto;
    padding: 20px;
    padding-bottom: 92px;
  }
  .banner {
    padding: 12px 16px;
    border-radius: 10px;
    margin-bottom: 16px;
    font-size: 14px;
    line-height: 1.45;
    background: rgba(245, 158, 11, 0.14);
    border: 1px solid rgba(245, 158, 11, 0.4);
    color: var(--primary-text-color);
  }
  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 12px;
    margin-bottom: 18px;
  }
  .kpi-card {
    background: var(--card-background-color, #ffffff);
    border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.1));
    border-radius: 12px;
    padding: 14px 16px;
    cursor: pointer;
    text-align: left;
    transition: transform 0.12s ease, border-color 0.12s ease;
  }
  .kpi-card:hover {
    transform: translateY(-1px);
    border-color: var(--primary-color, #03a9f4);
  }
  .kpi-label {
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--secondary-text-color, #6b7280);
    margin-bottom: 4px;
  }
  .kpi-value {
    font-size: 28px;
    font-weight: 700;
    line-height: 1.15;
  }
  .kpi-overdue .kpi-value { color: var(--error-color, #dc2626); }
  .kpi-duesoon .kpi-value { color: var(--warning-color, #d97706); }
  .kpi-ok .kpi-value { color: var(--success-color, #059669); }
  .kpi-learning .kpi-value { color: var(--primary-color, #0284c7); }

  .tabs {
    display: flex;
    gap: 6px;
    border-bottom: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    margin-bottom: 16px;
    overflow-x: auto;
  }
  .tab-btn {
    background: transparent;
    border: none;
    border-bottom: 3px solid transparent;
    color: var(--secondary-text-color, #6b7280);
    font-size: 14px;
    font-weight: 600;
    padding: 10px 16px;
    cursor: pointer;
    white-space: nowrap;
    font-family: inherit;
  }
  .tab-btn.active {
    color: var(--primary-color, #0284c7);
    border-bottom-color: var(--primary-color, #0284c7);
  }

  .toolbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    margin-bottom: 14px;
    flex-wrap: wrap;
  }
  .filter-pills {
    display: flex;
    gap: 6px;
    flex-wrap: wrap;
  }
  .fpill {
    background: var(--card-background-color, #ffffff);
    color: var(--secondary-text-color, #6b7280);
    border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.15));
    border-radius: 999px;
    padding: 5px 12px;
    font-size: 13px;
    font-weight: 500;
    cursor: pointer;
    font-family: inherit;
  }
  .fpill.active {
    background: var(--primary-color, #0284c7);
    color: var(--text-primary-color, #ffffff);
    border-color: var(--primary-color, #0284c7);
  }

  .item-list {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .item-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    background: var(--card-background-color, #ffffff);
    border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.1));
    border-radius: 12px;
    padding: 12px 16px;
    flex-wrap: wrap;
  }
  .item-left {
    display: flex;
    align-items: center;
    gap: 12px;
    flex: 1 1 260px;
    min-width: 0;
  }
  .item-chk {
    width: 18px;
    height: 18px;
    cursor: pointer;
    accent-color: var(--primary-color, #0284c7);
    flex-shrink: 0;
  }
  .item-main {
    flex: 1;
    min-width: 0;
  }
  .item-title-line {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }
  .item-name-btn {
    background: none;
    border: none;
    padding: 0;
    margin: 0;
    font-size: 15px;
    font-weight: 600;
    color: var(--primary-text-color);
    cursor: pointer;
    text-align: left;
    font-family: inherit;
  }
  .item-name-btn:hover {
    color: var(--primary-color, #0284c7);
    text-decoration: underline;
  }
  .badge {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 600;
  }
  .badge-overdue { background: rgba(239, 68, 68, 0.15); color: var(--error-color, #dc2626); }
  .badge-duesoon { background: rgba(245, 158, 11, 0.16); color: var(--warning-color, #d97706); }
  .badge-ok { background: rgba(16, 185, 129, 0.15); color: var(--success-color, #059669); }
  .badge-learning { background: rgba(2, 132, 199, 0.14); color: var(--primary-color, #0284c7); }
  .badge-muted { background: rgba(107, 114, 128, 0.15); color: var(--secondary-text-color, #6b7280); }

  .item-sub {
    font-size: 13px;
    color: var(--secondary-text-color, #6b7280);
    margin-top: 4px;
  }
  .progress-track {
    height: 6px;
    max-width: 340px;
    background: var(--divider-color, rgba(0, 0, 0, 0.1));
    border-radius: 999px;
    overflow: hidden;
    margin-top: 7px;
  }
  .progress-fill {
    height: 100%;
    border-radius: 999px;
    transition: width 0.2s ease;
  }
  .fill-ok { background: var(--success-color, #10b981); }
  .fill-warn { background: var(--warning-color, #f59e0b); }
  .fill-danger { background: var(--error-color, #ef4444); }

  .item-actions {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  .btn {
    border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.16));
    background: var(--card-background-color, #ffffff);
    color: var(--primary-text-color);
    border-radius: 8px;
    padding: 6px 11px;
    font-size: 13px;
    font-weight: 500;
    cursor: pointer;
    font-family: inherit;
  }
  .btn:hover {
    border-color: var(--primary-color, #0284c7);
  }
  .btn-primary {
    background: var(--primary-color, #0284c7);
    color: var(--text-primary-color, #ffffff);
    border-color: var(--primary-color, #0284c7);
  }
  .btn-danger {
    color: var(--error-color, #dc2626);
    border-color: rgba(239, 68, 68, 0.35);
  }

  .card-box {
    background: var(--card-background-color, #ffffff);
    border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.1));
    border-radius: 12px;
    padding: 16px;
    margin-bottom: 16px;
  }
  .card-box h3 {
    margin: 0 0 12px 0;
    font-size: 15px;
  }
  .form-row {
    display: flex;
    gap: 10px;
    flex-wrap: wrap;
    align-items: center;
  }
  .batch-box {
    border: 1px solid rgba(2, 132, 199, 0.35);
    background: rgba(2, 132, 199, 0.05);
    border-radius: 12px;
    padding: 10px 14px;
    margin-bottom: 10px;
  }
  .batch-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    margin-bottom: 8px;
    font-size: 13px;
    font-weight: 600;
  }

  .selection-bar {
    position: fixed;
    left: 50%;
    bottom: 20px;
    transform: translateX(-50%);
    z-index: 25;
    display: flex;
    align-items: center;
    gap: 12px;
    background: var(--card-background-color, #ffffff);
    border: 2px solid var(--primary-color, #0284c7);
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.22);
    padding: 10px 18px;
    border-radius: 999px;
  }

  .modal-backdrop {
    position: fixed;
    inset: 0;
    z-index: 40;
    background: rgba(0, 0, 0, 0.45);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 16px;
  }
  .modal {
    background: var(--card-background-color, #ffffff);
    color: var(--primary-text-color);
    border-radius: 14px;
    max-width: 560px;
    width: 100%;
    max-height: 88vh;
    overflow-y: auto;
    padding: 20px;
    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.3);
  }
  .modal-header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 12px;
    margin-bottom: 14px;
  }
  .modal-header h2 {
    margin: 0;
    font-size: 18px;
  }
  .stat-grid {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 10px;
    margin-bottom: 14px;
  }
  .stat-cell {
    background: var(--primary-background-color, #f5f7fa);
    border-radius: 8px;
    padding: 10px;
    font-size: 13px;
  }
  .stat-cell strong {
    display: block;
    font-size: 15px;
    margin-top: 2px;
  }
  .chip-list {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin: 8px 0 14px;
  }
  .chip {
    background: var(--primary-background-color, #f5f7fa);
    border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 12px;
  }
  .section-divider {
    border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    margin: 14px 0;
    padding-top: 14px;
  }
  .empty-state {
    text-align: center;
    padding: 36px 20px;
    color: var(--secondary-text-color, #6b7280);
    background: var(--card-background-color, #ffffff);
    border: 1px dashed var(--divider-color, rgba(0, 0, 0, 0.18));
    border-radius: 12px;
  }
  .toast {
    position: fixed;
    right: 20px;
    bottom: 20px;
    z-index: 50;
    background: var(--primary-text-color, #1c1e21);
    color: var(--card-background-color, #ffffff);
    padding: 10px 16px;
    border-radius: 10px;
    font-size: 13px;
    box-shadow: 0 6px 18px rgba(0, 0, 0, 0.25);
  }
`;

const I18N = {
  de: {
    title: "Einkaufsradar",
    connected: "Verbunden",
    unavailable: "Liste nicht erreichbar",
    openCount: (n) => `${n} offen`,
    kpiOverdue: "Überfällig",
    kpiDueSoon: "Heute / Bald fällig",
    kpiOk: "Im Rhythmus",
    kpiLearning: "In Lernphase (1/2)",
    tabSuggestions: "Vorschläge",
    tabProducts: "Produkte",
    tabHistory: "Verlauf",
    filterActionable: "Alle Vorschläge",
    filterOverdue: "Überfällig",
    filterDueSoon: "Heute & Bald fällig",
    filterOnList: "Bereits auf Liste",
    filterAll: "Alle",
    filterActive: "Aktiv (≥2 Käufe)",
    filterLearning: "Lernphase (1/2)",
    filterSnoozed: "Pausiert",
    filterInactive: "Unregelmäßig / Inaktiv",
    filterOneOff: "Einmalkäufe",
    filterIgnored: "Ignoriert",
    searchPlaceholder: "Produkt suchen…",
    addToList: "+ Auf Liste",
    onList: "✓ Auf Liste",
    snooze3: "⏳ +3d",
    snooze7: "⏳ +7d",
    unsnooze: "Pause aufheben",
    dueToday: "Heute fällig",
    overdueBy: (d) => (d === 1 ? "1 Tag überfällig" : `${d} Tage überfällig`),
    dueIn: (d) => (d === 1 ? "In 1 Tag fällig" : `In ${d} Tagen fällig`),
    firstTrend: "Erste Tendenz (2 Käufe)",
    learningBadge: "Lernphase (1/2)",
    snoozedUntil: (dt) => `Pausiert bis ${dt}`,
    confHigh: "Konfidenz: Hoch",
    confMed: "Konfidenz: Mittel",
    confLow: "Konfidenz: Gering",
    subCycle: (ago, cyc, days) => `Zuletzt vor ${ago} d · Ø alle ${cyc} d (${days} Kauftage)`,
    subSingle: (ago) => `1. Kauf vor ${ago} d erfasst – ab dem 2. Kauf startet die Prognose`,
    emptySuggestions: "Aktuell keine offenen Kaufvorschläge. Hake beim Einkaufen einfach Artikel auf deiner Home-Assistant-Einkaufsliste ab!",
    emptyProducts: "Keine passenden Produkte gefunden.",
    emptyHistory: "Noch keine Käufe erfasst.",
    noEntries: "Noch keine Einkaufsliste verbunden. Füge Einkaufsradar unter Einstellungen → Geräte & Dienste hinzu.",
    todoistHint: "Hinweis: Auf dieser Liste verschwinden Einträge, ohne je als erledigt ('completed') gemeldet zu werden (typisch für Todoist). Aktiviere in den Integrations-Optionen 'Verschwindende offene Einträge zählen als gekauft'.",
    selectedCount: (n) => `${n} markiert`,
    pushSelected: "Auf Einkaufsliste setzen",
    clearSelection: "Auswahl aufheben",
    manualTitle: "Kauf manuell nachtragen",
    manualNamePlaceholder: "z. B. Milch oder 2x Eier",
    manualSubmit: "+ Kauf speichern",
    batchTitle: (n, dt) => `Gemeinsamer Einkauf (${n} Artikel · ${dt})`,
    undoBatch: "Stapel rückgängig machen",
    deleteBtn: "Löschen",
    sourceAuto: "Abgehakt",
    sourceManual: "Manuell",
    backupTitle: "Datensicherung (JSON-Export & -Import)",
    exportBtn: "JSON-Backup herunterladen",
    importBtn: "JSON-Backup importieren",
    importConfirm: "Bestehende Kaufhistorie dieser Liste durch das JSON-Backup ersetzen?",
    modalClose: "Schließen",
    statCycle: "Effektiver Zyklus",
    statSpread: "Streuung (p25–p75)",
    statPurchases: "Kauftage",
    statLast: "Letzter Kauf",
    historyDates: "Gelernte Kauftage",
    adminTitle: "Produkt-Verwaltung (Admin)",
    renameLabel: "Anzeigename",
    saveBtn: "Speichern",
    ignoreBtn: "Produkt ignorieren",
    unignoreBtn: "Ignorieren aufheben",
    mergeTitle: "Mit anderem Produkt zusammenführen",
    mergeBtn: "Zusammenführen",
    mergedAliasesTitle: "Zusammengeführte Schlüssel",
    unmergeBtn: "Trennen",
    toastAdded: (n) => `${n} Artikel auf die Einkaufsliste gesetzt.`,
    toastSkipped: "Artikel steht bereits auf der Einkaufsliste.",
    toastSnoozed: "Vorschlag pausiert.",
    toastSaved: "Gespeichert.",
  },
  en: {
    title: "Shopping Radar",
    connected: "Connected",
    unavailable: "List unavailable",
    openCount: (n) => `${n} open`,
    kpiOverdue: "Overdue",
    kpiDueSoon: "Due today / soon",
    kpiOk: "On track",
    kpiLearning: "Learning (1/2)",
    tabSuggestions: "Suggestions",
    tabProducts: "Products",
    tabHistory: "History",
    filterActionable: "All suggestions",
    filterOverdue: "Overdue",
    filterDueSoon: "Due today & soon",
    filterOnList: "Already on list",
    filterAll: "All",
    filterActive: "Active (≥2 buys)",
    filterLearning: "Learning (1/2)",
    filterSnoozed: "Snoozed",
    filterInactive: "Erratic / Inactive",
    filterOneOff: "One-off items",
    filterIgnored: "Ignored",
    searchPlaceholder: "Search products…",
    addToList: "+ Add to list",
    onList: "✓ On list",
    snooze3: "⏳ +3d",
    snooze7: "⏳ +7d",
    unsnooze: "Clear snooze",
    dueToday: "Due today",
    overdueBy: (d) => (d === 1 ? "1 day overdue" : `${d} days overdue`),
    dueIn: (d) => (d === 1 ? "Due in 1 day" : `Due in ${d} days`),
    firstTrend: "Early trend (2 buys)",
    learningBadge: "Learning (1/2)",
    snoozedUntil: (dt) => `Snoozed until ${dt}`,
    confHigh: "Confidence: High",
    confMed: "Confidence: Medium",
    confLow: "Confidence: Low",
    subCycle: (ago, cyc, days) => `Last bought ${ago}d ago · avg every ${cyc}d (${days} buy days)`,
    subSingle: (ago) => `1st purchase ${ago}d ago – forecast starts after 2nd purchase`,
    emptySuggestions: "No due suggestions right now. Simply check off items on your Home Assistant shopping list as you shop!",
    emptyProducts: "No matching products found.",
    emptyHistory: "No purchases recorded yet.",
    noEntries: "No shopping list configured yet. Add Einkaufsradar under Settings → Devices & Services.",
    todoistHint: "Tip: Items on this list disappear without ever reporting 'completed' status (typical for Todoist). Enable 'Disappearing open items count as purchased' in the integration options.",
    selectedCount: (n) => `${n} selected`,
    pushSelected: "Add to shopping list",
    clearSelection: "Clear",
    manualTitle: "Record manual purchase",
    manualNamePlaceholder: "e.g. Milk or 2x Eggs",
    manualSubmit: "+ Save purchase",
    batchTitle: (n, dt) => `Shopping trip batch (${n} items · ${dt})`,
    undoBatch: "Undo entire batch",
    deleteBtn: "Delete",
    sourceAuto: "Checked off",
    sourceManual: "Manual",
    backupTitle: "Backup (JSON Export & Import)",
    exportBtn: "Download JSON backup",
    importBtn: "Import JSON backup",
    importConfirm: "Replace current purchase history of this list with the selected JSON backup?",
    modalClose: "Close",
    statCycle: "Effective cycle",
    statSpread: "Spread (p25–p75)",
    statPurchases: "Purchase days",
    statLast: "Last purchase",
    historyDates: "Recorded purchase dates",
    adminTitle: "Product Management (Admin)",
    renameLabel: "Display name",
    saveBtn: "Save",
    ignoreBtn: "Ignore product",
    unignoreBtn: "Unignore product",
    mergeTitle: "Merge into another product",
    mergeBtn: "Merge",
    mergedAliasesTitle: "Merged keys",
    unmergeBtn: "Unmerge",
    toastAdded: (n) => `Added ${n} item(s) to shopping list.`,
    toastSkipped: "Item is already on the shopping list.",
    toastSnoozed: "Suggestion snoozed.",
    toastSaved: "Saved.",
  },
};

/**
 * XSS-safe hyperscript DOM builder: string children are always inserted as Text nodes.
 */
function h(tag, props, ...children) {
  const el = document.createElement(tag);
  if (props) {
    for (const [k, v] of Object.entries(props)) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "className") {
        el.className = String(v);
      } else if (k === "style" && typeof v === "object") {
        Object.assign(el.style, v);
      } else if (k.startsWith("on") && typeof v === "function") {
        el.addEventListener(k.slice(2).toLowerCase(), v);
      } else if (k in el && typeof v !== "string") {
        el[k] = v;
      } else {
        el.setAttribute(k, String(v));
      }
    }
  }
  const append = (child) => {
    if (child === null || child === undefined || child === false) return;
    if (Array.isArray(child)) {
      for (const c of child) append(c);
    } else if (child instanceof Node) {
      el.appendChild(child);
    } else {
      el.appendChild(document.createTextNode(String(child)));
    }
  };
  for (const ch of children) append(ch);
  return el;
}

function fmtLocalDate(iso, isDe) {
  if (!iso) return "–";
  const m = String(iso).match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (!m) return String(iso);
  return isDe ? `${m[3]}.${m[2]}.${m[1]}` : `${m[1]}-${m[2]}-${m[3]}`;
}

function todayIsoLocal() {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

class EinkaufsradarPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._hass = null;
    this._narrow = false;
    this._initialized = false;
    this._unsubWS = null;
    this._state = null;
    this._selectedEntryId = null;
    this._activeTab = "suggestions";
    this._sugFilter = "actionable";
    this._prodFilter = "all";
    this._searchQuery = "";
    this._selectedKeys = new Set();
    this._detailItemKey = null;
    this._toastMsg = null;
    this._toastTimer = null;
    this._menuBtnEl = null;
  }

  set hass(hass) {
    this._hass = hass;
    if (this._menuBtnEl) {
      this._menuBtnEl.hass = hass;
    }
    if (!this._initialized && hass) {
      this._initialized = true;
      this._initShell();
      this._connectSubscription();
      this._fetchState();
    }
  }

  set narrow(narrow) {
    const next = Boolean(narrow);
    if (this._narrow !== next) {
      this._narrow = next;
      if (this._menuBtnEl) {
        this._menuBtnEl.narrow = next;
      }
      if (this._initialized) {
        this._render();
      }
    }
  }

  set panel(panel) {
    this._panel = panel;
  }

  connectedCallback() {
    if (this._initialized && this._hass && !this._unsubWS) {
      this._connectSubscription();
      this._fetchState();
    }
  }

  disconnectedCallback() {
    if (typeof this._unsubWS === "function") {
      this._unsubWS();
    }
    this._unsubWS = null;
  }

  _t() {
    const lang = String(this._hass?.language || "en").toLowerCase();
    return lang.startsWith("de") ? I18N.de : I18N.en;
  }

  _isDe() {
    return String(this._hass?.language || "en").toLowerCase().startsWith("de");
  }

  _initShell() {
    const style = document.createElement("style");
    style.textContent = PANEL_STYLES;
    this._root = h("div", { className: "app-root" });
    this.shadowRoot.replaceChildren(style, this._root);
  }

  async _connectSubscription() {
    if (!this._hass?.connection || this._unsubWS) return;
    try {
      this._unsubWS = await this._hass.connection.subscribeMessage(
        () => {
          this._fetchState();
        },
        { type: "einkaufsradar/subscribe" }
      );
    } catch (_err) {
      this._unsubWS = null;
    }
  }

  async _fetchState() {
    if (!this._hass) return;
    try {
      const data = await this._hass.callWS({
        type: "einkaufsradar/get_state",
        entry_id: this._selectedEntryId,
      });
      this._state = data;
      this._selectedEntryId = data.selected_entry_id || null;

      // Drop selections that are now on the open list or gone
      const selectable = new Set(
        (data.forecasts || []).filter((f) => !f.on_open_list).map((f) => f.item_key)
      );
      for (const k of [...this._selectedKeys]) {
        if (!selectable.has(k)) this._selectedKeys.delete(k);
      }
      this._render();
    } catch (err) {
      this._showToast(err?.message || "WebSocket error");
    }
  }

  _showToast(msg) {
    this._toastMsg = String(msg);
    clearTimeout(this._toastTimer);
    this._toastTimer = setTimeout(() => {
      this._toastMsg = null;
      this._render();
    }, 3600);
    this._render();
  }

  async _addItemsToList(keys) {
    if (!this._hass || !this._selectedEntryId || !keys.length) return;
    const t = this._t();
    try {
      const res = await this._hass.callWS({
        type: "einkaufsradar/add_to_list",
        entry_id: this._selectedEntryId,
        item_keys: keys,
      });
      for (const k of keys) this._selectedKeys.delete(k);
      if (res.added?.length) {
        this._showToast(t.toastAdded(res.added.length));
      } else {
        this._showToast(t.toastSkipped);
      }
    } catch (err) {
      this._showToast(err?.message || "Error");
    }
  }

  async _snoozeItem(itemKey, days) {
    if (!this._hass || !this._selectedEntryId) return;
    const t = this._t();
    try {
      await this._hass.callWS({
        type: "einkaufsradar/snooze_item",
        entry_id: this._selectedEntryId,
        item_key: itemKey,
        days,
      });
      this._showToast(t.toastSnoozed);
    } catch (err) {
      this._showToast(err?.message || "Error");
    }
  }

  _buildMenuButton() {
    if (customElements.get("ha-menu-button")) {
      const btn = document.createElement("ha-menu-button");
      btn.hass = this._hass;
      btn.narrow = this._narrow;
      this._menuBtnEl = btn;
      return btn;
    }
    this._menuBtnEl = null;
    if (!this._narrow) return null;
    return h(
      "button",
      {
        className: "menu-btn-fallback",
        type: "button",
        "aria-label": "Menu",
        onClick: () => {
          this.dispatchEvent(
            new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true })
          );
        },
      },
      "☰"
    );
  }

  _renderStatusBadge(fc, t, isDe) {
    if (fc.status === "overdue") {
      const days = Math.abs(fc.days_until_due || 1);
      return h("span", { className: "badge badge-overdue" }, t.overdueBy(days));
    }
    if (fc.status === "due_soon") {
      if (fc.purchase_days === 2) {
        return h("span", { className: "badge badge-duesoon" }, t.firstTrend);
      }
      const label = fc.due_today ? t.dueToday : t.dueIn(Math.max(0, fc.days_until_due || 0));
      return h("span", { className: "badge badge-duesoon" }, label);
    }
    if (fc.status === "ok") {
      return h(
        "span",
        { className: "badge badge-ok" },
        fc.days_until_due !== null ? t.dueIn(fc.days_until_due) : "OK"
      );
    }
    if (fc.status === "learning") {
      return h("span", { className: "badge badge-learning" }, t.learningBadge);
    }
    if (fc.status === "snoozed") {
      return h(
        "span",
        { className: "badge badge-muted" },
        t.snoozedUntil(fmtLocalDate(fc.snoozed_until, isDe))
      );
    }
    return h("span", { className: "badge badge-muted" }, fc.status);
  }

  _renderForecastRow(fc, t, isDe, allowCheckbox) {
    const pct = fc.cycle_progress_pct !== null ? Math.min(100, Math.max(4, fc.cycle_progress_pct)) : 0;
    const fillCls =
      fc.cycle_progress_pct >= 100
        ? "fill-danger"
        : fc.cycle_progress_pct >= 70
          ? "fill-warn"
          : "fill-ok";

    const confText =
      fc.confidence === "high"
        ? t.confHigh
        : fc.confidence === "medium"
          ? t.confMed
          : t.confLow;

    const subText =
      fc.effective_cycle !== null
        ? `${t.subCycle(fc.days_since_last, Math.round(fc.effective_cycle), fc.purchase_days)} · ${confText}`
        : t.subSingle(fc.days_since_last);

    const chk =
      allowCheckbox && !fc.on_open_list
        ? h("input", {
            className: "item-chk",
            type: "checkbox",
            checked: this._selectedKeys.has(fc.item_key),
            onChange: (ev) => {
              if (ev.target.checked) this._selectedKeys.add(fc.item_key);
              else this._selectedKeys.delete(fc.item_key);
              this._render();
            },
          })
        : null;

    return h(
      "div",
      { className: "item-row" },
      h(
        "div",
        { className: "item-left" },
        chk,
        h(
          "div",
          { className: "item-main" },
          h(
            "div",
            { className: "item-title-line" },
            h(
              "button",
              {
                className: "item-name-btn",
                type: "button",
                onClick: () => {
                  this._detailItemKey = fc.item_key;
                  this._render();
                },
              },
              fc.display_name
            ),
            this._renderStatusBadge(fc, t, isDe)
          ),
          h("div", { className: "item-sub" }, subText),
          fc.effective_cycle !== null
            ? h(
                "div",
                { className: "progress-track" },
                h("div", {
                  className: `progress-fill ${fillCls}`,
                  style: { width: `${pct}%` },
                })
              )
            : null
        )
      ),
      h(
        "div",
        { className: "item-actions" },
        fc.on_open_list
          ? h("span", { className: "badge badge-ok" }, t.onList)
          : h(
              "button",
              {
                className: "btn btn-primary",
                type: "button",
                onClick: () => this._addItemsToList([fc.item_key]),
              },
              t.addToList
            ),
        fc.status === "snoozed"
          ? h(
              "button",
              {
                className: "btn",
                type: "button",
                onClick: () => this._snoozeItem(fc.item_key, 0),
              },
              t.unsnooze
            )
          : !fc.on_open_list && (fc.status === "overdue" || fc.status === "due_soon")
            ? [
                h(
                  "button",
                  {
                    className: "btn",
                    type: "button",
                    onClick: () => this._snoozeItem(fc.item_key, 3),
                  },
                  t.snooze3
                ),
                h(
                  "button",
                  {
                    className: "btn",
                    type: "button",
                    onClick: () => this._snoozeItem(fc.item_key, 7),
                  },
                  t.snooze7
                ),
              ]
            : null
      )
    );
  }

  _renderSuggestionsTab(t, isDe) {
    const forecasts = this._state?.forecasts || [];
    const q = this._searchQuery.trim().toLowerCase();

    const filtered = forecasts.filter((f) => {
      if (q && !f.display_name.toLowerCase().includes(q)) return false;
      if (this._sugFilter === "overdue") return f.status === "overdue" && !f.on_open_list;
      if (this._sugFilter === "due_soon") return f.status === "due_soon" && !f.on_open_list;
      if (this._sugFilter === "on_list") return f.on_open_list;
      return (f.status === "overdue" || f.status === "due_soon") && !f.on_open_list;
    });

    const filters = [
      ["actionable", t.filterActionable],
      ["overdue", t.filterOverdue],
      ["due_soon", t.filterDueSoon],
      ["on_list", t.filterOnList],
    ];

    return h(
      "section",
      null,
      h(
        "div",
        { className: "toolbar" },
        h(
          "div",
          { className: "filter-pills" },
          filters.map(([id, label]) =>
            h(
              "button",
              {
                className: `fpill ${this._sugFilter === id ? "active" : ""}`,
                type: "button",
                onClick: () => {
                  this._sugFilter = id;
                  this._render();
                },
              },
              label
            )
          )
        ),
        h("input", {
          className: "text-input",
          type: "search",
          placeholder: t.searchPlaceholder,
          value: this._searchQuery,
          onInput: (ev) => {
            this._searchQuery = ev.target.value;
            this._render();
          },
        })
      ),
      filtered.length
        ? h(
            "div",
            { className: "item-list" },
            filtered.map((fc) => this._renderForecastRow(fc, t, isDe, true))
          )
        : h("div", { className: "empty-state" }, t.emptySuggestions)
    );
  }

  _renderProductsTab(t, isDe) {
    const forecasts = this._state?.forecasts || [];
    const q = this._searchQuery.trim().toLowerCase();

    const filtered = forecasts.filter((f) => {
      if (q && !f.display_name.toLowerCase().includes(q)) return false;
      if (this._prodFilter === "active") return ["overdue", "due_soon", "ok"].includes(f.status);
      if (this._prodFilter === "learning") return f.status === "learning";
      if (this._prodFilter === "snoozed") return f.status === "snoozed";
      if (this._prodFilter === "inactive") return ["inactive", "erratic"].includes(f.status);
      if (this._prodFilter === "one_off") return f.status === "one_off";
      if (this._prodFilter === "ignored") return f.status === "ignored";
      return true;
    });

    const filters = [
      ["all", t.filterAll],
      ["active", t.filterActive],
      ["learning", t.filterLearning],
      ["snoozed", t.filterSnoozed],
      ["inactive", t.filterInactive],
      ["one_off", t.filterOneOff],
      ["ignored", t.filterIgnored],
    ];

    return h(
      "section",
      null,
      h(
        "div",
        { className: "toolbar" },
        h(
          "div",
          { className: "filter-pills" },
          filters.map(([id, label]) =>
            h(
              "button",
              {
                className: `fpill ${this._prodFilter === id ? "active" : ""}`,
                type: "button",
                onClick: () => {
                  this._prodFilter = id;
                  this._render();
                },
              },
              label
            )
          )
        ),
        h("input", {
          className: "text-input",
          type: "search",
          placeholder: t.searchPlaceholder,
          value: this._searchQuery,
          onInput: (ev) => {
            this._searchQuery = ev.target.value;
            this._render();
          },
        })
      ),
      filtered.length
        ? h(
            "div",
            { className: "item-list" },
            filtered.map((fc) => this._renderForecastRow(fc, t, isDe, false))
          )
        : h("div", { className: "empty-state" }, t.emptyProducts)
    );
  }

  _renderHistoryTab(t, isDe) {
    const purchases = this._state?.purchases || [];
    const isAdmin = Boolean(this._state?.is_admin);

    const nameInput = h("input", {
      className: "text-input",
      type: "text",
      placeholder: t.manualNamePlaceholder,
      style: { flex: "1 1 220px" },
    });
    const dateInput = h("input", {
      className: "text-input",
      type: "date",
      value: todayIsoLocal(),
    });
    const qtyInput = h("input", {
      className: "text-input",
      type: "number",
      min: "0.5",
      max: "99",
      step: "0.5",
      value: "1",
      style: { width: "80px" },
    });

    const manualBox = h(
      "div",
      { className: "card-box" },
      h("h3", null, t.manualTitle),
      h(
        "form",
        {
          className: "form-row",
          onSubmit: async (ev) => {
            ev.preventDefault();
            const val = nameInput.value.trim();
            if (!val || !this._selectedEntryId) return;
            try {
              await this._hass.callWS({
                type: "einkaufsradar/record_purchase",
                entry_id: this._selectedEntryId,
                summary: val,
                purchase_date: dateInput.value || null,
                quantity: Number(qtyInput.value || 1),
              });
              nameInput.value = "";
              this._showToast(t.toastSaved);
            } catch (err) {
              this._showToast(err?.message || "Error");
            }
          },
        },
        nameInput,
        dateInput,
        qtyInput,
        h("button", { className: "btn btn-primary", type: "submit" }, t.manualSubmit)
      )
    );

    // Group adjacent purchases sharing a batch_id (>=2 items) for 1-click batch undo
    const groups = [];
    for (const p of purchases) {
      const last = groups.at(-1);
      if (p.batch_id && last && last.batch_id === p.batch_id) {
        last.items.push(p);
      } else {
        groups.push({ batch_id: p.batch_id || null, items: [p] });
      }
    }

    const renderPurchaseRow = (p) =>
      h(
        "div",
        { className: "item-row" },
        h(
          "div",
          { className: "item-main" },
          h(
            "div",
            { className: "item-title-line" },
            h("strong", null, p.display_name || p.raw_summary),
            p.quantity && Number(p.quantity) !== 1
              ? h("span", { className: "badge badge-learning" }, `${p.quantity}×`)
              : null,
            h(
              "span",
              { className: "badge badge-muted" },
              p.source === "manual" ? t.sourceManual : t.sourceAuto
            )
          ),
          h(
            "div",
            { className: "item-sub" },
            `${fmtLocalDate(p.datum, isDe)} · "${p.raw_summary}"`
          )
        ),
        h(
          "button",
          {
            className: "btn btn-danger",
            type: "button",
            onClick: async () => {
              try {
                await this._hass.callWS({
                  type: "einkaufsradar/delete_purchase",
                  entry_id: this._selectedEntryId,
                  purchase_id: p.id,
                });
              } catch (err) {
                this._showToast(err?.message || "Error");
              }
            },
          },
          t.deleteBtn
        )
      );

    const fileInput = h("input", {
      type: "file",
      accept: ".json,application/json",
      style: { display: "none" },
      onChange: async (ev) => {
        const file = ev.target.files?.[0];
        ev.target.value = "";
        if (!file) return;
        if (!window.confirm(t.importConfirm)) return;
        try {
          const txt = await file.text();
          const parsed = JSON.parse(txt);
          await this._hass.callWS({
            type: "einkaufsradar/import_data",
            entry_id: this._selectedEntryId,
            payload: parsed,
          });
          this._showToast(t.toastSaved);
        } catch (err) {
          this._showToast(err?.message || "Import error");
        }
      },
    });

    const backupBox = isAdmin
      ? h(
          "div",
          { className: "card-box" },
          h("h3", null, t.backupTitle),
          h(
            "div",
            { className: "form-row" },
            h(
              "button",
              {
                className: "btn",
                type: "button",
                onClick: async () => {
                  try {
                    const data = await this._hass.callWS({
                      type: "einkaufsradar/export_data",
                      entry_id: this._selectedEntryId,
                    });
                    const blob = new Blob([JSON.stringify(data, null, 2)], {
                      type: "application/json",
                    });
                    const url = URL.createObjectURL(blob);
                    const a = h("a", {
                      href: url,
                      download: `einkaufsradar-backup-${todayIsoLocal()}.json`,
                    });
                    a.click();
                    URL.revokeObjectURL(url);
                  } catch (err) {
                    this._showToast(err?.message || "Export error");
                  }
                },
              },
              t.exportBtn
            ),
            h(
              "button",
              {
                className: "btn",
                type: "button",
                onClick: () => fileInput.click(),
              },
              t.importBtn
            ),
            fileInput
          )
        )
      : null;

    return h(
      "section",
      null,
      manualBox,
      backupBox,
      groups.length
        ? groups.map((g) =>
            g.batch_id && g.items.length >= 2
              ? h(
                  "div",
                  { className: "batch-box" },
                  h(
                    "div",
                    { className: "batch-header" },
                    h(
                      "span",
                      null,
                      t.batchTitle(
                        g.items.length,
                        fmtLocalDate(g.items[0].datum, isDe)
                      )
                    ),
                    h(
                      "button",
                      {
                        className: "btn btn-danger",
                        type: "button",
                        onClick: async () => {
                          try {
                            await this._hass.callWS({
                              type: "einkaufsradar/undo_batch",
                              entry_id: this._selectedEntryId,
                              batch_id: g.batch_id,
                            });
                          } catch (err) {
                            this._showToast(err?.message || "Error");
                          }
                        },
                      },
                      t.undoBatch
                    )
                  ),
                  h("div", { className: "item-list" }, g.items.map(renderPurchaseRow))
                )
              : h("div", { className: "item-list", style: { marginBottom: "10px" } }, renderPurchaseRow(g.items[0]))
          )
        : h("div", { className: "empty-state" }, t.emptyHistory)
    );
  }

  _renderDetailModal(t, isDe) {
    if (!this._detailItemKey || !this._state?.forecasts) return null;
    const fc = this._state.forecasts.find((x) => x.item_key === this._detailItemKey);
    if (!fc) return null;

    const isAdmin = Boolean(this._state.is_admin);
    const otherProducts = this._state.forecasts.filter(
      (x) => x.item_key !== fc.item_key
    );

    const renameInput = h("input", {
      className: "text-input",
      type: "text",
      value: fc.display_name,
      style: { flex: "1" },
    });

    const mergeSelect = h(
      "select",
      { className: "select-input", style: { flex: "1" } },
      otherProducts.map((o) => h("option", { value: o.item_key }, o.display_name))
    );

    return h(
      "div",
      {
        className: "modal-backdrop",
        onClick: (ev) => {
          if (ev.target === ev.currentTarget) {
            this._detailItemKey = null;
            this._render();
          }
        },
      },
      h(
        "div",
        { className: "modal", role: "dialog", "aria-modal": "true" },
        h(
          "div",
          { className: "modal-header" },
          h(
            "div",
            null,
            h("h2", null, fc.display_name),
            this._renderStatusBadge(fc, t, isDe)
          ),
          h(
            "button",
            {
              className: "btn",
              type: "button",
              onClick: () => {
                this._detailItemKey = null;
                this._render();
              },
            },
            t.modalClose
          )
        ),
        h(
          "div",
          { className: "stat-grid" },
          h(
            "div",
            { className: "stat-cell" },
            t.statCycle,
            h(
              "strong",
              null,
              fc.effective_cycle !== null ? `${fc.effective_cycle} d` : "–"
            )
          ),
          h(
            "div",
            { className: "stat-cell" },
            t.statSpread,
            h(
              "strong",
              null,
              fc.p25 !== null && fc.p75 !== null ? `${fc.p25}–${fc.p75} d` : "–"
            )
          ),
          h(
            "div",
            { className: "stat-cell" },
            t.statPurchases,
            h("strong", null, String(fc.purchase_days))
          ),
          h(
            "div",
            { className: "stat-cell" },
            t.statLast,
            h("strong", null, fmtLocalDate(fc.last_purchase, isDe))
          )
        ),
        h("div", { className: "item-sub" }, t.historyDates),
        h(
          "div",
          { className: "chip-list" },
          (fc.purchase_dates || [])
            .slice(-20)
            .reverse()
            .map((dt) => h("span", { className: "chip" }, fmtLocalDate(dt, isDe)))
        ),
        isAdmin
          ? h(
              "div",
              { className: "section-divider" },
              h("h3", { style: { margin: "0 0 10px", fontSize: "14px" } }, t.adminTitle),
              h(
                "div",
                { className: "form-row", style: { marginBottom: "10px" } },
                renameInput,
                h(
                  "button",
                  {
                    className: "btn btn-primary",
                    type: "button",
                    onClick: async () => {
                      try {
                        await this._hass.callWS({
                          type: "einkaufsradar/update_item",
                          entry_id: this._selectedEntryId,
                          item_key: fc.item_key,
                          custom_display_name: renameInput.value,
                        });
                        this._showToast(t.toastSaved);
                      } catch (err) {
                        this._showToast(err?.message || "Error");
                      }
                    },
                  },
                  t.saveBtn
                )
              ),
              h(
                "div",
                { className: "form-row", style: { marginBottom: "12px" } },
                h(
                  "button",
                  {
                    className: "btn",
                    type: "button",
                    onClick: async () => {
                      try {
                        await this._hass.callWS({
                          type: "einkaufsradar/update_item",
                          entry_id: this._selectedEntryId,
                          item_key: fc.item_key,
                          ignored: !fc.ignored,
                        });
                        this._showToast(t.toastSaved);
                      } catch (err) {
                        this._showToast(err?.message || "Error");
                      }
                    },
                  },
                  fc.ignored ? t.unignoreBtn : t.ignoreBtn
                )
              ),
              otherProducts.length
                ? h(
                    "div",
                    null,
                    h(
                      "div",
                      { className: "item-sub", style: { marginBottom: "6px" } },
                      t.mergeTitle
                    ),
                    h(
                      "div",
                      { className: "form-row" },
                      mergeSelect,
                      h(
                        "button",
                        {
                          className: "btn",
                          type: "button",
                          onClick: async () => {
                            const dst = mergeSelect.value;
                            if (!dst) return;
                            try {
                              await this._hass.callWS({
                                type: "einkaufsradar/merge_items",
                                entry_id: this._selectedEntryId,
                                source_key: fc.item_key,
                                target_key: dst,
                              });
                              this._detailItemKey = dst;
                              this._showToast(t.toastSaved);
                            } catch (err) {
                              this._showToast(err?.message || "Error");
                            }
                          },
                        },
                        t.mergeBtn
                      )
                    )
                  )
                : null,
              fc.merged_aliases?.length
                ? h(
                    "div",
                    { style: { marginTop: "12px" } },
                    h("div", { className: "item-sub" }, t.mergedAliasesTitle),
                    h(
                      "div",
                      { className: "chip-list" },
                      fc.merged_aliases.map((ak) =>
                        h(
                          "span",
                          { className: "chip" },
                          `${ak} `,
                          h(
                            "button",
                            {
                              className: "btn",
                              type: "button",
                              style: { padding: "1px 6px", fontSize: "11px" },
                              onClick: async () => {
                                await this._hass.callWS({
                                  type: "einkaufsradar/unmerge_alias",
                                  entry_id: this._selectedEntryId,
                                  alias_key: ak,
                                });
                              },
                            },
                            t.unmergeBtn
                          )
                        )
                      )
                    )
                  )
                : null
            )
          : null
      )
    );
  }

  _render() {
    if (!this._root) return;
    const t = this._t();
    const isDe = this._isDe();
    const st = this._state;

    const entries = st?.entries || [];
    const listSwitcher =
      entries.length > 1
        ? h(
            "select",
            {
              className: "select-input",
              onChange: (ev) => {
                this._selectedEntryId = ev.target.value;
                this._selectedKeys.clear();
                this._fetchState();
              },
            },
            entries.map((e) =>
              h(
                "option",
                {
                  value: e.entry_id,
                  selected: e.entry_id === this._selectedEntryId,
                },
                e.title
              )
            )
          )
        : null;

    const statusBadge = st?.selected_entry_id
      ? h(
          "span",
          {
            className: `status-pill ${st.entity_available ? "" : "offline"}`,
          },
          st.entity_available
            ? `${st.title} · ${t.openCount(st.open_items_count || 0)}`
            : `${st.todo_entity_id} · ${t.unavailable}`
        )
      : null;

    const header = h(
      "header",
      { className: "topbar" },
      h(
        "div",
        { className: "topbar-left" },
        this._buildMenuButton(),
        h("h1", { className: "brand-title" }, t.title)
      ),
      h("div", { className: "topbar-right" }, listSwitcher, statusBadge)
    );

    if (!st || !entries.length) {
      this._root.replaceChildren(
        header,
        h(
          "main",
          { className: "container" },
          h("div", { className: "empty-state" }, t.noEntries)
        )
      );
      return;
    }

    const counts = st.counts || {};
    const kpis = h(
      "section",
      { className: "kpi-grid" },
      h(
        "button",
        {
          className: "kpi-card kpi-overdue",
          type: "button",
          onClick: () => {
            this._activeTab = "suggestions";
            this._sugFilter = "overdue";
            this._render();
          },
        },
        h("div", { className: "kpi-label" }, t.kpiOverdue),
        h("div", { className: "kpi-value" }, String(counts.overdue || 0))
      ),
      h(
        "button",
        {
          className: "kpi-card kpi-duesoon",
          type: "button",
          onClick: () => {
            this._activeTab = "suggestions";
            this._sugFilter = "due_soon";
            this._render();
          },
        },
        h("div", { className: "kpi-label" }, t.kpiDueSoon),
        h("div", { className: "kpi-value" }, String(counts.due_soon || 0))
      ),
      h(
        "button",
        {
          className: "kpi-card kpi-ok",
          type: "button",
          onClick: () => {
            this._activeTab = "products";
            this._prodFilter = "active";
            this._render();
          },
        },
        h("div", { className: "kpi-label" }, t.kpiOk),
        h("div", { className: "kpi-value" }, String(counts.ok || 0))
      ),
      h(
        "button",
        {
          className: "kpi-card kpi-learning",
          type: "button",
          onClick: () => {
            this._activeTab = "products";
            this._prodFilter = "learning";
            this._render();
          },
        },
        h("div", { className: "kpi-label" }, t.kpiLearning),
        h("div", { className: "kpi-value" }, String(counts.learning || 0))
      )
    );

    const tabs = h(
      "nav",
      { className: "tabs" },
      [
        ["suggestions", t.tabSuggestions],
        ["products", t.tabProducts],
        ["history", t.tabHistory],
      ].map(([id, label]) =>
        h(
          "button",
          {
            className: `tab-btn ${this._activeTab === id ? "active" : ""}`,
            type: "button",
            onClick: () => {
              this._activeTab = id;
              this._render();
            },
          },
          label
        )
      )
    );

    let tabContent = null;
    if (this._activeTab === "suggestions") {
      tabContent = this._renderSuggestionsTab(t, isDe);
    } else if (this._activeTab === "products") {
      tabContent = this._renderProductsTab(t, isDe);
    } else {
      tabContent = this._renderHistoryTab(t, isDe);
    }

    const selectionBar =
      this._selectedKeys.size > 0
        ? h(
            "div",
            { className: "selection-bar" },
            h("strong", null, t.selectedCount(this._selectedKeys.size)),
            h(
              "button",
              {
                className: "btn btn-primary",
                type: "button",
                onClick: () => this._addItemsToList([...this._selectedKeys]),
              },
              t.pushSelected
            ),
            h(
              "button",
              {
                className: "btn",
                type: "button",
                onClick: () => {
                  this._selectedKeys.clear();
                  this._render();
                },
              },
              t.clearSelection
            )
          )
        : null;

    this._root.replaceChildren(
      header,
      h(
        "main",
        { className: "container" },
        st.show_todoist_hint ? h("div", { className: "banner" }, t.todoistHint) : null,
        kpis,
        tabs,
        tabContent
      ),
      selectionBar,
      this._renderDetailModal(t, isDe),
      this._toastMsg ? h("div", { className: "toast" }, this._toastMsg) : null
    );
  }
}

if (!customElements.get("einkaufsradar-panel")) {
  customElements.define("einkaufsradar-panel", EinkaufsradarPanel);
}
