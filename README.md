# Einkaufsradar (Smart Shopping Forecast for Home Assistant)

[![Marketplace / HACS Custom](https://img.shields.io/badge/Home%20Assistant-Marketplace%20%2F%20HACS-41BDF5.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=biejay&repository=ha-einkaufsradar&category=integration)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**Einkaufsradar** (*Shopping Radar*) passively learns how often you buy your everyday groceries and household staples simply from **checking off items on your existing Home Assistant shopping / to-do list (`todo.*`)**—with zero barcode scanning, zero stock bookkeeping, and zero external receipt imports.

It ships with a **full-screen sidebar dashboard** (`/einkaufsradar`) for comfortable planning on desktop and the Home Assistant Companion App, plus an optional **compact Lovelace teaser card** (`custom:einkaufsradar-card`) and lean scalar sensors for automations.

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

### Installation (Home Assistant 2026.11+ Marketplace & HACS 2026.3+)
1. Open **Settings → Marketplace** (or **HACS** on Home Assistant 2026.3–2026.10).
2. Add custom repository `https://github.com/biejay/ha-einkaufsradar` (Category: **Integration**) and click **Download**.
3. **Restart Home Assistant**.
4. Go to **Settings → Devices & Services → Add Integration → Einkaufsradar** and select your `todo.*` shopping list.
5. Open **Einkaufsradar** directly from the left Home Assistant sidebar!

### To-Do Provider Compatibility
| Provider | Check-Off Behavior | Setup Note |
|---|---|---|
| **Local To-Do / Shopping List / Bring! / CalDAV** | Transitions `needs_action` → `completed` | Works out of the box (default mode). |
| **Todoist** *(or lists with instant auto-clear)* | Checked-off items disappear from `todo.get_items` | Enable **"Disappearing open items count as purchased"** during setup or in Options. Multi-item cloud polls are grouped into a batch with 1-click batch undo. |
| **Community `todo` integrations** *(e.g. Google Keep)* | Standard `todo` entity transitions | Works automatically depending on whether completed items remain visible. |

> **Note on List-Only Tracking (Selection Bias):** Because Einkaufsradar observes your shopping list, spontaneous off-list purchases at the store are not seen automatically and can make a product's estimated cycle appear longer. You can log spontaneous buys anytime via **History → Record manual purchase** in the sidebar panel.

---

## Deutsche Anleitung

### Was macht Einkaufsradar?
**Einkaufsradar** erweitert jede bestehende Home-Assistant-Einkaufsliste (`todo.*`) um eine intelligente, komplett wartungsfreie Kaufintervall-Prognose:
1. **Einfach wie gewohnt einkaufen**: Wenn du auf deiner Einkaufsliste einen Artikel abhakst, erkennt Einkaufsradar den Einkauf automatisch.
2. **Statistische Fälligkeits-Prognose**: Aus den Abständen berechnet Einkaufsradar ausreißer-robust (Median, IQR-Streuungsfilter, Mengenfaktor bei `2x`, Schutz für Langzyklus-Artikel wie Waschmittel oder Spülmaschinensalz), wann ein Produkt wieder gebraucht wird.
3. **Komfortables Vollbild-Dashboard in der Seitenleiste**: Über **📡 Einkaufsradar** in der linken Home-Assistant-Seitenleiste siehst du überfällige und bald fällige Vorschläge mit farbigen Zyklus-Balken, kannst mehrere Vorschläge auf einmal auf die Einkaufsliste setzen, Vorschläge per **Snooze (`+3d` / `+7d`)** pausieren (falls noch Vorrat im Schrank ist) und Schreibweisen zusammenführen.
4. **Neuer Reiter „⚙️ Einstellungen“ mit Backup, Quellen-Zusatz & lokaler KI**:
   - **JSON-Export & -Import**: Alle gelernten Käufe, Aliase und Artikel-Einstellungen bequem als JSON-Backup sichern oder wiederherstellen.
   - **Zusatz „(von Einkaufsradar)“**: Auf Wunsch hängt Einkaufsradar beim Setzen auf die Einkaufsliste automatisch `(von Einkaufsradar)` an den Artikelnamen an – und erkennt ihn beim späteren Abhaken trotzdem duplikatfrei als denselben Artikel.
   - **🤖 Lokale KI (z. B. Ollama über Home Assistant)**: Über jede in Home Assistant verknüpfte `ai_task.*`- oder `conversation.*`-Entität kannst du deine Produktliste bei Bedarf auf Tippfehler, Abkürzungen und Synonyme prüfen und Vorschläge mit einem Klick zusammenführen.
   - **✨ Demo-Ansicht**: Neue Nutzer können jederzeit interaktiv mit realistischen Beispieldaten (inklusive KI-Vorschlag und Einstellungen) ausprobieren, wie das Dashboard nach einigen Wochen Nutzung aussieht – komplett ohne die eigene Datenbank oder Einkaufsliste zu verändern.

### Installation über den Home Assistant Marketplace
1. Öffne in Home Assistant **Einstellungen → Marketplace** (bzw. **HACS** unter HA 2026.3–2026.10).
2. Füge das GitHub-Repository `https://github.com/biejay/ha-einkaufsradar` hinzu und lade **Einkaufsradar** herunter.
3. Starte **Home Assistant neu**.
4. Wähle unter **Einstellungen → Geräte & Dienste → Integration hinzufügen → Einkaufsradar** deine Einkaufsliste (`todo.*`) aus (für mehrere Listen wie *Supermarkt* und *Drogerie* einfach einen weiteren Eintrag anlegen – das Seitenleisten-Panel zeigt dann oben automatisch einen Listen-Umschalter).
5. Optional: Füge auf deinem normalen Übersichtsdashboard die mitgelieferte Karte **`Einkaufsradar`** (`custom:einkaufsradar-card`) über den visuellen Karten-Editor hinzu.

### Sensoren & Aktionen für Automationen
Pro verknüpfter Einkaufsliste legt Einkaufsradar drei schlanke Zähler-Sensoren an (ohne aufgeblähte Attribute in der Recorder-Datenbank):
- `sensor.<liste>_overdue_items` – Anzahl aktuell überfälliger Vorschläge (die noch nicht offen auf der Liste stehen)
- `sensor.<liste>_due_soon_items` – Anzahl heute / bald fälliger Vorschläge
- `sensor.<liste>_tracked_products` – Anzahl aktiv gelernter Produkte

Verfügbare Aktionen (Services):
- `einkaufsradar.add_to_list` – Einzelnes Produkt mit Duplikatschutz auf die Einkaufsliste setzen
- `einkaufsradar.push_due_items` – Alle fälligen Vorschläge (gefiltert nach Umfang und Mindest-Konfidenz) eintragen
- `einkaufsradar.snooze_item` – Produktvorschlag für `N` Tage pausieren (`0` hebt die Pause auf)
- `einkaufsradar.record_purchase` – Spontankauf manuell nachtragen

> **Transparenzhinweis zur Datenbasis:** Da Einkaufsradar passiv aus deiner Einkaufsliste lernt, werden spontane Einkäufe im Laden, die vorher nicht auf der Liste standen, nicht automatisch erfasst (dadurch kann der geschätzte Zyklus länger ausfallen). Über **Verlauf → Kauf manuell nachtragen** kannst du solche Käufe jederzeit mit einem Klick ergänzen.

## License
MIT – see [LICENSE](LICENSE).
