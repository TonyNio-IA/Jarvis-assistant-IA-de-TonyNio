# -*- coding: utf-8 -*-
"""Essai (06/12/2026) : demandes vues sur le Drive après la 2.06, traitées par Jarvis lui-même (jarvis_demandes207).
Tout passe dans le bac à sable : copie provisoire de Jarvis, aucune action réelle (programmes, sites, dossiers, réseau,
clavier, fenêtres sont bloqués et seulement notés), comme sur un PC sans Claude."""
import json, os, subprocess, sys, tempfile
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICI = os.path.dirname(os.path.abspath(__file__))
PROVISOIRE = tempfile.mkdtemp(prefix="jarvis-essai-demandes207-")
reussis, rates = 0, []


def verifier(nom, condition, detail=""):
    global reussis
    if condition:
        reussis += 1
        print("  ok  ", nom)
    else:
        rates.append(nom)
        print("  RATE", nom, f" [{detail}]" if detail else "")


ATTENDU = [   # (phrase, morceau de la réponse attendu, action attendue ou None, ou None si la phrase doit rester à l'IA)
    ("vas dans mes photo", "Images", "shell:My Pictures"),
    ("va dans mes photos", "Images", "shell:My Pictures"),
    ("montre-moi mes photos s'il te plaît", "Images", "shell:My Pictures"),
    ("ouvre mes photos", "Images", "shell:My Pictures"),
    ("entre dans mon whatsapp", "WhatsApp", None),
    ("ouvre moi tes paramettre", "réglages", None),
    ("ouvre-moi tes paramètres", "réglages", None),
    ("branche", "branche Gemini", None),
    ("DESSACTIVER JARVIS", "veille", None),
    ("désactive-toi", "veille", None),
    ("je parle mais tu ne me réponds pas peux-tu vérifier si mon micron fonctionne ?", "micro fonctionne", None),
    ("vérifie mon micro", "micro fonctionne", None),
    ("teste mon micro", "micro fonctionne", None),
    ("tu n'ecoute pas", "micro", None),
    ("Jarvis, Chrome.", "Chrome", None),
    ("Jarvis, YouTube.", "YouTube", "youtube.com"),
    # ce qui ne doit pas changer
    ("branche une ia", "Assistants", None),
    ("branche gemini", "guide", None),
    ("désactive le wifi", "Wi-Fi", None),
    ("ouvre tes paramètres", "réglages", None),
    ("est-ce que mon micro fonctionne", "micro fonctionne", None),
    ("Jarvis, merci.", None, None),
    ("va dans la cuisine", "", None),
    ("entre dans mon jardin", "", None),
    # 06/12/2026 (soir) : Centre de contrôle (PC 0e2c9d, c5a6fb, fca49c, 50705c) et questionnaires (da06b9, 47e594, 50705c)
    ("ouvre l'UNT dans le navigateur.", "retiens ce site comme mon ENT", "google.com/search"),
    ("ouvre mon ent", "retiens ce site comme mon ENT", "google.com/search"),
    ("ouvre mon ent sur google", "retiens ce site comme mon ENT", "google.com/search"),
    ("Ouvre l'ici connecté.", "retiens ce site comme mon ENT", "google.com/search"),
    ("va sur l'ENT du lycée", "retiens ce site comme mon ENT", "google.com/search"),
    ("Jarvis, lycée connecté.", "retiens ce site comme mon ENT", "google.com/search"),
    ("ouvre pronote", "retiens ce site comme Pronote", "google.com/search"),
    ("retiens ce site comme mon ENT", "navigateur", None),
    ("ouvre zorbix", "retiens ce site comme zorbix", None),
    ("ouvre la porte", None, None),                      # un mot de tous les jours : pas de site proposé, rien d'ouvert
    ("Combien je consomme d'électricité maintenant", "watts", None),
    ("combien de watts consomme mon pc", "wattmètre", None),
    ("tu devrais m'entendre, dans tes parametres, le diagnostic micro dis que le micro est ok", "écoute qu'il faut régler", None),
    ("j'ai testé le micro fonctionne très bien ça vient de toi", "écoute qu'il faut régler", None),
    ("résous notre souci de micro", "écoute qu'il faut régler", None),
    ("prendre le contrôle total de mon PC", "contrôle total", None),
    ("pas possible d'interfacer avec mon gmail et agenda google dans la version gratuit", "gratuitement", None),
    ("j'aimerais qu'il me réponde oralement", "voix", None),
    ("réponds-moi à voix haute", "voix", None),
    # ce qui ne doit pas changer
    ("ouvre youtube", "YouTube", "youtube.com"),
    ("combien consomme une voiture", None, None),          # pas une estimation du PC : rien n'est ouvert
]
phrases = os.path.join(PROVISOIRE, "phrases.txt")
sortie = os.path.join(PROVISOIRE, "resultats.json")
with open(phrases, "w", encoding="utf-8") as f:
    f.write("\n".join(p for p, _r, _a in ATTENDU) + "\n")
bac = os.path.join(ICI, "bac_a_sable.py")
if not os.path.exists(bac):
    bac = os.path.join(_RACINE, "tests", "bac_a_sable.py")
env = dict(os.environ, PYTHONIOENCODING="utf-8", JARVIS_DONNEES_ESSAI=PROVISOIRE)
r = subprocess.run([sys.executable, bac, phrases, sortie], capture_output=True, timeout=600, env=env,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
verifier("le bac à sable a tourné", os.path.exists(sortie), (r.stdout or b"")[-300:].decode("utf-8", "replace"))
resultats = {x["phrase"]: x for x in json.load(open(sortie, encoding="utf-8"))} if os.path.exists(sortie) else {}
for phrase, morceau, action in ATTENDU:
    x = resultats.get(phrase) or {}
    reponse = str(x.get("reponse") or "")
    actions = " ".join(str(a) for a in x.get("actions") or [])
    if morceau == "":
        verifier(f"« {phrase} » : reste à l'IA (rien ouvert au hasard)", not reponse and "ouvre :" not in actions, reponse[:120])
    elif morceau is None:
        verifier(f"« {phrase} » : n'ouvre rien", "ouvre :" not in actions and "programme :" not in actions, actions[:120])
    else:
        verifier(f"« {phrase} » -> {morceau}", morceau.lower() in reponse.lower(), reponse[:140])
        if action:
            verifier(f"« {phrase} » : ouvre {action}", action in actions, actions[:140])

print(f"{reussis} réussis, {len(rates)} ratés.")
if rates:
    print("Ratés :", " | ".join(rates))
    sys.exit(1)
