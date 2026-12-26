# -*- coding: utf-8 -*-
"""2.23, lot 13 : petits calculs, jeux, météo des fêtes, imprimantes, encyclopédie (n° 169, 206, 208, 238, 242, 243, 244, 247, 261, 302, 303, 318, 336, 351, 352, 355).
Aucune connexion : les réponses de Wikipédia et de Wikidata sont inventées. « reseau » en argument : vrais articles, lecture seule."""
import contextlib, datetime as dt, io, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_reponses as R, jarvis_eventail as E, jarvis_savoir as S, jarvis_encyclopedie as Y, jarvis_recherche as RE, jarvis_wikipedia as W
ok = []
def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK   " if cond else "NON  ", nom, "" if cond else f"| {str(detail)[:260]}")
def dire(t):
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([t], annoncer=lambda *a, **k: None))
for q, a in (("le périmètre d'un carré de 6", "24"), ("la diagonale d'un carré de 6", "8,49"), ("quelle est l'aire d'un cercle de rayon 3", "28,27"), ("le périmètre d'un cercle de diamètre 10", "31,42"), ("l'aire d'un rectangle de 4 sur 5", "20"), ("le volume d'un cube de 3", "27"),
             ("combien font (2 + 3) × 4", "20"), ("combien font (8 - 2) / (1 + 2)", "2"), ("combien font (2+3)(4)", "20"), ("20 pour cent de réduction sur 50 euros", "40 euros"), ("prix de 3 baguettes à 1,20 euro", "3 euros 60"), ("combien font 20 euros divisé par 4 personnes", "5 euros"),
             ("si je paie 12 euros avec un billet de 20 combien on me rend", "8 euros"), ("combien de grammes dans un kilo et demi", "1500 grammes"), ("la moitié de 25", "12,5"), ("racine carrée de 144", "12"), ("15 pour cent de 80", "12")):
    r = dire(q); v(a in r, f"« {q} » : {a}", r)
r = [dire(q) for q in ("combien font 25 fois 4", "et si tu divises le résultat par deux", "multiplie par 3", "divise par 0")]; v("100" in r[0] and "50" in r[1] and "150" in r[2] and "zéro" in r[3], "suite d'un calcul", r)
r = [dire(q) for q in ("quelle heure est-il", "divise par 2")]; v("Ça fait" not in r[1], "« divise par 2 » sans calcul avant : rien d'inventé", r)
r = dire("combien de jours entre le 1er janvier et le 1er mars 2027"); v("59 jours" in r, "année dite une seule fois", r)
r = dire("combien de jours entre le 24 décembre et le 3 janvier 2027"); v("10 jours" in r, "à cheval sur deux années", r)
for q in ("en quelle année on est", "quelle année sommes-nous", "quel mois est-on", "c'est quelle année", "quelle année on est aujourd'hui"): r = S._mois_annee(S._phrase(q), dt.date(2026, 12, 25)); v(r and "2026" in r, f"« {q} »", r)
for q in ("en quelle année est né Napoléon", "quel mois a commencé la guerre", "en quelle année a été construite la tour Eiffel"): r = S._mois_annee(S._phrase(q), dt.date(2026, 12, 25)); v(r is None, f"« {q} » : pas l'année en cours", r)
r = dire("en quelle saison pousse la fraise"); v("Nous sommes" not in r, "« en quelle saison pousse la fraise »", r)
r = dire("le pluriel de œil"); v("yeux" in r, "le pluriel de œil", r); r = dire("le pluriel de œuf"); v("ufs" in r and "des ufs" not in r, "le pluriel de œuf", r)
N = dt.datetime(2026, 12, 25, 20, 30)
v(R.heure_plus_tard(R.plat("dans 45 minutes il sera quelle heure"), N) == "Dans 45 minutes, il sera 21 heures 15." and R.heure_plus_tard(R.plat("il est quelle heure dans 3 heures"), N) == "Dans 3 heures, il sera 23 heures 30." and R.heure_plus_tard("il est quelle heure", N) is None, "l'heure plus tard", R.heure_plus_tard(R.plat("dans 45 minutes il sera quelle heure"), N))
r = dire("combien de temps pour cuire des pâtes"); v("8 à 12" in r, "cuisson des pâtes", r); v(R.cuisson("combien de temps il reste pour le four") is None and R.cuisson("combien de temps pour les pates") is None, "« combien de temps pour les pâtes » : le minuteur garde sa place")
A = dt.date(2026, 12, 20); m = lambda q, a=A: R.meteo(q, R.plat(q), a)
for q, x in (("quel temps fera-t-il dans trois mois à Lyon", "trop tôt"), ("quel temps l'été prochain", "trop tôt"), ("quel temps le 14 juillet", "trop tôt"), ("la météo pour Pâques", "trop tôt"), ("météo le 31 février", "n'existe pas"), ("va-t-il neiger à Noël", "va-t-il neiger vendredi"), ("quel temps à Lyon à Noël", "vendredi à lyon"), ("quel temps le 21 décembre", "demain")):
    v(m(q) and x in m(q)[1], f"« {q} »", m(q))
for q in ("quel temps fait-il", "météo jeudi prochain", "quel temps à Lyon", "la température du processeur", "météo dans 3 jours", "mets la chanson petit papa Noël", "c'est quand Noël"): v(m(q) is None, f"« {q} » : inchangé", m(q))
# jeux
P = "essai"
r = R.jeu("on joue a devine le nombre", P, tirer=lambda a, b: 42); s = [R.jeu(x, P) for x in ("50", "c'est 30", "42")]; v("entre 1 et 100" in r and s[0] == "C'est moins." and s[1] == "C'est plus." and "Bravo" in s[2] and "3 essais" in s[2], "devine le nombre", (r, s))
r = R.jeu("on joue au pendu", P, choisir=lambda l: "maison"); s = [R.jeu(x, P) for x in ("a", "la lettre z", "i", "s", "o", "n")]; v("6 lettres" in r and s[0].startswith("Oui") and "6 erreurs" in s[1] and "Bravo" in s[-1], "pendu", (r, s))
r = R.jeu("pierre feuille ciseaux", P); s = R.jeu("pierre", P, choisir=lambda l: "ciseaux"); v("choisi" in r and "gagné, bravo" in s, "pierre feuille ciseaux", (r, s))
r = [R.jeu("on joue au pendu", P), R.jeu("stop", P), R.jeu("e", P)]; v("Le mot était" in r[1] and r[2] is None, "arrêter le jeu", r)
for q in ("on joue au pendu", "tu veux jouer aux échecs ?", "joue avec moi", "jouons au morpion"): r = dire(q); v("YouTube" not in r and "cherche" not in r, f"« {q} » : jamais YouTube", r)
R._jeu["nom"] = None
for q in ("joue du Mozart", "joue-moi une chanson", "joue de la musique", "joue Bohemian Rhapsody", "joue du piano", "joue un morceau au piano", "joue à fond", "joue la suivante", "joue Daft Punk", "joue de la musique au salon", "42", "pierre", "a"): v(R.jeu(R.plat(q), P) is None, f"« {q} » : inchangé", R.jeu(R.plat(q), P))
# imprimantes
L = lambda: [("Epson fictive", True), ("Microsoft Print to PDF", False), ("Fax", False)]
i = lambda q: R.imprimantes(R.plat(q), L)
v("Epson fictive" in str(i("quelles imprimantes sont installées")) and "PDF" not in str(i("quelles imprimantes sont installées")) and "Epson" in str(i("quelle est mon imprimante par défaut")) and "Windows" in str(i("où en est l'impression")), "imprimantes", [i(q) for q in ("quelles imprimantes sont installées", "quelle est mon imprimante par défaut", "où en est l'impression")])
v(i("imprime ce document") is None and i("ouvre les imprimantes") is None and R.imprimantes("quelles imprimantes sont installees", lambda: None).startswith("Windows ne me donne pas"), "« imprime ce document » : inchangé")
v(R.trafic("y a-t-il des bouchons")[0] == "carte" and R.trafic("comment va la circulation du sang") is None, "circulation")
# encyclopédie, sans connexion
def faux(base, **p):
    if base == Y.WIKIDATA:
        if p.get("sites"): return {"entities": {"Q1": {"claims": {"P61": [{"rank": "normal", "mainsnak": {"datavalue": {"value": {"id": "Q9"}}}}]}}}}
        return {"entities": {"Q9": {"labels": {"fr": {"value": "Alexandre Fictif"}}}}}
    if p.get("titles") and "exintro" not in p: return {"query": {"pages": {"1": {"title": p["titles"], "extract": "Zorbe est un animal inventé.\nLe zorbe adulte mesure entre 5 et 7 mètres de long au garrot.\nIl pèse en moyenne 4 tonnes à la naissance du printemps."}}}}
    if p.get("titles"): return {"query": {"pages": {"1": {"title": "Zorbe", "extract": "Le zorbe est un animal inventé pour cet essai, avec un long nez."}, "2": {"title": "Zorbes", "missing": ""}}}} if "Zorbe" in p["titles"].split("|") else {"query": {"pages": {"-1": {"title": "X", "missing": ""}}}}
    return {"query": {"pages": {"5": {"title": "Zorbe de mer", "index": 1, "extract": "Autre animal inventé pour cet essai, sans aucun rapport avec le premier."}}}}
vrai = Y._lire
try:
    Y._lire = faux
    v(Y.page("les zorbes")["title"] == "Zorbe", "titre exact d'abord"); v(Y.page("la gravité") is None, "un autre sujet n'est jamais lu", Y.page("la gravité"))
    v("5 et 7 mètres" in str(RE.repondre("combien mesure un zorbe")) and "4 tonnes" in str(RE.repondre("combien pèse un zorbe")), "le chiffre demandé", (RE.repondre("combien mesure un zorbe"), RE.repondre("combien pèse un zorbe")))
    r = RE.repondre("qui a inventé le zorbe"); v("inventé par Alexandre Fictif" in str(r), "l'inventeur", r)
finally: Y._lire = vrai
if "reseau" in sys.argv:
    import socket, time
    for q, a in (("c'est quoi la gravité", "ravi"), ("c'est quoi les aurores boréales", "auror"), ("c'est quoi les abeilles", "insect"), ("c'est quoi les vaccins", ""), ("c'est quoi les dinosaures", ""), ("qui a inventé le téléphone", "Bell"), ("qui a peint la Joconde", "Léonard"), ("combien mesure un éléphant", "m"), ("combien pèse un lion", "kg"), ("combien mesure la tour Eiffel", "m"), ("quelle est la capitale de l'Australie", "Canberra"), ("qui est Marie Curie", "Curie")):
        t0 = time.time(); r = RE.repondre(q) or W.repondre(q); print("RESEAU", q, "=>", str(r)[:200], f"({time.time() - t0:.1f} s)"); time.sleep(.5)
print("TOTAL", sum(ok), "sur", len(ok)); sys.exit(0 if all(ok) else 1)
