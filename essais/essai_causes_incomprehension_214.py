# -*- coding: utf-8 -*-
"""2.14 point 7.2 : une demande partie vers l'assistant porte sa CAUSE (jamais de texte en plus) ; rien pour un enfant."""
import os, sys
ici = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ici)
sys.path.insert(0, os.path.dirname(ici))
sys.stdout.reconfigure(encoding="utf-8")
import bac_a_sable as b
import jarvis_rapports as r

ok = []


def verifier(bon, quoi):
    ok.append(bool(bon))
    print(("OK    " if bon else "ECHEC ") + quoi)


C = r.cause_demande
verifier(C("explique-moi la photosynthèse des plantes") == "a_examiner", "phrase correcte : à examiner")
verifier(C("blabla", erreur=False) == "transcription_douteuse", "un seul mot utile : transcription douteuse")
verifier(C("monte monte monte monte") == "transcription_douteuse", "même mot répété : transcription douteuse")
verifier(C("quelle est la capitale du Pérou", True, "limite d'utilisation atteinte") == "assistant_indisponible", "limite de l'assistant")
verifier(C("quelle est la capitale du Pérou", True, "pas d'Internet") == "assistant_indisponible", "pas d'Internet")
verifier(C("quelle est la capitale du Pérou", True, "") == "erreur_technique", "erreur sans autre indice : technique")
verifier(C("quelle est la capitale du Pérou", True, "réponse vide") == "erreur_technique", "autre erreur : technique")
verifier(C("", False) == "transcription_douteuse", "texte vide : transcription douteuse")

notes = []
r.noter = lambda genre, **i: notes.append((genre, i))
# La source est un identifiant fermé, jamais un champ de texte libre.
for source in ("claude", "gemini", "locale", "secours"):
    notes.clear()
    r.reponse("explique-moi la photosynthèse des plantes", source, 2.0)
    dc = [i for g, i in notes if g == "demande_claude"]
    verifier(len(dc) == 1 and dc[0].get("cause") == "a_examiner"
             and dc[0].get("par") == source
             and set(dc[0]) == {"demande", "categorie", "cause", "par"},
             "demande attribuée à " + source + " sans donnée supplémentaire")
    notes.clear()
    r.reponse("raconte une histoire de pirates", source, 2.0, enfant=True)
    verifier(not any(g == "demande_claude" for g, _ in notes), "enfant protégé avec " + source)
notes.clear()
r.reponse("question", "origine inconnue", 1.0)
verifier(not any(g == "demande_claude" for g, _ in notes), "aucune source arbitraire")
notes.clear()
r.reponse("raconte une histoire de pirates", "claude", 2.0, enfant=True)
verifier(not [1 for g, i in notes if g == "demande_claude"], "profil enfant : aucune demande envoyée")
notes.clear()
r.reponse("quelle heure est-il", "local", 0.1)
verifier(not [1 for g, i in notes if g == "demande_claude"], "réponse locale : rien")

print(f"{sum(ok)} / {len(ok)} essais réussis.")
sys.exit(0 if all(ok) else 1)
