# -*- coding: utf-8 -*-
"""Essai de la recherche approfondie (1.85) : citations verifiees sur le PC, Claude puis Gemini. Sans Internet ni vrai assistant."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, _RACINE)
import jarvis_approfondie as A
import jarvis_dossier_rapports as RAP
import jarvis_taches as tf
import jarvis_local as _jl; _jl._claude_installe = lambda: True      # Claude simulé : sans IA branchée, la recherche approfondie est refusée (2.23)

bons = mauvais = 0


def verif(nom, cond, detail=""):
    global bons, mauvais
    if cond:
        bons += 1
    else:
        mauvais += 1
        print("ECHEC :", nom, detail)


PAGES = {
    "https://exemple.fr/a": "La batterie d'une voiture électrique perd environ deux pour cent de capacité par an en moyenne selon cette étude.",
    "https://exemple.fr/b": "<html><script>var x='secret citation cachee dans le script';</script><body><p>Le prix moyen d'une occasion électrique est de vingt mille euros en France cette année.</p></body></html>",
}


def lecteur(url):
    if url in PAGES:
        return A.texte_html(PAGES[url].encode("utf-8"))
    raise OSError("page absente")


A.lecteur_page = lecteur

# ---- adresses
verif("localhost refuse", not A.url_permise("http://localhost:8080/x"))
verif("127.0.0.1 refuse", not A.url_permise("http://127.0.0.1/x"))
verif("reseau prive refuse", not A.url_permise("http://10.0.0.10/x"))
verif("sans point refuse", not A.url_permise("http://monpc/x"))
verif("file refuse", not A.url_permise("file:///C:/secret.txt"))
verif("ftp refuse", not A.url_permise("ftp://exemple.fr/x"))
verif("ip publique ok", A.url_permise("http://8.8.8.8/"))

# ---- verification d'un point
ok = {"affirmation": "La batterie perd environ deux pour cent de capacité par an", "url": "https://exemple.fr/a",
      "citation": "perd environ deux pour cent de capacité par an en moyenne"}
verif("citation retrouvee", A.verifier_point(ok)[0] == "fait")
accents = dict(ok, citation="PERD ENVIRON DEUX POUR CENT DE CAPACITE PAR AN")
verif("accents et majuscules ignores", A.verifier_point(accents)[0] == "fait")
faux_c = dict(ok, citation="la batterie gagne dix pour cent de capacité chaque année sans rien faire")
verif("citation inventee", A.verifier_point(faux_c)[0] == "non vérifié")
verif("page absente = echec", A.verifier_point(dict(ok, url="https://exemple.fr/zzz"))[0] == "échec")
verif("citation courte", A.verifier_point(dict(ok, citation="deux pour cent"))[0] == "non vérifié")
hors = dict(ok, affirmation="Les bornes de recharge publiques coûtent cher aujourd'hui")
verif("citation sans rapport", A.verifier_point(hors)[0] == "non vérifié")
script = {"affirmation": "secret caché dans le script", "url": "https://exemple.fr/b", "citation": "secret citation cachee dans le script"}
verif("texte de script ignore", A.verifier_point(script)[0] == "non vérifié")
verif("champ manquant", A.verifier_point({"url": "https://exemple.fr/a"})[0] == "non vérifié")

# ---- analyse de la sortie
brut = "Voici :\n```json\n" + json.dumps({"resume": "R", "points": [ok]}) + "\n```"
verif("json dans du markdown", A.analyser_sortie(brut) and len(A.analyser_sortie(brut)["points"]) == 1)
verif("pas du json", A.analyser_sortie("bonjour") is None)
verif("sans points", A.analyser_sortie('{"resume":"x","points":[]}') is None)

# ---- rapport complet
bon2 = {"affirmation": "Le prix moyen d'une occasion électrique est de vingt mille euros", "url": "https://exemple.fr/b",
        "citation": "Le prix moyen d'une occasion électrique est de vingt mille euros en France"}
mel = {"resume": "Résumé non vérifié", "points": [ok, bon2, faux_c, dict(ok, url="https://exemple.fr/zzz")]}
res = A.construire("les voitures électriques", mel, "Claude")
verif("2 faits sur 4", res["faits"] == 2 and res["total"] == 4, str(res["faits"]))
verif("voix dit les verifies", "deux pour cent" in res["voix"] and "vingt mille euros" in res["voix"])
verif("voix ne dit pas l'invente", "dix pour cent" not in res["voix"] and "gagne" not in res["voix"])
verif("voix ne lit pas le resume", "Résumé non vérifié" not in res["voix"])
verif("rapport a les 3 etats", "POINTS VÉRIFIÉS" in res["rapport"] and "NON VÉRIFIÉS" in res["rapport"] and "ÉCHECS" in res["rapport"])
verif("sources des verifies seulement", res["sources"] == ["https://exemple.fr/a", "https://exemple.fr/b"])
verif("pas d'erreur", not res["erreur"])
rien = A.construire("x", {"resume": "", "points": [faux_c]}, "Claude")
verif("aucun verifie = erreur", rien["erreur"] and "aucun" in rien["voix"])

# ---- Claude puis Gemini
bonne = json.dumps({"resume": "R", "points": [ok]})
appels = []


def claude_ko(q):
    appels.append("claude")
    raise RuntimeError("limite d'utilisation atteinte")


def gemini_ok(q):
    appels.append("gemini")
    return bonne


r = A.faire("batteries", [("Claude", claude_ko), ("Gemini", gemini_ok)])
verif("Gemini prend la suite", appels == ["claude", "gemini"] and r["par"] == "Gemini" and r["faits"] == 1, str(appels))
r = A.faire("batteries", [("Claude", lambda q: bonne), ("Gemini", gemini_ok)])
verif("Claude d'abord, Gemini pas appele", r["par"] == "Claude" and appels.count("gemini") == 1)
r = A.faire("batteries", [("Claude", lambda q: "du texte libre"), ("Gemini", lambda q: "encore")])
verif("deux inutilisables = echec clair", r["erreur"] and r["rapport"] is None and "Claude" in r["voix"] and "Gemini" in r["voix"])
r = A.faire("batteries", [])
verif("aucun assistant", r["erreur"] and "aucun assistant" in r["voix"])

# ---- bout en bout par les taches de fond
rep = tempfile.mkdtemp()
tf.FICHIER = os.path.join(rep, "taches_fond.json")
RAP.DOSSIER_FORCE = os.path.join(rep, "Rapports de Jarvis")
dits = []
tf.configurer("claude.exe", "sonnet", "WebSearch,WebFetch", "auto", [], _RACINE, lambda texte, erreur: dits.append((texte, erreur)))
A_faire = A.faire
A.faire = lambda q, ex: A_faire(q, [("Claude", lambda _q: json.dumps(mel))])
rep_cmd = tf.commande(["jarvis fais une recherche approfondie sur les voitures électriques d'occasion"], False)
verif("lancee", rep_cmd and "arrière-plan" in rep_cmd, str(rep_cmd))
fin = time.time() + 8
while time.time() < fin and not dits:
    time.sleep(0.05)
verif("annonce faite", len(dits) == 1 and not dits[0][1], str(dits))
verif("annonce = verifies seulement", dits and "deux pour cent" in dits[0][0] and "dix pour cent" not in dits[0][0])
verif("rapport gardé", dits and "Rapports de Jarvis" in dits[0][0])
fichiers = os.listdir(RAP.DOSSIER_FORCE) if os.path.isdir(RAP.DOSSIER_FORCE) else []
verif("un fichier de rapport", len(fichiers) == 1, str(fichiers))
if fichiers:
    contenu = open(os.path.join(RAP.DOSSIER_FORCE, fichiers[0]), encoding="utf-8").read()
    verif("rapport complet (citations)", "Citation :" in contenu and "NON VÉRIFIÉS" in contenu and "ÉCHECS" in contenu)
enfant = tf.commande(["fais une recherche approfondie sur les batteries de voiture"], True)
verif("refuse en mode enfant", enfant and "enfant" in enfant, str(enfant))
A.faire = A_faire

print(f"{bons} OK, {mauvais} ECHEC")
sys.exit(1 if mauvais else 0)
