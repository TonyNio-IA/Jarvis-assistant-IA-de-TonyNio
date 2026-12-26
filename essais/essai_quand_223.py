# -*- coding: utf-8 -*-
"""Essai de jarvis_quand (2.23) : heures, dates, durées et répétitions des rappels et des réveils. Rien n'est enregistré.
Horloge fixée : jeudi 24 décembre 2026, 4 h 44."""
import datetime as dt, os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bac_a_sable
import jarvis_quand as Q
M = dt.datetime(2026, 12, 24, 4, 44)
BONS, RATES = 0, 0


def note(ok, quoi, obtenu=""):
    global BONS, RATES
    BONS, RATES = BONS + bool(ok), RATES + (not ok)
    if not ok:
        print("NON  " + quoi, "| obtenu", obtenu)


def le(jour, h, m=0, mois=12, an=2026):
    return dt.datetime(an, mois, jour, h, m)


# (le « quand », le moment attendu) : essayé avant le texte, après le texte, et en « mets un rappel »
MOMENTS = [
    ("demain à 9h", le(25, 9)), ("demain à neuf heures et demie", le(25, 9, 30)), ("demain à 10 heures moins le quart", le(25, 9, 45)),
    ("demain à 10h moins 10", le(25, 9, 50)), ("demain à midi et demi", le(25, 12, 30)), ("demain à 6 heures du soir", le(25, 18)),
    ("demain soir à 8h", le(25, 20)), ("ce soir à 9h", le(24, 21)), ("cet après-midi à 3h", le(24, 15)), ("après-demain à 14h", le(26, 14)),
    ("dans deux jours à 14h", le(26, 14)), ("dans une semaine à 10h", le(31, 10)), ("dans quinze jours à 10h", le(8, 10, 0, 1, 2027)),
    ("dans un mois à 10h", le(24, 10, 0, 1, 2027)), ("samedi à 8h", le(26, 8)), ("lundi prochain à 8h", le(28, 8)),
    ("jeudi à 8h", le(24, 8)), ("jeudi prochain à 8h", le(31, 8)), ("jeudi à 3h", le(31, 3)), ("dimanche matin à 10h", le(27, 10)),
    ("vendredi soir à 7h", le(25, 19)), ("lundi en huit à 8h", le(4, 8, 0, 1, 2027)), ("le 2 janvier à 9h", le(2, 9, 0, 1, 2027)),
    ("le 31 décembre à 23h45", le(31, 23, 45)), ("le 1er janvier à 11h", le(1, 11, 0, 1, 2027)), ("le 15 à 10h", le(15, 10, 0, 1, 2027)),
    ("le 26 à 10h", le(26, 10)), ("le lundi 28 à 10h", le(28, 10)), ("le 29 février à 10h", le(29, 10, 0, 2, 2028)),
    ("le 14 mars 2028 à 18h", le(14, 18, 0, 3, 2028)), ("à 7h", le(24, 7)), ("à 4h", le(25, 4)), ("à minuit", le(25, 0)),
    ("à minuit et quart", le(25, 0, 15)), ("demain soir à minuit", le(26, 0)), ("à 7h demain matin", le(25, 7)), ("demain 8h15", le(25, 8, 15)),
    ("demain vers 17h", le(25, 17)), ("à huit heures vingt-cinq", le(24, 8, 25)), ("à 8 h 05", le(24, 8, 5)),
    ("dans 1h30", M + dt.timedelta(minutes=90)), ("dans une heure et demie", M + dt.timedelta(minutes=90)),
    ("dans trois quarts d'heure", M + dt.timedelta(minutes=45)), ("dans une demi-heure", M + dt.timedelta(minutes=30)),
    ("dans deux heures et quart", M + dt.timedelta(minutes=135)), ("dans une petite heure", M + dt.timedelta(hours=1)),
    ("d'ici 20 minutes", M + dt.timedelta(minutes=20)), ("10 minutes avant 15h", le(24, 14, 50))]
for dit, attendu in MOMENTS:
    for forme in ("rappelle-moi {} d'appeler le garage", "rappelle-moi d'appeler le garage {}", "mets un rappel {} pour appeler le garage"):
        p = forme.format(dit)
        q = Q.analyser(p, M)
        note(q.moment == attendu and q.texte == "appeler le garage" and q.jours is None and not q.erreur, p, q)

REPETES = [("tous les jours à 7h", list(range(7)), le(24, 7)), ("en semaine à 7h", [0, 1, 2, 3, 4], le(24, 7)), ("le week-end à 9h", [5, 6], le(26, 9)),
           ("tous les lundis à 18h", [0], le(28, 18)), ("le lundi à 18h", [0], le(28, 18)), ("tous les lundis et jeudis à 18h", [0, 3], le(24, 18)),
           ("du lundi au jeudi à 7h", [0, 1, 2, 3], le(24, 7)), ("du vendredi au dimanche à 7h", [4, 5, 6], le(25, 7)),
           ("tous les jours sauf le dimanche à 7h", [0, 1, 2, 3, 4, 5], le(24, 7)), ("tous les jours sauf le week-end à 7h", [0, 1, 2, 3, 4], le(24, 7)),
           ("chaque soir à 8h", list(range(7)), le(24, 20))]
for dit, jours, attendu in REPETES:
    q = Q.analyser(f"rappelle-moi {dit} de sortir le chien", M)
    note(q.jours == jours and q.moment == attendu and q.texte == "sortir le chien", dit, q)

REFUS = [("rappelle-moi à 25 heures de dormir", Q.PAS_HEURE), ("rappelle-moi à 7h75 de dormir", Q.PAS_HEURE),
         ("rappelle-moi le 30 février à 9h de rire", Q.PAS_DATE), ("rappelle-moi le 31 avril à 9h de rire", Q.PAS_DATE),
         ("rappelle-moi aujourd'hui à 3h de dormir", Q.PASSE), ("rappelle-moi le 24 décembre 2020 à 9h de rire", Q.PASSE),
         ("réveille-moi un jour sur deux à 7h", Q.PAS_REPETE), ("rappelle-moi tous les mois le 5 à 9h de payer", Q.PAS_REPETE),
         ("rappelle-moi toutes les 30 minutes de me lever", Q.PAS_REPETE), ("rappelle-moi une semaine sur deux le lundi à 8h de sortir le bac", Q.PAS_REPETE),
         ("rappelle-moi demain d'appeler paul", "heure ?"), ("rappelle-moi de faire les devoirs avant 18h", "heure ?")]
for p, erreur in REFUS:
    q = Q.analyser(p, M)
    note(q.erreur == erreur and q.moment is None, p, q)

TEXTES = [("rappelle-moi à 22h30 d'aller à la messe de minuit", le(24, 22, 30), "aller à la messe de minuit"),
          ("rappelle-moi à 10h de préparer le dîner de demain", le(24, 10), "préparer le dîner de demain"),
          ("rappelle-moi à 9h d'appeler paul pour lundi", le(24, 9), "appeler paul pour lundi"),
          ("rappelle-moi à 19h de regarder le journal de 20 heures", le(24, 19), "regarder le journal de 20 heures"),
          ("rappelle-moi à 8h de prendre 2 comprimés", le(24, 8), "prendre 2 comprimés"),
          ("rappelle-moi d'acheter 3 kilos de pommes demain à 17h", le(25, 17), "acheter 3 kilos de pommes"),
          ("demain à 14h, rappelle-moi d'appeler le garage", le(25, 14), "appeler le garage"),
          ("rappel à 18h appeler maman", le(24, 18), "appeler maman"), ("mets un rappel pour le dentiste demain à 14h", le(25, 14), "le dentiste"),
          ("réveille-moi à 7 heures moins le quart", le(24, 6, 45), ""), ("mets une alarme à 6h45 demain matin", le(25, 6, 45), ""),
          ("mets un réveil pour demain à 7h", le(25, 7), "")]
for p, attendu, texte in TEXTES:
    q = Q.analyser(p, M)
    note(q.moment == attendu and q.texte == texte, p, q)

DUREES = [("une heure et quart", 4500), ("d'une heure et quart", 4500), ("1h30", 5400), ("une heure trente", 5400), ("trois quarts d'heure", 2700),
          ("2 minutes et demie", 150), ("une minute trente", 90), ("deux heures dix", 7800), ("une demi-heure", 1800), ("un quart d'heure", 900),
          ("1 heure 20 minutes et 10 secondes", 4810), ("deux minutes et 30 secondes", 150), ("trente-cinq minutes", 2100),
          ("vingt et une minutes", 1260), ("une heure et 5 minutes", 3900), ("le four", None), ("", None)]
for p, v in DUREES:
    note(Q.duree(p) == v, "durée : " + p, Q.duree(p))
note(Q.lire_seulement_duree("rappelle-moi dans 20 minutes") and not Q.lire_seulement_duree("rappelle-moi dans 2 jours à 10h"), "minuteur ou rappel")
note(Q.analyser("rappelle-moi le 31 à 9h de payer", dt.datetime(2027, 2, 3, 8)).moment == dt.datetime(2027, 3, 31, 9), "« le 31 » en février : le 31 mars")
print(f"TOTAL {BONS} sur {BONS + RATES}")
sys.exit(1 if RATES else 0)
