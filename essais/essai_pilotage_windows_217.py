# -*- coding: utf-8 -*-
"""2.17 (objectif 12) : réglages de Windows à la voix. Rien n'est ouvert ni changé pour de vrai : l'ouverture des
Paramètres est remplacée par un témoin, la réduction de fenêtre aussi, et la mesure de la mémoire par une réponse fixe."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_pilotage_windows as pw, jarvis_sante_pc, jarvis_fenetres, jarvis_enfant
PAGES = []
pw._ouvrir = PAGES.append
jarvis_sante_pc.accelerer = lambda ram_seulement=False: "Mémoire utilisée à 80 % ; Chrome en prend le plus."
REDUITES = []
jarvis_fenetres.reduire = lambda h: REDUITES.append(h)
jarvis_fenetres.trouver = lambda nom, seuil=None: 4242 if "chrome" in nom else None
jarvis_fenetres.nom_court = lambda h: "Google Chrome"
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def dit(p):
    del PAGES[:], REDUITES[:]
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()):
        r = c.commande_instantanee([p])
    return r or ""

for p, page, mot in (("désactive les notifications", "ms-settings:notifications", "Je ne le change pas"),
                     ("active le mode ne pas déranger", "ms-settings:notifications", "Je ne le change pas"),
                     ("réactive les notifications", "ms-settings:notifications", "pour les retrouver"),
                     ("mets le texte plus grand", "ms-settings:easeofaccess-display", "vers la droite"),
                     # inédites
                     ("Jarvis, coupe-moi les notifs de Windows", "ms-settings:notifications", "Je ne le change pas"),
                     ("je vois mal le texte", "ms-settings:easeofaccess-display", "vers la droite"),
                     ("écris plus petit", "ms-settings:easeofaccess-display", "vers la gauche")):
    r = dit(p)
    verifier(PAGES == [page] and mot in r, f"« {p} » → {page}", (PAGES, r))
r = dit("passe chrome en arrière-plan")
verifier(REDUITES == [4242] and "réduis" in r, "« passe chrome en arrière-plan » → fenêtre réduite", (REDUITES, r))
r = dit("mets Chrome à l'arrière plan")
verifier(REDUITES == [4242], "« mets Chrome à l'arrière plan » (inédite) → fenêtre réduite", (REDUITES, r))
for p in ("ferme les programmes que tu n'utilises pas", "ferme les applis qui servent à rien"):
    r = dit(p)
    verifier("au hasard" in r and "Chrome en prend" in r and not PAGES, f"« {p} » : rien fermé, conseil mesuré", r)
for p in ("efface le fichier", "supprime ce fichier"):
    r = dit(p)
    verifier("quel fichier" in r.lower() and "confirmer" in r, f"« {p} » → demande lequel + confirmation", r)
# Ce qui ne doit pas changer
r = dit("efface les notifications")
verifier("notification" in r and not PAGES, "« efface les notifications » reste au centre de Jarvis", r)
r = dit("mes notifications")
verifier(not PAGES and "notification" in r, "« mes notifications » reste au centre de Jarvis", r)
import jarvis_pratique; _pf = jarvis_pratique._premiere_fenetre; jarvis_pratique._premiere_fenetre = lambda: 4242      # une fenêtre est devant (2.23, n° 85 : sans fenêtre, il le dit)
r = dit("agrandis le texte"); jarvis_pratique._premiere_fenetre = _pf
verifier(not PAGES and "Zoom" in r, "« agrandis le texte » garde le zoom", r)
r = dit("efface la liste de courses")
verifier("quel fichier" not in r.lower(), "« efface la liste de courses » n'est pas un fichier", r)
verifier(pw.commande("supprime le fichier rapport.txt") is None, "fichier nommé : laissé au circuit avec confirmation")
verifier(pw.commande("mets un rappel pour couper les notifications") is None, "rappel : pas pour ce module")
# 2.17 (relecture de la comparaison ancienne / nouvelle version) : faux positifs trouvés sur le corpus
for p in ("| focus :", "une rubrique prend le focus", "contour visible au focus", "SUPPRIMÉ", "supprimé :", "supprimée :",
          "effacer :", "v3b : la ligne d'état du Tchat créateur devient discrète (une pastille colorée + texte gris plus petit)"):
    verifier(pw.commande(p) is None, f"faux positif évité : « {p} »")
actif = jarvis_enfant.actif
jarvis_enfant.actif = lambda: True
r = dit("désactive les notifications")
verifier(not PAGES and "adulte" in r, "mode enfant : rien n'est ouvert", (PAGES, r))
jarvis_enfant.actif = actif
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
