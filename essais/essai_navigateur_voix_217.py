# -*- coding: utf-8 -*-
"""2.17 (objectif 9) : onglets, favoris, historique, navigation privée, navigateur par défaut. Navigateur et clavier
FICTIFS : aucune touche n'atteint le PC, aucun réglage n'est ouvert pour de vrai. Une touche ne part que si un navigateur
connu est devant, l'envoi est vérifié, et Jarvis annonce une demande, jamais un résultat qu'il ne voit pas."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
# Les réponses exactes vérifiées ici sont celles du style naturel, également hors de la suite.
os.environ["JARVIS_STYLE_ESSAI"] = "naturel"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
    import jarvis_navigateur_voix as N, jarvis_pratique, jarvis_web, jarvis_enfant, jarvis_extras
from unittest.mock import patch
ok, frappes = [], []
CTRL, MAJ = 0x11, 0x10
devant = {"programme": "chrome", "apres": None}
lectures = {"n": 0}


def _programme():
    lectures["n"] += 1
    if devant["apres"] is not None and lectures["n"] > 1:
        return devant["apres"]
    return devant["programme"]


jarvis_web._programme_actif = _programme
jarvis_pratique._premiere_fenetre = lambda: 101
jarvis_pratique.touches = lambda *codes, repetitions=1: (frappes.append(codes), 2 * len(codes))[1]
jarvis_web.navigateur_par_defaut = lambda: {"programme": "firefox", "nom": "Firefox", "exe": None}


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:300]})" if not cond else ""), flush=True)


def demander(q, programme="chrome", apres=None):
    del frappes[:]
    devant["programme"], devant["apres"], lectures["n"] = programme, apres, 0
    return N.commande(q)


def moteur(q, programme="chrome"):
    del frappes[:]
    devant["programme"], devant["apres"], lectures["n"] = programme, None, 0
    with contextlib.redirect_stdout(io.StringIO()):
        return b.essayer(q)


print("1. Navigateur devant : une seule combinaison, annoncée comme une demande")
CAS = [("passe à l'onglet suivant", (CTRL, 0x09)), ("va sur l'onglet d'après", (CTRL, 0x09)), ("reviens à l'onglet précédent", (CTRL, MAJ, 0x09)),
       ("va au premier onglet", (CTRL, 0x31)), ("va au dernier onglet", (CTRL, 0x39)), ("descends dans la page", (0x22,)),
       ("va tout en bas de la page", (0x23,)), ("arrête le chargement de la page", (0x1B,)), ("ajoute cette page aux favoris", (CTRL, 0x44)),
       ("mets cette page en favori", (CTRL, 0x44)), ("ouvre mes favoris", (CTRL, MAJ, 0x4F)), ("ouvre le gestionnaire de favoris", (CTRL, MAJ, 0x4F)),
       ("affiche la barre de favoris", (CTRL, MAJ, 0x42)), ("ouvre l'historique du navigateur", (CTRL, 0x48)), ("montre-moi mon historique", (CTRL, 0x48)),
       ("ouvre les téléchargements du navigateur", (CTRL, 0x4A)), ("recherche dans la page le mot facture", (CTRL, 0x46)), ("zoome sur la page", (CTRL, 0x6B)),
       ("remets le zoom normal", (CTRL, 0x60)), ("mets la page en plein écran", (0x7A,)), ("imprime cette page", (CTRL, 0x50)),
       ("Jarvis, tu peux passer à l'onglet suivant s'il te plaît", (CTRL, 0x09))]
for q, codes in CAS:
    r = demander(q)
    verifier(frappes == [codes] and r and r.startswith("J'ai demandé à Chrome ") and "C'est fait" not in r, f"« {q} »", (r, frappes))
r = demander("recherche dans la page le mot facture")
verifier("tape le mot à trouver" in r and "facture" not in r, "recherche dans la page : rien n'est tapé à la place de l'utilisateur", r)
r = demander("efface l'historique du navigateur")
verifier(frappes == [(CTRL, MAJ, 0x2E)] and "rien n'est effacé tant que tu n'as pas validé toi-même" in r, "« efface l'historique » : seule la fenêtre du navigateur est demandée, rien n'est validé", (r, frappes))
for programme, codes, nom in [("chrome", (CTRL, MAJ, 0x4E), "Chrome"), ("msedge", (CTRL, MAJ, 0x4E), "Edge"), ("firefox", (CTRL, MAJ, 0x50), "Firefox"), ("brave", (CTRL, MAJ, 0x4E), "Brave")]:
    r = demander("ouvre une fenêtre de navigation privée", programme)
    verifier(frappes == [codes] and r == f"J'ai demandé à {nom} d'ouvrir une fenêtre de navigation privée.", f"navigation privée dans {nom} : le raccourci de ce navigateur", (r, frappes))
r = demander("ouvre une fenêtre privée", "firefox")
verifier(frappes == [(CTRL, MAJ, 0x50)], "« ouvre une fenêtre privée »", (r, frappes))

print("2. Pas de navigateur devant, envoi raté, fenêtre qui change : rien d'annoncé à tort")
for q, _ in CAS[:14:3]:
    for programme in ["", "notepad", "explorer", "winword"]:
        r = demander(q, programme)
        verifier(not frappes and r == "Mets d'abord le navigateur au premier plan, puis redemande-le-moi. " + N.RIEN, f"« {q} » devant « {programme or 'rien'} » : aucune touche")
with patch.object(jarvis_pratique, "touches", lambda *c, **k: 0):
    r = demander("passe à l'onglet suivant")
verifier(r == "Je n'ai pas pu envoyer la commande au navigateur.", "Windows n'envoie pas la touche : dit", r)
with patch.object(jarvis_pratique, "touches", lambda *c, **k: (_ for _ in ()).throw(OSError("fictif"))):
    r = demander("ouvre mes favoris")
verifier(r == "Je n'ai pas pu envoyer la commande au navigateur.", "erreur à l'envoi : dit", r)
r = demander("passe à l'onglet suivant", "chrome", apres="notepad")
verifier(r == "Je n'ai pas pu envoyer la commande au navigateur.", "la fenêtre a changé pendant l'envoi : aucun succès annoncé", r)

for fenetres in ([101, 202, 202], [0, 0, 0]):
    with patch.object(jarvis_pratique, "_premiere_fenetre", side_effect=fenetres):
        r = demander("passe à l'onglet suivant")
        verifier(not frappes, "fenêtre différente ou indéterminée avant le raccourci", (r,frappes))
with patch.object(jarvis_pratique, "_premiere_fenetre", side_effect=[101, 101, 202]):
    r = demander("passe à l'onglet suivant")
    verifier(len(frappes)==1 and "demandé" not in r, "changement de fenêtre pendant le raccourci",r)
r=demander("ouvre une fenêtre privée","chrome",apres="firefox")
verifier(not frappes,"changement de navigateur pendant le choix du raccourci privé",r)

print("3. Profils restreints")
for nom, cible, fonction in [("mode invité", jarvis_extras, "invite"), ("profil enfant", jarvis_enfant, "actif")]:
    with patch.object(cible, fonction, lambda: True):
        for q in ["ouvre l'historique du navigateur", "efface l'historique du navigateur", "ouvre mes favoris", "ouvre les téléchargements du navigateur"]:
            r = demander(q)
            verifier(not frappes and r == "Je ne touche pas à l'historique ni aux favoris du navigateur avec ce profil. " + N.RIEN, f"{nom} : « {q} » refusé")
        r = demander("ouvre une fenêtre de navigation privée")
        verifier(not frappes and r == "Je n'ouvre pas de navigation privée avec ce profil. " + N.RIEN, f"{nom} : navigation privée refusée", r)
        r = demander("passe à l'onglet suivant")
        verifier(frappes == [(CTRL, 0x09)], f"{nom} : changer d'onglet reste permis", r)

print("4. Sans raccourci commun : expliqué, rien envoyé")
for q, mot in [("duplique cet onglet", "Dupliquer"), ("épingle cet onglet", "Épingler"), ("ferme tous les autres onglets", "Fermer les autres onglets")]:
    r = demander(q)
    verifier(not frappes and mot in r and r.endswith(N.RIEN), f"« {q} »", r)
r = demander("combien d'onglets sont ouverts")
verifier(not frappes and r == "Je ne sais pas compter les onglets ouverts : le navigateur ne me donne pas cette information.", "« combien d'onglets sont ouverts » : limite dite, aucun nombre inventé", r)

print("5. Navigateur par défaut : lu dans Windows, jamais changé")
for q in ["quel est mon navigateur par défaut", "c'est quoi mon navigateur par défaut", "j'utilise quel navigateur"]:
    r = demander(q, "notepad")
    verifier(r == "D'après Windows, ton navigateur par défaut est Firefox." and not frappes, f"« {q} »", r)
with patch.object(jarvis_web, "navigateur_par_defaut", lambda: (_ for _ in ()).throw(OSError("fictif"))):
    r = demander("quel est mon navigateur par défaut")
verifier(r == "Je n'ai pas pu lire le navigateur par défaut dans Windows.", "lecture impossible : dit, aucun nom inventé", r)
for q in ["change mon navigateur par défaut", "mets firefox comme navigateur par défaut", "utilise chrome comme navigateur par défaut"]:
    del b.bloque[:]
    r = demander(q, "notepad")
    verifier(list(b.bloque) == ["ouvre : ms-settings:defaultapps"] and not frappes and r.startswith("Ton navigateur par défaut est Firefox. Windows ne laisse pas un programme le changer")
             and r.endswith("Je n'ai rien changé."), f"« {q} » : la page des Paramètres (simulée), rien changé", (r, list(b.bloque)))

print("6. Par le moteur, et les voisins gardent leur réponse")
for q, codes in [("passe à l'onglet suivant", (CTRL, 0x09)), ("ouvre mes favoris", (CTRL, MAJ, 0x4F)), ("ouvre l'historique du navigateur", (CTRL, 0x48)),
                 ("ajoute cette page aux favoris", (CTRL, 0x44)), ("va tout en bas de la page", (0x23,))]:
    traitee, r, effets = moteur(q)
    verifier(traitee and frappes == [codes] and str(r).startswith("J'ai demandé à Chrome") and not effets, f"moteur : « {q} »", (r, frappes, effets))
traitee, r, effets = moteur("quel est mon navigateur par défaut", "notepad")
verifier(traitee and "Firefox" in str(r), "moteur : « quel est mon navigateur par défaut »", r)
for q, attendu in [("ouvre un nouvel onglet", "Nouvel onglet."), ("ferme cet onglet", "Onglet fermé."), ("actualise la page", "J'actualise."),
                   ("reviens à la page précédente", "Je reviens à la page précédente."), ("remonte en haut de la page", "Je remonte en haut."),
                   ("ouvre le navigateur", None), ("ouvre mes téléchargements", "J'ouvre tes téléchargements.")]:
    verifier(N.commande(q) is None, f"« {q} » : laissé à l'outil existant")
    if attendu:
        traitee, r, _ = moteur(q)
        verifier(traitee and str(r) == attendu, f"… et sa réponse n'a pas changé", r)
for q in ["ouvre l'historique", "efface mes notes", "ouvre mes documents", "cherche une page sur les chats", "c'est quoi un onglet", "tourne la page",
          "mets en plein écran", "zoome", "imprime", "va sur le site de la mairie", "ferme la fenêtre", "ajoute du lait aux courses", "lis la page",
          "quel est le meilleur navigateur", "montre-moi l'historique des rappels", "efface l'historique de conversation"]:
    r = demander(q)
    verifier(r is None and not frappes, f"« {q} » : pas pris ici", r)

print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
