# -*- coding: utf-8 -*-
"""16/12/2026 (audit 2.13, point 1) : tâches de fond interrompues par un arrêt de Jarvis.
- une tâche interrompue n'est JAMAIS effacée avant que la personne ait répondu (oui : relancée ; non : abandonnée) ;
  un deuxième arrêt avant la réponse ne la perd pas ;
- « oui » quand les deux places sont prises : celles qui n'ont pas pu repartir restent gardées ;
- deux tâches identiques sont deux tâches distinctes (identifiant unique) : annuler la seconde arrête bien SON Claude.
Sans Claude ni Internet : un faux Claude (petit programme Python) tient la place."""
import os
import sys
import tempfile
import textwrap
import threading
import time

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_dossier_rapports as RAP
import jarvis_taches as tf
import jarvis_local as _jl; _jl._claude_installe = lambda: True      # Claude simulé : sans IA branchée, la recherche approfondie est refusée (2.23)

rep = tempfile.mkdtemp(prefix="essai_taches_reprise_")
tf.FICHIER = os.path.join(rep, "taches_fond.json")
RAP.DOSSIER_FORCE = os.path.join(rep, "Rapports de Jarvis")
ok = total = 0


def verifier(cond, texte, detail=""):
    global ok, total
    total += 1
    ok += bool(cond)
    print(("OK   " if cond else "RATÉ ") + texte + ("" if cond else f"  [{detail}]"))


def attendre(cond, delai=5):
    fin = time.time() + delai
    while time.time() < fin:
        if cond():
            return True
        time.sleep(0.05)
    return cond()


dits = []
tf.configurer("claude.exe", "sonnet", "WebSearch", "auto", [], rep, lambda t, e: dits.append(t))
portes = {}
_vrai_executer = tf._executer


def faux(tache):
    portes.setdefault(tache, threading.Event()).wait(10)
    return f"Résultat pour {tache}", False


tf._executer = faux
T1, T2, T3 = "compare les aspirateurs robots", "trouve des sorties en famille", "cherche des forfaits mobiles"

# ---- 1. question posée, puis Jarvis s'arrête AVANT la réponse : rien n'est perdu
tf._ecrire({"a1": {"tache": T1, "debut": time.time(), "session": "s1"}, "a2": {"tache": T2, "debut": time.time()}})
q = tf.reprise_au_demarrage()
verifier(q and "2 tâches de fond" in q, "la question est posée", q)
verifier(len(tf._lire()) == 2, "tant qu'on n'a pas répondu, les deux tâches restent sur le disque", tf._lire())
tf._reprise.update(liste=[], quand=0.0)                         # Jarvis s'arrête (la question est perdue)
q = tf.reprise_au_demarrage()                                   # deuxième démarrage
verifier(q and "2 tâches de fond" in q, "deuxième démarrage sans réponse : la question est reposée", q)
tf._reprise.update(liste=[], quand=0.0)
q = tf.reprise_au_demarrage()                                   # troisième : toujours là
verifier(q and "2 tâches de fond" in q and len(tf._lire()) == 2, "troisième démarrage : toujours deux tâches, aucune perdue")

# ---- 2. « oui » : relancées sous LEUR identifiant (pas de doublon sur le disque)
r = tf.commande(["oui"])
verifier(r and "relance 2" in r and len(tf._taches) == 2, "oui : les deux sont relancées", r)
verifier(sorted(tf._taches) == ["a1", "a2"], "relancées sous leur identifiant d'origine", sorted(tf._taches))
verifier(sorted(tf._lire()) == ["a1", "a2"], "sur le disque : les mêmes deux tâches, pas quatre", sorted(tf._lire()))
tf._annuler(list(tf._taches))
for t in (T1, T2):
    portes.setdefault(t, threading.Event()).set()
time.sleep(0.3)

# ---- 3. « oui » avec les deux places prises : la tâche qui ne peut pas repartir reste gardée
portes.clear()
tf._ecrire({"d1": {"tache": T1, "debut": time.time()}})
tf.reprise_au_demarrage()
tf.commande(["Jarvis, en tâche de fond, " + T2])
tf.commande(["Jarvis, en tâche de fond, " + T3])
r = tf.commande(["oui"])
verifier(r and "deux tâches de fond" in r, "oui avec les deux places prises : c'est dit", r)
verifier("d1" in tf._lire(), "la tâche qui n'a pas pu repartir reste gardée sur le disque", sorted(tf._lire()))
tf._annuler(list(tf._taches))
for t in (T1, T2, T3):
    portes.setdefault(t, threading.Event()).set()
time.sleep(0.3)
tf._reprise.update(liste=[], quand=0.0)
q = tf.reprise_au_demarrage()
verifier(q and "interrompue" in q, "au démarrage suivant, elle est reproposée", q)
r = tf.commande(["non"])
verifier(r and "ne relance rien" in r and "d1" not in tf._lire(), "non : elle est abandonnée, et seulement alors effacée", r)

# ---- 4. question périmée : rien n'est effacé, elle sera reposée au prochain démarrage
tf._ecrire({"c1": {"tache": T1, "debut": time.time()}})
tf.reprise_au_demarrage()
tf._reprise["quand"] = time.time() - tf.DELAI_REPRISE_S - 5
verifier(tf.commande(["oui"]) is None and not tf._taches, "question périmée : « oui » ne relance rien")
verifier("c1" in tf._lire(), "question périmée : la tâche reste gardée (pas de réponse, pas d'effacement)", tf._lire())
tf._reprise.update(liste=[], quand=0.0)
tf.reprise_au_demarrage()
tf.commande(["non"])

# ---- 5. deux tâches IDENTIQUES : annuler la seconde arrête son propre Claude
tf._executer = _vrai_executer
faux_claude = os.path.join(rep, "faux_claude.py")
open(faux_claude, "w", encoding="utf-8").write(textwrap.dedent("""
    import time
    time.sleep(30)
"""))
tf._prefixe[:] = [getattr(sys, "_base_executable", sys.executable)]   # le vrai Python (pas le lanceur de l'environnement)
tf._reglages["executable"] = faux_claude
import psutil
moi = psutil.Process()


def fausses():
    """Les faux Claude lancés par Jarvis (le python d'un environnement virtuel peut en lancer un second : on ne compte
    que ceux dont le parent n'est pas lui-même un faux Claude)."""
    liste = []
    for p in moi.children(recursive=True):
        try:
            if any("faux_claude" in a for a in (p.cmdline() or [])):
                liste.append(p)
        except psutil.Error:
            pass
    pids = {p.pid for p in liste}
    return [p for p in liste if p.ppid() not in pids]


TD = "cherche la meteo de demain a Toulouse"
tf.commande(["Jarvis, en tâche de fond, " + TD])
tf.commande(["Jarvis, en tâche de fond, " + TD])
verifier(len(tf._taches) == 2, "deux tâches identiques acceptées", len(tf._taches))
verifier(attendre(lambda: len(fausses()) == 2), "deux Claude lancés", len(fausses()))
ids = list(tf._taches)
tf._annuler([ids[-1]])
verifier(attendre(lambda: len(fausses()) == 1, 3), "annuler la seconde arrête SON Claude (il en reste un)", len(fausses()))
verifier(ids[0] in tf._taches and ids[0] in tf._lire(), "la première tâche continue, toujours gardée", sorted(tf._lire()))
tf._annuler(list(tf._taches))
verifier(attendre(lambda: not fausses(), 3), "tout annulé : plus aucun Claude", len(fausses()))
tf._prefixe[:] = []

print(f"\n{ok} / {total} essais réussis.")
sys.exit(0 if ok == total else 1)
