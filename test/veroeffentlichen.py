#!/usr/bin/env python3
"""Stellt eine TESTFASSUNG bereit. Nach commit und push auf den Standard-Branch holen die Testfassungen sie sich.

    test/veroeffentlichen.py Sternennest-TEST-0.84.5-Linux.zip "Was ist neu, zwei, drei Sätze."

Schreibt nur in diesen Ordner (test/fassung.json und test/teile/). Das richtige Spiel liest die fassung.json eine
Ebene höher und merkt davon nichts. Umgekehrt nimmt die Testfassung nur Angaben mit "kanal": "test".
Nur für Linux. Alte Stücke bitte liegen lassen.
"""
import gzip, hashlib, json, os, re, subprocess, sys, tempfile, zipfile
from pathlib import Path

OUT = Path(os.environ.get("ZIEL", Path(__file__).resolve().parent))       # ZIEL nur zum Testen woanders
PIECE = 1 << 20
NAME = "Sternennest Testfassung"


def store(data: bytes) -> str:
    sha = hashlib.sha256(data).hexdigest()
    path = OUT / "teile" / f"{sha}.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(gzip.compress(data, 9, mtime=0))
    return sha


def setting(program: bytes, name: str) -> str:
    """Ein Text aus den Projekteinstellungen im Programm."""
    key = name.encode()
    at = program.rfind(key)
    if at < 0:
        return ""
    at += len(key) + 8                       # Länge und Art des Wertes, dann die Länge des Textes
    size = int.from_bytes(program[at:at + 4], "little")
    return program[at + 4:at + 4 + size].decode("utf-8", "replace") if size < 60 else ""


def number(v: str) -> list:
    n = [int(x) for x in v.split(".")]
    while n and n[-1] == 0:
        n.pop()
    return n


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    zip_path, news = Path(sys.argv[1]), sys.argv[2].strip()
    m = re.fullmatch(r"Sternennest-TEST-(\d+(?:\.\d+)*)-Linux\.zip", zip_path.name)
    if not m:
        sys.exit("Der Name muss Sternennest-TEST-NUMMER-Linux.zip sein.")
    version = m[1]
    if len(news) > 400:
        sys.exit("Der Text ist länger als 400 Zeichen.")
    info = OUT / "fassung.json"
    old = json.loads(info.read_text()) if info.exists() else {}
    if old and number(old["version"]) >= number(version):
        sys.exit(f"{version} ist nicht neuer als die letzte Testfassung.")
    with zipfile.ZipFile(zip_path) as z:
        program, manual = z.read("Sternennest-TEST.x86_64"), z.read("LIESMICH.txt")
    if setting(program, "application/config/name") != NAME:
        sys.exit("Das ist keine Testfassung.")
    with tempfile.TemporaryDirectory() as t:
        exe = Path(t) / "Sternennest-TEST.x86_64"
        exe.write_bytes(program)
        exe.chmod(0o755)
        r = subprocess.run([exe, "--headless", "--", f"--selbsttest={version}"], env={**os.environ, "HOME": t},
                           capture_output=True, text=True, timeout=60)
    if r.returncode != 0 or f"Probestart: Fassung {version}\n" not in r.stdout:
        sys.exit(f"Der Probestart ging schief, oder config/version ist nicht {version}.\n{r.stdout[-500:]}")
    past = [{"version": version, "neu": news}] + old.get("verlauf", [])
    pieces = [store(program[i:i + PIECE]) for i in range(0, len(program), PIECE)]
    info.write_text(json.dumps({"kanal": "test", "version": version, "neu": news, "verlauf": past, "anleitung": store(manual),
        "groesse": len(program), "sha256": hashlib.sha256(program).hexdigest(), "teile": pieces}, ensure_ascii=False, indent=1) + "\n")
    print(f"Testfassung {version} liegt bereit. Jetzt committen und pushen.")


main()
