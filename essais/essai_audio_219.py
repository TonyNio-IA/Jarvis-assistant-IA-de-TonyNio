"""2.19 — audio simulé. Aucun accès aux réglages, réseau, modèle ou périphériques."""
import ast
import collections
import os
from pathlib import Path
import queue
import re
import sys
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np


def charger_fonctions(module, noms):
    chemin = Path(__file__).resolve().parents[1] / (module + ".py")
    arbre = ast.parse(chemin.read_text(encoding="utf-8-sig"))
    arbre.body = [f for f in arbre.body if getattr(f, "name", "") in noms.split()]
    assert len(arbre.body) == len(noms.split())
    exec(compile(arbre, str(chemin), "exec"), globals())


_PHASES_PERTE = ("demarrage", "veille", "reconnaissance")
_ecoute = {}
_verrou = threading.Lock()
_diagnostic_complet = lambda: True
_SONDES = _CLES_ECOUTE = ()
charger_fonctions("jarvis_rapports", "_incident_audio_valide incident_audio _chronologie _vider_ecoute")
charger_fonctions("jarvis_claude", "_MicroRobuste _incident_micro _suivre_micro _veille_windows audio_callback _sortie_invalide _peripheriques_changes")
rapport = lambda nom, **mesures: incident_audio(**mesures)
_micro_actif = _MicroRobuste()
_phase_audio = ["veille"]
_incidents_micro = collections.deque(maxlen=128)
_dernier_rappel = None
_niveaux_capture = collections.deque(maxlen=110)
_relecture_audio = threading.Event()
_pour_spectre = [None]
audio_queue = queue.Queue()
FILE_MICRO_MAX = 1
sons_perdus = sons_perdus_total = sons_jetes = niveau_micro = 0
_PERIPHERIQUE_INVALIDE = re.compile("-9996")
if os.name == "nt":
    assert isinstance(_veille_windows(), int)
_veille_precedente = 0
_veille_windows = lambda: 2000
audio_callback(b"ancien", 0, None, None)
audio_callback(b"test", 0, None, SimpleNamespace(input_overflow=True))
assert not _ecoute
_suivre_micro()
assert _peripheriques_changes()
incidents = _ecoute["incidents_audio"]
assert [e["type"] for e in incidents] == ["reprise", "debordement", "file"]
assert incidents[1]["veille_ms"] == 2000
operations = []
class Refus(Exception):
    pass
sd = SimpleNamespace(PortAudioError=Refus, _terminate=lambda: operations.append("fin"),
                     _initialize=lambda: operations.append("init"))
FREQ = 16000
charger_fonctions("jarvis_voix", "_jouer_echantillons")
signaler_sortie_invalide = _sortie_invalide
def refus(*args):
    raise Refus("Invalid device -9996")
_jouer_sd = refus
try:
    _jouer_echantillons(np.zeros(20))
except Refus:
    pass
else:
    raise AssertionError
assert not operations and _peripheriques_changes()
assert incidents[-1]["type"] == "sortie"
_ouvrir_micro = lambda: SimpleNamespace(start=refus, stop=lambda: None, close=lambda: operations.append("ferme"), device=7)
assert _micro_actif.rouvrir(False, .01) is None
assert operations == ["ferme"] and _micro_actif.peripherique_indisponible
assert incidents[-1]["portaudio"] == -9996
_ouvrir_micro = lambda: SimpleNamespace(start=lambda: audio_queue.put(b"neuf"), device=4)
assert _micro_actif.rouvrir(True, .01) == b"neuf"
assert operations == ["ferme", "fin", "init"] and incidents[-1]["index"] == 4
for i in range(140):
    _incident_micro("absence")
assert len(incidents) == 128
_diagnostic_complet = lambda: False
_incident_micro("reprise")
assert incidents[-1]["type"] == "absence"
ev = dict(genre="ecoute", t=1, incidents_audio=[incidents[0], dict(incidents[0], nom="interdit")])
assert _chronologie([ev])[0]["incidents_audio"] == [incidents[0]]

journal = []
noter = lambda genre, **kw: journal.append(kw)
_ecoute["niveau_max"] = 0.0
assert not _vider_ecoute(force=True) and not journal
_diagnostic_complet = lambda: True
_incident_micro("absence")
assert _vider_ecoute(force=True) and journal[0]["incidents_audio"][0]["type"] == "absence"
charger_fonctions("jarvis_parakeet", "charger _options bloc_rapport avis_preparation pret malade _mettre_en_service")
_suivi = lambda: {}
resume_court = lambda: "essai"
compteurs = {}
etat = {}
actif = lambda: True
FICHIERS = ("modele",)
DOSSIER = NOM = ""
FILS = TAUX = TOTAL_MO = 1
_noter_suivi = lambda **kw: None
_mo = _deja_recu = lambda *a: 0
_telecharger = lambda: None
_installer, a_jour, _taille = (lambda: False), (lambda: True), (lambda chemin: 1)      # 2.21 : version figée (essai_parakeet_version_figee_221)
ecoute, MALADE_ESSAIS, MALADE_PART = {"essais": 0, "vides": 0, "ecartes": 0}, 6, 0.9
faux = SimpleNamespace(recognize=lambda *a, **kw: None)
with patch.dict(sys.modules, onnxruntime=SimpleNamespace(SessionOptions=SimpleNamespace),
                onnx_asr=SimpleNamespace(load_model=lambda *a, **kw: faux)), patch.object(os.path, "getsize", return_value=1) as taille:
    for disponible in (False, True):
        present = lambda: disponible
        charger()
        assert not avis_preparation()
        bilan = bloc_rapport()
        assert bilan["chargement_s"] == etat["duree_chargement"] and bilan["etapes_s"] == etat["etapes"]
        assert modele is faux and etat["etape"] == "pret"
        assert ("telechargement" in etat["etapes"]) != disponible
        assert {"verification", "chargement", "initialisation"} <= etat["etapes"].keys()
    taille.return_value = 0
    charger()
    assert modele is None and etat["duree_chargement"] is None and etat["etape"] == "verification"
    assert "écrire" in avis_preparation()
    etat.update(etape="telechargement", message="en cours")
    assert "télécharge" in avis_preparation()
print("OK audio 2.19")

# P13 : niveaux synthétiques, aucune lecture de micro.
charger_fonctions("jarvis_claude", "_noter_capture")
charger_fonctions("jarvis_local", "_diagnostic_capture _conseil_capture")
_tu = lambda tu, vous: vous
micro_coupe = False
_compteur_capture = 0
_etat_capture = (None, None, None)
with patch.object(time, "monotonic", return_value=100):
    for i in range(10):
        _noter_capture(.08, 99 + i / 10, 0)
    premier = _diagnostic_capture()
    assert "très faiblement" in premier and "8,0 %" in premier and "sous Entrée" in premier
    assert "bouton de coupure" in _diagnostic_capture()
    assert "Enregistreur" in _diagnostic_capture()
    assert "sous Entrée" not in _diagnostic_capture()
    _noter_capture(.4, 100, 0)
    assert "faible" not in _diagnostic_capture()
    micro_coupe = True
    _noter_capture(.08, 100, 0)
    assert "coupée" in _diagnostic_capture() and not _niveaux_capture
print("OK - P13")

# Rafale sur un seul bilan. Les compteurs de pertes et de détails écartés sont distincts.
for i in range(172):
    incident_audio(type="debordement", phase="veille", heure_ms=i)
assert _vider_ecoute(force=True)
bilan = journal[-1]
assert bilan["incidents_audio_ecartes"] == 44
assert [e["heure_ms"] for e in bilan["incidents_audio"]] == list(range(44, 172))
assert _chronologie([dict(bilan, genre="ecoute", t=123)])[0]["incidents_audio_ecartes"] == 44
for i in range(128):
    incident_audio(type="absence", phase="veille", heure_ms=i)
assert _vider_ecoute(force=True)
assert "incidents_audio_ecartes" not in journal[-1]
assert "incidents_audio_ecartes" not in _chronologie([dict(genre="ecoute", t=2, incidents_audio_ecartes=True)])[0]

# Sortie simulée. La lecture en cache doit passer directement à la voix Windows,
# puis retrouver la voix habituelle dès la relecture, sans relancer PortAudio ici.
charger_fonctions("jarvis_voix", "speak")
OUVRE_AUTRE_VOIX = "{autre}"
MOTEUR = "edge"
mode_nuit = voix_enfant_active = lambda: False
av = object()
afficher = None
_morceau = lambda texte: None
sans_balises_voix = lambda texte: texte
_cache = {s: np.zeros(0, dtype=np.int16) for s in ("un", "deux", "trois", "quatre")}
_reference = SimpleNamespace(blocs=[])
secours, lectures, historique_niveau = [], [], []
voix_windows = secours.append
sd.wait = lambda: lectures.append(True)
_telegram = SimpleNamespace(capturer=lambda *args: False)
with patch.dict(sys.modules, jarvis_telegram=_telegram):
    avant = operations.copy()
    assert speak("un") is False
    assert secours == ["un"] and not lectures and operations == avant
    assert _peripheriques_changes()
    _jouer_sd = lambda *args: None
    assert speak("deux") is False and secours == ["un"] and lectures == [True]
    sd.wait = refus
    assert speak("trois") is False and secours == ["un", "trois"]
    assert _peripheriques_changes()
    sd.wait = lambda: lectures.append(True)
    assert speak("quatre") is False and secours == ["un", "trois"] and len(lectures) == 2
    assert operations == avant
print("OK - rafale, débranchement avant et pendant la lecture, reprise")
