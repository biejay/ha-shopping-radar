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
  .item-row.selectable {
    cursor: pointer;
  }
  .item-row.selected {
    border-color: var(--primary-color, #03a9f4);
    background: rgba(3, 169, 244, 0.07);
  }
  .item-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px 14px;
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
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px 8px;
  }
  .item-main .item-sub,
  .item-main .progress-track {
    flex: 1 0 100%;
    margin-top: 0;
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
  .snooze-line {
    flex: 1 0 100%;
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 13px;
    color: var(--secondary-text-color, #6b7280);
  }
  .fold {
    margin-top: 14px;
  }
  .fold-head {
    width: 100%;
    background: none;
    border: none;
    border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    padding: 12px 2px;
    font-size: 14px;
    font-weight: 600;
    font-family: inherit;
    color: var(--secondary-text-color, #6b7280);
    text-align: left;
    cursor: pointer;
  }
  .fold-note {
    margin: 0 2px 10px;
  }
  .name-banner,
  .name-card {
    background: rgba(2, 132, 199, 0.07);
    border: 1px solid rgba(2, 132, 199, 0.35);
    border-radius: 12px;
    padding: 10px 14px;
    margin-bottom: 14px;
    font-size: 14px;
    line-height: 1.4;
  }
  .name-banner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }
  .name-card-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 4px;
  }
  .name-row {
    border-top: 1px solid rgba(2, 132, 199, 0.25);
    padding: 12px 0;
    margin-top: 8px;
  }
  .name-row.single {
    border-top: none;
    margin-top: 0;
    padding: 0 0 4px;
  }
  .name-row .text-input {
    width: 100%;
    max-width: 360px;
    margin-top: 8px;
    min-height: 40px;
  }
  .picks {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 8px;
  }
  .pick {
    min-height: 40px;
    padding: 7px 12px;
    border-radius: 10px;
    border: 1px solid var(--primary-color, #0284c7);
    background: var(--card-background-color, #ffffff);
    color: var(--primary-text-color, #1c1e21);
    font-size: 14px;
    font-family: inherit;
    text-align: left;
    overflow-wrap: anywhere;
    cursor: pointer;
  }
  .pick.on {
    border-color: var(--success-color, #059669);
    background: rgba(16, 185, 129, 0.15);
    font-weight: 600;
  }
  .pick.other {
    border-style: dashed;
    border-color: var(--divider-color, rgba(0, 0, 0, 0.3));
    color: var(--secondary-text-color, #6b7280);
  }
  .pick:disabled {
    opacity: 0.55;
    cursor: default;
  }
  .result-line {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 10px;
    margin-top: 8px;
    font-size: 13px;
    line-height: 1.45;
  }
  .result-line .btn:not(.btn-primary) {
    color: var(--primary-text-color, #1c1e21);
  }
  .result-line.ok {
    color: var(--success-color, #059669);
  }
  .result-line.err {
    color: var(--error-color, #dc2626);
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
  .csv-modal {
    max-width: 900px;
    padding: 18px;
  }
  .csv-target {
    border: 1px solid var(--primary-color, #0284c7);
    background: rgba(2, 132, 199, 0.08);
    border-radius: 10px;
    padding: 10px 14px;
    margin-bottom: 12px;
  }
  .csv-target strong {
    font-size: 16px;
  }
  .csv-note {
    font-size: 12px;
    color: var(--secondary-text-color, #6b7280);
    line-height: 1.45;
  }
  .csv-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px 14px;
    margin: 12px 0;
  }
  .csv-field {
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-size: 13px;
    min-width: 0;
  }
  .csv-field > span {
    font-weight: 600;
  }
  .csv-field select,
  .csv-field input {
    width: 100%;
    min-height: 38px;
  }
  .csv-check {
    display: flex;
    align-items: center;
    gap: 10px;
    min-height: 40px;
    font-size: 13px;
    cursor: pointer;
  }
  .csv-check input {
    width: 20px;
    height: 20px;
    flex: 0 0 auto;
    accent-color: var(--primary-color, #03a9f4);
  }
  .csv-msg {
    border-radius: 10px;
    padding: 10px 14px;
    margin: 10px 0;
    font-size: 13px;
    line-height: 1.45;
  }
  .csv-msg-warn {
    background: rgba(245, 158, 11, 0.14);
    border: 1px solid rgba(245, 158, 11, 0.5);
  }
  .csv-msg-err {
    background: rgba(239, 68, 68, 0.1);
    border: 1px solid rgba(239, 68, 68, 0.45);
    color: var(--error-color, #dc2626);
  }
  pre.ai-excerpt {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    max-height: 180px;
    overflow: auto;
    margin: 4px 0 0;
    padding: 8px 10px;
    border-radius: 8px;
    background: rgba(127, 127, 127, 0.1);
    color: var(--primary-text-color, #111827);
    font-size: 12px;
    line-height: 1.4;
  }
  .ai-running {
    background: rgba(2, 132, 199, 0.08);
    border: 1px solid rgba(2, 132, 199, 0.35);
  }
  .ai-error-text {
    overflow-wrap: anywhere;
  }
  .csv-msg-ok {
    background: rgba(16, 185, 129, 0.12);
    border: 1px solid rgba(16, 185, 129, 0.45);
  }
  .csv-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin: 8px 0;
  }
  .csv-table-wrap {
    overflow-x: auto;
    border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    border-radius: 8px;
    margin: 6px 0 12px;
  }
  .csv-table {
    border-collapse: collapse;
    width: 100%;
    font-size: 12.5px;
  }
  .csv-table td {
    overflow-wrap: break-word;
    hyphens: auto;
  }
  .csv-table td:nth-child(1),
  .csv-table td:nth-child(2),
  .csv-table td:nth-child(4) {
    white-space: nowrap;
  }
  .csv-table th,
  .csv-table td {
    text-align: left;
    padding: 6px 8px;
    border-bottom: 1px solid var(--divider-color, rgba(0, 0, 0, 0.08));
    vertical-align: top;
  }
  .csv-table th {
    font-weight: 600;
    background: var(--primary-background-color, #f5f7fa);
  }
  .csv-table tr.csv-skip td {
    background: rgba(239, 68, 68, 0.1);
    color: var(--error-color, #dc2626);
  }
  .csv-list {
    max-height: 280px;
    overflow-y: auto;
    border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    border-radius: 8px;
    margin: 6px 0;
  }
  .csv-art-row {
    display: flex;
    align-items: flex-start;
    gap: 10px;
    padding: 8px 10px;
    min-height: 44px;
    border-bottom: 1px solid var(--divider-color, rgba(0, 0, 0, 0.08));
    cursor: pointer;
  }
  .csv-art-row:last-child {
    border-bottom: none;
  }
  .csv-art-row input {
    width: 20px;
    height: 20px;
    margin-top: 2px;
    flex: 0 0 auto;
    accent-color: var(--primary-color, #03a9f4);
  }
  .csv-art-main {
    flex: 1 1 auto;
    min-width: 0;
  }
  .csv-art-meta {
    font-size: 11.5px;
    color: var(--secondary-text-color, #6b7280);
  }
  .csv-footer {
    position: sticky;
    bottom: -18px;
    background: var(--card-background-color, #ffffff);
    border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    margin: 14px -18px -18px;
    padding: 12px 18px;
    display: flex;
    gap: 8px;
    justify-content: flex-end;
    flex-wrap: wrap;
  }
  .csv-footer .btn,
  .csv-result-actions .btn {
    min-height: 40px;
  }
  .csv-result-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 10px;
    margin: 12px 0;
  }
  .csv-result-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 12px;
  }
  .hist-csv-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
    background: var(--card-background-color, #ffffff);
    border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.1));
    border-radius: 10px;
    padding: 10px 14px;
    margin-bottom: 8px;
    font-size: 13px;
  }
  .variants-box {
    background: var(--primary-background-color, #f5f7fa);
    border-radius: 8px;
    padding: 10px 12px;
    margin: 0 0 14px;
    font-size: 13px;
  }
  .manual-result {
    margin-top: 10px;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 13px;
    background: rgba(2, 132, 199, 0.1);
    border: 1px solid rgba(2, 132, 199, 0.35);
  }
  @media (min-width: 601px) {
    .phone-only {
      display: none !important;
    }
  }
  @media (max-width: 600px) {
    .wide-only {
      display: none !important;
    }
    .topbar {
      padding: 8px 12px;
      gap: 6px 12px;
    }
    .container {
      padding: 10px 12px 92px;
    }
    .kpi-grid {
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 6px;
      margin-bottom: 6px;
    }
    .kpi-card {
      padding: 6px 4px;
      border-radius: 10px;
      text-align: center;
    }
    .kpi-label {
      font-size: 11px;
      text-transform: none;
      letter-spacing: 0;
      margin-bottom: 0;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .kpi-value {
      font-size: 18px;
    }
    .tabs {
      gap: 0;
      margin-bottom: 10px;
    }
    .tab-btn {
      flex: 1 0 auto;
      padding: 10px 7px;
    }
    .toolbar {
      flex-direction: column;
      flex-wrap: nowrap;
      align-items: stretch;
      gap: 8px;
      margin-bottom: 10px;
    }
    .filter-pills {
      flex-wrap: nowrap;
      overflow-x: auto;
      scrollbar-width: none;
    }
    .fpill {
      flex: 0 0 auto;
      white-space: nowrap;
      min-height: 34px;
    }
    .item-list {
      gap: 6px;
    }
    .item-row {
      padding: 8px 10px;
      border-radius: 10px;
      gap: 8px;
    }
    .item-left {
      flex: 1 1 0;
      gap: 10px;
    }
    .item-chk {
      width: 22px;
      height: 22px;
    }
    .item-main {
      gap: 2px 8px;
    }
    .item-main .item-name-btn {
      flex: 1 0 100%;
      overflow-wrap: anywhere;
    }
    .item-main .item-sub {
      flex: 0 1 auto;
    }
    .item-main .progress-track {
      display: none;
    }
    .item-actions {
      flex-wrap: nowrap;
    }
    .item-actions .btn.phone-only {
      width: 40px;
      height: 40px;
      padding: 0;
      font-size: 18px;
      line-height: 1;
    }
    .snooze-line .btn {
      min-height: 40px;
      padding: 6px 14px;
    }
    .selection-bar strong {
      white-space: nowrap;
    }
    .selection-bar .btn {
      min-height: 40px;
    }
    .app-root .toast {
      left: 12px;
      right: 12px;
      bottom: 76px;
      text-align: center;
    }
    .selection-bar {
      left: 12px;
      right: 12px;
      bottom: 12px;
      transform: none;
      justify-content: space-between;
      gap: 8px;
      padding: 8px 12px;
      border-radius: 14px;
    }
    .name-banner,
    .name-card {
      padding: 8px 12px;
      margin-bottom: 10px;
    }
    .modal-backdrop {
      padding: 8px;
    }
    .csv-modal {
      padding: 14px;
      max-height: 94vh;
    }
    .csv-grid {
      grid-template-columns: minmax(0, 1fr);
    }
    .csv-result-grid {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .csv-footer {
      bottom: -14px;
      margin: 14px -14px -14px;
      padding: 10px 14px;
    }
    .csv-footer .btn,
    .csv-result-actions .btn {
      flex: 1 1 100%;
      min-height: 44px;
    }
    .csv-art-row {
      min-height: 48px;
    }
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
    demoCardTitle: "Demo-Ansicht",
    demoCardDesc: "Zeigt das Panel mit Beispieldaten, ohne deine echten Daten anzufassen.",
    demoBtnExit: "✕ Demo beenden",
    demoBtnReset: "↺ Zurücksetzen",
    demoCtaEmpty: "✨ Vorschau mit Beispieldaten ansehen",
    demoBannerText:
      "Demo-Ansicht aktiv: So sieht Shopping Radar nach einigen Wochen Nutzung aus. Du kannst alle Aktionen gefahrlos ausprobieren – deine echten Daten und deine Einkaufsliste bleiben unberührt.",
    demoImportBlocked:
      "Bitte beende zuerst die Demo-Ansicht, bevor du ein echtes JSON-Backup importierst.",
    csvBtn: "⬆️ CSV importieren",
    csvCardTitle: "CSV-Import (alte Einkaufslisten)",
    csvCardDesc:
      "Lade eine beliebige CSV-Datei hoch, z. B. alte Einkaufslisten oder Kassenbon-Exporte. Du wählst Datum, Artikel und optional die Menge. Die Käufe werden dieser Liste hinzugefügt – nichts wird ersetzt – und fließen in die Prognose ein. Die Datei bleibt im Browser, nur die gewählten Spalten werden übertragen.",
    demoCsvBlocked:
      "Bitte beende zuerst die Demo-Ansicht, bevor du eine CSV-Datei importierst.",
    csvTitle: "CSV importieren",
    csvTarget: "Ziel-Liste",
    csvTargetNoteMulti:
      "Der Import geht nur in diese Liste. Für eine andere Liste schließe den Dialog und wechsle oben die Liste.",
    csvTargetNote:
      "Die Käufe werden dieser Liste hinzugefügt, vorhandene Käufe bleiben unverändert.",
    csvFileInfo: (name, rows, enc, delim) =>
      `${name} · ${rows} Datenzeilen · ${enc} · Trennzeichen ${delim}`,
    csvPreambleDropped: (n) => `${n} Vorspann-Zeile(n) vor der Tabelle ignoriert.`,
    csvXlsx:
      "Das ist eine Excel-/Tabellendatei. Bitte speichere sie in Excel oder Numbers als „CSV (Trennzeichen-getrennt)“ und wähle diese Datei.",
    csvEmptyFile: "In der Datei wurden keine Daten gefunden.",
    csvOneColumn:
      "Es wurde nur eine Spalte erkannt. Prüfe unter „Erweitert“ das Trennzeichen.",
    csvTooManyRows: (n, max) =>
      `Die Datei hat ${n} Zeilen, erlaubt sind höchstens ${max}. Bitte teile sie auf.`,
    csvTooBig:
      "Die gewählten Daten sind für eine Übertragung zu groß. Bitte teile die Datei in mehrere kleinere Dateien auf.",
    csvReadError: "Die Datei konnte nicht gelesen werden.",
    csvHasHeader: "Erste Zeile enthält Spaltennamen",
    csvColDate: "Datum",
    csvColArticle: "Artikel",
    csvColQty: "Menge (optional)",
    csvColFilter: "Filter-Spalte (optional)",
    csvChoose: "– bitte wählen –",
    csvNoQty: "– keine – (immer 1)",
    csvNoFilter: "– keine –",
    csvColLabel: "Spalte",
    csvSameColumn: "Datum und Artikel dürfen nicht dieselbe Spalte sein.",
    csvDateFormat: "Datumsformat",
    csvDateAuto: (label) =>
      label ? `Automatisch (erkannt: ${label})` : "Automatisch (nicht erkannt)",
    csvDateFormats: {
      iso: "JJJJ-MM-TT",
      ymd_slash: "JJJJ/MM/TT",
      dmy_dot: "TT.MM.JJJJ",
      dmy_slash: "TT/MM/JJJJ",
      dmy_dash: "TT-MM-JJJJ",
      mdy_slash: "MM/TT/JJJJ",
      excel: "Excel-Seriennummer",
    },
    csvDateAmbiguous:
      "Das Datumsformat ist nicht eindeutig: alle Werte passen zu Tag/Monat und zu Monat/Tag. Angenommen wird Tag zuerst – bitte prüfen.",
    csvDateFrom: "Nur Käufe ab Datum (optional)",
    csvAdvanced: "Erweitert",
    csvDelimiter: "Trennzeichen",
    csvAuto: "Automatisch",
    csvDelimNames: { ";": "Semikolon ( ; )", ",": "Komma ( , )", "\t": "Tabulator", "|": "Senkrechter Strich ( | )" },
    csvEncoding: "Kodierung",
    csvFilterTitle: "Werte der Filter-Spalte",
    csvFilterHint:
      "Nur Zeilen mit angehakten Werten werden in diese Liste importiert. So lässt sich eine Datei auf mehrere Listen verteilen: einmal je Liste importieren.",
    csvEmptyValue: "(leer)",
    csvAll: "Alle",
    csvNone: "Keine",
    csvPreviewTitle: "Vorschau",
    csvPreviewLoading: "Prüfe …",
    csvPickColumns: "Wähle Datum und Artikel, um die Vorschau zu sehen.",
    csvSumPurchases: (n) => `${n} Käufe werden übernommen`,
    csvSumNew: (n) => `${n} neue Artikel`,
    csvSumDup: (n) => `${n} Duplikate übersprungen`,
    csvSumSkipped: (n) => `${n} Zeilen übersprungen`,
    csvSumMerged: (n) => `${n} Zeilen am selben Tag zusammengefasst`,
    csvHintUnit: (n) => `${n}× Menge mit Einheit (g, kg, l …) als 1 gewertet`,
    csvHintQty: (n) => `${n}× Menge unlesbar, als 1 gewertet`,
    csvRange: (a, b) => `Zeitraum ${a} – ${b}`,
    csvSampleTitle: "Erste Zeilen",
    csvSkippedTitle: "Übersprungene Zeilen (Beispiele)",
    csvThRow: "Nr.",
    csvThDate: "Datum",
    csvThArticle: "Artikel",
    csvThQty: "Menge",
    csvThResult: "Ergebnis",
    csvReasons: {
      ok: "wird übernommen",
      duplicate: "Duplikat (am selben Tag schon gekauft)",
      filter: "Filter-Wert nicht angehakt",
      empty_date: "Datum fehlt",
      bad_date: "Datum nicht lesbar",
      future: "Datum liegt in der Zukunft",
      before_from: "vor dem „Ab“-Datum",
      empty_article: "Artikelname fehlt",
      no_key: "Artikelname nicht auswertbar",
      qty_nonpositive: "Menge 0 oder negativ (Storno/Rückgabe)",
      qty_too_large: "Menge über 999",
      excluded: "Artikel abgewählt",
    },
    csvArticlesTitle: "Artikel auswählen",
    csvArticlesHint:
      "Abgewählte Artikel werden nicht importiert, z. B. Pfand, Tragetasche oder Summe.",
    csvArtSearch: "Artikel suchen …",
    csvArtNew: "neu",
    csvArtKnown: "bekannt",
    csvArtAlso: (list) => `auch: ${list}`,
    csvArtIgnored: (words) => `Zusatzwort ignoriert: ${words}`,
    csvArtSuggested: "Vorschlag: abgewählt",
    csvArtMore: (n) => `… ${n} weitere – nutze die Suche`,
    csvArtTruncated: (shown, total) =>
      `Angezeigt werden die häufigsten ${shown} von ${total} Artikeln, alle weiteren werden importiert.`,
    csvAutoPushWarn: (n) =>
      `Auto-Push ist eingeschaltet: Durch diesen Import werden ${n} Artikel überfällig oder heute fällig. Der nächste automatische Lauf setzt bis zu ${n} Artikel auf die Einkaufsliste. Schalte Auto-Push vorher aus, wenn du das nicht möchtest.`,
    csvLimitExceeded: (existing, max) =>
      `Diese Liste hat schon ${existing} Käufe; mit diesem Import würde das Limit von ${max} überschritten.`,
    csvImportBtn: (n) => `${n} Käufe importieren`,
    csvImporting: "Importiere …",
    csvCancel: "Abbrechen",
    csvClose: "Schließen",
    csvResultTitle: "Import abgeschlossen",
    csvResultNone:
      "Es wurde nichts übernommen: alle Zeilen waren Duplikate oder wurden übersprungen.",
    csvResImported: "Käufe übernommen",
    csvResNew: "neue Artikel",
    csvResDup: "Duplikate übersprungen",
    csvResSkipped: "Zeilen übersprungen",
    csvResStatusTitle: "Jetzt im Radar (betroffene Artikel)",
    csvResSkippedTitle: "Übersprungen",
    csvResHintsTitle: "Hinweise",
    csvStatusLabels: {
      suggested: "als Vorschlag",
      unsure: "noch unsicher",
      skipped: "länger ausgelassen",
      ok: "im Rhythmus",
      learning: "lernt noch",
      inactive: "inaktiv (lange Pause)",
      erratic: "unregelmäßig",
      one_off: "einmalig",
      snoozed: "pausiert",
      ignored: "ignoriert",
      other: "sonstige",
    },
    csvUndo: "↩ Import rückgängig",
    csvUndoConfirm: (n) => `Alle ${n} Käufe dieses Imports entfernen?`,
    csvUndone: "Der Import wurde rückgängig gemacht.",
    csvNewArtHint:
      "Gleiche Produkte unter anderem Namen? Führe sie zusammen, damit die Prognose stimmt.",
    csvGoMerge: "Neue Artikel prüfen & zusammenführen",
    csvGoAi: "🤖 Per KI gruppieren",
    csvHistTitle: "CSV-Importe",
    csvHistLine: (date, file, n, range) =>
      `CSV-Import ${date} · ${file || "ohne Dateiname"} · ${n} Käufe${range ? ` · ${range}` : ""}`,
    csvHistUndo: "Rückgängig",
    filterCsvNew: (n) => `Neu aus CSV (${n})`,
    optGapsTitle: "Lange Pausen ignorieren",
    optGapsDesc:
      "Sehr lange Pausen zwischen Käufen (z. B. nach alten Importen, Urlaub oder Umzug) zählen beim Lernen des Rhythmus nicht mit.",
    gapIgnored: (n) => (n === 1 ? "1 lange Pause ignoriert" : `${n} lange Pausen ignoriert`),
    variantsTitle: "Schreibweisen",
    variantsAuto: "automatisch zusammengefasst",
    variantsIgnored: (words) => `ignorierte Zusatzwörter: ${words}`,
    variantsNote:
      "Diese Schreibweisen zählen zu einem Produkt, weil Zusatzwörter wie „Bio“ beim Abgleich ignoriert werden. Das ist keine Zusammenführung durch dich, daher gibt es nichts zu trennen.",
    manualCountsTo: (entered, shown) =>
      `„${entered}“ zählt zu „${shown}“ (automatisch zusammengefasst)`,
    manualCountsSame: (shown) => `Gespeichert unter „${shown}“.`,
    historyEnteredAs: (entered, shown) => `${entered} → ${shown}`,
    aiCheckedNone: (n) => `Die KI hat ${n} Produkte geprüft – keine weiteren Zusammenführungen nötig.`,
    aiAutoMergedTitle: (n) => `Bereits automatisch zusammengefasst (${n})`,
    aiAutoMergedNone: "Keine Produkte mit mehreren Schreibweisen.",
    aiRunMeta: (name, secs, rounds) =>
      rounds > 1
        ? `Antworten von ${name} in ${rounds} Runden${secs != null ? `, zusammen ${fmtSecs(secs, true)}` : ""}`
        : `Antwort von ${name}${secs != null ? ` nach ${fmtSecs(secs, true)}` : ""}`,
    aiTooFew: (n) =>
      `Nur ${n} Produkt${n === 1 ? "" : "e"} in der Liste – für einen Abgleich braucht es mindestens zwei. Die KI wurde nicht gefragt.`,
    aiErrorTitle: "KI-Durchlauf fehlgeschlagen – es wurde nichts zusammengeführt.",
    aiUnreadableTitle: "KI-Antwort nicht auswertbar – es wurde nichts zusammengeführt.",
    aiUnreadableHint:
      "Die KI hat keine Liste im erwarteten Format geliefert. Starte die Prüfung noch einmal oder wähle ein anderes Modell.",
    aiEmptyTitle: "Die KI hat eine leere Antwort geliefert – es wurde nichts zusammengeführt.",
    aiAnswerStart: "Anfang der Antwort:",
    aiGroupedSent: (sent, total, rounds) =>
      `${sent} von ${total} Produkten haben einen ähnlichen Namen wie ein anderes Produkt und wurden in ${rounds} Runde${rounds === 1 ? "" : "n"} geprüft. Die übrigen ${total - sent} gingen nicht an die KI.`,
    aiNoGroups: (total) =>
      `Keines deiner ${total} Produkte hat einen ähnlichen Namen wie ein anderes – die KI wurde nicht gefragt.`,
    aiRoundsUnreadable: (n, total) =>
      `In ${n} von ${total} Runden war die KI-Antwort nicht auswertbar – deren Produkte wurden nicht geprüft.`,
    aiStoppedTitle: "KI-Prüfung abgebrochen – es wurde nichts zusammengeführt.",
    aiRoundsKept: (done, total, found) =>
      `${done} von ${total} Runden waren vorher fertig.${found ? " Ihre Vorschläge stehen unten." : " Sie haben nichts zum Zusammenführen gefunden."}`,
    aiAllDiscarded: (n) =>
      n === 1
        ? "Die KI hat 1 Vorschlag gemacht, der aber nicht zu deiner Liste passt – es wurde nichts zusammengeführt."
        : `Die KI hat ${n} Vorschläge gemacht, die aber nicht zu deiner Liste passen – es wurde nichts zusammengeführt.`,
    aiDiscardedTitle: (n) => `${n} KI-Vorschl${n === 1 ? "ag" : "äge"} verworfen`,
    aiDiscardUnknown: (src, dst) => `„${src}“ → „${dst}“: Produkt nicht in der Liste`,
    aiDiscardSame: (src, dst) => `„${src}“ → „${dst}“: ist bereits dasselbe Produkt`,
    aiDiscardInvalid: "Eintrag ohne Quell- oder Zielprodukt",
    aiDiscardGroup: (src, dst) => `„${src}“ → „${dst}“: Namen zu verschieden, nicht miteinander verglichen`,
    aiDiscardVariety: (src, dst) => `„${src}“ → „${dst}“: verschiedene Sorte (z. B. vegan, Fettstufe, Geschmack)`,
    aiPreparing: "KI-Prüfung wird vorbereitet – läuft seit ",
    aiRunning: (n) => `KI prüft ${n} Produkte – läuft seit `,
    aiRunningGrouped: (n, round, rounds) =>
      `KI prüft ${n} Produkte mit ähnlichem Namen${rounds > 1 ? ` – Runde ${round} von ${rounds}` : ""}, läuft seit `,
    aiRunningHint:
      "Mit einem kleinen lokalen Modell dauert das einige Minuten. Du kannst die Seite verlassen – das Ergebnis erscheint hier, sobald es fertig ist.",
    aiTimeout: (min) => `Die KI hat nicht innerhalb von ${min} Minute${min === 1 ? "" : "n"} geantwortet.`,
    aiFinishedAt: (when) => `Ergebnis von ${when}`,
    aiFailedAt: (when) => `Abgebrochen um ${when}`,
    connected: "Verbunden",
    unavailable: "Liste nicht erreichbar",
    openCount: (n) => `${n} offen`,
    kpiOverdue: "Überfällig",
    kpiDueSoon: "Bald fällig",
    kpiOk: "Im Rhythmus",
    kpiLearning: "Lernphase",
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
    addToListShort: "Auf die Liste setzen",
    onList: "✓ Auf Liste",
    snoozeOpen: "Pausieren",
    snoozeFor: "Pausieren für",
    snoozeDays: (d) => `${d} Tage`,
    snooze3: "⏳ +3d",
    snooze7: "⏳ +7d",
    unsnooze: "Pause aufheben",
    dueToday: "Heute fällig",
    overdueBy: (d) => (d === 1 ? "1 Tag überfällig" : `${d} Tage überfällig`),
    dueIn: (d) => (d === 1 ? "In 1 Tag fällig" : `In ${d} Tagen fällig`),
    firstTrend: "Erste Tendenz (2 Käufe)",
    learningBadge: "Lernphase (1/2)",
    snoozedUntil: (dt) => `Pausiert bis ${dt}`,
    statusBadges: {
      erratic: "Unregelmäßig",
      inactive: "Inaktiv",
      one_off: "Einmalkauf",
      ignored: "Ignoriert",
    },
    confLevels: { high: "Hoch", medium: "Mittel", low: "Gering" },
    subLast: (d) =>
      d === 0 ? "Heute gekauft" : d === 1 ? "Gestern gekauft" : `Zuletzt vor ${d} Tagen`,
    subCycle: (d) => (d === 1 ? "jeden Tag" : `alle ${d} Tage`),
    subDays: (n) => `${n} Kauftage`,
    subRecent: (n) => `${n}× in 4 Monaten`,
    subSingle: (d) =>
      `${d === 0 ? "Heute" : d === 1 ? "Gestern" : `Vor ${d} Tagen`} zum ersten Mal gekauft – ab dem 2. Kauf startet die Prognose`,
    unsureTitle: (n) => `Noch unsicher (${n})`,
    unsureNote: "Erst zweimal gekauft. Ab dem dritten Kauf zählt ein Produkt zu den Vorschlägen.",
    skippedTitle: (n) => `Länger ausgelassen (${n})`,
    skippedNote:
      "Eigentlich fällig, aber bei mindestens vier Einkäufen nicht mitgenommen. Nach dem nächsten Kauf sind sie wieder dabei.",
    whyUnsure: "Noch kein Vorschlag: erst zweimal gekauft.",
    whySkipped: (n) =>
      `Kein Vorschlag mehr: seit der Fälligkeit bei ${n} Einkäufen nicht mitgenommen.`,
    nameBanner: (n) =>
      n === 1
        ? "1 Name auf deiner Liste ähnelt einem bekannten Produkt."
        : `${n} Namen auf deiner Liste ähneln bekannten Produkten.`,
    nameBannerBtn: "Zuordnen",
    nameTitle: "Namen auf deiner Liste zuordnen",
    nameNew: (name) => `Neu auf deiner Liste: ${name}`,
    nameIntro:
      "Auf dem Kassenbon heißt vieles anders als auf deiner Liste. Tippe an, was dasselbe ist: Dann zählen die Käufe zusammen, und das Produkt heißt wie auf deiner Liste.",
    nameAsk: "Ist das dasselbe wie:",
    nameAskMany: "Ist das eins davon?",
    nameAskNone: "Nichts Ähnliches gefunden.",
    nameOnList: "steht auf der Liste",
    nameTimes: (n) => `${n}× abgehakt`,
    nameTwice: (name) => `„${name}“ heißen zwei Produkte. Ist das dasselbe?`,
    nameOther: "Anderes Produkt …",
    nameOwn: "Eigenes Produkt",
    nameSame: "Ja, zusammenführen",
    nameSeparate: "Nein, getrennt lassen",
    nameNoHits: "Kein Produkt gefunden.",
    nameLinked: "✓ Zählt jetzt zusammen.",
    nameLinkedAs: (name, days) => `✓ Zählt jetzt zusammen: „${name}“, ${days} Kauftage.`,
    nameAlso: "Gehört noch etwas dazu? Einfach auch antippen.",
    nameIsOwn: "✓ Bleibt ein eigenes Produkt.",
    nameIsSeparate: "✓ Bleibt getrennt.",
    nameUndo: "Rückgängig",
    nameMore: (n) => `Weitere ${n} anzeigen`,
    nameNoneTitle: (n) => `Ohne ähnliches Produkt (${n})`,
    nameNoneNote:
      "Hier ist nichts zu tun. Weißt du es besser, kannst du ein Produkt aussuchen.",
    nameClose: "Schließen",
    nameLater: "Später",
    emptySuggestions:
      "Aktuell keine offenen Kaufvorschläge. Hake beim Einkaufen einfach Artikel auf deiner Home-Assistant-Einkaufsliste ab!",
    emptyUnsureOnly: "Noch keine sicheren Vorschläge. Darunter steht, was sich schon andeutet.",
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
      "Setzt einmal täglich fällige Produkte aus den Vorschlägen auf deine Einkaufsliste. Löschst du eines dort, kommt es frühestens nach einem halben Kaufabstand wieder.",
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
    aiMergeTogether: "Diese beiden Produkte zu einem zusammenführen:",
    aiMergeResultLabel: "→ Ergebnis – Name des zusammengeführten Produkts:",
    aiMergeResultHint: "Vorgeschlagen von der KI – du kannst ihn beliebig ändern.",
    aiDismissBtn: "Ausblenden",
    aiHidden: (n) =>
      n === 1 ? "1 früher ausgeblendeter Vorschlag." : `${n} früher ausgeblendete Vorschläge.`,
    aiShowHidden: "Wieder anzeigen",
    toastAiMerged: "Artikel per KI-Vorschlag zusammengeführt.",
    modalClose: "Schließen",
    statCycle: "Effektiver Zyklus",
    statSpread: "Streuung (p25–p75)",
    statPurchases: "Kauftage",
    statLast: "Letzter Kauf",
    statRecent: "Gekauft in 4 Monaten",
    statConfidence: "Konfidenz",
    historyDates: "Gelernte Kauftage",
    adminTitle: "Produkt-Verwaltung (Admin)",
    renameLabel: "Anzeigename",
    saveBtn: "Speichern",
    renamed: {
      linked: (name) => `✓ Gespeichert. „${name}“ auf deiner Liste ist jetzt dieses Produkt.`,
      joined: (name) =>
        `✓ Gespeichert. Was du bisher als „${name}“ abgehakt hast, zählt jetzt hier mit.`,
      same: () => "✓ Gespeichert.",
      none: () => "✓ Gespeichert. Das Produkt heißt wieder wie beim Kauf.",
      taken: (name, days) =>
        `✓ Gespeichert. Es gibt aber schon ein Produkt „${name}“ (${days} Kauftag${days === 1 ? "" : "e"}). Ist das dasselbe?`,
    },
    ignoreBtn: "Produkt ignorieren",
    unignoreBtn: "Ignorieren aufheben",
    mergeTitle: "Mit anderem Produkt zusammenführen",
    mergeBtn: "Zusammenführen",
    mergedAliasesTitle: "Zusammengeführte Namen",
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
    demoCardTitle: "Demo preview",
    demoCardDesc: "Shows the panel with sample data without touching your real data.",
    demoBtnExit: "✕ Exit demo",
    demoBtnReset: "↺ Reset",
    demoCtaEmpty: "✨ Preview with sample data",
    demoBannerText:
      "Demo preview active: This shows how Shopping Radar looks after a few weeks of everyday shopping. Feel free to test any button—your real data and shopping list remain untouched.",
    demoImportBlocked:
      "Please exit demo preview first before importing a real JSON backup.",
    csvBtn: "⬆️ Import CSV",
    csvCardTitle: "CSV import (old shopping lists)",
    csvCardDesc:
      "Upload any CSV file, e.g. old shopping lists or receipt exports. You pick the date, the article and optionally the quantity. Purchases are added to this list – nothing is replaced – and feed the forecast. The file stays in your browser; only the chosen columns are sent.",
    demoCsvBlocked: "Please exit demo preview first before importing a CSV file.",
    csvTitle: "Import CSV",
    csvTarget: "Target list",
    csvTargetNoteMulti:
      "The import only goes into this list. For another list, close this dialog and switch the list at the top.",
    csvTargetNote:
      "Purchases are added to this list; existing purchases stay untouched.",
    csvFileInfo: (name, rows, enc, delim) =>
      `${name} · ${rows} data rows · ${enc} · delimiter ${delim}`,
    csvPreambleDropped: (n) => `${n} preamble line(s) before the table ignored.`,
    csvXlsx:
      "This is a spreadsheet file. Please save it as “CSV (delimited)” in Excel or Numbers and choose that file.",
    csvEmptyFile: "No data found in the file.",
    csvOneColumn: "Only one column was detected. Check the delimiter under “Advanced”.",
    csvTooManyRows: (n, max) =>
      `The file has ${n} rows, at most ${max} are allowed. Please split it.`,
    csvTooBig:
      "The selected data is too large to transfer. Please split the file into several smaller files.",
    csvReadError: "The file could not be read.",
    csvHasHeader: "First row contains column names",
    csvColDate: "Date",
    csvColArticle: "Article",
    csvColQty: "Quantity (optional)",
    csvColFilter: "Filter column (optional)",
    csvChoose: "– please choose –",
    csvNoQty: "– none – (always 1)",
    csvNoFilter: "– none –",
    csvColLabel: "Column",
    csvSameColumn: "Date and article must not be the same column.",
    csvDateFormat: "Date format",
    csvDateAuto: (label) =>
      label ? `Automatic (detected: ${label})` : "Automatic (not detected)",
    csvDateFormats: {
      iso: "YYYY-MM-DD",
      ymd_slash: "YYYY/MM/DD",
      dmy_dot: "DD.MM.YYYY",
      dmy_slash: "DD/MM/YYYY",
      dmy_dash: "DD-MM-YYYY",
      mdy_slash: "MM/DD/YYYY",
      excel: "Excel serial number",
    },
    csvDateAmbiguous:
      "The date format is ambiguous: every value fits day/month and month/day. Day first is assumed – please check.",
    csvDateFrom: "Only purchases from date (optional)",
    csvAdvanced: "Advanced",
    csvDelimiter: "Delimiter",
    csvAuto: "Automatic",
    csvDelimNames: { ";": "Semicolon ( ; )", ",": "Comma ( , )", "\t": "Tab", "|": "Pipe ( | )" },
    csvEncoding: "Encoding",
    csvFilterTitle: "Values of the filter column",
    csvFilterHint:
      "Only rows with ticked values are imported into this list. To split one file across several lists, import it once per list.",
    csvEmptyValue: "(empty)",
    csvAll: "All",
    csvNone: "None",
    csvPreviewTitle: "Preview",
    csvPreviewLoading: "Checking …",
    csvPickColumns: "Choose date and article to see the preview.",
    csvSumPurchases: (n) => `${n} purchases will be imported`,
    csvSumNew: (n) => `${n} new articles`,
    csvSumDup: (n) => `${n} duplicates skipped`,
    csvSumSkipped: (n) => `${n} rows skipped`,
    csvSumMerged: (n) => `${n} rows on the same day combined`,
    csvHintUnit: (n) => `${n}× quantity with a unit (g, kg, l …) counted as 1`,
    csvHintQty: (n) => `${n}× quantity unreadable, counted as 1`,
    csvRange: (a, b) => `Period ${a} – ${b}`,
    csvSampleTitle: "First rows",
    csvSkippedTitle: "Skipped rows (examples)",
    csvThRow: "No.",
    csvThDate: "Date",
    csvThArticle: "Article",
    csvThQty: "Qty",
    csvThResult: "Result",
    csvReasons: {
      ok: "will be imported",
      duplicate: "duplicate (already bought that day)",
      filter: "filter value not ticked",
      empty_date: "date missing",
      bad_date: "date not readable",
      future: "date is in the future",
      before_from: "before the “from” date",
      empty_article: "article name missing",
      no_key: "article name not usable",
      qty_nonpositive: "quantity 0 or negative (return/void)",
      qty_too_large: "quantity above 999",
      excluded: "article deselected",
    },
    csvArticlesTitle: "Choose articles",
    csvArticlesHint:
      "Deselected articles are not imported, e.g. deposit, carrier bag or total.",
    csvArtSearch: "Search articles …",
    csvArtNew: "new",
    csvArtKnown: "known",
    csvArtAlso: (list) => `also: ${list}`,
    csvArtIgnored: (words) => `extra word ignored: ${words}`,
    csvArtSuggested: "suggested: deselected",
    csvArtMore: (n) => `… ${n} more – use the search`,
    csvArtTruncated: (shown, total) =>
      `Showing the ${shown} most frequent of ${total} articles; all others are imported.`,
    csvAutoPushWarn: (n) =>
      `Auto-push is on: this import makes ${n} articles overdue or due today. The next automatic run will put up to ${n} articles on the shopping list. Turn auto-push off first if you do not want that.`,
    csvLimitExceeded: (existing, max) =>
      `This list already holds ${existing} purchases; this import would exceed the limit of ${max}.`,
    csvImportBtn: (n) => `Import ${n} purchases`,
    csvImporting: "Importing …",
    csvCancel: "Cancel",
    csvClose: "Close",
    csvResultTitle: "Import finished",
    csvResultNone: "Nothing was imported: all rows were duplicates or were skipped.",
    csvResImported: "purchases imported",
    csvResNew: "new articles",
    csvResDup: "duplicates skipped",
    csvResSkipped: "rows skipped",
    csvResStatusTitle: "Now in the radar (affected articles)",
    csvResSkippedTitle: "Skipped",
    csvResHintsTitle: "Notes",
    csvStatusLabels: {
      suggested: "suggested",
      unsure: "still unsure",
      skipped: "left out lately",
      ok: "on rhythm",
      learning: "still learning",
      inactive: "inactive (long pause)",
      erratic: "irregular",
      one_off: "one-off",
      snoozed: "snoozed",
      ignored: "ignored",
      other: "other",
    },
    csvUndo: "↩ Undo import",
    csvUndoConfirm: (n) => `Remove all ${n} purchases of this import?`,
    csvUndone: "The import was undone.",
    csvNewArtHint:
      "Same products under other names? Merge them so the forecast is right.",
    csvGoMerge: "Review & merge new articles",
    csvGoAi: "🤖 Group with AI",
    csvHistTitle: "CSV imports",
    csvHistLine: (date, file, n, range) =>
      `CSV import ${date} · ${file || "no file name"} · ${n} purchases${range ? ` · ${range}` : ""}`,
    csvHistUndo: "Undo",
    filterCsvNew: (n) => `New from CSV (${n})`,
    optGapsTitle: "Ignore long pauses",
    optGapsDesc:
      "Very long pauses between purchases (e.g. after old imports, holidays or a move) do not count when learning the rhythm.",
    gapIgnored: (n) => (n === 1 ? "1 long pause ignored" : `${n} long pauses ignored`),
    variantsTitle: "Spellings",
    variantsAuto: "combined automatically",
    variantsIgnored: (words) => `ignored extra words: ${words}`,
    variantsNote:
      "These spellings count as one product because extra words like “organic” are ignored when matching. This is not a merge you made, so there is nothing to separate.",
    manualCountsTo: (entered, shown) =>
      `“${entered}” counts towards “${shown}” (combined automatically)`,
    manualCountsSame: (shown) => `Saved under “${shown}”.`,
    historyEnteredAs: (entered, shown) => `${entered} → ${shown}`,
    aiCheckedNone: (n) => `The AI checked ${n} products – no further merges needed.`,
    aiAutoMergedTitle: (n) => `Already combined automatically (${n})`,
    aiAutoMergedNone: "No products with several spellings.",
    aiRunMeta: (name, secs, rounds) =>
      rounds > 1
        ? `Answers from ${name} in ${rounds} rounds${secs != null ? `, ${fmtSecs(secs, false)} in total` : ""}`
        : `Answer from ${name}${secs != null ? ` after ${fmtSecs(secs, false)}` : ""}`,
    aiTooFew: (n) =>
      `Only ${n} product${n === 1 ? "" : "s"} in the list – a scan needs at least two. The AI was not asked.`,
    aiErrorTitle: "AI scan failed – nothing was merged.",
    aiUnreadableTitle: "AI answer could not be read – nothing was merged.",
    aiUnreadableHint:
      "The AI did not reply with a list in the expected format. Run the scan again or pick another model.",
    aiEmptyTitle: "The AI returned an empty answer – nothing was merged.",
    aiAnswerStart: "Start of the answer:",
    aiGroupedSent: (sent, total, rounds) =>
      `${sent} of ${total} products have a name similar to another product and were checked in ${rounds} round${rounds === 1 ? "" : "s"}. The other ${total - sent} were not sent to the AI.`,
    aiNoGroups: (total) =>
      `None of your ${total} products has a name similar to another one – the AI was not asked.`,
    aiRoundsUnreadable: (n, total) =>
      `In ${n} of ${total} rounds the AI answer could not be read – those products were not checked.`,
    aiStoppedTitle: "AI scan stopped – nothing was merged.",
    aiRoundsKept: (done, total, found) =>
      `${done} of ${total} rounds had finished before.${found ? " Their suggestions are listed below." : " They found nothing to merge."}`,
    aiAllDiscarded: (n) =>
      n === 1
        ? "The AI made 1 suggestion, but it does not match your list – nothing was merged."
        : `The AI made ${n} suggestions, but none match your list – nothing was merged.`,
    aiDiscardedTitle: (n) => `${n} AI suggestion${n === 1 ? "" : "s"} discarded`,
    aiDiscardUnknown: (src, dst) => `“${src}” → “${dst}”: product not in the list`,
    aiDiscardSame: (src, dst) => `“${src}” → “${dst}”: already the same product`,
    aiDiscardInvalid: "Entry without a source or target product",
    aiDiscardGroup: (src, dst) => `“${src}” → “${dst}”: names too different, not compared with each other`,
    aiDiscardVariety: (src, dst) => `“${src}” → “${dst}”: different variety (e.g. vegan, fat level, flavour)`,
    aiPreparing: "Preparing the AI scan – running for ",
    aiRunning: (n) => `AI is checking ${n} products – running for `,
    aiRunningGrouped: (n, round, rounds) =>
      `AI is checking ${n} products with similar names${rounds > 1 ? ` – round ${round} of ${rounds}` : ""}, running for `,
    aiRunningHint:
      "With a small local model this takes a few minutes. You can leave this page – the result shows up here once it is done.",
    aiTimeout: (min) => `The AI did not answer within ${min} minute${min === 1 ? "" : "s"}.`,
    aiFinishedAt: (when) => `Result from ${when}`,
    aiFailedAt: (when) => `Failed at ${when}`,
    connected: "Connected",
    unavailable: "List unavailable",
    openCount: (n) => `${n} open`,
    kpiOverdue: "Overdue",
    kpiDueSoon: "Due soon",
    kpiOk: "On track",
    kpiLearning: "Learning",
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
    addToListShort: "Add to list",
    onList: "✓ On list",
    snoozeOpen: "Snooze",
    snoozeFor: "Snooze for",
    snoozeDays: (d) => `${d} days`,
    snooze3: "⏳ +3d",
    snooze7: "⏳ +7d",
    unsnooze: "Clear snooze",
    dueToday: "Due today",
    overdueBy: (d) => (d === 1 ? "1 day overdue" : `${d} days overdue`),
    dueIn: (d) => (d === 1 ? "Due in 1 day" : `Due in ${d} days`),
    firstTrend: "Early trend (2 buys)",
    learningBadge: "Learning (1/2)",
    snoozedUntil: (dt) => `Snoozed until ${dt}`,
    statusBadges: {
      erratic: "Irregular",
      inactive: "Inactive",
      one_off: "One-off",
      ignored: "Ignored",
    },
    confLevels: { high: "High", medium: "Medium", low: "Low" },
    subLast: (d) =>
      d === 0 ? "Bought today" : d === 1 ? "Bought yesterday" : `Last bought ${d} days ago`,
    subCycle: (d) => (d === 1 ? "every day" : `every ${d} days`),
    subDays: (n) => `${n} purchase days`,
    subRecent: (n) => `${n}× in 4 months`,
    subSingle: (d) =>
      `First bought ${d === 0 ? "today" : d === 1 ? "yesterday" : `${d} days ago`} – the forecast starts after the 2nd purchase`,
    unsureTitle: (n) => `Still unsure (${n})`,
    unsureNote: "Only bought twice so far. From the third purchase on, a product can be suggested.",
    skippedTitle: (n) => `Left out lately (${n})`,
    skippedNote:
      "Due, but not bought on at least four shopping trips. They return after the next purchase.",
    whyUnsure: "Not suggested yet: only bought twice so far.",
    whySkipped: (n) => `No longer suggested: not bought on ${n} shopping trips since it was due.`,
    nameBanner: (n) =>
      n === 1
        ? "1 name on your list looks like a product you already have."
        : `${n} names on your list look like products you already have.`,
    nameBannerBtn: "Assign",
    nameTitle: "Assign names on your list",
    nameNew: (name) => `New on your list: ${name}`,
    nameIntro:
      "Receipts often use other names than your list. Tap what is the same: the purchases then count together, and the product is called like on your list.",
    nameAsk: "Is this the same as:",
    nameAskMany: "Is it one of these?",
    nameAskNone: "Nothing similar found.",
    nameOnList: "on the list",
    nameTimes: (n) => `checked off ${n}×`,
    nameTwice: (name) => `Two products are called “${name}”. Are they the same?`,
    nameOther: "Another product …",
    nameOwn: "A product of its own",
    nameSame: "Yes, merge",
    nameSeparate: "No, keep separate",
    nameNoHits: "No product found.",
    nameLinked: "✓ Counts together now.",
    nameLinkedAs: (name, days) => `✓ Counts together now: “${name}”, ${days} purchase days.`,
    nameAlso: "Does anything else belong to it? Just tap that too.",
    nameIsOwn: "✓ Stays a product of its own.",
    nameIsSeparate: "✓ Stays separate.",
    nameUndo: "Undo",
    nameMore: (n) => `Show ${n} more`,
    nameNoneTitle: (n) => `Without a similar product (${n})`,
    nameNoneNote: "Nothing to do here. If you know better, you can pick a product.",
    nameClose: "Close",
    nameLater: "Later",
    emptySuggestions:
      "No due suggestions right now. Simply check off items on your Home Assistant shopping list as you shop!",
    emptyUnsureOnly: "No reliable suggestions yet. See below for what is starting to show.",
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
      "Once a day, puts due products from the suggestions on your shopping list. If you remove one there, it returns after half a purchase cycle at the earliest.",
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
    aiMergeTogether: "Merge these two products into one:",
    aiMergeResultLabel: "→ Result – name of the merged product:",
    aiMergeResultHint: "Suggested by the AI – feel free to change it.",
    aiDismissBtn: "Dismiss",
    aiHidden: (n) =>
      n === 1 ? "1 suggestion dismissed earlier." : `${n} suggestions dismissed earlier.`,
    aiShowHidden: "Show again",
    toastAiMerged: "Merged items using AI suggestion.",
    modalClose: "Close",
    statCycle: "Effective cycle",
    statSpread: "Spread (p25–p75)",
    statPurchases: "Purchase days",
    statLast: "Last purchase",
    statRecent: "Bought in 4 months",
    statConfidence: "Confidence",
    historyDates: "Recorded purchase dates",
    adminTitle: "Product Management (Admin)",
    renameLabel: "Display name",
    saveBtn: "Save",
    renamed: {
      linked: (name) => `✓ Saved. “${name}” on your list now means this product.`,
      joined: (name) => `✓ Saved. What you checked off as “${name}” so far now counts here.`,
      same: () => "✓ Saved.",
      none: () => "✓ Saved. The product is called like on the purchase again.",
      taken: (name, days) =>
        `✓ Saved. But there already is a product “${name}” (${days} purchase day${days === 1 ? "" : "s"}). Is it the same?`,
    },
    ignoreBtn: "Ignore product",
    unignoreBtn: "Unignore product",
    mergeTitle: "Merge into another product",
    mergeBtn: "Merge",
    mergedAliasesTitle: "Merged names",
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
/** "1:05" since a start time (ms). */
function fmtElapsed(startMs) {
  if (!Number.isFinite(startMs)) return "…";
  const secs = Math.max(0, Math.floor((Date.now() - startMs) / 1000));
  return `${Math.floor(secs / 60)}:${String(secs % 60).padStart(2, "0")}`;
}

/** Duration of an AI scan: "56,6 s" or "3:12 min". */
function fmtSecs(secs, isDe) {
  const n = Number(secs);
  if (!Number.isFinite(n)) return "";
  if (n < 60) return `${isDe ? String(n).replace(".", ",") : n} s`;
  const whole = Math.round(n);
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")} min`;
}

/** Time of day for today, otherwise day + time. */
function fmtWhen(iso, isDe) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const locale = isDe ? "de-DE" : "en-GB";
  const sameDay = d.toDateString() === new Date().toDateString();
  const time = d.toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" });
  if (sameDay) return isDe ? `${time} Uhr` : time;
  return `${d.toLocaleDateString(locale, { day: "2-digit", month: "2-digit" })}, ${time}`;
}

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

/** A merged name as it was written: when bought, or when the product was called like it. */
function mergedName(fc, key) {
  const names = fc.merged_names?.[key] || [];
  if (names.length) return names.join(" / ");
  return fc.display_name.toLowerCase() === key ? fc.display_name : key;
}

/** Search by the shown name and by what the product was called when it was bought. */
function matchesSearch(fc, term) {
  return (
    !term || [fc.display_name, ...(fc.raw_variants || [])].some((n) => n.toLowerCase().includes(term))
  );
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
  skippedTrips = 0,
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
    effective_purchase_days: buyCount,
    recent_purchases: offsets.filter((off) => off >= -120).length,
    skipped_trips: skippedTrips,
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
      name_question: {
        kind: "list",
        key: "butter",
        name: "Butter",
        original: null,
        on_list: true,
        times: 0,
        candidates: ["markenbutter", "landbutter"],
      },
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
          key: "markenbutter",
          name: isDe ? "Hofgut Markenbutter 250g" : "Farmhouse Salted Butter 250g",
          status: "ok",
          cycle: 14,
          daysAgo: 5,
          buyCount: 9,
          confidence: "high",
          p25: 12,
          p75: 16,
        }),
        buildDemoItem({
          key: "landbutter",
          name: isDe ? "Landbutter mild" : "Country Butter mild",
          status: "inactive",
          cycle: 14,
          daysAgo: 75,
          buyCount: 3,
          confidence: "low",
          p25: 12,
          p75: 16,
        }),
        buildDemoItem({
          key: "apfelsaft",
          name: isDe ? "Apfelsaft naturtrüb" : "Cloudy Apple Juice",
          status: "overdue",
          cycle: 12,
          daysAgo: 31,
          buyCount: 6,
          confidence: "medium",
          p25: 10,
          p75: 14,
          skippedTrips: 5,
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
      ignore_long_gaps: true,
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

/** The same rules as in forecast.py, for the sample data. */
function applyDemoGroups(forecasts) {
  for (const f of forecasts) {
    const due = f.status === "overdue" || f.status === "due_soon";
    const soon = f.status === "ok" && f.days_until_due <= 7 && f.cycle_progress_pct >= 50;
    f.group = f.status;
    if (due && f.purchase_days < 3) f.group = "unsure";
    else if (due && f.skipped_trips >= 4) f.group = "skipped";
    else if (due || soon) f.group = "suggested";
  }
  forecasts
    .filter((f) => f.group === "suggested")
    .sort((a, b) => b.recent_purchases - a.recent_purchases || b.purchase_days - a.purchase_days)
    .forEach((f, rank) => {
      f.suggestion_rank = rank;
    });
}

function demoNameQuestions(lst) {
  const q = lst.name_question;
  if (!q || lst.answered === q.key) return [];
  const candidates = q.candidates
    .map((key) => lst.forecasts.find((f) => f.item_key === key))
    .filter(Boolean)
    .map((f) => ({
      item_key: f.item_key,
      name: f.display_name,
      original: null,
      purchase_days: f.purchase_days,
    }));
  return [{ ...q, candidates }];
}

function materializeDemoState(universe, isAdmin = true) {
  const suggested = (lst, status) =>
    lst.forecasts.filter(
      (f) => f.group === "suggested" && !f.on_open_list && (!status || f.status === status)
    ).length;
  const entries = Object.entries(universe.lists).map(([entryId, lst]) => {
    applyDemoGroups(lst.forecasts);
    const overdue = suggested(lst, "overdue");
    const dueSoon = suggested(lst, "due_soon");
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
      suggested: suggested(cur),
      overdue: suggested(cur, "overdue"),
      due_soon: suggested(cur, "due_soon"),
      ok: fcs.filter((f) => f.status === "ok").length,
      learning: fcs.filter((f) => f.status === "learning").length,
      tracked: fcs.filter((f) => !["ignored", "one_off"].includes(f.status)).length,
    },
    forecasts: fcs,
    purchases: cur.purchases,
    name_questions: isAdmin ? demoNameQuestions(cur) : [],
    aliases: {},
    events: [],
  };
}

/* ------------------------------------------------------------------------------------------
 * CSV import helpers (pure functions, no DOM). The file never leaves the browser: it is decoded,
 * tokenized and reduced to the chosen columns here; only those are sent to Home Assistant.
 * ---------------------------------------------------------------------------------------- */
const CSV_MAX_ROWS = 50000;
const CSV_MAX_PAYLOAD_BYTES = 3500000; // Home Assistant's WebSocket accepts 4 MiB per message
const CSV_DELIMS = [";", ",", "\t", "|"];
const CSV_DATE_FORMATS = ["iso", "ymd_slash", "dmy_dot", "dmy_slash", "dmy_dash", "mdy_slash", "excel"];

function csvIsSpreadsheet(name, bytes) {
  const n = String(name || "").toLowerCase();
  if (/\.(xlsx|xlsm|xlsb|xls|numbers|ods)$/.test(n)) return true;
  if (bytes.length >= 4 && bytes[0] === 0x50 && bytes[1] === 0x4b && bytes[2] === 0x03 && bytes[3] === 0x04) {
    return true; // ZIP container (xlsx, numbers, ods)
  }
  if (bytes.length >= 4 && bytes[0] === 0xd0 && bytes[1] === 0xcf && bytes[2] === 0x11 && bytes[3] === 0xe0) {
    return true; // legacy OLE2 (xls)
  }
  return false;
}

/** Decode bytes: UTF-8 (BOM removed) first, Excel "ANSI" (windows-1252) as fallback. */
function csvDecode(buffer, forced) {
  const bytes = new Uint8Array(buffer);
  let encoding = "utf-8";
  let start = 0;
  if (bytes.length >= 3 && bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf) {
    start = 3;
  } else if (bytes.length >= 2 && bytes[0] === 0xff && bytes[1] === 0xfe) {
    return { text: new TextDecoder("utf-16le").decode(bytes.subarray(2)), encoding: "utf-16le" };
  } else if (bytes.length >= 2 && bytes[0] === 0xfe && bytes[1] === 0xff) {
    return { text: new TextDecoder("utf-16be").decode(bytes.subarray(2)), encoding: "utf-16be" };
  }
  const body = bytes.subarray(start);
  let text;
  if (forced && forced !== "auto") {
    encoding = forced;
    text = new TextDecoder(forced).decode(body);
  } else {
    try {
      text = new TextDecoder("utf-8", { fatal: true }).decode(body);
    } catch (_err) {
      encoding = "windows-1252";
      text = new TextDecoder("windows-1252").decode(body);
    }
  }
  if (text.charCodeAt(0) === 0xfeff) text = text.slice(1);
  return { text, encoding };
}

/** RFC 4180 tokenizer: quotes, "" escapes, delimiters and line breaks inside quoted fields. */
function csvParse(text, delim, maxRecords = Infinity) {
  const rows = [];
  let row = [];
  let field = "";
  let inQuotes = false;
  const n = text.length;
  let i = 0;
  while (i < n) {
    const c = text[i];
    if (inQuotes) {
      if (c === '"') {
        if (text[i + 1] === '"') {
          field += '"';
          i += 2;
          continue;
        }
        inQuotes = false;
        i += 1;
        continue;
      }
      field += c;
      i += 1;
      continue;
    }
    if (c === '"' && field === "") {
      inQuotes = true;
      i += 1;
      continue;
    }
    if (c === delim) {
      row.push(field);
      field = "";
      i += 1;
      continue;
    }
    if (c === "\r" || c === "\n") {
      if (c === "\r" && text[i + 1] === "\n") i += 1;
      i += 1;
      row.push(field);
      field = "";
      rows.push(row);
      row = [];
      if (rows.length >= maxRecords) return rows;
      continue;
    }
    field += c;
    i += 1;
  }
  if (field !== "" || row.length) {
    row.push(field);
    rows.push(row);
  }
  return rows;
}

function csvIsBlankRow(row) {
  return row.every((c) => String(c).trim() === "");
}

/** Most consistent delimiter across the first records (outside of quotes). */
function csvDetectDelimiter(text) {
  const sample = text.length > 200000 ? text.slice(0, 200000) : text;
  let best = ";";
  let bestScore = [-1, -1];
  for (const d of CSV_DELIMS) {
    let recs = csvParse(sample, d, 60);
    if (text.length > 200000) recs = recs.slice(0, -1);
    recs = recs.filter((r) => !csvIsBlankRow(r)).slice(0, 50);
    const counts = new Map();
    for (const r of recs) counts.set(r.length, (counts.get(r.length) || 0) + 1);
    let modal = 0;
    let modalRows = 0;
    for (const [len, cnt] of counts) {
      if (cnt > modalRows || (cnt === modalRows && len > modal)) {
        modal = len;
        modalRows = cnt;
      }
    }
    const score = modal >= 2 ? [modalRows, modal] : [0, 0];
    if (score[0] > bestScore[0] || (score[0] === bestScore[0] && score[1] > bestScore[1])) {
      best = d;
      bestScore = score;
    }
  }
  return best;
}

/** Drop blank rows and any preamble before the first row with the most common field count. */
function csvPrepareTable(rawRows) {
  const rows = rawRows.filter((r) => !csvIsBlankRow(r));
  const counts = new Map();
  for (const r of rows) counts.set(r.length, (counts.get(r.length) || 0) + 1);
  let width = 0;
  let best = 0;
  for (const [len, cnt] of counts) {
    if (cnt > best || (cnt === best && len > width)) {
      width = len;
      best = cnt;
    }
  }
  const start = rows.findIndex((r) => r.length === width);
  if (start < 0) return { rows: [], width: 0, dropped: 0 };
  return { rows: rows.slice(start), width, dropped: start };
}

const CSV_RE_DATEISH = /^\s*(\d{1,4}[./-]\d{1,2}[./-]\d{1,4}|\d{4}\d{2}\d{2})(?:\D|$)/;

/** Heuristic: a first row that contains date- or number-like cells is data, not a header. */
function csvGuessHasHeader(row) {
  if (!row || !row.length) return true;
  return !row.some((c) => {
    const v = String(c).trim();
    return CSV_RE_DATEISH.test(v) || /^-?\d+([.,]\d+)?$/.test(v);
  });
}

function csvColumns(table, hasHeader, colLabel) {
  const first = table.rows[0] || [];
  const sampleRow = table.rows[hasHeader ? 1 : 0] || [];
  const seen = new Map();
  const cols = [];
  for (let c = 0; c < table.width; c += 1) {
    let name = hasHeader ? String(first[c] ?? "").trim() : "";
    if (!name) name = `${colLabel} ${c + 1}`;
    const n = (seen.get(name) || 0) + 1;
    seen.set(name, n);
    if (n > 1) name = `${name} (${n})`;
    cols.push({ index: c, name, sample: String(sampleRow[c] ?? "").trim().slice(0, 40) });
  }
  return cols;
}

function csvDataRows(table, hasHeader) {
  return hasHeader ? table.rows.slice(1) : table.rows;
}

const CSV_NAME_HINTS = {
  date: [
    "datum", "date", "kaufdatum", "buchungstag", "buchungsdatum", "belegdatum", "einkaufsdatum",
    "bondatum", "tag", "zeitpunkt", "timestamp", "purchase date", "purchased", "gekauft am",
  ],
  article: [
    "artikel", "produkt", "bezeichnung", "name", "item", "product", "description", "beschreibung",
    "artikelname", "article", "ware", "titel", "title", "text",
  ],
  qty: ["menge", "anzahl", "stück", "stueck", "stk", "qty", "quantity", "amount", "count", "anz."],
};

function csvFindByName(columns, hints, taken) {
  const norm = (s) => String(s).trim().toLowerCase();
  for (const hint of hints) {
    const hit = columns.find((c) => !taken.has(c.index) && norm(c.name) === hint);
    if (hit) return hit.index;
  }
  for (const hint of hints) {
    const hit = columns.find((c) => !taken.has(c.index) && norm(c.name).includes(hint));
    if (hit) return hit.index;
  }
  return -1;
}

/** Preselect date / article / quantity from header names; fall back to cell contents. */
function csvGuessColumns(columns, dataRows) {
  const taken = new Set();
  const sample = dataRows.slice(0, 40);
  const frac = (idx, pred) => {
    const vals = sample.map((r) => String(r[idx] ?? "").trim()).filter((v) => v !== "");
    return vals.length ? vals.filter(pred).length / vals.length : 0;
  };
  let date = csvFindByName(columns, CSV_NAME_HINTS.date, taken);
  if (date < 0) {
    const hit = columns.find((c) => frac(c.index, (v) => CSV_RE_DATEISH.test(v)) >= 0.8);
    date = hit ? hit.index : -1;
  }
  if (date >= 0) taken.add(date);
  let article = csvFindByName(columns, CSV_NAME_HINTS.article, taken);
  if (article < 0) {
    const hit = columns.find(
      (c) => !taken.has(c.index) && frac(c.index, (v) => !/^-?\d+([.,]\d+)?$/.test(v)) >= 0.8
    );
    article = hit ? hit.index : -1;
  }
  if (article >= 0) taken.add(article);
  const qty = csvFindByName(columns, CSV_NAME_HINTS.qty, taken);
  return { date, article, qty, filter: -1 };
}

function csvMappingKey(row) {
  return (row || [])
    .map((c) => String(c).trim().toLowerCase())
    .join("|")
    .slice(0, 500);
}

function csvCell(row, idx) {
  return idx >= 0 ? String(row[idx] ?? "").trim() : "";
}

/** Reduce the chosen columns to lookup tables of unique strings + integer index rows. */
function csvCompact(dataRows, sel) {
  const tables = { dates: [], names: [], qtys: [], filters: [] };
  const maps = { dates: new Map(), names: new Map(), qtys: new Map(), filters: new Map() };
  const idx = (tab, value) => {
    const m = maps[tab];
    let i = m.get(value);
    if (i === undefined) {
      i = tables[tab].length;
      tables[tab].push(value);
      m.set(value, i);
    }
    return i;
  };
  const rows = dataRows.map((r) => [
    idx("dates", csvCell(r, sel.date)),
    idx("names", csvCell(r, sel.article)),
    sel.qty >= 0 ? idx("qtys", csvCell(r, sel.qty)) : -1,
    sel.filter >= 0 ? idx("filters", csvCell(r, sel.filter)) : -1,
  ]);
  return { ...tables, rows };
}

function csvFilterCounts(dataRows, col) {
  const counts = new Map();
  if (col < 0) return counts;
  for (const r of dataRows) {
    const v = csvCell(r, col);
    counts.set(v, (counts.get(v) || 0) + 1);
  }
  return counts;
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
    this._csv = null;
    this._csvTimer = null;
    this._csvSeq = 0;
    this._csvNewKeys = null;
    this._manualResult = null;
    this._aiMeta = null;
    this._aiJob = null;
    this._aiStartError = null;
    this._aiTicker = null;
    this._aiTicks = 0;
    this._folds = {};
    this._snoozeKey = null; // row with its snooze choices open (phone)
    this._renameResult = null;
    this._resetNameCard();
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
    this._stopAiTicker();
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
    this._resetNameCard();
    this._render();
  }

  _resetDemoMode() {
    this._demoUniverse = createDemoUniverse(this._isDe());
    this._drafts = {};
    this._aiSuggestions = null;
    this._aiLoading = false;
    this._selectedKeys.clear();
    this._detailItemKey = null;
    this._resetNameCard();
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
    this._resetNameCard();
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
        this._applyAiJob(data.ai_job || null);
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
      if (fc.effective_purchase_days === 2) {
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
    return h("span", { className: "badge badge-muted" }, t.statusBadges[fc.status] || fc.status);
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

    // The phone only shows the rhythm next to the status, everything else is in the details.
    const more = [
      t.subDays(fc.purchase_days),
      fc.recent_purchases ? t.subRecent(fc.recent_purchases) : null,
      `${t.statConfidence}: ${t.confLevels[fc.confidence] || fc.confidence}`,
      fc.ignored_gaps > 0 ? t.gapIgnored(fc.ignored_gaps) : null,
    ].filter(Boolean);
    const sub =
      fc.effective_cycle !== null
        ? [
            h("span", { className: "wide-only" }, `${t.subLast(fc.days_since_last)} · `),
            t.subCycle(Math.round(fc.effective_cycle)),
            h("span", { className: "wide-only" }, ` · ${more.join(" · ")}`),
          ]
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

    const canSnooze =
      !fc.on_open_list && ["suggested", "unsure", "skipped"].includes(fc.group);

    // Once something is ticked, a click anywhere on the row (not on a button) toggles it.
    const selectionActive = Boolean(chk) && this._selectedKeys.size > 0;
    const toggleSelected = () => {
      if (this._selectedKeys.has(fc.item_key)) this._selectedKeys.delete(fc.item_key);
      else this._selectedKeys.add(fc.item_key);
      this._render();
    };

    return h(
      "div",
      {
        className: `item-row${selectionActive ? " selectable" : ""}${
          chk && this._selectedKeys.has(fc.item_key) ? " selected" : ""
        }`,
        onClick: (ev) => {
          if (!selectionActive) return;
          if (ev.target.closest("button, input, select, a")) return;
          toggleSelected();
        },
      },
      h(
        "div",
        { className: "item-left" },
        chk,
        h(
          "div",
          { className: "item-main" },
          h(
            "button",
            {
              className: "item-name-btn",
              type: "button",
              onClick: () => {
                if (selectionActive) {
                  toggleSelected();
                  return;
                }
                this._detailItemKey = fc.item_key;
                this._render();
              },
            },
            fc.display_name
          ),
          this._renderStatusBadge(fc, t, isDe),
          h("div", { className: "item-sub" }, sub),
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
                className: "btn btn-primary wide-only",
                type: "button",
                onClick: () => this._addItemsToList([fc.item_key]),
              },
              t.addToList
            ),
        fc.on_open_list
          ? null
          : h(
              "button",
              {
                className: "btn btn-primary phone-only",
                type: "button",
                "aria-label": t.addToListShort,
                onClick: () => this._addItemsToList([fc.item_key]),
              },
              "+"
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
          : canSnooze
            ? [
                h(
                  "button",
                  {
                    className: "btn wide-only",
                    type: "button",
                    onClick: () => this._snoozeItem(fc.item_key, 3),
                  },
                  t.snooze3
                ),
                h(
                  "button",
                  {
                    className: "btn wide-only",
                    type: "button",
                    onClick: () => this._snoozeItem(fc.item_key, 7),
                  },
                  t.snooze7
                ),
                h(
                  "button",
                  {
                    className: "btn phone-only",
                    type: "button",
                    "aria-label": t.snoozeOpen,
                    "aria-expanded": String(this._snoozeKey === fc.item_key),
                    onClick: () => {
                      this._snoozeKey = this._snoozeKey === fc.item_key ? null : fc.item_key;
                      this._render();
                    },
                  },
                  "⏳"
                ),
              ]
            : null
      ),
      canSnooze && this._snoozeKey === fc.item_key
        ? h(
            "div",
            { className: "snooze-line phone-only" },
            t.snoozeFor,
            [3, 7].map((days) =>
              h(
                "button",
                {
                  className: "btn",
                  type: "button",
                  onClick: () => {
                    this._snoozeKey = null;
                    this._snoozeItem(fc.item_key, days);
                  },
                },
                t.snoozeDays(days)
              )
            )
          )
        : null
    );
  }

  _renderEmptyWithDemoCta(message, t) {
    const hasData = Boolean(this._currentViewState()?.forecasts?.length);
    return h(
      "div",
      { className: "empty-state" },
      h("div", null, message),
      !this._demoMode && !hasData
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

  /** Foldable part of the page. Drawn only when open; stays as it is when the page is redrawn. */
  _renderFold(id, title, note, { open, forced = false }, content) {
    const isOpen = forced || (this._folds[id] ?? open);
    return h(
      "section",
      { className: "fold", "data-fold": id },
      h(
        "button",
        {
          className: "fold-head",
          type: "button",
          "aria-expanded": String(isOpen),
          onClick: () => {
            this._folds[id] = !isOpen;
            this._render();
          },
        },
        `${isOpen ? "▾" : "▸"} ${title}`
      ),
      isOpen ? [h("div", { className: "setting-desc fold-note" }, note), content()] : null
    );
  }

  _renderSuggestionsTab(st, t, isDe) {
    const q = this._searchQuery.trim().toLowerCase();
    const onList = this._sugFilter === "on_list";
    const status = ["overdue", "due_soon"].includes(this._sugFilter) ? this._sugFilter : null;
    const found = (st?.forecasts || []).filter(
      (f) =>
        matchesSearch(f, q) && Boolean(f.on_open_list) === onList && (!status || f.status === status)
    );
    const group = (name) => (onList ? [] : found.filter((f) => f.group === name));
    const main = onList
      ? found
      : group("suggested").sort((a, b) => a.suggestion_rank - b.suggestion_rank);
    const unsure = group("unsure");
    const skipped = group("skipped");
    const rows = (list) =>
      h(
        "div",
        { className: "item-list" },
        list.map((fc) => this._renderForecastRow(fc, t, isDe, true))
      );
    const emptyText = q || onList ? t.emptyProducts : unsure.length ? t.emptyUnsureOnly : t.emptySuggestions;

    const filters = [
      ["actionable", t.filterActionable],
      ["overdue", t.filterOverdue],
      ["due_soon", t.filterDueSoon],
      ["on_list", t.filterOnList],
    ];

    return h(
      "section",
      null,
      this._renderNameCard(st, t),
      h(
        "div",
        { className: "toolbar" },
        h(
          "div",
          { className: "filter-pills", "data-scroll-x": "sug-filters" },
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
      main.length
        ? rows(main)
        : q && (unsure.length || skipped.length)
          ? null
          : this._renderEmptyWithDemoCta(emptyText, t),
      unsure.length
        ? this._renderFold(
            "unsure",
            t.unsureTitle(unsure.length),
            t.unsureNote,
            { open: !main.length, forced: Boolean(q) },
            () => rows(unsure)
          )
        : null,
      skipped.length
        ? this._renderFold(
            "skipped",
            t.skippedTitle(skipped.length),
            t.skippedNote,
            { open: false, forced: Boolean(q) },
            () => rows(skipped)
          )
        : null
    );
  }

  /* ------------------------------------------------ names on the list -> known products */

  _resetNameCard() {
    this._nameCard = null; // while open: { limit, rows: Map(key -> row) }
    this._nameCardSeen = new Set(); // questions that were visible when it was closed
  }

  /** Rows of the open card. Answered ones stay until it is closed, so they can be taken back. */
  _nameRows(questions) {
    const rows = this._nameCard.rows;
    const current = new Map(questions.map((q) => [q.key, q]));
    for (const q of questions) {
      const row = rows.get(q.key);
      if (!row) {
        rows.set(q.key, { question: q, extra: [], answer: null, busy: false, returning: false });
      } else if (!row.answer && !row.busy) {
        row.question = q;
        row.returning = false;
      }
    }
    for (const [key, row] of rows) {
      // Settled somewhere else, e.g. by renaming the product
      if (!row.answer && !row.busy && !row.returning && !current.has(key)) rows.delete(key);
    }
    return [...rows.values()];
  }

  async _answerName(row, itemKeys, own = false) {
    if (row.busy) return;
    row.busy = true;
    row.error = null;
    this._render();
    try {
      const target = this._demoMode
        ? this._demoAnswerName(row.question, itemKeys, own)
        : (
            await this._hass.callWS({
              type: "shopping_radar/set_name_link",
              entry_id: this._selectedEntryId,
              name_key: row.question.key,
              item_keys: itemKeys,
              own,
            })
          ).item_key;
      row.answer = own || itemKeys.length ? { itemKeys, own, target } : null;
      row.returning = !row.answer; // the question comes back with the next state
      row.searching = false;
      delete this._drafts[`name-${row.question.key}`];
    } catch (err) {
      row.error = err?.message || "Error";
    }
    row.busy = false;
    this._render();
  }

  /** "New on your list: ... Is this ...?" One new name is asked directly, more wait in one line. */
  _renderNameCard(st, t) {
    const questions = st?.name_questions || [];
    const waiting = questions.filter((q) => q.candidates.length);
    const open = (single) => {
      this._nameCard = { single, limit: 5, rows: new Map() };
    };
    if (!this._nameCard) {
      if (!waiting.length) return null;
      if (waiting.length === 1 && !this._nameCardSeen.has(waiting[0].key)) {
        open(true);
      } else {
        return h(
          "div",
          { className: "name-banner" },
          h("span", null, `🔗 ${t.nameBanner(waiting.length)}`),
          h(
            "button",
            {
              className: "btn btn-primary",
              type: "button",
              onClick: () => {
                open(false);
                this._render();
              },
            },
            t.nameBannerBtn
          )
        );
      }
    }

    const card = this._nameCard;
    const rows = this._nameRows(questions);
    const main = rows.filter((r) => r.question.candidates.length);
    const none = rows.filter((r) => !r.question.candidates.length);
    if (!rows.length) {
      this._nameCard = null;
      return null;
    }
    if (main.length > 1) card.single = false;
    const single = card.single && main.length ? main[0] : null;
    const closeBtn = h(
      "button",
      {
        className: "btn",
        type: "button",
        onClick: () => {
          this._nameCard = null;
          this._nameCardSeen = new Set(waiting.map((q) => q.key));
          this._render();
        },
      },
      single && !single.answer ? t.nameLater : t.nameClose
    );
    // A long list comes in parts, but never "show 1 more".
    const shown = main.length <= card.limit + 2 ? main.length : card.limit;
    const hidden = main.length - shown;
    return h(
      "div",
      { className: "name-card" },
      h(
        "div",
        { className: "name-card-head" },
        h(
          "strong",
          null,
          "🔗 ",
          !single
            ? t.nameTitle
            : single.question.kind === "same_name"
              ? t.nameTwice(single.question.name)
              : t.nameNew(single.question.name)
        ),
        closeBtn
      ),
      single ? null : h("div", { className: "setting-desc" }, t.nameIntro),
      main.slice(0, shown).map((row) => this._renderNameRow(row, st, t, Boolean(single))),
      hidden > 0
        ? h(
            "button",
            {
              className: "btn",
              type: "button",
              onClick: () => {
                card.limit += 10;
                this._render();
              },
            },
            t.nameMore(hidden)
          )
        : none.length && !single
          ? this._renderFold(
              "names-none",
              t.nameNoneTitle(none.length),
              t.nameNoneNote,
              { open: false },
              () => none.map((row) => this._renderNameRow(row, st, t))
            )
          : null
    );
  }

  _renderNameRow(row, st, t, single = false) {
    const q = row.question;
    const chosen = row.answer?.itemKeys || [];
    const twice = q.kind === "same_name";
    const label = (c) =>
      `${c.original ? `${c.name} (${c.original})` : c.name} · ${c.purchase_days}×`;
    const pick = (text, on, onClick, cls = "") =>
      h(
        "button",
        {
          className: `pick ${on ? "on" : ""} ${cls}`,
          type: "button",
          disabled: row.busy,
          "aria-pressed": String(on),
          onClick,
        },
        text
      );
    const products = [...q.candidates, ...row.extra];
    const candidatePick = (c) => {
      const on = chosen.includes(c.item_key);
      return pick(`${on ? "✓ " : chosen.length ? "+ " : ""}${label(c)}`, on, () =>
        this._answerName(
          row,
          on ? chosen.filter((k) => k !== c.item_key) : [...chosen, c.item_key]
        )
      );
    };

    let choices;
    if (row.answer?.own) {
      choices = null;
    } else if (twice) {
      choices = row.answer
        ? null
        : [
            pick(t.nameSame, false, () => this._answerName(row, [q.candidates[0].item_key])),
            pick(t.nameSeparate, false, () => this._answerName(row, [], true), "other"),
          ];
    } else {
      choices = [
        products.map(candidatePick),
        pick(
          t.nameOther,
          false,
          () => {
            row.searching = !row.searching;
            this._render();
            this.shadowRoot.querySelector(`[data-key="${CSS.escape(`name-${q.key}`)}"]`)?.focus();
          },
          "other"
        ),
        row.answer ? null : pick(t.nameOwn, false, () => this._answerName(row, [], true), "other"),
      ];
    }

    const facts = [
      q.on_list ? t.nameOnList : null,
      !twice && q.times ? t.nameTimes(q.times) : null,
    ].filter(Boolean);
    return h(
      "div",
      { className: `name-row${single ? " single" : ""}`, "data-name": q.key },
      twice
        ? [
            single ? null : h("strong", null, t.nameTwice(q.name)),
            h(
              "div",
              { className: "chip-list", style: { margin: "6px 0 0" } },
              [{ ...q, purchase_days: q.times }, q.candidates[0]].map((c) =>
                h("span", { className: "chip" }, `${c.original || c.name} · ${c.purchase_days}×`)
              )
            ),
          ]
        : single
          ? null
          : h(
              "div",
              null,
              h("strong", { style: { fontSize: "16px" } }, q.name),
              facts.length
                ? h("span", { className: "setting-desc" }, ` · ${facts.join(" · ")}`)
                : null
            ),
      twice || row.answer
        ? null
        : h(
            "div",
            { className: "setting-desc" },
            products.length > 1 ? t.nameAskMany : products.length ? t.nameAsk : t.nameAskNone
          ),
      choices ? h("div", { className: "picks" }, choices) : null,
      row.searching && !row.answer?.own ? this._renderNameSearch(row, products, st, t) : null,
      row.answer ? this._renderNameAnswer(row, st, t) : null,
      row.error ? h("div", { className: "result-line err" }, row.error) : null
    );
  }

  /** "Another product ...": search in all products, the hits can be tapped like the others. */
  _renderNameSearch(row, products, st, t) {
    const key = `name-${row.question.key}`;
    const term = String(this._drafts[key] || "").trim().toLowerCase();
    const known = new Set([row.question.key, ...products.map((c) => c.item_key)]);
    const hits =
      term.length < 2
        ? []
        : (st.forecasts || [])
            .filter((f) => !f.ignored && !known.has(f.item_key) && matchesSearch(f, term))
            .sort((a, b) => b.purchase_days - a.purchase_days)
            .slice(0, 6);
    return h(
      "div",
      null,
      this._draftField("input", key, "", {
        className: "text-input",
        type: "search",
        placeholder: t.searchPlaceholder,
        onInput: () => this._render(),
      }),
      term.length < 2
        ? null
        : hits.length
          ? h(
              "div",
              { className: "picks" },
              hits.map((f) =>
                h(
                  "button",
                  {
                    className: "pick",
                    type: "button",
                    disabled: row.busy,
                    onClick: () => {
                      row.extra.push({
                        item_key: f.item_key,
                        name: f.display_name,
                        original: null,
                        purchase_days: f.purchase_days,
                      });
                      this._answerName(row, [...(row.answer?.itemKeys || []), f.item_key]);
                    },
                  },
                  `${f.display_name} · ${f.purchase_days}×`
                )
              )
            )
          : h("div", { className: "result-line" }, t.nameNoHits)
    );
  }

  _renderNameAnswer(row, st, t) {
    const twice = row.question.kind === "same_name";
    const { own, target } = row.answer;
    const fc = target ? (st.forecasts || []).find((f) => f.item_key === target) : null;
    // Until the new state is here, the old numbers would be wrong.
    const fresh = fc && !(st.name_questions || []).some((q) => q.key === row.question.key);
    const undo = h(
      "button",
      {
        className: "btn",
        type: "button",
        disabled: row.busy,
        onClick: () => this._answerName(row, []),
      },
      t.nameUndo
    );
    return [
      h(
        "div",
        { className: "result-line ok" },
        own
          ? twice
            ? t.nameIsSeparate
            : t.nameIsOwn
          : fresh
            ? t.nameLinkedAs(fc.display_name, fc.purchase_days)
            : t.nameLinked,
        undo
      ),
      !own && !twice && row.question.candidates.length > row.answer.itemKeys.length
        ? h("div", { className: "setting-desc", style: { marginTop: "8px" } }, t.nameAlso)
        : null,
    ];
  }

  /** Sample data: the same as set_name_link in Home Assistant, kept in the browser. */
  _demoAnswerName(question, itemKeys, own) {
    const lst = this._currentDemoList();
    const before = lst.beforeAnswer || { forecasts: lst.forecasts, names: {} };
    // Take back the earlier answer
    lst.forecasts = before.forecasts;
    for (const f of lst.forecasts) {
      if (before.names[f.item_key]) Object.assign(f, before.names[f.item_key]);
    }
    lst.beforeAnswer = null;
    lst.answered = null;
    if (own) lst.answered = question.key;
    const joined = lst.forecasts.filter((f) => itemKeys.includes(f.item_key));
    if (!joined.length) return null;
    joined.sort((a, b) => b.purchase_days - a.purchase_days);
    const [target, ...others] = joined;
    const fields = ["display_name", "merged_aliases", "purchase_days", "on_open_list", "open_list_match"];
    lst.beforeAnswer = {
      forecasts: lst.forecasts,
      names: { [target.item_key]: Object.fromEntries(fields.map((k) => [k, target[k]])) },
    };
    lst.answered = question.key;
    Object.assign(target, {
      display_name: question.name,
      merged_aliases: [...target.merged_aliases, question.key, ...others.map((f) => f.item_key)],
      purchase_days: joined.reduce((sum, f) => sum + f.purchase_days, 0),
      on_open_list: true,
      open_list_match: question.name,
    });
    lst.forecasts = lst.forecasts.filter((f) => !others.includes(f));
    return target.item_key;
  }

  _renderProductsTab(st, t, isDe) {
    const forecasts = st?.forecasts || [];
    const q = this._searchQuery.trim().toLowerCase();

    const filtered = forecasts.filter((f) => {
      if (!matchesSearch(f, q)) return false;
      if (this._prodFilter === "active") return ["overdue", "due_soon", "ok"].includes(f.status);
      if (this._prodFilter === "learning") return f.status === "learning";
      if (this._prodFilter === "snoozed") return f.status === "snoozed";
      if (this._prodFilter === "inactive") return ["inactive", "erratic"].includes(f.status);
      if (this._prodFilter === "one_off") return f.status === "one_off";
      if (this._prodFilter === "ignored") return f.status === "ignored";
      if (this._prodFilter === "csv_new") return Boolean(this._csvNewKeys?.has(f.item_key));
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
      ...(this._csvNewKeys?.size ? [["csv_new", t.filterCsvNew(this._csvNewKeys.size)]] : []),
    ];

    return h(
      "section",
      null,
      h(
        "div",
        { className: "toolbar" },
        h(
          "div",
          { className: "filter-pills", "data-scroll-x": "prod-filters" },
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
              this._manualResult = null;
              const rec = await this._hass.callWS({
                type: "shopping_radar/record_purchase",
                entry_id: this._selectedEntryId,
                summary: val,
                purchase_date: dateInput.value || null,
                quantity: Number(qtyInput.value || 1),
              });
              nameInput.value = "";
              delete this._drafts["manual-name"];
              if (rec?.display_name) {
                this._manualResult = rec.merged
                  ? t.manualCountsTo(rec.entered_name || val, rec.display_name)
                  : t.manualCountsSame(rec.display_name);
              }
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
      ),
      this._manualResult ? h("div", { className: "manual-result" }, this._manualResult) : null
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
            h(
              "strong",
              null,
              p.entered_name &&
                p.display_name &&
                p.entered_name.trim().toLowerCase() !== p.display_name.trim().toLowerCase()
                ? t.historyEnteredAs(p.entered_name, p.display_name)
                : p.display_name || p.raw_summary
            ),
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
            p.entered_name &&
              p.display_name &&
              p.entered_name.trim().toLowerCase() !== p.display_name.trim().toLowerCase()
              ? fmtLocalDate(p.datum, isDe)
              : `${fmtLocalDate(p.datum, isDe)} · "${p.raw_summary}"`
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
      this._renderCsvHistory(st, t, isDe),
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
      this._aiMeta = null;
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
    this._aiStartError = null;
    this._aiLoading = true;
    this._render();
    try {
      // Home Assistant runs the scan in the background and keeps the outcome;
      // it arrives with the list state (see _applyAiJob).
      const res = await this._hass.callWS({
        type: "shopping_radar/ai_suggest_merges",
        entry_id: this._selectedEntryId,
        ai_entity_id: aiEntityId,
      });
      this._applyAiJob(res?.job || null);
    } catch (err) {
      // The scan could not even start: show why on the card itself.
      this._aiStartError = {
        error: String(err?.message || err?.code || "AI error"),
        ai_entity_id: String(aiEntityId || ""),
      };
      this._applyAiJob(this._aiJob);
    } finally {
      this._render();
    }
  }

  /** Take over the AI scan job kept by Home Assistant (running, done or failed). */
  _applyAiJob(job) {
    if (this._demoMode) return;
    this._aiJob = job || null;
    const running = Boolean(job && job.state === "running");
    this._aiLoading = running;
    if (running) {
      this._aiStartError = null;
      this._aiSuggestions = null;
      this._aiMeta = null;
      this._startAiTicker();
      return;
    }
    this._stopAiTicker();
    if (this._aiStartError) {
      this._aiSuggestions = [];
      this._aiMeta = { status: "error", ...this._aiStartError, auto_merged: [] };
    } else if (!job) {
      this._aiSuggestions = null;
      this._aiMeta = null;
    } else if (job.state === "error") {
      // A scan that stopped in a later round keeps what the finished rounds found.
      const res = job.result || {};
      this._aiSuggestions = Array.isArray(res.suggestions) ? res.suggestions : [];
      this._aiMeta = {
        status: "error",
        error: String(job.error || ""),
        error_code: job.error_code || null,
        timeout_s: Number(job.timeout_s || 0) || null,
        rounds: Number(res.rounds ?? job.rounds ?? 0),
        rounds_done: Number(res.rounds_done || 0),
        discarded: Array.isArray(res.discarded) ? res.discarded : [],
        hidden: Number(res.hidden || 0),
        ai_entity_id: String(job.ai_entity_id || ""),
        finished_at: job.finished_at || null,
        auto_merged: [],
      };
    } else {
      const res = job.result || {};
      this._aiSuggestions = Array.isArray(res.suggestions) ? res.suggestions : [];
      this._aiMeta = {
        status: String(res.status || "ok"),
        checked: Number(job.checked || 0),
        sent: Number(res.sent ?? job.sent ?? 0),
        answered: Number(res.answered ?? res.sent ?? 0),
        grouped: Boolean(res.grouped),
        rounds: Number(res.rounds || 0),
        unreadable_rounds: Number(res.unreadable_rounds || 0),
        unreadable_excerpt: String(res.unreadable_excerpt || ""),
        proposed: Number(res.proposed || 0),
        discarded: Array.isArray(res.discarded) ? res.discarded : [],
        hidden: Number(res.hidden || 0),
        answer_excerpt: String(res.answer_excerpt || ""),
        duration_s: typeof res.duration_s === "number" ? res.duration_s : null,
        ai_entity_id: String(job.ai_entity_id || ""),
        finished_at: job.finished_at || null,
        auto_merged: Array.isArray(job.auto_merged) ? job.auto_merged : [],
      };
    }
  }

  _startAiTicker() {
    if (this._aiTicker) return;
    this._aiTicks = 0;
    this._aiTicker = setInterval(() => {
      this._aiTicks += 1;
      const started = Date.parse(this._aiJob?.started_at || "");
      for (const el of this.shadowRoot?.querySelectorAll("[data-ai-elapsed]") || []) {
        el.textContent = fmtElapsed(started);
      }
      // Fallback if an update event was missed (e.g. after a reconnect).
      if (this._aiTicks % 15 === 0) this._fetchState();
    }, 1000);
  }

  _stopAiTicker() {
    if (this._aiTicker) clearInterval(this._aiTicker);
    this._aiTicker = null;
  }

  /** Outcome of the last AI scan: what happened, and why nothing came of it if so. */
  _renderAiStatus(t, aiAgents) {
    const job = this._aiJob;
    if (!this._demoMode && this._aiLoading) {
      // Start request still on its way: nothing to show yet.
      if (!job || job.state !== "running") return null;
      return h(
        "div",
        { className: "csv-msg ai-running", "data-ai-status": "running" },
        h(
          "strong",
          null,
          "⏳ ",
          job.sent == null
            ? t.aiPreparing
            : job.grouped
              ? t.aiRunningGrouped(job.sent, job.round || 1, job.rounds || 1)
              : t.aiRunning(job.sent),
          h("span", { "data-ai-elapsed": "1" }, fmtElapsed(Date.parse(job.started_at || "")))
        ),
        h("div", null, t.aiRunningHint)
      );
    }
    const meta = this._aiMeta;
    const sugs = this._aiSuggestions || [];
    if (!meta) {
      // Demo mode has no run details.
      return sugs.length
        ? null
        : h("div", { className: "setting-desc", style: { marginTop: "12px" } }, t.aiNoSuggestions);
    }
    const excerptOf = (text) =>
      text
        ? h(
            "div",
            { style: { marginTop: "8px" } },
            h("div", null, t.aiAnswerStart),
            h("pre", { className: "ai-excerpt" }, text)
          )
        : null;
    const excerpt = excerptOf(meta.answer_excerpt);
    const discarded = meta.discarded || [];
    let box = null;
    let roundsBox = null;
    if (meta.status === "error") {
      const partial = meta.rounds_done > 0;
      box = h(
        "div",
        { className: "csv-msg csv-msg-err" },
        h("strong", null, partial ? t.aiStoppedTitle : t.aiErrorTitle),
        h(
          "div",
          { className: "ai-error-text" },
          meta.error_code === "timeout"
            ? t.aiTimeout(Math.max(1, Math.round((meta.timeout_s || 300) / 60)))
            : meta.error
        ),
        partial ? h("div", null, t.aiRoundsKept(meta.rounds_done, meta.rounds, sugs.length)) : null,
        meta.finished_at
          ? h("div", { className: "csv-note" }, t.aiFailedAt(fmtWhen(meta.finished_at, this._isDe())))
          : null
      );
    } else if (meta.status === "too_few") {
      box = h("div", { className: "setting-desc", style: { marginTop: "12px" } }, t.aiTooFew(meta.sent));
    } else if (meta.status === "no_groups") {
      box = h("div", { className: "setting-desc", style: { marginTop: "12px" } }, t.aiNoGroups(meta.checked));
    } else if (meta.status === "unreadable" || meta.status === "empty") {
      box = h(
        "div",
        { className: "csv-msg csv-msg-warn" },
        h("strong", null, meta.status === "empty" ? t.aiEmptyTitle : t.aiUnreadableTitle),
        h("div", null, t.aiUnreadableHint),
        excerpt
      );
    } else if (
      !sugs.length &&
      !meta.hidden &&
      meta.proposed > 0 &&
      !discarded.every((d) => d.why === "same")
    ) {
      box = h("div", { className: "csv-msg csv-msg-warn" }, h("strong", null, t.aiAllDiscarded(meta.proposed)), excerpt);
    } else if (!sugs.length) {
      box = h("div", { className: "setting-desc", style: { marginTop: "12px" } }, t.aiCheckedNone(meta.answered));
    }
    if (meta.status === "ok" && meta.unreadable_rounds > 0) {
      roundsBox = h(
        "div",
        { className: "csv-msg csv-msg-warn", "data-ai-rounds-unreadable": String(meta.unreadable_rounds) },
        h("strong", null, t.aiRoundsUnreadable(meta.unreadable_rounds, meta.rounds)),
        h("div", null, t.aiUnreadableHint),
        excerptOf(meta.unreadable_excerpt)
      );
    }
    const agent = (aiAgents || []).find((a) => a.entity_id === meta.ai_entity_id);
    const agentName = agent?.name || meta.ai_entity_id;
    const asked = meta.status !== "too_few" && meta.status !== "no_groups";
    return h(
      "div",
      { "data-ai-status": meta.status },
      box,
      roundsBox,
      meta.grouped && asked && meta.status !== "error"
        ? h("div", { className: "csv-note" }, t.aiGroupedSent(meta.sent, meta.checked, meta.rounds))
        : null,
      meta.status !== "error" && (meta.finished_at || (asked && agentName))
        ? h(
            "div",
            { className: "csv-note", style: { marginTop: "6px" } },
            [
              meta.finished_at ? t.aiFinishedAt(fmtWhen(meta.finished_at, this._isDe())) : null,
              asked && agentName ? t.aiRunMeta(agentName, meta.duration_s, meta.rounds) : null,
            ]
              .filter(Boolean)
              .join(" · ")
          )
        : null
    );
  }

  /** Suggestions the user has dismissed: they stay hidden in every later scan until taken back. */
  _renderAiHidden(t, isAdmin) {
    const n = this._aiMeta?.hidden || 0;
    if (!n) return null;
    return h(
      "div",
      { className: "result-line", "data-ai-hidden": String(n) },
      t.aiHidden(n),
      h(
        "button",
        {
          className: "btn",
          type: "button",
          disabled: !isAdmin,
          onClick: async () => {
            try {
              await this._hass.callWS({
                type: "shopping_radar/ai_reset_dismissed",
                entry_id: this._selectedEntryId,
              });
              await this._fetchState();
            } catch (err) {
              this._showToast(err?.message || "Error");
            }
          },
        },
        t.aiShowHidden
      )
    );
  }

  /** AI suggestions that could not be used, with the reason for each. */
  _renderAiDiscarded(t) {
    const list = this._aiMeta?.discarded || [];
    if (!list.length) return null;
    return h(
      "details",
      { style: { marginTop: "10px" } },
      h("summary", { style: { cursor: "pointer", fontSize: "13px" } }, t.aiDiscardedTitle(list.length)),
      list.map((d) =>
        h(
          "div",
          { className: "setting-desc", style: { margin: "6px 0" } },
          d.why === "same"
            ? t.aiDiscardSame(d.source, d.target)
            : d.why === "unknown"
              ? t.aiDiscardUnknown(d.source, d.target)
              : d.why === "group"
                ? t.aiDiscardGroup(d.source, d.target)
                : d.why === "variety"
                  ? t.aiDiscardVariety(d.source, d.target)
                  : t.aiDiscardInvalid
        )
      )
    );
  }

  async _applyAiMergeSuggestion(sug, chosenName) {
    const finalName = (chosenName || "").trim() || sug.suggested_name || "";
    const t = this._t();
    if (this._demoMode) {
      const lst = this._currentDemoList();
      const target = lst?.forecasts.find((x) => x.item_key === sug.target_key);
      if (lst && target) {
        target.merged_aliases = [...(target.merged_aliases || []), sug.source_key];
        if (finalName) target.display_name = finalName;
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
      if (finalName && finalName !== sug.target_name) {
        await this._hass.callWS({
          type: "shopping_radar/update_item",
          entry_id: this._selectedEntryId,
          item_key: sug.target_key,
          custom_display_name: finalName,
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
      ignore_long_gaps: true,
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
      makeToggleRow("ignore_long_gaps", t.optGapsTitle, t.optGapsDesc),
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
      { className: "card-box", "data-anchor": "ai" },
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
      Array.isArray(this._aiSuggestions) || this._aiLoading ? this._renderAiStatus(t, aiAgents) : null,
      Array.isArray(this._aiSuggestions) && this._aiSuggestions.length
        ? h(
            "div",
            null,
            this._aiSuggestions.map((sug) => {
              const nameInput = this._draftField(
                "input",
                `aisug-${sug.source_key}|${sug.target_key}`,
                sug.suggested_name || sug.target_name,
                { className: "text-input", type: "text", style: { width: "100%", maxWidth: "320px" } }
              );
              return h(
                "div",
                { className: "ai-sug-card" },
                h(
                  "div",
                  { className: "setting-info" },
                  h("div", { className: "setting-desc" }, t.aiMergeTogether),
                  h(
                    "div",
                    { className: "chip-list", style: { alignItems: "center", margin: "4px 0" } },
                    h("span", { className: "chip" }, sug.source_name),
                    h("span", { className: "setting-desc" }, "+"),
                    h("span", { className: "chip" }, sug.target_name)
                  ),
                  h("div", { className: "setting-title" }, t.aiMergeResultLabel),
                  nameInput,
                  h("div", { className: "setting-desc" }, t.aiMergeResultHint),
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
                      onClick: () => this._applyAiMergeSuggestion(sug, nameInput.value),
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
                        if (this._aiMeta) this._aiMeta.hidden = (this._aiMeta.hidden || 0) + 1;
                        if (!this._demoMode && this._hass && this._selectedEntryId) {
                          this._hass
                            .callWS({
                              type: "shopping_radar/ai_dismiss",
                              entry_id: this._selectedEntryId,
                              source_key: sug.source_key,
                              target_key: sug.target_key,
                            })
                            .catch(() => {});
                        }
                        this._render();
                      },
                    },
                    t.aiDismissBtn
                  )
                )
              );
            })
          )
        : null,
      Array.isArray(this._aiSuggestions) ? this._renderAiHidden(t, isAdmin) : null,
      Array.isArray(this._aiSuggestions) ? this._renderAiDiscarded(t) : null,
      Array.isArray(this._aiSuggestions) && this._aiMeta && this._aiMeta.status !== "error"
        ? h(
            "details",
            { style: { marginTop: "10px" }, open: this._aiMeta.auto_merged.length > 0 },
            h(
              "summary",
              { style: { cursor: "pointer", fontSize: "13px" } },
              t.aiAutoMergedTitle(this._aiMeta.auto_merged.length)
            ),
            this._aiMeta.auto_merged.length
              ? this._aiMeta.auto_merged.map((m) =>
                  h(
                    "div",
                    { className: "setting-desc", style: { margin: "6px 0" } },
                    h("strong", null, m.display_name),
                    (m.variants || []).filter((v) => v !== m.display_name).length
                      ? ` – ${t.csvArtAlso((m.variants || []).filter((v) => v !== m.display_name).join(" · "))}`
                      : "",
                    m.ignored_words?.length ? ` (${t.csvArtIgnored(m.ignored_words.join(", "))})` : ""
                  )
                )
              : h("div", { className: "setting-desc" }, t.aiAutoMergedNone)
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

    const csvFileInput = h("input", {
      type: "file",
      accept: ".csv,.tsv,.txt,.xlsx,.xls,.numbers,.ods,text/csv,text/plain",
      style: { display: "none" },
      onChange: (ev) => {
        const file = ev.target.files?.[0];
        ev.target.value = "";
        if (file) this._csvLoadFile(file);
      },
    });
    const csvCard = h(
      "div",
      { className: "card-box" },
      h("h3", null, t.csvCardTitle),
      h("div", { className: "setting-desc", style: { marginBottom: "12px" } }, t.csvCardDesc),
      h(
        "div",
        { className: "form-row" },
        h(
          "button",
          {
            className: "btn btn-primary",
            type: "button",
            disabled: !isAdmin,
            onClick: () => {
              if (this._demoMode) {
                this._showToast(t.demoCsvBlocked);
                return;
              }
              csvFileInput.click();
            },
          },
          t.csvBtn
        ),
        csvFileInput
      )
    );

    const demoCard = this._demoMode
      ? null
      : h(
          "div",
          { className: "card-box" },
          h("h3", null, t.demoCardTitle),
          h("div", { className: "setting-desc", style: { marginBottom: "12px" } }, t.demoCardDesc),
          h(
            "button",
            { className: "btn-demo-toggle", type: "button", onClick: () => this._enterDemoMode() },
            t.demoBtnOpen
          )
        );

    return h("section", null, optionsCard, aiCard, csvCard, backupCard, demoCard);
  }

  _closeDetailModal() {
    if (this._detailItemKey) {
      delete this._drafts[`rename-${this._detailItemKey}`];
      delete this._drafts[`merge-${this._detailItemKey}`];
    }
    this._detailItemKey = null;
    this._renameResult = null;
    this._render();
  }

  _showRenameResult(result) {
    this._renameResult = result;
    this._render();
    this.shadowRoot.querySelector("[data-renamed]")?.scrollIntoView({ block: "nearest" });
  }

  /** What a new name means for the shopping list, right below the field. */
  _renderRenameResult(fc, t) {
    const res = this._renameResult;
    if (!res || res.item_key !== fc.item_key) return null;
    if (res.error) return h("div", { className: "result-line err", "data-renamed": "error" }, res.error);
    const other = res.status === "taken" ? res.other : null;
    const text = other
      ? t.renamed.taken(other.name, other.purchase_days)
      : res.status === "merged"
        ? t.nameLinkedAs(fc.display_name, fc.purchase_days)
        : (t.renamed[res.status] || t.renamed.same)(res.name);
    const call = async (type, data) => {
      try {
        await this._hass.callWS({ type, entry_id: this._selectedEntryId, ...data });
        return true;
      } catch (err) {
        // Nothing to store: these two were already told apart before.
        if (err?.code === "invalid_link") return true;
        this._showRenameResult({ item_key: fc.item_key, error: err?.message || "Error" });
        return false;
      }
    };
    return h(
      "div",
      { className: `result-line ${other ? "" : "ok"}`, "data-renamed": res.status },
      h("span", { style: { flex: "1 0 100%" } }, text),
      other
        ? [
            h(
              "button",
              {
                className: "btn btn-primary",
                type: "button",
                onClick: async () => {
                  const done = await call("shopping_radar/merge_items", {
                    source_key: fc.item_key,
                    target_key: other.item_key,
                  });
                  if (!done) return;
                  await this._fetchState(); // the numbers of both together
                  this._detailItemKey = other.item_key;
                  this._showRenameResult({ item_key: other.item_key, status: "merged" });
                },
              },
              t.nameSame
            ),
            h(
              "button",
              {
                className: "btn",
                type: "button",
                onClick: async () => {
                  const done = await call("shopping_radar/set_name_link", {
                    name_key: fc.item_key,
                    item_keys: [],
                    own: true,
                  });
                  if (!done) return;
                  this._showRenameResult({ item_key: fc.item_key, status: "same" });
                },
              },
              t.nameSeparate
            ),
          ]
        : null
    );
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
        {
          className: "modal",
          role: "dialog",
          "aria-modal": "true",
          "data-scroll": `detail-${fc.item_key}`,
        },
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
          ),
          h(
            "div",
            { className: "stat-cell" },
            t.statRecent,
            h("strong", null, `${fc.recent_purchases}×`)
          ),
          h(
            "div",
            { className: "stat-cell" },
            t.statConfidence,
            h("strong", null, t.confLevels[fc.confidence] || fc.confidence)
          )
        ),
        fc.group === "unsure" || fc.group === "skipped"
          ? h(
              "div",
              { className: "setting-desc", style: { marginBottom: "12px" } },
              fc.group === "unsure" ? t.whyUnsure : t.whySkipped(fc.skipped_trips)
            )
          : null,
        this._renderVariantsBlock(fc, t),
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
                        const res = await this._hass.callWS({
                          type: "shopping_radar/update_item",
                          entry_id: this._selectedEntryId,
                          item_key: fc.item_key,
                          custom_display_name: renameInput.value,
                        });
                        delete this._drafts[`rename-${fc.item_key}`];
                        await this._fetchState();
                        this._showRenameResult({
                          item_key: fc.item_key,
                          name: renameInput.value.trim(),
                          ...(res?.name_result || { status: "same" }),
                        });
                      } catch (err) {
                        this._showRenameResult({ item_key: fc.item_key, error: err?.message || "Error" });
                      }
                    },
                  },
                  t.saveBtn
                ),
                this._renderRenameResult(fc, t)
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
                          `${mergedName(fc, ak)} `,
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

  /* ------------------------------------------------------------------ CSV import dialog */

  _csvNewState(filename, buffer) {
    return {
      filename,
      buffer,
      entryId: this._selectedEntryId,
      targetTitle: this._state?.title || "",
      phase: "mapping",
      fatal: null,
      problem: null,
      rowsProblem: null,
      encodingChoice: "auto",
      encoding: "",
      delimChoice: "auto",
      delimiter: ";",
      table: { rows: [], width: 0, dropped: 0 },
      hasHeader: true,
      columns: [],
      dataRows: [],
      sel: { date: -1, article: -1, qty: -1, filter: -1 },
      dateFormat: "auto",
      dateFrom: "",
      filterCounts: new Map(),
      filterChecked: new Set(),
      excluded: new Set(),
      seen: new Set(),
      articleQuery: "",
      advOpen: false,
      compact: null,
      compactBytes: 0,
      preview: null,
      previewBusy: false,
      previewError: null,
      importing: false,
      result: null,
      undone: false,
    };
  }

  async _csvLoadFile(file) {
    const t = this._t();
    let buffer;
    try {
      buffer = await file.arrayBuffer();
    } catch (_err) {
      this._showToast(t.csvReadError);
      return;
    }
    clearTimeout(this._csvTimer);
    this._csvSeq += 1;
    const csv = this._csvNewState(file.name, buffer);
    this._csv = csv;
    if (csvIsSpreadsheet(file.name, new Uint8Array(buffer.slice(0, 8)))) {
      csv.fatal = t.csvXlsx;
      this._render();
      return;
    }
    this._csvParseAll(true);
    this._render();
    this._csvSchedulePreview(0);
  }

  /** Decode + tokenize the stored file; optionally restore a remembered column mapping. */
  _csvParseAll(applyMapping) {
    const c = this._csv;
    const t = this._t();
    c.fatal = null;
    c.problem = null;
    let decoded;
    try {
      decoded = csvDecode(c.buffer, c.encodingChoice);
    } catch (_err) {
      c.fatal = t.csvReadError;
      return;
    }
    c.encoding = decoded.encoding;
    c.delimiter = c.delimChoice === "auto" ? csvDetectDelimiter(decoded.text) : c.delimChoice;
    c.table = csvPrepareTable(csvParse(decoded.text, c.delimiter));
    if (!c.table.rows.length) {
      c.fatal = t.csvEmptyFile;
      return;
    }
    if (applyMapping) {
      this._csvApplyMapping();
    } else {
      this._csvRebuild();
    }
    if (c.table.width < 2) {
      c.problem = t.csvOneColumn;
      c.advOpen = true;
    }
  }

  /** Recompute columns / data rows / filter counts after a structural change. */
  _csvRebuild() {
    const c = this._csv;
    const t = this._t();
    c.columns = csvColumns(c.table, c.hasHeader, t.csvColLabel);
    c.dataRows = csvDataRows(c.table, c.hasHeader);
    for (const f of ["date", "article", "qty", "filter"]) {
      if (c.sel[f] >= c.table.width) c.sel[f] = -1;
    }
    c.filterCounts = csvFilterCounts(c.dataRows, c.sel.filter);
    c.filterChecked = new Set([...c.filterChecked].filter((v) => c.filterCounts.has(v)));
    if (c.sel.filter >= 0 && !c.filterChecked.size) c.filterChecked = new Set(c.filterCounts.keys());
    c.compact = null;
    c.rowsProblem =
      c.dataRows.length > CSV_MAX_ROWS ? t.csvTooManyRows(c.dataRows.length, CSV_MAX_ROWS) : null;
  }

  _csvApplyMapping() {
    const c = this._csv;
    const maps = this._state?.csv_mappings || {};
    const width = c.table.width;
    const headerKey = csvMappingKey(c.table.rows[0]);
    let mapping = maps[headerKey] || null;
    if (mapping) {
      c.hasHeader = mapping.has_header !== false;
    } else if (maps[`noheader:${width}`]) {
      mapping = maps[`noheader:${width}`];
      c.hasHeader = false;
    } else {
      c.hasHeader = csvGuessHasHeader(c.table.rows[0]);
    }
    c.columns = csvColumns(c.table, c.hasHeader, this._t().csvColLabel);
    c.dataRows = csvDataRows(c.table, c.hasHeader);
    const byName = (name) => {
      if (!name) return -1;
      const exact = c.columns.find((col) => col.name === name);
      if (exact) return exact.index;
      const lower = String(name).toLowerCase();
      const loose = c.columns.find((col) => col.name.toLowerCase() === lower);
      return loose ? loose.index : -1;
    };
    let sel = null;
    if (mapping) {
      const date = byName(mapping.date);
      const article = byName(mapping.article);
      if (date >= 0 && article >= 0 && date !== article) {
        sel = { date, article, qty: byName(mapping.qty), filter: byName(mapping.filter) };
        c.dateFormat = CSV_DATE_FORMATS.includes(mapping.date_format) ? mapping.date_format : "auto";
        c.filterChecked = new Set(Array.isArray(mapping.filter_values) ? mapping.filter_values : []);
      }
    }
    c.sel = sel || csvGuessColumns(c.columns, c.dataRows);
    if (!sel) c.filterChecked = new Set();
    this._csvRebuild();
  }

  _csvReady() {
    const c = this._csv;
    return Boolean(
      c &&
        !c.fatal &&
        c.sel.date >= 0 &&
        c.sel.article >= 0 &&
        c.sel.date !== c.sel.article &&
        c.dataRows.length &&
        c.dataRows.length <= CSV_MAX_ROWS
    );
  }

  _csvSchedulePreview(delay = 350) {
    const c = this._csv;
    clearTimeout(this._csvTimer);
    if (!c || c.phase !== "mapping") return;
    if (!this._csvReady()) {
      this._csvSeq += 1;
      c.preview = null;
      c.previewBusy = false;
      c.previewError = null;
      return;
    }
    c.previewBusy = true;
    this._csvTimer = setTimeout(() => this._csvRunPreview(), delay);
  }

  _csvPayload() {
    const c = this._csv;
    if (!c.compact) {
      c.compact = csvCompact(c.dataRows, c.sel);
      c.compactBytes = new TextEncoder().encode(JSON.stringify(c.compact)).length;
    }
    return {
      entry_id: c.entryId,
      ...c.compact,
      date_format: c.dateFormat,
      date_from: c.dateFrom || null,
      excluded: [...c.excluded],
      filter_selected: c.sel.filter >= 0 ? [...c.filterChecked] : null,
      filename: c.filename.slice(0, 120),
    };
  }

  async _csvRunPreview() {
    const c = this._csv;
    if (!c || !this._csvReady()) return;
    const t = this._t();
    const seq = (this._csvSeq += 1);
    const payload = this._csvPayload();
    if (c.compactBytes > CSV_MAX_PAYLOAD_BYTES) {
      c.previewBusy = false;
      c.preview = null;
      c.previewError = t.csvTooBig;
      this._render();
      return;
    }
    try {
      const res = await this._hass.callWS({ type: "shopping_radar/csv_preview", ...payload });
      if (this._csv !== c || seq !== this._csvSeq) return;
      c.preview = res;
      c.previewError = null;
      c.previewBusy = false;
      let added = false;
      for (const art of res.articles || []) {
        if (!c.seen.has(art.key)) {
          c.seen.add(art.key);
          if (art.suggest_exclude) {
            c.excluded.add(art.key);
            added = true;
          }
        }
      }
      this._render();
      if (added) this._csvSchedulePreview(0);
    } catch (err) {
      if (this._csv !== c || seq !== this._csvSeq) return;
      c.previewBusy = false;
      c.previewError = err?.message || "Error";
      this._render();
    }
  }

  _csvSetSel(field, value) {
    const c = this._csv;
    c.sel[field] = value;
    if (field === "article") {
      c.excluded = new Set();
      c.seen = new Set();
    }
    if (field === "filter") {
      c.filterCounts = csvFilterCounts(c.dataRows, value);
      c.filterChecked = new Set(c.filterCounts.keys());
    }
    c.compact = null;
    if (field !== "qty") c.preview = null;
    this._csvSchedulePreview();
    this._render();
  }

  _csvMappingPayload() {
    const c = this._csv;
    const name = (i) => (i >= 0 && c.columns[i] ? c.columns[i].name : null);
    return {
      key: c.hasHeader ? csvMappingKey(c.table.rows[0]) : `noheader:${c.table.width}`,
      date: name(c.sel.date),
      article: name(c.sel.article),
      qty: name(c.sel.qty),
      filter: name(c.sel.filter),
      filter_values: c.sel.filter >= 0 ? [...c.filterChecked] : null,
      date_format: c.dateFormat,
      has_header: c.hasHeader,
    };
  }

  async _csvImport() {
    const c = this._csv;
    if (!c || c.importing) return;
    c.importing = true;
    this._render();
    try {
      const res = await this._hass.callWS({
        type: "shopping_radar/csv_import",
        ...this._csvPayload(),
        mapping: this._csvMappingPayload(),
      });
      c.result = res;
      c.phase = "result";
    } catch (err) {
      c.previewError = err?.message || "Error";
    } finally {
      c.importing = false;
      this._render();
    }
  }

  async _csvUndo(importId, count) {
    const t = this._t();
    if (!importId || !window.confirm(t.csvUndoConfirm(count))) return;
    try {
      await this._hass.callWS({
        type: "shopping_radar/csv_undo",
        entry_id: this._selectedEntryId,
        import_id: importId,
      });
      if (this._csv?.result?.import_id === importId) this._csv.undone = true;
      this._showToast(t.csvUndone);
    } catch (err) {
      this._showToast(err?.message || "Error");
    }
  }

  _csvClose() {
    clearTimeout(this._csvTimer);
    this._csvSeq += 1;
    this._csv = null;
    this._render();
  }

  _csvGoMerge(keys) {
    this._csvNewKeys = new Set(keys || []);
    this._prodFilter = "csv_new";
    this._searchQuery = "";
    this._activeTab = "products";
    this._csvClose();
  }

  _csvGoAi() {
    const st = this._currentViewState();
    const agents = Array.isArray(st?.ai_agents) ? st.ai_agents : [];
    const chosen = st?.options?.ai_entity_id || agents[0]?.entity_id || "";
    this._activeTab = "settings";
    this._csvClose();
    if (chosen) this._runAiMergeScan(chosen);
    setTimeout(() => {
      this.shadowRoot?.querySelector('[data-anchor="ai"]')?.scrollIntoView({ block: "start" });
    }, 50);
  }

  _renderCsvDialog(st, t, isDe) {
    const c = this._csv;
    if (!c) return null;
    const multi = (st?.entries || []).length > 1;
    const head = h(
      "div",
      { className: "modal-header" },
      h("h2", null, t.csvTitle),
      h("button", { className: "btn", type: "button", onClick: () => this._csvClose() }, "✕")
    );
    const target = h(
      "div",
      { className: "csv-target" },
      h("div", { className: "csv-note" }, t.csvTarget),
      h("strong", null, c.targetTitle || st?.title || ""),
      h("div", { className: "csv-note" }, multi ? t.csvTargetNoteMulti : t.csvTargetNote)
    );
    let body;
    if (c.fatal) {
      body = [
        h("div", { className: "csv-msg csv-msg-err" }, c.fatal),
        h(
          "div",
          { className: "csv-footer" },
          h("button", { className: "btn", type: "button", onClick: () => this._csvClose() }, t.csvClose)
        ),
      ];
    } else if (c.phase === "result") {
      body = this._renderCsvResult(st, t, isDe);
    } else {
      body = this._renderCsvMapping(st, t, isDe);
    }
    return h(
      "div",
      { className: "modal-backdrop" },
      h(
        "div",
        {
          className: "modal csv-modal",
          role: "dialog",
          "aria-modal": "true",
          "data-scroll": "csvmodal",
        },
        head,
        target,
        body
      )
    );
  }

  _renderCsvMapping(st, t, isDe) {
    const c = this._csv;
    const ready = this._csvReady();
    const prev = c.preview;
    const colLabel = (col) => (col.sample ? `${col.name} – „${col.sample}“` : col.name);

    const colSelect = (field, label, noneLabel) =>
      h(
        "label",
        { className: "csv-field" },
        h("span", null, label),
        h(
          "select",
          {
            className: "select-input",
            "data-key": `csv-${field}`,
            onChange: (ev) => this._csvSetSel(field, Number(ev.target.value)),
          },
          h("option", { value: "-1", selected: c.sel[field] < 0 }, noneLabel),
          c.columns.map((col) =>
            h("option", { value: String(col.index), selected: c.sel[field] === col.index }, colLabel(col))
          )
        )
      );

    const detected = prev?.date?.detected || null;
    const fmtOptions = [
      h(
        "option",
        { value: "auto", selected: c.dateFormat === "auto" },
        t.csvDateAuto(detected ? t.csvDateFormats[detected] : null)
      ),
      ...CSV_DATE_FORMATS.map((id) =>
        h("option", { value: id, selected: c.dateFormat === id }, t.csvDateFormats[id])
      ),
    ];

    const info = h(
      "div",
      { className: "csv-note" },
      t.csvFileInfo(
        c.filename,
        c.dataRows.length,
        c.encoding,
        t.csvDelimNames[c.delimiter] || c.delimiter
      ),
      c.table.dropped ? ` ${t.csvPreambleDropped(c.table.dropped)}` : ""
    );

    const grid = h(
      "div",
      { className: "csv-grid" },
      colSelect("date", `${t.csvColDate} *`, t.csvChoose),
      colSelect("article", `${t.csvColArticle} *`, t.csvChoose),
      colSelect("qty", t.csvColQty, t.csvNoQty),
      colSelect("filter", t.csvColFilter, t.csvNoFilter),
      h(
        "label",
        { className: "csv-field" },
        h("span", null, t.csvDateFormat),
        h(
          "select",
          {
            className: "select-input",
            "data-key": "csv-datefmt",
            onChange: (ev) => {
              c.dateFormat = ev.target.value;
              this._csvSchedulePreview();
              this._render();
            },
          },
          fmtOptions
        )
      ),
      h(
        "label",
        { className: "csv-field" },
        h("span", null, t.csvDateFrom),
        h("input", {
          className: "text-input",
          type: "date",
          "data-key": "csv-from",
          value: c.dateFrom,
          onInput: (ev) => {
            c.dateFrom = ev.target.value;
            this._csvSchedulePreview(500);
          },
        })
      )
    );

    const headerCheck = h(
      "label",
      { className: "csv-check" },
      h("input", {
        type: "checkbox",
        checked: c.hasHeader,
        onChange: (ev) => {
          c.hasHeader = ev.target.checked;
          this._csvRebuild();
          c.preview = null;
          this._csvSchedulePreview(0);
          this._render();
        },
      }),
      t.csvHasHeader
    );

    const advanced = h(
      "details",
      {
        className: "csv-adv",
        open: c.advOpen,
        onToggle: (ev) => {
          c.advOpen = ev.target.open;
        },
      },
      h("summary", { style: { cursor: "pointer", fontSize: "13px", margin: "6px 0" } }, t.csvAdvanced),
      h(
        "div",
        { className: "csv-grid" },
        h(
          "label",
          { className: "csv-field" },
          h("span", null, t.csvDelimiter),
          h(
            "select",
            {
              className: "select-input",
              "data-key": "csv-delim",
              onChange: (ev) => {
                c.delimChoice = ev.target.value;
                this._csvParseAll(true);
                c.preview = null;
                this._csvSchedulePreview(0);
                this._render();
              },
            },
            h("option", { value: "auto", selected: c.delimChoice === "auto" }, t.csvAuto),
            CSV_DELIMS.map((d) =>
              h("option", { value: d, selected: c.delimChoice === d }, t.csvDelimNames[d])
            )
          )
        ),
        h(
          "label",
          { className: "csv-field" },
          h("span", null, t.csvEncoding),
          h(
            "select",
            {
              className: "select-input",
              "data-key": "csv-enc",
              onChange: (ev) => {
                c.encodingChoice = ev.target.value;
                this._csvParseAll(true);
                c.preview = null;
                this._csvSchedulePreview(0);
                this._render();
              },
            },
            ["auto", "utf-8", "windows-1252"].map((e) =>
              h(
                "option",
                { value: e, selected: c.encodingChoice === e },
                e === "auto" ? t.csvAuto : e
              )
            )
          )
        )
      )
    );

    const messages = [];
    if (c.problem) messages.push(h("div", { className: "csv-msg csv-msg-err" }, c.problem));
    if (c.rowsProblem) messages.push(h("div", { className: "csv-msg csv-msg-err" }, c.rowsProblem));
    if (c.sel.date >= 0 && c.sel.date === c.sel.article) {
      messages.push(h("div", { className: "csv-msg csv-msg-err" }, t.csvSameColumn));
    }
    if (prev?.date?.ambiguous) {
      messages.push(h("div", { className: "csv-msg csv-msg-warn" }, t.csvDateAmbiguous));
    }

    const filterBlock = c.sel.filter >= 0 ? this._renderCsvFilterValues(t) : null;

    let previewBlock;
    if (!ready) {
      previewBlock = h("div", { className: "csv-note" }, t.csvPickColumns);
    } else if (c.previewError) {
      previewBlock = h("div", { className: "csv-msg csv-msg-err" }, c.previewError);
    } else if (!prev) {
      previewBlock = h("div", { className: "csv-note" }, t.csvPreviewLoading);
    } else {
      previewBlock = this._renderCsvPreview(prev, t, isDe);
    }

    const canImport = Boolean(
      ready &&
        prev &&
        !c.previewBusy &&
        !c.importing &&
        !c.previewError &&
        prev.totals.purchases > 0 &&
        !prev.limit?.exceeds
    );
    const footer = h(
      "div",
      { className: "csv-footer" },
      h("button", { className: "btn", type: "button", onClick: () => this._csvClose() }, t.csvCancel),
      h(
        "button",
        {
          className: "btn btn-primary",
          type: "button",
          disabled: !canImport,
          onClick: () => this._csvImport(),
        },
        c.importing ? t.csvImporting : t.csvImportBtn(prev ? prev.totals.purchases : 0)
      )
    );

    return [info, headerCheck, grid, advanced, messages, filterBlock, previewBlock, footer];
  }

  _renderCsvFilterValues(t) {
    const c = this._csv;
    const values = [...c.filterCounts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
    return h(
      "div",
      { className: "card-box", style: { padding: "12px", marginBottom: "10px" } },
      h("h3", { style: { margin: "0 0 4px", fontSize: "14px" } }, t.csvFilterTitle),
      h("div", { className: "csv-note" }, t.csvFilterHint),
      h(
        "div",
        { className: "csv-chips" },
        h(
          "button",
          {
            className: "btn",
            type: "button",
            onClick: () => {
              c.filterChecked = new Set(c.filterCounts.keys());
              this._csvSchedulePreview();
              this._render();
            },
          },
          t.csvAll
        ),
        h(
          "button",
          {
            className: "btn",
            type: "button",
            onClick: () => {
              c.filterChecked = new Set();
              this._csvSchedulePreview();
              this._render();
            },
          },
          t.csvNone
        )
      ),
      h(
        "div",
        { className: "csv-list", style: { maxHeight: "180px" }, "data-scroll": "csvfilter" },
        values.slice(0, 500).map(([value, count]) =>
          h(
            "label",
            { className: "csv-art-row" },
            h("input", {
              type: "checkbox",
              checked: c.filterChecked.has(value),
              onChange: (ev) => {
                if (ev.target.checked) c.filterChecked.add(value);
                else c.filterChecked.delete(value);
                this._csvSchedulePreview();
                this._render();
              },
            }),
            h("div", { className: "csv-art-main" }, value === "" ? t.csvEmptyValue : value),
            h("span", { className: "csv-art-meta" }, `${count}×`)
          )
        )
      )
    );
  }

  _renderCsvPreview(prev, t, isDe) {
    const c = this._csv;
    const tot = prev.totals;
    const chips = [];
    chips.push(h("span", { className: "badge badge-ok" }, t.csvSumPurchases(tot.purchases)));
    if (tot.new_articles) chips.push(h("span", { className: "badge badge-learning" }, t.csvSumNew(tot.new_articles)));
    if (tot.duplicates) chips.push(h("span", { className: "badge badge-muted" }, t.csvSumDup(tot.duplicates)));
    if (tot.skipped_total) chips.push(h("span", { className: "badge badge-overdue" }, t.csvSumSkipped(tot.skipped_total)));
    if (tot.merged_rows) chips.push(h("span", { className: "badge badge-muted" }, t.csvSumMerged(tot.merged_rows)));
    if (tot.hints?.unit) chips.push(h("span", { className: "badge badge-duesoon" }, t.csvHintUnit(tot.hints.unit)));
    if (tot.hints?.qty_unreadable) chips.push(h("span", { className: "badge badge-duesoon" }, t.csvHintQty(tot.hints.qty_unreadable)));
    if (c.previewBusy) chips.push(h("span", { className: "badge badge-muted" }, t.csvPreviewLoading));

    const reasons = Object.entries(tot.skipped || {}).map(([reason, n]) =>
      h("span", { className: "badge badge-overdue" }, `${n}× ${t.csvReasons[reason] || reason}`)
    );

    const table = (rows) =>
      h(
        "div",
        { className: "csv-table-wrap" },
        h(
          "table",
          { className: "csv-table", lang: isDe ? "de" : "en" },
          h(
            "thead",
            null,
            h(
              "tr",
              null,
              [t.csvThRow, t.csvThDate, t.csvThArticle, t.csvThQty, t.csvThResult].map((x) => h("th", null, x))
            )
          ),
          h(
            "tbody",
            null,
            rows.map((r) =>
              h(
                "tr",
                { className: r.status === "ok" ? "" : "csv-skip" },
                h("td", null, String(r.row)),
                h(
                  "td",
                  null,
                  r.date
                    ? fmtLocalDate(r.date, isDe) +
                        (String(r.raw_date || "").replace(/\D/g, "") !== fmtLocalDate(r.date, isDe).replace(/\D/g, "")
                          ? ` (${r.raw_date})`
                          : "")
                    : r.raw_date || "–"
                ),
                h("td", { style: { whiteSpace: "normal" } }, r.raw_name || "–"),
                h(
                  "td",
                  null,
                  r.qty !== null && r.qty !== undefined
                    ? String(r.raw_qty || "").trim() && String(r.raw_qty).trim() !== String(r.qty)
                      ? `${r.raw_qty} → ${r.qty}`
                      : String(r.qty)
                    : r.raw_qty || "–"
                ),
                h("td", null, t.csvReasons[r.reason || "ok"] || r.reason)
              )
            )
          )
        )
      );

    return h(
      "div",
      null,
      h("h3", { style: { margin: "14px 0 4px", fontSize: "15px" } }, t.csvPreviewTitle),
      tot.date_from ? h("div", { className: "csv-note" }, t.csvRange(fmtLocalDate(tot.date_from, isDe), fmtLocalDate(tot.date_to, isDe))) : null,
      h("div", { className: "csv-chips" }, chips),
      reasons.length ? h("div", { className: "csv-chips" }, reasons) : null,
      prev.limit?.exceeds
        ? h("div", { className: "csv-msg csv-msg-err" }, t.csvLimitExceeded(prev.limit.existing, prev.limit.max))
        : null,
      prev.auto_push?.enabled && prev.auto_push.newly > 0
        ? h("div", { className: "csv-msg csv-msg-warn" }, `⚠️ ${t.csvAutoPushWarn(prev.auto_push.newly)}`)
        : null,
      h("div", { className: "csv-note", style: { marginTop: "8px" } }, t.csvSampleTitle),
      table(prev.sample || []),
      (prev.skipped_examples || []).length
        ? [h("div", { className: "csv-note" }, t.csvSkippedTitle), table(prev.skipped_examples)]
        : null,
      this._renderCsvArticles(prev, t, isDe)
    );
  }

  _renderCsvArticles(prev, t, isDe) {
    const c = this._csv;
    const all = prev.articles || [];
    if (!all.length) return null;
    const q = c.articleQuery.trim().toLowerCase();
    const matches = q
      ? all.filter((a) => a.variants.some((v) => v.toLowerCase().includes(q)) || a.name.toLowerCase().includes(q))
      : all;
    const shown = matches.slice(0, 300);
    const setAll = (on) => {
      c.excluded = on ? new Set() : new Set(all.map((a) => a.key));
      this._csvSchedulePreview();
      this._render();
    };
    return h(
      "div",
      null,
      h("h3", { style: { margin: "14px 0 4px", fontSize: "15px" } }, t.csvArticlesTitle),
      h("div", { className: "csv-note" }, t.csvArticlesHint),
      h(
        "div",
        { className: "csv-chips" },
        h("button", { className: "btn", type: "button", onClick: () => setAll(true) }, t.csvAll),
        h("button", { className: "btn", type: "button", onClick: () => setAll(false) }, t.csvNone),
        h("input", {
          className: "text-input",
          type: "search",
          "data-key": "csv-art-q",
          placeholder: t.csvArtSearch,
          value: c.articleQuery,
          style: { flex: "1 1 160px", minHeight: "38px" },
          onInput: (ev) => {
            c.articleQuery = ev.target.value;
            this._render();
          },
        })
      ),
      h(
        "div",
        { className: "csv-list", "data-scroll": "csvarticles" },
        shown.map((a) => {
          const others = a.variants.filter((v) => v !== a.name);
          return h(
            "label",
            { className: "csv-art-row" },
            h("input", {
              type: "checkbox",
              checked: !c.excluded.has(a.key),
              onChange: (ev) => {
                if (ev.target.checked) c.excluded.delete(a.key);
                else c.excluded.add(a.key);
                this._csvSchedulePreview();
                this._render();
              },
            }),
            h(
              "div",
              { className: "csv-art-main" },
              h(
                "div",
                { className: "item-title-line" },
                h("strong", null, a.name),
                h("span", { className: `badge ${a.known ? "badge-ok" : "badge-learning"}` }, a.known ? t.csvArtKnown : t.csvArtNew),
                a.suggest_exclude ? h("span", { className: "badge badge-muted" }, t.csvArtSuggested) : null
              ),
              h(
                "div",
                { className: "csv-art-meta" },
                `${a.count}× · ${fmtLocalDate(a.date_from, isDe)} – ${fmtLocalDate(a.date_to, isDe)}`
              ),
              others.length ? h("div", { className: "csv-art-meta" }, t.csvArtAlso(others.join(" · "))) : null,
              a.variant_words?.length
                ? h("div", { className: "csv-art-meta" }, t.csvArtIgnored(a.variant_words.join(", ")))
                : null
            )
          );
        }),
        matches.length > shown.length
          ? h("div", { className: "csv-art-meta", style: { padding: "8px 10px" } }, t.csvArtMore(matches.length - shown.length))
          : null
      ),
      prev.articles_total > all.length
        ? h("div", { className: "csv-note" }, t.csvArtTruncated(all.length, prev.articles_total))
        : null
    );
  }

  _renderCsvResult(st, t, isDe) {
    const c = this._csv;
    const r = c.result || {};
    const closeBtn = h(
      "button",
      { className: "btn", type: "button", onClick: () => this._csvClose() },
      t.csvClose
    );
    if (c.undone) {
      return [
        h("div", { className: "csv-msg csv-msg-ok" }, t.csvUndone),
        h("div", { className: "csv-footer" }, closeBtn),
      ];
    }
    const cell = (value, label) =>
      h("div", { className: "stat-cell" }, label, h("strong", null, String(value)));
    const statusChips = Object.entries(r.outcome || {})
      .sort((a, b) => b[1] - a[1])
      .map(([status, n]) =>
        h(
          "span",
          {
            className: `badge ${
              status === "suggested"
                ? "badge-duesoon"
                : status === "ok"
                  ? "badge-ok"
                  : status === "learning"
                    ? "badge-learning"
                    : "badge-muted"
            }`,
          },
          `${n}× ${t.csvStatusLabels[status] || status}`
        )
      );
    const skipChips = Object.entries(r.skipped || {}).map(([reason, n]) =>
      h("span", { className: "badge badge-overdue" }, `${n}× ${t.csvReasons[reason] || reason}`)
    );
    const hintChips = [];
    if (r.hints?.unit) hintChips.push(h("span", { className: "badge badge-duesoon" }, t.csvHintUnit(r.hints.unit)));
    if (r.hints?.qty_unreadable) hintChips.push(h("span", { className: "badge badge-duesoon" }, t.csvHintQty(r.hints.qty_unreadable)));
    const agents = Array.isArray(st?.ai_agents) ? st.ai_agents : [];
    const hasNew = Number(r.new_articles) > 0;
    return [
      h("h3", { style: { margin: "4px 0", fontSize: "16px" } }, `✅ ${t.csvResultTitle}`),
      r.imported
        ? null
        : h("div", { className: "csv-msg csv-msg-warn" }, t.csvResultNone),
      h(
        "div",
        { className: "csv-result-grid" },
        cell(r.imported || 0, t.csvResImported),
        cell(r.new_articles || 0, t.csvResNew),
        cell(r.duplicates || 0, t.csvResDup),
        cell(r.skipped_total || 0, t.csvResSkipped)
      ),
      r.date_from
        ? h("div", { className: "csv-note" }, t.csvRange(fmtLocalDate(r.date_from, isDe), fmtLocalDate(r.date_to, isDe)))
        : null,
      statusChips.length
        ? [h("div", { className: "csv-note", style: { marginTop: "8px" } }, t.csvResStatusTitle), h("div", { className: "csv-chips" }, statusChips)]
        : null,
      skipChips.length
        ? [h("div", { className: "csv-note", style: { marginTop: "8px" } }, t.csvResSkippedTitle), h("div", { className: "csv-chips" }, skipChips)]
        : null,
      hintChips.length
        ? [h("div", { className: "csv-note", style: { marginTop: "8px" } }, t.csvResHintsTitle), h("div", { className: "csv-chips" }, hintChips)]
        : null,
      hasNew ? h("div", { className: "csv-msg csv-msg-warn" }, t.csvNewArtHint) : null,
      h(
        "div",
        { className: "csv-result-actions" },
        hasNew && (r.new_keys || []).length
          ? h(
              "button",
              { className: "btn btn-primary", type: "button", onClick: () => this._csvGoMerge(r.new_keys) },
              t.csvGoMerge
            )
          : null,
        hasNew && agents.length
          ? h("button", { className: "btn", type: "button", onClick: () => this._csvGoAi() }, t.csvGoAi)
          : null,
        r.import_id
          ? h(
              "button",
              {
                className: "btn btn-danger",
                type: "button",
                onClick: () => this._csvUndo(r.import_id, r.imported),
              },
              t.csvUndo
            )
          : null
      ),
      h("div", { className: "csv-footer" }, closeBtn),
    ];
  }

  _renderCsvHistory(st, t, isDe) {
    const imports = st?.csv_imports || [];
    if (!imports.length) return null;
    const isAdmin = Boolean(st?.is_admin);
    const month = (iso) => {
      const m = String(iso || "").match(/^(\d{4})-(\d{2})/);
      return m ? `${m[2]}/${m[1]}` : "";
    };
    return h(
      "div",
      { style: { marginBottom: "12px" } },
      h("h3", { style: { margin: "0 0 8px", fontSize: "14px" } }, t.csvHistTitle),
      imports.map((rec) => {
        const a = month(rec.date_from);
        const b = month(rec.date_to);
        const range = a && b ? (a === b ? a : `${a}–${b}`) : "";
        return h(
          "div",
          { className: "hist-csv-row" },
          h(
            "span",
            null,
            t.csvHistLine(fmtLocalDate(String(rec.imported_at || "").slice(0, 10), isDe), rec.filename, rec.count, range)
          ),
          h(
            "button",
            {
              className: "btn btn-danger",
              type: "button",
              disabled: !isAdmin,
              onClick: () => this._csvUndo(rec.id, rec.count),
            },
            t.csvHistUndo
          )
        );
      })
    );
  }

  _renderVariantsBlock(fc, t) {
    // Names the user has merged are listed further down, where they can be separated.
    const merged = new Set(Object.values(fc.merged_names || {}).flat());
    const variants = (fc.raw_variants || []).filter((name) => !merged.has(name));
    if (variants.length < 2) return null;
    const notes = fc.variant_notes || {};
    return h(
      "div",
      { className: "variants-box" },
      h(
        "div",
        { className: "item-title-line" },
        h("strong", null, `${t.variantsTitle}:`),
        h("span", null, variants.join(" · ")),
        h("span", { className: "badge badge-learning" }, t.variantsAuto)
      ),
      Object.entries(notes)
        .filter(([name]) => !merged.has(name))
        .map(([name, words]) =>
        h("div", { className: "setting-desc" }, `„${name}“ – ${t.variantsIgnored(words.join(", "))}`)
      ),
      h("div", { className: "setting-desc", style: { marginTop: "4px" } }, t.variantsNote)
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
    const scrolls = {};
    this.shadowRoot?.querySelectorAll("[data-scroll]").forEach((el) => {
      scrolls[el.getAttribute("data-scroll")] = el.scrollTop;
    });
    const sideways = {};
    this.shadowRoot?.querySelectorAll("[data-scroll-x]").forEach((el) => {
      sideways[el.getAttribute("data-scroll-x")] = el.scrollLeft;
    });
    this._renderInner();
    this.shadowRoot?.querySelectorAll("[data-scroll-x]").forEach((el) => {
      const left = sideways[el.getAttribute("data-scroll-x")];
      if (left) el.scrollLeft = left;
    });
    this.shadowRoot?.querySelectorAll("[data-scroll]").forEach((el) => {
      const top = scrolls[el.getAttribute("data-scroll")];
      if (top) el.scrollTop = top;
    });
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
                this._resetNameCard();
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
            ? h(
                "span",
                null,
                h("span", { className: listSwitcher ? "wide-only" : "" }, `${st.title} · `),
                t.openCount(st.open_items_count || 0)
              )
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
      h(
        "div",
        { className: "topbar-right" },
        listSwitcher,
        statusBadge,
        // With data the demo entry lives in the settings; only demo mode (to exit)
        // and a still-empty list keep the prominent button up here.
        this._demoMode || !(st?.forecasts || []).length ? demoToggleBtn : null
      )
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
              h("span", { className: "wide-only" }, t.pushSelected),
              h("span", { className: "phone-only" }, t.addToListShort)
            ),
            h(
              "button",
              {
                className: "btn",
                type: "button",
                "aria-label": t.clearSelection,
                onClick: () => {
                  this._selectedKeys.clear();
                  this._render();
                },
              },
              h("span", { className: "wide-only" }, t.clearSelection),
              h("span", { className: "phone-only" }, "✕")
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
      this._renderCsvDialog(st, t, isDe),
      this._toastMsg ? h("div", { className: "toast" }, this._toastMsg) : null
    );
  }
}

if (!customElements.get("shopping-radar-panel")) {
  customElements.define("shopping-radar-panel", ShoppingRadarPanel);
}
