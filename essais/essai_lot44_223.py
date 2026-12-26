# -*- coding: utf-8 -*-
"""2.23 (lots 44 et 45) : rendez-vous ajoutés à la voix, liste de tâches, textes francs sans IA, changement de voix,
rappel pour quelqu'un, vidéo d'un sujet. Tout dans le bac à sable."""
import contextlib
import io
import sys
from unittest.mock import patch
import bac_a_sable as bac
c = bac.c
rates = 0
import jarvis_fenetres
import jarvis_pratique
import jarvis_sans_ia
import jarvis_web
jarvis_fenetres.fenetres = lambda *a, **k: []


def dire(t):
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([t], annoncer=lambda *a, **k: None))


def ok(nom, vrai, detail=""):
    global rates
    rates += not vrai
    print(("  ok   " if vrai else "  RATE ") + nom + ("" if vrai else "  -> " + str(detail)[:200]))


def neuf():
    c._annuler_confirmation()
    c._derniere_locale.update(texte="", quand=0.0)


# 1. les rendez-vous
for t, mots in (("ajoute un rendez-vous chez le dentiste mardi à 14 heures", ("C'est noté", "mardi à 14 heures", "dentiste")),
                ("note un rendez-vous chez le coiffeur mercredi à 10 heures", ("C'est noté", "coiffeur")),
                ("mets dans mon agenda réunion parents jeudi à 18 heures", ("C'est noté", "réunion parents")),
                ("ajoute à mon calendrier la visite du plombier vendredi à 8 heures", ("C'est noté", "plombier"))):
    neuf()
    r = dire(t)
    ok(t, all(m in r for m in mots), r)
neuf()
r = dire("ajoute un rendez-vous chez le dentiste")
ok("sans jour : il le demande", "Quel jour" in r and "dentiste" in r, r)
neuf()
r = dire("qu'est-ce que j'ai mardi")
ok("et il est bien dans le calendrier", "dentiste" in r, r)

# 2. les tâches de la personne, pas les recherches de Jarvis
neuf()
dire("ajoute une tâche acheter des piles")
for t in ("quelles sont mes tâches", "lis mes tâches", "est-ce que j'ai des tâches"):
    r = dire(t)
    ok(t, "acheter des piles" in r, r)
r = dire("supprime toutes mes tâches")
ok("tout effacer demande un « oui »", "Dites oui" in r or "Dis oui" in r, r)
import jarvis_taches
ok("« tâche de fond » et « recherches » restent pour Jarvis", jarvis_taches._sa_liste("quelles sont mes tâches") and not jarvis_taches._sa_liste("annule la tâche de fond") and not jarvis_taches._sa_liste("où en sont mes recherches"))

# 3. ce qui avait été cassé pendant les travaux de la 2.23
neuf()
for t in ("change de voix", "change ta voix"):
    r = dire(t)
    ok(t + " : change la voix, n'ouvre pas les réglages", "voix" in r and "réglages" not in r, r)
neuf()
r = dire("rappelle à Sam demain à 10 heures de prendre le train")
ok("« Sam demain à 10 heures » n'est pas un prénom", "Sam demain" not in r, r)
neuf()
r = dire("rappelle à Sam de prendre le train")
ok("sans date : comme avant", r != "None", r)

# 4. sans IA : franc, jamais « je n'ai pas compris » pour une demande bien comprise
non = lambda: False
for t, mot in (("récite-moi un poème", "inventer"), ("donne-moi une recette de crêpes", "recette"), ("fais-moi un quiz", "quiz"), ("écris-moi une lettre de motivation", "rédiger")):
    r = jarvis_sans_ia.phrase(False, non, t)
    ok("sans IA : " + t, mot in r and "compris" not in r and jarvis_sans_ia.est(r), r)
    ok("sans IA, en « vous » : " + t, "vous" in jarvis_sans_ia.phrase(True, non, t) or "Dites" in jarvis_sans_ia.phrase(True, non, t))
ok("une phrase incomprise reste une réponse courte", jarvis_sans_ia.phrase(False, non, "blablabla turlututu") in [x for p in jarvis_sans_ia.COURTES for x in p])
ok("une question n'est pas une création", jarvis_sans_ia.creer("où est la lettre de mamie") is None)
neuf()
ok("aucun quiz en cours", "Aucun quiz" in dire("arrête le quiz"))
dire("interroge-moi sur les tables de multiplication")
r = dire("arrête le quiz")
ok("un quiz en cours s'arrête vraiment", "Aucun quiz" not in r and r != "None", r)

# 5. les autres
neuf()
r = dire("est-ce que tu m'écoutes tout le temps")
ok("écoute permanente : répond à la question", "micro" in r and "nom" in r, r)
for t in ("restaure le fichier que je viens de supprimer", "récupère le document supprimé"):
    neuf()
    r = dire(t)
    ok(t, "corbeille" in r, r)
neuf()
r = dire("supprime le fichier essai")
ok("supprimer un fichier : toujours refusé", "ne supprime pas" in r, r)
vus, ouverts = [], []


def faux_youtube(recherche, auteur_demande=False, au_choix=False, morceau=False):
    vus.append((recherche, auteur_demande))
    return None if auteur_demande else ("abcdefghijk", "Des chats")


with patch.object(c, "_youtube", faux_youtube), patch.object(jarvis_web, "ouvrir_devant", lambda u, *a, **k: ouverts.append(u)):
    neuf()
    r = dire("mets une vidéo de chats en plein écran")
ok("une vidéo de chats : un sujet, lancée", ouverts and "watch" in ouverts[-1] and vus[-1] == ("chats", False) and "plein écran" in r, (vus, ouverts, r))
import jarvis_musique
appuis = []
with patch.object(jarvis_pratique, "_fenetre_active", lambda: "chats - YouTube - Google Chrome"), patch.object(jarvis_musique, "lectures", lambda: []), \
        patch.object(jarvis_pratique, "touches", lambda *a, **k: appuis.append(a)):
    r = jarvis_pratique.commande_avance("avance de 30 secondes")
ok("« avance » sans vidéo : le dit, aucune touche", "Aucune vidéo" in r and not appuis, r)
print("TOUT EST BON" if not rates else f"{rates} RATÉ(S)")
sys.exit(1 if rates else 0)
