# Shopping Radar (Smart Shopping Forecast for Home Assistant)

[![Marketplace / HACS Custom](https://img.shields.io/badge/Home%20Assistant-Marketplace%20%2F%20HACS-41BDF5.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=biejay&repository=ha-shopping-radar&category=integration)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**Shopping Radar** passively learns how often you buy your everyday groceries and household staples simply from **checking off items on your existing Home Assistant shopping / to-do list (`todo.*`)**—with zero barcode scanning and zero stock bookkeeping. Optionally, you can import old shopping lists or receipt exports from any CSV file (see below).

It ships with a **full-screen sidebar dashboard** (`/shopping-radar`) for comfortable planning on desktop and the Home Assistant Companion App, plus an optional **compact Lovelace teaser card** (`custom:shopping-radar-card`), sensors and a response action for automations.

---

## English Overview

### Key Features
- **Zero-Friction Learning**: Keep using your favorite `todo.*` list (*Local To-Do*, *Shopping List*, *Bring!*, *CalDAV*, *Todoist*, etc.). Every checked-off item automatically records a purchase timestamp.
- **Outlier-Resistant Cycle Math**: Uses median intervals, an `IQR / Median` spread filter to ignore erratic impulse buys, damped quantity stretching (e.g. `2x Milk` shifts the next due date forward), cycle-proportional due-soon windows, and long-cycle support for 60–120+ day household goods (detergent, dishwasher salt).
- **Cold-Start Friendly**:
  - **1st purchase**: Immediately visible under *Learning (1/2)* (one-off items automatically archive after 60 days).
  - **2nd purchase**: *Early trend* preview (clamped to ≥ 2 days, capped at *Due soon*, never triggers false overdue spam).
  - **3+ / 4+ / 8+ purchase days**: *Low*, *Medium*, and *High* confidence tiers.
- **Unified DE/EN Plural & Quantity Matching**: Understands `Gurke`/`Gurken`, `Ei`/`Eier`, `Tomato`/`Tomatoes`, `2x Milk`, `2 Milk`, `Milk (2)`, and Bring! `description` quantities while keeping `Vegane Butter` ≠ `Butter` and `Brot hell` ≠ `Brot dunkel` strictly separate.
- **Full-Screen Sidebar Panel + Compact Card**: Visual cycle progress bars, multi-select bulk push to shopping list, `+3d` / `+7d` snooze ("still in stock"), 10-minute accidental check-off undo, 1-click batch undo, manual off-list purchase entry, product merge (aliases), a dedicated **⚙️ Settings** tab (with optional `(from Shopping Radar)` item suffix, JSON backup export/import, and **on-demand Local AI product grouping** via Home Assistant `ai_task.*` / `conversation.*` entities like Ollama), and a **1-click interactive Demo Preview Mode** (`✨ Demo preview`).
- **CSV Import with Column Selection**: Under *Settings → CSV import* upload any CSV (old shopping lists, receipt exports). Pick the date, article and optional quantity column (plus an optional filter column such as store), check the preview with skipped rows highlighted in red, deselect articles like deposit or bags, and import. Purchases are **added** to the selected list, never replaced; same article on the same day is skipped as a duplicate; the whole import can be undone in one click. Handles `;`/`,`/tab, UTF-8 and Windows-1252, many date formats and the column mapping is remembered. Admin only; `.xlsx` must be saved as CSV first.
- **Long Pauses Ignored**: Very long gaps between purchases (e.g. a product not bought for a year) are excluded when learning the cycle (option *Ignore long pauses*, on by default).
- **Visible Auto-Merging**: Spellings that are combined automatically (e.g. `Bio Bananen` → `Bananen`) are now shown in item details, after manual entry, in the history and in the AI check.
- **AI Scan of Large Lists in Rounds**: Long lists (e.g. after a receipt import) are first reduced to groups of similar names (receipt abbreviations, cut-off names, typos, compound words), which go to the local AI in rounds of up to 50 products with live progress. Different varieties (vegan, lactose-free, fat level, flavour, article numbers) are never suggested, whatever the AI says.

- **Short List of Suggestions**: What you bought most often in the last four months comes first, plus whatever is due within a week. Products bought only twice wait under *Still unsure*; what you left out on four shopping trips moves to *Left out lately* until you buy it again.
- **Assign Names on Your List**: Receipts often use other names than your list. If a new name on the list looks like a known product, the panel asks once (*"New on your list: Butter. Is this the same as: Farmhouse Salted Butter?"*). One tap, and the purchases count together under the name you use. A purchase that is both on a receipt and checked off on the list counts once.

### Suggestions in Automations
Each list gets four sensors (suggestions, overdue items, items due soon, tracked products). The suggestions sensor also carries the product names in its `products` attribute, best first; the Recorder does not store them. The action `shopping_radar.get_suggestions` returns the same list with due dates, for example for a message before you go shopping:

```yaml
alias: Probably missing
triggers:
  - trigger: time
    at: "16:00:00"
conditions:
  - condition: time
    weekday: [fri]
actions:
  - action: shopping_radar.get_suggestions
    data:
      limit: 10
    response_variable: radar
  - condition: template
    value_template: "{{ radar.total > 0 }}"
  - action: notify.mobile_app_your_phone
    data:
      title: Probably missing
      message: "{{ radar.names | join(', ') }}"
      data:
        url: /shopping-radar # iPhone: a tap opens the panel
        clickAction: /shopping-radar # Android
```

### Installation (Home Assistant 2026.11+ Marketplace & HACS 2026.3+)
1. Open **Settings → Marketplace** (or **HACS** on Home Assistant 2026.3–2026.10).
2. Add custom repository `https://github.com/biejay/ha-shopping-radar` (Category: **Integration**) and click **Download**.
3. **Restart Home Assistant**.
4. Go to **Settings → Devices & Services → Add Integration → Shopping Radar** and select your `todo.*` shopping list.
5. Open **Shopping Radar** directly from the left Home Assistant sidebar!

### To-Do Provider Compatibility
| Provider | Check-Off Behavior | Setup Note |
|---|---|---|
| **Local To-Do / Shopping List / Bring! / CalDAV** | Transitions `needs_action` → `completed` | Works out of the box (default mode). |
| **Todoist** *(or lists with instant auto-clear)* | Checked-off items disappear from `todo.get_items` | Automatic Todoist detection during setup (or toggle in **⚙️ Settings**). Multi-item cloud polls are grouped into a batch with 1-click batch undo. |
| **Community `todo` integrations** *(e.g. Google Keep)* | Standard `todo` entity transitions | Works automatically depending on whether completed items remain visible. |

> **Note on List-Only Tracking (Selection Bias):** Because Shopping Radar observes your shopping list, spontaneous off-list purchases at the store are not seen automatically and can make a product's estimated cycle appear longer. You can log spontaneous buys anytime via **History → Record manual purchase** in the sidebar panel.

---

## Deutsche Anleitung

### Was macht Shopping Radar?
**Shopping Radar** erweitert jede bestehende Home-Assistant-Einkaufsliste (`todo.*`) um eine intelligente, komplett wartungsfreie Kaufintervall-Prognose:
1. **Einfach wie gewohnt einkaufen**: Wenn du auf deiner Einkaufsliste einen Artikel abhakst, erkennt Shopping Radar den Einkauf automatisch.
2. **Statistische Fälligkeits-Prognose**: Aus den Abständen berechnet Shopping Radar ausreißer-robust (Median, IQR-Streuungsfilter, Mengenfaktor bei `2x`, Schutz für Langzyklus-Artikel wie Waschmittel oder Spülmaschinensalz), wann ein Produkt wieder gebraucht wird.
3. **Komfortables Vollbild-Dashboard in der Seitenleiste**: Über **📡 Shopping Radar** in der linken Home-Assistant-Seitenleiste siehst du, was als Nächstes fehlt, das Wichtigste zuerst, kannst mehrere Vorschläge auf einmal auf die Einkaufsliste setzen, Vorschläge per **Snooze (`+3d` / `+7d`)** pausieren (falls noch Vorrat im Schrank ist) und Schreibweisen zusammenführen.
4. **Reiter „⚙️ Einstellungen“ mit Backup, Quellen-Zusatz & lokaler KI**:
   - **JSON-Export & -Import**: Alle gelernten Käufe, Aliase und Artikel-Einstellungen bequem als JSON-Backup sichern oder wiederherstellen.
   - **Zusatz „(von Shopping Radar)“**: Auf Wunsch hängt Shopping Radar beim Setzen auf die Einkaufsliste automatisch `(von Shopping Radar)` an den Artikelnamen an – und erkennt ihn beim späteren Abhaken trotzdem duplikatfrei als denselben Artikel.
   - **🤖 Lokale KI (z. B. Ollama über Home Assistant)**: Über jede in Home Assistant verknüpfte `ai_task.*`- oder `conversation.*`-Entität kannst du deine Produktliste bei Bedarf auf Tippfehler, Abkürzungen und Synonyme prüfen und Vorschläge mit einem Klick zusammenführen. Bei großen Listen (z. B. nach einem Kassenbon-Import) sucht Shopping Radar zuerst Produkte mit ähnlichen Namen und gibt sie der KI in Runden; verschiedene Sorten (vegan, Fettstufe, Geschmack) werden nie vorgeschlagen.
   - **✨ Demo-Ansicht**: Neue Nutzer können jederzeit interaktiv mit realistischen Beispieldaten (inklusive KI-Vorschlag und Einstellungen) ausprobieren, wie das Dashboard nach einigen Wochen Nutzung aussieht – komplett ohne die eigene Datenbank oder Einkaufsliste zu verändern.
5. **CSV-Import mit Spaltenauswahl** (⚙️ Einstellungen → CSV-Import): Lade eine beliebige CSV (alte Einkaufslisten, Kassenbon-Exporte) hoch und wähle Datum-, Artikel- und optional Mengen-Spalte (plus optional eine Filter-Spalte, z. B. Geschäft). Die Vorschau zeigt übersprungene Zeilen rot mit Grund; Artikel wie Pfand oder Tragetasche kannst du abwählen. Käufe werden der gewählten Liste **hinzugefügt** (nie ersetzt), gleicher Artikel am selben Tag gilt als Duplikat, und der ganze Import lässt sich mit einem Klick rückgängig machen. Unterstützt `;`, `,` und Tabulator, UTF-8 und Windows-1252; die Zuordnung wird gemerkt. Nur für Admins; `.xlsx` bitte zuerst als CSV speichern.
6. **Lange Pausen ignorieren**: Sehr lange Lücken zwischen zwei Käufen (z. B. ein Jahr nicht gekauft) fließen nicht in den gelernten Zyklus ein (Option, standardmäßig an).
7. **Automatisches Zusammenfassen sichtbar**: Schreibweisen wie `Bio Bananen` und `Bananen` werden automatisch zusammengezählt – das siehst du jetzt in den Produktdetails, nach dem manuellen Nachtragen, im Verlauf und bei der KI-Prüfung.

8. **Kurze Vorschlagsliste**: Oben steht, was du in den letzten vier Monaten am häufigsten gekauft hast und was spätestens in einer Woche fällig wird. Erst zweimal gekaufte Produkte warten unter „Noch unsicher“. Was du bei vier Einkäufen ausgelassen hast, steht unter „Länger ausgelassen“, bis du es wieder kaufst.
9. **Namen auf der Liste zuordnen**: Auf dem Kassenbon heißt vieles anders als auf der Liste. Ähnelt ein neuer Name einem bekannten Produkt, fragt das Panel einmal nach („Neu auf deiner Liste: Butter. Ist das dasselbe wie: Hofgut Markenbutter?“). Ein Tipp, und die Käufe zählen zusammen unter dem Namen, den du benutzt. Steht ein Kauf auf dem Kassenbon und ist auch auf der Liste abgehakt, zählt er nur einmal.

### Installation über den Home Assistant Marketplace
1. Öffne in Home Assistant **Einstellungen → Marketplace** (bzw. **HACS** unter HA 2026.3–2026.10).
2. Füge das GitHub-Repository `https://github.com/biejay/ha-shopping-radar` hinzu und lade **Shopping Radar** herunter.
3. Starte **Home Assistant neu**.
4. Wähle unter **Einstellungen → Geräte & Dienste → Integration hinzufügen → Shopping Radar** deine Einkaufsliste (`todo.*`) aus (für mehrere Listen wie *Supermarkt* und *Drogerie* einfach einen weiteren Eintrag anlegen – das Seitenleisten-Panel zeigt dann oben automatisch einen Listen-Umschalter).
5. Optional: Füge auf deinem normalen Übersichtsdashboard die mitgelieferte Karte **`Shopping Radar`** (`custom:shopping-radar-card`) über den visuellen Karten-Editor hinzu.

### Sensoren & Aktionen für Automationen
Pro verknüpfter Einkaufsliste legt Shopping Radar vier Sensoren an. Was schon auf der Liste steht, zählt bei den ersten drei nicht mit:
- **Vorschläge** – Anzahl der Vorschläge; das Attribut `products` enthält die Produktnamen, das Wichtigste zuerst (landet nicht in der Recorder-Datenbank)
- **Überfällige Artikel** – wie viele der Vorschläge überfällig sind
- **Bald fällige Artikel** – wie viele der Vorschläge heute oder bald fällig sind
- **Gelernte Produkte** – Anzahl aktiv gelernter Produkte

Verfügbare Aktionen (Services):
- `shopping_radar.get_suggestions` – Vorschläge mit Namen und Fälligkeit zurückgeben, zum Beispiel für eine Nachricht aufs Handy
- `shopping_radar.add_to_list` – Einzelnes Produkt mit Duplikatschutz auf die Einkaufsliste setzen
- `shopping_radar.push_due_items` – Alle fälligen Vorschläge (gefiltert nach Umfang und Mindest-Konfidenz) eintragen
- `shopping_radar.snooze_item` – Produktvorschlag für `N` Tage pausieren (`0` hebt die Pause auf)
- `shopping_radar.record_purchase` – Spontankauf manuell nachtragen

Beispiel: freitags um 16 Uhr eine Nachricht mit dem, was vermutlich fehlt.

```yaml
alias: Das fehlt vermutlich
triggers:
  - trigger: time
    at: "16:00:00"
conditions:
  - condition: time
    weekday: [fri]
actions:
  - action: shopping_radar.get_suggestions
    data:
      limit: 10
    response_variable: radar
  - condition: template
    value_template: "{{ radar.total > 0 }}"
  - action: notify.mobile_app_dein_handy
    data:
      title: Das fehlt vermutlich
      message: "{{ radar.names | join(', ') }}"
      data:
        url: /shopping-radar # iPhone: Antippen öffnet das Panel
        clickAction: /shopping-radar # Android
```

> **Transparenzhinweis zur Datenbasis:** Da Shopping Radar passiv aus deiner Einkaufsliste lernt, werden spontane Einkäufe im Laden, die vorher nicht auf der Liste standen, nicht automatisch erfasst (dadurch kann der geschätzte Zyklus länger ausfallen). Über **Verlauf → Kauf manuell nachtragen** kannst du solche Käufe jederzeit mit einem Klick ergänzen.

## License
MIT – see [LICENSE](LICENSE).
