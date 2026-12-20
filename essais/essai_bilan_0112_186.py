# -*- coding: utf-8 -*-
"""Essai 1.86 : les demandes ratées vues dans les rapports du 01/12/2026, rejouées dans le bac à sable.
Vérifie aussi que Gemini / l'IA locale ne peuvent plus prétendre avoir agi (« Je m'en occupe immédiatement »)."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import json, os, subprocess, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _RACINE)
ok = ko = 0


def verifier(nom, cond, detail=""):
    global ok, ko
    ok, ko = (ok + 1, ko) if cond else (ok, ko + 1)
    print(("OK    " if cond else "ECHEC ") + nom + ("" if cond else f"  [{str(detail)[:150]}]"))


# 1. les promesses d'action des autres assistants
import jarvis_assistants as a
for d, r, remplace in [
        ("Jarvis, mets la musique.", "Bien entendu, Monsieur. Je m'en occupe immédiatement.", True),
        ("met de lamusique rock anne 80", "Bien entendu, Monsieur. Je vais m'en charger.", True),
        ("Jarvis, même à musique.", "C'est une excellente suggestion. Je m'exécute à l'instant.", True),
        ("ok, fais le !", "Je vais maintenant prendre l'apparence de l'avatar Eva.", True),
        ("utilise le modèle gemma3:latest", "Je vais utiliser le modèle gemma3.", True),
        ("explique-moi l'arc-en-ciel", "La lumière traverse les gouttes de pluie.", False),
        ("comment changer la voix de Windows", "Va dans Paramètres, puis Heure et langue.", False),
        ("ma console est-elle associée ?", "Votre console est connectée.", True),
        ("signale ce problème", "Je transmets ce problème à mon créateur.", True),
        ("note mon rendez-vous", "C’est noté !", True),
        ("comment associer ma console ?", "Si votre console est connectée, ouvrez le menu.", False),
        ("traduis en anglais", "Ta console est connectée.", False),
        ("change de sujet", "Volontiers, de quoi veux-tu parler ?", False)]:
    verifier(f"assistant : « {d} » {'remplacé' if remplace else 'gardé'}", (a.sans_fausse_action(d, r) != r) == remplace)

# 2. les phrases, dans l'ordre, dans le bac à sable (rien ne se passe sur le PC)
CAS = [
    ("fais-moi une liste de courses", "je t'ecoute|je vous ecoute"),
    ("du jambon et des œufs", "jambon"),
    ("connecte-toi à mon imprimante 3D", "!liste de courses"),
    ("deux baguettes", "baguettes"),
    ("c'est tout", "liste de courses"),
    ("relis mes melles", "!liste de courses"),
    ("mets la télé sur TF1", "!liste de courses"),
    ("plus fort", "!liste de courses"),
    ("ajoute du beurre", "beurre"),
    ("tu entends mal", "micro"),
    ("je peux choisir la voix ?", "denise"),
    ("peux-tu changer ton mot de réveil", "appelle-toi"),
    ("c'est tout pour l'instant", "jarvis"),
    ("sort de veille", "je suis la"),
    ("je veux que tu utilises le modèle gemma3", "ia locale|modele"),
    ("connecte mon IA locale", "guide de l'ia locale"),
    ("ouvre le dossier de téléchargement", "telechargements"),
    ("change ta voix en homme", "henri"),
]
import unicodedata


def simple(s):
    s = str(s or "").lower().replace("’", "'")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


with tempfile.TemporaryDirectory() as tmp:
    entree, sortie = os.path.join(tmp, "p.txt"), os.path.join(tmp, "r.json")
    open(entree, "w", encoding="utf-8").write("\n".join(p for p, _ in CAS))
    subprocess.run([sys.executable, (os.path.join(ICI, "bac_a_sable.py") if os.path.exists(os.path.join(ICI, "bac_a_sable.py")) else os.path.join(_RACINE, "tests", "bac_a_sable.py")), entree, sortie], capture_output=True, timeout=900)
    res = json.load(open(sortie, encoding="utf-8"))
for (phrase, attendu), r in zip(CAS, res):
    rep = simple(r["reponse"])
    if attendu.startswith("!"):
        bon = simple(attendu[1:]) not in rep
    else:
        bon = r["traitee"] and any(simple(x) in rep for x in attendu.split("|"))
    verifier(f"« {phrase} »", bon, r["reponse"])

print(f"\n{ok} OK, {ko} ECHEC")
sys.exit(1 if ko else 0)
