# -*- coding: utf-8 -*-
"""Essai 17/12/2026 (2.15, fiabilité audio) : « Audio : input overflow ».
 1. le rappel du micro n'écrit RIEN (ni journal ni erreur) : il compte seulement ; même si l'écriture échouerait ;
 2. les pertes du micro (input overflow), les autres signalements de Windows et les blocs jetés par la file pleine
    restent des compteurs SÉPARÉS ;
 3. le journal reçoit un résumé « Audio : input overflow (xN en S s) » au plus toutes les 5 s, jamais une ligne par perte ;
 4. l'intervalle de partage du processeur entre fils est réglé à 0,5 ms au démarrage de Jarvis ;
 5. effet mesuré : avec trois fils qui calculent, un fil qui doit se réveiller toutes les 20 ms est bien moins retardé
    à 0,5 ms qu'à 5 ms (3 tentatives, une seule suffit : le PC des essais est lui-même chargé).
Rien n'est lancé : les fonctions sont extraites du fichier et essayées avec un faux micro."""
import ast, io, os, queue, sys, threading, time, contextlib

sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(RACINE, "jarvis_claude.py")
reussis, rates = 0, []


def verifier(nom, cond, detail=""):
    global reussis
    if cond:
        reussis += 1
        print("  ok  ", nom)
    else:
        rates.append(nom)
        print("  RATÉ", nom, f" [{detail}]" if detail else "")


texte = open(SRC, encoding="utf-8").read()
arbre = ast.parse(texte)
fonctions = {n.name: n for n in arbre.body if isinstance(n, ast.FunctionDef)}
verifier("audio_callback et _signaler_pertes existent", "audio_callback" in fonctions and "_signaler_pertes" in fonctions)


def charger():
    """Un petit monde neuf : les deux fonctions du fichier, avec de faux compteurs et une fausse file."""
    monde = {"_dernier_rappel": None, "_incidents_micro": [], "_phase_audio": ["veille"],
             "sys": sys, "time": time, "queue": queue, "np": None, "audio_queue": queue.Queue(), "FILE_MICRO_MAX": 1200,
             "sons_perdus": 0, "sons_perdus_total": 0, "sons_jetes": 0, "_autres_statuts": [0, None],
             "_perte_signalee": [0, 0, 0.0], "DELAI_RESUME_PERTES": 5.0, "_pour_spectre": [b""],
             "niveau_micro": 0, "spectre_micro": None, "_crete_spectre": 4.0}
    for nom in ("audio_callback", "_signaler_pertes"):
        code = ast.get_source_segment(texte, fonctions[nom])
        exec(compile(code, nom, "exec"), monde)
    return monde


class Statut:
    def __init__(self, overflow=False, autre=False):
        self.input_overflow, self.autre = overflow, autre
    def __bool__(self): return True
    def __str__(self): return "input overflow" if self.input_overflow else "autre signalement"


class StderrQuiPlante:
    def write(self, *_): raise OSError("disque plein")
    def flush(self): pass


# --- 1. le rappel n'écrit rien (même si l'écriture planterait) ---
m = charger()
appels = [n for n in ast.walk(fonctions["audio_callback"]) if isinstance(n, ast.Call)
          and isinstance(n.func, ast.Name) and n.func.id == "print"]
verifier("le rappel du micro ne contient aucun print", not appels)
ancien = sys.stderr
sys.stderr = StderrQuiPlante()
try:
    erreur = None
    for _ in range(3):
        m["audio_callback"](b"\x00\x00" * 1600, 1600, None, Statut(overflow=True))
except Exception as e:
    erreur = e
finally:
    sys.stderr = ancien
verifier("rappel : aucune écriture, donc aucune erreur même avec un journal qui plante", erreur is None, repr(erreur))

# --- 2. compteurs séparés ---
verifier("3 pertes du micro comptées (demande en cours et total)", m["sons_perdus"] == 3 and m["sons_perdus_total"] == 3)
verifier("le son reçu n'est pas perdu côté file : 3 blocs en file, 0 jeté", m["audio_queue"].qsize() == 3 and m["sons_jetes"] == 0)
m["audio_callback"](b"\x00\x00" * 1600, 1600, None, Statut(autre=True))
verifier("un autre signalement de Windows est compté à part", m["_autres_statuts"][0] == 1 and m["sons_perdus_total"] == 3)
m2 = charger()
m2["FILE_MICRO_MAX"] = 5
for _ in range(8):
    m2["audio_callback"](b"\x00\x00" * 1600, 1600, None, None)
verifier("file pleine : les plus anciens blocs sont jetés (3), la file reste à 5", m2["sons_jetes"] == 3 and m2["audio_queue"].qsize() == 5)
verifier("blocs jetés par la file et pertes du micro ne se mélangent pas", m2["sons_perdus"] == 0 and m2["sons_perdus_total"] == 0)
m3 = charger()
m3["audio_callback"](b"\x00\x00" * 1600, 1600, None, None)
verifier("sans statut : rien n'est compté", m3["sons_perdus_total"] == 0 and m3["_autres_statuts"][0] == 0)

# --- 3. résumé dans le journal ---
def ecrit(f, *a):
    tampon = io.StringIO()
    ancien = sys.stderr
    sys.stderr = tampon
    try:
        r = f(*a)
    finally:
        sys.stderr = ancien
    return r, tampon.getvalue()

m = charger()
r, s = ecrit(m["_signaler_pertes"], 1000.0)
verifier("aucune perte : rien n'est écrit", r is False and s == "")
for _ in range(3):
    m["audio_callback"](b"\x00\x00", 1, None, Statut(overflow=True))
r, s = ecrit(m["_signaler_pertes"], 1000.0)
verifier("première perte : une ligne « Audio : input overflow (x3) »", r is True and s.strip() == "Audio : input overflow (x3)", s)
m["audio_callback"](b"\x00\x00", 1, None, Statut(overflow=True))
r, s = ecrit(m["_signaler_pertes"], 1002.0)
verifier("2 s plus tard : rien (au plus une ligne toutes les 5 s)", r is False and s == "", s)
for _ in range(4):
    m["audio_callback"](b"\x00\x00", 1, None, Statut(overflow=True))
r, s = ecrit(m["_signaler_pertes"], 1006.0)
verifier("6 s plus tard : un résumé de TOUTES les pertes depuis la dernière ligne", r is True and s.strip() == "Audio : input overflow (x5 en 6 s)", s)
r, s = ecrit(m["_signaler_pertes"], 1100.0)
verifier("plus rien de nouveau : plus rien d'écrit", r is False and s == "")
verifier("le texte reste reconnu par le Centre de contrôle (« Audio : input overflow »)", "Audio : input overflow" in texte)
m["audio_callback"](b"\x00\x00", 1, None, Statut(autre=True))
r, s = ecrit(m["_signaler_pertes"], 1200.0)
verifier("un autre signalement est résumé séparément", r is True and s.startswith("Audio : autre signalement (x1)"), s)

# --- 4. réglage au démarrage ---
valeur = None
for n in arbre.body:
    if isinstance(n, ast.Assign) and any(isinstance(c, ast.Name) and c.id == "INTERVALLE_FILS" for c in n.targets):
        valeur = ast.literal_eval(n.value)
verifier("INTERVALLE_FILS vaut 0,5 ms", valeur == 0.0005, str(valeur))
verifier("l'intervalle est appliqué au démarrage, avant les gros chargements",
         "sys.setswitchinterval(INTERVALLE_FILS)" in texte
         and texte.index("sys.setswitchinterval(INTERVALLE_FILS)") < texte.index("import numpy as np"))

# --- 5. effet mesuré ---
def retard_p99(intervalle):
    sys.setswitchinterval(intervalle)
    arret = threading.Event()
    retards = []
    def calcul():
        x = 0
        while not arret.is_set():
            for _ in range(2000):
                x = (x * 3 + 7) % 1000003
    def veilleur():
        while not arret.is_set():
            a = time.perf_counter(); time.sleep(0.02)
            retards.append((time.perf_counter() - a - 0.02) * 1000)
    fils = [threading.Thread(target=calcul, daemon=True) for _ in range(3)] + [threading.Thread(target=veilleur, daemon=True)]
    for f in fils: f.start()
    time.sleep(2.5)
    arret.set()
    for f in fils: f.join()
    retards.sort()
    return retards[int(len(retards) * 0.99) - 1] if len(retards) > 2 else 9999

initial = sys.getswitchinterval()
meilleur = None
try:
    for tentative in range(3):
        avant, apres = retard_p99(0.005), retard_p99(0.0005)
        meilleur = (avant, apres)
        if apres < avant * 0.5:
            break
finally:
    sys.setswitchinterval(initial)
verifier("trois fils qui calculent : le réveil est au moins 2 fois moins retardé à 0,5 ms qu'à 5 ms",
         meilleur is not None and meilleur[1] < meilleur[0] * 0.5, str(meilleur))

print(f"\n{reussis} réussis, {len(rates)} ratés.")
sys.exit(1 if rates else 0)
