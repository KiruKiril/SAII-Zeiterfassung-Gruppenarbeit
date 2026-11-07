import os, re, sys, tempfile, subprocess
tmp = tempfile.mkdtemp()
H = subprocess.check_output([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "hashpw.py"), "geheim123"]).decode().strip()
HA = subprocess.check_output([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "hashpw.py"), "adminpw"]).decode().strip()
os.environ.update(DATA_DIR=tmp, SECRET_KEY="test-key-only",
                  ZE_USERS=f"kiril:{H}:user,chef:{HA}:admin")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app as A

ok = lambda n, c: print(("  OK   " if c else "  FAIL ") + n) or (0 if c else fails.append(n))
fails = []
c = A.app.test_client()

# Health / Ready ohne Login
ok("/health ohne Login = 200", c.get("/health").status_code == 200)
ok("/ready meldet ready", c.get("/ready").get_json()["status"] == "ready")
ok("/ (geschuetzt) leitet zu Login", c.get("/").status_code == 302)

# Login
ok("falsches Passwort -> 401", c.post("/login", data={"user":"kiril","password":"x"}).status_code == 401)
r = c.post("/login", data={"user":"kiril","password":"geheim123"})
ok("richtiges Passwort -> Redirect", r.status_code == 302)

page = c.get("/").get_data(as_text=True)
token = re.search(r'name=csrf value="([^"]+)"', page).group(1)
ok("Status initial ausgestempelt", "ausgestempelt" in page)
ok("nur EIN angeboten", 'value="EIN"' in page and 'value="AUS"' not in page)

# CSRF
ok("Stempeln ohne CSRF -> 403",
   c.post("/stempeln", data={"action":"EIN"}).status_code == 403)

def stamp(a, note=""):
    return c.post("/stempeln", data={"action":a,"note":note,"csrf":token})

ok("EIN akzeptiert", stamp("EIN","Support KYZ Kunde Meyer").status_code == 302)
ok("zweites EIN -> 409 (Zustandsautomat)", stamp("EIN").status_code == 409)
ok("PAUSE akzeptiert", stamp("PAUSE").status_code == 302)
ok("ZURUECK akzeptiert", stamp("ZURUECK").status_code == 302)
ok("AUS akzeptiert", stamp("AUS").status_code == 302)
ok("unbekannte Aktion -> 400", stamp("DROP").status_code == 400)

# Persistenz
lines = open(os.path.join(tmp, "times.jsonl")).read().strip().split("\n")
ok("4 Zeilen persistiert (JSONL)", len(lines) == 4)
ok("Notiz gespeichert", "Kunde Meyer" in lines[0])
ok("Reload aus Datei -> Status AUS", A.current_status("kiril") == "AUS")

# XSS / Validierung
c.post("/stempeln", data={"action":"EIN","note":"<script>alert(1)</script>","csrf":token})
ok("Notiz HTML-escaped im Output", "&lt;script&gt;" in c.get("/").get_data(as_text=True))
ok("Notiz auf 200 Zeichen gekappt", len(A.read_entries("kiril")[0]["note"]) <= 200)

# RBAC
ok("user darf nicht auf /admin", c.get("/admin").status_code == 403)
c2 = A.app.test_client()
c2.post("/login", data={"user":"chef","password":"adminpw"})
ok("admin darf auf /admin", c2.get("/admin").status_code == 200)
ok("admin sieht fremde Eintraege", "kiril" in c2.get("/admin").get_data(as_text=True))

# Security Header
h = c.get("/health").headers
ok("X-Frame-Options gesetzt", h.get("X-Frame-Options") == "DENY")
ok("CSP gesetzt", "default-src 'self'" in h.get("Content-Security-Policy",""))

# Readiness faellt aus wenn /data weg ist
A.DATA_DIR = "/proc/kein-schreibzugriff"
ok("/ready -> 503 wenn Datenpfad kaputt", c.get("/ready").status_code == 503)
A.DATA_DIR = tmp
ok("/health bleibt 200 (Liveness unabhaengig)", c.get("/health").status_code == 200)


# --- Admin darf bearbeiten (append-only Korrekturen) ----------------------
adm = c2.get("/admin").get_data(as_text=True)
import re as _re
eid = _re.search(r'/admin/bearbeiten/([a-zA-Z0-9]+)', adm).group(1)
tok2 = _re.search(r'name=csrf value="([^"]+)"', c2.get("/").get_data(as_text=True)).group(1)

ok("admin sieht Bearbeiten-Link", "Bearbeiten" in adm)
ok("user kommt nicht ans Formular",
   c.get("/admin/bearbeiten/" + eid).status_code == 403)
ok("admin oeffnet Formular", c2.get("/admin/bearbeiten/" + eid).status_code == 200)
ok("unbekannte ID -> 404", c2.get("/admin/bearbeiten/gibtsnicht").status_code == 404)

raw_before = len(A.read_raw())
r = c2.post("/admin/bearbeiten/" + eid,
            data={"action": "AUS", "ts": "2026-09-19T08:30", "note": "korrigiert", "csrf": tok2})
ok("Korrektur akzeptiert", r.status_code == 302)
ok("Log ist gewachsen, nichts ueberschrieben", len(A.read_raw()) == raw_before + 1)
ok("Originalzeile noch im Log",
   any(x.get("id") == eid and x.get("type", "stamp") == "stamp" for x in A.read_raw()))

upd = A.find_entry(eid)
ok("Aktion korrigiert", upd["action"] == "AUS")
ok("Notiz korrigiert", upd["note"] == "korrigiert")
ok("Zeit korrigiert (Eingabe war Ortszeit)", A.input_local(upd["ts"]) == "2026-09-19T08:30")
ok("Korrektur ist zugeordnet", upd["edited_by"] == "chef")

ok("Korrektur ohne CSRF -> 403",
   c2.post("/admin/bearbeiten/" + eid, data={"action": "EIN", "ts": "2026-09-19T08:30"}).status_code == 403)
ok("ungueltige Aktion -> 400",
   c2.post("/admin/bearbeiten/" + eid,
           data={"action": "XX", "ts": "2026-09-19T08:30", "csrf": tok2}).status_code == 400)
ok("ungueltiges Datum -> 400",
   c2.post("/admin/bearbeiten/" + eid,
           data={"action": "EIN", "ts": "kein-datum", "csrf": tok2}).status_code == 400)
ok("user darf nicht korrigieren",
   c.post("/admin/bearbeiten/" + eid,
          data={"action": "EIN", "ts": "2026-09-19T08:30", "csrf": token}).status_code == 403)

# --- Loeschen ist ebenfalls append-only -----------------------------------
before_del = len(A.read_entries())
ok("Loeschen ohne CSRF -> 403",
   c2.post("/admin/loeschen/" + eid).status_code == 403)
ok("user darf nicht loeschen",
   c.post("/admin/loeschen/" + eid, data={"csrf": token}).status_code == 403)
ok("admin loescht", c2.post("/admin/loeschen/" + eid, data={"csrf": tok2}).status_code == 302)
ok("Eintrag aus der Ansicht verschwunden", A.find_entry(eid) is None)
ok("Sichtbare Eintraege um 1 weniger", len(A.read_entries()) == before_del - 1)
ok("Datei enthaelt den Eintrag weiterhin",
   any(x.get("id") == eid for x in A.read_raw()))


# --- Admin kann Eintraege nachtragen --------------------------------------
adm2 = c2.get("/admin").get_data(as_text=True)
tok3 = _re.search(r'name=csrf value="([^"]+)"', c2.get("/").get_data(as_text=True)).group(1)

ok("Nachtragen-Button vorhanden", "Eintrag nachtragen" in adm2)
ok("user kommt nicht ans Nachtragen", c.get("/admin/nachtragen").status_code == 403)
ok("admin oeffnet Nachtragen", c2.get("/admin/nachtragen").status_code == 200)

vorher = len(A.read_entries("kiril"))
r = c2.post("/admin/nachtragen", data={
    "target_user": "kiril", "action": "EIN", "ts": "2026-09-18T07:15",
    "note": "vergessen einzustempeln", "csrf": tok3})
ok("Nachtrag akzeptiert", r.status_code == 302)
ok("Eintrag bei kiril angekommen", len(A.read_entries("kiril")) == vorher + 1)

nach = [e for e in A.read_entries("kiril") if e.get("note") == "vergessen einzustempeln"]
ok("Nachtrag ist gekennzeichnet", bool(nach) and nach[0]["created_by"] == "chef")
ok("Nachtrag traegt den gewaehlten Zeitpunkt", A.input_local(nach[0]["ts"]) == "2026-09-18T07:15")
ok("Kennzeichnung sichtbar in der Liste",
   "nachgetragen von chef" in c2.get("/admin").get_data(as_text=True))

ok("Nachtrag ohne CSRF -> 403", c2.post("/admin/nachtragen", data={
    "target_user": "kiril", "action": "EIN", "ts": "2026-09-18T07:15"}).status_code == 403)
ok("unbekannter Benutzer -> 400", c2.post("/admin/nachtragen", data={
    "target_user": "!!", "action": "EIN", "ts": "2026-09-18T07:15", "csrf": tok3}).status_code == 400)
ok("ungueltige Aktion -> 400", c2.post("/admin/nachtragen", data={
    "target_user": "kiril", "action": "XX", "ts": "2026-09-18T07:15", "csrf": tok3}).status_code == 400)
ok("ungueltiges Datum -> 400", c2.post("/admin/nachtragen", data={
    "target_user": "kiril", "action": "EIN", "ts": "morgen", "csrf": tok3}).status_code == 400)
ok("user darf nicht nachtragen", c.post("/admin/nachtragen", data={
    "target_user": "anna", "action": "EIN", "ts": "2026-09-18T07:15",
    "csrf": token}).status_code == 403)

# --- Filter ----------------------------------------------------------------
alle = len(A.read_entries())
ok("ohne Filter alle Eintraege", len(A.apply_filters(A.read_entries(), {})) == alle)
ok("Filter Benutzer", all(e["user"] == "kiril"
   for e in A.apply_filters(A.read_entries(), {"user": "kiril"})))
ok("Filter Aktion", all(e["action"] == "EIN"
   for e in A.apply_filters(A.read_entries(), {"action": "EIN"})))
ok("Filter von-Datum", all(e["ts"][:10] >= "2026-09-19"
   for e in A.apply_filters(A.read_entries(), {"von": "2026-09-19"})))
ok("Filter bis-Datum", all(e["ts"][:10] <= "2026-09-18"
   for e in A.apply_filters(A.read_entries(), {"bis": "2026-09-18"})))
ok("Filter Notiztext", all("vergessen" in e["note"].lower()
   for e in A.apply_filters(A.read_entries(), {"q": "vergessen"})))
ok("Filter kombiniert", all(e["user"] == "kiril" and e["action"] == "EIN"
   for e in A.apply_filters(A.read_entries(), {"user": "kiril", "action": "EIN"})))
ok("Filter ohne Treffer gibt leere Liste",
   A.apply_filters(A.read_entries(), {"user": "niemand"}) == [])

ok("Muellwerte werden verworfen",
   A.current_filters({"von": "kaputt", "action": "XX", "user": "kiril"}) == {"user": "kiril"})
ok("gueltige Werte bleiben",
   A.current_filters({"von": "2026-09-01", "action": "EIN"}) == {"von": "2026-09-01", "action": "EIN"})

resp = c2.get("/admin?user=kiril&action=EIN")
html = resp.get_data(as_text=True)
erwartet = len(A.apply_filters(A.read_entries(), {"user": "kiril", "action": "EIN"}))
ok("Filter ueber die URL liefert 200", resp.status_code == 200)
ok("Zaehler nennt die Trefferzahl",
   "%d von %d Eintraegen" % (erwartet, len(A.read_entries())) in html)
ok("Benutzerfilter bleibt gewaehlt", '<option value="kiril" selected>' in html)
ok("Aktionsfilter bleibt gewaehlt", '<option value="EIN" selected>' in html)
ok("gefilterte Liste zeigt nur diese Aktion", html.count("<td>PAUSE</td>") == 0)

leer = c2.get("/admin?user=niemand").get_data(as_text=True)
ok("leerer Filter zeigt Hinweis", "Keine Eintraege fuer diesen Filter" in leer)


# --- Kein Sackgassen-Fehler mehr bei GET auf POST-Routen ------------------
from datetime import datetime as _dt, timezone as _tz
for pfad in ("/stempeln", "/logout"):
    resp = c.get(pfad)
    ok("GET %s zeigt Rueckweg" % pfad,
       resp.status_code == 405 and "Zurueck zur Zeiterfassung" in resp.get_data(as_text=True))
ok("unbekannte Seite zeigt Rueckweg",
   "Zurueck zur Zeiterfassung" in c.get("/gibtsnicht").get_data(as_text=True))

# --- Ortszeit statt UTC ----------------------------------------------------
utc_iso = "2026-07-01T06:30:00+00:00"          # Sommerzeit: Zuerich = UTC+2
ok("Anzeige in Ortszeit", A.fmt_local(utc_iso) == "01.07.2026 08:30")
ok("Formularwert in Ortszeit", A.input_local(utc_iso) == "2026-07-01T08:30")
ok("Formulareingabe wird als Ortszeit gelesen",
   A.parse_form_ts("2026-07-01T08:30") == utc_iso)
ok("Hin und zurueck bleibt gleich",
   A.parse_form_ts(A.input_local(utc_iso)) == utc_iso)
ok("Winterzeit ist UTC+1", A.fmt_local("2026-01-15T07:00:00+00:00") == "15.01.2026 08:00")
ok("Tag richtet sich nach Ortszeit",
   A.local_day("2026-07-01T23:30:00+00:00") == "2026-07-02")
ok("kaputter Zeitstempel bricht nicht ab", A.fmt_local("unsinn") == "?")

# --- Arbeitszeit: Korrektur wirkt sich aus --------------------------------
heute = _dt.now(A.TZ).date().isoformat()
c3 = A.app.test_client(); c3.post("/login", data={"user": "kiril", "password": "geheim123"})
tok4 = _re.search(r'name=csrf value="([^"]+)"', c3.get("/").get_data(as_text=True)).group(1)
c3.post("/stempeln", data={"action": "AUS", "csrf": tok4})      # sauberer Ausgangszustand
c3.post("/stempeln", data={"action": "EIN", "csrf": tok4})
vorher = A.worked_seconds_today("kiril")

neu = [e for e in A.read_entries("kiril") if e["action"] == "EIN"][0]
adm3 = c2.get("/admin").get_data(as_text=True)
tok5 = _re.search(r'name=csrf value="([^"]+)"', c2.get("/").get_data(as_text=True)).group(1)
c2.post("/admin/bearbeiten/" + neu["id"],
        data={"action": "EIN", "ts": heute + "T00:00", "note": "", "csrf": tok5})
nachher = A.worked_seconds_today("kiril")
# Beginn um Mitternacht liegt zu jeder Tageszeit in der Vergangenheit
seit_mitternacht = (_dt.now(A.TZ) - _dt.now(A.TZ).replace(hour=0, minute=0, second=0, microsecond=0)).total_seconds()
ok("Tagessumme waechst nach Start-Korrektur",
   nachher > vorher + min(3000, seit_mitternacht - 120))
ok("Startseite zeigt die neue Summe",
   A.hhmm(nachher) in c3.get("/").get_data(as_text=True))

# --- Admin sieht die Zeit des betroffenen Benutzers ------------------------
seite = c2.get("/admin?user=kiril").get_data(as_text=True)
ok("Admin-Ansicht nennt erfasste Zeit", "Erfasste Zeit im Zeitraum" in seite)
ok("Admin sieht kirils Summe, nicht die eigene",
   ("<b>kiril</b> " + A.hhmm(A.worked_seconds("kiril"))) in seite)
ok("ohne Benutzerfilter erscheinen alle Benutzer",
   all(("<b>%s</b>" % u) in c2.get("/admin").get_data(as_text=True)
       for u in ("kiril", "chef")))

# --- Doppelter Beginn darf keine Zeit verschlucken ------------------------
def _sek(folge):
    """Rechnet eine Aktionsfolge (Stunde, Aktion) in Sekunden um."""
    import json as _json
    pfad = os.path.join(tmp, "probe.jsonl")
    alt_file, alt_dir = A.DATA_FILE, A.DATA_DIR
    A.DATA_FILE, A.DATA_DIR = pfad, tmp
    open(pfad, "w").close()
    for stunde, aktion in folge:
        A.append_entry({"id": "p%d" % stunde, "user": "probe", "action": aktion,
                        "ts": "2026-07-01T%02d:00:00+00:00" % stunde})
    wert = A.worked_seconds("probe", "2026-07-01", "2026-07-01")
    A.DATA_FILE, A.DATA_DIR = alt_file, alt_dir
    return wert

ok("normale Folge EIN->AUS ergibt 8h", _sek([(6, "EIN"), (14, "AUS")]) == 8 * 3600)
ok("mit Pause werden Pausen abgezogen",
   _sek([(6, "EIN"), (10, "PAUSE"), (11, "ZURUECK"), (14, "AUS")]) == 7 * 3600)
ok("doppeltes EIN verschluckt die Zeit nicht",
   _sek([(6, "EIN"), (14, "EIN"), (15, "AUS")]) == 9 * 3600)
ok("Beginn ohne Ende zaehlt bis jetzt weiter",
   _sek([(6, "EIN")]) > 0)


# =========================================================================
#  Szenarien aus dem echten Gebrauch
# =========================================================================
print("\n--- Szenarien ---")

def frisch(name, passwort):
    cl = A.app.test_client()
    cl.post("/login", data={"user": name, "password": passwort})
    return cl

def tok_von(cl, pfad="/"):
    m = _re.search(r'name=csrf value="([^"]+)"', cl.get(pfad).get_data(as_text=True))
    assert m, "kein CSRF-Token auf " + pfad
    return m.group(1)

def angemeldet(cl):
    """Wurde man rausgeworfen? Dann leitet / auf den Login um."""
    return cl.get("/").status_code == 200

# --- Voller Arbeitstag ohne Rauswurf --------------------------------------
u = frisch("kiril", "geheim123")
t = tok_von(u)
u.post("/stempeln", data={"action": "AUS", "csrf": t})     # sauberer Start
abfolge = [("EIN", "start"), ("PAUSE", "mittag"), ("ZURUECK", ""), ("AUS", "feierabend")]
raus = []
for aktion, notiz in abfolge:
    r = u.post("/stempeln", data={"action": aktion, "note": notiz, "csrf": t})
    if r.status_code != 302 or not angemeldet(u):
        raus.append(aktion)
ok("ganzer Tag EIN-PAUSE-ZURUECK-AUS ohne Rauswurf", raus == [])
ok("nach Feierabend weiterhin angemeldet", angemeldet(u))
ok("Status nach Feierabend ist ausgestempelt",
   "ausgestempelt" in u.get("/").get_data(as_text=True))

# --- Veraltete Seite: zweimal Feierabend ----------------------------------
r = u.post("/stempeln", data={"action": "AUS", "csrf": t})
ok("zweites Ausstempeln gibt 409", r.status_code == 409)
ok("409 erklaert den Grund statt nackter Fehlerseite",
   "Status hat sich geaendert" in r.get_data(as_text=True))
ok("409 bietet einen Rueckweg", "Zurueck zur Zeiterfassung" in r.get_data(as_text=True))
ok("nach dem 409 immer noch angemeldet", angemeldet(u))

# --- Zurueck-Knopf im Browser ---------------------------------------------
r = u.get("/stempeln")
ok("GET /stempeln erklaert den Fall", "Adresse nicht direkt aufrufbar" in r.get_data(as_text=True))
ok("nach GET /stempeln immer noch angemeldet", angemeldet(u))

# --- Keine veralteten Seiten aus dem Browser-Zwischenspeicher -------------
for pfad in ("/", "/admin", "/login"):
    cl = u if pfad != "/login" else A.app.test_client()
    ok("%s wird nicht zwischengespeichert" % pfad,
       "no-store" in cl.get(pfad).headers.get("Cache-Control", ""))

# --- Loeschen mit Rueckfrage ----------------------------------------------
adm = frisch("chef", "adminpw")
eintrag = A.read_entries()[0]
vorher = len(A.read_entries())

r = adm.get("/admin/loeschen/" + eintrag["id"])
ok("Loeschen zeigt eine Rueckfrage statt 405", r.status_code == 200)
ok("Rueckfrage nennt den Eintrag", eintrag["action"] in r.get_data(as_text=True))
ok("Rueckfrage aendert noch nichts", len(A.read_entries()) == vorher)

tok_del = _re.search(r'name=csrf value="([^"]+)"', r.get_data(as_text=True)).group(1)
r = adm.post("/admin/loeschen/" + eintrag["id"], data={"csrf": tok_del})
ok("Bestaetigung entfernt den Eintrag", r.status_code == 302)
ok("Eintrag ist aus der Liste weg", len(A.read_entries()) == vorher - 1)
ok("nach dem Loeschen immer noch angemeldet", angemeldet(adm))

ok("user kommt nicht an die Rueckfrage",
   u.get("/admin/loeschen/" + A.read_entries()[0]["id"]).status_code == 403)
ok("403 erklaert den Grund",
   "nicht mehr aktuell" in u.get("/admin/loeschen/" + A.read_entries()[0]["id"]).get_data(as_text=True))

# --- Gueltiges HTML: keine Schaltflaeche in einem Link --------------------
import re as _re2
adm2 = frisch("chef", "adminpw")
eid = A.read_entries()[0]["id"]
seiten = {
    "/": u.get("/").get_data(as_text=True),
    "/admin": adm2.get("/admin").get_data(as_text=True),
    "/admin/nachtragen": adm2.get("/admin/nachtragen").get_data(as_text=True),
    "/admin/bearbeiten": adm2.get("/admin/bearbeiten/" + eid).get_data(as_text=True),
    "/admin/loeschen": adm2.get("/admin/loeschen/" + eid).get_data(as_text=True),
    "/login": A.app.test_client().get("/login").get_data(as_text=True),
}
for pfad, html in seiten.items():
    ok("%s: kein <button> in einem <a>" % pfad,
       not _re2.search(r"<a[^>]*>\s*<button", html))
    ok("%s: keine Inline-Skripte (CSP)" % pfad,
       not _re2.search(r"\son(click|submit|change|load)\s*=", html))

r = A.app.test_client().get("/favicon.ico")
ok("Favicon wird ausgeliefert (keine 404 im Log)",
   r.status_code == 200 and r.mimetype == "image/svg+xml")


# =========================================================================
#  Benutzerverwaltung
# =========================================================================
print("\n--- Benutzerverwaltung ---")

def temp_aus(resp):
    m = _re.search(r'<code id=temp>([^<]+)</code>', resp.get_data(as_text=True))
    return m.group(1) if m else None

def benutzer_tok(cl):
    return tok_von(cl, "/admin/benutzer")

chef = frisch("chef", "adminpw")
ct = benutzer_tok(chef)
ok("admin oeffnet Benutzerverwaltung", chef.get("/admin/benutzer").status_code == 200)
ok("user kommt nicht an die Benutzerverwaltung", u.get("/admin/benutzer").status_code == 403)
ok("user darf keinen Benutzer anlegen",
   u.post("/admin/benutzer", data={"name": "boese", "role": "admin",
                                   "csrf": tok_von(u)}).status_code == 403)

# --- Anlegen ---------------------------------------------------------------
ok("Anlegen ohne CSRF -> 403",
   chef.post("/admin/benutzer", data={"name": "lena", "role": "user"}).status_code == 403)
r = chef.post("/admin/benutzer", data={"name": "Lena", "role": "user", "csrf": ct})
ok("Anlegen leitet um (Neu laden schickt nichts doppelt ab)",
   r.status_code == 302 and r.headers["Location"].endswith("/admin/benutzer/einmal"))
r = chef.get("/admin/benutzer/einmal")
temp = temp_aus(r)
ok("Anlegen zeigt ein Einmal-Passwort", r.status_code == 200 and bool(temp))
ok("Name wird kleingeschrieben", "lena" in A.load_users())
ok("neuer Benutzer muss Passwort setzen", A.load_users()["lena"]["must_change"])
roh = open(A.USERS_FILE).read()
ok("Einmal-Passwort steht nicht im Klartext in der Datei", temp not in roh)
ok("Anlegen ist protokolliert", '"by": "chef"' in roh and '"type": "create"' in roh)
r = chef.get("/admin/benutzer/einmal")
ok("Einmal-Passwort erscheint beim Neu laden nicht noch einmal",
   r.status_code == 302 and temp not in chef.get("/admin/benutzer").get_data(as_text=True))
ok("stattdessen ein Hinweis",
   "bereits angezeigt" in chef.get("/admin/benutzer/einmal", follow_redirects=True).get_data(as_text=True))
ok("Neu laden legt keinen zweiten Benutzer an",
   open(A.USERS_FILE).read().count('"type": "create"') == 1)
ok("Benutzerliste zeigt das Passwort nicht mehr",
   temp not in chef.get("/admin/benutzer").get_data(as_text=True))
ok("doppelter Name -> 400",
   chef.post("/admin/benutzer", data={"name": "lena", "role": "user", "csrf": ct}).status_code == 400)
ok("ungueltiger Name -> 400",
   chef.post("/admin/benutzer", data={"name": "a b!", "role": "user", "csrf": ct}).status_code == 400)
ok("unbekannte Rolle -> 400",
   chef.post("/admin/benutzer", data={"name": "otto", "role": "gott", "csrf": ct}).status_code == 400)
ok("neuer Benutzer erscheint beim Nachtragen",
   '<option value="lena"' in chef.get("/admin/nachtragen").get_data(as_text=True))

# --- Erster Login: eigenes Passwort ist Pflicht ---------------------------
lena = A.app.test_client()
r = lena.post("/login", data={"user": "lena", "password": temp})
ok("Login mit Einmal-Passwort fuehrt zum Passwortsetzen",
   r.status_code == 302 and r.headers["Location"].endswith("/passwort/neu"))
ok("Startseite leitet zum Passwortsetzen um",
   lena.get("/").headers.get("Location", "").endswith("/passwort/neu"))
lt = tok_von(lena, "/passwort/neu")
vorher = len(A.read_raw())
lena.post("/stempeln", data={"action": "EIN", "csrf": lt})
ok("Stempeln vor dem Passwortsetzen schreibt nichts", len(A.read_raw()) == vorher)

def pw(cl, alt, neu, neu2=None, pfad="/passwort/neu"):
    return cl.post(pfad, data={"alt": alt, "neu": neu,
                               "neu2": neu if neu2 is None else neu2,
                               "csrf": tok_von(cl, pfad)})

ok("falsches Einmal-Passwort -> 400", pw(lena, "falsch", "lenaspasswort").status_code == 400)
ok("zu kurzes Passwort -> 400", pw(lena, temp, "kurz").status_code == 400)
ok("ungleiche Wiederholung -> 400",
   pw(lena, temp, "lenaspasswort", "lenaspasswortX").status_code == 400)
ok("gleiches Passwort wie vorher -> 400", pw(lena, temp, temp).status_code == 400)
ok("Passwortsetzen ohne CSRF -> 403",
   lena.post("/passwort/neu", data={"alt": temp, "neu": "lenaspasswort",
                                "neu2": "lenaspasswort"}).status_code == 403)
r = pw(lena, temp, "lenaspasswort")
ok("eigenes Passwort gesetzt", r.status_code == 302)
ok("danach normal angemeldet", angemeldet(lena))
ok("Pflicht ist erfuellt", not A.load_users()["lena"]["must_change"])
ok("Einmal-Passwort gilt nicht mehr",
   A.app.test_client().post("/login", data={"user": "lena", "password": temp}).status_code == 401)
ok("neues Passwort funktioniert",
   A.app.test_client().post("/login", data={"user": "lena", "password": "lenaspasswort"}).status_code == 302)

# --- Zuruecksetzen: Wechsel verlangen, altes Passwort gilt fuer den Login --
digest_vorher = A.load_users()["lena"]["digest"]
r = chef.post("/admin/benutzer/lena/reset", data={"art": "wechsel", "csrf": ct},
              follow_redirects=True)
ok("Wechsel verlangen bestaetigt auf der Benutzerliste",
   r.status_code == 200 and "muss beim naechsten Login" in r.get_data(as_text=True))
ok("Wechsel verlangen zeigt kein Einmal-Passwort", temp_aus(r) is None)
ok("Passwort selbst bleibt unveraendert", A.load_users()["lena"]["digest"] == digest_vorher)
ok("Liste markiert die Pflicht",
   "muss Passwort setzen" in chef.get("/admin/benutzer").get_data(as_text=True))
ok("laufende Sitzung landet beim naechsten Klick beim Passwortsetzen",
   lena.get("/").headers.get("Location", "").endswith("/passwort/neu"))
lena = A.app.test_client()
r = lena.post("/login", data={"user": "lena", "password": "lenaspasswort"})
ok("Login mit dem bisherigen Passwort klappt",
   r.status_code == 302 and r.headers["Location"].endswith("/passwort/neu"))
vorher = len(A.read_raw())
lena.post("/stempeln", data={"action": "EIN", "csrf": tok_von(lena, "/passwort/neu")})
ok("Stempeln vor dem Wechsel schreibt nichts", len(A.read_raw()) == vorher)
ok("Wechsel mit dem bisherigen Passwort", pw(lena, "lenaspasswort", "lenaswechsel1").status_code == 302)
ok("danach wieder normal angemeldet", angemeldet(lena) and not A.load_users()["lena"]["must_change"])
ok("Zuruecksetzen ohne Art -> 400",
   chef.post("/admin/benutzer/lena/reset", data={"csrf": ct}).status_code == 400)

# --- Zuruecksetzen: Einmal-Passwort, altes Passwort sofort ungueltig ------
r = chef.post("/admin/benutzer/lena/reset", data={"art": "einmal", "csrf": ct},
              follow_redirects=True)
temp2 = temp_aus(r)
ok("Zuruecksetzen zeigt neues Einmal-Passwort", bool(temp2) and temp2 != temp)
ok("Zuruecksetzen beendet die laufende Sitzung", not angemeldet(lena))
ok("altes Passwort gilt nicht mehr",
   A.app.test_client().post("/login", data={"user": "lena", "password": "lenaswechsel1"}).status_code == 401)
lena = A.app.test_client()
ok("Einmal-Passwort fuehrt wieder zum Passwortsetzen",
   lena.post("/login", data={"user": "lena", "password": temp2}).headers["Location"].endswith("/passwort/neu"))
ok("Admin sieht das Passwort nirgends",
   "lenaspasswort" not in open(A.USERS_FILE).read()
   and temp2 not in chef.get("/admin/benutzer").get_data(as_text=True))
ok("eigenes Passwort nicht ueber den Reset",
   "Das eigene Passwort bitte" in chef.post("/admin/benutzer/chef/reset", data={
       "art": "einmal", "csrf": ct}, follow_redirects=True).get_data(as_text=True))
ok("unbekannter Benutzer -> 404",
   chef.post("/admin/benutzer/niemand/reset", data={"art": "einmal", "csrf": ct}).status_code == 404)
ok("user darf nicht zuruecksetzen",
   u.post("/admin/benutzer/lena/reset", data={"art": "wechsel", "csrf": tok_von(u)}).status_code == 403)
pw(lena, temp2, "lenasneues1")

# --- Rollen ----------------------------------------------------------------
ok("lena ist noch user", lena.get("/admin").status_code == 403)
chef.post("/admin/benutzer/lena/rolle", data={"role": "admin", "csrf": ct})
ok("Rolle wirkt sofort, ohne neuen Login", lena.get("/admin").status_code == 200)
chef.post("/admin/benutzer/lena/rolle", data={"role": "user", "csrf": ct})
ok("Rueckstufung wirkt sofort", lena.get("/admin").status_code == 403)
ok("unbekannte Rolle beim Aendern -> 400",
   chef.post("/admin/benutzer/lena/rolle", data={"role": "gott", "csrf": ct}).status_code == 400)
ok("letzter Admin kann sich nicht zurueckstufen",
   "mindestens ein aktiver Admin" in chef.post("/admin/benutzer/chef/rolle", data={
       "role": "user", "csrf": ct}, follow_redirects=True).get_data(as_text=True)
   and A.load_users()["chef"]["role"] == "admin")

# --- Deaktivieren ----------------------------------------------------------
stempel_vorher = len([e for e in A.read_entries() if e["user"] == "lena"])
lena.post("/stempeln", data={"action": "EIN", "csrf": tok_von(lena)})
chef.post("/admin/benutzer/lena/aktiv", data={"aktiv": "0", "csrf": ct})
ok("Deaktivieren beendet die Sitzung", not angemeldet(lena))
ok("deaktiviert kein Login",
   A.app.test_client().post("/login", data={"user": "lena", "password": "lenasneues1"}).status_code == 401)
ok("Stempelungen bleiben erhalten",
   len([e for e in A.read_entries() if e["user"] == "lena"]) == stempel_vorher + 1)
ok("Liste zeigt deaktiviert", "deaktiviert" in chef.get("/admin/benutzer").get_data(as_text=True))
ok("sich selbst deaktivieren wird abgelehnt",
   "nicht selbst deaktivieren" in chef.post("/admin/benutzer/chef/aktiv", data={
       "aktiv": "0", "csrf": ct}, follow_redirects=True).get_data(as_text=True)
   and A.load_users()["chef"]["active"])
chef.post("/admin/benutzer/lena/aktiv", data={"aktiv": "1", "csrf": ct})
ok("nach Aktivieren wieder Login",
   A.app.test_client().post("/login", data={"user": "lena", "password": "lenasneues1"}).status_code == 302)

# --- Zweiter Admin: Rueckstufung dann erlaubt ------------------------------
chef.post("/admin/benutzer/lena/rolle", data={"role": "admin", "csrf": ct})
r = chef.post("/admin/benutzer/chef/rolle", data={"role": "user", "csrf": ct})
ok("mit zweitem Admin darf man sich zurueckstufen",
   r.status_code == 302 and A.load_users()["chef"]["role"] == "user")
ok("zurueckgestufter landet auf der Startseite", r.headers["Location"].endswith("/"))
lena_adm = frisch("lena", "lenasneues1")
lena_adm.post("/admin/benutzer/chef/rolle", data={"role": "admin", "csrf": benutzer_tok(lena_adm)})
ok("Admin aus dem Secret laesst sich wieder hochstufen", A.load_users()["chef"]["role"] == "admin")

# --- Start-Benutzer aus dem Secret aendern ihr Passwort in der App --------
k = frisch("kiril", "geheim123")
ok("Passwort aendern ist fuer jeden erreichbar", k.get("/passwort").status_code == 200)
ok("Start-Benutzer aendert sein Passwort", pw(k, "geheim123", "kirilsneues1", pfad="/passwort").status_code == 302)
ok("Sitzung bleibt nach eigener Aenderung gueltig", angemeldet(k))
ok("altes Secret-Passwort gilt nicht mehr",
   A.app.test_client().post("/login", data={"user": "kiril", "password": "geheim123"}).status_code == 401)

# --- Neue Seiten halten dieselben Regeln ein -------------------------------
for pfad, html in {"/admin/benutzer": chef.get("/admin/benutzer").get_data(as_text=True),
                   "/passwort": k.get("/passwort").get_data(as_text=True)}.items():
    ok("%s: kein <button> in einem <a>" % pfad, not _re2.search(r"<a[^>]*>\s*<button", html))
    ok("%s: keine Inline-Skripte (CSP)" % pfad,
       not _re2.search(r"\son(click|submit|change|load)\s*=", html))
chef.post("/admin/benutzer", data={"name": "temp1", "role": "user", "csrf": ct})
ok("Einmal-Passwort-Seite wird nicht zwischengespeichert",
   "no-store" in chef.get("/admin/benutzer/einmal").headers.get("Cache-Control", ""))


# =========================================================================
#  Navigation: Zurueck, Neu laden, alte Seiten
# =========================================================================
print("\n--- Navigation ---")

# Die Tests davor ueben viele Fehl-Logins; ohne Reset griffe die Login-Bremse.
A._login_attempts.clear()

# Pflicht-Wechsel: die Seite gibt es nur, solange er aussteht.
n = A.app.test_client()
chef.post("/admin/benutzer", data={"name": "nora", "role": "user", "csrf": ct})
nt = temp_aus(chef.get("/admin/benutzer/einmal"))
n.post("/login", data={"user": "nora", "password": nt})
ok("waehrend des Pflicht-Wechsels fuehrt /passwort zur Pflichtseite",
   n.get("/passwort").headers.get("Location", "").endswith("/passwort/neu"))
ok("waehrend des Pflicht-Wechsels fuehrt der Login zur Pflichtseite",
   n.get("/login", follow_redirects=True).request.path == "/passwort/neu")
ok("waehrend des Pflicht-Wechsels ist die Admin-Seite gesperrt",
   n.get("/admin/benutzer").headers.get("Location", "").endswith("/passwort/neu"))
r = pw(n, nt, "norasneues1")
ok("nach dem Wechsel geht es zur Startseite", r.headers.get("Location", "").endswith("/"))
ok("Startseite bestaetigt das gespeicherte Passwort einmal",
   "Passwort gespeichert" in n.get("/").get_data(as_text=True)
   and "Passwort gespeichert" not in n.get("/").get_data(as_text=True))
r = n.get("/passwort/neu")
ok("Zurueck auf die Pflichtseite fuehrt zur Startseite",
   r.status_code == 302 and r.headers["Location"].endswith("/"))
ok("Pflichtformular erneut abschicken aendert nichts",
   n.post("/passwort/neu", data={"alt": "norasneues1", "neu": "nochmal123",
                                 "neu2": "nochmal123", "csrf": tok_von(n)}).status_code == 302
   and A.app.test_client().post("/login", data={"user": "nora",
                                                "password": "norasneues1"}).status_code == 302)

# Angemeldet: Zurueck auf den Login zeigt kein Formular.
r = n.get("/login")
ok("angemeldet: /login leitet zur Startseite", r.status_code == 302 and r.headers["Location"].endswith("/"))
ok("abgemeldet: /login zeigt das Formular", A.app.test_client().get("/login").status_code == 200)

# Abmelden: danach ist jede geschuetzte Seite zu, auch per Zurueck.
lt = tok_von(n)
n.post("/logout", data={"csrf": lt})
for pfad in ("/", "/passwort", "/passwort/neu", "/admin", "/admin/benutzer", "/admin/benutzer/einmal"):
    ok("nach Abmelden: %s fuehrt zum Login" % pfad,
       n.get(pfad).headers.get("Location", "").endswith("/login"))
ok("nach Abmelden: altes Formular abschicken wirkt nicht",
   n.post("/stempeln", data={"action": "EIN", "csrf": lt}).headers.get("Location", "").endswith("/login"))

# Einmal-Passwort: Admin meldet sich ab, bevor er es angesehen hat.
adm_x = frisch("chef", "adminpw")
adm_x.post("/admin/benutzer/nora/reset", data={"art": "einmal", "csrf": benutzer_tok(adm_x)})
adm_x.post("/logout", data={"csrf": tok_von(adm_x)})
adm_x = frisch("chef", "adminpw")
ok("Einmal-Passwort ueberlebt das Abmelden nicht",
   adm_x.get("/admin/benutzer/einmal").status_code == 302)

# Jede Aktion der Benutzerverwaltung endet mit einer Umleitung.
for pfad, daten in (("/admin/benutzer/nora/reset", {"art": "wechsel"}),
                    ("/admin/benutzer/nora/rolle", {"role": "user"}),
                    ("/admin/benutzer/nora/aktiv", {"aktiv": "1"}),
                    ("/admin/benutzer/chef/aktiv", {"aktiv": "0"})):
    ok("POST %s leitet um" % pfad,
       adm_x.post(pfad, data=dict(daten, csrf=benutzer_tok(adm_x))).status_code == 302)

# Alte Seiten nach dem Loeschen.
weg = A.read_entries()[0]["id"]
adm_x.post("/admin/loeschen/" + weg, data={"csrf": tok_von(adm_x)})
for pfad in ("/admin/loeschen/" + weg, "/admin/bearbeiten/" + weg):
    r = adm_x.get(pfad)
    ok("Zurueck auf %s nach dem Loeschen: 404 mit Rueckweg" % pfad.rsplit("/", 1)[0],
       r.status_code == 404 and "Zurueck zur Zeiterfassung" in r.get_data(as_text=True))
ok("altes Loeschformular erneut abschicken: 404",
   adm_x.post("/admin/loeschen/" + weg, data={"csrf": tok_von(adm_x)}).status_code == 404)

# Zurueckgestuft: alte Admin-Seiten sind zu.
adm_x.post("/admin/benutzer/lena/rolle", data={"role": "user", "csrf": benutzer_tok(adm_x)})
lena_alt = frisch("lena", "lenasneues1")
ok("zurueckgestufter Admin kommt per Zurueck nicht mehr an /admin/benutzer",
   lena_alt.get("/admin/benutzer").status_code == 403)

# Neue Seiten: gleiche Regeln
for pfad in ("/passwort/neu",):
    m = A.app.test_client()
    chef2 = frisch("chef", "adminpw")
    chef2.post("/admin/benutzer", data={"name": "pia", "role": "user", "csrf": benutzer_tok(chef2)})
    m.post("/login", data={"user": "pia", "password": temp_aus(chef2.get("/admin/benutzer/einmal"))})
    html = m.get(pfad).get_data(as_text=True)
    ok("%s: keine Inline-Skripte (CSP)" % pfad, not _re2.search(r"\son(click|submit|change|load)\s*=", html))
    ok("%s wird nicht zwischengespeichert" % pfad, "no-store" in m.get(pfad).headers.get("Cache-Control", ""))

print("\n%d Fehler" % len(fails))
sys.exit(1 if fails else 0)
