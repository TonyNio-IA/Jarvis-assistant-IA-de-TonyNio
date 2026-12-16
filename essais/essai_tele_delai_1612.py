# -*- coding: utf-8 -*-
"""16/12/2026 (audit 2.13, point 4) : une commande à la télé qui dépasse son délai.
- quand Jarvis abandonne (délai dépassé), l'envoi est vraiment arrêté : aucune touche n'arrive en retard à la télé ;
- deux demandes en même temps à la même télé ne partent pas ensemble (pas de touches mélangées ou répétées).
Aucune vraie télé : l'envoi est remplacé par une fausse fonction. Dossier provisoire."""
import asyncio
import os
import sys
import tempfile
import threading
import time

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="essai_tele_delai_")
sys.path.insert(0, RACINE)
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_tele as T

ok = total = 0


def verifier(cond, texte, detail=""):
    global ok, total
    total += 1
    ok += bool(cond)
    print(("OK   " if cond else "RATÉ ") + texte + ("" if cond else f"  [{detail}]"))


T.associe = lambda: True
T.adresse = lambda forcer=False, appareil=None: "10.0.0.3"
T._oublier_connexion = lambda ip: None
T.DELAI_TELE_S = 1.0                       # (20 s en vrai)
envoyes = []
en_meme_temps = {"n": 0, "max": 0}


async def faux_envoi(ip, actions, faites=None):
    en_meme_temps["n"] += 1
    en_meme_temps["max"] = max(en_meme_temps["max"], en_meme_temps["n"])
    try:
        for genre, valeur in actions:
            await asyncio.sleep(duree[0])          # la télé répond lentement
            envoyes.append((time.time(), valeur))
        return True
    finally:
        en_meme_temps["n"] -= 1


T._envoyer_avec_reprise = faux_envoi
TELE = {"nom": "du salon", "appareil": "TeleSalon", "associee": True}

# ---- 1. délai dépassé : plus aucune touche ne part ensuite
duree = [3.0]
reussi, message = T.executer([("touche", "VOLUME_UP")], TELE)
abandon = time.time()
verifier(not reussi, "délai dépassé : la commande est dite ratée", message)
time.sleep(4)
tardives = [v for t, v in envoyes if t > abandon]
verifier(not tardives, "aucune touche n'arrive à la télé après l'abandon", tardives)

# ---- 2. deux demandes en même temps à la même télé : jamais envoyées ensemble
envoyes.clear()
duree = [0.3]
en_meme_temps["max"] = 0
resultats = []
fils = [threading.Thread(target=lambda: resultats.append(T.executer([("touche", "VOLUME_UP")] * 2, TELE)))
        for _ in range(2)]
for f in fils:
    f.start()
for f in fils:
    f.join()
verifier(en_meme_temps["max"] == 1, "deux demandes à la même télé : l'une après l'autre", en_meme_temps["max"])
verifier(all(r[0] for r in resultats) and len(envoyes) == 4, "les deux demandes réussissent, 4 touches en tout",
         (resultats, len(envoyes)))

print(f"\n{ok} / {total} essais réussis.")
sys.exit(0 if ok == total else 1)
