#!/usr/bin/env python3
"""Bereitet eine fertige Fassung vor. Nach commit und push holen sie sich alle Spiele von allein.

    ./veroeffentlichen.py Sternennest-0.23-Linux.zip "Was ist neu, zwei, drei Sätze."

Daneben muss Sternennest-0.23-Windows.zip aus demselben Quellstand liegen, damit alle dieselbe Fassung haben.
Prüft vorher, ob die ZIPs zur Nummer passen und die Linux-Fassung startet und einen Updater enthält. Zerlegt
beide Programme in Stücke von 1 MB (teile/<sha256>.gz) und schreibt fassung.json. Das Linux-Programm steht dort
ganz oben, so lesen es auch alte Fassungen, das für Windows unter "windows". Gleiche Stücke gibt es nur
einmal, deshalb wächst das Repository je Fassung nur um wenige MB. Alte Stücke bitte liegen lassen.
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


def describe(program: bytes) -> dict:
    return {"groesse": len(program), "sha256": hashlib.sha256(program).hexdigest(),
            "teile": [store(program[i:i + PIECE]) for i in range(0, len(program), PIECE)]}


def built_as(program: bytes) -> str:
    """config/version aus den Projekteinstellungen im Programm. So geht es auch ohne Windows."""
    key = b"application/config/version"
    at = program.rfind(key)
    if at < 0:
        return ""
    at += len(key) + 8                       # Länge und Art des Wertes, dann die Länge des Textes
    size = int.from_bytes(program[at:at + 4], "little")
    return program[at + 4:at + 4 + size].decode("utf-8", "replace") if size < 40 else ""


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
    windows_zip = zip_path.with_name(f"Sternennest-{version}-Windows.zip")
    if not windows_zip.exists():
        sys.exit(f"Es fehlt {windows_zip.name} neben dem Linux-ZIP.")
    with zipfile.ZipFile(windows_zip) as z:
        windows = z.read("Sternennest.exe")
    if windows[:2] != b"MZ" or built_as(windows) != version:
        sys.exit(f"Sternennest.exe hat die Fassung {built_as(windows) or 'unbekannt'}, nicht {version}.")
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
    info.write_text(json.dumps({"version": version, "neu": news, "verlauf": past, "anleitung": store(manual),
        **describe(program), "windows": describe(windows)}, ensure_ascii=False, indent=1) + "\n")
    print(f"Fassung {version} liegt bereit. Jetzt committen und pushen.")


main()
