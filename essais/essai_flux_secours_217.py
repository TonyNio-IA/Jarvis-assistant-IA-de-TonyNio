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
# 2.24. File déterministe pour déclencher la même attente que celle d'un
# deuxième morceau en cours de fabrication, sans micro ni délai aléatoire.
class Morceaux:
    def __init__(self, morceaux):
        self.reste = list(morceaux)
        self.delais = []

    def get(self, timeout=None):
        self.delais.append(timeout)
        v = self.reste.pop(0)
        if v == "pause":
            if timeout is None:
                raise AssertionError("l'écoute s'est figée entre deux morceaux")
            raise queue.Empty
        return v

def simuler(morceaux, interruptions, nom, sortie_hs=False):
    f = conv.Flux.__new__(conv.Flux)
    f.hote = Mock(coupe_par_jarvis=nom)
    f.hote.interruption.side_effect = interruptions
    f.voix = Mock(afficher=None)
    f.voix._jouer_echantillons.side_effect = OSError("sortie audio fictive") if sortie_hs else None
    f.voix._jouer_echantillons.return_value = False
    f.voix.voix_windows.side_effect = lambda t, interruption: interruption()
    f.sons = Morceaux(morceaux)
    f.arret = threading.Event()
    f.interrompu = f.a_parle = f.coupe_par_jarvis = False
    f.dit = ""
    f.premier_son = None
    f.debut = 2.
    f.remplissages = set()
    with patch.object(conv, "noter_dit"):
        f._lire()
    return f

premier, second = ("Une.", b"1"), ("Deux.", b"2")
for nom in (False, True):
    f = simuler([premier, "pause", second, None], [True], nom)
    ok.extend([f.interrompu, f.coupe_par_jarvis is nom, f.arret.is_set(),
               f.dit.strip()=="Une.", f.voix._jouer_echantillons.call_count==1,
               f.sons.delais == [None, .05], f.hote.preparer_parole.call_count==1])
    for panne in (True, False):
        f = simuler([premier if panne else ("Une.", OSError("synthèse fictive")), second, None],
                    [True], nom, sortie_hs=panne)
        ok.extend([f.interrompu, f.coupe_par_jarvis is nom, f.arret.is_set(),
                   f.voix.voix_windows.call_count==1, f.dit.strip()=="Une.",
                   f.hote.preparer_parole.call_count==1, f.hote.interruption.call_count==1])
for ecoute in ([False, False], [OSError("lecture micro fictive"), False]):
    f = simuler([premier, "pause", "pause", second, None], ecoute, False)
    ok.extend([not f.interrompu, not f.arret.is_set(), f.dit.strip()=="Une. Deux.",
               f.voix._jouer_echantillons.call_count==2, f.hote.interruption.call_count==2])
f = conv.Flux.__new__(conv.Flux)
f.arret, f.sons = threading.Event(), queue.Queue()
f.abandonner()
ok.extend([f.arret.is_set(), f.sons.get_nowait() is None])

print(sum(ok), "/", len(ok))
sys.exit(0 if all(ok) else 1)
