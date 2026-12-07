# -*- coding: utf-8 -*-
"""1.78 : « pas sur le profil X » (= « passe » mal entendu) et « rappelle-moi l'adresse encore » (ambigu)."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import sys
sys.path.insert(0, os.path.join(_RACINE, "tests")); sys.path.insert(0, _RACINE)
import bac_a_sable as b
n = e = 0
def ok(c, nom):
    global n, e
    n += 1
    if not c:
        e += 1
    print("OK   " if c else "ERREUR", nom)
def rep(p):
    return b.essayer(p)[1] or ""
for p in ("Pas sur le profil de Paul", "pas sur le profil Paul", "Jarvis pas sur le profil de Paul", "pass sur le profil de Paul", "passe sur le profil de Paul"):
    ok("profil au nom de Paul" in rep(p), "profil inconnu reconnu : " + p)
ok("profil" in rep("pas sur le profil principal").lower(), "pas sur le profil principal : géré")
for p in ("je ne suis pas sur le profil de Paul", "il n'est pas sur le profil principal", "ce n'est pas sur le profil de Paul"):
    ok(b.essayer(p)[0] is False, "pas déclenché : " + p)
for p in ("rappelle-moi l'adresse encore", "Jarvis, rappelle-moi l'adresse", "redis-moi l'adresse encore", "répète-moi l'adresse", "rappelle-moi encore l'adresse"):
    ok(rep(p).startswith("Quelle adresse"), "question de précision : " + p)
for p in ("rappelle-moi demain à 8 heures d'appeler le médecin", "rappelle-moi l'adresse du garage demain à 9 heures"):
    ok("noté" in rep(p), "vrai rappel intact : " + p)
print(f"erreurs : {e}\n{n - e} / {n} essais réussis.")
sys.exit(1 if e else 0)