# -*- coding: utf-8 -*-
"""Jarvis 2 : l'IA demande à Jarvis d'agir (lignes FAIRE:). Les lignes sont trouvées, jamais dites, exécutées par les
commandes de Jarvis (dans le bac à sable : rien n'est fait sur le PC), bloquées après un contenu extérieur."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests"))
sys.stdout.reconfigure(encoding="utf-8")
import bac_a_sable as b
import jarvis_actions_ia as a
ok = total = 0


def verifier(bon, quoi):
    global ok, total
    total += 1
    ok += bool(bon)
    print("OK " if bon else "NON", quoi)


# 1. lecture des lignes
r = "Bonne idée.\nFAIRE: rappelle-moi demain à 8 h d'appeler le garage\nfaire : « ajoute du lait à la liste de courses ».\nRETENIR: x"
verifier(a.lignes(r) == ["rappelle-moi demain à 8 h d'appeler le garage", "ajoute du lait à la liste de courses"], "deux lignes trouvées, nettoyées")
verifier(a.retirer(r) == "Bonne idée.\n\nRETENIR: x" or "FAIRE" not in a.retirer(r), "lignes FAIRE retirées du texte dit")
verifier(len(a.lignes("\n".join(f"FAIRE: action {i}" for i in range(6)))) == 3, "au plus 3 actions")
verifier(a.lignes("FAIRE: mets la musique\nFAIRE: Mets la musique") == ["mets la musique"], "doublon ignoré")
verifier(a.lignes("Il faut FAIRE: attention en milieu de phrase") == [], "pas de ligne au milieu d'une phrase")
verifier(a.lignes("Aucune action ici.") == [], "réponse sans action")

# 2. exécution avec des commandes simulées
faites = []
texte, res = a.executer("D'accord.\nFAIRE: mets un minuteur de 10 minutes", lambda c: faites.append(c) or "Minuteur lancé.")
verifier(texte == "D'accord." and res == "Minuteur lancé." and faites == ["mets un minuteur de 10 minutes"], "action exécutée, résultat dit")
texte, res = a.executer("FAIRE: fais un truc impossible", lambda c: None)
verifier(texte == "" and "n'ai pas réussi" in res, "action pas comprise : Jarvis le dit")
texte, res = a.executer("FAIRE: plante", lambda c: 1 / 0)
verifier("n'ai pas réussi" in res, "erreur d'une commande : pas de plantage")
faites.clear()
texte, res = a.executer("Voici le résumé.\nFAIRE: supprime mes fichiers", lambda c: faites.append(c) or "fait", bloque=True)
verifier(not faites and "contenu extérieur" in res, "après un contenu extérieur : aucune action")

# 3. consignes : Claude et les autres assistants reçoivent la même règle, et plus les anciennes interdictions
source_claude = open(os.path.join(b.SOURCE, "jarvis_claude.py"), encoding="utf-8").read()
verifier("jarvis_actions_ia.CONSIGNE" in source_claude and "tu ne peux pas les modifier" not in source_claude,
         "consignes de Claude : règle FAIRE, plus de « tu ne peux pas les modifier »")
import jarvis_assistants
consigne = jarvis_assistants.consigne()
verifier("FAIRE:" in consigne and "Tu ne fais JAMAIS d'action" not in consigne and "Tu ES Jarvis" in consigne,
         "consignes des autres assistants : règle FAIRE, plus de « tu ne fais jamais d'action »")

# 4. les vraies commandes de Jarvis (bac à sable) exécutent les exemples donnés à l'IA
for phrase in ("rappelle-moi demain à 8 h d'appeler le garage", "ajoute du lait à la liste de courses",
               "mets un minuteur de 10 minutes"):
    traitee, rep, actions = b.essayer(phrase)
    verifier(traitee and rep, f"« {phrase} » faite par Jarvis seul -> {str(rep)[:70]}")
texte, res = a.executer("FAIRE: mets un minuteur de 10 minutes",
                        lambda c: b.c.commande_instantanee([c]))
verifier(res and "n'ai pas réussi" not in res, f"chaîne complète IA -> Jarvis : {res[:70]}")

print(f"{ok} / {total} essais réussis.")
sys.exit(0 if ok == total else 1)
