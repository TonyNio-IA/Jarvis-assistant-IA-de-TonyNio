"""2.22 — le réacteur ne doit plus alterner entre l'interface complète et l'interface légère (copie seulement)."""
import sys
import os
from pathlib import Path
import bac_a_sable as bac
import jarvis_claude as j
import jarvis_leger as mode
from jarvis_donnees import ecrire_json_ou_erreur, lire_json

sys.stdout.reconfigure(encoding="utf-8")
f = j.MODE_LEGER_FICHIER
assert Path(f).parent == Path(os.environ.get("JARVIS_DONNEES_ESSAI") or bac.DOSSIER)
nb = 0


def verifier(titre, test):
    global nb
    assert test, titre
    nb += 1
    print("OK", titre)


def jouer(charge, debut, fin, lent):
    """Renvoie la liste des allures vues (True = légère), sans les répétitions."""
    vues = []
    for i in range(int(debut * 10), int(fin * 10)):
        charge.observer(f, i / 10, lent, not lent)
        a = mode.allure_legere(lire_json(f, {}))
        if not vues or vues[-1] != a:
            vues.append(a)
    return vues


for origine in ("affichage", "ecoute"):
    ecrire_json_ou_erreur(f, dict(choix="auto", actif=False))
    c = mode.ChargeDurable(origine)
    vues, t = [], 0
    for tour in range(8):              # le PC est occupé 20 s, puis tranquille : huit fois de suite
        vues += jouer(c, t, t + 20, True)
        verifier(f"{origine}, pic {tour + 1} : Jarvis se soulage", mode.actif(lire_json(f)))
        vues += jouer(c, t + 20, t + 1100, False)
        verifier(f"{origine}, calme {tour + 1} : plein régime retrouvé", not mode.actif(lire_json(f)))
        t += 1100
    verifier(origine + " : huit pics de charge, aucune interface changée", set(vues) == {False})
    vues = jouer(c, t, t + 90, True)
    verifier(origine + " : une vraie lenteur de 90 s donne une seule bascule", vues == [False, True] and lire_json(f)["durable"])
    vues = jouer(c, t + 90, t + 4000, False) + jouer(c, t + 4000, t + 4100, True)
    verifier(origine + " : puis plus aucun changement jusqu'au prochain lancement", set(vues) == {True})
    mode.choisir(f, "jamais")
    verifier(origine + " : « jamais » rend tout de suite le réacteur complet", not mode.allure_legere(lire_json(f)))
    mode.choisir(f, "toujours")
    verifier(origine + " : « toujours » donne le réacteur léger", mode.allure_legere(lire_json(f)))

for raison in ("memoire", "processeur", None):
    verifier(f"petit PC ({raison}) : réacteur léger, comme avant", mode.allure_legere(dict(choix="auto", actif=True, raison=raison)))
source = (Path(j.__file__).parent / "jarvis_affichage.py").read_text(encoding="utf-8")
verifier("l'affichage suit bien cette règle", "self._leger_fichier = allure_legere(etat_leger)" in source and "changement and charge.durable" in source)
print(f"{nb} / {nb} essais réussis.")
