# -*- coding: utf-8 -*-
"""Vérifications de l'application tablette 1.11 côté PC : minuteurs de la tablette, recette pas à pas, corrections,
thèmes, et syntaxe du script de la page. Rien n'est écrit dans les vrais fichiers (dossier provisoire).
    python-env\\Scripts\\python.exe tests\\essai_tablette_111.py
"""
import os
import re
import subprocess
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding="utf-8")         # les corrections affichent « → » : la console de Windows ne sait pas l'écrire
JARVIS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, JARVIS)
import jarvis_corrections
import jarvis_tablette as t

rates = []


def verifier(nom, obtenu, attendu=True):
    bon = obtenu == attendu
    if not bon:
        rates.append(nom)
    print(("OK   " if bon else "RATÉ ") + nom + ("" if bon else f" : {obtenu!r} au lieu de {attendu!r}"))


t.DOSSIER = tempfile.mkdtemp(prefix="jarvis_essai_")
T = "tessai"

# 1. Minuteurs
verifier("phrase sans minuteur", t._minuteur("quelle heure est-il", T), None)
r = t._minuteur("mets un minuteur pâtes de 10 minutes", T)
verifier("minuteur nommé créé", bool(r and "pâtes" in r and "10 minutes" in r))
r = t._minuteur("minuteur 30 secondes", T)
verifier("minuteur simple créé", bool(r and "30 secondes" in r))
liste = t.minuteurs_de(T)
verifier("deux minuteurs affichés", len(liste), 2)
verifier("le plus proche d'abord", liste[0]["reste"] < liste[1]["reste"])
verifier("titre du minuteur nommé", liste[1]["titre"], "Pâtes")
verifier("reste proche de 600 s", 590 < liste[1]["reste"] <= 600)
verifier("autre tablette : rien", t.minuteurs_de("autre"), [])
r = t._minuteur("combien de temps il reste", T)
verifier("temps restant dit", bool(r and r.startswith("Il reste")))
r = t._minuteur("rappelle-moi dans 5 minutes de sortir le gâteau", T)
verifier("rappel dans 5 minutes", bool(r and "5 minutes" in r))
verifier("son message", [m for m in t._lire_minuteurs()[T] if m["message"].startswith("Rappel")][0]["message"], "Rappel : sortir le gâteau.")
r = t._minuteur("annule le minuteur pâtes", T)
verifier("annulation par le nom", bool(r and "Pâtes" in r))
verifier("il en reste deux", len(t.minuteurs_de(T)), 2)
ident = t.minuteurs_de(T)[0]["id"]
s = t.sonner(T, ident, muet=True)
verifier("sonnerie : le message", s.get("ok") and "terminé" in s.get("reponse", ""))
verifier("sonnerie : retiré", len(t.minuteurs_de(T)), 1)
verifier("sonnerie inconnue", t.sonner(T, "xxxx", muet=True), {"ok": False})
verifier("tout annuler", t._minuteur("annule tous les minuteurs", T), "J'annule tous les minuteurs.")
verifier("plus rien", t.minuteurs_de(T), [])

# 2. Recette pas à pas
verifier("« recette de rôti pas à pas » : guidée", t._recette_demandee("Explique-moi une recette de rôti pas à pas."))
verifier("« quelle heure » : pas une recette", t._recette_demandee("Quelle heure est-il ?"), False)
profil = {"id": "essai", "prenom": "", "enfant": False}
rep, act = t._router("Trouve-moi une recette de rôti", profil, "")
verifier("« trouve-moi une recette » : recherche", bool(act and "marmiton" in act["url"]))
verifier("« recette de rôti » : plus de recherche", t._router("Donne-moi la recette du rôti de porc", profil, "")[1], None)
texte, gardee = t._garder_recette("essai", "Il te faut un rôti et du sel. Étape 1 : préchauffe le four. Dis suivant quand tu es prêt.\n"
                                           "RECETTE: Rôti || Préchauffe le four à 180. || Sale le rôti. || Enfourne 45 minutes.")
verifier("recette gardée", gardee)
verifier("ligne RECETTE retirée", "RECETTE" not in texte and "||" not in texte)
verifier("phrase longue : pas une étape", t._etape_recette("quelle est la capitale de la France et celle de l'Italie", "essai"), None)
verifier("« suivant »", t._etape_recette("Suivant.", "essai"), ("Étape 2 sur 3 : Sale le rôti.", True))
verifier("« répète »", t._etape_recette("répète", "essai"), ("Étape 2 sur 3 : Sale le rôti.", True))
verifier("« précédent »", t._etape_recette("étape précédente", "essai")[0], "Étape 1 sur 3 : Préchauffe le four à 180.")
verifier("« étape 3 » : la dernière, plus d'écoute", t._etape_recette("étape 3", "essai"),
         ("Étape 3 sur 3, la dernière : Enfourne 45 minutes. Bon appétit !", False))
verifier("« arrête la recette »", t._etape_recette("arrête la recette", "essai")[1], False)
verifier("recette oubliée", t._etape_recette("suivant", "essai"), None)

# 3. Corrections, thèmes, seuil
verifier("« jeta 6 » devient GTA 6", "GTA 6" in jarvis_corrections.corriger("Fais une recherche de glitch jeta 6."))
verifier("« j'ai jeté 6 cartes » inchangé", jarvis_corrections.corriger("j'ai jeté 6 cartes"), "j'ai jeté 6 cartes")
verifier("huit thèmes", len(t.PALETTES), 8)
verifier("seuil du mot à 0,65", t.SEUIL_MOT, 0.65)

# 4. La page
script = re.search(r"<script>(.*?)</script>", t.PAGE, re.S).group(1)
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
    f.write(script)
essai = subprocess.run(["node", "--check", f.name], capture_output=True, text=True)
os.remove(f.name)
verifier("script de la page", essai.returncode, 0)
if essai.returncode:
    print(essai.stderr[:800])
for nom in ("recevoirMinuteurs", "appli.batterie", "appli.parole", "d.suite", 'id="pile"', 'id="minuteurs"', "<h2>Thème</h2>"):
    verifier("page : " + nom, nom in t.PAGE)
verifier("page : plus de « Mes couleurs »", "Mes couleurs" in t.PAGE, False)

print("\nTout est bon." if not rates else f"\n{len(rates)} vérification(s) ratée(s) : " + ", ".join(rates))
sys.exit(1 if rates else 0)
