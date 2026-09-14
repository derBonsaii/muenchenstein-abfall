# Abfuhr Münchenstein → ICS-Feed für Dakboard

Erzeugt aus den Abfuhrdaten von [muenchenstein.ch/abfuhrdaten](https://www.muenchenstein.ch/abfuhrdaten)
einen abonnierbaren iCalendar-Feed (`.ics`) und veröffentlicht ihn per **GitHub Pages** —
öffentlich per HTTPS erreichbar, damit **Dakboard (Cloud)** ihn abonnieren kann.

**Live-Feed:** `https://derbonsaii.github.io/muenchenstein-abfall/muenchenstein.ics`

Standard: **Abfuhrkreis West (ID 492)**. Kehricht/Kleinsperrgut wird wöchentlich
(Kreis West = Freitag) im Voraus erzeugt; alle anderen Abfuhren kommen datiert
direkt von der Gemeinde-Seite.

## Wichtig: Warum die ICS eingecheckt wird

Die Gemeinde-Seite blockt ausländische/Rechenzentrums-IPs. GitHub-Actions-Runner
(US/Azure) kommen daher **nicht** auf muenchenstein.ch. Deshalb wird die fertige
`public/muenchenstein.ics` **von einem Schweizer Anschluss aus** generiert und ins
Repo eingecheckt; GitHub Pages liefert nur noch diese Datei aus. Der Workflow
versucht bei jedem Lauf trotzdem frisch zu scrapen (`continue-on-error`) – klappt
das mal von GitHub aus, super; sonst bleibt die eingecheckte Datei erhalten.

## Einrichtung (einmalig, ~5 Minuten)

1. **Neues GitHub-Repo** anlegen, z. B. `muenchenstein-abfall`, und den Inhalt dieses
   Ordners hineinpushen:
   ```bash
   git init
   git add .
   git commit -m "Abfall-ICS Münchenstein"
   git branch -M main
   git remote add origin https://github.com/<DEIN-USER>/muenchenstein-abfall.git
   git push -u origin main
   ```
2. Im Repo: **Settings → Pages → Build and deployment → Source = "GitHub Actions"**.
3. Im Repo: **Actions**-Tab → Workflow **"Build Abfall-ICS"** → **Run workflow**
   (einmal manuell starten). Danach läuft er täglich um 04:00 UTC automatisch.
4. Nach dem ersten Lauf ist der Feed erreichbar unter:
   ```
   https://<DEIN-USER>.github.io/muenchenstein-abfall/muenchenstein.ics
   ```
   (Und eine kleine Übersichtsseite unter `.../muenchenstein-abfall/`.)

## In Dakboard eintragen

Dakboard → einen **Calendar**-Block bearbeiten → **Add Calendar / Source** →
Typ **iCal / ICS URL** → obige `...muenchenstein.ics`-URL einfügen → speichern.

## Abfuhrkreis wechseln (West ↔ Ost)

In `.github/workflows/build-ics.yml` die Env-Variable anpassen:
`WASTE_DISTRICT: "492"` (West) bzw. `"491"` (Ost). Lokal via `WASTE_DISTRICT=491`.

## Feed aktualisieren (von einem CH-Anschluss)

Nötig v. a. wenn die Gemeinde den Fahrplan fürs neue Jahr veröffentlicht. Auf einem
Rechner in der Schweiz im Repo-Ordner ausführen:

```bash
pip install -r requirements.txt
$env:WASTE_DISTRICT="492"; $env:KEHRICHT_WEEKS="60"; python generate_ics.py
git add public; git commit -m "Feed aktualisiert"; git push
```

(PowerShell-Syntax; unter bash entsprechend `WASTE_DISTRICT=492 KEHRICHT_WEEKS=60 python generate_ics.py`.)
Nach dem Push deployt GitHub Pages automatisch die neue Datei.

## Hinweis zu Feiertagen

Die datierten Abfuhren (Papier, Karton, Metall, Häcksel …) übernehmen etwaige
Feiertags-Verschiebungen automatisch von der Gemeinde-Seite. Die wöchentlich
erzeugten **Kehricht**-Termine berücksichtigen die seltenen Ersatztermine an
Feiertagen (z. B. Karfreitag, 1. Mai, Weihnachten) **nicht** — an diesen wenigen
Tagen bitte den Aushang der Gemeinde beachten.
