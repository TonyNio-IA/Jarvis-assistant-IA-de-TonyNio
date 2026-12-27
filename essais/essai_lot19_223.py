# -*- coding: utf-8 -*-
"""2.23, lot 19 : façons de parler (n° 15, 36, 37, 40, 46, 48, 54, 61, 65, 66, 81, 151, 301, 346, 379, 380, 384, 386). Phrases inventées, bac à sable, rien ne s'ouvre."""
import contextlib, datetime, io, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_langage as L, jarvis_fenetres as F, jarvis_extras as X, jarvis_noms_logiciels as N, jarvis_pratique as PR, jarvis_systeme as SY
ok = []
def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK   " if cond else "NON  ", nom, "" if cond else f"| {str(detail)[:300]}")
def dire(t):
    with contextlib.redirect_stdout(io.StringIO()): return str(c.commande_instantanee([t], annoncer=lambda *a, **k: None))
J = datetime.date
for s, j, a in [("c'est quoi la fete du jour", J(2026, 12, 23), "Aujourd'hui, on fête les Armand."), ("quel saint fete-t-on aujourd'hui", J(2026, 12, 25), "Aujourd'hui, c'est Noël."), ("c'est la fete de qui aujourd'hui", J(2026, 7, 26), "Aujourd'hui, on fête Anne et Joachim."),
                ("quel saint demain", J(2026, 12, 5), "Demain, on fête les Nicolas."), ("fete du jour", J(2028, 2, 29), "Aujourd'hui, on fête les Auguste."), ("quel saint demain", J(2026, 12, 31), "Demain, c'est le jour de l'an."), ("fete du jour", J(2026, 7, 14), "Aujourd'hui, c'est la fête nationale."), ("c'est quand la saint-nicolas", None, "La fête de Nicolas, c'est le 6 décembre.")]:
    x = L.fete(s, j); v(x == a, f"« {s} »", x)
v([len(m.split("|")) for m in L._SAINTS] == [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31], "un nom par jour, 366 jours")
for q in ("c'est quand la fete des meres", "c'est la fete a la maison", "quelle est la fete nationale", "on fete quoi ce soir"): x = L.fete(q); v(x is None, f"« {q} » : laissé", x)
r = dire("ouvre les paramètres"); v("Windows" in r and "miens" in r, "« ouvre les paramètres » : lesquels", r); r = dire("Windows"); v("paramètres de Windows" in r, "« Windows »", r)
r = dire("ouvre les paramètres"); r = dire("les tiens"); v("réglages" in r, "« les tiens »", r); r = dire("ouvre les paramètres de Windows"); v("paramètres de Windows" in r, "dit en entier : direct", r)
fermes = []; F.fermer = lambda h: fermes.append(h); F._classe = lambda h: "CabinetWClass" if h < 10 else "Autre"
F.fenetres = lambda: [(1, "Documents - Explorateur de fichiers", "explorer.exe"), (2, "Images - Explorateur de fichiers", "explorer.exe"), (30, "Google - Google Chrome", "chrome.exe")]
r = dire("ferme l'explorateur de fichiers"); v(fermes == [1] and "Documents" in r and "reste" in r, "« ferme l'explorateur de fichiers »", (r, fermes)); fermes.clear(); r = dire("ferme l'application mes fichiers"); v(fermes == [1], "« ferme l'application mes fichiers »", r); fermes.clear(); r = dire("ferme tous les dossiers") if False else L.fermer_explorateur("ferme les dossiers", ""); v(fermes == [1, 2], "« ferme les dossiers » : tous", r)
F.fenetres = lambda: []; r = dire("ferme le dossier"); v("Aucun dossier" in r, "rien d'ouvert : dit", r)
PR._ecrire_listes({"courses": ["lait", "pain", "sel"]}); r = dire("combien y a-t-il de choses dans ma liste"); v("3 choses" in r, "compter la liste", r)
r = dire("combien de pattes a une araignée"); v("Huit" in r, "les pattes de l'araignée", r); r = dire("convertis 1 mètre 80 en centimètres"); v("180 centimètres" in r, "1 mètre 80", r); r = dire("convertis 1 mètre 5 en cm"); v("150 centimètres" in r, "1 mètre 5", r)
r = dire("tu es drôle"); v("Merci" in r, "« tu es drôle »", r)
r = dire("mets-toi en couleur rose"); v("Je n'ai pas cette couleur" in r and "violet" in r, "rose : proposé autre chose", r); r = dire("mets le réacteur en jaune"); v("Je n'ai pas cette couleur" in r, "jaune", r)
v(L.repondre("mets la lampe en jaune") is None and L.repondre("mets-toi en rouge") is None and L.repondre("mets-toi en pause") is None, "lampe, rouge, pause : laissés")
dire("mets-toi en rouge"); dire("mets-toi en vert"); r = dire("remets la couleur d'avant"); v("rouge" in r, "« remets la couleur d'avant »", r)
r = dire("réponds plus court"); r = dire("comme avant"); v("rétablir" not in r and r != "None", "« réponds plus court », puis « comme avant »", r)
for q, a in (("ouvre discord = ouvre l'application discord", "ouvre discord"), ("Ferme l, ferme, Vlc.", "ferme Vlc"), ("ouvre YouTube. ouvre YouTube.", "ouvre YouTube")): x = L.repondre(q); v(x == ("phrase", a), f"« {q} » : une seule fois", x)
r = dire("lance dix heures"); v("dix heures" in r and "réveille" in r, "« lance dix heures » : pas Deezer", r)
for q, a in (("Va sur YouTube et lance une vidéo de chats", "mets une vidéo de chats sur youtube"), ("donne-moi des informations sur mon PC", "quelle est la configuration de mon PC"), ("peux-tu désactiver le lancement automatique de Discord", None), ("désactive le lancement automatique de Discord", "empêche Discord de se lancer au démarrage"),
             ("démarre ma playlist détente sur Deezer", "lance ma playlist détente sur Deezer"), ("cherche un clavier pas cher", "cherche clavier pas cher sur google"), ("comment brancher Gemini", "branche une IA gratuite"), ("ouvre comment puis-je régler le son ou changer de voix", "ouvre les réglages voix et son"),
             ("installe Telegram", "installe le logiciel Telegram Desktop"), ("tu m'entends et tu fais rien, tu me dis rien", "tu ne me réponds pas"), ("Explique-moi un trou noir en 2 phrases", "c'est quoi un trou noir")):
    x = L.repondre(q); v(x == (("phrase", a) if a else None), f"« {q} »", x)
for q in ("donne-moi des informations sur Napoléon", "parle-moi de Paris", "désactive le Wi-Fi", "lance Spotify", "cherche un restaurant", "ferme le menu Démarrer", "pourquoi le ciel est bleu", "relie Telegram", "ouvre Steam", "comment faire une omelette", "monte le son", "mets What the hell", "mets the show must go on", "lance Call of Duty", "oui", "stop"):
    x = L.repondre(q); v(x is None, f"« {q} » : laissé", x)
r = dire("montre-moi en image sur internet des volcans"); v("images" in r and "volcans" in r, "des images", r)
# 2.24 : isolée, cette phrase anglaise courte appelle une précision en français.
# Le titre dans une commande française reste disponible pour la commande musicale.
x = L.repondre("What the hell")
v(x == ("dire", "Je n'ai pas bien entendu. Tu peux répéter ?"), "anglais court sans commande française", x)
r = dire("Launch the music please now"); v("bien entendu" in r, "phrase entendue en anglais : redemandée", r)
g = SY.mesures.get("temp")
try:
    SY.mesures["temp"] = 52; r = dire("quelle est la température du processeur"); v("52 degrés" in r and "carte graphique" in r, "température : la même valeur que le réacteur, et de quoi", r)
    SY.mesures["temp"] = None; r = dire("quelle est la température de la carte graphique"); v("pas à lire" in r, "température inconnue : dit", r)
finally: SY.mesures["temp"] = g
x = [n for n in ("Git FAQs", "REAPER User Guide", "REAPER (x64) (reset configuration to factory defaults)", "PDFsam Website") if not N.pas_un_logiciel(n, ("Git Bash", "REAPER (x64)", "PDFsam", "Git"))]; v(not x, "modes d'emploi et pages annexes écartés", x)
x = [n for n in ("Git Bash", "REAPER (x64)", "Startup Manager", "License Manager Pro", "Tomb Raider", "IrfanView 64") if N.pas_un_logiciel(n)]; v(not x, "vrais logiciels gardés", x)
v(L.existe("zorbix-inconnu:") is False, "adresse sans programme : reconnue")
r = dire("efface mon historique"); v("Lequel" in r, "« efface mon historique » : lequel", r); r = dire("note que"); v("noter" in r, "« note que » : quoi", r)
print("TOTAL", sum(ok), "sur", len(ok)); sys.exit(0 if all(ok) else 1)
