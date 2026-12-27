# -*- coding: utf-8 -*-
"""2.24 : débranchement à chaud. Les fenêtres Jarvis restées sur un écran retiré (ou réduites par Windows en -32000)
reviennent sur un écran branché, sans focus, sans boucle, et sans toucher à ce que l'utilisateur a choisi.
Tout est simulé : faux user32 (écrans et fenêtres), fausse horloge. Le code éprouvé est le vrai : jarvis_placement importé,
Affichage._premier_plan / _retour_ecran et jarvis_reglages_ui._veiller_ecran extraits du source. Aucune vraie fenêtre.
Un, deux et trois écrans, coordonnées négatives, paysage et portrait. Python 3.12 ou plus, sous Windows (ctypes.WINFUNCTYPE).
    essai_retour_ecran_224.py [dossier du code]"""
import ast, ctypes, ctypes.wintypes, os, sys, time, types
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
import jarvis_placement as P                     # noqa: E402  (que la bibliothèque standard)

bons, rates = [], []


def ok(quoi, test):
    try:
        r = test()
        vrai, detail = r if isinstance(r, tuple) else (r, "")
    except Exception as e:
        vrai, detail = False, f"{type(e).__name__} : {e}"
    (bons if vrai else rates).append(quoi)
    print("  ok   " if vrai else "  NON  ", quoi, "" if vrai else f"| {detail}")


# ---------- Écrans : (zone, zone de travail, principal) ----------
PRINC = ((0, 0, 1920, 1080), (0, 0, 1920, 1040), True)                    # paysage, barre des tâches en bas
GAUCHE = ((-1920, 0, 0, 1080), (-1920, 0, 0, 1040), False)                # secondaire à gauche, paysage (le rapport)
GAUCHE_PORTRAIT = ((-1080, -180, 0, 1740), (-1080, -180, 0, 1700), False)
DROITE = ((1920, 0, 3840, 1080), (1920, 0, 3840, 1040), False)
HAUT = ((0, -1080, 1920, 0), (0, -1080, 1920, 0), False)
PORTRAIT = ((0, 0, 1080, 1920), (0, 0, 1080, 1880), True)                 # le principal tourné en portrait
REACTEUR, REGLAGES, AUTRE = 101, 202, 303
R0 = (-1500, 500, -1100, 950)                    # réacteur 400 x 450 sur l'écran de gauche
G0 = (-1800, 100, -800, 780)                     # Réglages 1000 x 680 sur l'écran de gauche
TOUTES = (("reacteur", REACTEUR), ("reglages", REGLAGES), ("autre", AUTRE))
_PERMISES = {"IsWindow", "IsWindowVisible", "IsIconic", "IsZoomed", "GetWindowRect", "MonitorFromRect", "GetSystemMetrics",
             "GetDpiForWindow", "GetAsyncKeyState", "GetWindowThreadProcessId", "GetGUIThreadInfo", "EnumDisplayMonitors",
             "GetMonitorInfoW", "SetWindowPos", "ShowWindow"}


class Fonction:
    """Une fonction de user32 simulée (on peut lui poser argtypes et restype, comme à une vraie)."""
    def __init__(self, f):
        self.f = f

    def __call__(self, *a):
        return self.f(*a)


def _poser_rect(r, valeurs):
    r.left, r.top, r.right, r.bottom = valeurs


class Windows:
    """Faux user32 : il répond comme Windows (écrans, fenêtres, -32000 pour une fenêtre réduite) et ne décide rien pour
    Jarvis. Toute fonction hors de la liste permise (SetForegroundWindow, SetFocus…) est notée comme interdite."""

    def __init__(self, ecrans, dpi=96):
        self.ecrans, self.dpi, self.fen = list(ecrans), dpi, {}
        self.appels, self.interdits = [], []
        self.bouton, self.drapeaux_gui, self.inerte = False, 0, False

    def __getattr__(self, nom):
        if nom.startswith("_"):
            raise AttributeError(nom)
        m = getattr(type(self), "w_" + nom, None)
        if m is None or nom not in _PERMISES:
            f = Fonction(lambda *a, nom=nom: self.interdits.append(nom) or 0)
        else:
            f = Fonction(lambda *a, m=m, nom=nom: (self.appels.append((nom, a)), m(self, *a))[1])
        self.__dict__[nom] = f
        return f

    # --- le monde ---
    def fenetre(self, h, rect, **etat):
        self.fen[h] = dict(rect=rect, visible=True, reduite=False, agrandie=False, **etat)

    def retirer(self, ecran, reduire=()):
        """L'écran est débranché. Comme dans le rapport : Windows réduit les Réglages, le réacteur reste où il était."""
        self.ecrans.remove(ecran)
        for h in reduire:
            self.fen[h]["reduite"] = True

    def rect(self, h):
        return self.fen[h]["rect"]

    def vue(self, h):
        f = self.fen[h]
        return f["visible"] and not f["reduite"] and any(dans(f["rect"], z) for z, _t, _p in self.ecrans)

    def mouvements(self, h=None):
        return [(n, a) for n, a in self.appels if n in ("SetWindowPos", "ShowWindow") and (h is None or a[0] == h)]

    def compte(self, nom):
        return sum(1 for n, _a in self.appels if n == nom)

    # --- user32 ---
    def w_IsWindow(self, h):
        return int(h in self.fen)

    def w_IsWindowVisible(self, h):
        return int(self.fen[h]["visible"])

    def w_IsIconic(self, h):
        return int(self.fen[h]["reduite"])

    def w_IsZoomed(self, h):
        return int(self.fen[h]["agrandie"])

    def w_GetWindowRect(self, h, ref):
        if h not in self.fen:
            return 0
        f = self.fen[h]
        _poser_rect(ref._obj, (-32000, -32000, -31840, -31972) if f["reduite"] else f["rect"])
        return 1

    def w_MonitorFromRect(self, ref, drapeaux):
        o = ref._obj
        r = (o.left, o.top, o.right, o.bottom)
        aires = [max(0, min(r[2], z[2]) - max(r[0], z[0])) * max(0, min(r[3], z[3]) - max(r[1], z[1]))
                 for z, _t, _p in self.ecrans]
        if aires and max(aires) > 0:
            return aires.index(max(aires)) + 1
        return 0 if drapeaux == 0 else next((i + 1 for i, e in enumerate(self.ecrans) if e[2]), 0)

    def w_GetSystemMetrics(self, i):
        if not self.ecrans:
            return 0
        g = min(z[0] for z, _t, _p in self.ecrans)
        h = min(z[1] for z, _t, _p in self.ecrans)
        d = max(z[2] for z, _t, _p in self.ecrans)
        b = max(z[3] for z, _t, _p in self.ecrans)
        return {80: len(self.ecrans), 76: g, 77: h, 78: d - g, 79: b - h}.get(i, 0)

    def w_GetDpiForWindow(self, h):
        return self.dpi

    def w_GetAsyncKeyState(self, touche):
        return -32768 if (touche == 1 and self.bouton) else 0

    def w_GetWindowThreadProcessId(self, h, p):
        return 7

    def w_GetGUIThreadInfo(self, fil, ref):
        o = ref._obj
        setattr(o, o._fields_[1][0], self.drapeaux_gui)      # GUITHREADINFO.flags (2e champ)
        return 1

    def w_EnumDisplayMonitors(self, dc, zone, rappel, donnee):
        ordre = sorted(range(len(self.ecrans)), key=lambda i: not self.ecrans[i][2])   # le principal d'abord, comme Windows
        for i in ordre:
            rappel(i + 1, None, None, 0)
        return 1

    def w_GetMonitorInfoW(self, m, ref):
        o = ref._obj
        zone, travail, principal = self.ecrans[m - 1]
        _poser_rect(getattr(o, o._fields_[1][0]), zone)       # MONITORINFO.rcMonitor
        _poser_rect(getattr(o, o._fields_[2][0]), travail)    # MONITORINFO.rcWork
        setattr(o, o._fields_[3][0], 1 if principal else 0)   # MONITORINFO.dwFlags
        return 1

    def w_SetWindowPos(self, h, apres, x, y, cx, cy, drapeaux):
        if not self.inerte and h in self.fen:
            g, t, d, b = self.fen[h]["rect"]
            self.fen[h]["rect"] = (x, y, x + d - g, y + b - t)
        return 1

    def w_ShowWindow(self, h, commande):
        if commande == 4 and self.fen[h]["reduite"]:          # SW_SHOWNOACTIVATE : sa place d'avant, même hors écran
            self.fen[h]["reduite"] = False
        return 1


def dans(r, z):
    return z[0] <= r[0] and z[1] <= r[1] and r[2] <= z[2] and r[3] <= z[3]


class H:
    t = 5000.0


P.time = types.SimpleNamespace(monotonic=lambda: H.t)          # fausse horloge pour le module éprouvé


def monde(ecrans, fenetres, dpi=96):
    w = Windows(ecrans, dpi)
    for h, rect in fenetres.items():
        w.fenetre(h, rect)
    P._user32 = w
    P._suivis.clear()
    return w


def tourner(w, duree, pas=0.25, cles=TOUTES, jusqua=None, **etat):
    """Les boucles des fenêtres appellent veiller à chaque tour (comme la boucle des Réglages, toutes les 66 à 500 ms).
    Renvoie le temps écoulé quand jusqua() devient vrai (sinon None)."""
    debut, fin = H.t, H.t + duree
    while H.t < fin - 1e-9:
        for cle, h in cles:
            if h in w.fen:
                P.veiller(cle, h, **etat)
        H.t += pas
        if jusqua and jusqua():
            return H.t - debut
    return None


def sobre(w):
    """Jamais de focus, de rang ni de taille : seulement SW_SHOWNOACTIVATE, et SetWindowPos sans taille, rang ni activation."""
    for n, a in w.mouvements():
        if n == "ShowWindow" and a[1] != 4:
            return False, a
        if n == "SetWindowPos" and (a[1] is not None or a[6] != 0x0001 | 0x0004 | 0x0010):
            return False, a
    return not w.interdits, w.interdits


def debranche():
    """Le rapport : réacteur et Réglages sur l'écran de gauche, l'écran est débranché, Windows réduit les Réglages."""
    w = monde([PRINC, GAUCHE], {REACTEUR: R0, REGLAGES: G0})
    tourner(w, 5)
    w.retirer(GAUCHE, reduire=(REGLAGES,))
    duree = tourner(w, 17, jusqua=lambda: w.vue(REACTEUR) and w.vue(REGLAGES))
    return w, duree


# ---------- Deux écrans : le rapport ----------
def rapport():
    w, duree = debranche()
    propre = sobre(w)
    return (duree is not None and duree <= 3.0 and w.rect(REACTEUR) == (420, 500, 820, 950)
            and w.rect(REGLAGES) == (120, 100, 1120, 780) and propre[0]), (duree, w.rect(REACTEUR), w.rect(REGLAGES), propre)


ok("2 écrans, celui de gauche débranché : réacteur et Réglages (réduits en -32000) reviennent en moins de 3 s, "
   "à la même place à proportion, sur l'écran principal", rapport)


def sans_boucle():
    w, _ = debranche()
    avant, lectures = len(w.mouvements()), w.compte("GetWindowRect")
    tourner(w, 60)
    return (len(w.mouvements()) == avant and w.compte("EnumDisplayMonitors") <= 4      # 2 fenêtres x (départ + changement)
            and w.compte("GetWindowRect") - lectures <= 2 * 61), (len(w.mouvements()) - avant, w.compte("EnumDisplayMonitors"))


ok("ensuite plus rien ne bouge, et la liste des écrans n'est pas relue chaque seconde (pas de boucle coûteuse)", sans_boucle)
ok("aucun focus, aucun changement de rang (épinglage) ni de taille", lambda: sobre(debranche()[0]))


def rebranche(deplace=False):
    w, _ = debranche()
    tourner(w, 5)
    if deplace:
        w.fen[REACTEUR]["rect"] = (100, 100, 500, 550)          # déplacé entre-temps (à la voix, à la souris)
    w.ecrans.append(GAUCHE)
    tourner(w, 5)
    return w


ok("écran rebranché (ou rallumé) : chacun retourne à sa place d'avant",
   lambda: (lambda w: (w.rect(REACTEUR) == R0 and w.rect(REGLAGES) == G0 and w.vue(REGLAGES), w.fen))(rebranche()))
ok("rebranché, mais le réacteur a été déplacé entre-temps : il reste où on l'a mis",
   lambda: (lambda w: (w.rect(REACTEUR) == (100, 100, 500, 550) and w.rect(REGLAGES) == G0, w.fen))(rebranche(True)))


# ---------- Ce qui doit être respecté ----------
def reduction_volontaire():
    w = monde([PRINC, GAUCHE], {REACTEUR: R0, REGLAGES: (300, 100, 1300, 780)})
    tourner(w, 5)
    w.fen[REGLAGES]["reduite"] = True                          # réduits par l'utilisateur, sur l'écran principal
    tourner(w, 3)
    w.retirer(GAUCHE)
    tourner(w, 60)
    return not w.mouvements(REGLAGES) and w.fen[REGLAGES]["reduite"] and w.vue(REACTEUR), w.mouvements(REGLAGES)


ok("Réglages réduits volontairement (écran toujours là) : ils restent réduits", reduction_volontaire)


def reduction_ancienne():
    w = monde([PRINC, GAUCHE], {REACTEUR: R0, REGLAGES: G0})
    tourner(w, 5)
    w.fen[REGLAGES]["reduite"] = True                          # réduits par l'utilisateur, sur l'écran de gauche
    tourner(w, 30)
    w.retirer(GAUCHE)
    tourner(w, 60)
    reste = w.fen[REGLAGES]["reduite"] and not w.mouvements(REGLAGES)
    w.fen[REGLAGES]["reduite"] = False                         # l'utilisateur les rouvre : hors écran
    duree = tourner(w, 5, jusqua=lambda: w.vue(REGLAGES))
    show = [a for n, a in w.mouvements(REGLAGES) if n == "ShowWindow"]
    return (reste and duree is not None and duree <= 2.0 and not show and w.rect(REGLAGES) == (120, 100, 1120, 780)), (
        reste, duree, show, w.rect(REGLAGES))


ok("réduits volontairement longtemps avant le retrait : restent réduits ; rouverts plus tard, ils reviennent sur l'écran",
   reduction_ancienne)


def masquee():
    w = monde([PRINC, GAUCHE], {REACTEUR: R0})
    tourner(w, 5)
    w.fen[REACTEUR]["visible"] = False                         # « cache-toi »
    w.retirer(GAUCHE)
    tourner(w, 30)
    intact = w.rect(REACTEUR) == R0 and not w.mouvements()
    w.fen[REACTEUR]["visible"] = True                          # « montre-toi »
    duree = tourner(w, 5, jusqua=lambda: w.vue(REACTEUR))
    return intact and duree is not None and duree <= 2.0, (intact, duree)


ok("fenêtre masquée : jamais touchée ; remontrée, elle revient sur un écran", masquee)


def retenue(**k):
    w = monde([PRINC, GAUCHE], {REACTEUR: R0})
    tourner(w, 5)
    w.bouton, w.drapeaux_gui = k.pop("bouton", False), k.pop("gui", 0)
    w.retirer(GAUCHE)
    tourner(w, 10, **k)
    intact = w.rect(REACTEUR) == R0 and not w.mouvements()
    w.bouton, w.drapeaux_gui = False, 0
    duree = tourner(w, 5, jusqua=lambda: w.vue(REACTEUR))
    return intact and duree is not None and duree <= 2.0, (intact, duree)


for quoi, k in (("jeu ou vidéo en plein écran", dict(plein_ecran=True)), ("« cache-toi »", dict(cachee=True)),
                ("réacteur tenu à la souris (mode de déplacement)", dict(deplacement=True)),
                ("bouton gauche enfoncé", dict(bouton=True)), ("Windows déplace la fenêtre (barre de titre, Alt+Espace)", dict(gui=2))):
    ok("rien ne bouge pendant : " + quoi + " ; repris dès la fin", lambda k=k: retenue(**dict(k)))


def agrandie():
    w = monde([PRINC, GAUCHE], {REGLAGES: (0, 0, 1920, 1040)})
    w.fen[REGLAGES]["agrandie"] = True
    tourner(w, 5)
    w.retirer(GAUCHE)
    w.dpi = 120
    tourner(w, 30)
    return not w.mouvements(), w.mouvements()


ok("fenêtre agrandie : laissée à Windows", agrandie)


def a_cheval(gauche_part):
    """Réglages à cheval sur les deux écrans ; l'écran de gauche est retiré."""
    x = -int(1000 * gauche_part)
    w = monde([GAUCHE, PRINC, DROITE], {REGLAGES: (x, 100, x + 1000, 780)})
    tourner(w, 5)
    w.retirer(GAUCHE)
    tourner(w, 10)
    return w


ok("3 écrans, Réglages à 30 % sur l'écran retiré : ils se voient encore, on n'y touche pas",
   lambda: (lambda w: (not w.mouvements(), w.mouvements()))(a_cheval(0.3)))
ok("3 écrans, Réglages à 80 % sur l'écran retiré : ramenés juste dans l'écran restant (le plus court chemin)",
   lambda: (lambda w: (w.rect(REGLAGES) == (0, 100, 1000, 780), w.rect(REGLAGES)))(a_cheval(0.8)))


def a_la_main():
    """Posé aux trois quarts hors de l'écran à la souris (30 % visible), sans changement d'écran : c'est un choix, il reste."""
    w = monde([PRINC], {REACTEUR: (1800, 300, 2200, 750)})
    tourner(w, 30)
    return not w.mouvements(), w.mouvements()


ok("posé en partie hors de l'écran à la main (écrans inchangés) : laissé tel quel", a_la_main)


# ---------- Un écran ----------
def portrait():
    w = monde([PRINC], {REACTEUR: (1500, 600, 1900, 1050), REGLAGES: (200, 100, 1200, 780)})
    tourner(w, 5)
    w.ecrans = [PORTRAIT]
    duree = tourner(w, 10, jusqua=lambda: w.vue(REACTEUR))
    r = w.rect(REACTEUR)
    return (duree is not None and duree <= 3.0 and dans(r, PORTRAIT[1]) and r[0] > 500
            and w.rect(REGLAGES) == (200, 100, 1200, 780)), (duree, r, w.rect(REGLAGES))


ok("1 écran passé en portrait : le réacteur sorti revient (à droite, à proportion), les Réglages encore visibles restent", portrait)


def dpi():
    w = monde([PRINC], {REACTEUR: (1500, 600, 1900, 1050), AUTRE: (100, 100, 500, 500)})
    tourner(w, 5)
    w.dpi = 120                                                 # DPI seul : tout se voit encore
    tourner(w, 10)
    rien = not w.mouvements()
    w.dpi, w.ecrans = 144, [((0, 0, 1280, 720), (0, 0, 1280, 693), True)]    # 150 % : l'écran « rétrécit »
    duree = tourner(w, 10, jusqua=lambda: w.vue(REACTEUR))
    return rien and duree is not None and dans(w.rect(REACTEUR), (0, 0, 1280, 693)) and w.rect(AUTRE) == (100, 100, 500, 500), (
        rien, duree, w.rect(REACTEUR))


ok("1 écran, DPI changé : rien ne bouge tant que tout se voit ; sortie de l'écran rétréci, la fenêtre y revient", dpi)


# ---------- Trois écrans, coordonnées négatives, orientations différentes ----------
def trois():
    w = monde([GAUCHE_PORTRAIT, PRINC, HAUT], {REACTEUR: (-900, 1200, -500, 1650), REGLAGES: (300, -900, 1300, -220)})
    tourner(w, 5)
    numeros = [e["zone"] for e in P.ecrans()]
    w.retirer(GAUCHE_PORTRAIT)
    d1 = tourner(w, 10, jusqua=lambda: w.vue(REACTEUR))
    reglages_intacts = not w.mouvements(REGLAGES)
    w.retirer(HAUT, reduire=(REGLAGES,))
    d2 = tourner(w, 10, jusqua=lambda: w.vue(REGLAGES))
    return (numeros == [GAUCHE_PORTRAIT[0], HAUT[0], PRINC[0]] and d1 is not None and d1 <= 3.0 and reglages_intacts
            and d2 is not None and d2 <= 3.0 and dans(w.rect(REACTEUR), PRINC[1]) and w.rect(REGLAGES) == (300, 162, 1300, 842)
            and sobre(w)[0]), (numeros, d1, reglages_intacts, d2, w.rect(REACTEUR), w.rect(REGLAGES))


ok("3 écrans (portrait à gauche en négatif, un au-dessus) : retrait de l'un puis de l'autre, chacun revient sur le principal, "
   "l'autre fenêtre n'est pas touchée, numérotation inchangée", trois)


def trois_droite():
    w = monde([GAUCHE, PRINC, DROITE], {REACTEUR: (2500, 300, 2900, 750), REGLAGES: (-1800, 100, -800, 780)})
    tourner(w, 5)
    w.retirer(DROITE)
    tourner(w, 10)
    return (dans(w.rect(REACTEUR), PRINC[1]) and w.rect(REGLAGES) == (-1800, 100, -800, 780)), (w.rect(REACTEUR), w.rect(REGLAGES))


ok("3 écrans : l'écran de droite retiré, le réacteur revient, les Réglages restent sur l'écran de gauche", trois_droite)


# ---------- Veille, écrans qui clignotent ----------
def clignote():
    w = monde([PRINC, GAUCHE], {REACTEUR: R0, REGLAGES: G0})
    tourner(w, 5)
    w.retirer(GAUCHE)
    tourner(w, 0.5)                                             # un contrôle voit l'écran absent...
    w.ecrans.append(GAUCHE)
    tourner(w, 10)
    return not w.mouvements(), w.mouvements()


ok("écran absent une demi-seconde : rien ne bouge (on attend une disposition stable)", clignote)


def veille():
    w = monde([PRINC, GAUCHE], {REACTEUR: R0, REGLAGES: G0})
    tourner(w, 5)
    sauve = list(w.ecrans)
    w.ecrans = []                                               # veille : plus aucun écran pendant 20 s
    tourner(w, 20)
    rien = not w.mouvements()
    w.ecrans = [PRINC]                                          # réveil : le principal revient d'abord...
    tourner(w, 5)
    w.ecrans = sauve                                            # ... l'écran de gauche quelques secondes après
    tourner(w, 5)
    return rien and w.rect(REACTEUR) == R0 and w.rect(REGLAGES) == G0 and sobre(w)[0], (rien, w.fen)


ok("veille (aucun écran) puis réveil en deux temps : rien pendant la veille, chacun retrouve sa place à la fin", veille)


# ---------- Coût et robustesse ----------
def rythme():
    w = monde([PRINC, GAUCHE], {REACTEUR: R0})
    for _ in range(100):
        P.veiller("reacteur", REACTEUR)
    une = w.compte("GetWindowRect") == 1
    tourner(w, 10, pas=0.05, cles=(("reacteur", REACTEUR),))
    return une and w.compte("GetWindowRect") <= 12, w.compte("GetWindowRect")


ok("au plus un contrôle par seconde, même appelé 20 fois par seconde", rythme)


def refus():
    w = monde([PRINC, GAUCHE], {REACTEUR: R0})
    tourner(w, 5)
    w.inerte = True                                             # Windows ne déplace pas la fenêtre
    w.retirer(GAUCHE)
    tourner(w, 120, cles=(("reacteur", REACTEUR),))
    n = len(w.mouvements(REACTEUR))
    return P.RETOUR_ESSAIS <= n <= P.RETOUR_ESSAIS * (1 + int(120 // P.RETOUR_PAUSE_S)), n


ok("Windows refuse le déplacement : quelques essais, puis des pauses (jamais d'insistance)", refus)


def panne():
    w = monde([PRINC, GAUCHE], {REACTEUR: R0})
    w.GetWindowRect = Fonction(lambda *a: 1 / 0)
    vus = []
    P.print = lambda *a, **k: vus.append(a)
    try:
        resultats = {P.veiller("reacteur", REACTEUR) for _ in range(3)} | {tourner(w, 5) or None}
    finally:
        del P.print
    return resultats == {None} and len(vus) == 1, (resultats, len(vus))


ok("Windows ne répond pas : jamais d'exception, un seul message", panne)


def nouvelle_fenetre():
    w = monde([PRINC], {REGLAGES: (100, 100, 1100, 780), 204: (200, 100, 1200, 780)})
    tourner(w, 2, cles=(("reglages", REGLAGES),))
    tourner(w, 2, cles=(("reglages", 204),))
    return P._suivis["reglages"].hwnd == 204 and not w.mouvements(), P._suivis["reglages"].hwnd


ok("Réglages rouverts (nouvelle poignée) : nouvelle mémoire, rien ne bouge", nouvelle_fenetre)
ok("calcul seul : fenêtre plus grande que l'écran, collée en haut à gauche de la zone de travail",
   lambda: P.retour_ecran((-3000, 0, -500, 1300), [{"zone": PRINC[0], "travail": PRINC[1], "principal": True}]) == (0, 0))


# ---------- Les vrais points d'entrée ----------
def source(fichier):
    return ast.parse(open(os.path.join(RACINE, fichier), encoding="utf-8-sig").read())


AFF = source("jarvis_affichage.py")


def reacteur(**etat):
    """Affichage._premier_plan et _retour_ecran du source, appelés une fois par seconde comme dans lancer()."""
    rangs, enregistre, plein = [], [], {"v": etat.pop("plein", False)}
    e = {"ctypes": ctypes, "time": time, "print": lambda *a, **k: None, "user32": types.SimpleNamespace(
        SetWindowPos=lambda *a: rangs.append(a)), "plein_ecran": lambda soi=None: plein["v"]}
    corps = [n for n in AFF.body if isinstance(n, ast.Assign)
             and getattr(n.targets[0], "id", "") in ("PREMIER_PLAN", "PLUS_PREMIER_PLAN", "TOUJOURS_DEVANT")]
    classe = next(n for n in AFF.body if getattr(n, "name", "") == "Affichage")
    voulues = [m for m in classe.body if getattr(m, "name", "") in ("_premier_plan", "_retour_ecran")]
    corps.append(ast.ClassDef(name="Boucle", bases=[], keywords=[], body=voulues, decorator_list=[], type_params=[]))
    exec(compile(ast.fix_missing_locations(ast.Module(corps, type_ignores=[])), "affichage", "exec"), e)
    b = e["Boucle"]()
    b.__dict__.update(hwnd=REACTEUR, glisse=None, _saisie=None, _menu_ouvert=None, enregistrer_position=lambda: enregistre.append(1))
    b.__dict__.update(etat)
    w = monde([PRINC, GAUCHE], {REACTEUR: R0})

    def secondes(n):
        for _ in range(n):
            b._premier_plan()
            H.t += 1.0
    secondes(5)
    w.retirer(GAUCHE)
    secondes(10)
    vu = w.vue(REACTEUR)
    b.__dict__.update(glisse=None, _cachee=False)
    plein["v"] = False
    secondes(3)
    return vu, w, rangs, enregistre


def reacteur_revient():
    vu, w, rangs, enregistre = reacteur()
    return (vu and w.rect(REACTEUR) == (420, 500, 820, 950) and len(rangs) == 2 * 18 and not enregistre and sobre(w)[0]), (
        vu, w.rect(REACTEUR), len(rangs), enregistre)


ok("réacteur réel (_premier_plan) : revient en moins de 3 s, rang habituel gardé chaque seconde, place retenue inchangée",
   reacteur_revient)
for quoi, k in (("tenu à la souris", dict(glisse=((0, 0), (0, 0)))), ("caché", dict(_cachee=True)), ("plein écran", dict(plein=True))):
    ok("réacteur réel " + quoi + " : il ne bouge pas, puis revient à la fin",
       lambda k=k: (lambda r: (not r[0] and r[1].vue(REACTEUR) and not r[3], r[1].rect(REACTEUR)))(reacteur(**dict(k))))

REG = source("jarvis_reglages_ui.py")


def reglages(derriere=False):
    e = {"sys": sys}
    exec(compile(ast.Module([n for n in REG.body if getattr(n, "name", "") == "_veiller_ecran"], type_ignores=[]),
                 "reglages_ui", "exec"), e)
    racine = types.SimpleNamespace(wm_frame=lambda: hex(REGLAGES))      # Tk donne la poignée en texte : « 0xca »
    w = monde([PRINC, GAUCHE], {REGLAGES: G0})
    ancien = sys.modules.get("jarvis_affichage")
    sys.modules["jarvis_affichage"] = types.SimpleNamespace(actuel=types.SimpleNamespace(_derriere=derriere))
    try:
        for i in range(int(15 / 0.066)):                      # _animer : toutes les 66 ms
            if i == int(5 / 0.066):
                w.retirer(GAUCHE, reduire=(REGLAGES,))
            e["_veiller_ecran"](racine)
            H.t += 0.066
    finally:
        if ancien is None:
            sys.modules.pop("jarvis_affichage", None)
        else:
            sys.modules["jarvis_affichage"] = ancien
    return w


ok("Réglages réels (_veiller_ecran) : réduits par Windows, rendus sans focus sur l'écran principal",
   lambda: (lambda w: (w.vue(REGLAGES) and w.rect(REGLAGES) == (120, 100, 1120, 780) and sobre(w)[0], w.fen))(reglages()))
ok("Réglages réels pendant un plein écran : rien ne bouge",
   lambda: (lambda w: (not w.mouvements() and w.fen[REGLAGES]["reduite"], w.mouvements()))(reglages(True)))


def raccords():
    construire = next(n for n in REG.body if getattr(n, "name", "") == "_construire")
    animer = next(n for n in ast.walk(construire) if isinstance(n, ast.FunctionDef) and n.name == "_animer")
    appel = [i for i, st in enumerate(animer.body) if isinstance(st, ast.Expr) and isinstance(st.value, ast.Call)
             and getattr(st.value.func, "id", "") == "_veiller_ecran"]
    reduite = [i for i, st in enumerate(animer.body) if isinstance(st, ast.If) and "iconic" in ast.unparse(st.test)]
    classe = next(n for n in AFF.body if getattr(n, "name", "") == "Affichage")
    premier = next(m for m in classe.body if getattr(m, "name", "") == "_premier_plan")
    lancer = next(m for m in classe.body if getattr(m, "name", "") == "lancer")
    return (len(appel) == 1 and reduite and appel[0] < reduite[0] and "self._retour_ecran(plein)" in ast.unparse(premier)
            and "self._premier_plan()" in ast.unparse(lancer)), (appel, reduite)


ok("raccords : _animer des Réglages veille avant son test « réduite », _premier_plan (appelé par lancer) aussi", raccords)
P._user32 = None
print(f"\n{len(bons)} réussis, {len(rates)} ratés.")
sys.exit(1 if rates else 0)
