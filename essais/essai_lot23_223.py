# -*- coding: utf-8 -*-
"""2.23, lot 23 : premier jour et questions au calme (2, 231), icône (123), guides (220), barre des tâches (232), fermer par le programme (300, 320), déjà en route (378), assistants (325, 337), désinstallation (388, 389), installateur (1, 390). Bac à sable, rien ne s'ouvre."""
import contextlib, datetime, io, os, re, struct, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_accueil as AC, jarvis_accueil_calme as Q, jarvis_config, jarvis_fenetres as F, jarvis_theme_fenetre as TF, jarvis_assistants as AS, jarvis_desinstaller as DE
ok = []
def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK   " if cond else "NON  ", nom, "" if cond else f"| {str(detail)[:300]}")
def muet(f, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()): return f(*a, **k)
lire = lambda f: open(os.path.join(bac.SOURCE, f), encoding="utf-8-sig").read()

# --- 2, 231
A = datetime.date(2026, 12, 25); v(Q.jours_depuis_premiers_pas({"premiers_pas": "2026-12-22"}, A) == 3 and Q.jours_depuis_premiers_pas({}, A) is None, "jours depuis « Premiers pas »")
auj, avant = time.strftime("%Y-%m-%d"), (datetime.date.today() - datetime.timedelta(days=5)).isoformat()
etat = {}; AC._lire = lambda: dict(etat); AC._ecrire = lambda d: (etat.clear(), etat.update(d))
etat.update(nouveau=True); v(Q.premier_jour(), "« Premiers pas » pas encore vu : premier jour"); etat.update(premiers_pas=auj); v(Q.premier_jour(), "vu aujourd'hui : premier jour"); etat.update(premiers_pas=avant); v(not Q.premier_jour(), "vu il y a cinq jours : plus le premier jour")
class Rap:
    a_poser, accord = True, False
    questionnaire_a_proposer = staticmethod(lambda: Rap.a_poser); a_demander = staticmethod(lambda: Rap.accord)
class Ui:
    _questionnaire_session = {"vu": False}; ouvertes = 0; comptes = 0
    @staticmethod
    def apres_demande(): Ui.comptes += 1; Ui.ouvertes += not Ui._questionnaire_session["vu"]
    @staticmethod
    def ouvrir_questionnaire(): Ui.ouvertes += 1
vrai_calme = Q.calme; Q.calme = lambda: False; v(Q.apres_echange(Ui, Rap, attente=0.05), "questions : on attend un moment calme"); time.sleep(0.4); v(Ui.ouvertes == 0 and Ui.comptes == 1, "occupé : rien ne s'ouvre, le compteur avance", (Ui.ouvertes, Ui.comptes))
Q.calme = lambda: True; time.sleep(0.4); v(Ui.ouvertes == 1 and etat.get("questions_vues"), "moment calme : ouvert une fois, noté", (Ui.ouvertes, etat)); Q._session["lancee"] = False; v(not Q.apres_echange(Ui, Rap, attente=0.05), "ensuite : plus jamais tout seul")
etat.pop("questions_vues"); etat.update(premiers_pas=auj); v(not Q.questions_possibles(Rap), "le premier jour : jamais"); etat.update(premiers_pas=avant); Rap.accord = True; v(not Q.questions_possibles(Rap), "accord des rapports pas encore donné : jamais"); Rap.accord = False
import jarvis_affichage as AF
AF._mode_jeu_actif = lambda: False; AF.plein_ecran = lambda soi=None: False; Q._repos = lambda: 200; Q._son_en_cours = lambda: False; Q._titre_devant = lambda: "Bloc-notes"; v(vrai_calme(), "calme : oui")
for nom, f in (("jeu", lambda: setattr(AF, "_mode_jeu_actif", lambda: True)), ("vidéo", lambda: (setattr(AF, "_mode_jeu_actif", lambda: False), setattr(Q, "_titre_devant", lambda: "Bohemian - YouTube"))), ("son", lambda: (setattr(Q, "_titre_devant", lambda: "Bureau"), setattr(Q, "_son_en_cours", lambda: True))), ("clavier", lambda: (setattr(Q, "_son_en_cours", lambda: False), setattr(Q, "_repos", lambda: 3)))):
    f(); v(not vrai_calme(), f"calme : non ({nom})")
import jarvis_discord; inv = []; jarvis_discord.ouvrir = lambda: inv.append(1); rep = jarvis_config.chemin("invitation_discord.flag"); open(rep, "w").write("1"); Q.calme = lambda: True
etat.update(premiers_pas=auj); v(not Q.invitation_du_lendemain(0.05), "invitation : pas le premier jour"); etat.update(premiers_pas=avant); Q.invitation_du_lendemain(0.05); time.sleep(0.5); v(inv == [1] and not os.path.exists(rep), "le lendemain : une fois", inv); v(not Q.invitation_du_lendemain(0.05), "puis plus jamais")

# --- 300, 320, 378 : un vrai petit fichier .lnk fabriqué
def lnk(p, cible):
    b = cible.encode("mbcs") + b"\0"; info = struct.pack("<7I", 28 + len(b), 28, 1, 0, 28, 0, 0) + b
    open(p, "wb").write(b"L\0\0\0" + b"\0" * 16 + struct.pack("<I", 2) + b"\0" * 52 + info)
P = os.path.join(bac.DOSSIER, "code.lnk"); lnk(P, r"C:\Faux\Microsoft VS Code\Code.exe"); v(F.cible_du_raccourci(P) == "code", "programme lu dans le raccourci", F.cible_du_raccourci(P)); v(F.cible_du_raccourci(os.path.join(bac.DOSSIER, "absent.lnk")) == "", "raccourci absent : rien")
c._menu_demarrer = lambda rafraichir=False: {"visual studio code": ("Visual Studio Code", P), "greenshot": ("Greenshot", P)}
F.fenetres = lambda: [(1, "Bienvenue - projet [Administrator]", "Code"), (2, "Windows PowerShell", "WindowsTerminal"), (3, "Sans titre – Bloc-notes", "Notepad")]
F._programme = lambda h: {1: "Code", 2: "WindowsTerminal", 3: "Notepad"}.get(h); F._texte = lambda h: {1: "Bienvenue - projet [Administrator]", 2: "Windows PowerShell", 3: "Sans titre – Bloc-notes"}.get(h, ""); F.active = lambda: None
v(F.trouver("visual studio code", F.SEUIL_FERMER) == 1, "« ferme Visual Studio Code » : sa fenêtre", F.trouver("visual studio code", F.SEUIL_FERMER)); v(F.trouver("terminal", F.SEUIL_FERMER) == 2, "« ferme le terminal » : sa fenêtre")
F.fenetres = lambda: [(3, "Sans titre – Bloc-notes", "Notepad")]; v(F.trouver("visual studio code", F.SEUIL_FERMER) is None, "vraiment fermé : rien de visé")
c._programme_en_route = lambda n: True; x = muet(c._commande_fermer_absent, "ferme visual studio code"); v("près de l'horloge" in x, "en route sans fenêtre : dit", x); c._programme_en_route = lambda n: False; x = muet(c._commande_fermer_absent, "ferme visual studio code"); v("n'est pas ouvert" in x, "pas en route : comme avant", x)
c._programme_en_route = lambda n: n == "greenshot"; lances = []; os.startfile = lambda p, *a: lances.append(p); x = muet(c.commande_instantanee, ["ouvre greenshot"]); v("déjà en route" in str(x) and not lances, "Greenshot déjà en route : pas relancé", (x, lances))

# --- 325, 337
AS.charger = lambda: {"comptes": [{"id": 1, "cle": "x", "actif": False}], "consentement": True}; AS._utilisables = lambda d=None: []; AS.nom_affiche = lambda k: "Google Gemini"
x = AS.pourquoi_indisponible(); v("pas compris" in x and "Gemini" not in x, "assistant coupé exprès : pas répété", x)
x = muet(AS.consigne); v("Ne commence jamais" in x and "je ne suis pas sûr" in x, "consigne : pas d'assurance quand ce n'est pas sûr")

# --- 123, 220, 232, 258
import ctypes
p = ctypes.c_wchar_p(); ctypes.windll.shell32.GetCurrentProcessExplicitAppUserModelID(ctypes.byref(p)); v(p.value == "TonyNio.Jarvis2", "nom donné à Windows", p.value)
class Fen:
    def __init__(s, e, l, h): s.e, s.l, s.h = e, l, h
    def winfo_fpixels(s, x): return 96 * s.e
    def winfo_screenwidth(s): return s.l
    def winfo_screenheight(s): return s.h
v([TF.taille(Fen(*x), 660, 560) for x in ((1, 1920, 1080), (1.75, 3840, 2160), (2, 1366, 768))] == [(660, 560), (1155, 980), (1306, 668)], "guides à l'échelle, jamais plus grands que l'écran")
v("info.rcWork" in lire("jarvis_affichage.py") and "_fermer_menu_demarrer()" in lire("jarvis_affichage.py"), "zone libre et menu Démarrer branchés")

# --- 388, 389, 1, 390
t = tempfile.gettempdir(); f = os.path.join(t, "Jarvis - prochain rapport.json"); etait = os.path.exists(f)
if not etait: open(f, "w").write("{}")
v(f in DE.traces_diverses(), "copie du prochain rapport : retirée à la désinstallation")
if not etait: os.remove(f)
s = lire("jarvis_desinstaller.py"); v("$w.Quit()" in s and "dossier vide" in s, "désinstallation : fenêtre de l'explorateur, dossier vide")
INSTALLATEUR = os.path.join(bac.SOURCE, "installateur", "Installer-Jarvis.bat")      # corps.ps1 n'est pas publié : le .bat le contient
if os.environ.get("JARVIS_CONTROLE_DOSSIER_INSTALLE") == "1" and not os.path.isfile(INSTALLATEUR):
    print("SAUTÉ dans un dossier installé : textes de l'installateur, absent d'une installation ; vérifiés sur la publication")
else:
    i = open(INSTALLATEUR, "rb").read().split(b"#==JARVIS-POWERSHELL==#", 1)[1].decode("utf-8"); v("Patienter-Longtemps $p" in i and i.count("Retirer-Raccourci-Obsidian") == 3 and "'jarvis_discord.py'" not in i and "invitation_discord.flag" in i, "installateur : attente visible, raccourci, invitation au lendemain")
print(f"{sum(ok)}/{len(ok)}")
sys.exit(0 if all(ok) else 1)
