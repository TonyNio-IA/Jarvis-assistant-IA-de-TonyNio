# -*- coding: utf-8 -*-
"""Essai des taches de fond (1.85) : deux a la fois, rapports gardes, reprise apres un arret avec accord. Sans Claude ni Internet."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import json
import os
import sys
import tempfile
import threading
import time

sys.path.insert(0, _RACINE)
import jarvis_dossier_rapports as RAP
import jarvis_taches as tf
import jarvis_local as _jl; _jl._claude_installe = lambda: True      # Claude simulé : sans IA branchée, la recherche approfondie est refusée (2.23)

rep = tempfile.mkdtemp()
tf.FICHIER = os.path.join(rep, "taches_fond.json")
RAP.DOSSIER_FORCE = os.path.join(rep, "Rapports de Jarvis")
bons = mauvais = 0


def verif(nom, cond, detail=""):
    global bons, mauvais
    if cond:
        bons += 1
    else:
        mauvais += 1
        print("ECHEC :", nom, detail)


dits = []
tf.configurer("claude.exe", "sonnet", "WebSearch,WebFetch", "auto", [], _RACINE, lambda texte, erreur: dits.append((texte, erreur)))
portes = {}                     # tache -> evenement qui la libere
resultats = {}                  # tache -> (texte, erreur)


def faux(tache):
    e = portes.setdefault(tache, threading.Event())
    e.wait(10)
    return resultats.get(tache, (f"Resultat pour {tache}", False))


tf._executer = faux


def attendre(cond, delai=5):
    fin = time.time() + delai
    while time.time() < fin:
        if cond():
            return True
        time.sleep(0.05)
    return cond()


def liberer(tache, texte=None, erreur=False):
    if texte is not None:
        resultats[tache] = (texte, erreur)
    portes.setdefault(tache, threading.Event()).set()


def fichier():
    return tf._lire()


# ---- deux taches, pas trois
T1 = "compare les trois meilleurs aspirateurs robots a moins de 300 euros"
T2 = "trouve moi des idees de sorties en famille ce week-end"
T3 = "cherche les meilleurs forfaits mobiles du moment"
r1 = tf.commande(["Jarvis, en tâche de fond, " + T1])
verif("1ere lancee", r1 and "C'est parti" in r1, r1)
r2 = tf.commande(["Jarvis, prends ton temps et " + T2])
verif("2e lancee", r2 and "C'est parti" in r2, r2)
verif("2 en cours", tf.en_cours() and len(tf._taches) == 2)
verif("2 notees sur disque", len(fichier()) == 2, fichier())
r3 = tf.commande(["Jarvis, en tâche de fond, " + T3])
verif("3e refusee", r3 and "deux tâches de fond" in r3, r3)
verif("toujours 2", len(tf._taches) == 2)

# ---- suivi
r = tf.commande(["où en est ma recherche ?"])
verif("etat : deux", r and "deux tâches de fond" in r, r)

# ---- annuler : la derniere, puis toutes
r = tf.commande(["annule la tâche de fond"])
verif("annule la derniere", r and "dernière" in r and len(tf._taches) == 1, r)
verif("disque : 1 reste", len(fichier()) == 1, fichier())
r = tf.commande(["où en est ma recherche ?"])
verif("etat : une", r and "J'y travaille encore" in r, r)
r = tf.commande(["Jarvis, en tâche de fond, " + T3])
verif("place libre : relance ok", r and "C'est parti" in r and len(tf._taches) == 2, r)
r = tf.commande(["annule toutes les tâches de fond"])
verif("annule tout", r and "les deux" in r and not tf._taches, r)
verif("disque vide", fichier() == {}, fichier())
for t in (T1, T2, T3):
    liberer(t)
time.sleep(0.3)
verif("annulee : rien d'annonce", not dits, dits)
verif("rien a annuler", "Aucune" in tf.commande(["annule la tâche de fond"]))
verif("rien a suivre", "Aucune" in tf.commande(["où en est ma recherche ?"]))

# ---- fin normale : annonce + rapport
portes.clear()
T4 = "compare les aspirateurs robots de moins de 300 euros avec leur autonomie"
tf.commande(["Jarvis, en tâche de fond, " + T4])
liberer(T4, "Le premier est le meilleur rapport qualite prix. Le second est plus silencieux.")
verif("annonce faite", attendre(lambda: dits), dits)
texte, erreur = dits[0]
verif("annonce : resultat", "Ta tâche de fond est prête" in texte and "meilleur rapport" in texte and not erreur, texte)
verif("annonce : rapport", "Rapports de Jarvis" in texte, texte)
fs = RAP.lister()
verif("rapport ecrit", len(fs) == 1 and os.path.basename(fs[0]).endswith(".txt"), fs)
contenu = open(fs[0], encoding="utf-8").read()
verif("rapport : titre et texte", T4 in contenu and "meilleur rapport" in contenu and "Rapport de Jarvis du" in contenu, contenu)
verif("fini : plus rien sur disque", attendre(lambda: fichier() == {}) and not tf.en_cours())

# ---- erreur : pas de rapport
dits.clear()
T5 = "cherche des idees de cadeaux pour un anniversaire de 8 ans"
tf.commande(["Jarvis, en tâche de fond, " + T5])
liberer(T5, "Claude a rencontré un problème avec la tâche de fond.", True)
verif("erreur annoncee", attendre(lambda: dits) and dits[0][1] is True, dits)
verif("erreur : pas de rapport", len(RAP.lister()) == 1)

# ---- enfant
verif("enfant refuse", tf.commande(["Jarvis, en tâche de fond, " + T1], enfant=True).startswith("Les tâches de fond ne sont pas"))
verif("pas une tache", tf.commande(["mets la video en arriere plan"]) is None)

# ---- reprise apres un arret : on demande, on ne relance jamais seul
dits.clear()
portes.clear()
tf._ecrire({"a1": {"tache": T1, "debut": time.time()}, "a2": {"tache": T2, "debut": time.time()}})
q = tf.reprise_au_demarrage()
verif("question posee", q and "2 tâches de fond" in q and "relance" in q, q)
verif("question dite", dits and dits[0][0] == q)
verif("rien relance seul (et rien d'efface avant la reponse, 16/12)", not tf._taches and len(fichier()) == 2)
r = tf.commande(["oui"])
verif("oui : relance", r and "relance 2" in r and len(tf._taches) == 2, r)
verif("relancees : sur disque", len(fichier()) == 2)
tf._annuler(list(tf._taches))
for t in (T1, T2):
    liberer(t)
time.sleep(0.3)

dits.clear()
tf._ecrire({"b1": {"tache": T1, "debut": time.time()}})
q = tf.reprise_au_demarrage()
verif("question (une)", q and "Ta tâche de fond" in q and "interrompue" in q, q)
r = tf.commande(["non"])
verif("non : rien relance", r and "ne relance rien" in r and not tf._taches, r)
verif("non : oubliee", tf.commande(["oui"]) is None)

tf._ecrire({"c1": {"tache": T1, "debut": time.time()}})
tf.reprise_au_demarrage()
tf._reprise["quand"] = time.time() - tf.DELAI_REPRISE_S - 5
verif("question perimee : oui ne relance rien", tf.commande(["oui"]) is None and not tf._taches)
# 16/12/2026 : sans reponse, la tache reste gardee et sera reposee ; « non » l'abandonne
verif("question perimee : reposee au demarrage suivant", tf.reprise_au_demarrage() is not None)
tf.commande(["non"])
verif("apres non : pas de question", tf.reprise_au_demarrage() is None)

portes.clear()
tf._ecrire({"d1": {"tache": T1, "debut": time.time()}})
tf.reprise_au_demarrage()
tf.commande(["Jarvis, en tâche de fond, " + T2])
tf.commande(["Jarvis, en tâche de fond, " + T3])
r = tf.commande(["oui"])
verif("oui avec 2 deja en cours", r and "déjà sur deux" in r and len(tf._taches) == 2, r)
tf._annuler(list(tf._taches))
for t in (T1, T2, T3):
    liberer(t)
time.sleep(0.3)

# ---- le dossier des rapports
RAP.maintenant = None
a = RAP.enregistrer('Titre: "bizarre" / avec <signes> ? *', "texte", ["https://exemple.fr"])
verif("nom sur", a and not any(c in os.path.basename(a) for c in '\\/:*?"<>|'), a)
verif("sources", "- https://exemple.fr" in open(a, encoding="utf-8").read())
b = RAP.enregistrer('Titre: "bizarre" / avec <signes> ? *', "autre texte")
verif("jamais d'ecrasement", b and b != a and "texte" in open(a, encoding="utf-8").read() and "autre texte" in open(b, encoding="utf-8").read(), (a, b))
RAP.DOSSIER_FORCE = os.path.join(rep, "fichier.txt")
open(RAP.DOSSIER_FORCE, "w").write("x")
verif("dossier inaccessible : None sans erreur", RAP.enregistrer("t", "x") is None)
RAP.DOSSIER_FORCE = os.path.join(rep, "Rapports de Jarvis")
ouvert = []
os.startfile = lambda p: ouvert.append(p)
verif("ouvre mes rapports", "J'ouvre" in RAP.commande("ouvre mes rapports") and ouvert == [RAP.DOSSIER_FORCE], ouvert)
verif("ou sont mes rapports", RAP.commande("où sont mes rapports ?") is not None)
verif("autre phrase", RAP.commande("ouvre mes photos") is None)
verif("enfant refuse", "adulte" in RAP.commande("ouvre mes rapports", enfant=True).lower())
RAP.DOSSIER_FORCE = os.path.join(rep, "vide")
verif("pas encore de rapport", "aucun rapport" in RAP.commande("ouvre mes rapports"))
verif("documents() existe", os.path.isdir(RAP.documents()))

print(f"{bons} OK, {mauvais} echec(s)")
sys.exit(1 if mauvais else 0)
