# Changelog

Alle nennenswerten Änderungen an **Einkaufsradar** werden hier und in den offiziellen GitHub-Releases dokumentiert, damit Home Assistant (Marketplace & Update-Dialog) das Changelog direkt beim Aktualisieren anzeigt.

## v0.1.2 (2026-12-20)

### Behoben (Fixed)
- **Seitenleisten-Panel:** Anzeige von `nullnullnull` am unteren Seitenrand behoben (optionale leere Bereiche wie Auswahlleiste, Detail-Dialog und Toast-Meldung wurden von `Element.replaceChildren(...)` als Textknoten gerendert).
- **Update-Changelog in Home Assistant:** Releases werden ab sofort als reguläre GitHub-Releases veröffentlicht (statt Pre-Release), sodass der Home-Assistant-Marketplace (`update.einkaufsradar_update`) Versionsnummern und vollständige Release Notes direkt im Update-Dialog von Home Assistant anzeigt.

## v0.1.1 (2026-12-20)

### Behoben & Verbessert
- **Panel-Eingabefelder:** Fokus, Cursor-Position und Formular-Entwürfe bleiben beim Tippen (Suche, Nachtragen, Umbenennen) sowie bei eingehenden Live-Updates erhalten; verworfene Dialog-Entwürfe werden beim Schließen zurückgesetzt.
- **Demo-Modus:** Übernimmt die tatsächliche Admin-Rolle (`is_admin`) des angemeldeten Home-Assistant-Nutzers.
- **Speicherschonung:** Unveränderte Cloud-Abgleiche (z. B. Todoist / Bring!) lösen keine unnötigen Schreibvorgänge nach `.storage` mehr aus; O(1)-Änderungsabgleich ohne JSON-Serialisierung im Event-Loop.
- **Ereigniserfassung:** `state_changed`-Events während eines laufenden `todo.get_items`-Abrufs lösen zuverlässig einen Nachlauf aus.
- **Setup & Repairs:** Automatische Todoist-Erkennung (`Automatisch` / `Ja` / `Nein`) im Config Flow; Repair-Hinweis beim Löschen einer überwachten `todo.*`-Liste inklusive automatischem Aufräumen beim Entfernen des Eintrags.

## v0.1.0 (2026-12-20)

### Erstveröffentlichung
- Passives Lernen von Kaufintervallen direkt aus bestehenden Home-Assistant-Einkaufs- und To-do-Listen (`todo.*`).
- Vollbild-Seitenleisten-Dashboard (`/einkaufsradar`) mit interaktiver Demo-Ansicht (`✨ Demo-Ansicht`), kompakte Lovelace-Teaser-Card (`custom:einkaufsradar-card`), 3 Sensoren und 4 Aktionen.
