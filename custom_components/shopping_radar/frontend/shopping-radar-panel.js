/**
 * Shopping Radar Full-Screen Sidebar Panel (<shopping-radar-panel>)
 *
 * Security & Performance Guarantees:
 * - Zero dynamic innerHTML interpolation: all user/list strings rendered strictly via textContent.
 * - set hass() stores the reference without re-rendering on unrelated household state changes.
 * - Live updates driven exclusively by domain WebSocket subscription (shopping_radar/subscribe).
 * - Includes an interactive, non-destructive Demo Preview Mode (100% in-memory, 0 writes to HA).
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
  .demo-pill-tag {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    background: rgba(139, 92, 246, 0.18);
    color: #7c3aed;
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
  .btn-demo-toggle {
    border: 1px solid rgba(124, 58, 237, 0.4);
    background: rgba(139, 92, 246, 0.1);
    color: var(--primary-text-color);
    border-radius: 999px;
    padding: 5px 13px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    font-family: inherit;
  }
  .btn-demo-toggle:hover {
    background: rgba(139, 92, 246, 0.2);
  }
  .btn-demo-toggle.active {
    background: #7c3aed;
    color: #ffffff;
    border-color: #7c3aed;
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
  .demo-banner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
    padding: 12px 16px;
    border-radius: 12px;
    margin-bottom: 16px;
    font-size: 14px;
    line-height: 1.45;
    background: rgba(139, 92, 246, 0.12);
    border: 1px solid rgba(124, 58, 237, 0.4);
    color: var(--primary-text-color);
  }
  .demo-banner-actions {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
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
  .empty-cta-wrap {
    margin-top: 14px;
  }
  .setting-row {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 16px;
    padding: 12px 0;
    border-bottom: 1px solid var(--divider-color, rgba(0, 0, 0, 0.08));
  }
  .setting-row:last-child {
    border-bottom: none;
    padding-bottom: 2px;
  }
  .setting-info {
    flex: 1 1 auto;
    min-width: 0;
  }
  .setting-title {
    font-weight: 600;
    font-size: 14px;
    margin-bottom: 3px;
  }
  .setting-desc {
    font-size: 12px;
    color: var(--secondary-text-color, #6b7280);
    line-height: 1.45;
  }
  .setting-control {
    flex: 0 0 auto;
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .setting-chk {
    width: 20px;
    height: 20px;
    accent-color: var(--primary-color, #03a9f4);
    cursor: pointer;
  }
  .ai-sug-card {
    border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.14));
    border-radius: 10px;
    padding: 12px 14px;
    margin-top: 10px;
    background: var(--primary-background-color, rgba(0, 0, 0, 0.02));
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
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
    title: "Shopping Radar",
    demoTag: "Demo",
    demoBtnOpen: "✨ Demo-Ansicht",
    demoBtnExit: "✕ Demo beenden",
    demoBtnReset: "↺ Zurücksetzen",
    demoCtaEmpty: "✨ Vorschau mit Beispieldaten ansehen",
    demoBannerText:
      "Demo-Ansicht aktiv: So sieht Shopping Radar nach einigen Wochen Nutzung aus. Du kannst alle Aktionen gefahrlos ausprobieren – deine echten Daten und deine Einkaufsliste bleiben unberührt.",
    demoImportBlocked:
      "Bitte beende zuerst die Demo-Ansicht, bevor du ein echtes JSON-Backup importierst.",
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
    tabSettings: "⚙️ Einstellungen",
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
    emptySuggestions:
      "Aktuell keine offenen Kaufvorschläge. Hake beim Einkaufen einfach Artikel auf deiner Home-Assistant-Einkaufsliste ab!",
    emptyProducts: "Keine passenden Produkte gefunden.",
    emptyHistory: "Noch keine Käufe erfasst.",
    noEntries:
      "Noch keine Einkaufsliste verbunden. Füge Shopping Radar unter Einstellungen → Geräte & Dienste hinzu.",
    todoistHint:
      "Hinweis: Auf dieser Liste verschwinden Einträge, ohne je als erledigt ('completed') gemeldet zu werden (typisch für Todoist). Aktiviere in den Integrations-Optionen 'Verschwindende offene Einträge zählen als gekauft'.",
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
    backupDesc:
      "Exportiere alle gelernten Käufe, Produkt-Zusammenführungen (Aliase) und Artikel-Einstellungen dieser Liste als portables JSON-Backup oder spiele eine Sicherung wieder ein.",
    exportBtn: "⬇️ JSON-Backup exportieren",
    importBtn: "⬆️ JSON-Backup importieren",
    importConfirm: "Bestehende Kaufhistorie dieser Liste durch das JSON-Backup ersetzen?",
    settingsListTitle: "Einkaufslisten- & Prognose-Optionen",
    settingsAdminNote:
      "Hinweis: Das Ändern von Einstellungen, KI-Zusammenführungen sowie Export/Import erfordern Home-Assistant-Administratorrechte.",
    optSourceTagTitle: "Zusatz „(von Shopping Radar)“ beim Hinzufügen anhängen",
    optSourceTagDesc:
      "Hängt beim Setzen auf die Einkaufsliste automatisch „(von Shopping Radar)“ an den Artikelnamen an (z. B. „Vollmilch (von Shopping Radar)“). Beim späteren Abhaken erkennt Shopping Radar den Artikel trotzdem sauber ohne Duplikat.",
    optTodoistTitle: "Verschwindende offene Einträge zählen als gekauft (Todoist-Modus)",
    optTodoistDesc:
      "Aktivieren für Listen wie Todoist, bei denen abgehakte Artikel sofort verschwinden, statt als ‚erledigt‘ gemeldet zu werden.",
    optAutoPushTitle: "Fällige Artikel täglich automatisch auf die Einkaufsliste setzen",
    optAutoPushDesc:
      "Prüft einmal täglich (ab 3 Kauftagen und außerhalb der Abklingzeit) und ergänzt passende Vorschläge automatisch auf deiner Einkaufsliste.",
    optAutoPushScopeTitle: "Umfang für automatisches Hinzufügen",
    scopeOverdue: "Nur überfällige Artikel",
    scopeDueOrOverdue: "Heute fällige & überfällige Artikel",
    scopeAllDueSoon: "Überfällige & bald fällige Artikel",
    optAutoPushConfTitle: "Mindest-Konfidenz für automatisches Hinzufügen",
    confOptLow: "Gering (ab 3 Kauftagen)",
    confOptMed: "Mittel (ab 4 Kauftagen)",
    confOptHigh: "Hoch (ab 8 regelmäßigen Kauftagen)",
    optQtyFactorTitle: "Mengen-Streckung berücksichtigen",
    optQtyFactorDesc:
      "Wenn du z. B. „2x Milch“ kaufst, wird das erwartete Intervall bis zum nächsten Kauf anteilig gestreckt.",
    optDueSoonWindowTitle: "Maximales Vorwarnfenster („Bald fällig“) in Tagen",
    optDueSoonWindowDesc:
      "Obergrenze in Tagen (1–14), ab wie vielen Tagen vor Fälligkeit ein Artikel als „Bald fällig“ erscheint.",
    aiTitle: "🤖 Lokale KI – Artikel erkennen & zusammenfassen (bei Bedarf)",
    aiDesc:
      "Verknüpfe eine lokale KI aus Home Assistant (z. B. Ollama über AI Task oder Conversation), um Schreibvarianten, Tippfehler oder Synonyme bei Bedarf automatisch erkennen und zusammenführen zu lassen.",
    aiSelectLabel: "Verknüpfte Home-Assistant-KI",
    aiNoneOption: "— Keine KI ausgewählt —",
    aiNoAgentsHint:
      "Noch keine KI-Entität in Home Assistant gefunden. Richte z. B. die offizielle Ollama-Integration unter Einstellungen → Geräte & Dienste ein.",
    aiAnalyzeBtn: "✨ Artikelnamen jetzt per KI prüfen",
    aiAnalyzing: "⏳ KI analysiert Artikel…",
    aiNoSuggestions:
      "Die KI hat keine doppelten oder zusammenfassbaren Artikel gefunden – deine Produktliste sieht bereits sauber aus!",
    aiMergeArrow: (src, dst) => `„${src}“ → in „${dst}“ zusammenführen`,
    aiSuggestedName: (name) => `Vorgeschlagener Name: ${name}`,
    aiDismissBtn: "Ausblenden",
    toastAiMerged: "Artikel per KI-Vorschlag zusammengeführt.",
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
    toastAddedDemo: (n) =>
      `Demo: ${n} Artikel als 'Auf Liste' markiert (echte Liste unverändert).`,
    toastSkipped: "Artikel steht bereits auf der Einkaufsliste.",
    toastSnoozed: "Vorschlag pausiert.",
    toastSaved: "Gespeichert.",
  },
  en: {
    title: "Shopping Radar",
    demoTag: "Demo",
    demoBtnOpen: "✨ Demo preview",
    demoBtnExit: "✕ Exit demo",
    demoBtnReset: "↺ Reset",
    demoCtaEmpty: "✨ Preview with sample data",
    demoBannerText:
      "Demo preview active: This shows how Shopping Radar looks after a few weeks of everyday shopping. Feel free to test any button—your real data and shopping list remain untouched.",
    demoImportBlocked:
      "Please exit demo preview first before importing a real JSON backup.",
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
    tabSettings: "⚙️ Settings",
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
    emptySuggestions:
      "No due suggestions right now. Simply check off items on your Home Assistant shopping list as you shop!",
    emptyProducts: "No matching products found.",
    emptyHistory: "No purchases recorded yet.",
    noEntries:
      "No shopping list configured yet. Add Shopping Radar under Settings → Devices & Services.",
    todoistHint:
      "Tip: Items on this list disappear without ever reporting 'completed' status (typical for Todoist). Enable 'Disappearing open items count as purchased' in the integration options.",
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
    backupDesc:
      "Export all learned purchases, merged product aliases, and item settings of this list as a portable JSON backup, or restore an existing backup file.",
    exportBtn: "⬇️ Export JSON backup",
    importBtn: "⬆️ Import JSON backup",
    importConfirm: "Replace current purchase history of this list with the selected JSON backup?",
    settingsListTitle: "Shopping List & Forecast Options",
    settingsAdminNote:
      "Note: Changing options, AI merges, and JSON export/import require Home Assistant administrator permissions.",
    optSourceTagTitle: "Append “(from Shopping Radar)” when adding items to list",
    optSourceTagDesc:
      "Appends “(from Shopping Radar)” to item names added to your shopping list. When checked off later, Shopping Radar automatically strips the tag so no duplicate product is created.",
    optTodoistTitle: "Vanishing open items count as purchased (Todoist mode)",
    optTodoistDesc:
      "Enable for to-do integrations like Todoist where checked-off items disappear immediately instead of reporting 'completed'.",
    optAutoPushTitle: "Automatically add due items to shopping list once a day",
    optAutoPushDesc:
      "Checks once daily (for items with ≥3 purchase days outside cooldown) and pushes matching suggestions onto your shopping list.",
    optAutoPushScopeTitle: "Auto-add scope",
    scopeOverdue: "Overdue items only",
    scopeDueOrOverdue: "Due today & overdue items",
    scopeAllDueSoon: "Overdue & due-soon items",
    optAutoPushConfTitle: "Minimum confidence for auto-add",
    confOptLow: "Low (≥3 purchase days)",
    confOptMed: "Medium (≥4 purchase days)",
    confOptHigh: "High (≥8 consistent purchase days)",
    optQtyFactorTitle: "Enable quantity interval stretching",
    optQtyFactorDesc:
      "Buying larger quantities (e.g. '2x Milk') proportionally extends the predicted interval until the next due date.",
    optDueSoonWindowTitle: "Maximum 'Due soon' window (days)",
    optDueSoonWindowDesc:
      "Upper cap in days (1–14) before the predicted due date for marking an item as 'Due soon'.",
    aiTitle: "🤖 Local AI – Product Recognition & Grouping (On Demand)",
    aiDesc:
      "Use a local AI linked in Home Assistant (e.g. Ollama via AI Task or Conversation) to scan your tracked products on demand for typos, abbreviations, or synonyms and merge them with one click.",
    aiSelectLabel: "Linked Home Assistant AI",
    aiNoneOption: "— No AI selected —",
    aiNoAgentsHint:
      "No AI entity found in Home Assistant yet. Add e.g. the built-in Ollama integration under Settings → Devices & Services.",
    aiAnalyzeBtn: "✨ Scan product names with AI",
    aiAnalyzing: "⏳ AI is analyzing products…",
    aiNoSuggestions:
      "The AI found no duplicate or synonymous items—your product list already looks clean!",
    aiMergeArrow: (src, dst) => `Merge “${src}” → into “${dst}”`,
    aiSuggestedName: (name) => `Suggested name: ${name}`,
    aiDismissBtn: "Dismiss",
    toastAiMerged: "Merged items using AI suggestion.",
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
    toastAddedDemo: (n) =>
      `Demo: Marked ${n} item(s) as 'On list' (real list untouched).`,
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

function setChildren(parent, ...children) {
  parent.replaceChildren(...children.filter((c) => c instanceof Node));
}

function fmtLocalDate(iso, isDe) {
  if (!iso) return "–";
  const m = String(iso).match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (!m) return String(iso);
  return isDe ? `${m[3]}.${m[2]}.${m[1]}` : `${m[1]}-${m[2]}-${m[3]}`;
}

function isoOffsetFromToday(offsetDays) {
  const d = new Date();
  d.setHours(12, 0, 0, 0);
  d.setDate(d.getDate() + offsetDays);
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function todayIsoLocal() {
  return isoOffsetFromToday(0);
}

function buildDemoItem({
  key,
  name,
  status,
  cycle,
  daysAgo,
  buyCount,
  confidence,
  p25,
  p75,
  onList = false,
  snoozedDays = null,
  aliases = [],
  qtyFactor = 1.0,
}) {
  const offsets = [];
  for (let i = buyCount - 1; i >= 0; i--) {
    offsets.push(-daysAgo - Math.round(i * (cycle || 7)));
  }
  const dates = offsets.map((off) => isoOffsetFromToday(off));
  const effCycle = cycle !== null ? Number((cycle * qtyFactor).toFixed(1)) : null;
  const untilDue = effCycle !== null ? Math.round(effCycle) - daysAgo : null;
  const pct = effCycle ? Math.round((daysAgo / effCycle) * 100) : null;

  return {
    item_key: key,
    display_name: name,
    raw_variants: [name],
    merged_aliases: [...aliases],
    status,
    _origStatus: status === "snoozed" ? "due_soon" : status,
    due_today: untilDue === 0,
    ignored: status === "ignored",
    snoozed_until: snoozedDays ? isoOffsetFromToday(snoozedDays) : null,
    purchase_days: buyCount,
    total_purchases: buyCount,
    purchase_dates: dates,
    first_purchase: dates[0],
    last_purchase: dates[dates.length - 1],
    days_since_last: daysAgo,
    cycle_median: cycle,
    p25,
    p75,
    iqr: p25 !== null && p75 !== null ? Number((p75 - p25).toFixed(1)) : null,
    iqr_ratio: cycle && p25 !== null && p75 !== null ? Number(((p75 - p25) / cycle).toFixed(2)) : null,
    median_qty: 1.0,
    last_qty: qtyFactor > 1 ? 2.0 : 1.0,
    quantity_factor: qtyFactor,
    effective_cycle: effCycle,
    due_soon_window_days: effCycle ? Math.min(5, Math.max(1, Math.floor(effCycle * 0.3))) : null,
    cycle_progress_pct: pct,
    confidence,
    next_due: untilDue !== null ? isoOffsetFromToday(untilDue) : null,
    days_until_due: untilDue,
    cooldown_days: effCycle ? Math.max(1, Math.floor(effCycle * 0.5)) : 1,
    in_cooldown: false,
    on_open_list: onList,
    open_list_match: onList ? name : null,
  };
}

function createDemoUniverse(isDe) {
  const lists = {
    "demo-supermarkt": {
      title: isDe ? "Wocheneinkauf (Demo)" : "Weekly Groceries (Demo)",
      todo_entity_id: "todo.demo_wocheneinkauf",
      base_open_count: 3,
      forecasts: [
        buildDemoItem({
          key: "vollmilch",
          name: isDe ? "Frische Vollmilch" : "Fresh Whole Milk",
          status: "overdue",
          cycle: 6,
          daysAgo: 8,
          buyCount: 12,
          confidence: "high",
          p25: 5,
          p75: 7,
        }),
        buildDemoItem({
          key: "kaffeebohnen",
          name: isDe ? "Kaffeebohnen Espresso" : "Espresso Coffee Beans",
          status: "overdue",
          cycle: 21,
          daysAgo: 25,
          buyCount: 6,
          confidence: "medium",
          p25: 19,
          p75: 23,
        }),
        buildDemoItem({
          key: "freilandeier",
          name: isDe ? "Freiland-Eier" : "Free-Range Eggs",
          status: "due_soon",
          cycle: 10,
          daysAgo: 10,
          buyCount: 9,
          confidence: "high",
          p25: 9,
          p75: 11,
        }),
        buildDemoItem({
          key: "vollkornbrot",
          name: isDe ? "Vollkornbrot" : "Wholegrain Bread",
          status: "due_soon",
          cycle: 5,
          daysAgo: 4,
          buyCount: 14,
          confidence: "high",
          p25: 4,
          p75: 6,
        }),
        buildDemoItem({
          key: "avocado",
          name: "Avocados",
          status: "due_soon",
          cycle: 7,
          daysAgo: 6,
          buyCount: 2,
          confidence: "low",
          p25: 7,
          p75: 7,
        }),
        buildDemoItem({
          key: "haferdrink",
          name: isDe ? "Haferdrink Barista (2× Vorrat)" : "Oat Milk Barista (2× stock)",
          status: "ok",
          cycle: 10,
          daysAgo: 6,
          buyCount: 10,
          confidence: "high",
          p25: 9,
          p75: 11,
          qtyFactor: 1.5,
          aliases: ["hafermilch"],
        }),
        buildDemoItem({
          key: "salatgurke",
          name: isDe ? "Salatgurken" : "Cucumbers",
          status: "overdue",
          cycle: 7,
          daysAgo: 8,
          buyCount: 11,
          confidence: "high",
          p25: 6,
          p75: 8,
          onList: true,
        }),
        buildDemoItem({
          key: "basilikum",
          name: isDe ? "Frisches Basilikum" : "Fresh Basil",
          status: "learning",
          cycle: null,
          daysAgo: 3,
          buyCount: 1,
          confidence: "low",
          p25: null,
          p75: null,
        }),
        buildDemoItem({
          key: "kuechenrolle",
          name: isDe ? "Küchenrolle" : "Paper Towels",
          status: "snoozed",
          cycle: 28,
          daysAgo: 29,
          buyCount: 5,
          confidence: "medium",
          p25: 25,
          p75: 31,
          snoozedDays: 5,
        }),
        buildDemoItem({
          key: "grillkohle",
          name: isDe ? "Grillkohle" : "Charcoal",
          status: "inactive",
          cycle: 21,
          daysAgo: 112,
          buyCount: 4,
          confidence: "medium",
          p25: 18,
          p75: 24,
        }),
        buildDemoItem({
          key: "kerzen",
          name: isDe ? "Geburtstagskerzen" : "Birthday Candles",
          status: "one_off",
          cycle: null,
          daysAgo: 74,
          buyCount: 1,
          confidence: "low",
          p25: null,
          p75: null,
        }),
        buildDemoItem({
          key: "vollmilch-syn",
          name: isDe ? "Bio-Vollmilch 1L" : "Organic Whole Milk 1L",
          status: "learning",
          cycle: null,
          daysAgo: 2,
          buyCount: 1,
          confidence: "low",
          p25: null,
          p75: null,
        }),
      ],
      purchases: [
        {
          id: "dp-1",
          datum: isoOffsetFromToday(-3),
          raw_summary: isDe ? "Frisches Basilikum" : "Fresh Basil",
          display_name: isDe ? "Frisches Basilikum" : "Fresh Basil",
          quantity: 1,
          batch_id: null,
          source: "manual",
        },
        {
          id: "dp-2",
          datum: isoOffsetFromToday(-4),
          raw_summary: isDe ? "Vollkornbrot" : "Wholegrain Bread",
          display_name: isDe ? "Vollkornbrot" : "Wholegrain Bread",
          quantity: 1,
          batch_id: "demo-batch-weekend",
          source: "auto",
        },
        {
          id: "dp-3",
          datum: isoOffsetFromToday(-4),
          raw_summary: isDe ? "2x Haferdrink Barista" : "2x Oat Milk Barista",
          display_name: isDe ? "Haferdrink Barista (2× Vorrat)" : "Oat Milk Barista (2× stock)",
          quantity: 2,
          batch_id: "demo-batch-weekend",
          source: "auto",
        },
        {
          id: "dp-4",
          datum: isoOffsetFromToday(-4),
          raw_summary: "Avocados",
          display_name: "Avocados",
          quantity: 1,
          batch_id: "demo-batch-weekend",
          source: "auto",
        },
        {
          id: "dp-5",
          datum: isoOffsetFromToday(-8),
          raw_summary: isDe ? "Bio Vollmilch" : "Organic Whole Milk",
          display_name: isDe ? "Frische Vollmilch" : "Fresh Whole Milk",
          quantity: 1,
          batch_id: null,
          source: "auto",
        },
      ],
    },
    "demo-drogerie": {
      title: isDe ? "Drogerie & Haushalt (Demo)" : "Drugstore & Household (Demo)",
      todo_entity_id: "todo.demo_drogerie",
      base_open_count: 1,
      forecasts: [
        buildDemoItem({
          key: "spuelmaschinensalz",
          name: isDe ? "Spülmaschinensalz" : "Dishwasher Salt",
          status: "overdue",
          cycle: 90,
          daysAgo: 95,
          buyCount: 4,
          confidence: "medium",
          p25: 86,
          p75: 94,
        }),
        buildDemoItem({
          key: "waschmittel",
          name: isDe ? "Color-Waschmittel" : "Laundry Detergent",
          status: "due_soon",
          cycle: 45,
          daysAgo: 42,
          buyCount: 5,
          confidence: "medium",
          p25: 42,
          p75: 48,
        }),
        buildDemoItem({
          key: "zahnpasta",
          name: isDe ? "Zahnpasta" : "Toothpaste",
          status: "ok",
          cycle: 35,
          daysAgo: 17,
          buyCount: 8,
          confidence: "high",
          p25: 32,
          p75: 38,
        }),
      ],
      purchases: [
        {
          id: "dd-1",
          datum: isoOffsetFromToday(-17),
          raw_summary: isDe ? "Zahnpasta" : "Toothpaste",
          display_name: isDe ? "Zahnpasta" : "Toothpaste",
          quantity: 1,
          batch_id: null,
          source: "auto",
        },
        {
          id: "dd-2",
          datum: isoOffsetFromToday(-42),
          raw_summary: isDe ? "Color-Waschmittel" : "Laundry Detergent",
          display_name: isDe ? "Color-Waschmittel" : "Laundry Detergent",
          quantity: 1,
          batch_id: null,
          source: "auto",
        },
      ],
    },
  };

  return {
    selected_entry_id: "demo-supermarkt",
    options: {
      append_source_tag: false,
      disappearance_counts_as_purchase: false,
      auto_push_enabled: false,
      auto_push_scope: "due_or_overdue",
      auto_push_min_confidence: "medium",
      max_due_soon_days: 5,
      max_missed_cycles: 3.5,
      max_iqr_ratio: 1.5,
      quantity_factor_enabled: true,
      ai_entity_id: "ai_task.ollama_demo",
    },
    ai_agents: [
      {
        entity_id: "ai_task.ollama_demo",
        name: isDe ? "Ollama Lokale KI (Demo)" : "Ollama Local AI (Demo)",
        kind: "ai_task",
      },
    ],
    lists,
  };
}

function materializeDemoState(universe, isAdmin = true) {
  const entries = Object.entries(universe.lists).map(([entryId, lst]) => {
    const overdue = lst.forecasts.filter((f) => f.status === "overdue" && !f.on_open_list).length;
    const dueSoon = lst.forecasts.filter((f) => f.status === "due_soon" && !f.on_open_list).length;
    const tracked = lst.forecasts.filter((f) => !["ignored", "one_off"].includes(f.status)).length;
    return {
      entry_id: entryId,
      title: lst.title,
      todo_entity_id: lst.todo_entity_id,
      entity_available: true,
      overdue_count: overdue,
      due_soon_count: dueSoon,
      tracked_count: tracked,
    };
  });

  const curId = universe.lists[universe.selected_entry_id]
    ? universe.selected_entry_id
    : entries[0].entry_id;
  const cur = universe.lists[curId];
  const fcs = cur.forecasts;

  const onListCount = fcs.filter((f) => f.on_open_list).length;
  return {
    entries,
    is_admin: Boolean(isAdmin),
    selected_entry_id: curId,
    title: cur.title,
    todo_entity_id: cur.todo_entity_id,
    entity_available: true,
    open_items_count: cur.base_open_count + onListCount,
    options: { ...(universe.options || {}) },
    ai_agents: universe.ai_agents || [],
    show_todoist_hint: false,
    counts: {
      overdue: fcs.filter((f) => f.status === "overdue" && !f.on_open_list).length,
      due_soon: fcs.filter((f) => f.status === "due_soon" && !f.on_open_list).length,
      ok: fcs.filter((f) => f.status === "ok").length,
      learning: fcs.filter((f) => f.status === "learning").length,
      tracked: fcs.filter((f) => !["ignored", "one_off"].includes(f.status)).length,
    },
    forecasts: fcs,
    purchases: cur.purchases,
    aliases: {},
    events: [],
  };
}

class ShoppingRadarPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._hass = null;
    this._narrow = false;
    this._initialized = false;
    this._unsubWS = null;
    this._state = null;
    this._selectedEntryId = null;
    this._demoMode = false;
    this._demoUniverse = null;
    this._drafts = {};
    this._deferredRender = false;
    this._activeTab = "suggestions";
    this._sugFilter = "actionable";
    this._prodFilter = "all";
    this._searchQuery = "";
    this._selectedKeys = new Set();
    this._detailItemKey = null;
    this._aiSuggestions = null;
    this._aiLoading = false;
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

  _currentViewState() {
    if (this._demoMode) {
      if (!this._demoUniverse) {
        this._demoUniverse = createDemoUniverse(this._isDe());
      }
      const isAdmin = this._state
        ? Boolean(this._state.is_admin)
        : Boolean(this._hass?.user?.is_admin ?? true);
      return materializeDemoState(this._demoUniverse, isAdmin);
    }
    return this._state;
  }

  _currentDemoList() {
    if (!this._demoUniverse) return null;
    return this._demoUniverse.lists[this._demoUniverse.selected_entry_id] || null;
  }

  _enterDemoMode() {
    this._demoUniverse = createDemoUniverse(this._isDe());
    this._demoMode = true;
    this._drafts = {};
    this._aiSuggestions = null;
    this._aiLoading = false;
    this._activeTab = "suggestions";
    this._sugFilter = "actionable";
    this._selectedKeys.clear();
    this._detailItemKey = null;
    this._render();
  }

  _resetDemoMode() {
    this._demoUniverse = createDemoUniverse(this._isDe());
    this._drafts = {};
    this._aiSuggestions = null;
    this._aiLoading = false;
    this._selectedKeys.clear();
    this._detailItemKey = null;
    this._render();
  }

  _exitDemoMode() {
    this._demoMode = false;
    this._demoUniverse = null;
    this._drafts = {};
    this._aiSuggestions = null;
    this._aiLoading = false;
    this._selectedKeys.clear();
    this._detailItemKey = null;
    this._render();
  }

  _initShell() {
    const style = document.createElement("style");
    style.textContent = PANEL_STYLES;
    this._root = h("div", { className: "app-root" });
    this.shadowRoot.replaceChildren(style, this._root);
    this.shadowRoot.addEventListener("focusout", () => {
      setTimeout(() => {
        if (this._deferredRender && !this._editingField()) this._render();
      }, 0);
    });
  }

  async _connectSubscription() {
    if (!this._hass?.connection || this._unsubWS) return;
    try {
      this._unsubWS = await this._hass.connection.subscribeMessage(
        () => {
          this._fetchState();
        },
        { type: "shopping_radar/subscribe" }
      );
    } catch (_err) {
      this._unsubWS = null;
    }
  }

  async _fetchState() {
    if (!this._hass) return;
    try {
      const data = await this._hass.callWS({
        type: "shopping_radar/get_state",
        entry_id: this._selectedEntryId,
      });
      this._state = data;
      this._selectedEntryId = data.selected_entry_id || null;

      if (!this._demoMode) {
        const selectable = new Set(
          (data.forecasts || []).filter((f) => !f.on_open_list).map((f) => f.item_key)
        );
        for (const k of [...this._selectedKeys]) {
          if (!selectable.has(k)) this._selectedKeys.delete(k);
        }
        this._renderSoon();
      }
    } catch (err) {
      if (!this._demoMode) {
        this._showToast(err?.message || "WebSocket error");
      }
    }
  }

  _showToast(msg) {
    this._toastMsg = String(msg);
    clearTimeout(this._toastTimer);
    this._toastTimer = setTimeout(() => {
      this._toastMsg = null;
      this._renderSoon();
    }, 3600);
    this._render();
  }

  async _addItemsToList(keys) {
    if (!keys.length) return;
    const t = this._t();

    if (this._demoMode) {
      const lst = this._currentDemoList();
      if (!lst) return;
      const suffix = this._demoUniverse?.options?.append_source_tag
        ? this._isDe()
          ? " (von Shopping Radar)"
          : " (from Shopping Radar)"
        : "";
      let addedCount = 0;
      for (const k of keys) {
        const fc = lst.forecasts.find((x) => x.item_key === k);
        if (fc && !fc.on_open_list) {
          fc.on_open_list = true;
          fc.open_list_match = `${fc.display_name}${suffix}`;
          addedCount += 1;
        }
        this._selectedKeys.delete(k);
      }
      this._showToast(addedCount ? t.toastAddedDemo(addedCount) : t.toastSkipped);
      return;
    }

    if (!this._hass || !this._selectedEntryId) return;
    try {
      const res = await this._hass.callWS({
        type: "shopping_radar/add_to_list",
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
    const t = this._t();

    if (this._demoMode) {
      const lst = this._currentDemoList();
      const fc = lst?.forecasts.find((x) => x.item_key === itemKey);
      if (!fc) return;
      if (days <= 0) {
        fc.snoozed_until = null;
        fc.status = fc._origStatus || "due_soon";
      } else {
        if (fc.status !== "snoozed") fc._origStatus = fc.status;
        fc.status = "snoozed";
        fc.snoozed_until = isoOffsetFromToday(days);
        this._selectedKeys.delete(itemKey);
      }
      this._showToast(t.toastSnoozed);
      return;
    }

    if (!this._hass || !this._selectedEntryId) return;
    try {
      await this._hass.callWS({
        type: "shopping_radar/snooze_item",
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
    const pct =
      fc.cycle_progress_pct !== null
        ? Math.min(100, Math.max(4, fc.cycle_progress_pct))
        : 0;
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

  _renderEmptyWithDemoCta(message, t) {
    return h(
      "div",
      { className: "empty-state" },
      h("div", null, message),
      !this._demoMode
        ? h(
            "div",
            { className: "empty-cta-wrap" },
            h(
              "button",
              {
                className: "btn-demo-toggle",
                type: "button",
                onClick: () => this._enterDemoMode(),
              },
              t.demoCtaEmpty
            )
          )
        : null
    );
  }

  _renderSuggestionsTab(st, t, isDe) {
    const forecasts = st?.forecasts || [];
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
          "data-key": "search",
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
        : this._renderEmptyWithDemoCta(t.emptySuggestions, t)
    );
  }

  _renderProductsTab(st, t, isDe) {
    const forecasts = st?.forecasts || [];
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
          "data-key": "search",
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
        : this._renderEmptyWithDemoCta(t.emptyProducts, t)
    );
  }

  _renderHistoryTab(st, t, isDe) {
    const purchases = st?.purchases || [];
    const isAdmin = Boolean(st?.is_admin);

    const nameInput = this._draftField("input", "manual-name", "", {
      className: "text-input",
      type: "text",
      placeholder: t.manualNamePlaceholder,
      style: { flex: "1 1 220px" },
    });
    const dateInput = this._draftField("input", "manual-date", todayIsoLocal(), {
      className: "text-input",
      type: "date",
    });
    const qtyInput = this._draftField("input", "manual-qty", "1", {
      className: "text-input",
      type: "number",
      min: "0.5",
      max: "99",
      step: "0.5",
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
            if (!val) return;
            if (this._demoMode) {
              const lst = this._currentDemoList();
              if (!lst) return;
              const qtyVal = Number(qtyInput.value || 1);
              const dtVal = dateInput.value || todayIsoLocal();
              lst.purchases.unshift({
                id: `dp-${Date.now()}`,
                datum: dtVal,
                raw_summary: val,
                display_name: val,
                quantity: qtyVal,
                batch_id: null,
                source: "manual",
              });
              const key = val.toLowerCase().replace(/\s+/g, "-");
              if (!lst.forecasts.some((x) => x.item_key === key)) {
                lst.forecasts.push(
                  buildDemoItem({
                    key,
                    name: val,
                    status: "learning",
                    cycle: null,
                    daysAgo: 0,
                    buyCount: 1,
                    confidence: "low",
                    p25: null,
                    p75: null,
                  })
                );
              }
              nameInput.value = "";
              delete this._drafts["manual-name"];
              this._showToast(t.toastSaved);
              return;
            }
            if (!this._selectedEntryId) return;
            try {
              await this._hass.callWS({
                type: "shopping_radar/record_purchase",
                entry_id: this._selectedEntryId,
                summary: val,
                purchase_date: dateInput.value || null,
                quantity: Number(qtyInput.value || 1),
              });
              nameInput.value = "";
              delete this._drafts["manual-name"];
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
              if (this._demoMode) {
                const lst = this._currentDemoList();
                if (lst) {
                  lst.purchases = lst.purchases.filter((x) => x.id !== p.id);
                  this._render();
                }
                return;
              }
              try {
                await this._hass.callWS({
                  type: "shopping_radar/delete_purchase",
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

    return h(
      "section",
      null,
      manualBox,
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
                          if (this._demoMode) {
                            const lst = this._currentDemoList();
                            if (lst) {
                              lst.purchases = lst.purchases.filter(
                                (x) => x.batch_id !== g.batch_id
                              );
                              this._render();
                            }
                            return;
                          }
                          try {
                            await this._hass.callWS({
                              type: "shopping_radar/undo_batch",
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
              : h(
                  "div",
                  { className: "item-list", style: { marginBottom: "10px" } },
                  renderPurchaseRow(g.items[0])
                )
          )
        : this._renderEmptyWithDemoCta(t.emptyHistory, t)
    );
  }

  async _saveOptionsPatch(patch) {
    const t = this._t();
    if (this._demoMode) {
      if (this._demoUniverse) {
        this._demoUniverse.options = {
          ...(this._demoUniverse.options || {}),
          ...patch,
        };
      }
      this._showToast(t.toastSaved);
      return;
    }
    if (!this._hass || !this._selectedEntryId) return;
    try {
      const res = await this._hass.callWS({
        type: "shopping_radar/update_options",
        entry_id: this._selectedEntryId,
        ...patch,
      });
      if (this._state && res?.options) {
        this._state.options = res.options;
      }
      this._showToast(t.toastSaved);
    } catch (err) {
      this._showToast(err?.message || "Error");
    }
  }

  async _runAiMergeScan(aiEntityId) {
    const t = this._t();
    const isDe = this._isDe();
    if (this._demoMode) {
      const lst = this._currentDemoList();
      const hasSrc = lst?.forecasts.find((x) => x.item_key === "vollmilch-syn");
      const hasDst = lst?.forecasts.find((x) => x.item_key === "vollmilch");
      this._aiSuggestions =
        hasSrc && hasDst
          ? [
              {
                source_key: hasSrc.item_key,
                source_name: hasSrc.display_name,
                target_key: hasDst.item_key,
                target_name: hasDst.display_name,
                suggested_name: hasDst.display_name,
                reason: isDe
                  ? "Gleicher Alltagsartikel (Vollmilch) – Schreibvariante mit Packungsgröße aus einzelnem Einkauf."
                  : "Same everyday product (whole milk) – packaging label variant from a single buy.",
              },
            ]
          : [];
      this._render();
      return;
    }

    if (!this._hass || !this._selectedEntryId) return;
    this._aiLoading = true;
    this._render();
    try {
      const res = await this._hass.callWS({
        type: "shopping_radar/ai_suggest_merges",
        entry_id: this._selectedEntryId,
        ai_entity_id: aiEntityId,
      });
      this._aiSuggestions = Array.isArray(res?.suggestions) ? res.suggestions : [];
    } catch (err) {
      this._showToast(err?.message || "AI error");
    } finally {
      this._aiLoading = false;
      this._render();
    }
  }

  async _applyAiMergeSuggestion(sug) {
    const t = this._t();
    if (this._demoMode) {
      const lst = this._currentDemoList();
      const target = lst?.forecasts.find((x) => x.item_key === sug.target_key);
      if (lst && target) {
        target.merged_aliases = [...(target.merged_aliases || []), sug.source_key];
        if (sug.suggested_name) target.display_name = sug.suggested_name;
        lst.forecasts = lst.forecasts.filter((x) => x.item_key !== sug.source_key);
      }
      this._aiSuggestions = (this._aiSuggestions || []).filter(
        (x) => !(x.source_key === sug.source_key && x.target_key === sug.target_key)
      );
      this._showToast(t.toastAiMerged);
      return;
    }

    if (!this._hass || !this._selectedEntryId) return;
    try {
      await this._hass.callWS({
        type: "shopping_radar/merge_items",
        entry_id: this._selectedEntryId,
        source_key: sug.source_key,
        target_key: sug.target_key,
      });
      if (sug.suggested_name && sug.suggested_name !== sug.target_name) {
        await this._hass.callWS({
          type: "shopping_radar/update_item",
          entry_id: this._selectedEntryId,
          item_key: sug.target_key,
          custom_display_name: sug.suggested_name,
        });
      }
      this._aiSuggestions = (this._aiSuggestions || []).filter(
        (x) => !(x.source_key === sug.source_key && x.target_key === sug.target_key)
      );
      this._showToast(t.toastAiMerged);
    } catch (err) {
      this._showToast(err?.message || "Error");
    }
  }

  _renderSettingsTab(st, t, _isDe) {
    const isAdmin = Boolean(st?.is_admin);
    const opts = st?.options || {
      append_source_tag: Boolean(st?.append_source_tag),
      disappearance_counts_as_purchase: Boolean(st?.disappearance_counts_as_purchase),
      auto_push_enabled: false,
      auto_push_scope: "due_or_overdue",
      auto_push_min_confidence: "medium",
      max_due_soon_days: 5,
      quantity_factor_enabled: true,
      ai_entity_id: "",
    };
    const aiAgents = Array.isArray(st?.ai_agents) ? st.ai_agents : [];
    const currentAiId =
      opts.ai_entity_id || (aiAgents.length === 1 ? aiAgents[0].entity_id : "");

    const makeToggleRow = (optKey, title, desc) =>
      h(
        "div",
        { className: "setting-row" },
        h(
          "div",
          { className: "setting-info" },
          h("div", { className: "setting-title" }, title),
          h("div", { className: "setting-desc" }, desc)
        ),
        h(
          "div",
          { className: "setting-control" },
          h("input", {
            className: "setting-chk",
            type: "checkbox",
            "data-key": `opt-${optKey}`,
            checked: Boolean(opts[optKey]),
            disabled: !isAdmin,
            onChange: (ev) => {
              this._saveOptionsPatch({ [optKey]: Boolean(ev.target.checked) });
            },
          })
        )
      );

    const optionsCard = h(
      "div",
      { className: "card-box" },
      h("h3", null, t.settingsListTitle),
      !isAdmin
        ? h(
            "div",
            { className: "setting-desc", style: { marginBottom: "10px" } },
            t.settingsAdminNote
          )
        : null,
      makeToggleRow("append_source_tag", t.optSourceTagTitle, t.optSourceTagDesc),
      makeToggleRow(
        "disappearance_counts_as_purchase",
        t.optTodoistTitle,
        t.optTodoistDesc
      ),
      makeToggleRow("auto_push_enabled", t.optAutoPushTitle, t.optAutoPushDesc),
      opts.auto_push_enabled
        ? h(
            "div",
            { className: "setting-row" },
            h(
              "div",
              { className: "setting-info" },
              h("div", { className: "setting-title" }, t.optAutoPushScopeTitle)
            ),
            h(
              "div",
              { className: "setting-control" },
              h(
                "select",
                {
                  className: "select-input",
                  disabled: !isAdmin,
                  onChange: (ev) =>
                    this._saveOptionsPatch({ auto_push_scope: ev.target.value }),
                },
                [
                  ["overdue", t.scopeOverdue],
                  ["due_or_overdue", t.scopeDueOrOverdue],
                  ["overdue_and_due_soon", t.scopeAllDueSoon],
                ].map(([val, lbl]) =>
                  h("option", { value: val, selected: opts.auto_push_scope === val }, lbl)
                )
              )
            )
          )
        : null,
      opts.auto_push_enabled
        ? h(
            "div",
            { className: "setting-row" },
            h(
              "div",
              { className: "setting-info" },
              h("div", { className: "setting-title" }, t.optAutoPushConfTitle)
            ),
            h(
              "div",
              { className: "setting-control" },
              h(
                "select",
                {
                  className: "select-input",
                  disabled: !isAdmin,
                  onChange: (ev) =>
                    this._saveOptionsPatch({
                      auto_push_min_confidence: ev.target.value,
                    }),
                },
                [
                  ["low", t.confOptLow],
                  ["medium", t.confOptMed],
                  ["high", t.confOptHigh],
                ].map(([val, lbl]) =>
                  h(
                    "option",
                    { value: val, selected: opts.auto_push_min_confidence === val },
                    lbl
                  )
                )
              )
            )
          )
        : null,
      makeToggleRow("quantity_factor_enabled", t.optQtyFactorTitle, t.optQtyFactorDesc),
      h(
        "div",
        { className: "setting-row" },
        h(
          "div",
          { className: "setting-info" },
          h("div", { className: "setting-title" }, t.optDueSoonWindowTitle),
          h("div", { className: "setting-desc" }, t.optDueSoonWindowDesc)
        ),
        h(
          "div",
          { className: "setting-control" },
          h("input", {
            className: "text-input",
            type: "number",
            "data-key": "opt-max-due-soon",
            min: "1",
            max: "14",
            step: "1",
            value: String(opts.max_due_soon_days ?? 5),
            disabled: !isAdmin,
            style: { width: "74px" },
            onChange: (ev) => {
              const v = Math.max(1, Math.min(14, Number(ev.target.value || 5)));
              this._saveOptionsPatch({ max_due_soon_days: Math.round(v) });
            },
          })
        )
      )
    );

    const aiSelect = h(
      "select",
      {
        className: "select-input",
        "data-key": "opt-ai-entity",
        disabled: !isAdmin || !aiAgents.length,
        style: { flex: "1 1 240px" },
        onChange: (ev) => {
          this._saveOptionsPatch({ ai_entity_id: ev.target.value });
        },
      },
      h("option", { value: "", selected: !currentAiId }, t.aiNoneOption),
      aiAgents.map((ag) =>
        h(
          "option",
          { value: ag.entity_id, selected: ag.entity_id === currentAiId },
          ag.name
        )
      )
    );

    const aiCard = h(
      "div",
      { className: "card-box" },
      h("h3", null, t.aiTitle),
      h(
        "div",
        { className: "setting-desc", style: { marginBottom: "12px" } },
        t.aiDesc
      ),
      !aiAgents.length
        ? h(
            "div",
            { className: "banner", style: { marginBottom: "10px" } },
            t.aiNoAgentsHint
          )
        : null,
      h(
        "div",
        { className: "form-row" },
        aiSelect,
        h(
          "button",
          {
            className: "btn btn-primary",
            type: "button",
            disabled: !isAdmin || this._aiLoading || (!currentAiId && !aiSelect.value),
            onClick: () => {
              const chosen = aiSelect.value || currentAiId;
              if (chosen) this._runAiMergeScan(chosen);
            },
          },
          this._aiLoading ? t.aiAnalyzing : t.aiAnalyzeBtn
        )
      ),
      Array.isArray(this._aiSuggestions)
        ? this._aiSuggestions.length
          ? h(
              "div",
              null,
              this._aiSuggestions.map((sug) =>
                h(
                  "div",
                  { className: "ai-sug-card" },
                  h(
                    "div",
                    { className: "setting-info" },
                    h(
                      "div",
                      { className: "setting-title" },
                      t.aiMergeArrow(sug.source_name, sug.target_name)
                    ),
                    sug.suggested_name
                      ? h(
                          "div",
                          { className: "setting-desc" },
                          t.aiSuggestedName(sug.suggested_name)
                        )
                      : null,
                    sug.reason
                      ? h("div", { className: "setting-desc" }, sug.reason)
                      : null
                  ),
                  h(
                    "div",
                    { className: "setting-control" },
                    h(
                      "button",
                      {
                        className: "btn btn-primary",
                        type: "button",
                        disabled: !isAdmin,
                        onClick: () => this._applyAiMergeSuggestion(sug),
                      },
                      t.mergeBtn
                    ),
                    h(
                      "button",
                      {
                        className: "btn",
                        type: "button",
                        onClick: () => {
                          this._aiSuggestions = (this._aiSuggestions || []).filter(
                            (x) =>
                              !(
                                x.source_key === sug.source_key &&
                                x.target_key === sug.target_key
                              )
                          );
                          this._render();
                        },
                      },
                      t.aiDismissBtn
                    )
                  )
                )
              )
            )
          : h(
              "div",
              { className: "setting-desc", style: { marginTop: "12px" } },
              t.aiNoSuggestions
            )
        : null
    );

    const fileInput = h("input", {
      type: "file",
      accept: ".json,application/json",
      style: { display: "none" },
      onChange: async (ev) => {
        const file = ev.target.files?.[0];
        ev.target.value = "";
        if (!file) return;
        if (this._demoMode) {
          this._showToast(t.demoImportBlocked);
          return;
        }
        if (!window.confirm(t.importConfirm)) return;
        try {
          const txt = await file.text();
          const parsed = JSON.parse(txt);
          await this._hass.callWS({
            type: "shopping_radar/import_data",
            entry_id: this._selectedEntryId,
            payload: parsed,
          });
          this._showToast(t.toastSaved);
        } catch (err) {
          this._showToast(err?.message || "Import error");
        }
      },
    });

    const backupCard = h(
      "div",
      { className: "card-box" },
      h("h3", null, t.backupTitle),
      h(
        "div",
        { className: "setting-desc", style: { marginBottom: "12px" } },
        t.backupDesc
      ),
      h(
        "div",
        { className: "form-row" },
        h(
          "button",
          {
            className: "btn btn-primary",
            type: "button",
            disabled: !isAdmin,
            onClick: async () => {
              try {
                const data = this._demoMode
                  ? {
                      demo: true,
                      exported_at: new Date().toISOString(),
                      purchases: st.purchases,
                    }
                  : await this._hass.callWS({
                      type: "shopping_radar/export_data",
                      entry_id: this._selectedEntryId,
                    });
                const blob = new Blob([JSON.stringify(data, null, 2)], {
                  type: "application/json",
                });
                const url = URL.createObjectURL(blob);
                const prefix = this._demoMode
                  ? "shopping-radar-demo"
                  : "shopping-radar-backup";
                const a = h("a", {
                  href: url,
                  download: `${prefix}-${todayIsoLocal()}.json`,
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
            disabled: !isAdmin,
            onClick: () => {
              if (this._demoMode) {
                this._showToast(t.demoImportBlocked);
                return;
              }
              fileInput.click();
            },
          },
          t.importBtn
        ),
        fileInput
      )
    );

    return h("section", null, optionsCard, aiCard, backupCard);
  }

  _closeDetailModal() {
    if (this._detailItemKey) {
      delete this._drafts[`rename-${this._detailItemKey}`];
      delete this._drafts[`merge-${this._detailItemKey}`];
    }
    this._detailItemKey = null;
    this._render();
  }

  _renderDetailModal(st, t, isDe) {
    if (!this._detailItemKey || !st?.forecasts) return null;
    const fc = st.forecasts.find((x) => x.item_key === this._detailItemKey);
    if (!fc) return null;

    const isAdmin = Boolean(st.is_admin);
    const otherProducts = st.forecasts.filter((x) => x.item_key !== fc.item_key);

    const renameInput = this._draftField("input", `rename-${fc.item_key}`, fc.display_name, {
      className: "text-input",
      type: "text",
      style: { flex: "1" },
    });

    const mergeKey = `merge-${fc.item_key}`;
    const mergeSelect = h(
      "select",
      {
        className: "select-input",
        style: { flex: "1" },
        "data-key": mergeKey,
        onChange: (ev) => {
          this._drafts[mergeKey] = ev.target.value;
        },
      },
      otherProducts.map((o) =>
        h(
          "option",
          { value: o.item_key, selected: this._drafts[mergeKey] === o.item_key },
          o.display_name
        )
      )
    );

    return h(
      "div",
      {
        className: "modal-backdrop",
        onClick: (ev) => {
          if (ev.target === ev.currentTarget) {
            this._closeDetailModal();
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
                this._closeDetailModal();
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
                      if (this._demoMode) {
                        fc.display_name = renameInput.value.trim() || fc.display_name;
                        delete this._drafts[`rename-${fc.item_key}`];
                        this._showToast(t.toastSaved);
                        return;
                      }
                      try {
                        await this._hass.callWS({
                          type: "shopping_radar/update_item",
                          entry_id: this._selectedEntryId,
                          item_key: fc.item_key,
                          custom_display_name: renameInput.value,
                        });
                        delete this._drafts[`rename-${fc.item_key}`];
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
                      if (this._demoMode) {
                        fc.ignored = !fc.ignored;
                        fc.status = fc.ignored ? "ignored" : fc._origStatus || "due_soon";
                        this._showToast(t.toastSaved);
                        return;
                      }
                      try {
                        await this._hass.callWS({
                          type: "shopping_radar/update_item",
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
                            if (this._demoMode) {
                              const lst = this._currentDemoList();
                              const target = lst?.forecasts.find((x) => x.item_key === dst);
                              if (lst && target) {
                                target.merged_aliases = [
                                  ...(target.merged_aliases || []),
                                  fc.item_key,
                                ];
                                lst.forecasts = lst.forecasts.filter(
                                  (x) => x.item_key !== fc.item_key
                                );
                                delete this._drafts[`rename-${fc.item_key}`];
                                delete this._drafts[`merge-${fc.item_key}`];
                                this._detailItemKey = dst;
                                this._showToast(t.toastSaved);
                              }
                              return;
                            }
                            try {
                              await this._hass.callWS({
                                type: "shopping_radar/merge_items",
                                entry_id: this._selectedEntryId,
                                source_key: fc.item_key,
                                target_key: dst,
                              });
                              delete this._drafts[`rename-${fc.item_key}`];
                              delete this._drafts[`merge-${fc.item_key}`];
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
                                if (this._demoMode) {
                                  fc.merged_aliases = fc.merged_aliases.filter((x) => x !== ak);
                                  this._render();
                                  return;
                                }
                                await this._hass.callWS({
                                  type: "shopping_radar/unmerge_alias",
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

  _draftField(tag, key, defaultValue, props) {
    const userOnInput = props.onInput;
    const el = h(tag, {
      ...props,
      "data-key": key,
      onInput: (ev) => {
        this._drafts[key] = ev.target.value;
        if (userOnInput) userOnInput(ev);
      },
    });
    el.value = Object.prototype.hasOwnProperty.call(this._drafts, key)
      ? this._drafts[key]
      : defaultValue;
    return el;
  }

  _editingField() {
    const ae = this.shadowRoot?.activeElement;
    if (!ae) return null;
    const tag = ae.tagName;
    if (tag !== "INPUT" && tag !== "TEXTAREA" && tag !== "SELECT") return null;
    if (ae.type === "checkbox" || ae.type === "file") return null;
    return ae;
  }

  /** Render for background reasons (subscription push, toast timeout):
   *  wait while the user is editing a form field and render on blur instead. */
  _renderSoon() {
    if (this._editingField()) {
      this._deferredRender = true;
      return;
    }
    this._render();
  }

  _render() {
    if (!this._root) return;
    const ae = this._editingField();
    const focusKey = ae?.getAttribute("data-key") || null;
    let selStart = null;
    let selEnd = null;
    if (ae) {
      try {
        selStart = ae.selectionStart;
        selEnd = ae.selectionEnd;
      } catch (_err) {
        selStart = null;
      }
    }
    this._deferredRender = false;
    this._renderInner();
    if (focusKey) {
      const el = this.shadowRoot.querySelector(`[data-key="${CSS.escape(focusKey)}"]`);
      if (el) {
        el.focus({ preventScroll: true });
        if (selStart !== null && typeof el.setSelectionRange === "function") {
          try {
            el.setSelectionRange(selStart, selEnd ?? selStart);
          } catch (_err) {
            /* date/number inputs do not support selection ranges */
          }
        }
      }
    }
  }

  _renderInner() {
    const t = this._t();
    const isDe = this._isDe();
    const st = this._currentViewState();

    const entries = st?.entries || [];
    const activeEntryId = this._demoMode
      ? st?.selected_entry_id
      : this._selectedEntryId;

    const listSwitcher =
      entries.length > 1
        ? h(
            "select",
            {
              className: "select-input",
              onChange: (ev) => {
                this._selectedKeys.clear();
                if (this._demoMode && this._demoUniverse) {
                  this._demoUniverse.selected_entry_id = ev.target.value;
                  this._render();
                } else {
                  this._selectedEntryId = ev.target.value;
                  this._fetchState();
                }
              },
            },
            entries.map((e) =>
              h(
                "option",
                {
                  value: e.entry_id,
                  selected: e.entry_id === activeEntryId,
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

    const demoToggleBtn = h(
      "button",
      {
        className: `btn-demo-toggle ${this._demoMode ? "active" : ""}`,
        type: "button",
        onClick: () => {
          if (this._demoMode) this._exitDemoMode();
          else this._enterDemoMode();
        },
      },
      this._demoMode ? t.demoBtnExit : t.demoBtnOpen
    );

    const header = h(
      "header",
      { className: "topbar" },
      h(
        "div",
        { className: "topbar-left" },
        this._buildMenuButton(),
        h("h1", { className: "brand-title" }, t.title),
        this._demoMode ? h("span", { className: "demo-pill-tag" }, t.demoTag) : null
      ),
      h("div", { className: "topbar-right" }, listSwitcher, statusBadge, demoToggleBtn)
    );

    if (!st || !entries.length) {
      setChildren(
        this._root,
        header,
        h(
          "main",
          { className: "container" },
          this._renderEmptyWithDemoCta(t.noEntries, t)
        ),
        this._toastMsg ? h("div", { className: "toast" }, this._toastMsg) : null
      );
      return;
    }

    const demoBanner = this._demoMode
      ? h(
          "div",
          { className: "demo-banner" },
          h("span", null, t.demoBannerText),
          h(
            "div",
            { className: "demo-banner-actions" },
            h(
              "button",
              {
                className: "btn",
                type: "button",
                onClick: () => this._resetDemoMode(),
              },
              t.demoBtnReset
            ),
            h(
              "button",
              {
                className: "btn btn-primary",
                type: "button",
                onClick: () => this._exitDemoMode(),
              },
              t.demoBtnExit
            )
          )
        )
      : null;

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
        ["settings", t.tabSettings],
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
      tabContent = this._renderSuggestionsTab(st, t, isDe);
    } else if (this._activeTab === "products") {
      tabContent = this._renderProductsTab(st, t, isDe);
    } else if (this._activeTab === "settings") {
      tabContent = this._renderSettingsTab(st, t, isDe);
    } else {
      tabContent = this._renderHistoryTab(st, t, isDe);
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

    setChildren(
      this._root,
      header,
      h(
        "main",
        { className: "container" },
        demoBanner,
        st.show_todoist_hint ? h("div", { className: "banner" }, t.todoistHint) : null,
        kpis,
        tabs,
        tabContent
      ),
      selectionBar,
      this._renderDetailModal(st, t, isDe),
      this._toastMsg ? h("div", { className: "toast" }, this._toastMsg) : null
    );
  }
}

if (!customElements.get("shopping-radar-panel")) {
  customElements.define("shopping-radar-panel", ShoppingRadarPanel);
}
