"""Fin de phrase sur mobile, sons artificiels et moteur local fictif. Aucun profil ni appareil."""
import os
import sys
import threading
import types
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import jarvis_pratique as pratique
import jarvis_tablette as t

class Moteur:
    def __init__(self, reponses):
        self.reponses, self.ecoutes = iter(reponses), []
    def transcribe(self, audio, **options):
        self.ecoutes.append((len(audio), options))
        s = next(self.reponses)
        if isinstance(s, Exception):
            raise s
        return iter([types.SimpleNamespace(text=s)]), None

faits = 0
def essai(premier, second, attendu, lectures, controle, longueur=32000):
    global faits
    w = Moteur([premier, second])
    j = types.SimpleNamespace(whisper=w, WHISPER_FAISCEAU=3, verrou_whisper=threading.Lock(), _repetitif=lambda texte: False)
    a = np.full(longueur, 0.1, dtype=np.float32)
    with patch.object(t, "_jarvis", j):
        lu = t._transcrire(a, "Amorce neutre")
    assert lu == attendu and len(w.ecoutes) == lectures, (premier, second, lu, w.ecoutes)
    assert w.ecoutes[0][1].get("initial_prompt") == "Amorce neutre"
    if lectures == 2:
        assert w.ecoutes[1][0] == w.ecoutes[0][0]+8000 and not w.ecoutes[1][1].get("initial_prompt")
        assert w.ecoutes[1][1]["language"] == "fr"
    assert np.all(a == np.float32(0.1))
    if controle:
        reponse = pratique.commande_calcul(lu.lower()) or ""
        assert controle in reponse, (lu, controle, reponse)
    faits += 1

for clair in ("Neuf plus six.", "Combien font neuf plus six ?", "9 + 6", "neuf plus un", "sept plus cinq", "ouvre un dossier", "baisse le son de la télé", "mets le volume à s", "sept plus cinq puis éteins la télé"):
    essai(clair, None, clair, 1, None)
for debut, fin in (("neuf plus s", "Neuf plus six."), ("Combien font 9 plus s ?", "9 + 6"), ("9+s", "9 + 6"), ("neuf plus si", "neuf plus six")):
    essai(debut, fin, fin, 2, "15")
essai("neuf plus s", "neuf plus sept", "neuf plus sept", 2, "16")
essai("9 moins d", "neuf moins deux", "neuf moins deux", 2, "7")
for incertain in ("9 + s", "8 + 6", "9 + 5", "9 moins six", "neuf plus six et coupe le micro", "neuf plus six plus un", "", RuntimeError("panne")):
    essai("neuf plus s", incertain, "neuf plus s", 2, "Quel nombre")
essai("neuf plus s", "neuf plus six", "neuf plus s", 1, "Quel nombre", 16000*8)
essai("neuf plus", "neuf plus six", "neuf plus", 1, "Quel nombre")
for phrase in ("ouvre six", "éteins le PC", "change la luminosité", "neuf plus sept puis lance un jeu"):
    assert pratique.calcul_oral_bref(phrase) is None
print(f"{faits + 4} réussis, 0 ratés.")
