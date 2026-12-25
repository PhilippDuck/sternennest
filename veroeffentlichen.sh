#!/usr/bin/env bash
# Veröffentlicht eine fertige Fassung. Alle Spiele holen sie sich danach von allein.
#   ./veroeffentlichen.sh Sternennest-0.23-Linux.zip "Was ist neu, zwei, drei Sätze." [Sternennest-0.23-NAS-Server.zip]
# Prüft vorher, ob das ZIP zur Nummer passt, startet und einen Updater enthält.
set -euo pipefail
repo=PhilippDuck/sternennest
zip=$1 neu=$2 nas=${3:-}
name=$(basename "$zip")
v=$(sed -nE 's/^Sternennest-([0-9]+(\.[0-9]+)*)-Linux\.zip$/\1/p' <<<"$name")
[ -n "$v" ] || { echo "Name muss Sternennest-NUMMER-Linux.zip sein: $name"; exit 1; }
[ ${#neu} -le 400 ] || { echo "Der Text ist länger als 400 Zeichen."; exit 1; }

t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
cp "$zip" "$t/$name"
unzip -q "$t/$name" Sternennest.x86_64 -d "$t"
chmod +x "$t/Sternennest.x86_64"
HOME="$t" timeout 60 "$t/Sternennest.x86_64" --headless -- --selbsttest="$v" | grep "Probestart: Fassung $v\$" \
	|| { echo "Kein Updater im ZIP, oder config/version ist nicht $v."; exit 1; }

last=$(gh api "repos/$repo/releases/latest" --jq .tag_name 2>/dev/null) || last=v0
[ "$(printf '%s\n' "${last#v}" "$v" | sort -V | tail -1)" = "$v" ] && [ "${last#v}" != "$v" ] \
	|| { echo "$v ist nicht neuer als ${last#v}."; exit 1; }

NEU=$neu V=$v N=$name S=$(sha256sum "$t/$name" | cut -d' ' -f1) python3 -c '
import json, os
e = os.environ
print(json.dumps({"version": e["V"], "datei": e["N"], "sha256": e["S"], "neu": e["NEU"]}, ensure_ascii=False))' > "$t/fassung.json"

# Erst als Entwurf mit allen Dateien, dann in einem Schritt freigeben.
id=$(gh api "repos/$repo/releases" -f tag_name="v$v" -f target_commitish="$(git -C "$(dirname "$0")" rev-parse HEAD)" \
	-f name="Sternennest $v" -f body="$neu" -F draft=true --jq .id)
for f in "$t/$name" "$t/fassung.json" ${nas:+"$nas"}; do
	gh api -X POST "https://uploads.github.com/repos/$repo/releases/$id/assets?name=$(basename "$f")" \
		-H "Content-Type: application/octet-stream" --input "$f" --jq '"\(.name): \(.size) Bytes, \(.state)"'
done
gh api -X PATCH "repos/$repo/releases/$id" -F draft=false -f make_latest=true --jq .html_url
