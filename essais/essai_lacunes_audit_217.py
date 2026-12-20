# -*- coding: utf-8 -*-
"""2.17, lacunes de l audit du 19/12 : annulation sans objet (obj. 3), mise à jour d un jeu (10), « la même chose »
sans contexte (11), messagerie sans compte (12), « mes notes obsidian » (14). Bac à sable, rien de réel."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_STYLE_ESSAI"] = "naturel"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:320]})" if not cond else ""), flush=True)


def moteur(q):
    del b.bloque[:]
    with contextlib.redirect_stdout(io.StringIO()):
        r = b.essayer(q)
    # seule lecture tolérée : la liste des programmes du menu Démarrer, que le moteur consulte (bloquée par le bac)
    return str(r[1]), [e for e in r[2] if "[Console]::OutputEncoding" not in e]


def fin():
    print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
    sys.stdout.flush()
    os._exit(0 if all(ok) else 1)


import jarvis_local as L, jarvis_limites as M, jarvis_obsidian as O
c = b.c
# 1. Rien à annuler
for q in ["non annule", "finalement non", "non, annule tout", "non rien", "non finalement"]:
    r, effets = moteur(q)
    verifier(r == "Il n'y a rien en cours à annuler." and not effets, f"« {q} » sans rien en attente", (r, effets))
for q in ["annule mon rappel de demain", "annule le minuteur", "non merci", "non", "finalement non je préfère du jazz", "annule la commande de pizza"]:
    verifier(not L._RIEN_A_ANNULER.fullmatch(L._phrase(q)), f"« {q} » : pas pris pour une annulation sans objet")
# 2. Mise à jour d'un jeu
for q in ["mets à jour le jeu fictif", "est-ce que mes jeux sont à jour", "lance la mise à jour de mes jeux", "il y a des mises à jour pour mes jeux", "mets à jour mon jeu"]:
    r = M.commande(q)
    verifier(r and "son lanceur" in r and "ouvre Steam" in r, f"« {q} » : limite dite", r)
r, effets = moteur("mets à jour le jeu fictif")
verifier("son lanceur" in r and not effets, "moteur : mise à jour d'un jeu → limite, aucune action", (r, effets))
for q in ["mets à jour windows", "mets à jour jarvis", "lance le jeu fictif", "est-ce que jarvis est à jour", "mets le jeu en pause", "mets à jour la liste de courses"]:
    verifier(M.commande(q) is None or "lanceur" not in M.commande(q), f"« {q} » : pas pris pour une mise à jour de jeu", M.commande(q))
# 3. Messagerie sans compte
for q in ["envoie un message sur discord", "écris à Paul sur whatsapp", "envoie un message à maman par messenger", "poste un message sur instagram"]:
    r = M.commande(q)
    verifier(r and "Je n'envoie pas de message dans cette application" in r, f"« {q} » : limite dite", r)
for q in ["ouvre discord", "envoie un mail à Paul", "envoie un message sur telegram", "écris une note sur discord dans mes notes" if False else "lance whatsapp"]:
    verifier(M.commande(q) is None or "cette application" not in M.commande(q), f"« {q} » : pas pris pour un envoi impossible", M.commande(q))
# 4. « la même chose » sans demande précédente
for q in ["mets la même chose sur deezer", "mets pareil sur spotify", "mets la même chanson sur deezer"]:
    r, effets = moteur(q)
    verifier("La même chose que quoi" in r and not any("ouvre" in e or "http" in e for e in effets), f"« {q} » sans contexte : question, rien d'ouvert", (r, effets))
r, effets = moteur("mets Artiste Fictif sur deezer")
verifier("artiste fictif" in r.lower() and "recherche" in r, "un vrai titre est toujours cherché (inchangé)", (r, effets))
# 5. « mes notes obsidian »
m = next((x.match("cherche dans mes notes obsidian le mot fictif") for x in O._CHERCHE if x.match("cherche dans mes notes obsidian le mot fictif")), None)
verifier(m and m.group("ou") == "mes notes obsidian" and m.group("x") == "fictif", "« cherche dans mes notes obsidian le mot fictif » : lieu et mot bien séparés", m and m.groupdict())
m = next((x.match("cherche dans mes notes le mot fictif") for x in O._CHERCHE if x.match("cherche dans mes notes le mot fictif")), None)
verifier(m and m.group("ou") == "mes notes" and m.group("x") == "fictif", "« cherche dans mes notes le mot fictif » (inchangé)", m and m.groupdict())
m = next((x.match("note dans mes notes obsidian que tout va bien") for x in O._AJOUT if x.match("note dans mes notes obsidian que tout va bien")), None)
verifier(m and m.group("ou") == "mes notes obsidian" and m.group("x") == "tout va bien", "ajout : « dans mes notes obsidian que … »", m and m.groupdict())
fin()
