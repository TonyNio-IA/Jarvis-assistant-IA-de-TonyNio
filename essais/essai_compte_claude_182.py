# -*- coding: utf-8 -*-
"""1.82 : l'état du compte Claude part dans les rapports, en un mot, sans rien du compte lui-même."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import sys, types
sys.path.insert(0, _RACINE)
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_rapports as R
ok = ko = 0
def verif(nom, cond):
    global ok, ko
    ok += bool(cond); ko += not cond
    print("OK " if cond else "NON", nom)

faux = types.ModuleType("jarvis_claude")
sys.modules["jarvis_claude"] = faux
for etat, attendu in (("absent", "absent"), ("deconnecte", "pas relié"), ("sans_abonnement", "compte gratuit"),
                      ("ok", "abonnement OK"), ("", "inconnu"), ("bizarre", "inconnu")):
    faux.etat_compte_claude = lambda e=etat: e
    verif(f"état « {etat} » -> « {attendu} »", R._compte_claude() == attendu)
faux.etat_compte_claude = lambda: 1 / 0
verif("erreur pendant la vérification -> « inconnu »", R._compte_claude() == "inconnu")
del sys.modules["jarvis_claude"]
R._claude_installe = lambda: False
verif("Jarvis pas chargé, Claude pas installé -> « absent »", R._compte_claude() == "absent")
R._claude_installe = lambda: True
verif("Jarvis pas chargé, Claude installé -> « inconnu »", R._compte_claude() == "inconnu")
sys.modules["jarvis_claude"] = faux
faux.etat_compte_claude = lambda: "sans_abonnement"
reg = R._reglages()
verif("le champ est dans les réglages du rapport", reg.get("compte_claude") == "compte gratuit")
verif("rien du compte lui-même (seulement un mot connu)", reg["compte_claude"] in R._COMPTE_CLAUDE.values())
print(f"{ok} / {ok + ko} essais réussis.")
sys.exit(1 if ko else 0)
