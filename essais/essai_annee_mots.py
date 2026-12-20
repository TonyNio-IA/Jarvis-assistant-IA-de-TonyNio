# -*- coding: utf-8 -*-
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import sys
sys.path.insert(0, _RACINE)
import jarvis_pratique as P
_notes = []
for t, attendu in (("deux mille", 2000), ("deux mille trente", 2030), ("deux mille vingt-huit", 2028), ("deux mille vingt huit", 2028),
                   ("deux mille un", 2001), ("mille neuf cent quatre-vingt-dix", 1990), ("dix-neuf cent quatre-vingt-dix", 1990),
                   ("mille neuf cent quatre vingt dix neuf", 1999), ("deux mille vingt-six", 2026)):
    m = P._decouper(t)
    lu = P._lire_nombre(m, 0)
    _notes.append(lu == (attendu, len(m)))        # la bonne année, et tous les mots lus
    print("OK   " if _notes[-1] else "RATÉ", t, "->", lu, len(m))
print(f"{sum(_notes)} / {len(_notes)} essais réussis.")
sys.exit(0 if all(_notes) else 1)
