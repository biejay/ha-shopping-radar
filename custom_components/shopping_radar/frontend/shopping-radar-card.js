/**
 * Shopping Radar Compact Lovelace Teaser Card (<shopping-radar-card>)
 *
 * Security & Performance:
 * - Zero dynamic innerHTML interpolation: all strings rendered via textContent.
 * - Subscribes to shopping_radar/subscribe on connect, unsubscribes on disconnect.
 * - Includes visual editor support via static getConfigForm() with config_entry selector.
 */

const CARD_STYLES = `
  :host {
    display: block;
  }
  ha-card {
    padding: 14px 16px;
  }
  .header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 10px;
  }
  .title-wrap {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .title {
    font-size: 16px;
    font-weight: 600;
    color: var(--primary-text-color);
  }
  .pill {
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 600;
    background: rgba(245, 158, 11, 0.16);
    color: var(--warning-color, #d97706);
  }
  .open-panel-btn {
    background: transparent;
    border: none;
    color: var(--primary-color, #0284c7);
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    padding: 4px 6px;
    font-family: inherit;
  }
  .rows {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 6px 0;
    border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.08));
  }
  .row-name {
    font-size: 14px;
    font-weight: 500;
    color: var(--primary-text-color);
  }
  .row-sub {
    font-size: 12px;
    color: var(--secondary-text-color, #6b7280);
  }
  .add-btn {
    background: var(--primary-color, #0284c7);
    color: var(--text-primary-color, #ffffff);
    border: none;
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    flex-shrink: 0;
    font-family: inherit;
  }
  .empty {
    font-size: 13px;
    color: var(--secondary-text-color, #6b7280);
    padding: 8px 0 2px;
  }
`;

function hc(tag, props, ...children) {
  const el = document.createElement(tag);
  if (props) {
    for (const [k, v] of Object.entries(props)) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "className") el.className = String(v);
      else if (k.startsWith("on") && typeof v === "function") {
        el.addEventListener(k.slice(2).toLowerCase(), v);
      } else {
        el.setAttribute(k, String(v));
      }
    }
  }
  const add = (ch) => {
    if (ch === null || ch === undefined || ch === false) return;
    if (Array.isArray(ch)) ch.forEach(add);
    else if (ch instanceof Node) el.appendChild(ch);
    else el.appendChild(document.createTextNode(String(ch)));
  };
  children.forEach(add);
  return el;
}

class ShoppingRadarCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._hass = null;
    this._config = { max_items: 5, include_due_soon: true };
    this._state = null;
    this._unsub = null;
    this._shellReady = false;
  }

  static getConfigForm() {
    return {
      schema: [
        {
          name: "entry_id",
          selector: { config_entry: { integration: "shopping_radar" } },
        },
        {
          name: "title",
          selector: { text: {} },
        },
        {
          name: "max_items",
          default: 5,
          selector: { number: { min: 1, max: 20, step: 1, mode: "slider" } },
        },
        {
          name: "include_due_soon",
          default: true,
          selector: { boolean: {} },
        },
      ],
    };
  }

  static getStubConfig() {
    return { max_items: 5, include_due_soon: true };
  }

  setConfig(config) {
    if (!config) throw new Error("Invalid configuration");
    this._config = {
      max_items: 5,
      include_due_soon: true,
      ...config,
    };
    if (this._hass) {
      this._fetchData();
    }
  }

  set hass(hass) {
    const first = !this._hass && Boolean(hass);
    this._hass = hass;
    if (!this._shellReady) {
      const style = document.createElement("style");
      style.textContent = CARD_STYLES;
      this._cardRoot = hc("ha-card");
      this.shadowRoot.replaceChildren(style, this._cardRoot);
      this._shellReady = true;
    }
    if (first) {
      this._subscribe();
      this._fetchData();
    }
  }

  connectedCallback() {
    if (this._hass && !this._unsub) {
      this._subscribe();
      this._fetchData();
    }
  }

  disconnectedCallback() {
    if (typeof this._unsub === "function") {
      this._unsub();
    }
    this._unsub = null;
  }

  getCardSize() {
    return 3;
  }

  async _subscribe() {
    if (!this._hass?.connection || this._unsub) return;
    try {
      this._unsub = await this._hass.connection.subscribeMessage(
        () => this._fetchData(),
        { type: "shopping_radar/subscribe" }
      );
    } catch (_e) {
      this._unsub = null;
    }
  }

  async _fetchData() {
    if (!this._hass) return;
    try {
      this._state = await this._hass.callWS({
        type: "shopping_radar/get_state",
        entry_id: this._config.entry_id || null,
      });
      this._render();
    } catch (_err) {
      this._state = null;
      this._render();
    }
  }

  _render() {
    if (!this._cardRoot) return;
    const isDe = String(this._hass?.language || "en").toLowerCase().startsWith("de");
    const defaultTitle = "Shopping Radar";
    const cardTitle = this._config.title || this._state?.title || defaultTitle;
    const openLabel = isDe ? "Vollansicht →" : "Full view →";

    const counts = this._state?.counts || {};
    const includeSoon = this._config.include_due_soon !== false;
    const maxItems = Math.max(1, Number(this._config.max_items || 5));

    // The same short list as in the panel, best first.
    const items = (this._state?.forecasts || [])
      .filter(
        (f) =>
          f.group === "suggested" && !f.on_open_list && (includeSoon || f.status === "overdue")
      )
      .sort((a, b) => a.suggestion_rank - b.suggestion_rank)
      .slice(0, maxItems);
    const total = (includeSoon ? counts.suggested : counts.overdue) || 0;

    const header = hc(
      "div",
      { className: "header" },
      hc(
        "div",
        { className: "title-wrap" },
        hc("span", { className: "title" }, cardTitle),
        total > 0 ? hc("span", { className: "pill" }, String(total)) : null
      ),
      hc(
        "button",
        {
          className: "open-panel-btn",
          type: "button",
          onClick: () => {
            window.history.pushState(null, "", "/shopping-radar");
            window.dispatchEvent(new CustomEvent("location-changed"));
          },
        },
        openLabel
      )
    );

    const body = items.length
      ? hc(
          "div",
          { className: "rows" },
          items.map((fc) => {
            const days = Math.abs(fc.days_until_due || 0);
            const due =
              fc.status === "erratic"
                ? isDe
                  ? "Unregelmäßig"
                  : "Irregular"
                : fc.days_until_due === 0
                  ? isDe
                    ? "Heute fällig"
                    : "Due today"
                  : fc.days_until_due < 0
                    ? isDe
                      ? `${days} ${days === 1 ? "Tag" : "Tage"} überfällig`
                      : `${days} ${days === 1 ? "day" : "days"} overdue`
                    : isDe
                      ? `In ${days} ${days === 1 ? "Tag" : "Tagen"} fällig`
                      : `Due in ${days} ${days === 1 ? "day" : "days"}`;
            const cycle = Math.round(fc.effective_cycle || 0);
            const sub = `${due} · ${isDe ? `alle ${cycle} Tage` : `every ${cycle} days`}`;

            return hc(
              "div",
              { className: "row" },
              hc(
                "div",
                null,
                hc("div", { className: "row-name" }, fc.display_name),
                hc("div", { className: "row-sub" }, sub)
              ),
              hc(
                "button",
                {
                  className: "add-btn",
                  type: "button",
                  onClick: async () => {
                    if (!this._state?.selected_entry_id) return;
                    await this._hass.callWS({
                      type: "shopping_radar/add_to_list",
                      entry_id: this._state.selected_entry_id,
                      item_keys: [fc.item_key],
                    });
                  },
                },
                "+"
              )
            );
          })
        )
      : hc(
          "div",
          { className: "empty" },
          isDe ? "Keine offenen Kaufvorschläge." : "No due shopping suggestions."
        );

    this._cardRoot.replaceChildren(header, body);
  }
}

if (!customElements.get("shopping-radar-card")) {
  customElements.define("shopping-radar-card", ShoppingRadarCard);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "shopping-radar-card")) {
  window.customCards.push({
    type: "shopping-radar-card",
    name: "Shopping Radar",
    description: "Compact shopping suggestions card with link to full sidebar radar.",
    preview: true,
  });
}
