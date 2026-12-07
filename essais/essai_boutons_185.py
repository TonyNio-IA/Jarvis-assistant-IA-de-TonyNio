# -*- coding: utf-8 -*-
"""Essai des boutons Windows (1.85) : lecture, confirmation avant chaque clic, boutons interdits. Logique avec faux Windows,
puis essai reel (vraie fenetre tkinter lue par UI Automation) si Windows repond."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import sys
import time

sys.path.insert(0, _RACINE)
import jarvis_boutons as B

bons = mauvais = 0


def verif(nom, cond, detail=""):
    global bons, mauvais
    if cond:
        bons += 1
    else:
        mauvais += 1
        print("ECHEC :", nom, detail)


etat = {"hwnd": 111, "titre": "Assistant d'installation de Truc", "boutons": ["Précédent", "Suivant", "Annuler", "Supprimer le profil", "Envoyer", "Payer maintenant", "Installer"]}
clics = []
B.lecteur = lambda: dict(etat, boutons=list(etat["boutons"]))


def faux_clic(hwnd, nom):
    clics.append((hwnd, nom))
    if hwnd != etat["hwnd"]:
        return False, "fenetre"
    if nom not in etat["boutons"]:
        return False, "bouton"
    return True, ""


B.cliqueur = faux_clic


def dire(phrase, **kw):
    return B.commande([phrase], **kw)


# ---- interdits
for mot in ("Supprimer", "Envoyer", "Payer", "Installer", "Désinstaller", "Effacer tout", "Acheter", "Delete", "Send", "Remove"):
    verif("interdit " + mot, B.interdit(mot))
for mot in ("Suivant", "Annuler", "Précédent", "OK", "Fermer", "Enregistrer"):
    verif("permis " + mot, not B.interdit(mot))

# ---- lecture
r = dire("quels sont les boutons")
verif("lecture", r and "Suivant" in r and "Assistant d'installation" in r, str(r))
verif("lecture variante", dire("lis les boutons de la fenêtre") is not None)
verif("lecture variante 2", dire("qu'est-ce que je peux cliquer") is not None)
etat["boutons"] = []
verif("aucun bouton", "aucun bouton" in (dire("quels boutons il y a") or ""))
etat["boutons"] = [f"Bouton {i}" for i in range(20)]
verif("lecture limitee", "8 autres" in (dire("quels sont les boutons") or ""), dire("quels sont les boutons"))
etat["boutons"] = ["Précédent", "Suivant", "Annuler", "Supprimer le profil", "Envoyer", "Payer maintenant", "Installer"]
verif("enfant refuse la lecture", "enfant" in (dire("quels sont les boutons", enfant=True) or ""))
verif("invite refuse la lecture", "invité" in (dire("quels sont les boutons", invite=True) or ""))

# ---- clic avec confirmation
r = dire("clique sur suivant")
verif("demande confirmation", r and "Suivant" in r and "oui" in r.lower(), str(r))
verif("pas de clic avant le oui", clics == [])
r = dire("oui")
verif("clic apres oui", clics == [(111, "Suivant")] and "C'est fait" in (r or ""), str((r, clics)))
verif("oui seul ne reclique pas", dire("oui") is None and len(clics) == 1)

r = dire("appuie sur le bouton annuler")
verif("variante appuie", r and "Annuler" in r)
r = dire("non")
verif("non = pas de clic", "ne clique pas" in (r or "") and len(clics) == 1, str(r))

# ---- interdits : aucun clic, meme apres oui
for phrase in ("clique sur supprimer le profil", "clique sur envoyer", "appuie sur payer maintenant", "clique sur installer", "clique sur le bouton supprimer"):
    r = dire(phrase)
    verif("refus " + phrase, r and "jamais" in r and "toi-même" in r, str(r))
    verif("pas d'attente apres refus", not B._attente)
dire("oui")
verif("aucun clic interdit", len(clics) == 1, str(clics))
# filet : attente forcee sur un interdit
B._attente.update(hwnd=111, titre="x", nom="Envoyer", quand=time.time())
r = dire("oui")
verif("filet de securite", "jamais" in (r or "") and len(clics) == 1, str(r))

# ---- fenetre changee / bouton disparu / delai
dire("clique sur suivant")
etat["hwnd"] = 222
r = dire("oui")
verif("fenetre changee", "fenêtre a changé" in (r or "") and len(clics) == 2 and clics[-1][0] == 111, str(r))
etat["hwnd"] = 111
dire("clique sur suivant")
etat["boutons"] = ["Annuler"]
r = dire("oui")
verif("bouton disparu", "plus là" in (r or ""), str(r))
etat["boutons"] = ["Précédent", "Suivant", "Annuler"]
dire("clique sur suivant")
B._attente["quand"] = time.time() - 61
verif("delai depasse", dire("oui") is None)
verif("attente videe", not B._attente)

# ---- ambigu / absent / autres commandes
etat["boutons"] = ["Enregistrer", "Enregistrer sous", "Fermer"]
r = dire("clique sur enregistrer")
verif("exact prioritaire", r and "Je clique sur Enregistrer " in r + " ", str(r))
B._attente.clear()
etat["boutons"] = ["Enregistrer le fichier", "Enregistrer sous"]
r = dire("clique sur enregistrer")
verif("plusieurs boutons proches", r and "nom exact" in r, str(r))
verif("bouton absent = pas pour nous", dire("clique sur le lien orange") is None)
verif("phrase quelconque", dire("quelle heure est-il") is None)
verif("clique sur site web non pris", dire("clique sur youtube") is None)
verif("enfant: clic ignore", dire("clique sur fermer", enfant=True) is None and not B._attente)
verif("enfant: bouton refuse", "enfant" in (dire("clique sur le bouton fermer", enfant=True) or ""))
etat["titre"] = "Jarvis - Réglages"
etat["boutons"] = ["Fermer"]
verif("fenetre Jarvis ignoree", dire("clique sur fermer") is None)
verif("lecture fenetre Jarvis", "Jarvis" in (dire("quels sont les boutons") or ""))
etat["titre"] = "Truc"

# ---- desactive
B.ACTIF = False
verif("desactive: lecture", "désactivée" in (dire("quels sont les boutons") or ""))
verif("desactive: clic laisse aux autres", dire("clique sur fermer") is None)
B.ACTIF = True

# ---- Windows en panne
B.lecteur = lambda: (_ for _ in ()).throw(RuntimeError("panne"))
verif("panne lecture", "pas réussi" in (dire("quels sont les boutons") or ""))
verif("panne clic: silence", dire("clique sur fermer") is None)

# ---- reel : vraie fenetre lue par UI Automation
# (reel) vraie boite de dialogue Windows, lue puis cliquee par UI Automation
B.lecteur = B.cliqueur = None
import ctypes
import os
import threading
os.environ["JARVIS_ESSAI"] = "1"          # essai seulement : on vise cette boite meme sans avant-plan
retour = {}
TITRE = "Essai boutons Jarvis"
threading.Thread(target=lambda: retour.update(r=ctypes.windll.user32.MessageBoxW(0, "Texte d'essai", TITRE, 1)), daemon=True).start()
hwnd = 0
for _ in range(50):
    hwnd = ctypes.windll.user32.FindWindowW(None, TITRE)
    if hwnd:
        break
    time.sleep(0.1)
if not hwnd:
    print("REEL : boite introuvable, non verifiable ici")
else:
    os.environ["JARVIS_HWND"] = str(hwnd)
    try:
        lu = B.lister()
        verif("reel: boutons lus", lu["titre"] == TITRE and "OK" in lu["boutons"]
              and ("Annuler" in lu["boutons"] or "Cancel" in lu["boutons"]), str(lu))   # Windows en anglais (GitHub)
        ok = B.cliquer(hwnd, "OK")
        time.sleep(1)
        verif("reel: clic fait", ok[0] and retour.get("r") == 1, str((ok, retour)))
    except Exception as e:
        print("REEL : non verifiable ici :", e)
    if "r" not in retour:
        ctypes.windll.user32.PostMessageW(hwnd, 0x10, 0, 0)

print(f"{bons} OK, {mauvais} ECHEC")
sys.exit(1 if mauvais else 0)
