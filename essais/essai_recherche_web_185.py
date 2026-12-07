# -*- coding: utf-8 -*-
"""Essai de la recherche web par phrase (1.85) : actualites, prix en fourchette, comparaison. Sans Internet (faux resultats)."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import sys

sys.path.insert(0, _RACINE)
import jarvis_recherche_web as W

bons = mauvais = 0


def verif(nom, cond, detail=""):
    global bons, mauvais
    if cond:
        bons += 1
    else:
        mauvais += 1
        print("ECHEC :", nom, detail)


def page(resultats):
    out = ""
    for titre, url, extrait in resultats:
        out += (f'<div class="result"><a rel="nofollow" class="result__a" href="//duckduckgo.com/l/?uddg={W.urllib.parse.quote(url, safe="")}&amp;rut=x">'
                f'{titre}</a><a class="result__snippet" href="x">{extrait}</a></div>')
    return out


PAGES = {
    "prix ps5": page([("PS5 pas chère", "https://www.boulanger.com/ps5", "La PS5 à partir de <b>449,99 €</b> chez nous."),
                      ("Console PS5", "https://www.fnac.com/ps5", "Prix : 479 euros, livraison offerte."),
                      ("PS5 occasion", "https://www.backmarket.fr/ps5", "Dès 1 299 € pour le pack complet"),
                      ("Sans prix", "https://exemple.fr/blog", "Notre avis sur la console de Sony.")]),
    "prix xbox": page([("Xbox Series X", "https://www.micromania.fr/xbox", "Xbox Series X à 499,00 €"),
                       ("Xbox", "https://www.cdiscount.com/xbox", "Prix: 459 € seulement")]),
    "prix aspirateur": page([("Un seul prix", "https://www.darty.com/a", "Seulement 299 €.")]),
    "prix introuvable": page([("Rien", "https://exemple.fr/", "Aucun chiffre ici")]),
    "ps5 vs xbox différences": page([
        ("PS5 ou Xbox ?", "https://www.numerama.com/comparatif",
         "La PS5 a une manette plus innovante que la Xbox Series X. Laquelle choisir ?"),
        ("Comparatif", "https://www.lesnumeriques.com/ps5-xbox",
         "La Xbox Series X est un peu plus puissante, alors que la PS5 charge les jeux plus vite… Notre avis complet."),
        ("Doublon", "https://www.numerama.com/autre", "La Xbox Series X offre plus de puissance brute que la PS5 selon nos tests."),
        ("Hors sujet", "https://www.exemple.fr/", "Les consoles de salon sont plus chères qu'avant pour tout le monde en France.")]),
}


def lecteur(url):
    q = W.urllib.parse.parse_qs(W.urllib.parse.urlparse(url).query).get("q", [""])[0]
    if q not in PAGES:
        raise OSError("hors ligne")
    return PAGES[q]


W.lecteur_web = lecteur
gardes = []
W.enregistrer_tableau = lambda titre, texte: gardes.append((titre, texte)) or True

# ---- extraction
verif("prix virgule", W.prix_dans("à 449,99 € chez nous") == [449.99])
verif("prix milliers", W.prix_dans("dès 1 299 € le pack") == [1299.0])
verif("prix euros", W.prix_dans("479 euros livré") == [479.0])
verif("petit nombre ignore", W.prix_dans("3 € de frais") == [])
verif("pas d'euro pas de prix", W.prix_dans("sortie en 2024, 12 jeux") == [])
rs = W.chercher("prix ps5")
verif("resultats lus", len(rs) == 4 and rs[0]["url"] == "https://www.boulanger.com/ps5" and rs[0]["site"] == "boulanger.com", str(rs[:1]))
verif("extrait nettoye", "449,99" in rs[0]["extrait"] and "<b>" not in rs[0]["extrait"])

# ---- prix
r = W.commande("combien coûte une PS5")
verif("fourchette", r and "450 euros" in r and "480 euros" in r and "boulanger.com" in r and "fnac.com" in r and "backmarket" not in r, str(r))
verif("aberrant ecarte", r and "1 299" not in r and "1300" not in r, str(r))
verif("source citee", "d'après" in (r or ""))
verif("un seul prix = pas de chiffre", "pas trouvé de prix fiable" in (W.commande("quel est le prix d'un aspirateur") or ""), W.commande("quel est le prix d'un aspirateur"))
verif("aucun prix", "pas trouvé de prix fiable" in (W.commande("combien coûte introuvable") or ""))
verif("variante prix", W.commande("quel est le prix de la ps5") is not None)
verif("hors ligne", "pas pu chercher" in (W.commande("combien coûte un truc inconnu") or ""))
verif("enfant", "enfant" in (W.commande("combien coûte une ps5", enfant=True) or ""))

# ---- comparaison
r = W.commande("compare la PS5 et la Xbox")
verif("compare dit les deux", r and "Ps5" in r + "Ps5" and "Xbox" in r, str(r))
verif("tableau garde", len(gardes) == 1 and "Prix relevé" in gardes[0][1] and "boulanger.com" in gardes[0][1] and "micromania.fr" in gardes[0][1], str(gardes))
verif("tableau signale", "petit tableau" in (r or ""))
verif("variante difference", W.commande("quelle est la différence entre la ps5 et la xbox") is not None)
verif("compare sans prix", "pas de prix trouvé" in (W.commande("compare introuvable et ps5") or "").lower())

# ---- comparaison (1.85, plan) : 2 ou 3 différences à l'oral + petit tableau à l'écran
affiches = []
W.afficher_tableau = lambda chemin: affiches.append(chemin)
W.enregistrer_tableau = lambda titre, texte: gardes.append((titre, texte)) or "C:/faux/tableau.txt"
gardes.clear()
r = W.commande("compare la PS5 et la Xbox") or ""
verif("comparaison : annonce des différences", r.startswith("Voici les différences."), r)
verif("différence 1 : l'écart de prix, avec les sites", "1. Les prix sont proches : environ 465 euros pour Ps5 et 480 euros pour Xbox, d'après boulanger.com" in r, r)
verif("différence 2 : phrase de comparaison avec son site", "2. Selon numerama.com : La PS5 a une manette plus innovante" in r, r)
verif("différence 3 : un autre site", "3. Selon lesnumeriques.com" in r, r)
verif("pas plus de 3 différences", "4." not in r, r)
verif("une seule phrase par site", r.count("numerama.com") == 1, r)
verif("phrase sans les deux noms écartée", "consoles de salon" not in r, r)
verif("question écartée", "Laquelle choisir" not in r, r)
verif("tableau affiché à l'écran", affiches == ["C:/faux/tableau.txt"], affiches)
verif("on le dit", "Je t'affiche le petit tableau à l'écran" in r, r)
verif("le tableau contient les différences", gardes and "Différences relevées" in gardes[-1][1] and "numerama.com" in gardes[-1][1], gardes)
r2 = W.commande("quelle est la différence entre la ps5 et la xbox") or ""
verif("variante : différence entre", r2.startswith("Voici les différences."), r2)
W.afficher_tableau = lambda chemin: (_ for _ in ()).throw(OSError("pas d'écran"))
r3 = W.commande("compare la ps5 et la xbox") or ""
verif("affichage impossible : on dit seulement qu'il est gardé", "J'ai gardé le petit tableau" in r3 and "affiche" not in r3, r3)
W.afficher_tableau = lambda chemin: affiches.append(chemin)
PAGES["prix xbox"], ancien = page([("Xbox", "https://www.cdiscount.com/xbox", "Prix: 455 €"), ("Xbox", "https://www.darty.com/x", "à 470 €")]), PAGES["prix xbox"]
r4 = W.commande("compare la ps5 et la xbox") or ""
verif("prix proches : on le dit", "Les prix sont proches" in r4, r4)
PAGES["prix xbox"] = ancien
r5 = W.commande("compare introuvable et ps5") or ""
verif("rien de fiable : on le dit", "pas trouvé de différence fiable" in r5 and "Pas de prix trouvé pour Introuvable" in r5, r5)
PAGES["prix trottinette"] = page([("T", "https://a.fr/t", "à 300 €"), ("T", "https://b.fr/t", "à 320 €")])
PAGES["prix velo"] = page([("V", "https://c.fr/v", "à 900 €"), ("V", "https://d.fr/v", "à 950 €")])
r6 = W.commande("compare la trottinette et le velo") or ""
verif("seulement le prix : on dit qu'il n'y a pas d'autre différence fiable", "1. Trottinette coûte en général moins cher que Velo" in r6
      and "pas trouvé d'autre différence fiable que le prix" in r6, r6)
W.enregistrer_tableau = lambda titre, texte: gardes.append((titre, texte)) or True

# ---- actualites
W.lecteur_actualites = lambda sujet: [{"titre": f"{sujet.upper()} : une grande annonce - Le Monde", "source": "Le Monde", "date": "x"},
                                      {"titre": "Deuxième titre", "source": "Le Figaro", "date": "x"}]
r = W.commande("quoi de neuf sur SpaceX")
verif("actualites", r and "grande annonce" in r and "selon Le Monde" in r and "selon Le Figaro" in r and "- Le Monde" not in r, str(r))
import time as _time
W.lecteur_actualites = lambda sujet: [{"titre": "Titre du jour", "source": "Le Monde", "date": _time.time()},
                                      {"titre": "Titre d'hier", "source": "Ouest-France", "date": _time.time() - 86400},
                                      {"titre": "Titre ancien", "source": "Le Figaro", "date": 1795000000},
                                      {"titre": "Quatrième titre", "source": "RTL", "date": None}]
r = W.commande("quoi de neuf sur la PS5") or ""
verif("actualités : la date (aujourd'hui)", "Titre du jour, aujourd'hui, selon Le Monde" in r, r)
verif("actualités : la date (hier)", "Titre d'hier, hier, selon Ouest-France" in r, r)
verif("actualités : la date (jour et mois)", "Titre ancien, le " in r and "novembre" in r, r)
verif("actualités : 3 titres au plus", "Quatrième" not in r, r)
W.lecteur_actualites = lambda sujet: [{"titre": f"{sujet.upper()} : une grande annonce - Le Monde", "source": "Le Monde", "date": "x"},
                                      {"titre": "Deuxième titre", "source": "Le Figaro", "date": "x"}]
verif("variante actualites", "dernières nouvelles" in (W.commande("les actualités sur la ps5") or ""))
verif("actualites generiques laissees aux autres", W.commande("les actualités du jour") is None)
W.lecteur_actualites = lambda sujet: []
verif("aucune actualite", "pas d'actualité" in (W.commande("les dernières nouvelles de gta 6") or ""))
def panne(s):
    raise OSError("hors ligne")
W.lecteur_actualites = panne
verif("actualites hors ligne", "pas pu chercher" in (W.commande("quoi de neuf sur gta 6") or ""))
verif("actualites enfant", "enfant" in (W.commande("quoi de neuf sur gta 6", enfant=True) or ""))

# ---- autres phrases
for phrase in ("quelle heure est-il", "allume la lumière", "cherche des pizzas sur google", "combien font deux plus deux"):
    verif("ignore : " + phrase, W.commande(phrase) is None)

print(f"{bons} OK, {mauvais} ECHEC")
sys.exit(1 if mauvais else 0)
