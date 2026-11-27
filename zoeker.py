#!/usr/bin/env python3
"""Dagelijkse vacaturezoeker voor Kevin. Alleen standaardbibliotheek, geen Claude nodig.

Gebruik:
  python zoeker.py            haalt vacatures op en schrijft docs/index.html + docs/jobs.json
  python zoeker.py --demo     bouwt de pagina met voorbeeldgegevens, zonder internet

Bronnen:
  1. Adzuna API (gratis sleutel), bundelt veel Nederlandse vacaturebanken
  2. Vacaturefeeds van bedrijven die je zelf aanwijst (Greenhouse en Recruitee)
"""
import json, os, re, sys, time, hashlib, html
import urllib.request, urllib.parse, urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).parent
DOCS = ROOT / "docs"
STATE = ROOT / "state.json"
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
UA = "Mozilla/5.0 (compatible; vacaturezoeker/1.0)"
NOW = datetime.now(timezone.utc)

CLOSED_PHRASES = [
    "niet meer beschikbaar", "vacature is gesloten", "vacature is vervuld", "niet meer vacant",
    "no longer available", "no longer accepting", "position has been filled", "helaas, deze vacature",
    "deze vacature is niet actief", "inmiddels waarschijnlijk verlopen", "gesloten vacature",
    "this job is no longer", "job has expired", "vacature bestaat niet",
]


def get(url, timeout=20, as_json=False):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json" if as_json else "text/html"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode("utf-8", errors="replace")
        return (json.loads(body) if as_json else body), r.geturl()


def clean(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


def parse_date(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return None


# ---------- bronnen ----------

def from_adzuna():
    app_id, app_key = os.environ.get("ADZUNA_APP_ID"), os.environ.get("ADZUNA_APP_KEY")
    if not (app_id and app_key):
        print("Geen Adzuna-sleutel gevonden, bron overgeslagen.", file=sys.stderr)
        return []
    out = []
    for stad in CFG["plaatsen"]:
        for term in CFG["zoektermen"]:
            q = urllib.parse.urlencode({
                "app_id": app_id, "app_key": app_key, "results_per_page": 50,
                "what": term, "where": stad, "distance": CFG["straal_km"],
                "max_days_old": CFG["max_dagen_oud"], "sort_by": "date", "content-type": "application/json",
            })
            try:
                data, _ = get(f"https://api.adzuna.com/v1/api/jobs/nl/search/1?{q}", as_json=True)
            except Exception as e:
                print(f"Adzuna fout voor {term} in {stad}: {e}", file=sys.stderr)
                continue
            for r in data.get("results", []):
                loc = r.get("location", {})
                out.append({
                    "bron": "Adzuna", "titel": clean(r.get("title")),
                    "bedrijf": clean(r.get("company", {}).get("display_name")),
                    "plaats_ruw": [clean(x) for x in loc.get("area", [])] + [clean(loc.get("display_name"))],
                    "url": r.get("redirect_url"), "datum": r.get("created"),
                    "tekst": clean(r.get("description")),
                    "salaris": (f"€{int(r['salary_min']):,}".replace(",", ".") + " per jaar") if r.get("salary_min") and r.get("salary_is_predicted") != "1" else "",
                })
            time.sleep(0.3)
    return out


def from_feeds():
    out = []
    for f in CFG.get("bedrijfsfeeds", []):
        try:
            if f["type"] == "greenhouse":
                data, _ = get(f"https://boards-api.greenhouse.io/v1/boards/{f['token']}/jobs?content=true", as_json=True)
                for j in data.get("jobs", []):
                    out.append({"bron": f["naam"], "titel": clean(j["title"]), "bedrijf": f["naam"],
                                "plaats_ruw": [clean(j.get("location", {}).get("name"))],
                                "url": j["absolute_url"], "datum": j.get("updated_at"),
                                "tekst": clean(j.get("content")), "salaris": ""})
            elif f["type"] == "recruitee":
                data, _ = get(f"https://{f['token']}.recruitee.com/api/offers/", as_json=True)
                for j in data.get("offers", []):
                    if j.get("status") != "published":
                        continue
                    out.append({"bron": f["naam"], "titel": clean(j["title"]), "bedrijf": f["naam"],
                                "plaats_ruw": [clean(j.get("city")), clean(j.get("location"))],
                                "url": j["careers_url"], "datum": j.get("published_at") or j.get("created_at"),
                                "tekst": clean(j.get("description")), "salaris": ""})
        except Exception as e:
            print(f"Feed {f['naam']} mislukt: {e}", file=sys.stderr)
    return out


# ---------- filters ----------

def match_city(job):
    ruw = " | ".join(job["plaats_ruw"]).lower()
    for stad in CFG["plaatsen"]:
        if re.search(rf"(^|[ ,|]){re.escape(stad.lower())}($|[ ,|])", ruw):
            return stad
    return None


def any_re(patterns, text):
    return next((p for p in patterns if re.search(p, text, re.I)), None)


def keep(job):
    stad = match_city(job)
    if not stad:
        return None
    t, c, tekst = job["titel"].lower(), job["bedrijf"].lower(), job["tekst"].lower()
    if not any(p in t for p in CFG["titel_moet_bevatten"]):
        return None
    if any_re(CFG["titel_uitsluiten"], t):
        return None
    if any(p in c for p in CFG["bedrijven_uitsluiten"]):
        return None
    if any(p in tekst for p in CFG["omschrijving_uitsluiten"]):
        return None
    d = parse_date(job["datum"])
    if d and NOW - d > timedelta(days=CFG["max_dagen_oud"]):
        return None
    job["plaats"] = stad
    return job


def score(job):
    t, tekst = job["titel"].lower(), job["tekst"].lower()
    s = 0
    if "customer success" in t or "klantsucces" in t: s += 5
    if re.search(r"proces|process|improvement|verbeter", t): s += 4
    if "crm" in t: s += 3
    if re.search(r"binnendienst|sales support|account support|business support|contractbeheer", t): s += 2
    s += sum(1 for p in CFG["stijl_plus"] if p in tekst)
    s -= 2 * sum(1 for p in CFG["stijl_min"] if p in tekst)
    if re.search(r"\bcrm\b|salesforce|hubspot", tekst): s += 1
    return s


def link_status(url):
    """'open', 'dicht' of 'onbekend'. Alleen een duidelijk dode of gesloten pagina valt af."""
    try:
        body, final = get(url, timeout=20)
    except urllib.error.HTTPError as e:
        return "dicht" if e.code in (404, 410) else "onbekend"
    except Exception:
        return "onbekend"
    low = body[:60000].lower()
    return "dicht" if any(p in low for p in CLOSED_PHRASES) else "open"


# ---------- opbouw ----------

def run(demo=False):
    state = json.loads(STATE.read_text()) if STATE.exists() else {"gezien": {}}
    raw = demo_data() if demo else from_adzuna() + from_feeds()
    jobs, seen_keys = [], set()
    for j in raw:
        if not j.get("url") or not keep(j):
            continue
        key = hashlib.sha1(f"{j['bedrijf']}|{j['titel']}|{j['plaats']}".lower().encode()).hexdigest()[:12]
        if key in seen_keys:
            continue
        seen_keys.add(key)
        j["id"] = key
        j["score"] = score(j)
        jobs.append(j)
    jobs.sort(key=lambda j: -j["score"])

    final = []
    for j in jobs:
        j["status_link"] = "open" if demo else link_status(j["url"])
        if j["status_link"] == "dicht":
            continue
        first = state["gezien"].setdefault(j["id"], NOW.date().isoformat())
        j["nieuw"] = first == NOW.date().isoformat()
        j["eerst_gezien"] = first
        j["tekst"] = j["tekst"][:420]
        final.append(j)
    state["gezien"] = {k: v for k, v in state["gezien"].items() if k in {j["id"] for j in final} or
                       datetime.fromisoformat(v).date() > (NOW - timedelta(days=45)).date()}
    if not demo:
        STATE.write_text(json.dumps(state, indent=1))
    DOCS.mkdir(exist_ok=True)
    meta = {"bijgewerkt": NOW.astimezone().strftime("%d-%m-%Y %H:%M"), "aantal": len(final)}
    (DOCS / "jobs.json").write_text(json.dumps({"meta": meta, "jobs": final}, ensure_ascii=False, indent=1), encoding="utf-8")
    page = (ROOT / "template.html").read_text(encoding="utf-8").replace(
        "/*DATA*/", json.dumps({"meta": meta, "jobs": final}, ensure_ascii=False).replace("</", "<\\/"))
    (DOCS / "index.html").write_text(page, encoding="utf-8")
    print(f"{len(raw)} ruwe resultaten, {len(final)} na filters en linkcontrole.")


def demo_data():
    d = (NOW - timedelta(days=1)).isoformat()
    mk = lambda t, b, p, tx: {"bron": "Demo", "titel": t, "bedrijf": b, "plaats_ruw": [p], "url": "https://example.com/" + t.replace(" ", "-"),
                              "datum": d, "tekst": tx, "salaris": ""}
    return [
        mk("Customer Success Specialist", "Voorbeeld Software", "Utrecht, Utrecht", "Informele werksfeer, hybride, ambitieus team naast het station."),
        mk("Salesforce Administrator", "Voorbeeld Bank", "Utrecht", "Salesforce beheer."),
        mk("Procesverbeteraar", "Voorbeeld Retail", "Ede, Gelderland", "Lean, CRM en procesverbetering, korte lijnen."),
        mk("Commercieel Medewerker Binnendienst", "Voorbeeld Groothandel", "Veenendaal", "Offertes en orders."),
        mk("Customer Success Manager", "Randstad", "Amsterdam", "Uitzend."),
        mk("Customer Success Manager", "Voorbeeld Scale-up", "Amsterdam", "Fluent in German required."),
        mk("Customer Success Manager", "Voorbeeld Scale-up", "Amsterdam", "Startup, hybride, informeel, Salesforce en HubSpot."),
    ]


if __name__ == "__main__":
    run(demo="--demo" in sys.argv)
