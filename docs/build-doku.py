#!/usr/bin/env python3
"""Erzeugt die Abgabe-Doku als PDF: docs/DOKU.md plus alle Detaildokumente als Anhang B.

Aufruf (aus dem Repo-Wurzelverzeichnis):
    python3 -m venv /tmp/doku-venv && /tmp/doku-venv/bin/pip install markdown
    /tmp/doku-venv/bin/python docs/build-doku.py            # -> abgabe/Brandstifter_26A_SAII_Doku.pdf

Braucht Google Chrome (Druck nach PDF) und Internet für mermaid.js (rendert das Architekturdiagramm).
Release und Commit kommen aus `git describe`: vor dem Erzeugen den finalen Tag auschecken.
"""
import datetime, html, pathlib, re, shutil, subprocess, sys

import markdown

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
OUT = ROOT / "abgabe"
REPO = "https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit"
NAME = "Brandstifter_26A_SAII_Doku"

# Anhang B: (Kürzel, Titel, Dateien relativ zum Repo)
ANHANG = [
    ("b1", "B.1 Architektur und Ports", ["docs/ARCHITEKTUR.md"]),
    ("b2", "B.2 Inbetriebnahme", ["deploy/INBETRIEBNAHME.md"]),
    ("b3", "B.3 Platform-Runbook", ["docs/RUNBOOK.md"]),
    ("b4", "B.4 Security", ["docs/SECURITY.md"]),
    ("b5", "B.5 Risikoliste", ["docs/RISIKOLISTE.md"]),
    ("b6", "B.6 Restore-Protokoll", ["docs/Tag13/restore-protokoll.md"]),
    ("b7", "B.7 Alarmtests UC1 bis UC5", ["docs/Tag14/alarmtests.md"]),
    ("b8", "B.8 Abnahmeprotokoll", ["docs/ABNAHMEPROTOKOLL.md"]),
    ("b9", "B.9 Incident Reports", ["docs/Tag12/incident-report.md", "docs/Tag14/incident-report.md"]),
    ("b10", "B.10 Betriebsübergabeprotokoll", ["docs/UEBERGABEPROTOKOLL.md"]),
]


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def slug(text):
    text = re.sub(r"<[^>]+>", "", html.unescape(text)).strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


# Datei (relativ zum Repo) -> Präfix der Anker im PDF
PREFIX = {"docs/DOKU.md": "d"}
for kurz, _, dateien in ANHANG:
    for i, datei in enumerate(dateien):
        PREFIX[datei] = kurz if i == 0 else f"{kurz}-{i}"


def gfm_listen(text):
    """Listen wie auf GitHub: Leerzeile vor einer Liste nach Text, Unterlisten auf 4 Leerzeichen einrücken."""
    zeilen, aus, im_code = text.split("\n"), [], False
    for z in zeilen:
        if z.lstrip().startswith("```"):
            im_code = not im_code
        if not im_code:
            m = re.match(r"^( +)([-*]|\d+\.) ", z)
            if m and len(m.group(1)) < 4:
                z = "    " + z.lstrip()
            ist_liste = re.match(r"^([-*]|\d+\.) ", z)
            vorher = aus[-1] if aus else ""
            if ist_liste and vorher.strip() and not re.match(r"^\s*([-*]|\d+\.) ", vorher) and not vorher.startswith("|"):
                aus.append("")
        aus.append(z)
    return "\n".join(aus)


def render(datei, commit):
    """Markdown einer Datei als HTML, mit eindeutigen Ankern und umgeschriebenen Links."""
    quelle = ROOT / datei
    text = quelle.read_text(encoding="utf-8")
    mermaid = []

    def merk(m):
        mermaid.append(m.group(1))
        return f"MERMAID{len(mermaid) - 1}"

    text = re.sub(r"```mermaid\n(.*?)```", merk, text, flags=re.S)
    text = gfm_listen(text)
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])
    pre = PREFIX[datei]

    body = re.sub(r"<(h[1-6])>(.*?)</\1>",
                  lambda m: f'<{m.group(1)} id="{pre}-{slug(m.group(2))}">{m.group(2)}</{m.group(1)}>', body)

    def link(m):
        ziel = html.unescape(m.group(1))
        if ziel.startswith(("http://", "https://", "mailto:")):
            return m.group(0)
        if ziel.startswith("#"):
            return f'href="#{pre}-{ziel[1:]}"'
        pfad, _, anker = ziel.partition("#")
        rel = (quelle.parent / pfad).resolve().relative_to(ROOT).as_posix()
        if rel in PREFIX:
            return f'href="#{PREFIX[rel]}-{anker}"' if anker else f'href="#{PREFIX[rel]}"'
        art = "tree" if (ROOT / rel).is_dir() else "blob"
        return f'href="{REPO}/{art}/{commit}/{rel}{"#" + anker if anker else ""}"'

    body = re.sub(r'href="([^"]+)"', link, body)
    body = re.sub(r'src="(?!https?:)([^"]+)"', lambda m: f'src="{(quelle.parent / m.group(1)).resolve().as_uri()}"', body)
    for i, code in enumerate(mermaid):
        body = body.replace(f"<p>MERMAID{i}</p>", f'<pre class="mermaid">{html.escape(code)}</pre>')
    return f'<div id="{pre}">{body}</div>'


def main():
    commit = git("rev-parse", "--short", "HEAD")
    release = git("describe", "--tags", "--always") or commit
    if git("status", "--porcelain"):
        print("Warnung: Arbeitsverzeichnis hat Änderungen, die PDF entspricht nicht genau dem Commit.", file=sys.stderr)
    datum = datetime.date.today().strftime("%d.%m.%Y")

    haupt = render("docs/DOKU.md", commit)
    haupt = (haupt.replace("{{RELEASE}}", release).replace("{{COMMIT}}", commit).replace("{{DATUM}}", datum)
             .replace(". Im PDF eingesetzt, im Repository siehe Tags", ""))
    arch = (ROOT / "docs/ARCHITEKTUR.md").read_text(encoding="utf-8")
    diagramm = re.search(r"```mermaid\n(.*?)```", arch, re.S).group(1)
    haupt = haupt.replace("<!-- MERMAID_ARCHITEKTUR -->", f'<pre class="mermaid">{html.escape(diagramm)}</pre>')
    haupt = re.sub(r"<p>Der Plan als Diagramm:.*?</p>", "", haupt)

    teile = []
    for kurz, titel, dateien in ANHANG:
        inhalt = "".join(render(d, commit) for d in dateien)
        teile.append(f'<section class="anhang"><h2 class="anhang-titel">{titel}</h2>{inhalt}</section>')
    haupt = re.sub(r"<p>Im PDF folgen hier.*?</p>", "", haupt)
    haupt = haupt.replace("<!-- ANHANG -->", "".join(teile))

    seite = f"""<!DOCTYPE html><html lang="de"><head><meta charset="utf-8"><title>{NAME}</title>
<style>
@page {{ size: A4; margin: 18mm 16mm; }}
body {{ font: 10pt/1.45 -apple-system, "Helvetica Neue", Arial, sans-serif; color: #111; }}
h1 {{ font-size: 20pt; border-bottom: 2px solid #333; padding-bottom: 4px; }}
h2 {{ font-size: 14pt; margin-top: 1.6em; border-bottom: 1px solid #bbb; }}
h3 {{ font-size: 11.5pt; }}
table {{ border-collapse: collapse; width: 100%; margin: .6em 0; font-size: 8.8pt; page-break-inside: auto; }}
th, td {{ border: 1px solid #bbb; padding: 3px 5px; vertical-align: top; text-align: left; }}
th {{ background: #eee; }} tr {{ page-break-inside: avoid; }}
code {{ font: 8.6pt Menlo, monospace; background: #f3f3f3; padding: 0 2px; word-break: break-word; }}
pre {{ background: #f6f6f6; padding: 6px; white-space: pre-wrap; font-size: 8.4pt; }}
pre.mermaid {{ background: none; text-align: center; }}
img {{ max-width: 100%; }}
a {{ color: #0645ad; text-decoration: none; }}
.anhang {{ page-break-before: always; }}
.anhang-titel {{ font-size: 11pt; color: #666; border: none; }}
#d > h1 {{ margin-top: 0; }}
#d > table:first-of-type {{ font-size: 10pt; margin-bottom: 2em; }}
</style>
<script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script>
<script>mermaid.initialize({{startOnLoad: true, theme: "neutral", flowchart: {{useMaxWidth: true}}}});</script>
</head><body>{haupt}</body></html>"""

    OUT.mkdir(exist_ok=True)
    html_datei = OUT / f"{NAME}.html"
    html_datei.write_text(seite, encoding="utf-8")
    chrome = shutil.which("google-chrome") or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    pdf = OUT / f"{NAME}.pdf"
    subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files",
                    "--virtual-time-budget=15000", f"--print-to-pdf={pdf}", html_datei.as_uri()],
                   check=True, capture_output=True)
    print(f"{pdf} ({release}, {commit})")


if __name__ == "__main__":
    main()
