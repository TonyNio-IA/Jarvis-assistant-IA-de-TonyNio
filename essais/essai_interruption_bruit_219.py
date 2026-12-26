"""R07/R09 : aucun import de Jarvis, micro, moteur, réseau, modèle ni fichier vocal."""
import ast
import collections
from pathlib import Path
import re
from types import SimpleNamespace
import numpy as np

def extraire(module, noms):
    p = Path(__file__).resolve().parents[1] / (module + ".py")
    arbre = ast.parse(p.read_text(encoding="utf-8-sig"))
    def nom(n):
        if isinstance(n, ast.Assign):
            return getattr(n.targets[0], "id", None)
        return getattr(n, "name", None)
    arbre.body = [n for n in arbre.body if nom(n) in noms.split()]
    assert len(arbre.body) == len(noms.split())
    exec(compile(arbre, str(p), "exec"), globals())

extraire("jarvis_claude", "SEUIL_SILENCE_BLOC _bloc_silencieux _STOP_SEUL _ATTENDS_SEUL")
extraire("jarvis_conversation", """_mots _recents _dernier_dit FENETRE_ECHO MOTS_PROPRES_MINIMUM ACTIF
AUTORISE CASQUE actif noter_dit _texte_recent mots_propres est_echo coupure_par_la_voix
_coupure_en_pause coupure_en_pause bruit_probable parole_faible""")
extraire("jarvis_voix", "ReferenceParole")
import queue
demandes_ecrites = queue.Queue()                    # 2.23 (n° 11) : une demande écrite passe avant
horloge = [1000.]
time = SimpleNamespace(time=lambda: horloge[0], monotonic=lambda: horloge[0])
_coupure = SimpleNamespace(voix_entendue=lambda *a, **k: True, blocs=[])
assert not ACTIF and not actif()
assert not coupure_par_la_voix(b"", "attends", "bonjour")
ACTIF = AUTORISE = True  # uniquement dans cet espace de test
for casque in [False, True]:
    CASQUE = casque
    for ordre in ("stop", "tais-toi", "jarvis attends"):
        assert _STOP_SEUL.fullmatch(ordre) or _ATTENDS_SEUL.fullmatch(ordre)
        assert coupure_par_la_voix(b"", ordre, "Le récit continue.")
CASQUE = False
for i in range(10):
    dit = f"Le récit continue au chapitre {i}."
    assert not coupure_par_la_voix(b"", dit, dit)
noter_dit("attends un moment")
assert not coupure_par_la_voix(b"", "attends", "attends un moment")
horloge[0] += FENETRE_ECHO + 1
noter_dit("Voici une autre phrase.")
ancien_echo = not coupure_par_la_voix(b"", "attends", "Voici une autre phrase.")
bloc = np.zeros(1600, dtype=np.int16)
bloc[100] = -32768
perdu = _bloc_silencieux(bloc.tobytes())
print("Ancien écho bloquant", ancien_echo, "pointe perdue", perdu)
assert not ancien_echo and not perdu
for valeur in [0, 329, -329, 330, -330, 32767]:
    bloc[100] = valeur
    assert _bloc_silencieux(bloc.tobytes()) == (abs(valeur) < SEUIL_SILENCE_BLOC)
rng = np.random.default_rng(219)
son = rng.integers(-9000,9000,5400,dtype=np.int16)
for gain in [.4, .7, -.5]:
    ref = ReferenceParole()
    for i, fin in enumerate((3000, 5400)):
        ref.ajouter(son[0 if not i else 3000:fin])
        echo = (np.interp(np.arange(1600)*1.5+fin-2400,np.arange(len(son)),son)*gain).astype(np.int16)
        sortie = np.frombuffer(ref.filtrer(echo.tobytes()), np.int16)
        if i:
            assert np.max(np.abs(sortie)) <= 2
        else:
            assert np.array_equal(echo, sortie)
# Fonds artificiels stationnaires sans aucune voix. Aucun appel à un moteur de reconnaissance.
for niveau in (.0001, .003, .03):
    for signal in (rng.normal(size=16000), np.sin(2*np.pi*440*np.arange(16000)/16000), np.zeros(16000)):
        signal = (signal*niveau).astype("f")
        copie = signal.copy()
        rendu, confirme = parole_faible(signal)
        assert not confirme and np.array_equal(rendu, copie) and np.array_equal(signal, copie)
for fragment in ("euh", "ah", "oh quelle surprise", "quant un exemple de fond sans suite"):
    assert bruit_probable(fragment)
for verbe in ("ouvre","lance","ferme","cherche","affiche","quitte","démarre","masque","agrandis","réduis"):
    for nom in ("steam","netflix","youtube"):
        assert not bruit_probable(verbe + " " + nom)
print("R07 synthétique OK, R09 filtres OK. Voix réelles, accents et taux de reconnaissance non mesurés.")

# Contrôler aussi le chemin historique des commandes explicites, distinct du mode conversation.
import json
extraire("jarvis_claude", """_interruption_corps MOTS_STOP _MOT_STOP_LIBRE
_stop_libre INTERRUPTION_BLOCS_PAR_APPEL _stats_interruption""")
_en_attente = collections.deque()
_remplir_attente = lambda: None
jarvis_voix = SimpleNamespace(_reference=ReferenceParole(), morceau_en_cours="Voici ma réponse.")
jarvis_conversation = SimpleNamespace(actif=actif)
_jarvis_dans_texte = False
ACTIF = False
def simulation(libre, restreint):
    global rec_coupure, rec_stop
    def faux(texte):
        return SimpleNamespace(AcceptWaveform=lambda bloc: True, Result=lambda: json.dumps(dict(text=texte)))
    rec_coupure, rec_stop = faux(libre), faux(restreint)
    _stop_libre[0] = 0.
    _en_attente.append(bytes(3200))
    return bool(_interruption_corps())
assert simulation("stop", "stop")
assert simulation("tais toi", "tais-toi")
assert simulation("jarvis attends", "")
assert not simulation("du bruit", "stop")
print("Commandes explicites et rejet du stop non confirmé OK")
