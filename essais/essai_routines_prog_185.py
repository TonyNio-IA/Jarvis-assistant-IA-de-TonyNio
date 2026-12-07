# -*- coding: utf-8 -*-
"""Essai des routines programmees (1.85) : comprehension, confirmation, declenchement, profils, garde-fous."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import datetime
import os
import sys
import tempfile
import time

sys.path.insert(0, _RACINE)
import jarvis_routines as R
import jarvis_routines_prog as P

rep = tempfile.mkdtemp()
R.FICHIER = os.path.join(rep, "routines.json")
P.FICHIER = os.path.join(rep, "routines_prog.json")
profil = ["Tony"]
R._profil = lambda: profil[0]
bons = mauvais = 0


def verif(nom, cond, detail=""):
    global bons, mauvais
    if cond:
        bons += 1
    else:
        mauvais += 1
        print("ECHEC :", nom, detail)


def ts(j, h, m=0, s=0):
    return datetime.datetime(2026, 12, j, h, m, s).timestamp()      # 7 = lundi, 12 = samedi


for p in ("Tony", "Elodie"):
    R._garder(p, "matin", ["quelle heure est-il"])
    R._garder(p, "soiree", ["quelle heure est-il", "quel temps fait-il"])
    R._garder(p, "travail", ["quelle heure est-il"])
    R._garder(p, "accueil", ["quelle heure est-il"])

# ---- comprendre l'heure et les jours
H = P._lire_heure
verif("7 h 30", H("a 7 h 30") == (7, 30), H("a 7 h 30"))
verif("7h30", H("a 7h30") == (7, 30))
verif("19 heures", H("a 19 heures") == (19, 0))
verif("sept heures et demie", H("a sept heures et demie") == (7, 30), H("a sept heures et demie"))
verif("sept heures trente", H("a sept heures trente") == (7, 30), H("a sept heures trente"))
verif("huit heures moins le quart", H("a huit heures moins le quart") == (7, 45), H("a huit heures moins le quart"))
verif("midi", H("a midi") == (12, 0))
verif("minuit", H("a minuit") == (0, 0))
verif("7 heures du soir", H("a 7 heures du soir") == (19, 0), H("a 7 heures du soir"))
verif("25 h refuse", H("a 25 h") is None)
verif("pas d'heure", H("lance la routine du matin") is None)
J = P._lire_jours
verif("tous les jours", J("tous les jours") == list(range(7)))
verif("en semaine", J("en semaine") == list(range(5)))
verif("week-end", J("le week end") == [5, 6])
verif("lundi", J("le lundi") == [0])
verif("lundi et jeudi", J("le lundi et le jeudi") == [0, 3], J("le lundi et le jeudi"))
verif("pas de jour", J("a 7 h") is None)
S = P._lire_silence
verif("silence 1 h", S("apres une heure de silence") == 60, S("apres une heure de silence"))
verif("silence 30 min", S("apres 30 minutes de silence") == 30)
verif("silence defaut", S("quand je reviens") == P.SILENCE_DEFAUT_MIN)
verif("pas de silence", S("a 7 h") is None)

a = P.analyser("programme la routine du matin à 7 h 30 tous les jours")
verif("analyse complete", a and a["cle"] == "matin" and a["heure"] == (7, 30) and a["jours"] == list(range(7)), a)
a = P.analyser("lance la routine soirée en semaine à 19 h")
verif("analyse soiree", a and a["cle"] == "soiree" and a["heure"] == (19, 0) and a["jours"] == list(range(5)), a)
a = P.analyser("lance la routine travail au démarrage")
verif("analyse demarrage", a and a["cle"] == "travail" and a["demarrage"] and a["heure"] is None, a)
a = P.analyser("lance la routine accueil après une heure de silence")
verif("analyse silence", a and a["cle"] == "accueil" and a["silence"] == 60 and a["heure"] is None, a)
verif("lancer simple pas une programmation", P.analyser("lance la routine du matin") is None)
verif("autre phrase ignoree", P.analyser("quelle heure est-il") is None)

# ---- la conversation : eteint par defaut
verif("eteint par defaut", not P.actif("Tony"))
r = P.commande("programme la routine du matin à 7 h 30 tous les jours")
verif("refus si eteint", r and "Réglages" in r, r)
verif("rien d'enregistre", not P.taches("Tony"))

P.regler_actif(True, "Tony")
verif("actif apres reglage", P.actif("Tony") and P.ACTIF_AFFICHE)
verif("autre profil toujours eteint", not P.actif("Elodie"))
r = P.commande("programme la routine du matin à 7 h 30 tous les jours")
verif("relecture", r and "matin" in r and "7 heures 30" in r and "tous les jours" in r and "oui" in r, r)
verif("pas encore enregistre", not P.taches("Tony"))
r = P.commande("non")
verif("non annule", r and "ne programme rien" in r and not P.taches("Tony"), r)
P.commande("programme la routine du matin à 7 h 30 tous les jours")
r = P.commande("oui")
verif("oui enregistre", r and "C'est noté" in r and "matin" in P.taches("Tony"), r)
verif("enregistre juste", P.taches("Tony")["matin"]["heure"] == "07:30" and P.taches("Tony")["matin"]["jours"] == list(range(7)))
verif("pas chez Elodie", not P.taches("Elodie"))
r = P.commande("quelles routines sont programmées ?")
verif("liste", r and "matin" in r and "7 heures 30" in r, r)
r = P.commande("lance la routine soirée en semaine à 19 h")
verif("relecture soiree", r and "soiree" in r and "en semaine" in r, r)
P.commande("oui")
verif("soiree enregistree", P.taches("Tony")["soiree"]["jours"] == list(range(5)))
P.commande("lance la routine travail au démarrage")
P.commande("oui")
P.commande("lance la routine accueil après une heure de silence")
P.commande("oui")
verif("4 programmations", len(P.taches("Tony")) == 4, P.taches("Tony"))
r = P.commande("lance la routine inconnue à 8 h")
verif("routine inconnue", r and "ne trouve pas" in r, r)
r = P.commande("retire la programmation de la routine du matin")
verif("retrait", r and "retiré" in r and "matin" not in P.taches("Tony"), r)
verif("la routine existe encore", "matin" in R.routines("Tony"))
r = P.commande("remets")
verif("phrase sans rapport", r is None)

# ---- enfant / invite
r = P.commande("programme la routine du matin à 8 h", enfant=True)
verif("enfant refuse", r and "adulte" in r.lower(), r)
r = P.commande("programme la routine du matin à 8 h", invite=True)
verif("invite refuse", r and "adulte" in r.lower(), r)
verif("rien enregistre pour enfant", "matin" not in P.taches("Tony"))
verif("un_tour enfant", P.un_tour(ts(7, 8), "Tony", lambda t: None, lambda p: "x", lambda: False, lambda: False) == [])

# ---- echeances
P.programmer("Tony", "matin", "07:30", list(range(7)))
T = P.taches("Tony")["matin"]
verif("avant l'heure", P.echeance(T, "matin", ts(7, 7, 29), {}) is None)
verif("a l'heure", P.echeance(T, "matin", ts(7, 7, 30), {}) == "lancer")
verif("45 min apres", P.echeance(T, "matin", ts(7, 8, 15), {}) == "lancer")
verif("pile 1 h", P.echeance(T, "matin", ts(7, 8, 30), {}) == "lancer")
verif("1 h 01 saute", P.echeance(T, "matin", ts(7, 8, 31), {}) == "saute")
verif("deja fait", P.echeance(T, "matin", ts(7, 7, 40), {"matin": "2026-12-07"}) is None)
verif("fait hier", P.echeance(T, "matin", ts(7, 7, 40), {"matin": "2026-12-06"}) == "lancer")
P.programmer("Tony", "soiree", "19:00", list(range(5)))
Ts = P.taches("Tony")["soiree"]
verif("soiree semaine", P.echeance(Ts, "soiree", ts(7, 19, 5), {}) == "lancer")
verif("soiree samedi non", P.echeance(Ts, "soiree", ts(12, 19, 5), {}) is None)

# ---- le declenchement
dit, fait = [], []
def annoncer(t): dit.append(t)
def executer(ph):
    fait.append(ph)
    return "ok " + ph

for c in ("travail", "accueil"):
    P.retirer("Tony", c)
P.retirer("Tony", "soiree")
r = P.un_tour(ts(7, 7, 29), "Tony", annoncer, executer, lambda: False, lambda: True, lambda: False)
verif("trop tot", r == [] and not dit)
r = P.un_tour(ts(7, 7, 31), "Tony", annoncer, executer, lambda: False, lambda: True, lambda: False)
verif("lancement", r == [("matin", "lancer")], r)
verif("annonce", dit and "Je lance ta routine matin" in dit[0], dit)
verif("action executee", fait == ["quelle heure est-il"], fait)
n_dit = len(dit)
r = P.un_tour(ts(7, 7, 32), "Tony", annoncer, executer, lambda: False, lambda: True, lambda: False)
verif("une seule fois par jour", r == [] and len(dit) == n_dit)
r = P.un_tour(ts(8, 7, 31), "Tony", annoncer, executer, lambda: False, lambda: True, lambda: False)
verif("le lendemain", r == [("matin", "lancer")], r)

P.programmer("Tony", "travail", "09:00", list(range(7)))
r = P.un_tour(ts(9, 10, 30), "Tony", annoncer, executer, lambda: False, lambda: True, lambda: False)
verif("retard > 1 h : saute", ("travail", "saute") in r, r)
verif("saut note", any("travail" in x["nom"] for x in P._donnees("Tony").get("sautees", [])))
r = P.commande("quelles routines ont été sautées ?")
verif("question sautees", r and "travail" in r and "plus d'une heure" in r, r)
n_dit = len(dit)
r = P.un_tour(ts(9, 10, 31), "Tony", annoncer, executer, lambda: False, lambda: True, lambda: False)
verif("saute = pas relance", r == [] and len(dit) == n_dit)

P.programmer("Tony", "accueil", "12:00", list(range(7)))
r = P.un_tour(ts(10, 12, 1), "Tony", annoncer, executer, lambda: False, lambda: True, lambda: True)
verif("heures calmes : la routine part quand même (décision du 01/12)", ("accueil", "lancer") in r, r)
P.programmer("Tony", "soiree", "20:00", list(range(7)))
n_dit = len(dit)
r = P.un_tour(ts(10, 20, 1), "Tony", annoncer, executer, lambda: True, lambda: True, lambda: False)
verif("question en attente : on attend", r == [] and len(dit) == n_dit, r)
r = P.un_tour(ts(10, 20, 2), "Tony", annoncer, executer, lambda: False, lambda: True, lambda: False)
verif("puis on lance", r == [("soiree", "lancer")], r)

P.regler_actif(False, "Tony")
P.programmer("Tony", "matin", "07:30", list(range(7)))
r = P.un_tour(ts(14, 7, 31), "Tony", annoncer, executer, lambda: False, lambda: True, lambda: False)
verif("eteint : rien ne part", r == [])
P.regler_actif(True, "Tony")

# ---- au demarrage
for c in list(P.taches("Tony")):
    P.retirer("Tony", c)
P.programmer("Tony", "travail", None, None, demarrage=True)
dit.clear()
r = P.au_demarrage(ts(14, 9), "Tony", annoncer, executer, lambda: False, lambda: True, lambda: False)
verif("demarrage lance", r == ["travail"] and dit and "travail" in dit[0], (r, dit))
r = P.au_demarrage(ts(14, 9, 10), "Tony", annoncer, executer, lambda: False, lambda: True, lambda: False)
verif("pas deux fois en 30 min", r == [])
r = P.au_demarrage(ts(14, 9, 40), "Tony", annoncer, executer, lambda: False, lambda: True, lambda: False)
verif("plus tard oui", r == ["travail"])
r = P.au_demarrage(ts(15, 9), "Tony", annoncer, executer, lambda: False, lambda: True, lambda: True)
verif("demarrage : heures calmes, part quand même", r == ["travail"], r)
r = P.au_demarrage(ts(15, 9), "Tony", annoncer, executer, lambda: False, lambda: False, lambda: False)
verif("demarrage : enfant", r == [])

# ---- retour apres un silence
P.retirer("Tony", "travail")
P.programmer("Tony", "accueil", None, None, silence=60)
P._etat["dernier_echange"] = None
dit.clear()
verif("1er echange : rien", P.echange(ts(15, 10), "Tony", annoncer, executer, lambda: False, lambda: True, lambda: False, 0) == [])
verif("echange 10 min plus tard : rien", P.echange(ts(15, 10, 10), "Tony", annoncer, executer, lambda: False, lambda: True, lambda: False, 0) == [])
r = P.echange(ts(15, 11, 30), "Tony", annoncer, executer, lambda: False, lambda: True, lambda: False, 0)
verif("retour apres 80 min", r == ["accueil"] and dit and "accueil" in dit[0], (r, dit))
n = len(dit)
r = P.echange(ts(15, 11, 31), "Tony", annoncer, executer, lambda: False, lambda: True, lambda: False, 0)
verif("une fois", r == [] and len(dit) == n)
P._etat["dernier_echange"] = ts(15, 8)
r = P.echange(ts(15, 11), "Tony", annoncer, executer, lambda: False, lambda: False, lambda: False, 0)
verif("retour : enfant", r == [])

# ---- limites
for c in list(P.taches("Tony")):
    P.retirer("Tony", c)
for i in range(R.MAX_ROUTINES):
    R._garder("Tony", f"r{i:02d}", ["quelle heure est-il"])
    P.programmer("Tony", f"r{i:02d}", "06:00", [0])
r = P.commande("programme la routine matin à 8 h")
verif("limite", bool(r) and "beaucoup" in r, r)

# ---- reglages
import jarvis_reglages_ui as U
verif("ligne dans les Reglages", any(x[0] == "routines_prog" for x in U.REGLAGES))
verif("aide", "routines_prog" in U.AIDES)
P.regler_actif(False, "Tony")
U._appliquer("routines_prog", True)
verif("reglage applique", P.actif("Tony"))
verif("choix_actuel", U.choix_actuel("routines_prog") is True)
U._appliquer("routines_prog", False)
verif("reglage coupe", not P.actif("Tony") and U.choix_actuel("routines_prog") is False)

print(f"{bons} OK, {mauvais} echec(s)")
sys.exit(1 if mauvais else 0)
