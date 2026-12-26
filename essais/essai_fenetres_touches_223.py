# -*- coding: utf-8 -*-
"""2.23 : la touche vers la bonne fenêtre, et « fermé » seulement si c'est vrai (n° 8, 87, 90, 98, 160, 294, 316, 372).
Fausses fenêtres : aucune touche, aucune fermeture réelle."""
import contextlib, io, os, re, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="fent_")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_fenetres as F, jarvis_pratique as P, jarvis_web as W, subprocess
BONS = RATES = 0


def note(ok, quoi, detail=""):
    global BONS, RATES
    BONS, RATES = BONS + bool(ok), RATES + (not ok)
    if not ok:
        print("NON  " + quoi, "|", str(detail)[:260])


ECRAN, ENVOIS, FERMEES = {"w": [], "devant": 0, "marche": True, "plein": False, "f11": False}, [], []


class U:                                   # le faux Windows
    def GetForegroundWindow(self): return ECRAN["devant"]
    def IsIconic(self, h): return 0
    def IsWindow(self, h): return any(w[0] == h for w in ECRAN["w"])
    def IsWindowVisible(self, h): return self.IsWindow(h)
    def SetForegroundWindow(self, h): ECRAN["devant"] = h; return 1
    def ShowWindow(self, *a): return 1
    def PostMessageW(self, h, *a): FERMEES.append(h); ECRAN["w"] = [w for w in ECRAN["w"] if w[0] != h]; return 1
    def keybd_event(self, code, a, sens, b):
        if sens == 0:
            ENVOIS.append(code)
            if code == 0x7A: ECRAN["plein"] = False
            if code == 0x1B and not ECRAN["f11"]: ECRAN["plein"] = False


F.user32 = U()
F._CONTROLES[F.fermer] = lambda h, *a: not F.user32.IsWindow(h)
F.fenetres = lambda: [w for w in ECRAN["w"] if w[2] is not None]
F._texte = lambda h: next((t for x, t, _ in ECRAN["w"] if x == h), "")
F._programme = lambda h: next((p for x, _, p in ECRAN["w"] if x == h), "")
F._visible = lambda h: True
F._couvre_ecran = lambda h: ECRAN["plein"]
F._constate_windows = lambda verifie, attente=0: bool(verifie())
P._premiere_fenetre = lambda: ECRAN["devant"]
W._programme_actif = lambda: (F._programme(ECRAN["devant"]) or "").lower()


def touches(*codes, repetitions=1):
    ENVOIS.append((F._programme(ECRAN["devant"]), codes))
    if ECRAN["marche"] and codes[-1] in (0x54, 0x57, 0x09):
        ECRAN["w"] = [(h, t + " bis" if h == ECRAN["devant"] else t, p) for h, t, p in ECRAN["w"]]
    return 2 * len(codes)


P.touches = touches
P._plus_tard = lambda *codes, repetitions=1: touches(*codes)
W.lancer_navigateur = lambda *a, programme=None: ENVOIS.append("navigateur lancé") or "Chrome"
A_TUER = []
subprocess.run = lambda args, *a, **k: (A_TUER.append(args[-1]) if args[0] == "taskkill" else None, bac._Fini())[1]


def dire(p, fenetres, devant=None, marche=True, plein=False, f11=False):
    c._annuler_confirmation(); c._derniere_locale.update(texte="", quand=0.0)
    del ENVOIS[:], FERMEES[:], A_TUER[:]
    ECRAN.update(w=[(i + 1, t, pr) for i, (t, pr) in enumerate(fenetres)], devant=(devant or 1), marche=marche, plein=plein, f11=f11)
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([p], annoncer=lambda *a, **k: None))


CH, WO, JA, NP = ("Lyon - Google Chrome", "chrome"), ("Lettre - Word", "winword"), ("Jarvis", None), ("Sans titre - Bloc-notes", "Notepad")
# 1. onglets
for p, f, vers in (("ferme l'onglet", [CH], "chrome"), ("nouvel onglet", [CH], "chrome"), ("onglet suivant", [CH], "chrome"), ("actualise la page", [CH], "chrome"), ("ferme l'onglet", [JA, CH], "chrome"), ("nouvel onglet", [JA, CH], "chrome"),
                   ("nouvel onglet", [WO, CH], "chrome"), ("nouvel onglet", [NP], "Notepad"), ("copie", [NP], "Notepad"), ("colle", [WO], "winword"), ("enregistre", [WO], "winword"), ("zoom avant", [CH], "chrome"), ("sélectionne tout", [NP], "Notepad")):
    r = dire(p, f); e = [x[0] for x in ENVOIS if isinstance(x, tuple)]
    note(e == [vers], f"{p} vers {vers} ({f[0][0]} devant)", (r, ENVOIS))
for p, f in (("ferme l'onglet", [NP]), ("ferme l'onglet", [WO, CH]), ("ferme l'onglet", [JA, WO]), ("ferme l'onglet", [JA]), ("actualise la page", [WO]), ("onglet suivant", [("film", "vlc")]), ("colle", [JA, WO]), ("enregistre", [JA, WO])):
    r = dire(p, f); note(not ENVOIS and r != "None" and not re.search(r"\bfermé\.|Collé|Enregistré\.", r), f"{p} : rien envoyé ({f[0][0]} devant)", (r, ENVOIS))
r = dire("nouvel onglet", [WO]); note("navigateur lancé" in ENVOIS and "ouvre Chrome" in r, "nouvel onglet sans navigateur : il est ouvert", (r, ENVOIS))
note(dire("ferme l'onglet", [CH]).endswith("Onglet fermé."), "constaté : « Onglet fermé »", dire("ferme l'onglet", [CH]))
note("aucun changement" in dire("ferme l'onglet", [CH], marche=False), "pas constaté : c'est dit", dire("ferme l'onglet", [CH], marche=False))
note("enregistré" not in dire("enregistre", [WO]).lower() and "demandé" in dire("enregistre", [WO]), "« enregistre » : ce qui est demandé, pas « Enregistré »", dire("enregistre", [WO]))

# 2. fermer le bon logiciel
PN, PAGE, TERRE, JEU = ("Sans titre - Paint.NET v5.2.1", "paintdotnet"), ("Paint.NET - Vivaldi", "vivaldi"), ("Google Earth Pro", "googleearth"), ("Ma bibliothèque - Zotero", "zotero")
for p, f, ferme in (("ferme Paint.NET", [PN, PAGE], [1]), ("ferme Paint.NET", [PAGE, PN], [2]), ("ferme Google Earth", [TERRE, CH], [1]), ("ferme Google Earth Pro", [CH, TERRE], [2]), ("ferme Zotero", [CH, ("Zotero | Accueil - Vivaldi", "vivaldi"), JEU], [3]), ("ferme la fenêtre", [JA, NP], [2]), ("ferme la fenêtre", [NP], [1])):
    r = dire(p, f); note(FERMEES == ferme and not A_TUER, p + f" ({[x[0] for x in f]})", (r, FERMEES, A_TUER))
r = dire("ferme Google Earth", [CH]); note(not FERMEES and not A_TUER, "Google Earth pas ouvert : le navigateur ne bouge pas", (r, FERMEES, A_TUER))
r = dire("ferme Paint.NET", [PAGE]); note(not FERMEES and not A_TUER, "une page Paint.NET : jamais tout le navigateur", (r, FERMEES, A_TUER))
for p, prog in (("ferme Chrome", "chrome.exe"), ("ferme Google Chrome", "chrome.exe"), ("ferme la calculatrice", "CalculatorApp.exe"), ("ferme le bloc-notes", "notepad.exe"), ("ferme les paramètres", "SystemSettings.exe"), ("ferme le gestionnaire des tâches", "Taskmgr.exe")):
    r = dire(p, [WO, CH] if "hrome" in p else [WO]); note(("tous ses onglets ?" in r and not A_TUER and not FERMEES) if "hrome" in p else A_TUER == [prog] and "erm" in r, p, (r, A_TUER, FERMEES))
r = dire("ferme la calculatrice", [("Calculatrice", "ApplicationFrameHost"), CH]); note(FERMEES == [1] and "Je ferme" in r, "calculatrice restée ouverte : sa fenêtre est fermée", (r, FERMEES))

# 3. plein écran
r = dire("quitte le plein écran", [CH], plein=True, f11=True); note(ENVOIS == [0x1B, 0x7A] and "plus en plein écran" in r, "mis par F11 : F11 en sort", (r, ENVOIS))
r = dire("quitte le plein écran", [CH], plein=True); note(ENVOIS == [0x1B] and "plus en plein écran" in r, "vidéo : Échap suffit", (r, ENVOIS))
print(f"TOTAL {BONS} sur {BONS + RATES}")
sys.exit(1 if RATES else 0)
