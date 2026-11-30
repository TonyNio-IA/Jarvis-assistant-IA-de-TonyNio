# -*- coding: utf-8 -*-
"""Essai 1.82 : mémoire des décisions (date, raison, « pourquoi avait-on choisi ») et des contradictions (alerte, choix)."""
import datetime
import os
import shutil
import sys
import tempfile

os.environ["JARVIS_STYLE_ESSAI"] = "naturel"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_memoire as M
import jarvis_decisions as D

ok = ko = 0


def verif(nom, condition, detail=""):
    global ok, ko
    if condition:
        ok += 1
    else:
        ko += 1
        print("ÉCHEC :", nom, "->", detail)


dossier = tempfile.mkdtemp(prefix="essai_dec_")
reel = M.FICHIER
M.FICHIER = os.path.join(dossier, "memoire.json")
M._donnees = None
import jarvis_memoire_fts as F
F._base_forcee = os.path.join(dossier, "memoire_index.db")
D.aujourdhui = datetime.datetime(2026, 12, 3, 10, 0)
horloge = [1000.0]
D.maintenant = lambda: horloge[0]


def dit(phrase):
    return D.commande(phrase)


def voix(phrase):
    """Comme _commande_memoire : décisions d'abord, puis la mémoire habituelle."""
    r = D.commande(phrase)
    if r:
        return r
    c = M.commande(phrase)
    return c[1] if c else None


# --- noter une décision ---
r = dit("note cette décision : on prend la Clio parce qu'elle consomme moins")
verif("décision notée avec raison", r and "C'est noté" in r and "sa raison" in r, r)
verif("fait rangé et daté", any(f["texte"].startswith("Décision du 03/12/2026 : on prend la Clio, parce qu'elle consomme") for f in M.tous()), M.faits())
verif("catégorie projets et décisions", M.categorie(M.faits()[-1]) == "Projets et décisions", M.categorie(M.faits()[-1]))
r = dit("on a décidé de repeindre le salon en bleu")
verif("« on a décidé de » sans raison", r and "dis-moi aussi pourquoi" in r, r)
r = dit("enregistre la décision : on garde la box actuelle car elle marche bien")
verif("« enregistre la décision »", r and "sa raison" in r, r)
r = dit("note cette décision : on prend la Clio parce qu'elle consomme moins")
verif("même décision : déjà notée", r and "déjà notée" in r, r)
verif("trop court refusé", dit("note cette décision : oui") is None)

# --- retrouver ---
r = dit("pourquoi avait-on choisi la Clio ?")
verif("pourquoi : raison", r and "Clio" in r and "consomme moins" in r and "03/12/2026" in r, r)
r = dit("pourquoi a-t-on décidé de repeindre le salon ?")
verif("pourquoi sans raison", r and "salon" in r and "pas noté la raison" in r, r)
r = dit("pourquoi on a choisi la box actuelle")
verif("pourquoi (on a choisi)", r and "box" in r and "marche bien" in r, r)
r = dit("pourquoi avait-on choisi le canapé ?")
verif("pourquoi : rien", r and "aucune décision" in r and "canapé" in r, r)
r = dit("quelles décisions on a prises ?")
verif("liste des décisions", r and "Clio" in r and "salon" in r and "box" in r and "3 dernières" in r, r)
verif("« garde l'ancien lecteur » n'est pas pris", D.commande("garde l'ancien lecteur de disquettes sur le bureau") is None)
r = dit("liste mes décisions")
verif("liste (variante)", r and "Clio" in r, r)
verif("phrases étrangères laissées", all(dit(p) is None for p in ["quelle heure est-il", "pourquoi le ciel est bleu",
                                                                   "mets de la musique", "retiens que je préfère le café"]))

# --- un invité ne note rien ---
import jarvis_memoire as _m
_vrai = _m._invite
_m._invite = lambda: True
verif("invité : rien noté", D.commande("note cette décision : on change de forfait") is None)
_m._invite = _vrai

# --- tutoiement (le vouvoiement est fait au centre) ---
phrase = D.commande("pourquoi avait-on choisi la Clio ?")
verif("tutoiement central", "Vous " not in phrase and "Tu " not in phrase, phrase)

# --- contradictions ---
r = voix("retiens que je préfère le café")
verif("premier souvenir sans alerte", r == "C'est retenu.", r)
r = voix("retiens que je préfère le thé")
verif("préférence contredite : alerte", r and "C'est retenu." in r and "Attention" in r and "préfère le café" in r and "remplace l'ancien" in r, r)
from jarvis_vouvoyer import vouvoyer
verif("alerte convertible en vouvoiement", " tu " not in " " + vouvoyer(r).lower() + " ", vouvoyer(r))
verif("les deux gardés en attendant", "je préfère le café" in M.faits() and "je préfère le thé" in M.faits(), M.faits())
r = dit("remplace l'ancien")
verif("remplacer", r and "remplacé" in r and "je préfère le café" not in M.faits() and "je préfère le thé" in M.faits(), (r, M.faits()))
r = dit("remplace l'ancien")
verif("plus de conflit en attente", r and "aucune contradiction" in r, r)

voix("retiens que mon rendez-vous chez le garagiste est mardi à 14 h")
r = voix("retiens que mon rendez-vous chez le garagiste est mardi à 16 h")
verif("heure contredite", r and "Attention" in r and "14 h" in r, r)
r = dit("garde l'ancien")
verif("garder l'ancien", r and "gardé l'ancien" in r and "mardi à 14 h" in " ".join(M.faits()) and "mardi à 16 h" not in " ".join(M.faits()), (r, M.faits()))

voix("retiens que j'aime le poisson")
r = voix("retiens que je n'aime pas le poisson")
verif("négation contredite", r and "Attention" in r and "j'aime le poisson" in r, r)
r = dit("garde les deux")
verif("garder les deux", r and "garde les deux" in r and "j'aime le poisson" in M.faits() and "je n'aime pas le poisson" in M.faits(), r)

# --- pas de fausses alertes ---
voix("retiens que j'aime le chocolat")
r = voix("retiens que j'aime le fromage")
verif("deux goûts : pas de conflit", r == "C'est retenu.", r)
r = voix("retiens que ma fille s'appelle Léa")
verif("autre sujet : pas de conflit", r == "C'est retenu.", r)
r = voix("retiens que le garage ferme le samedi")
verif("souvenir sans rapport", r == "C'est retenu.", r)
verif("même texte : pas de conflit", not D.contradictions("je préfère le thé"))

# --- une décision qui en contredit une autre ---
r = dit("note cette décision : on prend la Twingo parce qu'elle est moins chère")
verif("décision contraire : alerte à la saisie", r and "Attention" in r and "Clio" in r, r)
n = D.avertir("Décision du 03/12/2026 : on prend la Twingo, parce que elle est moins chère")
verif("décision contraire : détectée", "Attention" in n and "Clio" in n, n)

# --- la balise RETENIR de Claude avertit aussi ---
M.retenir("je préfère le format 24 heures")
rep = M.appliquer_balises("D'accord, c'est noté.\nRETENIR: je préfère le format 12 heures")
verif("balise RETENIR : alerte", "Attention" in rep and "24 heures" in rep and "RETENIR" not in rep, rep)

# --- délai du choix ---
voix("retiens que ma couleur favorite est le rouge")
voix("retiens que ma couleur favorite est le vert")
horloge[0] += D.DUREE_CHOIX + 5
r = dit("remplace l'ancien")
verif("choix trop tardif : plus rien en attente", r and "aucune contradiction" in r, r)
verif("rien supprimé", "ma couleur favorite est le rouge" in M.faits())

# --- le vrai memoire.json n'a pas bougé ---
verif("vrai fichier non utilisé", M.FICHIER != reel and "essai_dec_" in M.FICHIER)
M.FICHIER = reel
M._donnees = None
F._base_forcee = None
shutil.rmtree(dossier, ignore_errors=True)
print(f"{ok}/{ok + ko} OK")
sys.exit(1 if ko else 0)
