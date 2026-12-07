# -*- coding: utf-8 -*-
"""Essai 1.76 : erreur exacte des outils de Claude dans le rapport, Git Bash dans le matériel, consigne anti fausses confirmations.
Hors ligne : rien n'est envoyé, rien n'est lancé."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import os, sys, tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if not os.path.isfile(os.path.join(RACINE, "jarvis_claude.py")):
    RACINE = _RACINE
sys.path.insert(0, RACINE)
os.environ.setdefault("JARVIS_DOSSIER_DONNEES", tempfile.mkdtemp())

import jarvis_claude as C
import jarvis_rapports as R

resultats = []


def verifier(nom, condition):
    resultats.append((nom, bool(condition)))
    print(("OK  " if condition else "RATÉ"), nom)


# 1. une erreur d'outil est notée, nettoyée et courte
notees = []
ancienne = R.erreur
R.erreur = lambda source, exc=None, texte="": notees.append((source, texte))
try:
    ev = {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "x", "is_error": True,
         "content": "Claude Code on Windows requires git-bash. " + "x" * 900}]}}
    C._noter_erreurs_outils(ev)
    verifier("erreur d'outil notée (source « outil de Claude »)", len(notees) == 1 and notees[0][0] == "outil de Claude")
    verifier("texte tronqué avant nettoyage (400 caractères)", len(notees[0][1]) <= 400)
    verifier("le motif utile (git-bash) est conservé", "git-bash" in notees[0][1])
    notees.clear()
    C._noter_erreurs_outils({"type": "user", "message": {"content": [{"type": "tool_result", "is_error": False, "content": "ok"}]}})
    verifier("un outil qui réussit n'est pas noté", not notees)
    C._noter_erreurs_outils({"type": "user", "message": {"content": "texte simple"}})
    C._noter_erreurs_outils({"type": "user"})
    C._noter_erreurs_outils({"type": "user", "message": {"content": [{"type": "tool_result", "is_error": True,
                                                                     "content": [{"type": "text", "text": "bloqué par Jarvis"}]}]}})
    verifier("contenu en liste et formes bizarres : aucun plantage, erreur notée", len(notees) == 1 and "bloqué" in notees[0][1])
finally:
    R.erreur = ancienne

# 2. la vraie fonction erreur nettoie (pas de chemin personnel)
brut = R.anonymiser(r"échec dans C:\Users\Marie Dupont\AppData\x.exe pour marie@example.com", 200)
verifier("anonymiser retire le nom d'utilisateur et l'adresse", "Dupont" not in brut and "marie@example.com" not in brut)

# 3. Git Bash : booléen, sans lancer de programme
verifier("_git_bash_installe renvoie un booléen", isinstance(R._git_bash_installe(), bool))
m = R._materiel()
verifier("le matériel contient git_bash", isinstance(m.get("git_bash"), bool))

# 4. consigne anti fausses confirmations
verifier("la consigne interdit de confirmer sans vérifier", "sans l'avoir vérifié" in C.CONSIGNES and "je m'en charge" in C.CONSIGNES)
verifier("les anciennes consignes sont toujours là", "n'invente jamais" in C.CONSIGNES and "Ne parle jamais de tes outils" in C.CONSIGNES)

rates = [n for n, ok in resultats if not ok]
print(f"\n{len(resultats) - len(rates)}/{len(resultats)} bons")
sys.exit(1 if rates else 0)
