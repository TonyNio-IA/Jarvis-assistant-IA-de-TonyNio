# -*- coding: utf-8 -*-
"""1.78 : thèmes par défaut + « Mes thèmes » (jarvis_extras), sur un faux fichier apparence.json."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import json, os, sys, tempfile, types
sys.path.insert(0, _RACINE)
import jarvis_extras as X
n = e = 0
def ok(c, nom):
    global n, e
    n += 1
    if not c: e += 1
    print("OK   " if c else "ERREUR", nom)
dossier = tempfile.mkdtemp(prefix="essai_themes_")
X.FICHIER_APPARENCE = os.path.join(dossier, "apparence.json")
faux = types.ModuleType("jarvis_reacteur"); faux.COULEURS_VEILLE = X.PALETTES["vice city"]
sys.modules["jarvis_reacteur"] = faux
def lire():
    return json.load(open(X.FICHIER_APPARENCE, encoding="utf-8"))

ok(X.THEMES_DEFAUT == ("vice city", "galaxie", "forêt"), "trois thèmes par défaut")
ok(all(t in X.PALETTES for t in X.THEMES_DEFAUT), "ils existent tous")
ok(X.themes_visibles() == ["vice city", "galaxie", "forêt"], "sans fichier : seulement les trois")
ok(X.theme_actuel() == "vice city", "thème actuel par défaut")
# enregistrer
r = X.enregistrer_theme("Coucher de soleil", ["#ff5e3a", "#ffb347", "#9d4dff"]); ok(r == (True, "coucher de soleil"), "enregistre : " + str(r))
ok(X.themes_perso() == {"coucher de soleil": ("#ff5e3a", "#ffb347", "#9d4dff")}, "relu")
ok(X.palette("Coucher de soleil") == ("#ff5e3a", "#ffb347", "#9d4dff"), "palette() du thème perso (casse libre)")
ok(X.palette("galaxie") == X.PALETTES["galaxie"] and X.palette("inconnu") is None, "palette() des thèmes de Jarvis, et inconnu")
ok(X.themes_visibles() == ["vice city", "galaxie", "forêt", "coucher de soleil"], "visibles : trois + perso")
for nom, cols, mot in (("", ["#111111", "#222222"], "nom"), ("x" * 25, ["#111111", "#222222"], "nom"), ("a/b", ["#111111", "#222222"], "nom"),
                       ("Galaxie", ["#111111", "#222222"], "déjà"), ("bleu", ["#111111", "#222222"], "déjà"),
                       ("ok", ["#111111"], "entre 2"), ("ok", ["#111111"] * 6, "entre 2"), ("ok", ["rouge", "#222222"], "entre 2"), ("ok", None, "entre 2")):
    r = X.enregistrer_theme(nom, cols); ok(r[0] is False and mot in r[1], f"refusé ({nom[:6]!r}, {len(cols or [])} couleurs) : {r[1][:40]}")
r = X.enregistrer_theme("coucher de soleil", ["#000000", "#ffffff"]); ok(r[0] and X.themes_perso()["coucher de soleil"] == ("#000000", "#ffffff"), "même nom : remplacé")
for i in range(11):
    X.enregistrer_theme(f"theme {i}", ["#101010", "#202020"])
ok(len(X.themes_perso()) == 12, "12 thèmes au plus")
r = X.enregistrer_theme("treizième", ["#101010", "#202020"]); ok(r[0] is False and "12" in r[1], "le 13e est refusé")
r = X.enregistrer_theme("theme 3", ["#303030", "#404040"]); ok(r[0], "mais on peut modifier un existant")
# choisir : les thèmes perso ne sont pas perdus
ok(X.choisir_couleur("coucher de soleil") == "coucher de soleil", "choisir un thème perso")
ok(lire()["couleur"] == "coucher de soleil" and len(lire()["themes"]) == 12, "apparence.json : thème choisi ET thèmes gardés")
ok(tuple(faux.COULEURS_VEILLE) == ("#000000", "#ffffff"), "le réacteur prend les couleurs perso")
ok(X.choisir_couleur("aurore") == "aurore" and len(lire()["themes"]) == 12, "ancien thème par la voix : OK, thèmes gardés")
ok("aurore" in X.themes_visibles(), "un ancien thème actuel reste visible")
ok(X.choisir_couleur("vice city") == "vice city" and "aurore" not in X.themes_visibles(), "retour à un thème par défaut")
ok(X.choisir_couleur("bleue") == "bleu" and X.choisir_couleur("foret") == "forêt", "anciens mots (bleue, foret) toujours compris")
ok(X.choisir_couleur("bonjour") is None, "phrase sans thème : rien")
# voix
ok(X.commande_couleur("mets mon thème coucher de soleil") == "C'est fait : mon réacteur passe en coucher de soleil.", "voix : thème perso")
ok(X.commande_couleur("mets les couleurs coucher de soleil") is not None, "voix : « les couleurs … »")
ok(X.commande_couleur("mets les couleurs aurore").startswith("C'est fait"), "voix : ancien thème intact")
ok(X.commande_couleur("mets la musique coucher de soleil") is None, "voix : sans mot thème/couleurs/réacteur : ignoré")
ok("coucher de soleil" in X.commande_couleur("je veux changer tes couleurs : quelles couleurs sont possibles pour ton réacteur"), "voix : la liste cite mes thèmes")
# supprimer
X.choisir_couleur("coucher de soleil")
ok(X.supprimer_theme("Coucher de soleil") is True and "coucher de soleil" not in X.themes_perso(), "supprimé")
ok(lire()["couleur"] == "vice city" and tuple(faux.COULEURS_VEILLE) == X.PALETTES["vice city"], "s'il était choisi : retour à Vice City")
ok(X.supprimer_theme("n'existe pas") is False and X.supprimer_theme("galaxie") is False, "supprimer l'inexistant ou un thème de Jarvis : refusé")
# fichiers abîmés
open(X.FICHIER_APPARENCE, "w").write("{pas du json")
ok(X.themes_perso() == {} and X.theme_actuel() == "vice city" and X.themes_visibles() == list(X.THEMES_DEFAUT), "fichier illisible : rien ne plante")
json.dump({"couleur": "vice city", "themes": {"ok": ["#aabbcc", "#ddeeff"], "mauvais": ["rouge", "#112233"], "seul": ["#112233"], "bleu": ["#112233", "#445566"], 5: "x"}},
          open(X.FICHIER_APPARENCE, "w"))
ok(list(X.themes_perso()) == ["ok"], "thèmes abîmés ou au nom réservé ignorés, le bon gardé")
json.dump([1, 2], open(X.FICHIER_APPARENCE, "w")); ok(X.themes_perso() == {}, "contenu inattendu : ignoré")
print(f"erreurs : {e}\n{n - e} / {n} essais réussis.")
sys.exit(1 if e else 0)