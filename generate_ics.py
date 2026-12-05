#!/usr/bin/env python3
"""Erzeugt einen iCalendar-Feed (.ics) fuer die Abfuhrdaten von Muenchenstein.

Scrapt https://www.muenchenstein.ch/abfuhrdaten und schreibt eine ICS-Datei mit
Ganztags-Terminen, die Dakboard (oder jede Kalender-App) abonnieren kann.

Konfiguration ueber Umgebungsvariablen:
  WASTE_DISTRICT   Abfuhrkreis-ID: "492" = West (Default), "491" = Ost
  KEHRICHT_WEEKS   Anzahl Wochen, fuer die Kehricht-Termine erzeugt werden (Default 12)
  ICS_OUT          Ausgabepfad der .ics-Datei (Default public/muenchenstein.ics)

Optional: Zusammenfuehren mit einem externen Kalender (z. B. iCloud-Haushaltskalender)
  python generate_ics.py --combine
liest die vorhandene Abfall-ICS (ICS_OUT), holt den externen Feed und schreibt eine
kombinierte ICS. Es wird NICHT gescrapt, das funktioniert also auch auf GitHub-Runnern.
  EXTRA_ICS_URL    URL des externen Feeds (webcal:// oder https://). Privat halten,
                   nur als Secret/Umgebungsvariable setzen, nie ins Repo schreiben.
  COMBINED_OUT     Ausgabepfad der kombinierten ICS (Pflicht bei --combine)
  COMBINED_NAME    Kalendername der kombinierten ICS (Default "Abfuhr & Haushalt")
"""
import html
import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone

import requests
from bs4 import BeautifulSoup

API_URL = "https://www.muenchenstein.ch/abfuhrdaten"

WASTE_DISTRICT = os.environ.get("WASTE_DISTRICT", "492")
# Kehricht/Kleinsperrgut ist nicht als Einzeltermin gelistet, sondern als Wochentag:
#   Kreis Ost (491) = Dienstag (isoweekday 2), Kreis West (492) = Freitag (5)
KEHRICHT_WEEKDAY = 2 if WASTE_DISTRICT == "491" else 5
KEHRICHT_WEEKS = int(os.environ.get("KEHRICHT_WEEKS", "12"))
OUT_PATH = os.environ.get("ICS_OUT", "public/muenchenstein.ics")

DISTRICT_LABEL = {"491": "Ost", "492": "West"}.get(WASTE_DISTRICT, WASTE_DISTRICT)

# Emoji-Prefix je Abfallart – rein kosmetisch fuer die Dashboard-Anzeige.
EMOJI = [
    ("papier", "\U0001F4C4"),      # 📄
    ("karton", "\U0001F4E6"),      # 📦
    ("metall", "\U0001F529"),      # 🔩
    ("häcksel", "\U0001F33F"),  # 🌿
    ("hacksel", "\U0001F33F"),
    ("grün", "\U0001F33F"),
    ("kehricht", "\U0001F5D1"),    # 🗑
    ("sperrgut", "\U0001F5D1"),
]


def fetch_rows():
    r = requests.get(API_URL, timeout=30, headers={"User-Agent": "abfall-ics/1.0"})
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    table = soup.find("table", attrs={"id": "icmsTable-abfallsammlung"})
    if table is None:
        raise RuntimeError("Abfall-Tabelle nicht gefunden – Seitenstruktur geaendert?")
    data = json.loads(table["data-entities"])
    return data.get("data", [])


def _text(fragment):
    return BeautifulSoup(fragment or "", "html.parser").get_text(strip=True)


def collection_events(rows):
    """Datierte Abfuhren (Papier, Karton, Metall, Haecksel ...) fuer den Abfuhrkreis."""
    events = []
    for it in rows:
        if WASTE_DISTRICT not in it.get("abfallkreisIds", []):
            continue
        raw = html.unescape(it.get("_anlassDate", "") or "")
        m = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", raw)
        if not m:
            continue
        d = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        name = _text(it.get("name"))
        if name:
            events.append((d, name))
    return events


def kehricht_events():
    """Kehricht/Kleinsperrgut: woechentlich am festen Wochentag des Abfuhrkreises."""
    events = []
    today = date.today()
    first = today + timedelta(days=(KEHRICHT_WEEKDAY - today.isoweekday()) % 7)
    for i in range(KEHRICHT_WEEKS):
        events.append((first + timedelta(weeks=i), "Kehricht und Kleinsperrgut brennbar"))
    return events


def _emoji(name):
    low = name.lower()
    for key, em in EMOJI:
        if key in low:
            return em
    return "♻️"  # ♻️


def _esc(s):
    return (
        s.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def build_ics(events):
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//muenchenstein-abfall//abfall-ics//DE",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:Abfuhr Muenchenstein ({})".format(DISTRICT_LABEL),
        "X-WR-TIMEZONE:Europe/Zurich",
    ]
    for d, name in sorted(events):
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        out += [
            "BEGIN:VEVENT",
            "UID:{}-{}@muenchenstein-abfall".format(d.isoformat(), slug),
            "DTSTAMP:{}".format(now),
            "DTSTART;VALUE=DATE:{}".format(d.strftime("%Y%m%d")),
            "DTEND;VALUE=DATE:{}".format((d + timedelta(days=1)).strftime("%Y%m%d")),
            "SUMMARY:{}".format(_esc("{} {}".format(_emoji(name), name))),
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ]
    out.append("END:VCALENDAR")
    return "\r\n".join(out) + "\r\n"


def write_index(events, path):
    upcoming = sorted(e for e in events if e[0] >= date.today())[:15]
    rows = "\n".join(
        '<li><span class="d">{:%d.%m.%Y}</span> {}</li>'.format(d, _text(n))
        for d, n in upcoming
    )
    doc = """<!doctype html><html lang="de"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Abfuhr Muenchenstein ({label})</title>
<style>body{{font:16px system-ui,sans-serif;max-width:36rem;margin:2rem auto;padding:0 1rem}}
h1{{font-size:1.3rem}}li{{margin:.3rem 0;list-style:none}}.d{{display:inline-block;width:6.5rem;color:#666}}
code{{background:#f2f2f2;padding:.1rem .3rem;border-radius:4px}}</style>
<h1>Abfuhr Muenchenstein &ndash; Kreis {label}</h1>
<p>ICS-Feed zum Abonnieren: <code>muenchenstein.ics</code></p>
<ul>{rows}</ul>
<p style="color:#999;font-size:.85rem">Automatisch generiert &middot; Quelle: muenchenstein.ch</p>
</html>""".format(label=DISTRICT_LABEL, rows=rows)
    with open(path, "w", encoding="utf-8") as f:
        f.write(doc)


def _unfold(text):
    """Logische Zeilen einer ICS (RFC 5545 Line-Unfolding)."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return re.sub(r"\n[ \t]", "", text).split("\n")


def _components(text, name):
    """Alle Bloecke BEGIN:name ... END:name als Listen logischer Zeilen."""
    blocks, cur, depth = [], None, 0
    for line in _unfold(text):
        if cur is None:
            if line.strip().upper() == "BEGIN:" + name:
                cur, depth = [line], 1
            continue
        cur.append(line)
        up = line.strip().upper()
        if up == "BEGIN:" + name:
            depth += 1
        elif up == "END:" + name:
            depth -= 1
            if depth == 0:
                blocks.append(cur)
                cur = None
    return blocks


def _fold(line):
    """Zeile auf max. 75 Oktette falten (RFC 5545), ohne UTF-8-Zeichen zu zerteilen."""
    out, buf, size = [], "", 0
    for ch in line:
        n = len(ch.encode("utf-8"))
        if size + n > (75 if not out else 74):
            out.append(buf)
            buf, size = "", 0
        buf += ch
        size += n
    out.append(buf)
    return "\r\n ".join(out)


def fetch_extra_ics(url):
    """Externen Feed laden. Die URL wird nie ausgegeben (auch nicht in Fehlern)."""
    if url.lower().startswith("webcal://"):
        url = "https://" + url[len("webcal://"):]
    try:
        r = requests.get(url, timeout=30, headers={"User-Agent": "abfall-ics/1.0"})
        r.raise_for_status()
    except requests.RequestException as e:
        status = getattr(getattr(e, "response", None), "status_code", None)
        raise RuntimeError(
            "Externer Kalender nicht abrufbar ({})".format(status or type(e).__name__)
        ) from None
    # ICS ist laut RFC 5545 UTF-8; requests raet bei text/* ohne charset Latin-1.
    text = r.content.decode("utf-8", errors="replace")
    if "BEGIN:VCALENDAR" not in text:
        raise RuntimeError("Externer Kalender liefert keine ICS-Daten")
    return text


def combine_ics(base_text, extra_texts, cal_name):
    """Abfall-ICS + externe Feeds zu einer ICS zusammenfuehren.

    Uebernimmt VTIMEZONE (dedupliziert nach TZID) und VEVENT unveraendert, damit
    Wiederholungen (RRULE/EXDATE/RECURRENCE-ID) und Zeitzonen erhalten bleiben.
    """
    tz_seen, tzs, events = set(), [], []
    for text in [base_text] + list(extra_texts):
        for tz in _components(text, "VTIMEZONE"):
            tzid = next((l.split(":", 1)[1] for l in tz if l.upper().startswith("TZID")), None)
            if tzid and tzid in tz_seen:
                continue
            tz_seen.add(tzid)
            tzs.append(tz)
        events += _components(text, "VEVENT")
    out = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//muenchenstein-abfall//abfall-ics-combined//DE",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:{}".format(_esc(cal_name)),
        "X-WR-TIMEZONE:Europe/Zurich",
    ]
    for block in tzs + events:
        out += block
    out.append("END:VCALENDAR")
    return "\r\n".join(_fold(l) for l in out) + "\r\n", len(events)


def combine_main():
    extra_url = os.environ.get("EXTRA_ICS_URL", "").strip()
    combined_out = os.environ.get("COMBINED_OUT", "").strip()
    cal_name = os.environ.get("COMBINED_NAME", "Abfuhr & Haushalt")
    if not combined_out:
        sys.exit("COMBINED_OUT nicht gesetzt")
    with open(OUT_PATH, encoding="utf-8") as f:
        base = f.read()
    extras = []
    if extra_url:
        try:
            extras.append(fetch_extra_ics(extra_url))
        except RuntimeError as e:
            # Lieber nur Abfalltermine ausliefern als gar keinen Feed.
            print("WARN: {} – kombinierte ICS enthaelt nur Abfalltermine".format(e),
                  file=sys.stderr)
    else:
        print("WARN: EXTRA_ICS_URL nicht gesetzt – nur Abfalltermine", file=sys.stderr)
    text, n = combine_ics(base, extras, cal_name)
    os.makedirs(os.path.dirname(combined_out) or ".", exist_ok=True)
    with open(combined_out, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    print("Kombinierte ICS geschrieben: {} Termine".format(n))


def main():
    if "--combine" in sys.argv[1:]:
        combine_main()
        return
    rows = fetch_rows()
    events = collection_events(rows) + kehricht_events()
    if not events:
        print("WARN: keine Termine gefunden", file=sys.stderr)

    out_dir = os.path.dirname(OUT_PATH) or "."
    os.makedirs(out_dir, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8", newline="") as f:
        f.write(build_ics(events))
    write_index(events, os.path.join(out_dir, "index.html"))
    print("{} Termine geschrieben nach {}".format(len(events), OUT_PATH))


if __name__ == "__main__":
    main()
