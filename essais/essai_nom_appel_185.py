# -*- coding: utf-8 -*-
"""Essai de l'autre nom d'appel (1.85) : choix du nom, apprentissage (10 prononciations), test de controle, remplacement par Jarvis."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import os
import sys
import tempfile
import time

sys.path.insert(0, _RACINE)
import jarvis_nom_appel as N

N.FICHIER = os.path.join(tempfile.mkdtemp(), "nom_appel.json")
bons = mauvais = 0


def verif(nom, cond, detail=""):
    global bons, mauvais
    if cond:
        bons += 1
    else:
        mauvais += 1
        print("ECHEC :", nom, detail)


# ---- rien par defaut
verif("pas de nom", N.nom() == "" and N.formes() == [] and N.motif() == "(?:jarvis)")
res = {"text": "jarvis quelle heure", "result": [{"word": "jarvis", "start": 0.0, "end": 0.4}, {"word": "quelle", "start": 0.5, "end": 0.8}]}
verif("sans nom, rien change", N.adapter("jarvis quelle heure", res) == ("jarvis quelle heure", res))
verif("commande sans rapport", N.commande("quelle heure est-il") is None)
verif("comment tu t'appelles non pris", N.commande("comment tu t'appelles") is None)

# ---- validation
for mauvais_nom, mot in (("oui", "courant"), ("jarvis", "courant"), ("ab", "entre"), ("Fri day", "seul mot"), ("R2D2", "chiffre"), ("bonjour", "courant")):
    n, raison = N.valide(mauvais_nom)
    verif("refuse " + mauvais_nom, n == "" and raison, raison)
verif("accepte Friday", N.valide("Friday")[0] == "friday")
verif("accepte accents", N.valide("Édith")[0] == "edith")

# ---- enfant et invite
verif("enfant refuse", "adulte" in (N.commande("appelle-toi friday", enfant=True) or ""))
verif("invite refuse", "adulte" in (N.commande("appelle-toi friday", invite=True) or ""))
verif("pas d'apprentissage apres refus", not N.apprentissage_en_cours())

# ---- apprentissage
r = N.commande("Jarvis appelle-toi Friday")
verif("demande 10 fois", r and "10" in r and "friday" in r.lower(), str(r))
verif("apprentissage en cours", N.apprentissage_en_cours())
verif("nom pas encore garde", N.nom() == "")
entendus = ["friday", "friday", "fraidé", "friday", "fri day", "fraidé", "le", "friday", "frayday", "friday", "friday"]
dits = []
for e in entendus:
    d = N.entendu(e)
    if d:
        dits.append(d)
verif("un mot courant est refuse", any("pas bien compris" in d for d in dits), str(dits))
verif("fin d'apprentissage annoncee", any("J'ai fini" in d and "test" in d for d in dits), str(dits))
verif("nom garde", N.nom() == "friday", N.nom())
f = N.formes()
verif("variantes gardees", "fraide" in f and "fri day" in f and "frayday" in f and "le" not in f, str(f))
verif("motif", "friday" in N.motif() and "fraide" in N.motif() and "fri day" not in N.motif(), N.motif())

# ---- test de controle
verif("test en cours", N.apprentissage_en_cours())
r = N.entendu("blabla")
verif("test rate", "pas reconnu" in (r or ""), str(r))
r = N.entendu("fraidé")
verif("test reussi (variante)", r and "Parfait" in r and not N.apprentissage_en_cours(), str(r))
N.commande("teste mon nom d'appel")
verif("re-test lance", N.apprentissage_en_cours())
N.entendu("a")
N.entendu("b")
r = N.entendu("c")
verif("test echoue 3 fois", r and "ne te reconnais pas" in r and not N.apprentissage_en_cours() and N.nom() == "friday", str(r))

# ---- remplacement par Jarvis
res = {"text": "friday quelle heure est-il", "result": [{"word": "friday", "start": 0.0, "end": 0.4}, {"word": "quelle", "start": 0.5, "end": 0.8},
                                                        {"word": "heure", "start": 0.8, "end": 1.0}]}
p, r2 = N.adapter("friday quelle heure est-il", res)
verif("friday -> jarvis", p == "jarvis quelle heure" and r2["result"][0]["word"] == "jarvis" and r2["text"] == p, p)
verif("original intact", res["text"].startswith("friday"))
p, _ = N.adapter("fraidé allume la lumière", {"text": "fraidé allume la lumière"})
verif("variante -> jarvis", p == "jarvis allume la lumière", p)
res2 = {"text": "fri day quelle heure", "result": [{"word": "fri", "start": 0.0, "end": 0.2}, {"word": "day", "start": 0.2, "end": 0.4},
                                                  {"word": "quelle", "start": 0.5, "end": 0.8}, {"word": "heure", "start": 0.8, "end": 1.0}]}
p, r3 = N.adapter(res2["text"], res2)
verif("deux mots -> jarvis", p == "jarvis quelle heure" and len(r3["result"]) == 3 and r3["result"][0]["word"] == "jarvis", str(p))
p, _ = N.adapter("jarvis quelle heure", {"text": "jarvis quelle heure"})
verif("jarvis toujours actif", p == "jarvis quelle heure")
p, _ = N.adapter("c'est vendredi aujourd'hui", {"text": "c'est vendredi aujourd'hui"})
verif("mot voisin non touche", p == "c'est vendredi aujourd'hui", p)

# ---- persistance
N._cache["mtime"] = None
verif("relu depuis le fichier", N.nom() == "friday" and "fraide" in N.formes())

# ---- annuler pendant l'apprentissage
N.commande("change ton nom en Zorro")
N.entendu("zorro")
r = N.entendu("annule")
verif("annule", "arrête" in (r or "") and not N.apprentissage_en_cours() and N.nom() == "friday", str(r))

# ---- delai d'inactivite
N.commande("appelle-toi Zorro")
N._etat["quand"] = time.time() - 301
verif("inactivite = abandon", not N.apprentissage_en_cours())

# ---- question et retrait
verif("quel autre nom", "friday" in (N.commande("quel est ton autre nom") or ""))
verif("retirer enfant", "adulte" in (N.commande("reviens à ton seul nom", enfant=True) or ""))
r = N.commande("reviens à ton seul nom")
verif("retire", r and "friday" in r and N.nom() == "" and N.formes() == [], str(r))
verif("plus rien a retirer", "pas d'autre nom" in (N.commande("reviens à ton seul nom") or ""))
verif("question sans nom", "Jarvis" in (N.commande("quel est ton autre nom") or ""))

print(f"{bons} OK, {mauvais} ECHEC")
sys.exit(1 if mauvais else 0)
