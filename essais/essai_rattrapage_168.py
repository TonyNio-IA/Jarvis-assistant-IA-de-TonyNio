# -*- coding: utf-8 -*-
"""Corrections tirées des rapports du 27/11 : quand Claude est à sa limite, Jarvis répond lui-même à ce qu'il sait faire ;
« déconnecte-toi de mon compte » même quand « Claude » est mal entendu. Bac à sable : rien ne se passe sur le PC."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_claude as j
j.etat_compte_claude = lambda force=False: "ok"   # 1.74 : compte abonné simulé (le vrai compte du PC ne compte pas)
import jarvis_reglages_ui as r
sys.stdout.reconfigure(encoding="utf-8")
ok = total = 0


def verifier(bon, quoi):
    global ok, total
    total += 1
    ok += bool(bon)
    print("OK " if bon else "NON", quoi)


LIMITE = "Claude est encore à sa limite. Dis « branche Gemini » pour continuer avec une IA gratuite."   # (1.74 : nouveau message court)
envoyees = []


class Faux:
    def demander(self, message, *a, **k):
        envoyees.append(message)
        return LIMITE, True


j.claude = Faux()
j.CLAUDE_EXE = __file__                 # (comme si Claude était installé)


def demander(phrase):
    del envoyees[:]
    return j.demander_avec_secours(phrase, phrase)


# les vraies phrases de l'utilisateur f406d5 (1.66), Claude à sa limite
rep, err = demander("Maintenant, tu as connecté à chimney, reprends-moi à ma question. Quelle heure est-il ?")
verifier(not err and rep.startswith("Il est "), "« … reprends-moi à ma question. Quelle heure est-il ? » -> " + str(rep)[:60])
rep, err = demander("oui")
verifier(not err and "pas de question en attente" in rep, "« oui » tout seul -> " + str(rep))
rep, err = demander("Lorses l'application Riot Game.")
verifier(not err and "Riot Game" in rep and "limite" not in rep, "« Lorses l'application Riot Game » -> " + str(rep)[:80])
rep, err = demander("Raconte-moi l'histoire de la tour Eiffel.")
verifier(err and j.claude_indisponible(rep) and "limite" in rep, "une vraie question pour Claude : le message de limite reste (avec sa piste)")
rep, err = demander("Explique-moi la relativité. Et fais court.")
verifier(err and j.claude_indisponible(rep) and "limite" in rep, "deux phrases dont aucune n'est une commande : rien n'est inventé")
# La réponse de secours conserve désormais la limite durant un délai borné.
# Simuler sa fin avant le cas « disponible » et vérifier que le vrai chemin est repris.
import time
verifier(bool(j._limite_connue["message"]), "la limite a été mémorisée")
j._limite_connue["quand"] = time.time() - j.LIMITE_CONNUE_S - 1
j.claude.demander = lambda message, *a, **k: ("Paris est la capitale de la France.", False)
rep, err = j.demander_avec_secours("x. Quelle heure est-il ?", "x. Quelle heure est-il ?")
verifier(rep == "Paris est la capitale de la France.", "Claude disponible : sa réponse passe telle quelle (aucun rattrapage)")

verifier(not j._limite_connue["message"], "la réponse efface la limite expirée")

# « déconnecte-toi » sous toutes les formes entendues
ouvertures = []
r.ouvrir = lambda: ouvertures.append(r._fenetre.get("page"))
for phrase in ("est-ce que tu peux te connecter de mon compte-cloth ?", "est-ce que tu peux te déconnecter de mon compte clothes",
               "des connectes toi de claude.", "t'es connecte toi de claude", "déconnecte-toi de mon compte",
               "deconecte toi sur mon claude", "change de compte claude"):
    del ouvertures[:]
    rep = r.commande(phrase)
    verifier(rep and "Changer de compte" in rep and ouvertures == ["Assistants"], f"« {phrase} » -> onglet Assistants")
for phrase in ("connecte-toi à mon compte claude", "connecte claude"):
    rep = r.commande(phrase)
    verifier(rep and "Connecter mon compte" in rep, f"« {phrase} » : se connecter, comme avant")
for phrase in ("déconnecte mon compte mail", "connecte-toi à mon compte gmail", "je me suis connecté de chez moi", "déconnecte le wifi",
               "relie mes mails"):
    verifier(r.commande(phrase) is None, f"« {phrase} » : pas pour Claude")
t, rep, a = b.essayer("est-ce que tu peux te déconnecter de mon compte clothes")
verifier(t and "Changer de compte" in str(rep), "dans le vrai circuit -> " + str(rep)[:70])
print(f"\n{ok} / {total} essais réussis.")
