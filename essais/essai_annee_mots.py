# -*- coding: utf-8 -*-
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import sys
sys.path.insert(0, _RACINE)
import jarvis_pratique as P
for t in ["deux mille", "deux mille trente", "deux mille vingt-huit", "deux mille vingt huit", "deux mille un", "mille neuf cent quatre-vingt-dix",
          "dix-neuf cent quatre-vingt-dix", "mille neuf cent quatre vingt dix neuf", "deux mille vingt-six"]:
    m = P._decouper(t)
    print(t, "->", P._lire_nombre(m, 0), len(m))
