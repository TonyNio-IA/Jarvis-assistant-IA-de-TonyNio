# -*- coding: utf-8 -*-
"""2.19 : l'audio des demandes ratées est POSÉ MAIS ÉTEINT. Tant que jarvis_extraits.ACTIF vaut False, aucun accord ne peut
être donné, rien n'est capturé, rien n'est gardé, rien n'est envoyé, et aucun autre module de Jarvis ne l'appelle.
Son synthétique (silence et bruit fictif), données provisoires, aucun accès au réseau."""
import os
import re
import struct
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="essai_extraits_eteint_219_")
os.environ.setdefault("JARVIS_JOURNAL_ESSAI", os.path.join(os.environ["JARVIS_DONNEES_ESSAI"], "journal.txt"))
RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_extraits as E
import jarvis_rapports as R

ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))


def wav(echantillons=16000):
    son = struct.pack("<%dh" % echantillons, *([1200, -1200] * (echantillons // 2)))
    return struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", len(son) + 36, b"WAVE", b"fmt ", 16, 1, 1, 16000, 32000, 2, 16, b"data", len(son)) + son


verifier(E.ACTIF is False, "l'interrupteur est sur éteint")
appels = []
with patch.object(E, "_contexte", return_value=("principal", "a" * 32)), patch.object(R, "niveau", return_value="complet"), \
        patch.object(R, "valeur", lambda cle, defaut=None: ["principal", "a" * 32] if cle == E._CLE else defaut), \
        patch.object(R, "regler", lambda *a, **k: appels.append(("regler", a))), \
        patch.object(E.urllib.request, "urlopen", side_effect=AssertionError("réseau interdit")), \
        patch.object(R, "ouvrir_relais", side_effect=AssertionError("réseau interdit")):
    # même si un accord traînait dans les réglages et que tout le reste est réuni : rien
    verifier(E.actif() is False and E._accord() is None, "aucun accord reconnu, même s'il était écrit dans les réglages")
    verifier(E.autoriser(True) is False and E.actif() is False, "donner son accord est impossible")
    verifier(not any(a[1][1] for a in appels if a[0] == "regler"), "aucun accord n'est écrit", appels)
    E.debut()
    verifier(getattr(E._local, "tour", None) is None, "début d'un tour : rien n'est préparé")
    verifier(E.capturer(wav()) is False, "un son valable n'est pas capturé")
    verifier(E.terminer("ouvre la calculatrice", "Je n'ai pas compris.", echec=True) is False, "une demande ratée n'est pas gardée")
    verifier(E.signaler() is False and E.en_attente() is False, "rien à signaler, rien en attente")
    verifier(E.envoyer(True) == 0 and not E._attente and E._dernier is None, "rien n'est envoyé, rien n'est en mémoire")
    verifier(E.effacer() is True, "effacer reste possible")
# aucun autre module de Jarvis ne s'en sert dans la 2.19
citent = sorted(f.name for f in RACINE.glob("jarvis_*.py") if f.name != "jarvis_extraits.py"
                and re.search(r"\bjarvis_extraits\b", f.read_text("utf-8", errors="ignore")))
verifier(not citent, "aucun autre module de Jarvis n'appelle jarvis_extraits", citent)
verifier("accord_extraits219" not in (RACINE / "jarvis_rapports.py").read_text("utf-8") and "audio219" not in (RACINE / "jarvis_rapports.py").read_text("utf-8"),
         "les rapports ne contiennent rien sur l'audio")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
