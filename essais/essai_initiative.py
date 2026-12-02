# -*- coding: utf-8 -*-
"""Essai de l'initiative (jarvis_initiative) : Jarvis remarque une habitude et propose, une seule fois, de s'en occuper.
Dans le bac à sable, avec une fausse horloge (plusieurs jours simulés) : rien n'est écrit dans les fichiers de Jarvis.
    python essais\\essai_initiative.py"""
import contextlib, datetime, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
os.environ.pop("JARVIS_STYLE_ESSAI", None)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_initiative as I
import jarvis_routines as R
import jarvis_routines_prog as RP
import jarvis_personnalite as P
ok = ko = 0
HORLOGE = [0.0]
I.maintenant = lambda: HORLOGE[0]


def verif(nom, cond, detail=""):
    global ok, ko
    if cond:
        ok += 1
    else:
        ko += 1
        print("NON", nom, "->", detail)


def a(jour, h, m=0):
    """Vendredi 4 décembre 2026 = jour 0 (jours 1-2 : le week-end ; 3-7 : du lundi au vendredi ; 10 : lundi)."""
    return datetime.datetime(2026, 12, 4, h, m).timestamp() + jour * 86400


def remise():
    for f in (I._chemin(), R.FICHIER, RP.FICHIER):
        if os.path.exists(f):
            os.remove(f)
    c._attente = None


ATTENTE = []


def fausse_conf(action):
    ATTENTE.append(action)


def demande(phrase, ts, reponse="Il fera 12 degrés."):
    HORLOGE[0] = ts
    ATTENTE.clear()
    return I.apres(phrase, reponse, fausse_conf)


# ---------- 1. reconnaître les demandes ----------
for p, attendu in (("quelle est la météo", "meteo"), ("Jarvis, quel temps fait-il ?", "meteo"), ("la météo", "meteo"),
                   ("il va pleuvoir aujourd'hui ?", "meteo"), ("la météo de demain", "meteo_demain"),
                   ("quel temps fera-t-il demain", "meteo_demain"), ("la météo à Paris", None), ("la météo de la semaine", None),
                   ("quelles sont les actualités", "infos"), ("les infos du jour", "infos"), ("donne-moi les actus", "infos"),
                   ("les infos sur la PS5", None), ("mon agenda", "agenda"), ("qu'est-ce que j'ai aujourd'hui", "agenda"),
                   ("qu'est-ce que j'ai de prévu", "agenda"), ("mets de la musique", None), ("quelle heure est-il", None),
                   ("explique-moi la météo des plages en été pour mon exposé de géographie s'il te plaît", None)):
    verif(f"catégorie « {p} »", I.categorie(p) == attendu, I.categorie(p))

# ---------- 2. une habitude du matin -> une proposition ----------
remise()
verif("jour 1 : rien", demande("quelle est la météo", a(0, 8, 5)) == "")
verif("jour 2 : rien", demande("quelle est la météo", a(1, 7, 55)) == "")
verif("jour 3 : rien", demande("la météo", a(2, 8, 20)) == "")
r = demande("quel temps fait-il", a(3, 8, 10))
verif("jour 4 à la même heure : la proposition", "presque chaque matin" in r and "Dis oui" in r or "Dites oui" in r, r)
verif("proposition : tous les jours vers 8 h", "tous les jours à 8 heures" in r, r)
verif("proposition : jamais « Monsieur »", "Monsieur" not in r, r)
verif("le « oui » est préparé", len(ATTENTE) == 1)
dit = ATTENTE[0]() if ATTENTE else ""
verif("« oui » : c'est fait, avec l'heure", "C'est fait" in dit and "8 heures" in dit, dit)
rt = R.routines(None)
verif("la routine existe, avec la phrase habituelle", "meteo du matin" in rt and rt["meteo du matin"]["actions"] == ["quel temps fait-il"], rt)
tache = RP.taches(None).get("meteo du matin")
verif("et elle est programmée à 8 h tous les jours", tache and tache["heure"] == "08:00" and tache["jours"] == list(range(7)), tache)
verif("les routines programmées sont allumées", RP.actif(None))
verif("jour 5 : plus jamais proposée", demande("quelle est la météo", a(4, 8, 0)) == "")
verif("jour 12 : toujours pas", demande("quelle est la météo", a(11, 8, 0)) == "")

# ---------- 3. ce qui n'est pas une habitude ----------
remise()
for j, h in ((0, 8), (1, 13), (2, 19), (3, 10), (4, 22), (5, 16)):
    r = demande("quelle est la météo", a(j, h))
verif("demandes à des heures éparpillées : rien", r == "", r)
remise()
dites = {j: demande("mon agenda", a(j, 9)) for j in (0, 1, 2, 9, 10, 11)}
verif("4 jours mais pas assez récents : rien ; dès 2 jours récents : proposée",
      not any(dites[j] for j in (0, 1, 2)) and "agenda" in dites[9] and not dites[10] and not dites[11], dites)
remise()
for j in (0, 1, 2):
    demande("mon agenda", a(j, 9))
r = demande("mon agenda", a(3, 9), reponse=None)
verif("pas de réponse de Jarvis : rien n'est proposé", r == "", r)

# ---------- 4. en semaine seulement ; une proposition par jour ----------
remise()
dites = {}
for j in (3, 4, 5, 6, 7, 10, 11):             # du lundi 7 au vendredi 11, puis lundi 14 et mardi 15 décembre
    dites[j] = demande("quelles sont les actualités", a(j, 18, 30))
r = dites[10]
verif("semaine pas finie : on attend (on ne sait pas encore si c'est le week-end aussi)", not any(dites[j] for j in (3, 4, 5, 6, 7)), dites)
verif("actualités du soir en semaine : « en semaine à 18 heures 30 », après un week-end sans", "en semaine à 18 heures 30" in r, r)
remise()
dites = {j: demande("quelle est la météo", a(j, 8)) for j in (0, 1, 2, 3, 4, 5)}   # du vendredi au mercredi
verif("tous les jours, week-end compris : « tous les jours »", "tous les jours" in dites[3], dites)
verif("le soir : « presque chaque soir »", "chaque soir" in r, r)
remise()
for j in (0, 1, 2):
    demande("quelle est la météo", a(j, 8))
    demande("mon agenda", a(j, 8, 2))
r1 = demande("quelle est la météo", a(3, 8))
r2 = demande("mon agenda", a(3, 8, 2))
verif("deux habitudes mûres le même jour : une seule proposition", bool(r1) and not r2, (r1, r2))
r3 = demande("mon agenda", a(4, 8, 2))
verif("…l'autre le lendemain", "agenda" in r3, r3)

# ---------- 5. modes et réglages ----------
remise()
for j in (0, 1, 2):
    demande("quelle est la météo", a(j, 8))
HORLOGE[0] = a(3, 8)
verif("mode enfant : jamais", I.apres("quelle est la météo", "Il fait beau.", fausse_conf, enfant=True) == "")
verif("mode invité : jamais", I.apres("quelle est la météo", "Il fait beau.", fausse_conf, invite=True) == "")
verif("« arrête tes propositions »", "plus rien" in (I.commande("Jarvis, arrête tes propositions") or ""))
verif("coupé : rien", demande("quelle est la météo", a(3, 8, 5)) == "")
verif("« tu peux de nouveau me proposer des choses »", "habitude" in (I.commande("tu peux de nouveau me proposer des choses") or ""))
verif("remis : la proposition revient", "chaque matin" in demande("quelle est la météo", a(3, 8, 10)))
for p in ("ne me propose plus rien", "désactive les suggestions", "plus de propositions", "stop les propositions"):
    verif(f"« {p} » coupe", I.commande(p) is not None and not I.actif())
    I.commande("réactive les propositions")
for p in ("propose-moi un film", "quelle est la météo", "arrête la musique"):
    verif(f"« {p} » n'est pas un réglage", I.commande(p) is None)

# ---------- 6. déjà automatisée ; vouvoiement ----------
remise()
R._garder(None, "mon matin", ["quelle est la météo", "mon agenda"])
RP.programmer(None, R._n("mon matin"), heure="07:30")
for j in (0, 1, 2):
    demande("quelle est la météo", a(j, 8))
verif("la personne a déjà une routine programmée avec la météo : rien", demande("quelle est la météo", a(3, 8)) == "")
remise()
P._regler(vous=True)
for j in (0, 1, 2):
    demande("la météo de demain", a(j, 21))
r = demande("la météo de demain", a(3, 21, 10))
verif("vouvoiement : « voulez-vous » ; météo de demain le soir", "voulez-vous" in r and "de demain" in r and "chaque soir" in r, r)
dit = ATTENTE[0]() if ATTENTE else ""
verif("routine « prévisions du soir »", "previsions du soir" in R.routines(None), list(R.routines(None)))
P._regler(vous=None)

# ---------- 7. pour de vrai, dans la cascade : la proposition puis « oui » ----------
remise()
fin = ""
for j in range(4):
    HORLOGE[0] = a(j, 9)
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()):
        fin = str(c.commande_instantanee(["qu'est-ce que j'ai aujourd'hui"]) or "")
verif("cascade : la 4e fois, la réponse se termine par la proposition", "Au fait" in fin and "agenda" in fin, fin)
with contextlib.redirect_stdout(io.StringIO()):
    oui = str(c.commande_instantanee(["oui"]) or "")
verif("cascade : « oui » crée et programme la routine", "C'est fait" in oui and "agenda du matin" in R.routines(None), (oui, list(R.routines(None))))
remise()
print(f"{ok} / {ok + ko} essais réussis.")
sys.exit(1 if ko else 0)
