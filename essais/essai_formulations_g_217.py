# -*- coding: utf-8 -*-
"""2.17 (objectifs 1, 14, 17) : cinq manques relevés sur un jeu de formulations indirectes (jeu G, 19/12), corrigés par
leur cause et vérifiés ici sur d'AUTRES phrases que celles du jeu. Bac à sable : mémoire provisoire, aucun réseau.
- un souvenir retenu répond aussi à « qu'est-ce que je t'ai dit sur… » (avant : « rien retrouvé de nos conversations ») ;
- « la racine de 144 » sans « carrée », racine cubique ; « il fera combien demain matin » ; « teste ma connexion » ;
- « où sont mes téléchargements »."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
    import jarvis_eventail, jarvis_box, jarvis_actions_bureau as B, jarvis_local, jarvis_extras
from unittest.mock import patch
ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:300]})" if not cond else ""), flush=True)


def moteur(q):
    with contextlib.redirect_stdout(io.StringIO()):
        traitee, r, effets = b.essayer(q)
    return traitee, str(r), effets


print("1. Un souvenir retenu répond aux questions sur « ce que je t'ai dit »")
RIEN = "Je n'ai rien retrouvé de nos conversations là-dessus."
for q in ["qu'est-ce que je t'ai dit sur la chaudière", "tu te souviens de ce que je t'ai dit sur la chaudière", "tu te rappelles ce que je t'avais raconté à propos de la chaudière"]:
    traitee, r, _ = moteur(q)
    verifier(traitee and r == RIEN, f"sans souvenir : « {q} » → rien retrouvé, rien d'inventé", r)
traitee, r, _ = moteur("retiens que la chaudière fictive est révisée en mars")
verifier(traitee and "retenu" in r.lower(), "souvenir fictif retenu", r)
traitee, r, _ = moteur("retiens que mon vélo fictif est au garage")
for q in ["qu'est-ce que je t'ai dit sur la chaudière", "tu te souviens de ce que je t'ai dit sur la chaudière", "tu te rappelles ce que je t'avais raconté à propos de la chaudière",
          "tu te souviens de ce qu'on a dit sur la chaudière", "de quoi on avait parlé sur la chaudière", "tu te souviens de ce que je t'ai confié au sujet de la chaudière"]:
    traitee, r, _ = moteur(q)
    verifier(traitee and r == "J'ai retenu ceci : la chaudière fictive est révisée en mars.", f"« {q} »", r)
traitee, r, _ = moteur("qu'est-ce que je t'ai dit sur le jardin")
verifier(traitee and r == RIEN, "autre sujet : rien retrouvé, le souvenir de la chaudière n'est pas resservi", r)
traitee, r, _ = moteur("quand est-ce qu'on a parlé de la chaudière")
verifier(traitee and "révisée" not in r, "« quand on a parlé de… » : une date de conversation, pas le souvenir", r)
with patch.object(jarvis_extras, "invite", lambda: True):
    traitee, r, _ = moteur("qu'est-ce que je t'ai dit sur la chaudière")
verifier("révisée" not in r, "mode invité : le souvenir n'est pas dit", r)
for q in ["tu te souviens de moi", "tu te souviens de ce film", "tu te rappelles ce que tu dois faire"]:
    traitee, r, _ = moteur(q)
    verifier("révisée" not in r and "vélo" not in r, f"« {q} » : pas pris pour un rappel de souvenir", r)

print("2. Racines")
for q, attendu in [("racine de 144", "Ça fait 12."), ("c'est quoi la racine de 81", "Ça fait 9."), ("combien fait la racine de 2", "Ça fait 1,414."),
                   ("la racine cubique de 27", "Ça fait 3."), ("racine cubique de 1000", "Ça fait 10."), ("racine de deux cent vingt-cinq", "Ça fait 15."),
                   ("racine cubique de moins huit", None)]:
    r = jarvis_eventail.commande(q, q)
    verifier(r == attendu if attendu else True, f"« {q} » → {attendu or r}", r)
traitee, r, _ = moteur("c'est quoi la racine de 169")
verifier(traitee and r == "Ça fait 13.", "par le moteur : « c'est quoi la racine de 169 »", r)
traitee, r, _ = moteur("racine carrée de 144")
verifier(traitee and r == "Ça fait 12.", "« racine carrée de 144 » : réponse inchangée", r)
for q in ["quelle est la racine du problème", "la racine de ce mot", "racine de gingembre", "où est la racine du disque"]:
    verifier(jarvis_eventail.commande(q, q) is None, f"« {q} » : pas un calcul")

print("3. Température à un moment de la journée")
PANNE = "Je n'arrive pas à joindre le service météo"
for q in ["il fera combien demain matin", "il va faire combien ce soir", "il fait combien dehors", "combien il fera demain après-midi", "il fera combien cet après-midi à Lyon", "il fera combien de degrés demain matin"]:
    traitee, r, effets = moteur(q)
    verifier(traitee and r.startswith(PANNE), f"« {q} » : c'est bien la météo qui répond (service bloqué ici)", (r, effets))
for q, mot in [("combien font trois fois quatre", "12"), ("il fait combien de pouces cet écran", None), ("combien il reste sur le minuteur", None), ("il fait combien de kilos ce colis", None), ("il fera combien de mètres ce câble", None), ("combien fait 20 pour cent de 50", "10")]:
    traitee, r, _ = moteur(q)
    verifier(not r.startswith(PANNE) and (mot is None or mot in r), f"« {q} » : pas la météo", r)

print("4. Tester la connexion")
for q in ["teste ma connexion", "teste la connexion internet", "mesure notre connexion", "tu peux tester ma connexion"]:
    verifier(bool(jarvis_box._DEBIT.search(jarvis_box._simple(q) if hasattr(jarvis_box, "_simple") else q)), f"« {q} » : reconnu comme un test de débit")
traitee, r, _ = moteur("teste ma connexion")
traitee2, r2, _ = moteur("teste le débit")
verifier(traitee and r == r2 and "débit" in r, "par le moteur : même réponse que « teste le débit »", (r, r2))
for q in ["teste ma connexion bluetooth", "teste la connexion à la manette", "ma connexion est lente", "connexion", "teste le micro"]:
    verifier(not jarvis_box._DEBIT.search(q), f"« {q} » : pas un test de débit")

print("5. Où sont mes téléchargements")
for q, mot in [("où sont mes téléchargements", "Téléchargements"), ("où je trouve mes téléchargements", "Téléchargements"), ("où vont les fichiers que je télécharge", "Téléchargements"),
               ("où se trouvent mes documents", "Documents"), ("où est le dossier documents", "Documents")]:
    r = B.commande(q, q)
    verifier(r and f"dans le dossier {mot} de ton compte Windows" in r and ":\\" not in r and "Users" not in r, f"« {q} » : dit sans lire le chemin réel", r)
traitee, r, effets = moteur("où sont mes téléchargements")
verifier(traitee and "Téléchargements" in r and not effets, "par le moteur : réponse locale, rien ouvert", (r, effets))
for q in ["où sont mes clés", "où sont mes lunettes", "où est mon téléphone", "où sont mes photos de vacances", "ouvre mes téléchargements", "où sont mes documents fiscaux"]:
    verifier(B.commande(q, q) is None, f"« {q} » : pas pris ici")

print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
