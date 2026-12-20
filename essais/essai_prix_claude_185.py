# -*- coding: utf-8 -*-
"""1.85 : prix et comparaisons par Claude quand la recherche directe ne trouve rien de fiable (DuckDuckGo bloque).
Claude, Internet et le dossier des rapports sont remplacés par des faux : aucun quota, rien sur le PC."""
import os, sys, tempfile, time, json
sys.stdout.reconfigure(encoding="utf-8")
D = tempfile.mkdtemp(prefix="prix_claude_")
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(D, "journal.jsonl")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_recherche_web as W
BONS, RATES = [], []


def verif(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)[:300]) if not cond else "")


W.lecteur_web = lambda url: "<html>Si ce n'est pas une erreur, vous êtes un robot (anomaly)</html>"   # DuckDuckGo bloque
annonces, questions, gardes, affiches = [], [], [], []
W.annonceur = lambda texte, erreur: annonces.append((texte, erreur))
W.enregistrer_tableau = lambda titre, texte: gardes.append((titre, texte)) or "C:/faux/tableau.txt"
W.afficher_tableau = lambda chemin: affiches.append(chemin)
REPONSE = {"value": ""}


def faux_claude(question, consigne):
    questions.append((question, consigne))
    time.sleep(0.2)
    if REPONSE["value"] == "panne":
        raise RuntimeError("limite d'utilisation atteinte")
    return REPONSE["value"]


def attendre(n):
    fin = time.time() + 10
    while len(annonces) < n and time.time() < fin:
        time.sleep(0.05)


# 1) sans Claude : comme avant, on dit qu'on ne trouve pas
W.chercheur_claude = None
import jarvis_taches
jarvis_taches._reglages.clear()
r = W.commande("combien coûte une PS5")
verif("sans Claude : pas de prix au hasard", r and "pas trouvé de prix fiable" in r, r)

# 2) avec Claude : réponse tout de suite, puis l'annonce
W.chercheur_claude = faux_claude
REPONSE["value"] = "Voici : " + json.dumps({"prix": [
    {"site": "boulanger.com", "url": "https://www.boulanger.com/ps5", "euros": 449.99},
    {"site": "fnac.com", "url": "https://www.fnac.com/ps5", "euros": "479"},
    {"site": "inconnu.fr", "url": "", "euros": 199},                       # sans page : ignoré
    {"site": "occasion.fr", "url": "https://occasion.fr/ps5", "euros": 1299}]})   # aberrant : écarté
r = W.commande("combien coûte une PS5")
verif("avec Claude : on prévient tout de suite", r and "je demande à Claude" in r and "préviens" in r, r)
# La question est construite sur le fil de travail. Lire la consigne après
# son annonce conserve le délai existant et évite de lire la liste trop tôt.
attendre(1)
verif("la consigne demande les pages et interdit d'inventer", questions and "N'invente rien" in questions[-1][1]
      and "page dont tu donnes l'adresse" in questions[-1][1] and "ps5" in questions[-1][0].lower(), questions[-1:])
verif("annonce : fourchette avec les sites", annonces and "450 euros" in annonces[-1][0] and "480 euros" in annonces[-1][0]
      and "boulanger.com" in annonces[-1][0] and "Claude" in annonces[-1][0], annonces)
verif("prix sans page ignoré, prix aberrant écarté", annonces and "200" not in annonces[-1][0] and "1 300" not in annonces[-1][0]
      and "occasion.fr" not in annonces[-1][0], annonces)

# 3) Claude ne trouve rien de fiable
annonces.clear()
REPONSE["value"] = json.dumps({"prix": [{"site": "a.fr", "url": "https://a.fr", "euros": 300}]})
W.commande("quel est le prix d'un aspirateur dyson v15")
attendre(1)
verif("un seul prix : pas de fourchette, on le dit", annonces and "pas trouvé de prix fiable" in annonces[-1][0], annonces)

# 4) comparaison par Claude : différences avec leurs sources + tableau à l'écran
annonces.clear(); gardes.clear(); affiches.clear()
REPONSE["value"] = json.dumps({"prix": [
    {"objet": "a", "site": "boulanger.com", "url": "https://www.boulanger.com/ps5", "euros": 450},
    {"objet": "a", "site": "fnac.com", "url": "https://www.fnac.com/ps5", "euros": 470},
    {"objet": "b", "site": "darty.com", "url": "https://www.darty.com/xbox", "euros": 550},
    {"objet": "b", "site": "cdiscount.com", "url": "https://www.cdiscount.com/xbox", "euros": 570}],
    "differences": [{"texte": "La Xbox Series X a un lecteur de disque de série", "site": "lesnumeriques.com",
                     "url": "https://www.lesnumeriques.com/x"},
                    {"texte": "Différence sans source", "site": "x", "url": ""},
                    {"texte": "La PS5 a une manette plus innovante", "site": "numerama.com", "url": "https://www.numerama.com/y"}]})
r = W.commande("compare la PS5 et la Xbox Series X")
verif("comparaison : Claude prévenu tout de suite", r and "je demande à Claude" in r, r)
verif("comparaison : la question demande a et b", questions and 'objet "a"' in questions[-1][0] and 'objet "b"' in questions[-1][0])
attendre(1)
a = annonces[-1][0] if annonces else ""
verif("comparaison : écart de prix d'abord", "1. Ps5 coûte en général moins cher que Xbox series x, d'environ 100 euros" in a, a)
verif("comparaison : différences avec leur site", "2. Selon lesnumeriques.com" in a and "3. Selon numerama.com" in a, a)
verif("comparaison : une différence sans source n'est pas dite", "sans source" not in a, a)
verif("comparaison : tableau gardé et affiché", gardes and "Différences relevées (recherche de Claude)" in gardes[-1][1]
      and affiches == ["C:/faux/tableau.txt"] and "Je t'affiche le petit tableau" in a, (gardes, affiches, a))

# 5) une seule recherche Claude à la fois
annonces.clear()
REPONSE["value"] = json.dumps({"prix": []})
W.commande("combien coûte une trottinette électrique")
r = W.commande("combien coûte un vélo électrique")
verif("deux demandes de suite : la seconde attend", r and "Je cherche déjà" in r, r)
attendre(1)

# 6) Claude en panne ou à sa limite : on le dit
annonces.clear()
REPONSE["value"] = "panne"
time.sleep(0.3)
W.commande("combien coûte une console switch 2")
attendre(1)
verif("Claude à sa limite : on le dit, comme une erreur", annonces and "limite" in annonces[-1][0] and annonces[-1][1] is True, annonces)

# 7) Claude répond n'importe quoi
annonces.clear()
REPONSE["value"] = "Désolé, je ne peux pas."
W.commande("combien coûte une montre connectée")
attendre(1)
verif("réponse sans JSON : pas de prix inventé", annonces and "pas trouvé de prix fiable" in annonces[-1][0], annonces)

# 8) mode enfant et carburant : rien ne part chez Claude
n = len(questions)
verif("enfant : refusé", "enfant" in (W.commande("combien coûte une ps5", enfant=True) or ""))
verif("carburant : laissé à l'autre commande", W.commande("combien coûte le gazole") is None)
verif("rien de parti chez Claude", len(questions) == n)
print("\n%d OK, %d ECHEC" % (len(BONS), len(RATES)))
sys.stdout.flush()
os._exit(0 if not RATES else 1)
