# -*- coding: utf-8 -*-
"""JARVIS - placer le réacteur à la voix (05/12/2026, rapport du PC 35565d : « tu peux pas te mettre sur mon écran
de droite ? » partait vers l'IA, qui répondait « pas possible »).

    « mets-toi en haut à droite »   « place-toi en bas à gauche »   « va en haut à gauche »   « mets-toi au centre »
    « mets-toi à droite »  « mets-toi en haut »        (un seul côté : l'autre sens ne bouge pas)
    « mets-toi sur mon écran de droite »   « passe sur l'autre écran »   « reviens sur l'écran principal »
    « mets-toi en haut à droite de l'écran de gauche »   « mets-toi sur l'écran 2 »

Les mêmes places que dans les Réglages (Apparence, Taille et place), plus les autres écrans. La place est retenue pour
les prochains démarrages. Rien d'autre que la fenêtre du réacteur n'est déplacé."""
import ctypes
import ctypes.wintypes
import re
import sys
import unicodedata

MARGE = 40                    # écart avec le bord de l'écran (comme le bouton « Placer le réacteur » des Réglages)
_user32 = None


def _u32():
    """Un accès à user32 propre à ce module : les types déclarés ailleurs (jarvis_affichage, jarvis_ecran) ne sont
    pas touchés."""
    global _user32
    if _user32 is None:
        _user32 = ctypes.WinDLL("user32", use_last_error=True)
        _user32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                         ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        _user32.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.wintypes.RECT)]
    return _user32


class _INFO(ctypes.Structure):
    _fields_ = [("taille", ctypes.wintypes.DWORD), ("ecran", ctypes.wintypes.RECT), ("travail", ctypes.wintypes.RECT),
                ("drapeaux", ctypes.wintypes.DWORD)]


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
