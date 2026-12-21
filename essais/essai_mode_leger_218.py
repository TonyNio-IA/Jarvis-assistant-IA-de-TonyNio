"""2.18 — bascule après choix manuel et adaptation sans phrase, uniquement sur copies."""
import sys
import os
import queue
from pathlib import Path
import bac_a_sable as bac
import jarvis_claude as j
import jarvis_leger as mode
from jarvis_donnees import ecrire_json_ou_erreur, lire_json

sys.stdout.reconfigure(encoding="utf-8")
f = j.MODE_LEGER_FICHIER
assert Path(f).parent == Path(os.environ.get("JARVIS_DONNEES_ESSAI") or bac.DOSSIER)
nb = 0


def verifier(test, titre):
    global nb
    assert test, titre
    nb += 1
    print("OK", titre)


def verifier_synchro(attendu, titre):
    j._prochain_controle_leger = 0
    j._synchroniser_mode_leger(queue.Queue())
    verifier(j.MODE_LEGER_ACTIF is attendu and j.jarvis_commandes.MODE_LEGER is attendu
             and mode.actif(lire_json(f)) is attendu, titre)


for materiel in ("processeur", "memoire", None):
    # Ancien état 2.17 avec choix Jamais et motif matériel conservé.
    ecrire_json_ou_erreur(f, dict(choix="jamais", actif=False, raison=materiel, mesures=[2.5]))
    for choix in ("auto", "toujours", "jamais", "auto"):
        mode.choisir(f, choix)
        verifier_synchro(choix == "toujours" or (choix == "auto" and bool(materiel)), f"{materiel} / {choix}")
    verifier(lire_json(f)["mesures"] == [2.5], "mesures conservées")

for origine in ("affichage", "ecoute"):
    charge = mode.ChargeDurable(origine)

    def signal(debut, fin, lent):
        for i in range(debut * 10, fin * 10):
            charge.observer(f, i / 10, lent, not lent)

    signal(0, 3, True)
    signal(3, 10, False)
    verifier_synchro(False, "ralentissement isolé")
    signal(10, 18, True)
    verifier_synchro(True, "charge durable " + origine)
    for _ in range(6):
        j.noter_duree_whisper(1)
    verifier_synchro(True, "Whisper ne décide pas du retour")
    signal(18, 100, False)
    verifier_synchro(True, "récupération prudente")
    signal(100, 115, False)
    verifier_synchro(False, "retour normal")
    for choix in ("toujours", "jamais"):
        mode.choisir(f, choix)
        signal(115, 150, True)
        signal(150, 360, False)
        verifier_synchro(choix == "toujours", "respect " + choix)
    mode.choisir(f, "auto")

print(f"{nb} / {nb} essais réussis.")
