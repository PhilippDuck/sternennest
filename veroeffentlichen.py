#!/usr/bin/env python3
"""Bereitet eine fertige Fassung vor. Nach commit und push holen sie sich alle Spiele von allein.

    ./veroeffentlichen.py Sternennest-0.23-Linux.zip "Was ist neu, zwei, drei Sätze."

Prüft vorher, ob das ZIP zur Nummer passt, startet und einen Updater enthält. Zerlegt das Programm in
Stücke von 1 MB (teile/<sha256>.gz) und schreibt fassung.json. Gleiche Stücke gibt es nur einmal,
deshalb wächst das Repository je Fassung nur um 1 bis 2 MB. Alte Stücke bitte liegen lassen.
"""
import gzip, hashlib, json, os, re, subprocess, sys, tempfile, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = Path(os.environ.get("ZIEL", HERE))       # nur zum Testen woanders
PIECE = 1 << 20


def store(data: bytes) -> str:
    sha = hashlib.sha256(data).hexdigest()
    path = OUT / "teile" / f"{sha}.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(gzip.compress(data, 9, mtime=0))
        print("neu:", path.name[:12], path.stat().st_size, "Bytes")
    return sha


def number(v: str) -> list:
    n = [int(x) for x in v.split(".")]
    while n and n[-1] == 0:
        n.pop()
    return n


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    zip_path, news = Path(sys.argv[1]), sys.argv[2].strip()
    m = re.fullmatch(r"Sternennest-(\d+(?:\.\d+)*)-Linux\.zip", zip_path.name)
    if not m:
        sys.exit("Der Name muss Sternennest-NUMMER-Linux.zip sein.")
    version = m[1]
    if len(news) > 400:
        sys.exit("Der Text ist länger als 400 Zeichen.")
    info = OUT / "fassung.json"
    if info.exists() and number(json.loads(info.read_text())["version"]) >= number(version):
        sys.exit(f"{version} ist nicht neuer als die veröffentlichte Fassung.")
    with zipfile.ZipFile(zip_path) as z:
        program, manual = z.read("Sternennest.x86_64"), z.read("LIESMICH.txt")
    with tempfile.TemporaryDirectory() as t:
        exe = Path(t) / "Sternennest.x86_64"
        exe.write_bytes(program)
        exe.chmod(0o755)
        r = subprocess.run([exe, "--headless", "--", f"--selbsttest={version}"], env={**os.environ, "HOME": t},
                           capture_output=True, text=True, timeout=60)
    if r.returncode != 0 or f"Probestart: Fassung {version}\n" not in r.stdout:
        sys.exit(f"Kein Updater im ZIP, oder config/version ist nicht {version}.\n{r.stdout[-500:]}")
    past = json.loads(info.read_text()).get("verlauf", []) if info.exists() else []
    past.insert(0, {"version": version, "neu": news})      # alle Fassungen, die neueste zuerst
    pieces = [store(program[i:i + PIECE]) for i in range(0, len(program), PIECE)]
    info.write_text(json.dumps({"version": version, "neu": news, "verlauf": past, "groesse": len(program),
        "sha256": hashlib.sha256(program).hexdigest(), "anleitung": store(manual), "teile": pieces}, ensure_ascii=False, indent=1) + "\n")
    print(f"Fassung {version} liegt bereit. Jetzt committen und pushen.")


main()
