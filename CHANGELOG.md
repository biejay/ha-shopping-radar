# Changelog

Alle nennenswerten Änderungen an **Shopping Radar** werden hier und in den offiziellen GitHub-Releases dokumentiert, damit Home Assistant (Marketplace & Update-Dialog) das Changelog direkt beim Aktualisieren anzeigt.

## v0.6.0 (2026-12-24)

### Neu (Added)
- **Namen auf der Einkaufsliste zuordnen:** Auf dem Kassenbon heißt vieles anders als auf der Liste. Ähnelt ein Name auf deiner Liste einem bekannten Produkt, fragt Shopping Radar jetzt bei den Vorschlägen nach: „Neu auf deiner Liste: Butter. Ist das dasselbe wie: Hofgut Markenbutter?“ Ein Tipp genügt, dann zählen die Käufe zusammen, und das Produkt heißt wie auf deiner Liste. Es können auch mehrere Produkte dazugehören, du kannst selbst eines suchen oder „Eigenes Produkt“ wählen. Jede Antwort lässt sich zurücknehmen. Nur für Admins.
- **Produktnamen für Automationen:** Der neue Sensor „Vorschläge“ zeigt die Anzahl und in den Attributen die Namen, das Wichtigste zuerst. Die neue Aktion `shopping_radar.get_suggestions` gibt dieselbe Liste mit Fälligkeit zurück. Damit geht zum Beispiel eine Nachricht aufs Handy, bevor du einkaufen fährst. Ein fertiges Beispiel steht in der README.
- In den Produktdetails steht jetzt, wie oft du etwas in den letzten vier Monaten gekauft hast. Bei fälligen Produkten, die nicht vorgeschlagen werden, steht dort auch der Grund.
- Die Suche findet umbenannte Produkte auch unter ihrem ursprünglichen Namen.

### Geändert (Changed)
- **Kürzere Vorschlagsliste mit dem Wichtigsten oben:** Zuerst kommt, was du in den letzten vier Monaten am häufigsten gekauft hast, egal ob schon überfällig oder erst bald fällig. Neu dabei ist, was spätestens in einer Woche fällig wird. Erst zweimal gekaufte Produkte stehen darunter aufklappbar unter „Noch unsicher“. Was seit der Fälligkeit bei vier Einkäufen nicht mitgenommen wurde, steht unter „Länger ausgelassen“, bis du es wieder kaufst.
- **Zähler, Dashboard-Karte und automatisches Hinzufügen richten sich nach dieser kürzeren Liste.** Die Sensoren für überfällige und bald fällige Artikel zeigen deshalb kleinere Zahlen als bisher. Falls eine Automation auf eine bestimmte Zahl wartet, bitte anpassen.
- **Bessere Handy-Ansicht:** Die vier Zähler stehen klein nebeneinander, Vorschläge brauchen nur noch zwei Zeilen. So passen viel mehr davon auf den ersten Bildschirm.
- **Ausgeblendete KI-Vorschläge bleiben ausgeblendet**, auch bei der nächsten Prüfung und nach einem Neustart. Die Karte zeigt, wie viele es sind, und holt sie auf Wunsch zurück.

### Behoben (Fixed)
- **Umbenannte Produkte werden auf der Liste erkannt.** Hieß ein Produkt bei dir „Milch“, erkannte Shopping Radar den Eintrag „Milch“ auf der Einkaufsliste nicht und legte beim Abhaken ein neues Produkt an. Jetzt gehört der Name zum Produkt. Bereits vergebene Namen werden beim ersten Start einmalig übernommen. Tragen zwei Produkte denselben Namen, fragt das Panel, ob sie zusammengehören.
- **Käufe zählen nicht mehr doppelt**, wenn du etwas auf der Liste abhakst und später den Kassenbon dazu importierst. Liegen beide höchstens zwei Tage auseinander, gilt das als ein Kauf.
- **Keine Abfrage-Schleife mehr:** Manche Listen melden nach jeder Abfrage ihren Zustand neu. Dort konnte ein einziges Abhaken Tausende Abfragen auslösen und Home Assistant so lange anhalten. Listen aus Google Keep, Bring!, Todoist, Google Tasks und die eigenen Listen von Home Assistant waren nicht betroffen.
- „In 0 Tagen fällig“ stand bei manchen Produkten, bei denen „Erste Tendenz“ stehen müsste.
- Die Status „erratic“, „inactive“ und „one_off“ waren im Panel nicht übersetzt.
- Selbst zusammengeführte Namen galten in den Details als „automatisch zusammengefasst“.
- Die Produktdetails springen nach dem Speichern nicht mehr nach oben. Was ein neuer Name bewirkt, steht direkt unter dem Feld.
- Der Abgleich mit der Einkaufsliste braucht bei vielen Produkten deutlich weniger Rechenzeit.

## v0.5.1 (2026-12-21)

### Geändert (Changed)
- **Sortierung der Produkte wie im Einkaufsradar:** Innerhalb jeder Statusgruppe (überfällig, bald fällig, …) stehen jetzt die am häufigsten gekauften Produkte oben, bei gleicher Häufigkeit das mit dem gleichmäßigsten Kaufrhythmus (Präzision), danach erst die Fälligkeit. Bisher entschied die Fälligkeit zuerst.
- **Demo-Ansicht in den Einstellungen:** Der Button steht nicht mehr oben auf der Startseite, sobald Daten vorhanden sind, sondern unten in den Einstellungen. Bei noch leerer Liste bleibt er wie gewohnt oben (und im Demo-Modus zum Beenden).
- **KI-Vorschläge eindeutiger dargestellt:** Statt „A → in B zusammenführen“ steht jetzt „Diese beiden Produkte zu einem zusammenführen: [A] + [B]“ und darunter ein Eingabefeld für den Namen des Ergebnisses. Es ist mit dem KI-Vorschlag (sonst dem Namen des Ziel-Produkts) vorbelegt und lässt sich vor dem Zusammenführen frei ändern. So sieht man, dass beide Produkte unter diesem Namen weiterlaufen und nicht A in B verschwindet.
- **Mehrfachauswahl in der Vorschlagsliste:** Sobald ein Produkt angehakt ist, wählt ein Klick irgendwo auf eine Zeile (auch auf den Namen) es aus bzw. ab, man muss nicht mehr die kleine Checkbox treffen. Ausgewählte Zeilen sind farbig umrandet. Die Knöpfe „Zur Liste“ und „Zurückstellen“ funktionieren weiter wie gewohnt; ohne Auswahl öffnet der Name wie bisher die Details.

## v0.5.0 (2026-12-21)

### Neu (Added)
- **KI-Prüfung großer Listen in Runden.** Bisher bekam die KI höchstens die ersten 150 Produkte zu sehen, der Rest wurde nie geprüft. Jetzt sucht Shopping Radar selbst Produkte mit ähnlichen Namen, auch bei Kassenbon-Kürzeln, abgeschnittenen Namen, Tippfehlern und zusammengesetzten Wörtern („Toilettenpap.“ / „Toilettenpapier XXL“, „Soft Chunky Co“ / „Soft ChunkyCook“, „Wasser still“ / „Mineralwasser still“). Diese Gruppen gehen in Runden von höchstens 50 Produkten an die KI, die meistgekauften zuerst. Ein kleines lokales Modell bekommt so kurze, übersichtliche Listen. Listen bis 50 Produkte gehen wie bisher komplett an die KI.
- Die Karte zeigt den Fortschritt („KI prüft 326 Produkte mit ähnlichem Namen – Runde 3 von 7“) und danach, wie viele Produkte geprüft wurden und wie viele keinen ähnlichen Namen haben.
- **Feste Sicherungen gegen falsche Vorschläge**, unabhängig von der KI: Verschiedene Sorten werden nie vorgeschlagen (vegan / nicht vegan, laktosefrei, light, verschiedene Fettstufen, verschiedene Artikelnummern, gleicher Name mit je eigenem Merkmal wie „Cookies White“ / „Cookies Hazel“). Ebenso keine Vorschläge zwischen Produkten, deren Namen nicht miteinander verglichen wurden. Solche Vorschläge stehen mit Grund unter „verworfen“.
- Ein von der KI vorgeschlagener Anzeigename wird nur übernommen, wenn er zum Produkt passt. Zu allgemeine Namen wie „Milch“ für „Müller Milchreis Kirsch“ oder erfundene Wörter werden ignoriert, der bisherige Name bleibt.

### Geändert (Changed)
- Zeitlimit jetzt je Runde (5 Minuten) statt 10 Minuten für die ganze Prüfung. Bricht eine spätere Runde ab, bleiben die Vorschläge der fertigen Runden erhalten.
- Die KI antwortet je Gruppe nur noch mit den Namen, die dasselbe Produkt sind. Das Antwortformat ist für kleine Modelle deutlich zuverlässiger. Eine Antwort mit einem kaputten Eintrag wird nicht mehr ganz verworfen, die lesbaren Einträge zählen.

## v0.4.2 (2026-12-21)

### Behoben (Fixed)
- **KI-Prüfung läuft jetzt im Hintergrund in Home Assistant.** Mit einem kleinen lokalen Modell dauert eine Prüfung bei großen Listen mehrere Minuten. Bisher musste das Panel die ganze Zeit verbunden bleiben; ging der Bildschirm aus oder wechselte man die App, war das Ergebnis weg und die Karte zeigte einen Fehler. Jetzt startet der Knopf die Prüfung nur, die Karte zeigt „KI prüft N Produkte – läuft seit 1:10“ und holt das Ergebnis von selbst ab, auch nach Neuladen oder späterem Öffnen der Seite. Das Ergebnis bleibt bis zur nächsten Prüfung stehen (bis zu einem Neustart von Home Assistant), mit Uhrzeit. Ausgeblendete und zusammengeführte Vorschläge bleiben verschwunden.
- **Jede KI-Prüfung steht im Home-Assistant-Log:** Fehler als Fehlermeldung mit Ursache, erfolgreiche Läufe als Info (Dauer, Zahl der Produkte, Vorschläge, verworfene Vorschläge).
- Antwortet die KI nicht innerhalb von 10 Minuten, bricht die Prüfung mit einer klaren Meldung ab, statt endlos zu warten.

## v0.4.1 (2026-12-21)

### Behoben (Fixed)
- **KI-Prüfung meldet jetzt, was wirklich passiert ist.** Bisher erschien „keine Zusammenführungen nötig“ auch dann, wenn die KI etwas Unlesbares (z. B. Fließtext statt einer Liste) oder gar nichts geantwortet hatte. Ein misslungener Lauf sah so aus wie ein erfolgreicher ohne Treffer. Jetzt zeigt die KI-Karte:
  - „KI-Antwort nicht auswertbar“ bzw. „leere Antwort“ mit dem Anfang der Antwort; zusätzlich steht eine Warnung im Home-Assistant-Log.
  - Fehler der KI (z. B. Modell nicht geladen, Zeitüberschreitung) dauerhaft auf der Karte statt nur kurz als Hinweis.
  - Verworfene KI-Vorschläge mit Grund („Produkt nicht in der Liste“, „ist bereits dasselbe Produkt“), statt sie stillschweigend wegzulassen.
  - „Nur 1 Produkt – die KI wurde nicht gefragt“, wenn für einen Abgleich weniger als zwei Produkte da sind.
  - Welche KI geantwortet hat und wie lange es dauerte; bei mehr als 150 Produkten den Hinweis, dass nur die ersten 150 geprüft wurden.
- Nennt die KI Produktnamen oder Schreibweisen statt der internen Schlüssel, werden ihre Vorschläge trotzdem erkannt.

## v0.4.0 (2026-12-20)

### Neu (Added)
- **CSV-Import mit Spaltenauswahl** (⚙️ Einstellungen → CSV-Import, nur Admins): Beliebige CSV hochladen, Spaltennamen erscheinen sofort im Browser. Datum und Artikel wählen, Menge optional (leer = 1), optional eine **Filter-Spalte** mit Wert-Häkchen (z. B. Geschäft). Kopfzeile ja/nein, Datumsformat automatisch erkannt (änderbar, Warnung bei Tag/Monat-Mehrdeutigkeit), „Nur ab Datum“, Trennzeichen und Kodierung (UTF-8 / Windows-1252) automatisch oder manuell. Die Vorschau zeigt Beispielzeilen und übersprungene Zeilen rot mit Grund; Artikel (z. B. Pfand, Tragetasche, Summe vorab abgewählt) lassen sich einzeln abwählen. Die Ziel-Liste steht prominent im Dialog. Die Zuordnung wird gemerkt.
- Käufe werden **hinzugefügt, nie ersetzt**; gleicher Artikel am selben Tag wird als Duplikat übersprungen; der gesamte Import lässt sich rückgängig machen (Ergebniskarte und Verlauf). Die Ergebniskarte springt auf Wunsch direkt zum Zusammenführen neuer Artikel oder zur KI-Gruppierung.
- Warnung, wenn ein Import bei eingeschaltetem Auto-Push Artikel auf die Einkaufsliste setzen würde. Grenze: 50 000 Käufe je Liste. Importe sind im Backup (JSON) enthalten.
- **Option „Lange Pausen ignorieren“** (Standard an): Sehr lange Lücken zwischen Käufen fließen nicht in den gelernten Zyklus ein; Hinweis „lange Pause ignoriert“ an der Produktzeile. Der Kaltstart-Schutz (wenige Kauftage → niedrige Konfidenz, kein Auto-Push) rechnet mit den tatsächlich genutzten Kauftagen.
- **Automatisches Zusammenfassen wird sichtbar** (z. B. „Bio Bananen“ zählt zu „Bananen“): in den Produktdetails (Badge „automatisch zusammengefasst“, ignorierte Zusatzwörter), nach manuellem Nachtragen, im Verlauf („Bio Bananen → Bananen“), in der KI-Prüfung („N Produkte geprüft“ + Liste) und in der CSV-Artikelliste.
- Nur Admins können CSV-Importe rückgängig machen; „Stapel rückgängig machen“ greift bei CSV-Importen nicht.

## v0.3.1 (2026-12-20)

### Behoben (Fixed)
- **Dauerlast von 100 % CPU behoben (Endlosschleife):** Seit v0.1.1 überschrieb der Coordinator versehentlich die interne Methode `_schedule_refresh` von Home Assistants `DataUpdateCoordinator`. Home Assistant ruft sie nach jeder Aktualisierung auf, um die nächste Abfrage in 5 Minuten einzuplanen; stattdessen startete sofort die nächste Aktualisierung. Folge: Hunderte `todo.get_items`-Aufrufe pro Sekunde, ein dauerhaft voll ausgelasteter CPU-Kern und ein träges Home Assistant. Die eigene Methode heißt jetzt `_queue_todo_refresh`, das 5-Minuten-Intervall greift wieder. Ein neuer Regressionstest stellt sicher, dass nach einer Aktualisierung keine weitere von selbst folgt.

## v0.3.0 (2026-12-20)

### Geändert (Breaking / Full Rename)
- **Komplette technische Vereinheitlichung auf `shopping_radar` / `ha-shopping-radar`:**
  - Repository-Name: `biejay/ha-shopping-radar`
  - Integrations-Domain & Services: `shopping_radar` (`shopping_radar.add_to_list`, `shopping_radar.push_due_items`, `shopping_radar.snooze_item`, `shopping_radar.record_purchase`)
  - Seitenleisten-URL & Web-Components: `/shopping-radar`, `<shopping-radar-panel>` und Lovelace-Card `custom:shopping-radar-card`
  - GitHub-Actions-Workflows (`hassfest`, Marketplace/HACS-Validierung und `pytest`) direkt auf `main` aktiviert.

## v0.2.1 (2026-12-20)

### Geändert (Changed)
- **Einheitliche Benennung „Shopping Radar“:** Name der App, Seitenleisten-Titel, Lovelace-Kartenname, Übersetzungen (Deutsch & Englisch), Backup-Dateinamen sowie der optionale Listen-Zusatz (`(von Shopping Radar)` / `(from Shopping Radar)`) wurden durchgängig auf **Shopping Radar** vereinheitlicht (die interne Home-Assistant-Domain bleibt kompatibel, sodass bestehende Installationen und Daten nahtlos erhalten bleiben; auch ältere `(von Einkaufsradar)`-Einträge werden weiterhin duplikatfrei erkannt).

## v0.2.0 (2026-12-20)

### Neu (Added)
- **Neuer Tab „⚙️ Einstellungen“ im Seitenleisten-Panel:** Alle Einkaufslisten- und Prognose-Optionen lassen sich jetzt direkt im Panel ändern – ohne Umweg über die Integrations-Optionen.
- **JSON-Export & -Import prominent unter „⚙️ Einstellungen“:** Alle gelernten Käufe, Produkt-Zusammenführungen (Aliase) und Artikel-Einstellungen bequem als JSON-Backup herunterladen oder wieder einspielen.
- **Option „Zusatz `(von Einkaufsradar)` beim Hinzufügen anhängen“:** Kennzeichnet auf Wunsch automatisch, welche Einträge von Einkaufsradar auf die Einkaufsliste gesetzt wurden (z. B. `Vollmilch (von Einkaufsradar)`). Beim späteren Abhaken filtert der Parser den Zusatz automatisch wieder heraus, sodass kein Duplikat-Produkt entsteht.
- **🤖 Lokale KI – Artikel erkennen & zusammenfassen (bei Bedarf):** Unterstützt jede in Home Assistant verknüpfte lokale KI (`ai_task.*` oder `conversation.*`, z. B. Ollama), um Tippfehler, Abkürzungen und Synonyme in gelernten Artikelnamen auf Knopfdruck zu finden und per 1-Klick zusammenzuführen (auch in der Demo-Ansicht interaktiv testbar).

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
