"""Une panne du premier morceau ne doit jamais interrompre la reprise de l'écoute."""
import os, sys, tempfile, queue, threading
from pathlib import Path
from unittest.mock import Mock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp()
os.environ["JARVIS_SANS_COFFRE"] = "1"
import jarvis_conversation as conv

ok = []
for initial, attente in [(None, False), (1.25, False), (None, True)]:
    f = conv.Flux.__new__(conv.Flux)
    f.hote = Mock()
    f.voix = Mock()
    f.sons = queue.Queue()
    f.sons.put(("Bonjour.", ConnectionError("hors ligne simulé")))
    f.sons.put(None)
    f.arret = threading.Event()
    f.interrompu = f.a_parle = False
    f.dit = ""
    f.premier_son = initial
    f.debut = f.depart = 2.
    f.t_texte = f.t_phrase = f.t_son = None
    f.remplissages = {"Bonjour."} if attente else set()
    with patch.object(conv, "noter_dit") as noter:
        f._lire()
    ok.extend([f.arret.is_set(), f.a_parle == (not attente),
               f.voix.voix_windows.call_count == int(not attente),
               noter.call_count == int(not attente), f.premier_son == initial])
    try:
        diagnostic = f.detail()
        ok.append(("première parole ?" if initial is None else "première parole 1.2 s") in diagnostic)
    except TypeError as e:
        print(e)
        ok.append(False)
print(sum(ok), "/", len(ok))
sys.exit(0 if all(ok) else 1)
