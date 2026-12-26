# -*- coding: utf-8 -*-
"""2.17 (objectif 17) : quatre demandes que les outils locaux savent déjà traiter ne partent plus vers un assistant
externe : le calcul à l'impératif, les durées « et demie », le temps restant avant une heure du jour, et la question
« où sont mes clés ? » sur un souvenir déjà retenu. Bac à sable : aucun réseau, aucune action réelle, mémoire fictive."""
import contextlib, datetime, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
    import jarvis_eventail as E
ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:260]})" if not cond else ""), flush=True)


def moteur(q):
    with contextlib.redirect_stdout(io.StringIO()):
        return b.essayer(q)


print("1. Calcul à l'impératif")
for q, attendu in [("divise 1200 par 8", "Ça fait 150."), ("divise mille deux cents par huit", "Ça fait 150."),
                   ("multiplie six par sept", "Ça fait 42."), ("additionne douze et trente", "Ça fait 42."),
                   ("ajoute 15 à 27", "Ça fait 42."), ("soustrais cinq de vingt", "Ça fait 15."), ("retire 8 de 50", "Ça fait 42."),
                   ("divise dix par quatre", "Ça fait 2,5."), ("divise 7 par 0", "On ne peut pas diviser par zéro.")]:
    r = E.commande(q)
    verifier(r == attendu, f"« {q} » → {attendu}", r)
for q in ["ajoute du lait à la liste", "divise l'écran en deux", "multiplie les onglets", "retire la clé de la serrure",
          "enlève le son de la vidéo", "ajoute marie à la réunion", "soustrais-toi à cette corvée"]:
    verifier(E._imperatif(E._phrase(q)) is None, f"« {q} » : pas un calcul")

print("2. Durées « et demie », « et quart »")
for q, attendu in [("trois heures et demie en minutes", "210 minutes"), ("convertis trois heures et demie en minutes", "210 minutes"),
                   ("combien de minutes dans trois heures et demie", "210 minutes"), ("deux jours et demi en heures", "60 heures"),
                   ("une heure et quart en minutes", "75 minutes"), ("combien de secondes dans deux minutes et demie", "150 secondes")]:
    r = E.commande(q)
    verifier(r and attendu in r and "et " in r, f"« {q} » → {attendu}", r)
verifier(E.commande("trois heures en minutes") == "3 heures, ça fait 180 minutes.", "sans « et demie » : la réponse d'avant, au mot près",
         E.commande("trois heures en minutes"))
for q in ["trois heures et demie en heures", "le film dure trois heures et demie", "trois pommes et demie en minutes"]:
    verifier(E._durees_composees(E._phrase(q)) is None, f"« {q} » : pas une conversion")

print("3. Temps restant avant une heure du jour")
soir = datetime.datetime(2026, 12, 19, 18, 44, 20)
for q, attendu in [("combien de temps il reste avant minuit", "Il reste 5 heures 16 avant minuit."),
                   ("combien de temps avant minuit", "Il reste 5 heures 16 avant minuit."),
                   ("combien d'heures avant midi", "Il reste 17 heures 16 avant midi, demain."),
                   ("combien de temps il reste avant dix-huit heures", "Il reste 23 heures 16 avant 18 heures, demain."),
                   ("dans combien de temps il est vingt heures", "Il reste 1 heure 16 avant 20 heures."),
                   ("combien de temps avant 19 heures", "Il reste 16 minutes avant 19 heures."),
                   ("combien de temps il reste avant 20 heures 30", "Il reste 1 heure 46 avant 20 heures 30."),
                   ("combien de temps avant vingt et une heures et demie", "Il reste 2 heures 46 avant 21 heures 30.")]:
    r = E.commande(q, maintenant=soir)
    verifier(r == attendu, f"18 h 44 · « {q} » → {attendu}", r)
verifier(E.commande("combien de temps avant minuit", maintenant=datetime.datetime(2026, 12, 19, 23, 59, 30)) == "Il reste 1 minute avant minuit.",
         "23 h 59 : une minute, jamais zéro")
for q in ["combien de temps il reste sur le minuteur", "combien de temps avant les vacances", "combien de temps avant 25 heures",
          "combien de temps met la lumière avant d'arriver", "combien de temps avant midi et quart de travers"]:
    verifier(E._avant_une_heure(E._phrase(q), soir) is None, f"« {q} » : pas cette question")
avant = E.commande("combien de jours avant le premier janvier", aujourdhui=datetime.date(2026, 12, 19), maintenant=soir)
verifier(avant == "Il reste 13 jours avant le premier janvier 2027.", "2.23 : le premier janvier est compté lui-même, pas la veille", avant)

print("4. Par le moteur : plus d'assistant externe, aucun effet")
for q in ["divise mille deux cents par huit", "multiplie six par sept", "trois heures et demie en minutes",
          "combien de minutes dans trois heures et demie", "combien de temps il reste avant minuit", "combien d'heures avant midi"]:
    traitee, r, effets = moteur(q)
    verifier(traitee and not effets and ("Ça fait" in str(r) or "ça fait" in str(r) or "Il reste" in str(r)), f"« {q} » : réponse locale", (r, effets))
traitee, r, effets = moteur("combien de temps il reste sur le minuteur")
verifier(traitee and "minuteur" in str(r), "« combien de temps il reste sur le minuteur » : toujours le minuteur", r)

print("5. « Où sont mes clés ? » : le souvenir retenu, seulement s'il existe")
for q in ["où sont mes clés", "où est-ce que j'ai rangé mes clés", "où est-ce que j'ai dit que j'avais rangé mes clés", "où est ma voiture"]:
    traitee, r, effets = moteur(q)
    verifier(not traitee or "retenu" not in str(r), f"rien de retenu · « {q} » : la mémoire ne répond pas à la place d'un autre outil", r)
traitee, r, _ = moteur("retiens que mes clés sont dans le tiroir de l'entrée")
verifier(traitee and "retenu" in str(r).lower(), "le souvenir fictif est retenu", r)
for q in ["où sont mes clés", "où sont rangées mes clés", "où est-ce que j'ai rangé mes clés", "où j'ai mis mes clés",
          "où est-ce que j'ai dit que j'avais rangé mes clés", "où est-ce qu'on a posé mes clés"]:
    traitee, r, effets = moteur(q)
    verifier(traitee and "tiroir de l'entrée" in str(r) and not effets, f"« {q} » : le souvenir est redit", (r, effets))
for q in ["où est ma voiture", "où sont mes lunettes", "où est-ce que j'ai garé ma voiture"]:
    traitee, r, effets = moteur(q)
    verifier("tiroir" not in str(r), f"« {q} » : un autre sujet ne reçoit pas le souvenir des clés", r)
for q in ["où est paris", "où sont les toilettes", "où est-ce que j'ai mal", "où est mon erreur dans ce raisonnement",
          "où est mon erreur", "où sont mes fichiers dans le dossier de l'entrée"]:
    traitee, r, effets = moteur(q)
    verifier("tiroir" not in str(r) and "retenu" not in str(r), f"« {q} » : pas une question de mémoire", r)

print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
