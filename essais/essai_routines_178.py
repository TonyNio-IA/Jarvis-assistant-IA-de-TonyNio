# -*- coding: utf-8 -*-
"""Essai des routines vocales (1.78) : fichier temporaire, faux exécuteur, faux profil. Rien de réel n'est touché."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import os
import sys
import tempfile
import time
import types

sys.path.insert(0, _RACINE)
import jarvis_routines as r

reussis = total = 0
erreurs = 0


def verif(cond, nom):
    global reussis, total, erreurs
    total += 1
    if cond:
        reussis += 1
        print("OK   ", nom)
    else:
        erreurs += 1
        print("ERREUR", nom)


dossier = tempfile.mkdtemp(prefix="essai_routines_")
r.FICHIER = os.path.join(dossier, "routines.json")
r.time = types.SimpleNamespace(time=time.time, sleep=lambda s: None)
profil = {"nom": ""}
r._profil = lambda: profil["nom"]
faits = []
attente = {"oui": False}


def executer(phrase):
    faits.append(phrase)
    if "ouvre chrome" in phrase:
        return "J'ouvre Chrome."
    if "bloc-notes" in phrase or "bloc notes" in phrase:
        return "J'ouvre le Bloc-notes."
    if "météo" in phrase or "meteo" in phrase:
        return "Il fait doux, 14 degrés."
    if "question" in phrase:
        attente["oui"] = True
        return "Tu es sûr ?"
    if "inconnue" in phrase:
        return None
    return "C'est fait."


def dire(t, **kw):
    return r.commande(t, executer, lambda: attente["oui"], **kw)


# 1. création pas à pas
rep = dire("crée une routine mode travail")
verif(rep and "première action" in rep and rep.rstrip().endswith("?"), f"demande la première action : {rep}")
rep = dire("ouvre Chrome")
verif(rep and "1 action" in rep and rep.rstrip().endswith("?"), f"première action notée : {rep}")
rep = dire("ouvre le bloc-notes puis mets la météo")
verif(rep and "3 actions" in rep, f"deux actions d'un coup : {rep}")
rep = dire("c'est tout")
verif(rep and "Je la garde ?" in rep and "ouvre chrome" in rep, f"relit la routine : {rep}")
verif(not r.routines(""), "rien n'est gardé avant le oui")
rep = dire("oui")
verif(rep and "gardé" in rep, f"gardée après le oui : {rep}")
verif([a for a in r.routines("")["mode travail"]["actions"]] == ["ouvre chrome", "ouvre le bloc-notes", "mets la météo"],
      f"les actions et leur ordre : {r.routines('')['mode travail']['actions']}")

# 2. création d'un seul coup, puis refus
rep = dire("crée la routine soir calme avec baisse le volume puis mets la météo")
verif(rep and "Je la garde ?" in rep and "baisse le volume" in rep, f"d'un seul coup : {rep}")
rep = dire("non")
verif(rep and "ne la garde pas" in rep and "soir calme" not in r.routines(""), f"refusée : {rep}")

# 3. lancement
faits.clear()
rep = dire("lance la routine mode travail")
verif(faits == ["ouvre chrome", "ouvre le bloc-notes", "mets la météo"], f"actions lancées dans l'ordre : {faits}")
verif(rep and "Chrome" in rep or rep and "lancée" in rep, f"réponse de la routine : {rep}")
for phrase in ("mode travail", "active la routine mode travail", "lance mode travail", "exécute ma routine mode travail",
               "routine mode travail", "lance la routine mode travaille", "démarre la routine mode travail"):
    faits.clear()
    rep = dire(phrase)
    verif(len(faits) == 3, f"se lance avec : {phrase}")

# 4. liste et détail
rep = dire("quelles sont mes routines")
verif(rep and "mode travail" in rep, f"liste : {rep}")
for phrase in ("mes routines", "liste mes routines", "j'ai quelles routines", "combien de routines j'ai"):
    verif(bool(dire(phrase)), f"liste avec : {phrase}")
rep = dire("que fait la routine mode travail")
verif(rep and "ouvre chrome" in rep, f"détail : {rep}")

# 5. garde-fous
for phrase in ("éteins l'ordinateur", "envoie un mail à Paul", "supprime mes fichiers", "installe VLC", "mets l'ordinateur en veille"):
    dire("crée une routine essai refus")
    rep = dire(phrase)
    verif(rep and "ne mets pas" in rep, f"étape refusée : {phrase}")
    dire("annule")
verif(not r._etat["phase"], "annulation : plus rien en cours")
rep = dire("crée une routine bonjour")
verif(rep and "trop court" in rep.lower() or rep and "pris" in rep, f"nom réservé refusé : {rep}")
dire("annule")
dire("crée une routine neuf actions")
for i in range(8):                       # 2.23 (n° 264) : à la 8e, la question vient tout de suite
    rep = dire(f"ouvre le site numéro {i}")
verif(rep and "Je la garde ?" in rep, f"limite de 8 actions : {rep}")
dire("non")

# 6. étape qui pose une question : la routine s'arrête
dire("crée la routine avec question avec fais une question puis ouvre chrome")
dire("oui")
faits.clear()
rep = dire("lance la routine avec question")
verif(faits == ["fais une question"] and rep and "m'arrête" in rep, f"s'arrête sur une confirmation : {faits} {rep}")
attente["oui"] = False

# 7. étape non comprise : on continue et on le dit
dire("crée la routine essai inconnue avec fais l'inconnue puis ouvre chrome")
dire("oui")
faits.clear()
rep = dire("lance la routine essai inconnue")
verif(len(faits) == 2 and rep and "pas compris" in rep and "inconnue" in rep, f"étape non comprise signalée : {rep}")

# 8. suppression
rep = dire("supprime la routine essai inconnue")
verif(rep and rep.rstrip().endswith("?"), f"demande confirmation : {rep}")
rep = dire("non")
verif(rep and "ne supprime rien" in rep and "essai inconnue" in r.routines(""), f"suppression refusée : {rep}")
dire("supprime la routine essai inconnue")
rep = dire("oui")
verif(rep and "supprimée" in rep and "essai inconnue" not in r.routines(""), f"supprimée : {rep}")
dire("supprime toutes mes routines")
rep = dire("oui")
verif(rep and "supprimées" in rep and not r.routines(""), f"toutes supprimées : {rep}")

# 9. profils séparés
profil["nom"] = "Élise"
verif("mode travail" not in r.routines("Élise"), "autre profil : pas de routine de l'autre")
dire("crée la routine ménage avec mets la météo")
dire("oui")
verif("ménage" in [v["nom"] for v in r.routines("Élise").values()] or "menage" in r.routines("Élise"), "routine du profil Élise")
profil["nom"] = ""
verif(not r.routines(""), "le profil principal ne voit pas celle d'Élise")

# 10. enfant, invité
rep = dire("crée une routine jeux", enfant=True)
verif(rep and "adulte" in rep, f"enfant ne crée pas : {rep}")
rep = dire("supprime la routine jeux", invite=True)
verif(rep and "adulte" in rep, f"invité ne supprime pas : {rep}")
dire("crée la routine détente avec mets la météo")
dire("oui")
faits.clear()
verif(dire("détente", invite=True) is None and not faits, "invité ne lance pas les routines")

# 11. phrases sans rapport : jamais détournées
for phrase in ("allume la lumière", "quelle heure est-il", "ouvre Chrome", "mets de la musique", "bonjour", "mode nuit",
               "oui", "non", "c'est tout", "quelle est ma routine du matin", "météo"):
    faits.clear()
    verif(dire(phrase) is None and not faits, f"pas détourné : {phrase}")

# 11b. pendant la dictée, une demande sur les routines n'est pas une action
dire("crée une routine piège")
dire("ouvre chrome")
rep = dire("mes routines")
verif(rep and "routine" in rep and not r._etat["phase"] and "Noté" not in rep, f"liste pendant la dictée : {rep}")
dire("crée une routine piège deux")
dire("ouvre chrome")
dire("crée une routine piège trois")
verif(r._etat["phase"] in ("nom", "etapes") and r._etat["nom"] != "piège deux", "nouvelle création pendant la dictée")
dire("annule")
rep = dire("crée une routine éteins l'ordinateur")
verif(rep and ("trop court" in rep or "pris" in rep), f"nom interdit refusé : {rep}")
dire("annule")

# 12. création périmée : une vieille création ne capte plus rien
dire("crée une routine périmée")
r._etat["quand"] = time.time() - 10000
verif(dire("ouvre Chrome") is None and not r._etat["phase"], "création périmée oubliée")

# 13. fichier abîmé : pas de plantage
with open(r.FICHIER, "w", encoding="utf-8") as f:
    f.write("{pas du json")
verif(r.routines("") == {} and (dire("mes routines") or "aucune" in "aucune"), "fichier abîmé : pas de plantage")
with open(r.FICHIER, "w", encoding="utf-8") as f:
    f.write("[1, 2]")
verif(r.routines("") == {}, "fichier de mauvaise forme : pas de plantage")

# 14. vouvoiement
import jarvis_demandes175
avant = jarvis_demandes175._vous
jarvis_demandes175._vous = lambda: True
rep = dire("crée une routine soir")
verif(rep and "Dites-moi" in rep, f"vouvoiement : {rep}")
jarvis_demandes175._vous = avant
dire("annule")

print(f"\nerreurs : {erreurs}")
print(f"{reussis} / {total} essais réussis.")
sys.exit(1 if erreurs else 0)