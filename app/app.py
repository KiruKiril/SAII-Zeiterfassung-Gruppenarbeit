"""Zeiterfassung - minimaler, gehaerteter Stempel-Service.

Aktionen: EIN -> PAUSE -> ZURUECK -> AUS
Persistenz: append-only JSONL unter DATA_DIR (default /data), PVC-gemountet.
"""
import fcntl
import hashlib
import hmac
import json
import os
import re
import secrets
import time
import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from functools import wraps

from flask import (Flask, Response, abort, flash, g, redirect,
                   render_template_string, request, session, url_for)

DATA_DIR = os.environ.get("DATA_DIR", "/data")
DATA_FILE = os.path.join(DATA_DIR, "times.jsonl")
USERS_FILE = os.path.join(DATA_DIR, "users.jsonl")

# Gespeichert wird immer UTC; angezeigt und eingegeben wird Ortszeit.
TZ = ZoneInfo(os.environ.get("ZE_TZ", "Europe/Zurich"))

ACTIONS = ("EIN", "PAUSE", "ZURUECK", "AUS")
# Zustandsautomat: welcher Status erlaubt welche Aktion, und wohin fuehrt sie.
TRANSITIONS = {
    "AUS": {"EIN": "EIN"},
    "EIN": {"PAUSE": "PAUSE", "AUS": "AUS"},
    "PAUSE": {"ZURUECK": "EIN", "AUS": "AUS"},
}
LABELS = {"EIN": "Einstempeln", "PAUSE": "Pause", "ZURUECK": "Zurueck",
          "AUS": "Ausstempeln"}
STATUS_TEXT = {"AUS": "ausgestempelt", "EIN": "arbeitet", "PAUSE": "in Pause"}

USER_RE = re.compile(r"^[a-z0-9_.-]{2,32}$")
ROLES = ("user", "admin")
NOTE_MAX = 200
PW_MIN = 8
PW_ITER = 240_000

app = Flask(__name__)


# --------------------------------------------------------------------------
# Konfiguration / Secrets - kommen ausschliesslich aus der Umgebung.
# --------------------------------------------------------------------------
def _load_secret_key():
    key = os.environ.get("SECRET_KEY", "")
    if key:
        return key
    if os.environ.get("ZE_ENV") == "prod":
        raise RuntimeError("SECRET_KEY ist in prod zwingend erforderlich")
    # Nur fuer lokale Entwicklung: ephemer, invalidiert Sessions bei Neustart.
    return secrets.token_hex(32)


def _parse_users(raw):
    """ZE_USERS = 'name:pbkdf2_sha256$iter$salt$hash:rolle,...'"""
    users = {}
    for entry in filter(None, (e.strip() for e in raw.split(","))):
        parts = entry.split(":")
        if len(parts) != 3:
            continue
        name, digest, role = parts
        if USER_RE.match(name) and role in ROLES:
            users[name] = {"digest": digest, "role": role}
    return users


app.secret_key = _load_secret_key()
# Start-Benutzer aus dem Secret. Was Admins in der App aendern, liegt in
# users.jsonl und wird beim Lesen darueber gelegt (siehe load_users).
SEED_USERS = _parse_users(os.environ.get("ZE_USERS", ""))
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Strict",
    SESSION_COOKIE_SECURE=os.environ.get("ZE_ENV") == "prod",
    MAX_CONTENT_LENGTH=16 * 1024,
)


def verify_password(digest, password):
    """Konstantzeit-Pruefung gegen pbkdf2_sha256$iterations$salt$hash."""
    try:
        algo, iterations, salt, expected = digest.split("$")
        if algo != "pbkdf2_sha256":
            return False
        calc = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt), int(iterations)
        ).hex()
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(calc, expected)


def hash_password(password):
    """Gleiches Format wie hashpw.py, damit Secret und App sich verstehen."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PW_ITER).hex()
    return f"pbkdf2_sha256${PW_ITER}${salt.hex()}${digest}"


def _pw_marker(digest):
    """Steht in der Sitzung. Aendert sich das Passwort, passt er nicht mehr
    und alte Anmeldungen sind ungueltig - ohne den Hash ins Cookie zu legen."""
    return hashlib.sha256(digest.encode()).hexdigest()[:16]


def einmal_passwort():
    return secrets.token_urlsafe(9)


# --------------------------------------------------------------------------
# Persistenz - append-only, mit Lock und fsync, damit ein Pod-Kill nichts frisst.
# --------------------------------------------------------------------------
def _append(path, entry):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    line = json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n"
    with open(path, "a", encoding="utf-8") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            fh.write(line)
            fh.flush()
            os.fsync(fh.fileno())
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def append_entry(entry):
    _append(DATA_FILE, entry)


def read_raw():
    """Alle Zeilen des Logs in Schreibreihenfolge - inklusive Korrekturen."""
    return _read_jsonl(DATA_FILE)


def _read_jsonl(path):
    if not os.path.exists(path):
        return []
    out = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue  # beschaedigte Zeile ueberspringen, nie crashen
    return out


def load_users():
    """Benutzer wie bei den Zeiten: nichts wird ueberschrieben, Aenderungen
    werden angehaengt und beim Lesen angewendet. Gelesen wird bei jeder
    Anfrage, weil mehrere Pods dieselbe Datei teilen - ein Cache in einem Pod
    wuesste nichts von einem Benutzer, den ein anderer Pod angelegt hat."""
    users = {n: dict(r, active=True, must_change=False)
             for n, r in SEED_USERS.items()}
    for rec in _read_jsonl(USERS_FILE):
        name, kind = rec.get("user") or "", rec.get("type")
        if kind == "create":
            if USER_RE.match(name) and rec.get("role") in ROLES:
                users[name] = {"digest": rec.get("digest", ""), "role": rec["role"],
                               "active": True, "must_change": bool(rec.get("must_change"))}
            continue
        u = users.get(name)
        if u is None:
            continue
        if kind == "password":
            u["digest"] = rec.get("digest", "")
            u["must_change"] = bool(rec.get("must_change"))
        elif kind == "must_change":
            u["must_change"] = bool(rec.get("must_change"))
        elif kind == "role" and rec.get("role") in ROLES:
            u["role"] = rec["role"]
        elif kind == "active":
            u["active"] = bool(rec.get("active"))
    return users


def user_event(kind, name, **fields):
    _append(USERS_FILE, dict(fields, type=kind, user=name, by=session.get("user"),
                             at=datetime.now(timezone.utc).isoformat()))


def _legacy_id(rec):
    """Eintraege aus der Zeit vor den IDs bekommen eine stabile Ersatz-ID."""
    return "L" + hashlib.sha256(
        f"{rec.get('ts')}|{rec.get('user')}".encode()).hexdigest()[:11]


def effective_entries():
    """Das Log ist append-only: Korrekturen ueberschreiben nichts, sondern
    werden beim Lesen auf den Originaleintrag angewendet. So bleibt
    nachvollziehbar, wer wann was geaendert hat."""
    base, order = {}, []
    for rec in read_raw():
        kind = rec.get("type", "stamp")
        if kind == "stamp":
            rid = rec.get("id") or _legacy_id(rec)
            base[rid] = dict(rec, id=rid)
            order.append(rid)
        elif kind in ("correction", "delete"):
            target = base.get(rec.get("target"))
            if target is None:
                continue
            if kind == "delete":
                target["deleted"] = True
            else:
                for field in ("action", "note", "ts"):
                    if field in rec:
                        target[field] = rec[field]
            target["edited_by"] = rec.get("by")
            target["edited_at"] = rec.get("at")
    live = [base[i] for i in order if not base[i].get("deleted")]
    live.sort(key=lambda r: r.get("ts", ""), reverse=True)
    return live


def read_entries(user=None, limit=None):
    out = [r for r in effective_entries() if user is None or r.get("user") == user]
    return out[:limit] if limit else out


def find_entry(entry_id):
    for rec in effective_entries():
        if rec["id"] == entry_id:
            return rec
    return None


def clean_note(raw):
    note = (raw or "").strip()[:NOTE_MAX]
    return "".join(ch for ch in note if ch.isprintable())


FILTER_KEYS = ("von", "bis", "user", "action", "q")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def current_filters(source):
    """Liest nur bekannte Filterfelder - nichts aus der URL landet ungeprueft
    in einer Weiterleitung."""
    out = {}
    for key in FILTER_KEYS:
        val = (source.get(key) or "").strip()[:64]
        if not val:
            continue
        if key in ("von", "bis") and not DATE_RE.match(val):
            continue
        if key == "action" and val not in ACTIONS:
            continue
        out[key] = val
    return out


def apply_filters(entries, f):
    von, bis = f.get("von"), f.get("bis")
    user, action = f.get("user"), f.get("action")
    needle = (f.get("q") or "").lower()
    out = []
    for e in entries:
        day = local_day(e.get("ts") or "")
        if von and day < von:
            continue
        if bis and day > bis:
            continue
        if user and e.get("user") != user:
            continue
        if action and e.get("action") != action:
            continue
        if needle and needle not in (e.get("note") or "").lower():
            continue
        out.append(e)
    return out


def known_users(entries):
    return sorted(set(load_users()) | {e.get("user") for e in entries if e.get("user")})


def to_local(iso):
    return datetime.fromisoformat(iso).astimezone(TZ)


def fmt_local(iso):
    """Anzeigeformat in Ortszeit, z.B. '19.09.2026 17:04'."""
    try:
        return to_local(iso).strftime("%d.%m.%Y %H:%M")
    except (ValueError, TypeError):
        return "?"


def input_local(iso):
    """Wert fuer ein datetime-local-Feld, in Ortszeit."""
    try:
        return to_local(iso).strftime("%Y-%m-%dT%H:%M")
    except (ValueError, TypeError):
        return ""


def local_day(iso):
    """Kalendertag in Ortszeit - massgeblich fuer Filter und Tagessumme."""
    try:
        return to_local(iso).date().isoformat()
    except (ValueError, TypeError):
        return ""


def parse_form_ts(raw):
    """datetime-local liefert Ortszeit 'YYYY-MM-DDTHH:MM' -> UTC. None bei Unsinn."""
    try:
        naiv = datetime.fromisoformat((raw or "").strip())
    except ValueError:
        return None
    return naiv.replace(tzinfo=TZ).astimezone(timezone.utc).isoformat()


def current_status(user):
    for rec in read_entries(user):
        action = rec.get("action")
        if action == "EIN":
            return "EIN"
        if action == "PAUSE":
            return "PAUSE"
        if action == "ZURUECK":
            return "EIN"
        if action == "AUS":
            return "AUS"
    return "AUS"


def worked_seconds(user, von=None, bis=None):
    """Summiert EIN/ZURUECK -> PAUSE/AUS Intervalle, optional auf einen
    Zeitraum begrenzt. Tage zaehlen nach Ortszeit."""
    total, start = 0.0, None
    for rec in reversed(read_entries(user)):  # chronologisch
        try:
            ts = datetime.fromisoformat(rec["ts"])
        except (KeyError, ValueError):
            continue
        tag = local_day(rec["ts"])
        if (von and tag < von) or (bis and tag > bis):
            continue
        action = rec.get("action")
        if action in ("EIN", "ZURUECK"):
            # Zweimal Beginn ohne Ende dazwischen kann durch einen Nachtrag
            # oder eine Korrektur entstehen. Das offene Intervall wird hier
            # geschlossen, statt den Startzeitpunkt zu ueberschreiben - sonst
            # verschwindet die Zeit dazwischen stillschweigend.
            if start is not None:
                total += max(0.0, (ts - start).total_seconds())
            start = ts
        elif action in ("PAUSE", "AUS") and start is not None:
            total += max(0.0, (ts - start).total_seconds())
            start = None
    if start is not None:  # laeuft gerade noch
        total += (datetime.now(timezone.utc) - start).total_seconds()
    return int(total)


def worked_seconds_today(user):
    heute = datetime.now(TZ).date().isoformat()
    return worked_seconds(user, von=heute, bis=heute)


def hhmm(seconds):
    return "%dh %02dmin" % (seconds // 3600, seconds % 3600 // 60)


# --------------------------------------------------------------------------
# Auth, CSRF, Login-Bremse
# --------------------------------------------------------------------------
_login_attempts = {}


def rate_limited(ip):
    now = time.time()
    hits = [t for t in _login_attempts.get(ip, []) if now - t < 60]
    _login_attempts[ip] = hits
    return len(hits) >= 5


def note_failure(ip):
    _login_attempts.setdefault(ip, []).append(time.time())


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def current_user():
    """Benutzer der Sitzung - nur solange er aktiv ist und sein Passwort seit
    der Anmeldung nicht geaendert oder zurueckgesetzt wurde. Die Rolle kommt
    jedes Mal frisch aus der Benutzerliste, nicht aus dem Cookie."""
    name = session.get("user")
    rec = load_users().get(name) if name else None
    if not rec or not rec["active"] or session.get("pw") != _pw_marker(rec["digest"]):
        return None
    return dict(rec, name=name)


def login_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        g.user = current_user()
        if g.user is None:
            session.clear()
            return redirect(url_for("login"))
        # Steht ein Passwortwechsel aus, geht es erst weiter, wenn er erledigt ist.
        if g.user["must_change"] and request.endpoint not in ("passwort_neu", "logout"):
            return redirect(url_for("passwort_neu"))
        return fn(*a, **kw)
    return wrapper


app.jinja_env.filters["lokal"] = fmt_local
app.jinja_env.filters["lokalinput"] = input_local


FEHLERTEXTE = {
    400: ("Eingabe unvollstaendig",
          "Ein Feld war leer oder hatte ein Format, das nicht gelesen werden "
          "konnte. Bitte noch einmal ausfuellen."),
    403: ("Seite war nicht mehr aktuell",
          "Das kann zwei Gruende haben: die Seite lag zu lange offen und ihr "
          "Sicherheitsmerkmal ist abgelaufen, oder die Aktion ist deiner Rolle "
          "nicht erlaubt. Lade die Seite neu und versuche es noch einmal."),
    404: ("Seite nicht gefunden",
          "Diese Adresse gibt es nicht. Moeglicherweise wurde der Eintrag "
          "inzwischen entfernt."),
    405: ("Adresse nicht direkt aufrufbar",
          "Diese Adresse beantwortet nur abgeschickte Formulare. Das passiert "
          "zum Beispiel, wenn im Browser nach dem Stempeln auf Zurueck oder "
          "Neu laden geklickt wird."),
    409: ("Status hat sich geaendert",
          "Die Seite zeigte noch den alten Stand. Zwischen Einstempeln, Pause "
          "und Ausstempeln ist nur die jeweils passende Aktion moeglich. Lade "
          "die Seite neu, dann stimmen die Schaltflaechen wieder."),
}


@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(405)
@app.errorhandler(409)
def freundlicher_fehler(err):
    """Nie eine nackte Fehlerseite: immer erklaeren und einen Rueckweg zeigen."""
    titel, text = FEHLERTEXTE.get(
        err.code, ("Etwas ist schiefgelaufen", "Bitte versuche es noch einmal."))
    ziel = url_for("index") if current_user() else url_for("login")
    return render_template_string(
        FEHLER_HTML, titel=titel, text=text, ziel=ziel, code=err.code), err.code


@app.after_request
def security_headers(resp):
    # Ohne no-store zeigt der Zurueck-Knopf eine alte Seite mit falschen
    # Schaltflaechen - ein Klick darauf endete dann in einem 409.
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
    resp.headers["Pragma"] = "no-cache"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'"
    return resp


# --------------------------------------------------------------------------
# Health / Readiness - getrennte Semantik fuer Kubernetes.
# --------------------------------------------------------------------------
# Jeder Browser fragt /favicon.ico an; ohne Antwort steht das Log voller 404er.
FAVICON = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
    b'<circle cx="16" cy="16" r="14" fill="#2563eb"/>'
    b'<path d="M16 8.5V16l5 3" stroke="#fff" stroke-width="2.6" fill="none"'
    b' stroke-linecap="round" stroke-linejoin="round"/></svg>'
)


@app.get("/favicon.ico")
def favicon():
    resp = Response(FAVICON, mimetype="image/svg+xml")
    resp.headers["Cache-Control"] = "public, max-age=86400"
    return resp


@app.get("/health")
def health():
    """Liveness: Prozess reagiert. Kein I/O, damit ein volles PVC keinen Restart ausloest."""
    return {"status": "ok", "ts": datetime.now(timezone.utc).isoformat()}, 200


@app.get("/ready")
def ready():
    """Readiness: Datenverzeichnis wirklich beschreibbar, sonst aus dem Service nehmen."""
    probe = os.path.join(DATA_DIR, ".ready")
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(probe, "w", encoding="utf-8") as fh:
            fh.write(str(time.time()))
        os.remove(probe)
    except OSError as exc:
        return {"status": "unavailable", "detail": exc.__class__.__name__}, 503
    return {"status": "ready", "data_dir": DATA_DIR}, 200


# --------------------------------------------------------------------------
# Views
# --------------------------------------------------------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    # Wer angemeldet ist und per Zurueck auf dem Login landet, bekommt kein
    # Formular, sondern die Seite, auf die er gehoert.
    if request.method == "GET" and current_user():
        return redirect(url_for("index"))
    error = None
    if request.method == "POST":
        ip = request.remote_addr or "unknown"
        if rate_limited(ip):
            return render_template_string(
                LOGIN_HTML, error="Zu viele Versuche. Bitte kurz warten."), 429
        name = (request.form.get("user") or "").strip().lower()
        password = request.form.get("password") or ""
        record = load_users().get(name)
        if (record and record["active"] and USER_RE.match(name)
                and verify_password(record["digest"], password)):
            session.clear()
            session["user"] = name
            session["pw"] = _pw_marker(record["digest"])
            csrf_token()
            return redirect(url_for("passwort_neu" if record["must_change"] else "index"))
        note_failure(ip)
        error = "Login fehlgeschlagen."  # keine Auskunft ob User existiert
    return render_template_string(LOGIN_HTML, error=error), (401 if error else 200)


THEME_COOKIE = "design"


def _theme():
    """Gewaehltes Erscheinungsbild; ohne Wahl folgt der Browser (auto)."""
    wert = request.cookies.get(THEME_COOKIE)
    return wert if wert in ("light", "dark") else "auto"


@app.context_processor
def theme_kontext():
    return {"theme": _theme()}


@app.post("/design")
def design():
    """Merkt hell/dunkel in einem eigenen Cookie. Es ueberlebt Login und Logout
    (dort wird die Sitzung geleert) und braucht keine Anmeldung."""
    modus = request.form.get("modus")
    ziel = request.form.get("weiter") or "/"
    if not ziel.startswith("/") or ziel.startswith("//") or "\\" in ziel:
        ziel = "/"
    resp = redirect(ziel)
    if modus in ("light", "dark"):
        resp.set_cookie(THEME_COOKIE, modus, max_age=365 * 24 * 3600,
                        httponly=True, samesite="Strict",
                        secure=os.environ.get("ZE_ENV") == "prod")
    return resp


@app.post("/logout")
@login_required
def logout():
    check_csrf()
    session.clear()
    return redirect(url_for("login"))


@app.get("/")
@login_required
def index():
    user = g.user["name"]
    role = g.user["role"]
    status = current_status(user)
    secs = worked_seconds_today(user)
    return render_template_string(
        INDEX_HTML,
        user=user, role=role, status=status,
        status_text=STATUS_TEXT[status],
        allowed=TRANSITIONS[status],
        labels=LABELS,
        entries=read_entries(user, limit=15),
        today=hhmm(secs),
        csrf=csrf_token(),
    )


@app.post("/stempeln")
@login_required
def stempeln():
    check_csrf()
    user = session["user"]
    action = (request.form.get("action") or "").upper()
    if action not in ACTIONS:
        abort(400)
    status = current_status(user)
    if action not in TRANSITIONS[status]:
        abort(409)  # z.B. zweimal EIN hintereinander
    append_entry({
        "id": uuid.uuid4().hex[:12],
        "ts": datetime.now(timezone.utc).isoformat(),
        "user": user,
        "action": action,
        "note": clean_note(request.form.get("note")),
    })
    return redirect(url_for("index"))


@app.route("/passwort", methods=["GET", "POST"])
@login_required
def passwort():
    """Freiwillig das eigene Passwort aendern."""
    return _passwort_formular(zwang=False)


@app.route("/passwort/neu", methods=["GET", "POST"])
@login_required
def passwort_neu():
    """Pflicht-Wechsel nach Reset oder Einmal-Passwort. Die Seite gibt es nur,
    solange der Wechsel aussteht - danach fuehrt auch der Zurueck-Knopf
    nicht mehr hierher, sondern zur Startseite."""
    if not g.user["must_change"]:
        return redirect(url_for("index"))
    return _passwort_formular(zwang=True)


def _passwort_formular(zwang):
    error = None
    if request.method == "POST":
        check_csrf()
        alt = request.form.get("alt") or ""
        neu = request.form.get("neu") or ""
        if not verify_password(g.user["digest"], alt):
            error = "Das bisherige Passwort stimmt nicht."
        elif len(neu) < PW_MIN:
            error = "Das neue Passwort braucht mindestens %d Zeichen." % PW_MIN
        elif neu != (request.form.get("neu2") or ""):
            error = "Die beiden neuen Passwoerter stimmen nicht ueberein."
        elif neu == alt:
            error = "Das neue Passwort muss sich vom bisherigen unterscheiden."
        else:
            digest = hash_password(neu)
            user_event("password", g.user["name"], digest=digest, must_change=False)
            session["pw"] = _pw_marker(digest)  # diese Sitzung bleibt gueltig
            flash("Passwort gespeichert.", "info")
            return redirect(url_for("index"))
    return render_template_string(
        PASSWORT_HTML, error=error, zwang=zwang, pw_min=PW_MIN,
        csrf=csrf_token()), (400 if error else 200)


def admin_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        if g.user["role"] != "admin":
            abort(403)  # RBAC: nur Rolle admin sieht und aendert fremde Daten
        return fn(*a, **kw)
    return wrapper


def check_csrf():
    if not hmac.compare_digest(request.form.get("csrf", ""), session.get("csrf", "")):
        abort(403)


@app.get("/admin")
@login_required
@admin_required
def admin():
    f = current_filters(request.args)
    alle = read_entries()
    treffer = apply_filters(alle, f)

    # Erfasste Zeit je Benutzer im gewaehlten Zeitraum. Die Aktion wird dabei
    # bewusst ignoriert: fuer ein Intervall braucht es Anfang UND Ende.
    betroffen = [f["user"]] if f.get("user") else known_users(alle)
    summen = [(u, hhmm(worked_seconds(u, f.get("von"), f.get("bis"))))
              for u in betroffen]

    return render_template_string(
        ADMIN_HTML, entries=treffer[:200], gesamt=len(alle), treffer=len(treffer),
        f=f, users=known_users(alle), actions=ACTIONS, user=session["user"],
        csrf=csrf_token(), summen=summen)


@app.get("/admin/nachtragen")
@login_required
@admin_required
def new_form():
    f = current_filters(request.args)
    vorgabe = datetime.now(TZ).strftime("%Y-%m-%dT%H:%M")
    return render_template_string(
        NEW_HTML, users=known_users(read_entries()), actions=ACTIONS,
        csrf=csrf_token(), f=f, error=None,
        vals={"user": "", "action": "EIN", "ts": vorgabe, "note": ""})


@app.post("/admin/nachtragen")
@login_required
@admin_required
def new_apply():
    check_csrf()
    f = current_filters(request.form)
    vals = {
        "user": (request.form.get("target_user") or "").strip().lower(),
        "action": (request.form.get("action") or "").upper(),
        "ts": (request.form.get("ts") or "").strip(),
        "note": clean_note(request.form.get("note")),
    }

    def fehler(msg):
        return render_template_string(
            NEW_HTML, users=known_users(read_entries()), actions=ACTIONS,
            csrf=csrf_token(), f=f, error=msg, vals=vals), 400

    if not USER_RE.match(vals["user"]):
        return fehler("Bitte einen gueltigen Benutzer waehlen.")
    if vals["action"] not in ACTIONS:
        return fehler("Unbekannte Aktion.")
    ts = parse_form_ts(vals["ts"])
    if ts is None:
        return fehler("Ungueltiges Datum. Erwartet wird Datum und Uhrzeit.")

    # Nachtrag ist eine normale Stempelung, aber als solche gekennzeichnet -
    # damit bleibt sichtbar, dass sie nicht vom Benutzer selbst stammt.
    append_entry({
        "id": uuid.uuid4().hex[:12],
        "ts": ts,
        "user": vals["user"],
        "action": vals["action"],
        "note": vals["note"],
        "created_by": session["user"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    return redirect(url_for("admin", **f))


@app.get("/admin/bearbeiten/<entry_id>")
@login_required
@admin_required
def edit_form(entry_id):
    entry = find_entry(entry_id)
    if entry is None:
        abort(404)
    return render_template_string(
        EDIT_HTML, e=entry, actions=ACTIONS, csrf=csrf_token(),
        f=current_filters(request.args), error=None)


@app.post("/admin/bearbeiten/<entry_id>")
@login_required
@admin_required
def edit_apply(entry_id):
    check_csrf()
    entry = find_entry(entry_id)
    if entry is None:
        abort(404)
    f = current_filters(request.form)

    action = (request.form.get("action") or "").upper()
    if action not in ACTIONS:
        abort(400)

    ts = parse_form_ts(request.form.get("ts"))
    if ts is None:
        return render_template_string(
            EDIT_HTML, e=entry, actions=ACTIONS, csrf=csrf_token(), f=f,
            error="Ungueltiges Datum. Erwartet wird Datum und Uhrzeit."), 400

    # Append-only: die Korrektur wird angehaengt, der Originaleintrag bleibt stehen.
    append_entry({
        "type": "correction",
        "target": entry_id,
        "action": action,
        "note": clean_note(request.form.get("note")),
        "ts": ts,
        "by": session["user"],
        "at": datetime.now(timezone.utc).isoformat(),
    })
    return redirect(url_for("admin", **f))


@app.get("/admin/loeschen/<entry_id>")
@login_required
@admin_required
def delete_form(entry_id):
    """Rueckfrage als eigene Seite. Ein onsubmit="confirm(...)" waere durch
    die Content-Security-Policy blockiert worden und hat nie ausgeloest."""
    entry = find_entry(entry_id)
    if entry is None:
        abort(404)
    return render_template_string(
        DELETE_HTML, e=entry, csrf=csrf_token(), f=current_filters(request.args))


@app.post("/admin/loeschen/<entry_id>")
@login_required
@admin_required
def delete_entry(entry_id):
    check_csrf()
    if find_entry(entry_id) is None:
        abort(404)
    # Auch das Loeschen ist ein Anhang, kein Entfernen aus der Datei.
    append_entry({
        "type": "delete",
        "target": entry_id,
        "by": session["user"],
        "at": datetime.now(timezone.utc).isoformat(),
    })
    return redirect(url_for("admin", **current_filters(request.form)))


# --------------------------------------------------------------------------
# Benutzerverwaltung - Passwoerter sieht nie jemand ausser ihrem Besitzer.
# Ein Admin vergibt hoechstens Einmal-Passwoerter, die beim naechsten Login
# ersetzt werden muessen.
# --------------------------------------------------------------------------
def _users_page(error=None, vals=None):
    return render_template_string(
        USERS_HTML, users=sorted(load_users().items()), roles=ROLES,
        me=g.user["name"], csrf=csrf_token(), error=error,
        vals=vals or {"name": "", "role": "user"}), (400 if error else 200)


def _zur_liste(text, kategorie="info"):
    """Jede Aktion endet mit einer Umleitung (Post/Redirect/Get). Neu laden
    oder Zurueck schickt das Formular dadurch nie ein zweites Mal ab."""
    flash(text, kategorie)
    return redirect(url_for("users_view"))


def _einmal_zeigen(name, temp, neu):
    """Das Einmal-Passwort reist im signierten, HttpOnly-Sitzungscookie des
    Admins zur Anzeigeseite und wird dort sofort entfernt. Neu laden erzeugt
    so kein weiteres Passwort, und Zurueck zeigt das alte nicht noch einmal."""
    session["einmal"] = {"name": name, "temp": temp, "neu": neu}
    return redirect(url_for("einmal_anzeige"))


def _target(name):
    users = load_users()
    if name not in users:
        abort(404)
    return users


def _admin_bleibt(users, ohne):
    """Ohne aktiven Admin liesse sich die App nur noch ueber den Cluster retten."""
    return any(n != ohne and u["role"] == "admin" and u["active"]
               for n, u in users.items())


@app.get("/admin/benutzer")
@login_required
@admin_required
def users_view():
    return _users_page()


@app.get("/admin/benutzer/einmal")
@login_required
@admin_required
def einmal_anzeige():
    daten = session.pop("einmal", None)
    if not daten:
        return _zur_liste("Das Einmal-Passwort wurde bereits angezeigt. "
                          "Bei Bedarf ein neues erzeugen.")
    return render_template_string(TEMP_PW_HTML, **daten)


@app.post("/admin/benutzer")
@login_required
@admin_required
def user_create():
    check_csrf()
    vals = {"name": (request.form.get("name") or "").strip().lower(),
            "role": request.form.get("role") or ""}
    if vals["role"] not in ROLES:
        abort(400)
    if not USER_RE.match(vals["name"]):
        return _users_page("Name: 2 bis 32 Zeichen, nur a-z, 0-9, Punkt, "
                           "Bindestrich und Unterstrich.", vals)
    if vals["name"] in load_users():
        return _users_page("Diesen Benutzer gibt es schon.", vals)
    temp = einmal_passwort()
    user_event("create", vals["name"], role=vals["role"],
               digest=hash_password(temp), must_change=True)
    return _einmal_zeigen(vals["name"], temp, neu=True)


@app.post("/admin/benutzer/<name>/reset")
@login_required
@admin_required
def user_reset(name):
    check_csrf()
    _target(name)
    if name == g.user["name"]:
        return _zur_liste('Das eigene Passwort bitte unter „Passwort aendern" setzen.',
                          "error")
    art = request.form.get("art")
    if art == "wechsel":
        # Das bisherige Passwort gilt fuer genau einen Login weiter; danach
        # sperrt login_required alles ausser dem Passwortsetzen. Eine laufende
        # Sitzung landet beim naechsten Klick ebenfalls dort.
        user_event("must_change", name, must_change=True)
        return _zur_liste("%s muss beim naechsten Login ein neues Passwort setzen."
                          % name)
    if art != "einmal":
        abort(400)
    temp = einmal_passwort()
    # Neuer Hash = alte Sitzungen des Benutzers passen nicht mehr (_pw_marker).
    user_event("password", name, digest=hash_password(temp), must_change=True)
    return _einmal_zeigen(name, temp, neu=False)


@app.post("/admin/benutzer/<name>/rolle")
@login_required
@admin_required
def user_role(name):
    check_csrf()
    users = _target(name)
    role = request.form.get("role") or ""
    if role not in ROLES:
        abort(400)
    if role == "user" and not _admin_bleibt(users, ohne=name):
        return _zur_liste("Es muss mindestens ein aktiver Admin bleiben.", "error")
    if role != users[name]["role"]:
        user_event("role", name, role=role)
    # Wer sich selbst zum user macht, hat hier nichts mehr zu suchen.
    return redirect(url_for("index" if name == g.user["name"] and role == "user"
                            else "users_view"))


@app.post("/admin/benutzer/<name>/aktiv")
@login_required
@admin_required
def user_active(name):
    check_csrf()
    users = _target(name)
    aktiv = request.form.get("aktiv") == "1"
    if not aktiv and name == g.user["name"]:
        return _zur_liste("Du kannst dich nicht selbst deaktivieren.", "error")
    if aktiv != users[name]["active"]:
        user_event("active", name, active=aktiv)
    return redirect(url_for("users_view"))


# --------------------------------------------------------------------------
# Templates (inline, damit das Image ein einziges File bleibt)
# --------------------------------------------------------------------------
CSS = """
:root{color-scheme:light dark}
body{font-family:system-ui,-apple-system,sans-serif;max-width:46rem;margin:2rem auto;
padding:0 1rem;line-height:1.5}
h1{font-size:1.4rem;margin-bottom:.2rem}
.muted{color:#6b7280;font-size:.9rem}
.card{border:1px solid #d1d5db;border-radius:.6rem;padding:1rem;margin:1rem 0}
.status{font-size:1.1rem;font-weight:600}
button,.btn{font:inherit;padding:.55rem 1.1rem;border-radius:.4rem;
border:1px solid #2563eb;background:#2563eb;color:#fff;cursor:pointer;
display:inline-block;text-decoration:none;line-height:1.2;text-align:center}
button.ghost,.btn.ghost{background:transparent;color:#2563eb}
input{font:inherit;padding:.5rem;border-radius:.4rem;border:1px solid #9ca3af;width:100%;
box-sizing:border-box}
table{width:100%;border-collapse:collapse;font-size:.9rem}
td,th{text-align:left;padding:.35rem .5rem;border-bottom:1px solid #e5e7eb}
.err{color:#b91c1c}
.row{display:flex;gap:.5rem;flex-wrap:wrap;align-items:center}
button.small,.btn.small{padding:.25rem .6rem;font-size:.8rem}
button.danger,.btn.danger{border-color:#b91c1c;background:#b91c1c;color:#fff}
.tag{font-size:.72rem;color:#6b7280;display:block}
select{font:inherit;padding:.5rem;border-radius:.4rem;border:1px solid #9ca3af;width:100%}
.filter{display:grid;grid-template-columns:repeat(auto-fit,minmax(9rem,1fr));gap:.6rem;align-items:end}
.filter label{font-size:.8rem;color:#6b7280}
.filter input,.filter select{width:100%;margin-top:.15rem}
.count{font-size:.85rem;color:#6b7280;margin:.4rem 0}
html[data-theme=light]{color-scheme:light}
html[data-theme=dark]{color-scheme:dark}
html[data-theme=dark] .card{border-color:#374151}
html[data-theme=dark] td,html[data-theme=dark] th{border-bottom-color:#374151}
html[data-theme=dark] .muted,html[data-theme=dark] .tag,html[data-theme=dark] .count,
html[data-theme=dark] .filter label{color:#9ca3af}
html[data-theme=dark] .err{color:#f87171}
html[data-theme=dark] a,html[data-theme=dark] button.ghost,html[data-theme=dark] .btn.ghost{color:#60a5fa}
.theme{position:absolute;top:.5rem;right:.75rem;margin:0}
"""

# Umschalter fuer das Erscheinungsbild; ohne JavaScript, daher ein kleines Formular.
THEME_KNOPF = """<form method=post action="{{ url_for('design') }}" class=theme>
<input type=hidden name=weiter value="{{ request.full_path.rstrip('?') }}">
<button class="ghost small" type=submit name=modus value="{{ 'light' if theme == 'dark' else 'dark' }}">
{{ 'Hell' if theme == 'dark' else 'Dunkel' }}</button></form>
"""

# Hinweise aus flash(): ueberleben genau eine Umleitung, danach sind sie weg.
MELDUNGEN = """{% for kat, text in get_flashed_messages(with_categories=true) %}
<p class="{{ 'err' if kat == 'error' else 'card' }}">{{ text }}</p>{% endfor %}"""

FEHLER_HTML = """<!doctype html><html lang=de data-theme="{{ theme }}"><meta charset=utf-8>
<link rel=icon href=/favicon.ico>
<title>{{ titel }}</title><style>""" + CSS + """</style>""" + THEME_KNOPF + """
<h1>{{ titel }}</h1>
<div class=card>
  <p>{{ text }}</p>
  <p class=muted>Fehler {{ code }}</p>
  <p><a class=btn href="{{ ziel }}">Zurueck zur Zeiterfassung</a></p>
</div></html>"""

LOGIN_HTML = """<!doctype html><html lang=de data-theme="{{ theme }}"><meta charset=utf-8>
<link rel=icon href=/favicon.ico>
<title>Zeiterfassung - Login</title><style>""" + CSS + """</style>""" + THEME_KNOPF + """
<h1>Zeiterfassung</h1><p class=muted>Bitte anmelden</p>
{% if error %}<p class=err>{{ error }}</p>{% endif %}
<form method=post class=card>
  <p><label>Benutzer<br><input name=user autocomplete=username autofocus></label></p>
  <p><label>Passwort<br><input name=password type=password autocomplete=current-password></label></p>
  <button type=submit>Anmelden</button>
</form></html>"""

INDEX_HTML = """<!doctype html><html lang=de data-theme="{{ theme }}"><meta charset=utf-8>
<link rel=icon href=/favicon.ico>
<title>Zeiterfassung</title><style>""" + CSS + """</style>""" + THEME_KNOPF + """
""" + MELDUNGEN + """
<div class=row style="justify-content:space-between">
  <div><h1>Zeiterfassung</h1>
  <p class=muted>{{ user }} ({{ role }}) &middot; heute erfasst: {{ today }}</p></div>
  <form method=post action="{{ url_for('logout') }}">
    <input type=hidden name=csrf value="{{ csrf }}">
    <button class=ghost type=submit>Abmelden</button></form>
</div>
<div class=card>
  <p class=status>Status: {{ status_text }}</p>
  <form method=post action="{{ url_for('stempeln') }}">
    <input type=hidden name=csrf value="{{ csrf }}">
    <p><label>Notiz (optional)<br>
      <input name=note maxlength=200 placeholder="z.B. Support KYZ Kunde Meyer"></label></p>
    <div class=row>
      {% for action in allowed %}
        <button type=submit name=action value="{{ action }}">{{ labels[action] }}</button>
      {% endfor %}
    </div>
  </form>
</div>
<div class=card>
  <h2 style="font-size:1rem">Letzte Stempelungen</h2>
  {% if entries %}
  <table><tr><th>Zeit</th><th>Aktion</th><th>Notiz</th></tr>
  {% for e in entries %}
    <tr><td>{{ e.ts | lokal }}</td><td>{{ e.action }}</td><td>{{ e.note }}</td></tr>
  {% endfor %}</table>
  {% else %}<p class=muted>Noch keine Eintraege.</p>{% endif %}
</div>
<p class=row>
  {% if role == 'admin' %}<a href="{{ url_for('admin') }}">Alle Mitarbeitenden ansehen</a> &middot;
  <a href="{{ url_for('users_view') }}">Benutzer verwalten</a> &middot;{% endif %}
  <a href="{{ url_for('passwort') }}">Passwort aendern</a></p>
</html>"""

ADMIN_HTML = """<!doctype html><html lang=de data-theme="{{ theme }}"><meta charset=utf-8>
<link rel=icon href=/favicon.ico>
<title>Zeiterfassung - Admin</title><style>""" + CSS + """</style>""" + THEME_KNOPF + """
<h1>Alle Stempelungen</h1>
<p class=muted>Angemeldet als {{ user }} (admin) &middot; Korrekturen und Nachtraege
werden protokolliert, nicht ueberschrieben.</p>

<div class=card>
  <form method=get class=filter>
    <div><label>Von<input type=date name=von value="{{ f.von or '' }}"></label></div>
    <div><label>Bis<input type=date name=bis value="{{ f.bis or '' }}"></label></div>
    <div><label>Benutzer<select name=user>
      <option value="">alle</option>
      {% for u in users %}
      <option value="{{ u }}" {% if f.user == u %}selected{% endif %}>{{ u }}</option>
      {% endfor %}
    </select></label></div>
    <div><label>Aktion<select name=action>
      <option value="">alle</option>
      {% for a in actions %}
      <option value="{{ a }}" {% if f.action == a %}selected{% endif %}>{{ a }}</option>
      {% endfor %}
    </select></label></div>
    <div><label>Notiz enthaelt<input name=q value="{{ f.q or '' }}" maxlength=64></label></div>
    <div class=row>
      <button type=submit>Filtern</button>
      <a class="btn ghost" href="{{ url_for('admin') }}">Zuruecksetzen</a>
    </div>
  </form>
  <p class=count>{{ treffer }} von {{ gesamt }} Eintraegen
    {%- if treffer > 200 %} (die ersten 200 werden angezeigt){% endif %}</p>
  <p class=count>Erfasste Zeit im Zeitraum:
    {% for name, dauer in summen %}<b>{{ name }}</b> {{ dauer }}{% if not loop.last %} &middot; {% endif %}{% endfor %}
  </p>
</div>

<p class=row><a class=btn href="{{ url_for('new_form', **f) }}">Eintrag nachtragen</a>
  <a class="btn ghost" href="{{ url_for('users_view') }}">Benutzer verwalten</a></p>

<div class=card>
{% if entries %}
<table>
  <tr><th>Zeit</th><th>Benutzer</th><th>Aktion</th><th>Notiz</th><th></th></tr>
{% for e in entries %}
  <tr>
    <td>{{ e.ts | lokal }}
      {% if e.created_by %}<span class=tag>nachgetragen von {{ e.created_by }}</span>{% endif %}
      {% if e.edited_by %}<span class=tag>korrigiert von {{ e.edited_by }}
        am {{ e.edited_at | lokal }}</span>{% endif %}</td>
    <td>{{ e.user }}</td><td>{{ e.action }}</td><td>{{ e.note }}</td>
    <td><div class=row>
      <a class="btn ghost small" href="{{ url_for('edit_form', entry_id=e.id, **f) }}">Bearbeiten</a>
      <a class="btn danger small" href="{{ url_for('delete_form', entry_id=e.id, **f) }}">Loeschen</a>
    </div></td>
  </tr>
{% endfor %}</table>
{% else %}<p class=muted>Keine Eintraege fuer diesen Filter.</p>{% endif %}
</div>
<p><a href="{{ url_for('index') }}">Zurueck</a></p></html>"""

NEW_HTML = """<!doctype html><html lang=de data-theme="{{ theme }}"><meta charset=utf-8>
<link rel=icon href=/favicon.ico>
<title>Eintrag nachtragen</title><style>""" + CSS + """</style>""" + THEME_KNOPF + """
<h1>Eintrag nachtragen</h1>
<p class=muted>Fuer versehentlich geloeschte oder vergessene Stempelungen.</p>
{% if error %}<p class=err>{{ error }}</p>{% endif %}
<form method=post class=card>
  <input type=hidden name=csrf value="{{ csrf }}">
  {% for k, v in f.items() %}<input type=hidden name="{{ k }}" value="{{ v }}">{% endfor %}
  <p><label>Benutzer<br>
    <select name=target_user>
      <option value="">bitte waehlen</option>
      {% for u in users %}
      <option value="{{ u }}" {% if vals.user == u %}selected{% endif %}>{{ u }}</option>
      {% endfor %}
    </select></label></p>
  <p><label>Aktion<br>
    <select name=action>
      {% for a in actions %}
      <option value="{{ a }}" {% if vals.action == a %}selected{% endif %}>{{ a }}</option>
      {% endfor %}
    </select></label></p>
  <p><label>Zeitpunkt<br>
    <input type="datetime-local" name=ts value="{{ vals.ts }}"></label></p>
  <p><label>Notiz<br>
    <input name=note maxlength=200 value="{{ vals.note }}"></label></p>
  <div class=row>
    <button type=submit>Eintrag anlegen</button>
    <a class="btn ghost" href="{{ url_for('admin', **f) }}">Abbrechen</a>
  </div>
</form>
<p class=muted>Der Eintrag wird als Nachtrag gekennzeichnet; in der Liste steht,
wer ihn angelegt hat.</p></html>"""

DELETE_HTML = """<!doctype html><html lang=de data-theme="{{ theme }}"><meta charset=utf-8>
<link rel=icon href=/favicon.ico>
<title>Eintrag entfernen</title><style>""" + CSS + """</style>""" + THEME_KNOPF + """
<h1>Eintrag wirklich entfernen?</h1>
<div class=card>
  <table>
    <tr><th>Zeit</th><td>{{ e.ts | lokal }}</td></tr>
    <tr><th>Benutzer</th><td>{{ e.user }}</td></tr>
    <tr><th>Aktion</th><td>{{ e.action }}</td></tr>
    <tr><th>Notiz</th><td>{{ e.note }}</td></tr>
  </table>
  <form method=post action="{{ url_for('delete_entry', entry_id=e.id) }}">
    <input type=hidden name=csrf value="{{ csrf }}">
    {% for k, v in f.items() %}<input type=hidden name="{{ k }}" value="{{ v }}">{% endfor %}
    <div class=row style="margin-top:1rem">
      <button class=danger type=submit>Ja, entfernen</button>
      <a class="btn ghost" href="{{ url_for('admin', **f) }}">Abbrechen</a>
    </div>
  </form>
</div>
<p class=muted>Der Eintrag verschwindet aus der Liste, bleibt aber im Protokoll
erhalten. Er laesst sich mit „Eintrag nachtragen" wiederherstellen.</p></html>"""

EDIT_HTML = """<!doctype html><html lang=de data-theme="{{ theme }}"><meta charset=utf-8>
<link rel=icon href=/favicon.ico>
<title>Eintrag bearbeiten</title><style>""" + CSS + """</style>""" + THEME_KNOPF + """
<h1>Eintrag bearbeiten</h1>
<p class=muted>Benutzer {{ e.user }} &middot; ID {{ e.id }}</p>
{% if error %}<p class=err>{{ error }}</p>{% endif %}
<form method=post class=card>
  <input type=hidden name=csrf value="{{ csrf }}">
  {% for k, v in f.items() %}<input type=hidden name="{{ k }}" value="{{ v }}">{% endfor %}
  <p><label>Aktion<br>
    <select name=action>
      {% for a in actions %}
      <option value="{{ a }}" {% if a == e.action %}selected{% endif %}>{{ a }}</option>
      {% endfor %}
    </select></label></p>
  <p><label>Zeitpunkt<br>
    <input type="datetime-local" name=ts value="{{ e.ts | lokalinput }}"></label></p>
  <p><label>Notiz<br>
    <input name=note maxlength=200 value="{{ e.note }}"></label></p>
  <div class=row>
    <button type=submit>Korrektur speichern</button>
    <a class="btn ghost" href="{{ url_for('admin', **f) }}">Abbrechen</a>
  </div>
</form>
<p class=muted>Die Aenderung wird als Korrektur angehaengt. Der urspruengliche
Eintrag bleibt im Protokoll erhalten.</p></html>"""

PASSWORT_HTML = """<!doctype html><html lang=de data-theme="{{ theme }}"><meta charset=utf-8>
<link rel=icon href=/favicon.ico>
<title>Passwort aendern</title><style>""" + CSS + """</style>""" + THEME_KNOPF + """
<h1>{% if zwang %}Eigenes Passwort setzen{% else %}Passwort aendern{% endif %}</h1>
{% if zwang %}<p class=muted>Bevor es weitergeht, setze bitte ein neues Passwort.
Ein Admin hat den Wechsel verlangt oder dir ein Einmal-Passwort gegeben.</p>{% endif %}
{% if error %}<p class=err>{{ error }}</p>{% endif %}
<form method=post class=card>
  <input type=hidden name=csrf value="{{ csrf }}">
  <p><label>Bisheriges Passwort{% if zwang %} bzw. Einmal-Passwort{% endif %}<br>
    <input name=alt type=password autocomplete=current-password></label></p>
  <p><label>Neues Passwort (mindestens {{ pw_min }} Zeichen)<br>
    <input name=neu type=password autocomplete=new-password minlength="{{ pw_min }}"></label></p>
  <p><label>Neues Passwort wiederholen<br>
    <input name=neu2 type=password autocomplete=new-password minlength="{{ pw_min }}"></label></p>
  <button type=submit>Passwort speichern</button>
</form>
{% if zwang %}
<form method=post action="{{ url_for('logout') }}">
  <input type=hidden name=csrf value="{{ csrf }}">
  <button class=ghost type=submit>Abmelden</button></form>
{% else %}<p><a href="{{ url_for('index') }}">Zurueck</a></p>{% endif %}
</html>"""

USERS_HTML = """<!doctype html><html lang=de data-theme="{{ theme }}"><meta charset=utf-8>
<link rel=icon href=/favicon.ico>
<title>Benutzer verwalten</title><style>""" + CSS + """</style>""" + THEME_KNOPF + """
<h1>Benutzer verwalten</h1>
<p class=muted>Passwoerter sind nirgends einsehbar. Beim Zuruecksetzen gibt es
zwei Wege: <b>Wechsel verlangen</b> - der Benutzer meldet sich mit seinem
bisherigen Passwort an und muss sofort ein neues setzen. <b>Einmal-Passwort</b> -
das bisherige Passwort gilt sofort nicht mehr, etwa wenn es vergessen oder
bekannt geworden ist.</p>
{% if error %}<p class=err>{{ error }}</p>{% endif %}
""" + MELDUNGEN + """
<div class=card>
<table>
  <tr><th>Benutzer</th><th>Rolle</th><th>Status</th><th></th></tr>
{% for name, u in users %}
  <tr>
    <td>{{ name }}{% if name == me %} <span class=tag>du</span>{% endif %}</td>
    <td>{{ u.role }}</td>
    <td>{% if u.active %}aktiv{% else %}deaktiviert{% endif %}
      {% if u.must_change %}<span class=tag>muss Passwort setzen</span>{% endif %}</td>
    <td><div class=row>
      {% if name != me %}
      <form method=post action="{{ url_for('user_reset', name=name) }}">
        <input type=hidden name=csrf value="{{ csrf }}">
        <button class="ghost small" type=submit name=art value=wechsel>Wechsel verlangen</button>
        <button class="ghost small" type=submit name=art value=einmal>Einmal-Passwort</button></form>
      {% endif %}
      <form method=post action="{{ url_for('user_role', name=name) }}">
        <input type=hidden name=csrf value="{{ csrf }}">
        {% if u.role == 'admin' %}<input type=hidden name=role value=user>
        <button class="ghost small" type=submit>Zum user machen</button>
        {% else %}<input type=hidden name=role value=admin>
        <button class="ghost small" type=submit>Zum admin machen</button>{% endif %}</form>
      {% if name != me %}
      <form method=post action="{{ url_for('user_active', name=name) }}">
        <input type=hidden name=csrf value="{{ csrf }}">
        {% if u.active %}<input type=hidden name=aktiv value=0>
        <button class="danger small" type=submit>Deaktivieren</button>
        {% else %}<input type=hidden name=aktiv value=1>
        <button class=small type=submit>Aktivieren</button>{% endif %}</form>
      {% endif %}
    </div></td>
  </tr>
{% endfor %}</table>
</div>
<form method=post class=card>
  <h2 style="font-size:1rem">Neuen Benutzer anlegen</h2>
  <input type=hidden name=csrf value="{{ csrf }}">
  <div class=filter>
    <div><label>Name<input name=name value="{{ vals.name }}" maxlength=32
      autocomplete=off></label></div>
    <div><label>Rolle<select name=role>
      {% for r in roles %}
      <option value="{{ r }}" {% if vals.role == r %}selected{% endif %}>{{ r }}</option>
      {% endfor %}
    </select></label></div>
    <div><button type=submit>Anlegen</button></div>
  </div>
</form>
<p class=muted>Deaktivierte Benutzer koennen sich nicht mehr anmelden. Ihre
Stempelungen bleiben erhalten und unter ihrem Namen sichtbar.</p>
<p><a href="{{ url_for('admin') }}">Zurueck</a></p></html>"""

TEMP_PW_HTML = """<!doctype html><html lang=de data-theme="{{ theme }}"><meta charset=utf-8>
<link rel=icon href=/favicon.ico>
<title>Einmal-Passwort</title><style>""" + CSS + """</style>""" + THEME_KNOPF + """
<h1>{% if neu %}Benutzer {{ name }} angelegt{% else %}Passwort von {{ name }} zurueckgesetzt{% endif %}</h1>
<div class=card>
  <p>Einmal-Passwort fuer <b>{{ name }}</b>:</p>
  <p class=status><code id=temp>{{ temp }}</code></p>
  <p class=muted>Es wird nur jetzt angezeigt und nirgends im Klartext gespeichert.
  Gib es {{ name }} weiter; beim ersten Login muss ein eigenes Passwort gesetzt
  werden.{% if not neu %} Bestehende Anmeldungen von {{ name }} sind beendet.{% endif %}</p>
</div>
<p><a class=btn href="{{ url_for('users_view') }}">Zurueck zur Benutzerliste</a></p></html>"""


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8080)
