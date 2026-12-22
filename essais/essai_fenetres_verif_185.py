"""Essai 1.85 : les commandes de fenetres disent fait / non verifie / echec selon ce que Jarvis constate vraiment."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_fenetres as F

echecs = []


def verifier(nom, ok):
    print(("OK   " if ok else "ECHEC"), nom)
    if not ok:
        echecs.append(nom)


class FauxUser32:
    """Une seule fenetre factice : on choisit ce que Windows lui fait vraiment."""
    def __init__(self):
        self.zoomed = self.icone = False
        self.existe = True
        self.devant = 0
        self.largeur = 1200
        self.panne = False
        self.rien_ne_marche = False

    def _c(self):
        if self.panne:
            raise OSError("Windows ne repond pas")

    def IsZoomed(self, h): self._c(); return self.zoomed
    def IsIconic(self, h): self._c(); return self.icone
    def IsWindow(self, h): self._c(); return self.existe
    def IsWindowVisible(self, h): self._c(); return self.existe   # 2.20 : une fenêtre qui existe est affichée (pas rangée près de l'horloge)
    def GetForegroundWindow(self): self._c(); return self.devant
    def ShowWindow(self, h, c):
        if self.rien_ne_marche:
            return 0
        if c == 3: self.zoomed, self.icone = True, False
        elif c == 6: self.icone = True
        elif c == 9: self.zoomed = self.icone = False
        return 1
    def PostMessageW(self, h, m, a, b):
        if not self.rien_ne_marche:
            self.existe = False
        return 1
    def SetForegroundWindow(self, h):
        if not self.rien_ne_marche:
            self.devant = h
    def SystemParametersInfoW(self, a, b, rect, c):
        import ctypes
        r = ctypes.cast(rect, ctypes.POINTER(ctypes.wintypes.RECT)).contents if hasattr(rect, "_obj") is False else rect._obj
        r.left, r.top, r.right, r.bottom = 0, 0, 1920, 1040
        return 1
    def GetWindowRect(self, h, rect):
        r = rect._obj
        r.left, r.top, r.right, r.bottom = 0, 0, self.largeur, 1040
        return 1
    def SetWindowPos(self, h, a, x, y, l, hh, f):
        if not self.rien_ne_marche:
            self.largeur = l


faux = FauxUser32()
F.user32 = faux
F._touche = lambda *a, **k: None
H = 4242

# 1) l'action marche : la phrase d'origine
F.agrandir(H); verifier("agrandir ok -> phrase d'origine", F.verifier_action(F.agrandir, H, "Chrome", "J'agrandis Chrome.") == "J'agrandis Chrome.")
F.reduire(H); verifier("reduire ok", F.verifier_action(F.reduire, H, "Chrome", "Je reduis Chrome.") == "Je reduis Chrome.")
F.restaurer(H); verifier("restaurer ok", F.verifier_action(F.restaurer, H, "Chrome", "C'est fait pour Chrome.") == "C'est fait pour Chrome.")
F.fermer(H); verifier("fermer ok", F.verifier_action(F.fermer, H, "Chrome", "Je ferme Chrome.") == "Je ferme Chrome.")
faux.existe = True; faux.largeur = 1920
F.placer(H, "gauche"); verifier("placer ok", F.verifier_action(F.placer, H, "Chrome", "C'est fait.", "gauche") == "C'est fait.")

# 2) l'action ne change rien : echec clair, jamais « c'est fait »
faux.rien_ne_marche = True; faux.zoomed = faux.icone = False; faux.existe = True; faux.largeur = 1920
r = F.verifier_action(F.agrandir, H, "Chrome", "J'agrandis Chrome.")
verifier("agrandir sans effet -> echec dit", "n'a pas changé" in r and "J'agrandis" not in r)
r = F.verifier_action(F.fermer, H, "Word", "Je ferme Word.")
verifier("fermer refuse (enregistrer ?) -> encore ouverte", "encore ouverte" in r and "enregistrer" in r)
r = F.verifier_action(F.placer, H, "Chrome", "C'est fait.", "gauche")
verifier("placer sans effet -> echec dit", "n'a pas changé" in r)

# 3) impossible de regarder : la phrase validee
faux.panne = True
r = F.verifier_action(F.agrandir, H, "Chrome", "J'agrandis Chrome.")
verifier("Windows ne repond pas -> « je ne peux pas le confirmer »", r == "Je l'ai lancé, mais je ne peux pas le confirmer.")
faux.panne = False

# 4) une action sans controle garde sa phrase
verifier("action sans controle : phrase d'origine", F.verifier_action(len, H, "x", "OK.") == "OK.")

# 5) deplacer sur l'autre ecran : on regarde sur quel ecran la fenetre est vraiment
ecran_reel = {"v": 1}
F._ecran_de = lambda h: ecran_reel["v"]
ecran_reel["v"] = 2                       # l'ecran a change : confirme
r = F.verifier_action(F.vers_autre_ecran, H, "Chrome", "C'est fait, Chrome est sur l'autre ecran.", 1)
verifier("autre ecran confirme", r == "C'est fait, Chrome est sur l'autre ecran.")
ecran_reel["v"] = 1                       # toujours le meme ecran : echec dit
r = F.verifier_action(F.vers_autre_ecran, H, "Chrome", "C'est fait, Chrome est sur l'autre ecran.", 1)
verifier("autre ecran sans effet -> echec dit", "n'a pas chang" in r)

# 6) bureau et fenetre suivante : controles (plan 1.85, chantier 11)
F._touche = lambda *a: None
devant = {"h": 100, "classe": "Chrome_WidgetWin_1"}
F._premier_plan = lambda: devant["h"]
F._classe = F._classe_verifiee = lambda h: devant["classe"]
F.afficher_bureau = lambda: devant.update(classe="WorkerW")
verifier("bureau affiche -> confirme", F.commande("affiche le bureau") == "Voilà le bureau.")
devant["classe"] = "Chrome_WidgetWin_1"
F.afficher_bureau = lambda: None
r = F.commande("affiche le bureau")
verifier("bureau pas affiche -> echec dit", "ne s'est pas affich" in r)
def panne_classe(h):
    raise OSError("x")
F._classe = F._classe_verifiee = panne_classe
verifier("bureau illisible -> je ne peux pas le confirmer", F.commande("montre le bureau") == F.PHRASE_NON_VERIFIE)
F.fenetre_precedente = lambda: devant.update(h=200)
verifier("fenetre suivante -> confirme", F.commande("change de fenêtre") == "C'est fait.")
F.fenetre_precedente = lambda: None
r = F.commande("fenêtre suivante")
verifier("fenetre suivante sans effet -> echec dit", "n'a pas chang" in r)
def panne_devant():
    raise OSError("x")
F._premier_plan = panne_devant
verifier("fenetre suivante illisible -> je ne peux pas le confirmer", F.commande("autre fenêtre") == F.PHRASE_NON_VERIFIE)

print("RESULTAT :", "tout est bon" if not echecs else f"{len(echecs)} echec(s)")
sys.exit(1 if echecs else 0)
