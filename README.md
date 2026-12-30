# Sternennest

Raumschiff bauen, Aliens züchten, Planeten entdecken: ein Koop-Spiel fürs Heimnetz, gebaut mit Godot.

Hier liegt immer die neueste Fassung für Linux und Windows, zerlegt in Stücke. Das Spiel sieht im Hauptmenü nach,
lädt nur die geänderten Stücke, setzt sich neu zusammen und startet neu.

- `fassung.json`: Nummer, Neuigkeiten und Prüfsummen der neuesten Fassung
- `teile/`: das Programm in Stücken von 1 MB, benannt nach ihrer SHA-256-Prüfsumme
- `veroeffentlichen.py`: legt eine neue Fassung an, aus einem Linux- und einem Windows-ZIP
- `test/`: eigener, getrennter Kanal für die Testfassung. Das richtige Spiel liest ihn nie

Schriften: Fredoka und Nunito (SIL Open Font License). Engine: [Godot](https://godotengine.org/license) (MIT).
