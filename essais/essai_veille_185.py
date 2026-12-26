# -*- coding: utf-8 -*-
"""Essai de la veille d'un sujet (1.85) : voix, flux, nouveautes, profils, garde-fous. Aucun acces a Internet."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import os
import sys
import tempfile
import time

sys.path.insert(0, _RACINE)
import jarvis_routines as R
import jarvis_veille as V

rep = tempfile.mkdtemp()
V.FICHIER = os.path.join(rep, "veille.json")
R.FICHIER = os.path.join(rep, "routines.json")
profil = ["Tony"]
R._profil = lambda: profil[0]
V.maintenant = lambda: 1_800_000_000.0
bons = mauvais = 0


def verif(nom, cond, detail=""):
    global bons, mauvais
    if cond:
        bons += 1
    else:
        mauvais += 1
        print("ECHEC :", nom, detail)


FLUX = b"""<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>
<item><title>La PS5 Pro baisse de prix - Le Monde</title><pubDate>Thu, 15 Jan 2026 08:00:00 GMT</pubDate><source url="x">Le Monde</source></item>
<item><title>Nouveau jeu annonce &amp; date de sortie - Numerama</title><pubDate>Thu, 15 Jan 2026 07:00:00 GMT</pubDate><source url="x">Numerama</source></item>
<item><title>Titre sans source</title></item>
</channel></rss>"""
a = V.lire_flux(FLUX)
verif("flux : 3 articles", len(a) == 3, a)
verif("flux : titre sans le journal", a[0]["titre"] == "La PS5 Pro baisse de prix" and a[0]["source"] == "Le Monde", a[0])
verif("flux : & decode", a[1]["titre"] == "Nouveau jeu annonce & date de sortie", a[1])
verif("flux : date lue", a[0]["date"] and a[0]["date"] > a[1]["date"])
verif("flux : sans date ni source", a[2]["date"] is None and a[2]["source"] == "")
verif("flux : vide", V.lire_flux(b"<rss><channel></channel></rss>") == [])

NOW = V.maintenant()
base = [{"titre": "Titre un", "source": "Journal A", "date": NOW - 3600},
        {"titre": "Titre deux", "source": "Journal B", "date": NOW - 7200}]
lu = {"liste": list(base), "panne": False, "appels": []}


def faux(sujet):
    lu["appels"].append(sujet)
    if lu["panne"]:
        raise OSError("pas d'internet")
    return list(lu["liste"])


V.lecteur = faux

# ---- eteinte par defaut
verif("eteinte par defaut", not V.actif("Tony"))
r = V.commande("surveille les prix des PS5 pour moi")
# 2.23 : la demander à la voix l'allume (réglages à la voix), au lieu de renvoyer vers les réglages
verif("demandée : allumée et dite", r and "allume la veille" in r and V.actif("Tony") and len(V.sujets("Tony")) == 1, r)
time.sleep(0.5)
for _c in list(V.sujets("Tony")): V.retirer("Tony", _c)
V.regler_actif(False, "Tony"); lu["appels"] = 0 if isinstance(lu["appels"], int) else []
verif("un tour eteint : rien", V.un_tour("Tony", lambda: True, lambda: False) == [] and not lu["appels"])

V.regler_actif(True, "Tony")
verif("allumee", V.actif("Tony") and V.ACTIF_AFFICHE and not V.actif("Elise"))

# ---- ajouter a la voix
r = V.commande("surveille les prix des PS5 pour moi")
verif("ajout dit", r and "PS5" in r.upper() and "prochaine demande" in r, r)
time.sleep(0.5)                                   # le premier regard tourne en fil
s = V.sujets("Tony")
verif("sujet enregistre", len(s) == 1, s)
cle = next(iter(s))
verif("nom propre", s[cle]["nom"].lower() == "prix des ps5", s[cle]["nom"])
verif("premier regard fait", s[cle]["amorce"] is True and len(s[cle]["vus"]) == 2, s[cle])
verif("premier regard : rien a dire", V.a_dire("Tony") is None)
r = V.commande("surveille les prix des PS5 pour moi")
verif("deja surveille", r and "déjà" in r, r)
for phrase, attendu in [("fais une veille sur la fusée Starship", "starship"), ("tiens-moi au courant de GTA 6", "gta 6"),
                        ("fais une veille sur le Tour de France", "tour de france"), ("surveille la sortie de Hollow Knight", "sortie de hollow knight")]:
    r = V.commande(phrase)
    verif("ajout : " + phrase, r and "noté" in r, r)
time.sleep(0.8)
verif("5 sujets", len(V.sujets("Tony")) == 5, list(V.sujets("Tony")))
r = V.commande("surveille les elections municipales")
verif("6e refuse", r and "5 sujets" in r, r)

# ---- pas une veille d'actualites
for phrase in ("surveille ma batterie", "surveille le processeur", "surveille la temperature du PC", "mets le PC en veille",
               "surveille le four", "quelle heure est-il", "arrête la musique"):
    verif("ignore : " + phrase, V.commande(phrase) is None, V.commande(phrase))
verif("arrete de surveiller la batterie", V.commande("arrête de surveiller ma batterie") is None)

# ---- liste
r = V.commande("quels sujets surveilles-tu ?")
verif("liste", r and "prix des ps5" in r.lower() and "gta 6" in r.lower(), r)

# ---- du nouveau
lu["liste"] = [{"titre": "Nouveau un", "source": "Journal C", "date": NOW - 600}] + base
lu["appels"].clear()
t = V.un_tour("Tony", lambda: True, lambda: False)
verif("nouveau sur tous les sujets", len(t) == 5, t)
verif("5 appels", len(lu["appels"]) == 5)
d = V.a_dire("Tony")
verif("dit : titre et journal", d and "Nouveau un" in d and "Journal C" in d and d.startswith("Du nouveau sur"), d)
verif("dit une fois par sujet", sum(1 for _ in range(10) if V.a_dire("Tony")) == 4)
verif("plus rien", V.a_dire("Tony") is None)
t = V.un_tour("Tony", lambda: True, lambda: False)
verif("deja vu : rien", t == [])
lu["liste"] = [{"titre": f"Article {i}", "source": "Journal D", "date": NOW - 60} for i in range(4)] + lu["liste"]
V.un_tour("Tony", lambda: True, lambda: False)
d = V.a_dire("Tony")
verif("2 titres au plus + reste", d and d.count("Journal D") == 2 and "2 autres articles" in d, d)
while V.a_dire("Tony"):
    pass

# ---- vieux articles et panne
lu["liste"] = [{"titre": "Vieux", "source": "J", "date": NOW - 10 * 86400}]
V.un_tour("Tony", lambda: True, lambda: False)
verif("article trop vieux ignore", V.a_dire("Tony") is None)
lu["panne"] = True
verif("panne internet : pas d'erreur", V.un_tour("Tony", lambda: True, lambda: False) == [])
lu["panne"] = False

# ---- garde-fous
lu["liste"] = [{"titre": "Encore du neuf", "source": "J", "date": NOW}]
verif("heures calmes : rien", V.un_tour("Tony", lambda: True, lambda: True) == [])
verif("enfant : rien", V.un_tour("Tony", lambda: False, lambda: False) == [])
r = V.commande("surveille les voitures electriques", enfant=True)
verif("enfant refuse", r and "adulte" in r.lower(), r)
r = V.commande("surveille les voitures electriques", invite=True)
verif("invite refuse", r and "adulte" in r.lower(), r)
verif("pas ajoute", not any("voitures" in c for c in V.sujets("Tony")))

# ---- point a la demande
V.un_tour("Tony", lambda: True, lambda: False)
r = V.commande("y a-t-il du nouveau sur ma veille ?")
verif("point : dit le nouveau", r and "Encore du neuf" in r, r)
r = V.commande("y a-t-il du nouveau sur ma veille ?")
verif("point : rien de nouveau", r and "Rien de nouveau" in r, r)

# ---- retirer
r = V.commande("arrête la veille sur GTA 6")
verif("retrait", r and "arrêté" in r and not any("gta" in c for c in V.sujets("Tony")), r)
verif("autres sujets gardes", len(V.sujets("Tony")) == 4)
r = V.commande("arrête la veille sur les trains")
verif("retrait inconnu", r and "ne trouve pas" in r, r)
r = V.commande("arrête toute la veille")
verif("tout arreter", r and "toute la veille" in r and not V.sujets("Tony"), r)
r = V.commande("arrête la veille")
verif("rien a arreter", r and "ne surveille rien" in r, r)
verif("liste vide", "aucun sujet" in V.commande("quels sujets surveilles-tu ?"))

# ---- profils separes
V.ajouter("Tony", "Mon sujet")
profil[0] = "Elise"
verif("Elise : eteinte", not V.actif() and not V.sujets())
r = V.commande("surveille la meteo des plages")
verif("Elise : l'allume pour elle", r and "allume la veille" in r and V.actif(), r)
V.regler_actif(True)
V.commande("surveille la meteo des plages")
time.sleep(0.5)
verif("Elise : son sujet", len(V.sujets()) == 1)
profil[0] = "Tony"
verif("Tony : pas celui d'Elise", all("plages" not in c for c in V.sujets()))
V.retirer("Tony", R._n("Mon sujet"))
profil[0] = "Elise"
lu["liste"] = [{"titre": "Plage ouverte", "source": "J", "date": NOW}]
V.un_tour("Elise", lambda: True, lambda: False)
profil[0] = "Tony"
verif("le nouveau d'Elise n'est pas dit a Tony", V.a_dire("Tony") is None)
profil[0] = "Elise"
verif("...mais a Elise", V.a_dire("Elise") is not None)
profil[0] = "Tony"

# ---- reglages
import jarvis_reglages_ui as U
verif("ligne dans les Reglages", any(x[0] == "veille" for x in U.REGLAGES) and "veille" in U.AIDES)
V.regler_actif(False, "Tony")
U._appliquer("veille", True)
verif("reglage applique", V.actif("Tony") and U.choix_actuel("veille") is True)
U.regler("veille", False)
verif("reglage coupe", not V.actif("Tony") and "veille" not in U._lire())

print(f"{bons} OK, {mauvais} echec(s)")
sys.exit(1 if mauvais else 0)
