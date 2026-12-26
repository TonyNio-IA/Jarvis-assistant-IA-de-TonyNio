# -*- coding: utf-8 -*-
"""Essai de jarvis_rappels_modif (2.23) : changer, retirer un rappel ou un réveil, rallonger un minuteur.
Copie isolée de Jarvis, rappels inventés ; on vérifie ce qui est ENREGISTRÉ, pas seulement la réponse."""
import contextlib, datetime as dt, glob, io, json, os, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
D = os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="rappels_modif_")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
BONS, RATES = 0, 0
N = dt.datetime.now()


def j(n, h, m=0):
    return (N + dt.timedelta(days=n)).replace(hour=h, minute=m, second=0, microsecond=0)


def lire():
    return sorted(c._lire_rappels(), key=lambda r: r["quand"])


def poser(*liste):
    c._attente = None
    c._ecrire_rappels([{"quand": q.timestamp() if isinstance(q, dt.datetime) else q, "message": m, "debut": time.time(), **k} for q, m, k in liste])


def dire(p):
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([p]))


def note(ok, quoi, detail=""):
    global BONS, RATES
    BONS, RATES = BONS + bool(ok), RATES + (not ok)
    if not ok:
        print("NON  " + quoi, "|", detail)


REV = lambda q, **k: (q, f"Il est {c._heure_parlee(q.hour, q.minute)}, c'est l'heure de te réveiller.", dict(alarme=True, **k))
RAP = lambda q, t, **k: (q, f"Rappel : {t}.", k)
S = (0 - N.weekday()) % 7 or 7                       # lundi prochain
JL = "lundi"
BASE = lambda: (REV(j(1, 6, 30)), REV(j(S if S != 1 else 8, 7)), RAP(j(1, 9), "appeler le garage"), RAP(j(1, 20), "appeler ma sœur"),
                RAP(j(3, 18), "sortir les poubelles"))


def montre(L):
    return [(dt.datetime.fromtimestamp(r["quand"]).strftime("%d/%m %H:%M"), r["message"]) for r in L]


def change(p, garde=None, neuf=None, mot="", base=None):
    """garde : nombre attendu d'éléments ; neuf : un moment qui doit exister ; mot : dans la réponse."""
    poser(*(base or BASE()))
    avant = lire()
    r = dire(p)
    apres = lire()
    ok = len(apres) == (len(avant) if garde is None else garde) and mot.lower() in r.lower()
    if neuf is not None:
        ok = ok and any(abs(x["quand"] - neuf.timestamp()) < 1 for x in apres) and sum(x not in avant for x in apres) == 1
    if garde is None and neuf is None:
        ok = ok and apres == avant
    note(ok, p, (r, montre(apres)))
    return apres


UN = lambda: (REV(j(1, 7)),)
# changer
change("décale mon réveil à 8h", neuf=j(1, 8), base=UN(), mot="passe de")
change("décale mon réveil de demain à 8h", neuf=j(1, 8))
change("change l'alarme de 6h30 à 7h15", neuf=j(1, 7, 15))
change("déplace mon réveil de 6h30 à 7h15", neuf=j(1, 7, 15))
change("repousse mon réveil d'une demi-heure", neuf=j(1, 7, 30), base=UN())
change("avance mon réveil de 15 minutes", neuf=j(1, 6, 45), base=UN())
change("avance le réveil de lundi de 30 minutes", neuf=j(S if S != 1 else 8, 6, 30), base=None if S != 1 else (REV(j(8, 7)),)) if S != 1 else None
change("repousse le rappel du garage d'une heure", neuf=j(1, 10))
change("change le rappel des poubelles à 19h30", neuf=j(3, 19, 30))
change("repousse le rappel du garage à après-demain 10h", neuf=j(2, 10))
change("mon réveil", mot="")
change("décale mon réveil une heure plus tard", neuf=j(1, 8), base=UN())
change("modifie mon réveil", mot="quelle heure", base=UN())
change("décale mon réveil à 8h", mot="j'en ai 2")
change("décale mon rappel à 16h", mot="j'en ai 3")
change("décale le rappel du dentiste à 16h", mot="je ne trouve pas")
change("décale mon réveil à 25h", mot="n'existe pas", base=UN())
a = change("décale mon réveil à 8h", neuf=j(1, 8), base=UN())
note(a and "8 heures" in a[0]["message"] and a[0].get("alarme"), "le texte du réveil suit la nouvelle heure", montre(a))
poser((c._prochaine_fois([0, 1, 2, 3, 4], 7, 0, time.time()), "Il est 7 heures, c'est l'heure de te réveiller.", dict(alarme=True, repete=[0, 1, 2, 3, 4])))
r, L = dire("décale mon réveil à 8h"), lire()
note(len(L) == 1 and L[0]["repete"] == [0, 1, 2, 3, 4] and dt.datetime.fromtimestamp(L[0]["quand"]).hour == 8, "réveil répété : l'heure change, les jours restent", (r, montre(L)))
poser(); note("aucun" in dire("décale mon réveil à 8h").lower() and not lire(), "aucun réveil : dit, rien de créé", montre(lire()))

# retirer
change("annule le réveil de demain", garde=4, mot="6 heures 30")
change("annule mon réveil de 6h30", garde=4)
change("supprime le rappel de ma soeur", garde=4, mot="sœur")
change("annule le rappel du garage", garde=4, mot="garage")
change("supprime le rappel des poubelles", garde=4, mot="poubelles")
change("annule le rappel du dentiste", mot="")
change("annule mon réveil", mot="")
change("annule le rappel du garage", mot="j'en ai 2", base=(RAP(j(1, 9), "appeler le garage"), RAP(j(2, 9), "appeler le garage")))
REP = (c._prochaine_fois(list(range(7)), 6, 30, time.time()), "Il est 6 heures 30, c'est l'heure de te réveiller.", dict(alarme=True, repete=list(range(7))))
change("annule le réveil de demain", mot="revient tous les jours", base=(REP,))
change("annule le réveil de demain", mot="j'en ai 2", base=(REP, REV(j(1, 6, 30))))
poser(*BASE()); r = dire("supprime tous mes rappels")
note("oui" in r and len(lire()) == 5, "tout supprimer : demande d'abord", r)
r = dire("oui"); L = lire()
note(len(L) == 2 and all(x.get("alarme") for x in L), "« oui » : les 3 rappels partent, les réveils restent", (r, montre(L)))
poser(*BASE()); dire("supprime tous mes rappels"); r = dire("non")
note(len(lire()) == 5, "« non » : rien n'est supprimé", r)

# minuteurs
MIN = lambda s, nom=None: (time.time() + s, f"Le minuteur {nom} est terminé." if nom else "Le minuteur de 10 minutes est terminé.", {"nom": nom} if nom else {})


def minuteur(p, ecart=0, mot="", base=None, qui=0):
    base = base or (MIN(600),)
    poser(*base)
    avant = lire()
    r = dire(p)
    apres = lire()
    note(len(apres) == len(avant) and abs(apres[qui]["quand"] - avant[qui]["quand"] - ecart) < 1.5 and mot.lower() in r.lower(), p, (r, montre(apres)))


minuteur("ajoute 5 minutes au minuteur", 300, "sonnera dans 15 minutes")
minuteur("rajoute 2 minutes", 120)
minuteur("ajoute 5 minutes de plus", 300)
minuteur("prolonge le minuteur de 5 minutes", 300)
minuteur("enlève 3 minutes au minuteur", -180)
minuteur("enlève 3 minutes", -180)
minuteur("enlève 20 minutes au minuteur", 0, "rien changé")
minuteur("ajoute 5 minutes au minuteur", 0, "lequel", base=(MIN(600), MIN(900, "pâtes")))
minuteur("ajoute 5 minutes au minuteur des pâtes", 300, "pâtes", base=(MIN(600), MIN(900, "pâtes")), qui=1)
minuteur("mets le minuteur en pause", 0, "pause")
poser(); r = dire("ajoute 5 minutes au minuteur")
note(not lire() and "aucun" in r.lower(), "aucun minuteur : rien n'est lancé", r)
poser(MIN(600)); r = dire("mets un minuteur de 5 minutes")
note(len(lire()) == 2, "un nouveau minuteur reste un nouveau minuteur", r)
poser(MIN(600)); dire("ajoute du lait à la liste")
note(len(lire()) == 1, "la liste de courses n'est pas touchée")
print(f"TOTAL {BONS} sur {BONS + RATES}")
sys.exit(1 if RATES else 0)
