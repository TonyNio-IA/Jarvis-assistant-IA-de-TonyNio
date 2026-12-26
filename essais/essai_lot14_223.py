# -*- coding: utf-8 -*-
"""2.23, lot 14 : pages Internet et fenêtres (n° 78, 79, 83, 93, 175, 235, 239, 263, 274, 286, 295, 309 à 317, 324, 373 à 377, 381).
Touches, fenêtres et navigateurs fictifs."""
import contextlib, io, os, sys, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_langage; jarvis_langage.existe = lambda p: True      # l'essai ne dépend pas des applications de ce PC
import jarvis_page_web as W2, jarvis_navigateur_voix as N, jarvis_pratique as P, jarvis_web as W, jarvis_noms_logiciels as L, jarvis_fenetres as F, jarvis_commandes_base as B
ok = []
def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK   " if cond else "NON  ", nom, "" if cond else f"| {str(detail)[:300]}")
def dire(t):
    with contextlib.redirect_stdout(io.StringIO()): return str(c.commande_instantanee([t], annoncer=lambda *a, **k: None))
vu, devant, titre = [], ["chrome"], ["Lyon - Wikipédia - Google Chrome"]
garde = (W._programme_actif, W.navigateur_actif, P._premiere_fenetre, P.touches, W.ouvrir_devant, W.lancer_navigateur, W.navigateur_installe, W.navigateur_par_defaut, F._texte, B.taper)
W._programme_actif = lambda: devant[0]; W.navigateur_actif = lambda: devant[0] in W.NAVIGATEURS; P._premiere_fenetre = lambda *a, **k: 4242
P.touches = lambda *k, **x: vu.append(k) or 2 * len(k); W.ouvrir_devant = lambda a: vu.append(("WEB", urllib.parse.unquote(a)))
W.lancer_navigateur = lambda *a, programme=None: vu.append(("NAV", programme, a)) or W.nom_navigateur(programme or "chrome"); W.navigateur_installe = lambda p: p in ("chrome", "msedge")
W.navigateur_par_defaut = lambda *a, **k: {"programme": "chrome", "nom": "Google Chrome"}; F._texte = lambda h: titre[0]; B.taper = lambda t, *a: vu.append(("ECRIT", t))
def page(t, adresse="https://exemple.fr/page"):
    del vu[:]
    with contextlib.redirect_stdout(io.StringIO()): return W2.commande(t, lire_adresse=lambda: adresse)
C_, M_, A_ = 0x11, 0x10, 0x12
for q, mot in (("cherche le mot musée dans la page", "musée"), ("trouve le mot prix sur cette page", "prix"), ("cherche dans la page le mot musée", "musée"), ("peux-tu chercher horaires d'ouverture dans la page", "horaires d'ouverture")):
    r = page(q); time.sleep(.6); v((C_, 0x46) in vu and ("ECRIT", mot) in vu, f"« {q} »", (r, vu))
for q in ("cherche une recette de crêpes", "cherche la page facebook de la mairie", "va à la page suivante", "cherche sur la page 3 du document", "cherche mon fichier facture", "ouvre Chrome", "ouvre les paramètres", "traduis bonjour en anglais", "mets la musique", "monte le son", "va au cinéma", "onglet suivant", "va à l'onglet suivant"):
    v(page(q) is None and not vu, f"« {q} » : inchangé", (page(q), vu))
r = page("traduis cette page"); v(vu and "translate.google" in vu[0][1] and "tl=fr" in vu[0][1] and "exemple.fr/page" in vu[0][1], "« traduis cette page »", (r, vu)); r = page("traduis cette page en anglais"); v("tl=en" in str(vu), "en anglais", vu)
r = page("traduis cette page", None); v("devant" in r and not vu, "sans page devant : dit", r); r = page("traduis cette page", "http://192.168.0.1/"); v("réseau" in r and not vu, "page de la box : jamais envoyée", r)
r = page("ouvre les extensions de Chrome"); v(vu == [("NAV", "chrome", ("chrome://extensions",))], "extensions de Chrome", (r, vu)); r = page("ouvre les paramètres de Firefox"); v("n'est pas installé" in r and not vu, "Firefox absent : dit", r)
r = page("va au deuxième onglet"); v(vu == [(C_, 0x32)], "deuxième onglet", (r, vu)); r = page("va à l'onglet 4"); v(vu == [(C_, 0x34)], "onglet 4", vu); r = page("ouvre le dixième onglet"); v(not vu and "huit premiers" in r, "dixième : dit", r)
r = page("copie l'adresse de la page"); v("copiée" in r, "copie l'adresse", r); r = page("reviens deux pages en arrière"); time.sleep(.8); v(vu == [(A_, 0x25)] * 2, "deux pages en arrière", vu)
for q, k in (("remonte tout en haut de la page", (C_, 0x24)), ("descends tout en bas", (C_, 0x23)), ("rouvre l'onglet fermé", (C_, M_, 0x54))): page(q); v(vu == [k], f"« {q} »", vu)
devant[0] = "winword"; r = page("va au deuxième onglet"); v(not vu and "premier plan" in r, "Word devant : aucune touche", (r, vu)); v(page("remonte tout en haut de la page") is None and not vu, "Word devant : « remonte en haut » laissé"); devant[0] = "chrome"
titre[0] = "Recette - YouTube - Google Chrome"; r = page("mets la vidéo en vitesse 2"); v(vu.count((M_, 0xBC)) == 8 and vu.count((M_, 0xBE)) == 7, "vitesse 2", (r, len(vu))); r = page("mets la vidéo en vitesse normale"); v(vu.count((M_, 0xBE)) == 3, "vitesse normale", r)
r = page("accélère la vidéo"); v(vu == [(M_, 0xBE)], "accélère", vu); titre[0] = "Lyon - Wikipédia"; r = page("mets la vidéo en vitesse 2"); v(not vu and "YouTube" in r, "pas de vidéo devant : dit", r); v(page("remets la vitesse normale") is None, "la vitesse de la voix reste à Jarvis")
titre[0] = "Avant d’accéder à YouTube - Vivaldi"; r = page("mets pause"); v("cookies" in r and "toi-même" in r and not vu, "page des cookies de YouTube : expliquée, aucun clic", r); v(page("quelle heure est-il") is None, "autre demande : inchangée"); titre[0] = "x"
v(W2.sans_cookies("Nous utilisons des cookies avec nos partenaires.\nTout accepter\nTout refuser\nLa recette des crêpes\nMélangez la farine.").split("\n")[0] == "La recette des crêpes", "lecture sans les cookies")
class E:
    def __init__(s, n, g=50019): s.nom, s.genre, s.dans_page, s.brut = n, g, False, None
choisi = []; ve, va = W._elements_visibles, W._activer
W._elements_visibles = lambda **k: [E("Lyon — Wikipédia"), E("Lille — Wikipédia"), E("Lille", 50005)]; W._activer = lambda e: choisi.append(e.nom)
r = page("va à l'onglet Lille"); v(choisi == ["Lille — Wikipédia"] and "Lille" in r, "« va à l'onglet Lille »", (r, choisi)); r = page("va à l'onglet Marseille"); v(len(choisi) == 1 and "ne vois pas" in r, "onglet absent : dit", r)
W._elements_visibles, W._activer = ve, va
(W._programme_actif, W.navigateur_actif, P._premiere_fenetre, P.touches, W.ouvrir_devant, W.lancer_navigateur, W.navigateur_installe, W.navigateur_par_defaut, F._texte, B.taper) = garde
# son de l'onglet
fait = []
class Vol:
    def GetMasterVolume(s): return .8
    def SetMasterVolume(s, x, y=None): fait.append(x)
    def SetMute(s, x, y=None): fait.append(("muet", x))
class S: SimpleAudioVolume = Vol()
vs, vn = P._sessions_son, W.navigateur_par_defaut; P._sessions_son = lambda *a, **k: [("chrome", S())]; W.navigateur_par_defaut = lambda *a, **k: {"programme": "chrome", "nom": "Google Chrome"}
r = P.commande_volume_appli("coupe le son de cet onglet"); v(("muet", 1) in fait and "tous ses onglets" in r, "« coupe le son de cet onglet »", r); P._sessions_son, W.navigateur_par_defaut = vs, vn
# menu Démarrer
BONS = ["Tomb Raider", "ARC Raiders", "Steam", "Google Docs", "Sticky Notes", "Release Notes Manager", "Entraide", "Mes notes", "OneNote", "Docker Desktop", "Obsidian", "Samsung Notes", "Simplenote", "WPS Docs", "Aide aux devoirs", "TreeSize", "HWiNFO", "VLC media player", "Git Bash", "Revo Uninstaller", "WinRAR", "Python 3.13 (64-bit)", "Mp3tag", "XnView", "Stellarium", "PeaZip", "Kodi"]
MAUVAIS = ["Uninstall VLC", "Désinstaller GIMP", "Aide de WinRAR", "Manuel de WinRAR", "WinRAR help", "Release Notes", "Nouveautés de la version", "Aide", "VLC documentation", "What's new", "Lisez-moi", "Désinstallation de Paint.NET", "Jarvis", "Aide Mp3tag", "Git Release Notes", "TreeSize Aide", "TreeSize Manuel", "XnView - Aide", "Stellarium User Guide", "PeaZip on the Web", "HWiNFO Manual", "Uninstall Kodi", "Python 3.13 Manuals (64-bit)"]
a = [n for n in BONS if L.pas_un_logiciel(n, BONS + MAUVAIS)]; b = [n for n in MAUVAIS if not L.pas_un_logiciel(n, BONS + MAUVAIS)]
v(not a, "aucun vrai logiciel caché", a); v(len(b) <= 2, "modes d'emploi écartés", b)
# applications de Windows
import jarvis_courant as K
o = []; vo = K._ouvrir; K._ouvrir = lambda x: o.append(x)
for q, x in (("ouvre l'horloge", "ms-clock:"), ("ouvre photos", "ms-photos:"), ("ouvre la météo de Windows", "bingweather:")):
    del o[:]; r = K.traiter(q); v(o == [x], f"« {q} »", (r, o))
del o[:]; v(K.traiter("ouvre mes photos") is None and not o and K.traiter("ferme l'appareil photo")[1] == "ferme la caméra" and K.traiter("arrête de lire")[1] == "stop", "« ouvre mes photos » inchangé, caméra, arrêter de lire"); K._ouvrir = vo
# fenêtres : calcul du placement avec un faux Windows
class Faux:
    def __init__(s, place, mini=0, style=0x00CF0000): s.p, s.mini, s.style, s.appels = list(place), mini, style, []
    def SystemParametersInfoW(s, a, b_, r_, d): z = r_._obj; z.left, z.top, z.right, z.bottom = 0, 0, 2000, 1000; return 1
    def ShowWindow(s, *a): return 1
    def GetForegroundWindow(s): return 7
    def IsIconic(s, h): return 0
    def GetWindowLongW(s, h, i): return s.style
    def GetWindowRect(s, h, r_): z = r_._obj; z.left, z.top, z.right, z.bottom = s.p; return 1
    def SetWindowPos(s, h, a, x, y, l, ha, d):
        if d & 1: l, ha = s.p[2] - s.p[0], s.p[3] - s.p[1]
        l = max(l, s.mini); s.p = [x, y, x + l, y + ha]; s.appels.append((x, y, l, ha)); return 1
vrai = F.user32
def essai(place, mini, style, cote):
    F.user32 = Faux(place, mini, style)
    try: F.placer(7, cote); return F.user32.p, F._placement["note"], F._controle_placement(7, cote)
    finally: F.user32 = vrai
r = essai((300, 200, 1100, 800), 0, 0x00CF0000, "droite"); v(r == ([1000, 0, 2000, 1000], "", True), "fenêtre normale à droite", r)
r = essai((300, 200, 1100, 800), 1400, 0x00CF0000, "droite"); v(r[0] == [600, 0, 2000, 1000] and r[1] == "large" and r[2], "fenêtre large à droite : collée, sans dépasser", r)
r = essai((300, 200, 1100, 800), 1400, 0x00CF0000, "gauche"); v(r[0][0] == 0 and r[1] == "large" and r[2], "fenêtre large à gauche", r)
r = essai((300, 200, 900, 700), 0, 0x00C80000, "droite"); v(r[0] == [1400, 200, 2000, 700] and r[1] == "fixe" and r[2], "taille fixe : déplacée, jamais étirée", r)
# un logiciel (1) qui a posé une petite question (2) devant sa fenêtre ; faux Windows (essayé avec de vraies fenêtres à moi : sol274b)
class Deux:
    actif = 0
    def GetAncestor(s, h, q): return 1 if h == 2 else h
    def IsWindowVisible(s, h): return 1
    def IsWindowEnabled(s, h): return s.actif if h == 1 else 1
    def GetWindowLongW(s, h, i): return 0x00CF0000
    def GetForegroundWindow(s): return 2
    def IsWindow(s, h): return 1
    def PostMessageW(s, *a): ferme.append(a)
ferme, gt, gf, gp = [], F._texte, F.fenetres, F._programme
F.user32 = Deux(); F._texte = lambda h: {1: "Budget - HomeBank", 2: "Bienvenue dans HomeBank"}[h]; F.fenetres = lambda: [(2, "Bienvenue dans HomeBank", "homebank"), (1, "Budget - HomeBank", "homebank")]; F._programme = lambda h: "homebank"; gv = F._visible; F._visible = lambda h: True
try:
    v(F.principale(2) == 1 and F.principale(1) == 1 and F.question_ouverte(1) == "Bienvenue dans HomeBank", "la question mène au logiciel, et son titre est connu", F.question_ouverte(1))
    r = F.commande("ferme homebank"); v(r and "Bienvenue dans HomeBank" in r and "enregistrer" not in r and not ferme, "« ferme HomeBank » bloqué par sa question : dit, rien d'envoyé", (r, ferme))
    v(F.nom_court(2) != "Confirmer", "nom de la petite fenêtre")
finally: F.user32, F._texte, F.fenetres, F._programme = vrai, gt, gf, gp; F._visible = gv
print("TOTAL", sum(ok), "sur", len(ok)); sys.exit(0 if all(ok) else 1)
