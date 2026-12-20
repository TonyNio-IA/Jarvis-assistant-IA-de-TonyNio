"""Vérifie qu'un sujet de discussion ne déclenche pas l'outil qu'il mentionne."""
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as bac
import jarvis_nature as n
import jarvis_comprendre as k

c = bac.c
formes = ["qu'est-ce que tu penses de ", "que pensez-vous de ", "tu penses quoi de ",
          "quel est ton avis sur ", "donnez-moi votre opinion sur "]
sujets = ["la pluie", "la mise à jour des pilotes", "la musique", "la météo de demain",
          "la commande « ouvre Chrome et ferme le navigateur »"]
with patch.object(k, "_sans_aide", return_value=True), \
        patch.object(c, "_commande_instantanee", side_effect=AssertionError("outil sollicité")):
    for forme in formes:
        for sujet in sujets:
            q = forme + sujet
            bac.bloque.clear()
            r = c.commande_instantanee([q])
            assert r and "avis personnel" in r and not bac.bloque, (q, r, bac.bloque)
            assert not c.confirmation_en_attente()
with patch.object(k, "_sans_aide", return_value=False), \
        patch.object(c.jarvis_enfant, "actif", return_value=False), \
        patch.object(c.jarvis_extras, "invite", return_value=False):
    bac.bloque.clear()
    assert c.commande_instantanee(["que penses-tu du cinéma", "ouvre le cinéma"]) is None
    assert c.DERNIER_MODULE["nom"] == "conversation" and not bac.bloque
for q in ("tu penses qu'il va pleuvoir", "ouvre mon dossier avis", "cherche les avis sur les jeux",
          "rappelle-moi de donner mon avis sur la radio", "envoie ton avis à mon frère",
          "traduis que pensez-vous de cette musique", "affiche la météo", "que faire de mon ordinateur"):
    assert not n.demande_avis(q), q
print("OK 25 demandes, 1 variante contradictoire et 8 intentions voisines")
