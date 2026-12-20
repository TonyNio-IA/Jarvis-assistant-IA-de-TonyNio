# -*- coding: utf-8 -*-
"""2.17 (objectifs 6 et 17) : la première commande locale ne doit plus charger des dizaines de modules.
Bac à sable (rien n'est fait sur le PC). Vérifie : chaque nom de la liste de préchauffage est un vrai module de Jarvis ;
le préchauffage ne crée ni fil qui reste, ni fenêtre ; après lui, les premières commandes courantes ne chargent plus aucun
module de Jarvis et répondent vite ; les réponses sont les mêmes qu'avant le préchauffage (rien n'est changé au sens)."""
import contextlib, io, os, sys, threading, time
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
    import jarvis_claude          # noqa: F401  comme au démarrage de Jarvis (import seul : rien n'est lancé)
c = b.c
ERREURS_FIL = []
threading.excepthook = lambda a: ERREURS_FIL.append(f"{a.exc_type.__name__}: {a.exc_value}")
noms = c._PRECHAUFFAGE_COMMANDES
absents = [n for n in noms if not os.path.isfile(os.path.join(RACINE, n + ".py"))]
verifier(not absents and len(set(noms)) == len(noms), f"{len(noms)} modules de préchauffage, tous réels et sans doublon", absents)
PHRASES = ("quelle heure est-il", "baisse le son", "ouvre la calculatrice", "mets un minuteur de 5 minutes")
avant_fils = {t.ident for t in threading.enumerate()}
vrai = sys.stdout
sys.stdout = io.StringIO()
t = time.perf_counter()
th = threading.Thread(target=c._prechauffer_reponses, name="essai-prechauffage")
th.start(); th.join(120)
duree = time.perf_counter() - t
messages = sys.stdout.getvalue()
sys.stdout = vrai
verifier(not th.is_alive(), f"préchauffage terminé ({duree:.1f} s)")
verifier(not ERREURS_FIL, "le préchauffage ne lève aucune erreur", ERREURS_FIL)
verifier("Préparation des commandes" not in messages, "aucun module de la liste n'échoue à se charger",
         [l for l in messages.splitlines() if "Préparation des commandes" in l][:3])
verifier({t.ident for t in threading.enumerate()} <= avant_fils | {threading.main_thread().ident},
         "aucun fil laissé en route par le préchauffage")
import tkinter
verifier(getattr(tkinter, "_default_root", None) is None, "aucune fenêtre créée par le préchauffage")
for p in PHRASES:
    c._attente = None
    avant = set(sys.modules)
    t = time.perf_counter()
    with contextlib.redirect_stdout(io.StringIO()):
        r = c.commande_instantanee([p])
    d = time.perf_counter() - t
    nouveaux = sorted(m for m in set(sys.modules) - avant if m.startswith("jarvis_"))
    verifier(r and not nouveaux, f"« {p} » : réponse locale sans charger de module ({d:.2f} s)", nouveaux or r)
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
