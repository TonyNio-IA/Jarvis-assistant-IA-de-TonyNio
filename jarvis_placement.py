# -*- coding: utf-8 -*-
"""JARVIS - placer le réacteur à la voix (05/12/2026, rapport du PC 35565d : « tu peux pas te mettre sur mon écran
de droite ? » partait vers l'IA, qui répondait « pas possible »).

    « mets-toi en haut à droite »   « place-toi en bas à gauche »   « va en haut à gauche »   « mets-toi au centre »
    « mets-toi à droite »  « mets-toi en haut »        (un seul côté : l'autre sens ne bouge pas)
    « mets-toi sur mon écran de droite »   « passe sur l'autre écran »   « reviens sur l'écran principal »
    « mets-toi en haut à droite de l'écran de gauche »   « mets-toi sur l'écran 2 »

Les mêmes places que dans les Réglages (Apparence, Taille et place), plus les autres écrans. La place est retenue pour
les prochains démarrages. Rien d'autre que la fenêtre du réacteur n'est déplacé.

2.24 (débranchement à chaud) : veiller(cle, hwnd) ramène sur un écran encore branché une fenêtre Jarvis (réacteur,
Réglages) restée sur un écran retiré, ou réduite par Windows à ce moment-là. Logique commune, appelée par la boucle de
chaque fenêtre ; voir plus bas."""
import ctypes
import ctypes.wintypes
import re
import sys
import time
import unicodedata

MARGE = 40                    # écart avec le bord de l'écran (comme le bouton « Placer le réacteur » des Réglages)
_user32 = None


def _u32():
    """Un accès à user32 propre à ce module : les types déclarés ailleurs (jarvis_affichage, jarvis_ecran) ne sont
    pas touchés."""
    global _user32
    if _user32 is None:
        u = ctypes.WinDLL("user32", use_last_error=True)
        u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        u.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.wintypes.RECT)]
        try:                  # 2.24 : retour sur un écran branché (veiller)
            for nom in ("IsWindow", "IsWindowVisible", "IsIconic", "IsZoomed"):
                getattr(u, nom).argtypes = [ctypes.c_void_p]
            u.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
            u.MonitorFromRect.argtypes = [ctypes.POINTER(ctypes.wintypes.RECT), ctypes.c_uint]
            u.MonitorFromRect.restype = ctypes.c_void_p
            u.GetSystemMetrics.argtypes = [ctypes.c_int]
            u.GetAsyncKeyState.argtypes = [ctypes.c_int]
            u.GetAsyncKeyState.restype = ctypes.c_short
            u.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            u.GetWindowThreadProcessId.restype = ctypes.wintypes.DWORD
            u.GetGUIThreadInfo.argtypes = [ctypes.wintypes.DWORD, ctypes.POINTER(_GUI)]
            u.GetDpiForWindow.argtypes = [ctypes.c_void_p]           # Windows 10 1607 et après (sinon : sans DPI)
            u.GetDpiForWindow.restype = ctypes.c_uint
        except AttributeError:
            pass
        _user32 = u
    return _user32


class _INFO(ctypes.Structure):
    _fields_ = [("taille", ctypes.wintypes.DWORD), ("ecran", ctypes.wintypes.RECT), ("travail", ctypes.wintypes.RECT),
                ("drapeaux", ctypes.wintypes.DWORD)]


class _GUI(ctypes.Structure):
    """GUITHREADINFO : dit si Windows est en train de déplacer ou d'agrandir une fenêtre du fil (barre de titre, Alt+Espace)."""
    _fields_ = [("taille", ctypes.wintypes.DWORD), ("drapeaux", ctypes.wintypes.DWORD), ("active", ctypes.c_void_p),
                ("focus", ctypes.c_void_p), ("capture", ctypes.c_void_p), ("menu", ctypes.c_void_p),
                ("deplacee", ctypes.c_void_p), ("curseur", ctypes.c_void_p), ("caret", ctypes.wintypes.RECT)]


def ecrans():
    """Les écrans branchés, de gauche à droite : [{"zone": (g, h, d, b), "travail": (g, h, d, b), "principal": bool}].
    « travail » = l'écran sans la barre des tâches."""
    liste = []
    try:
        u = _u32()
        rappel = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p,
                                    ctypes.POINTER(ctypes.wintypes.RECT), ctypes.c_void_p)
        poignees = []
        u.EnumDisplayMonitors(None, None, rappel(lambda h, dc, r, p: poignees.append(h) or 1), 0)
        u.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_INFO)]
        for h in poignees:
            info = _INFO()
            info.taille = ctypes.sizeof(_INFO)
            if u.GetMonitorInfoW(h, ctypes.byref(info)):
                e, t = info.ecran, info.travail
                liste.append({"zone": (e.left, e.top, e.right, e.bottom), "travail": (t.left, t.top, t.right, t.bottom),
                              "principal": bool(info.drapeaux & 1)})
    except Exception as erreur:
        print("Placement (écrans) :", erreur)
    liste.sort(key=lambda e: (e["zone"][0], e["zone"][1]))
    return liste


def place_visible(x, y, largeur, hauteur, liste=None):
    """Vrai si une fenêtre posée en (x, y) tient en entier dans un des écrans branchés (un écran débranché depuis :
    faux, et le réacteur revient sur l'écran principal). Sert au démarrage de l'affichage."""
    for e in (ecrans() if liste is None else liste):
        g, h, d, b = e["zone"]
        if g <= x and y >= h and x + largeur <= d and y + hauteur <= b:
            return True
    return False


def _simple(t):
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9' ]", " ", t.replace("-", " "))).strip()


# Il faut que la phrase parle de Jarvis lui-même (« toi », « te », « ton réacteur »…) : « mets la fenêtre à droite »,
# « va en haut de la page » ou « mets la télé à gauche » ne sont pas pour ici.
_MOI = (r"(?:toi|te|t'|ton reacteur|le reacteur|ton rond|ton cercle|ton hologramme|ton affichage|ta fenetre|ton icone|"
        r"jarvis)")
_BOUGER = (r"(?:mets?|mettre|met|place\w*|deplace\w*|bouge\w*|pose\w*|installe\w*|range\w*|cale\w*|colle\w*|envoie\w*|"
           r"passe\w*|va|vas|aller|viens|reviens|revenir|retourne\w*|glisse\w*|decale\w*|remets?|remettre|affiche\w*)")
_SUJET = re.compile(r"\b" + _BOUGER + r"\b(?: (?:moi|donc|plutot|un peu|juste|pas|stp))* " + _MOI + r"\b|"
                    r"\b(?:tu|vous) (?:peux|pourrais|veux|voudrais|sais|pouvez)(?: pas| bien| donc)* (?:te |t')" + _BOUGER + r"\b|"
                    r"\b(?:te|t') ?" + _BOUGER + r"\b|"
                    r"^(?:jarvis )?(?:va|vas|viens|reviens|passe|retourne)\b|"
                    # 2.22 : « affichage sur écran 2 » (rapport d'un PC à trois écrans) ; « affiche YouTube sur l'écran 2 » n'est pas pour ici
                    r"^(?:jarvis )?affich\w* (?:toi )?(?:sur |a )?(?:l'|le |mon |ton )?(?:autre |deuxieme |second |premier )?(?:ecran|moniteur)\b")
_ECRAN = r"(?:ecrans?|moniteurs?|affichages?|televiseur|tele|tv)"
_AUTRE = re.compile(r"\b(?:autre|second|deuxieme|suivant|prochain|voisin|d'a cote|a cote)\b")
_PAS_ICI = re.compile(r"\b(?:page|onglet|document|texte|liste|dossier|fichier|video|musique|chanson|volume|son|souris|"
                      r"curseur|veille|pause|jour|mode|appli\w*|chrome|youtube|netflix|spotify|bluetooth|telegram|"
                      r"recherche|site|google|ligne|colonne|case)\b")


def _demande(t):
    """Ce que la phrase demande : {"ecran": None | "droite" | "gauche" | "haut" | "bas" | "autre" | "principal" | n,
    "h": None | "gauche" | "droite" | "centre", "v": None | "haut" | "bas" | "centre"} ou None si elle n'est pas pour ici."""
    s = _simple(t)
    if not s or len(s.split()) > 22 or not _SUJET.search(s) or _PAS_ICI.search(s):
        return None
    if re.search(r"\b(?:comment|pourquoi|ou es tu|ou tu es|t'es ou|tu es ou)\b", s):
        return None
    ecran = None
    reste = s
    m = re.search(r"\b" + _ECRAN + r"\b(?: (?:qui est|situe|place))?(?: (?:de|du|a|sur la|sur le|en))? ?"
                  r"(droite|gauche|haut|bas|dessus|dessous)\b", s)
    m2 = re.search(r"\b" + _ECRAN + r" (?:numero |n )?(\d|un|deux|trois|quatre)\b", s)
    if m:
        ecran = {"dessus": "haut", "dessous": "bas"}.get(m.group(1), m.group(1))
        reste = s[:m.start()] + " " + s[m.end():]
    elif re.search(r"\b" + _ECRAN + r" principal\b|\b(?:premier|grand) " + _ECRAN + r"\b", s):
        ecran = "principal"
    elif m2:
        ecran = {"un": 1, "deux": 2, "trois": 3, "quatre": 4}.get(m2.group(1)) or int(m2.group(1))
        reste = s[:m2.start()] + " " + s[m2.end():]
    elif re.search(r"\b" + _ECRAN + r"\b", s) and _AUTRE.search(s):
        ecran = "autre"
    elif re.search(r"\b(?:change\w*|changer) d'" + _ECRAN + r"\b", s):
        ecran = "autre"
    reste = re.sub(r"\b(?:coin|angle|cote|bord|partie|zone) ", "", reste)
    reste = re.sub(r"\bsuperieure?\b", "haut", re.sub(r"\binferieure?\b", "bas", reste))
    reste = re.sub(r"\bdroit\b", "droite", reste)
    h = v = None
    if re.search(r"\b(?:au|en plein|dans le|vers le) (?:centre|milieu)\b|\bcentre toi\b|\brecentre\w*\b", s):
        h = v = "centre"
    for mot in re.findall(r"\b(haut|bas|droite|gauche)\b", reste):
        if mot in ("haut", "bas"):
            v = v if v in ("haut", "bas") else mot
        else:
            h = h if h in ("droite", "gauche") else mot
    if ecran is None and h is None and v is None:
        return None
    return {"ecran": ecran, "h": h, "v": v}


def _affichage():
    m = sys.modules.get("jarvis_affichage")
    return getattr(m, "actuel", None) if m else None


def _rectangle(aff):
    r = ctypes.wintypes.RECT()
    _u32().GetWindowRect(aff.hwnd, ctypes.byref(r))
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def _ecran_de(x, y, largeur, hauteur, liste):
    """L'écran où se trouve le milieu de la fenêtre (sinon le principal, sinon le premier)."""
    cx, cy = x + largeur // 2, y + hauteur // 2
    for i, e in enumerate(liste):
        g, h, d, b = e["zone"]
        if g <= cx < d and h <= cy < b:
            return i
    return next((i for i, e in enumerate(liste) if e["principal"]), 0)


def _voisin(liste, ici, sens):
    """L'écran le plus proche dans ce sens (« droite », « gauche », « haut », « bas »), ou None."""
    g0, h0, d0, b0 = liste[ici]["zone"]
    cx0, cy0 = (g0 + d0) / 2, (h0 + b0) / 2
    meilleur = None
    for i, e in enumerate(liste):
        if i == ici:
            continue
        g, h, d, b = e["zone"]
        cx, cy = (g + d) / 2, (h + b) / 2
        dx, dy = cx - cx0, cy - cy0
        bon = {"droite": dx > 0 and abs(dx) >= abs(dy), "gauche": dx < 0 and abs(dx) >= abs(dy),
               "bas": dy > 0 and abs(dy) > abs(dx), "haut": dy < 0 and abs(dy) > abs(dx)}[sens]
        if bon and (meilleur is None or abs(dx) + abs(dy) < meilleur[0]):
            meilleur = (abs(dx) + abs(dy), i)
    return None if meilleur is None else meilleur[1]


def calculer(demande, x, y, largeur, hauteur, liste):
    """(nouveau x, nouveau y, numéro de l'écran d'arrivée, raison du refus ou "") : le calcul seul, sans rien déplacer."""
    if not liste:
        return x, y, 0, "ecrans"
    ici = _ecran_de(x, y, largeur, hauteur, liste)
    cible = ici
    e = demande.get("ecran")
    if e is not None:
        if len(liste) < 2:
            return x, y, ici, "un_seul"
        if e == "autre":
            cible = (ici + 1) % len(liste)
        elif e == "principal":
            cible = next((i for i, m in enumerate(liste) if m["principal"]), 0)
        elif isinstance(e, int):
            if not 1 <= e <= len(liste):
                return x, y, ici, "numero"
            cible = e - 1
        else:
            cible = _voisin(liste, ici, e)
            if cible is None:
                return x, y, ici, "pas_" + e
    g, h, d, b = liste[cible]["travail"]
    g0, h0, d0, b0 = liste[ici]["travail"]
    hh, vv = demande.get("h"), demande.get("v")
    if hh == "gauche":
        nx = g + MARGE
    elif hh == "droite":
        nx = d - largeur - MARGE
    elif hh == "centre":
        nx = g + (d - g - largeur) // 2
    else:                               # même place, à proportion, sur l'écran d'arrivée
        libre0, libre = max(1, d0 - g0 - largeur), max(0, d - g - largeur)
        nx = g + int(round(min(1.0, max(0.0, (x - g0) / libre0)) * libre))
    if vv == "haut":
        ny = h + MARGE
    elif vv == "bas":
        ny = b - hauteur - MARGE
    elif vv == "centre":
        ny = h + (b - h - hauteur) // 2
    else:
        libre0, libre = max(1, b0 - h0 - hauteur), max(0, b - h - hauteur)
        ny = h + int(round(min(1.0, max(0.0, (y - h0) / libre0)) * libre))
    nx = max(g, min(max(g, d - largeur), nx))        # jamais hors de l'écran, même s'il est plus petit que le réacteur
    ny = max(h, min(max(h, b - hauteur), ny))
    return nx, ny, cible, ""


def _dire_place(demande, change_ecran):
    hh, vv = demande.get("h"), demande.get("v")
    if hh == "centre" and vv == "centre":
        place = "au centre"
    else:
        place = " ".join(p for p in ({"haut": "en haut", "bas": "en bas"}.get(vv),
                                     {"gauche": "à gauche", "droite": "à droite"}.get(hh)) if p)
    e = demande.get("ecran")
    if not change_ecran:
        ou = ""
    elif e == "principal":
        ou = "sur l'écran principal"
    elif isinstance(e, int):
        ou = f"sur l'écran {e}"
    elif e == "autre":
        ou = "sur l'autre écran"
    else:
        ou = {"droite": "sur l'écran de droite", "gauche": "sur l'écran de gauche", "haut": "sur l'écran du haut",
              "bas": "sur l'écran du bas"}.get(e, "")
    if place and ou:
        return f"Voilà, je suis {place}, {ou}."
    return f"Voilà, je suis {place or ou}." if (place or ou) else "Voilà."


_REFUS = {
    "un_seul": "Je ne vois qu'un seul écran branché sur ce PC. Je peux me mettre en haut ou en bas, à gauche ou à droite.",
    "numero": "Je ne vois pas autant d'écrans sur ce PC.",
    "pas_droite": "Je ne vois pas d'écran à droite de celui où je suis.",
    "pas_gauche": "Je ne vois pas d'écran à gauche de celui où je suis.",
    "pas_haut": "Je ne vois pas d'écran au-dessus de celui où je suis.",
    "pas_bas": "Je ne vois pas d'écran en dessous de celui où je suis.",
    "ecrans": "Je n'arrive pas à lire la liste des écrans pour le moment.",
}


def commande(t, affichage=None, liste=None):
    """La réponse de Jarvis à « mets-toi en haut à droite », « passe sur l'écran de gauche »… ou None.
    affichage et liste : pour les essais (une fausse fenêtre, de faux écrans)."""
    demande = _demande(t)
    if demande is None:
        return None
    aff = affichage or _affichage()
    if aff is None or not getattr(aff, "hwnd", None):
        return "Je n'arrive pas à déplacer mon réacteur pour le moment."
    try:
        x, y, largeur, hauteur = aff.rectangle() if hasattr(aff, "rectangle") else _rectangle(aff)
        liste = ecrans() if liste is None else liste
        nx, ny, cible, refus = calculer(demande, x, y, largeur, hauteur, liste)
        if refus:
            return _REFUS.get(refus, _REFUS["ecrans"])
        ici = _ecran_de(x, y, largeur, hauteur, liste)
        if (nx, ny) == (x, y):
            return "J'y suis déjà."
        if hasattr(aff, "deplacer"):
            aff.deplacer(nx, ny)
        else:
            _u32().SetWindowPos(aff.hwnd, None, int(nx), int(ny), 0, 0, 0x0001 | 0x0004 | 0x0010)
        try:
            aff.enregistrer_position()           # retenu pour les prochains démarrages
        except Exception as erreur:
            print("Placement (mémoire) :", erreur)
        return _dire_place(demande, cible != ici)
    except Exception as erreur:
        print("Placement :", type(erreur).__name__, erreur)
        return "Je n'arrive pas à déplacer mon réacteur pour le moment."


# ---------- 2.24 : retour des fenêtres Jarvis sur un écran branché ----------
# Rapport : réacteur et Réglages sur l'écran secondaire de gauche (paysage). Écran débranché à chaud : le réacteur restait
# aux coordonnées de l'écran disparu et les Réglages étaient réduits par Windows (parfois en -32000) ; tous deux encore
# invisibles 17 s après. Rien ne regardait les écrans après le démarrage. Désormais chaque fenêtre appelle veiller().
RETOUR_PERIODE_S = 1.0        # au plus un contrôle par seconde et par fenêtre (une dizaine de questions à Windows)
RETOUR_STABLE_S = 1.0         # une nouvelle disposition doit rester la même ce temps-là avant qu'on y touche
RETOUR_RATTRAPAGE_S = 20.0    # fenêtre vue réduite depuis moins longtemps, et dont l'écran a disparu : rendue
RETOUR_VISIBLE_MIN = 0.35     # part de la fenêtre qui doit se voir sur les écrans après un changement de disposition
RETOUR_ESSAIS = 3             # déplacements d'affilée sans effet...
RETOUR_PAUSE_S = 30.0         # ... puis une pause : jamais de boucle qui insiste
RETOUR_RELECTURE_S = 10.0     # liste des écrans relue au plus aussi souvent quand elle paraît dépassée
_SANS_BOUGER = 0x0001 | 0x0004 | 0x0010      # SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE : ni taille, ni rang, ni focus
_RENDRE_SANS_ACTIVER = 4                     # SW_SHOWNOACTIVATE : taille et place d'avant la réduction, sans focus
_suivis = {}                                 # cle -> _Suivi (une entrée par fenêtre, chacune touchée par son seul fil)


def _commun(a, b):
    """Surface commune de deux rectangles (g, h, d, b)."""
    large, haut = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    return large * haut if large > 0 and haut > 0 else 0


def part_visible(rect, liste):
    """Part (de 0 à 1) du rectangle (g, h, d, b) posée sur les écrans de la liste (deux écrans ne se chevauchent pas)."""
    aire = (rect[2] - rect[0]) * (rect[3] - rect[1])
    if aire <= 0:
        return 0.0
    return min(1.0, sum(_commun(rect, e["zone"]) for e in liste or ()) / aire)


def _porteur(rect, liste):
    """L'écran qui porte la plus grande part du rectangle, ou None s'il n'est sur aucun."""
    meilleur, aire = None, 0
    for e in liste or ():
        a = _commun(rect, e["zone"])
        if a > aire:
            meilleur, aire = e, a
    return meilleur


def retour_ecran(rect, liste, avant=None, ancienne=None):
    """(x, y) où poser la fenêtre rect = (g, h, d, b) pour qu'elle se voie sur les écrans de la liste : calcul seul, taille
    gardée. None : aucun écran, ou elle y est déjà.
    Encore en partie sur un écran : ramenée dans la zone de travail de celui qui en porte le plus (le plus court chemin).
    Sur aucun : sur l'écran principal (comme au démarrage quand l'écran retenu n'est plus là), à la même place, à
    proportion, que sur l'écran qui la portait (avant : sa dernière place bien visible ; ancienne : les écrans d'alors)."""
    largeur, hauteur = rect[2] - rect[0], rect[3] - rect[1]
    if not liste or largeur <= 0 or hauteur <= 0:
        return None
    x, y = rect[0], rect[1]
    cible = _porteur(rect, liste)
    if cible is None:
        cible = next((e for e in liste if e.get("principal")), liste[0])
        g, h, d, b = cible["travail"]
        depart = _porteur(avant, ancienne) if avant and ancienne else None
        if depart is not None:
            g0, h0, d0, b0 = depart["travail"]
            x = g + int(round(min(1.0, max(0.0, (avant[0] - g0) / max(1, d0 - g0 - largeur))) * max(0, d - g - largeur)))
            y = h + int(round(min(1.0, max(0.0, (avant[1] - h0) / max(1, b0 - h0 - hauteur))) * max(0, b - h - hauteur)))
        else:
            x, y = g + (d - g - largeur) // 2, h + (b - h - hauteur) // 2
    g, h, d, b = cible["travail"]
    x = max(g, min(max(g, d - largeur), x))          # jamais hors de l'écran, même s'il est plus petit que la fenêtre
    y = max(h, min(max(h, b - hauteur), y))
    return None if (x, y) == (rect[0], rect[1]) else (int(x), int(y))


class _Suivi:
    """Ce qu'on sait d'une fenêtre Jarvis entre deux contrôles."""

    def __init__(self, hwnd):
        self.hwnd = hwnd
        self.prochain = 0.0                       # moment du prochain contrôle
        self.signature = None                     # disposition des écrans (six nombres) au dernier contrôle
        self.liste, self.relue = None, 0.0        # les écrans de cette disposition (relus seulement quand elle change)
        self.change = None                        # moment où une nouvelle disposition a été vue
        self.a_relire = self.a_remettre = False
        self.place = self.liste_place = None      # dernière place où elle se voyait bien, et les écrans d'alors
        self.place_quand = 0.0
        self.manuel = float("-inf")               # dernier déplacement à la main vu
        self.reduite, self.reduite_quand = False, None
        self.posee = self.origine = None          # où Jarvis l'a posée, et sa place d'avant (pour l'y remettre)
        self.essais, self.pause = 0, None
        self.erreur = False


def _fenetre_vue(u, hwnd):
    """Ce que Windows dit de la fenêtre (lecture seule), ou None si elle n'existe plus."""
    if not hwnd or not u.IsWindow(hwnd):
        return None
    r = ctypes.wintypes.RECT()
    if not u.GetWindowRect(hwnd, ctypes.byref(r)):
        return None
    return {"rect": (r.left, r.top, r.right, r.bottom), "visible": bool(u.IsWindowVisible(hwnd)),
            "reduite": bool(u.IsIconic(hwnd)), "agrandie": bool(u.IsZoomed(hwnd)),
            "sur_ecran": bool(u.MonitorFromRect(ctypes.byref(r), 0))}     # MONITOR_DEFAULTTONULL


def _signature(u, hwnd):
    """Nombre d'écrans, bureau virtuel (position, taille) et DPI de la fenêtre : lus sans parcourir les écrans."""
    sig = tuple(int(u.GetSystemMetrics(i)) for i in (80, 76, 77, 78, 79))
    try:
        dpi = int(u.GetDpiForWindow(hwnd))
    except Exception:                             # Windows trop ancien : sans le DPI
        dpi = 0
    return sig + (dpi,)


def _en_deplacement(u, hwnd):
    """Vrai pendant un déplacement à la main : bouton gauche enfoncé, ou Windows en train de déplacer ou d'agrandir la
    fenêtre (barre de titre, Alt+Espace)."""
    try:
        if u.GetAsyncKeyState(0x01) & 0x8000:
            return True
        g = _GUI()
        g.taille = ctypes.sizeof(_GUI)
        fil = u.GetWindowThreadProcessId(hwnd, None)
        return bool(fil and u.GetGUIThreadInfo(fil, ctypes.byref(g)) and (g.drapeaux & 0x2 or g.deplacee))
    except Exception:
        return False


def _essai_permis(s, t):
    if s.essais < RETOUR_ESSAIS:
        return True
    if s.pause is None:
        s.pause = t + RETOUR_PAUSE_S
        print("(Placement : la fenêtre ne revient pas sur un écran, nouvel essai dans %d s.)" % RETOUR_PAUSE_S)
    if t < s.pause:
        return False
    s.essais, s.pause = 0, None
    return True


def _relire(s, t):
    s.relue = t
    liste = ecrans()
    if liste:
        s.liste = liste
    return s.liste or []


def veiller(cle, hwnd, maintenant=None, deplacement=False, cachee=False, plein_ecran=False):
    """2.24 : ramène sur un écran branché une fenêtre Jarvis restée sur un écran retiré, ou réduite par Windows en le
    retirant ; après un changement de disposition ou de DPI, une fenêtre presque sortie des écrans revient dans le plus
    proche ; l'écran rebranché (ou rallumé après la veille), elle retourne à sa place d'avant si on n'y a pas touché.
    Appelée souvent par la boucle de la fenêtre, dans son propre fil : au plus un contrôle par RETOUR_PERIODE_S.
    cle : "reacteur", "reglages"… ; hwnd : la poignée, ou une fonction qui la donne (lue seulement au contrôle).
    deplacement, cachee, plein_ecran : rien ne bouge tant que c'est vrai (déplacement à la main, « cache-toi », jeu ou
    vidéo en plein écran) ; c'est repris ensuite.
    Jamais touchées : fenêtre masquée, agrandie, ou réduite volontairement. Jamais de focus, de rang (épinglage), de taille,
    de numéro d'écran ni de position retenue changés : la place enregistrée reste celle choisie.
    Renvoie None (rien à faire), "attente", "rendue", "placee" ou "remise". Ne lève jamais d'exception."""
    t = time.monotonic() if maintenant is None else maintenant
    s = _suivis.get(cle)
    if s is not None and t < s.prochain:
        return None
    try:
        h = int((hwnd() if callable(hwnd) else hwnd) or 0)
    except Exception:
        h = 0
    if s is None or s.hwnd != h:                  # nouvelle fenêtre (Réglages rouverts) : nouvelle mémoire
        s = _suivis[cle] = _Suivi(h)
    s.prochain = t + RETOUR_PERIODE_S
    try:
        return _controler(s, _u32(), t, bool(deplacement), bool(cachee or plein_ecran))
    except Exception as erreur:
        if not s.erreur:                          # une seule fois : pas un message par seconde
            s.erreur = True
            print("Placement (retour sur un écran) :", type(erreur).__name__, erreur)
        return None


def _controler(s, u, t, deplacement, retenue):
    f = _fenetre_vue(u, s.hwnd)
    if f is None:
        return None
    if deplacement or (f["visible"] and _en_deplacement(u, s.hwnd)):
        s.manuel, deplacement = t, True
    signature = _signature(u, s.hwnd)
    if s.signature is None:                       # premier contrôle : la disposition actuelle sert de référence
        s.signature = signature
        _relire(s, t)
    elif signature != s.signature:                # Windows publie une disposition en plusieurs fois : on attend
        s.signature, s.change, s.a_relire, s.essais, s.pause = signature, t, True, 0, None
        return "attente"
    if s.a_relire:
        if t - s.change < RETOUR_STABLE_S:
            return "attente"
        liste = ecrans() if signature[0] > 0 else []
        if not liste:                             # aucun écran (veille, câble en cours de branchement) : rien ne bouge
            return "attente"
        s.liste, s.relue, s.a_relire, s.a_remettre = liste, t, False, True
    elif not s.liste and t - s.relue >= RETOUR_RELECTURE_S:
        _relire(s, t)
    liste = s.liste or []
    if not f["visible"] or not liste:
        return None                               # masquée (« cache-toi », fenêtre retirée) : jamais touchée
    if f["reduite"]:
        return _reduite(s, u, t, liste, deplacement or retenue)
    s.reduite, s.reduite_quand = False, None
    if f["agrandie"]:
        return None                               # agrandie (ou plein écran de Windows) : Windows la garde sur un écran
    rect = f["rect"]
    if (part_visible(rect, liste) > 0) != f["sur_ecran"] and t - s.relue >= RETOUR_RELECTURE_S:
        liste = _relire(s, t)                     # liste dépassée sans que les six nombres changent (rare)
    if deplacement or retenue:
        return "attente"
    if s.posee is not None and rect != s.posee:   # déplacée depuis (à la main ou par Windows) : sa place est à elle
        s.posee = s.origine = None
    if s.a_remettre:
        s.a_remettre = False
        if s.origine is not None and s.posee is not None and place_visible(
                s.origine[0], s.origine[1], rect[2] - rect[0], rect[3] - rect[1], liste):
            u.SetWindowPos(s.hwnd, None, s.origine[0], s.origine[1], 0, 0, _SANS_BOUGER)   # son écran est revenu
            s.posee = s.origine = None
            return "remise"
    vu = part_visible(rect, liste)
    if vu >= RETOUR_VISIBLE_MIN:
        s.place, s.liste_place, s.place_quand = rect, liste, t
        s.essais, s.pause = 0, None
        return None
    if vu > 0 and not (s.change is not None and t - s.change <= RETOUR_RATTRAPAGE_S and s.place is not None
                       and s.place_quand < s.change and s.manuel < s.change):
        return None                               # en partie hors des écrans par choix (posée ainsi à la main)
    return _poser(s, u, rect, liste, t, "placee")


def _reduite(s, u, t, liste, retenue):
    """Réduite par l'utilisateur : on n'y touche pas. Réduite par Windows au retrait de son écran (sa dernière place n'est
    plus sur aucun écran, et on l'a vue se réduire il y a peu) : rendue sans focus, puis posée sur un écran branché."""
    if not s.reduite:
        s.reduite, s.reduite_quand = True, t
    if (s.reduite_quand is None or t - s.reduite_quand > RETOUR_RATTRAPAGE_S or s.place is None
            or part_visible(s.place, liste) >= RETOUR_VISIBLE_MIN):
        return None
    if retenue or not _essai_permis(s, t):
        return "attente"
    u.ShowWindow(s.hwnd, _RENDRE_SANS_ACTIVER)
    s.essais += 1
    f = _fenetre_vue(u, s.hwnd)
    if f is None or f["reduite"]:
        return "attente"
    s.reduite, s.reduite_quand = False, None
    if s.origine is None:
        s.origine = s.place
    s.posee = f["rect"]
    if part_visible(f["rect"], liste) < RETOUR_VISIBLE_MIN:
        _poser(s, u, f["rect"], liste, t, "rendue")
    return "rendue"


def _poser(s, u, rect, liste, t, resultat):
    if not _essai_permis(s, t):
        return "attente"
    xy = retour_ecran(rect, liste, s.place, s.liste_place)
    if xy is None:
        return None
    u.SetWindowPos(s.hwnd, None, xy[0], xy[1], 0, 0, _SANS_BOUGER)
    s.essais += 1
    if s.origine is None and s.place is not None:
        s.origine = s.place
    s.posee = (xy[0], xy[1], xy[0] + rect[2] - rect[0], xy[1] + rect[3] - rect[1])
    return resultat
