# -*- coding: utf-8 -*-
"""2.23 (lots 47 et 48) : « paint » n'est pas une fenêtre de Jarvis, « stop » oublie la question ou la dictée,
le navigateur repasse devant avant d'agir, « en plein écran » parle de la vidéo. Tout dans le bac à sable."""
import contextlib
import io
import sys
from unittest.mock import patch
import bac_a_sable as bac
c = bac.c
rates = 0
import jarvis_fenetres as F
import jarvis_navigateur_voix as N
import jarvis_pratique as P
import jarvis_sans_ia


def dire(t):
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([t], annoncer=lambda *a, **k: None))


def ok(nom, vrai, detail=""):
    global rates
    rates += not vrai
    print(("  ok   " if vrai else "  RATE ") + nom + ("" if vrai else "  -> " + str(detail)[:200]))


# 1. les fenêtres de Jarvis tournent dans « pythonw » : ce nom ne doit ressembler à rien
JARVIS = (11, "Jarvis - une IA gratuite en six étapes", "pythonw")
with patch.object(F, "fenetres", lambda *a, **k: [JARVIS]):
    ok("« paint » fermé : aucune fenêtre trouvée", F.trouver("paint", F.SEUIL) is None, F.trouver("paint", F.SEUIL))
with patch.object(F, "fenetres", lambda *a, **k: [JARVIS, (12, "Sans titre - Paint", "mspaint")]):
    ok("« paint » ouvert : la bonne", F.trouver("paint", F.SEUIL) == 12)
    r = dire("qu'est-ce qui est affiché à l'écran")
    ok("ce qui est à l'écran : Paint est dit", "Paint" in r, r)

# 2. « stop »
c._annuler_confirmation()
dire("prends une dictée")
c.tout_abandonner()
r = dire("quelle heure est-il")
ok("« stop » pendant une dictée : la phrase suivante est une demande", "il est " in r.lower() and "J'ai entendu" not in r, r)       # « Il est midi 21 » n'a pas le mot « heure »
fait = []
c.demander_confirmation(lambda: fait.append(1) or "FAIT")
c.tout_abandonner()
dire("oui")
ok("« stop » pendant une question : « oui » ne fait plus rien", not fait)

# 3. une demande écrite : le navigateur repasse devant AVANT que la fenêtre soit notée
devant = {"h": 1}


def navigateur():
    devant["h"] = 77
    return "chrome"


envois = []
with patch.object(N, "_navigateur_devant", navigateur), patch.object(P, "_premiere_fenetre", lambda: devant["h"]), \
        patch.object(P, "touches", lambda *a, **k: envois.append(a) or 2 * len(a)):
    r = N._envoyer((0x11, 0xBB), "d'agrandir la page")
ok("zoom demandé par écrit : envoyé au navigateur", "J'ai demandé" in r and envois, r)

# 4. « en plein écran » devant une vidéo
import jarvis_demandes223_b as D
with patch.object(F, "fenetres", lambda *a, **k: [JARVIS, (5, "Des chats - YouTube - Google Chrome", "chrome")]):
    ok("vidéo devant : reconnue", D._video_devant())
with patch.object(F, "fenetres", lambda *a, **k: [(5, "Wikipédia - Google Chrome", "chrome"), (6, "YouTube - Mozilla Firefox", "firefox")]):
    ok("une autre page devant : non", not D._video_devant())

# 5. devoirs, couleur, dictée sans IA
dire("j'ai un devoir de maths pour lundi")
r = dire("j'ai fini mon devoir de maths")
ok("devoir fini : bravo", "Bravo" in r and "annulé" not in r, r)
dire("ajoute un devoir de français pour mardi")
r = dire("annule le devoir de français")
ok("devoir annulé : dit annulé", "annulé" in r, r)
r = dire("change ta couleur en rouge")
ok("couleur : plus de phrase en trop", "rouge" in r and "question" not in r, r)
r = jarvis_sans_ia.phrase(False, lambda: False, "fais-moi une dictée")
ok("dictée sans IA : franc", "dictée" in r, r)
# 6. lot 49 : une vraie demande qui commence comme un refus ; message dit à la bonne personne ; veille ; recherche approfondie
fait.clear()
dire("crée un profil pour Zoé")
c.demander_confirmation(lambda: fait.append(1) or "FAIT")
r = dire("laisse un message à Zoé bon courage")
ok("« laisse un message » pendant une question : le message est gardé", "Zoé" in r and "annule" not in r, r)
dire("oui")
ok("et l'ancienne question est oubliée", not fait)
c.demander_confirmation(lambda: fait.append(1) or "FAIT")
r = dire("laisse tomber")
ok("« laisse tomber » reste un refus", not c.confirmation_en_attente() and not fait, r)
r = dire("je suis Zoé")
ok("le message est dit à Zoé, tout de suite", "bon courage" in r, r)
r = dire("laisse un message à Tarzan salut")
ok("personne sans profil : dit clairement", "Tarzan" in r and "profil" in r, r)
import jarvis_taches
import jarvis_comprendre
with patch.object(jarvis_comprendre, "_sans_aide", lambda: True), patch.object(jarvis_taches, "_reglages", {"x": 1}):
    r = str(jarvis_taches.commande(["fais une recherche approfondie sur les volcans d'Auvergne"]))
ok("recherche approfondie sans IA : dit tout de suite", "IA branchée" in r, r)
# 7. lot 50 : les pages des réglages, et « quand je dis X, ça veut dire Y »
import jarvis_demandes
pages = []
with patch.object(jarvis_demandes, "_ouvrir_reglages", lambda page=None: pages.append(page) or True):
    for t, page in (("ouvre la page voix et son", "Son"), ("ouvre la page apparence des réglages", "Apparence"), ("ouvre la page mon pc", "Système"), ("ouvre la page à propos", "À propos")):
        r = dire(t)
        ok(t, pages and pages[-1] == page and "Google" not in r, (pages, r))
    with patch.object(D, "_reglages_devant", lambda: True):
        r = dire("clique sur voix et son")
        ok("cliquer sur une page de ses réglages : l'ouvre", pages[-1] == "Son" and "J'ouvre" in r, r)
ok("ouvre la page wikipédia : toujours le site", "Wikipédia" in dire("ouvre la page wikipédia"))
r = dire("apprends que quand je dis patate chaude je veux dire quelle heure est-il")
ok("« quand je dis X je veux dire Y » : appris", "retenu" in r, r)
r = dire("patate chaude")
ok("et compris ensuite", "il est " in r.lower(), r)
r = dire("quand je dis au travail ouvre la calculatrice")
ok("une routine reste une routine", "outine" in r, r)
__import__("jarvis_routines")._remise_a_zero()
dire("change ta couleur en violet")
ok("quelle est ta couleur", "violet" in dire("quelle est ta couleur"), "")
ok("fais une sauvegarde de tes réglages", "sauvegarde" in dire("fais une sauvegarde de tes réglages"), "")
# lot 55 : le bouton de YouTube porte un nom long ; aucun bouton qui accepte ne passe
import jarvis_web as W
for nom, oui in (("Refuser l'utilisation de cookies et autres données aux fins décrites", True), ("Reject the use of cookies and other data for the purposes described", True),
                 ("Tout refuser", True), ("Refuser tous les cookies", True), ("Accepter l'utilisation de cookies et autres données aux fins décrites", False), ("Tout accepter", False),
                 ("Plus d'options", False), ("Refuser la commande", False), ("Voulez-vous refuser les cookies ?", False)):
    ok(nom, bool(W._REFUSER.fullmatch(nom)) == oui, "")
# « quitte le plein écran » demandé dans la case écrite : la vidéo repasse devant, puis Échap
touches, devant, plein = [], [50], [True]
with patch.object(F, "fenetres", lambda *a, **k: [(50, "Jarvis", "pythonw"), (60, "Vidéo - YouTube", "chrome")]), patch.object(F, "_a_jarvis", lambda h: h == 50), \
        patch.object(F, "_couvre_ecran", lambda h: h == 60 and plein[0]), patch.object(F, "premier_plan", lambda h: devant.__setitem__(0, h)), \
        patch.object(F, "user32", type("U", (), {"GetForegroundWindow": staticmethod(lambda: devant[0])})), \
        patch.object(F, "_touche", lambda t: (touches.append(t), plein.__setitem__(0, False))), patch.object(F, "_constate", lambda f, *a, **k: bool(f())):
    r = F._sortir_plein_ecran()
ok("quitte le plein écran, demandé par écrit", touches == [0x1B] and "C'est fait" in r, (touches, r))
# lot 56 : pendant l'installation, « ouvre X » le dit
import jarvis_installation as I
with patch.dict(I.EN_COURS, {"Rufus.Rufus": "Rufus", "Notepad++.Notepad++": "Notepad++"}, clear=True), \
        patch.object(c, "_menu_demarrer", lambda *a: {"notepad": ("Notepad", r"C:\Windows\notepad.exe")}):       # un PC qui a le raccourci du Bloc-notes
    r = dire("ouvre notepad"); ok("« ouvre notepad » ouvre toujours le Bloc-notes", "J'ouvre Notepad" in r and "installation" not in r, r)
    for t, n in (("ouvre rufus", "Rufus"), ("ouvre notepad++", "Notepad++")):
        r = dire(t)
        ok(t + " pendant son installation", n in r and "en cours d'installation" in r, r)
    ok("un autre logiciel n'est pas confondu", "en cours d'installation" not in dire("ouvre gimp"), "")
ok("installation finie : plus d'attente", I.attendre("rufus") is None, "")
# lots 57 et 58
for t, mot in (("écris 1000 en lettres", "mille"), ("comment s'écrit 80", "quatre-vingts"), ("écris 2024 en chiffres romains", "M, M, X, X, I, V"), ("écris bonjour", "dans la fenêtre devant"),
               ("ajoute un rendez-vous demain", "À quelle heure"), ("crée une note penser au pain", "")):
    c._annuler_confirmation()
    r = dire(t)
    ok(t, mot in r and r != "None", r)
# lot 60 : un logiciel posé par winget sans raccourci s'ouvre par son fichier
import os
import tempfile
with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {"LOCALAPPDATA": d}):
    liens = os.path.join(d, "Microsoft", "WinGet", "Links")
    os.makedirs(liens)
    open(os.path.join(liens, "rufus.exe"), "w").close()
    ok("rufus sans raccourci : trouvé", str(I.portable("Rufus")).endswith("rufus.exe"), I.portable("Rufus"))
    ok("un autre nom : rien", I.portable("gimp") is None, "")
    lances = []
    with patch.object(os, "startfile", lambda f, *a: lances.append(f), create=True):
        r = dire("ouvre rufus")
    ok("ouvre rufus : ouvert", "J'ouvre Rufus" in r and lances and lances[-1].endswith("rufus.exe"), (r, lances))
# lot 61 : la page de Chrome se décrit petit à petit : on relit, puis on clique sur le bouton qui refuse, et sur lui seul
class El:
    def __init__(self, nom):
        self.nom, self.dans_page = nom, True


pages, cliques = [[], [El("Se connecter")], [El("Se connecter"), El("Accepter l'utilisation de cookies et d'autres données aux fins décrites"),
                                            El("Refuser l'utilisation de cookies et d'autres données aux fins décrites")]], []
with patch.object(N, "_navigateur_devant", lambda: "chrome"), patch.object(W, "_elements_visibles", lambda *a, **k: pages.pop(0) if len(pages) > 1 else pages[0]), \
        patch.object(W, "_activer", lambda x: cliques.append(x.nom)), patch.object(W.time, "sleep", lambda s: None):
    r = W.refuser_cookies()
ok("cookies refusés sur YouTube", len(cliques) == 1 and cliques[0].startswith("Refuser") and "Tout refuser" in r, (cliques, r))
print("TOUT EST BON" if not rates else f"{rates} RATÉ(S)")
sys.exit(1 if rates else 0)
