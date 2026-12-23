"""2.22 : Parakeet sans attente active ni réserve de mémoire, aux deux endroits où il est chargé ; un réglage refusé n'empêche rien."""
import os, sys
import tempfile
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="econome222_")      # jamais les vraies données
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import inspect
import types
import jarvis_parakeet as P

echecs = 0


def verifier(nom, ok):
    global echecs
    echecs += not ok
    print(("OK    " if ok else "ECHEC ") + nom)


class Options:
    def __init__(self):
        self.entrees = {}
        self.enable_cpu_mem_arena = True

    def add_session_config_entry(self, cle, valeur):
        self.entrees[cle] = valeur


class Ancienne:
    """Une version d'onnxruntime qui refuserait le réglage."""


o = P._options(types.SimpleNamespace(SessionOptions=Options))
verifier("attente active coupée", o.entrees == {"session.intra_op.allow_spinning": "0"})
verifier("réserve de mémoire coupée", o.enable_cpu_mem_arena is False)
verifier("nombre de fils inchangé", o.intra_op_num_threads == P.FILS)
o = P._options(types.SimpleNamespace(SessionOptions=Ancienne))
verifier("réglage refusé : réglages habituels, pas d'erreur", o.intra_op_num_threads == P.FILS)
source = inspect.getsource(P)
verifier("les deux chargements passent par ces réglages", source.count("= _options(ort)") == 2 and source.count("ort.SessionOptions()") == 1)
try:
    import onnxruntime as ort
    verifier("accepté par le vrai onnxruntime", P._options(ort).get_session_config_entry("session.intra_op.allow_spinning") == "0")
except ImportError:
    print("onnxruntime absent : contrôle réel passé")
print("ECHECS :", echecs)
sys.exit(1 if echecs else 0)
