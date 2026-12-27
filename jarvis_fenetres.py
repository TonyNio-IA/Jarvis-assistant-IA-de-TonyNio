"""
JARVIS - gestion des fenêtres à la voix (sans passer par Claude).

  « mets la fenêtre en plein écran », « agrandis Imou », « mets Chrome en grand »
  « réduis la fenêtre », « réduis Chrome »
  « mets la fenêtre à gauche » (à droite, en haut, en bas : la moitié de l'écran)
  « mets Imou au premier plan »
  « ferme la fenêtre », « ferme Imou »
  « affiche le bureau », « change de fenêtre »

Sans nom d'application, la commande agit sur la fenêtre active. Avec un nom, Jarvis cherche
parmi les fenêtres ouvertes celle qui lui ressemble le plus, même si le nom a été mal entendu
(« immo » pour Imou) : comme il n'y a que quelques fenêtres ouvertes, il y a peu de risque d'erreur.
"""

import ctypes
import ctypes.wintypes
import difflib
import os
import re
import time

import jarvis_config

try:
    import psutil
except Exception:
    psutil = None

# Accès à Windows propre à ce fichier : ses réglages ne touchent pas ceux des autres fichiers de Jarvis
user32 = ctypes.WinDLL("user32")
user32.GetForegroundWindow.restype = ctypes.c_void_p
for _f in ("IsWindowVisible", "IsIconic", "IsZoomed", "GetWindowTextLengthW", "SetForegroundWindow"):
    getattr(user32, _f).argtypes = [ctypes.c_void_p]
user32.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
user32.GetClassNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
user32.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
user32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
user32.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
user32.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
user32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, ctypes.c_uint]
_ENUM = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
user32.EnumWindows.argtypes = [_ENUM, ctypes.c_void_p]

CLASSES_IGNOREES = ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
                    "Windows.UI.Core.CoreWindow", "XamlExplorerHostIslandWindow")
SEUIL = 0.6          # ressemblance minimale entre le nom entendu et une fenêtre ouverte
SEUIL_FERMER = 0.75  # pour fermer, on exige un nom plus proche (une erreur serait plus gênante)
ECART = 0.1          # ... et avance minimale sur la deuxième fenêtre la plus ressemblante


# ---------- Ressemblance entre un nom entendu et un nom réel ----------

def sans_accents(t):
    t = t.lower()
    for a, b in (("àâä", "a"), ("éèêë", "e"), ("îï", "i"), ("ôö", "o"), ("ùûü", "u"), ("ç", "c")):
        for lettre in a:
            t = t.replace(lettre, b)
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def cle_sonore(nom):
    """Écriture approximative de la façon dont un nom se prononce (« Imou » -> « imu », « immo » -> « imo »)."""
    t = sans_accents(nom).replace(" ", "")
    for a, b in (("eau", "o"), ("au", "o"), ("ou", "u"), ("ph", "f"), ("qu", "k"), ("ch", "x"),
                 ("ck", "k"), ("y", "i"), ("h", "")):
        t = t.replace(a, b)
    t = re.sub(r"c(?=[ei])", "s", t).replace("c", "k")
    t = re.sub(r"(.)\1+", r"\1", t)               # lettres doublées
    return re.sub(r"(es|e|s|t|d|x)$", "", t) if len(t) > 3 else t


def ressemblance(a, b):
    """De 0 à 1 : à quel point deux noms se ressemblent, à l'écrit ou à l'oreille."""
    a, b = sans_accents(a), sans_accents(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    ecrit = difflib.SequenceMatcher(None, a, b).ratio()
    oral = difflib.SequenceMatcher(None, cle_sonore(a), cle_sonore(b)).ratio()
    return max(ecrit, oral)


def meilleur(nom, candidats, seuil=SEUIL, ecart=ECART):
    """candidats : liste de (objet, [noms possibles]). Renvoie l'objet le plus ressemblant, ou None."""
    notes = []
    for objet, noms in candidats:
        notes.append((max((ressemblance(nom, n) for n in noms if n), default=0.0), objet))
    notes.sort(key=lambda x: -x[0])
    if not notes or notes[0][0] < seuil:
        return None
    if len(notes) > 1 and notes[0][0] < 0.85 and notes[0][0] - notes[1][0] < ecart:
        return None                               # deux candidats trop proches : on ne devine pas
    return notes[0][1]


# ---------- Les fenêtres ouvertes ----------

def _texte(hwnd):
    tampon = ctypes.create_unicode_buffer(300)
    user32.GetWindowTextW(hwnd, tampon, 300)
    return tampon.value


def _classe(hwnd):
    tampon = ctypes.create_unicode_buffer(200)
    user32.GetClassNameW(hwnd, tampon, 200)
    return tampon.value


def _programme(hwnd):
    pid = ctypes.c_ulong()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if pid.value == os.getpid():
        return None                               # c'est Jarvis lui-même
    if psutil is None:
        return ""
    try:
        return os.path.splitext(psutil.Process(pid.value).name())[0]
    except Exception:
        return ""


def _visible(hwnd):
    if not user32.IsWindowVisible(hwnd) or not user32.GetWindowTextLengthW(hwnd):
        return False
    if user32.GetWindowLongW(hwnd, -20) & 0x80:   # fenêtre outil (sans bouton dans la barre des tâches)
        return False
    if _classe(hwnd) in CLASSES_IGNOREES:
        return False
    masquee = ctypes.c_int(0)                     # fenêtres d'applications suspendues (invisibles)
    try:
        ctypes.windll.dwmapi.DwmGetWindowAttribute(ctypes.c_void_p(hwnd), 14, ctypes.byref(masquee), 4)
    except Exception:
        pass
    return not masquee.value


def fenetres():
    """Liste des fenêtres ouvertes : (identifiant, titre, programme)."""
    trouvees = []

    def une(hwnd, _):
        if _visible(hwnd):
            programme = _programme(hwnd)
            if programme is not None:
                trouvees.append((hwnd, _texte(hwnd), programme))
        return True

    user32.EnumWindows(_ENUM(une), None)
    return trouvees


def active():
    """La fenêtre active, ou None si c'est le bureau (ou Jarvis)."""
    hwnd = user32.GetForegroundWindow()
    if not hwnd or not _visible(hwnd) or _programme(hwnd) is None:
        return None
    return hwnd


def _noms(titre, programme):
    morceaux = [p.strip() for p in re.split(r"\s[-–—|]\s", titre) if p.strip()]
    mots = [m for m in sans_accents(titre).split() if len(m) >= 3]
    if str(programme or "").lower().removesuffix(".exe") in ("pythonw", "python"):
        programme = ""                    # 2.23 : « paint » ressemblait à « pythonw » : une fenêtre de Jarvis était déplacée à la place de Paint
    return [programme, titre] + morceaux + mots


def _derniere():
    """La fenêtre utilisée juste avant Jarvis, seulement si c'est Jarvis qui est devant (n° 8)."""
    devant = user32.GetForegroundWindow()
    if not devant or _programme(devant) is not None:
        return None
    return next((h for h, _, _ in fenetres() if not user32.IsIconic(h)), None)


def trouver_logiciel(nom):
    """2.23 (n° 294, 372) : la fenêtre du LOGICIEL qui porte ce nom, jamais une page de navigateur du même nom."""
    import jarvis_noms_logiciels as noms
    trouvees = []
    for h, titre, programme in fenetres():
        if (programme or "").lower() in _NAVIGATEURS:
            continue
        morceaux = [p.strip() for p in re.split(r"\s[-–—|]\s", titre) if p.strip()]
        if noms.convient(nom, programme or "") or any(noms.convient(nom, x) for x in morceaux[-1:] + ([titre] if len(titre) <= 40 else [])):
            trouvees.append(h)
    # 2.23 (n° 79) : « Opera GX » n'est pas « Opera » : le nom exact passe avant celui qui n'en contient qu'une partie
    exactes = [h for h in trouvees if any(noms.cle(x) == noms.cle(nom) for x in [_programme(h) or ""] + re.split(r"\s[-–—|]\s", _texte(h)))]
    trouvees = exactes or trouvees
    devant = active()
    return devant if devant in trouvees else trouvees[0] if trouvees else None


_PROGRAMMES_WINDOWS = {"terminal": "windowsterminal", "le terminal": "windowsterminal", "terminal windows": "windowsterminal", "invite de commandes": "cmd", "powershell": "powershell",
                       "gestionnaire des taches": "taskmgr", "calculatrice": "calculatorapp", "bloc-notes": "notepad", "bloc notes": "notepad", "paint": "mspaint"}


def cible_du_raccourci(chemin):
    """Le programme (sans .exe) visé par un raccourci .lnk, lu dans le fichier ; « » si ce n'est pas un programme."""
    import os
    import struct
    try:
        with open(chemin, "rb") as f:
            d = f.read(65536)
        if d[:4] != b"L\0\0\0":
            return ""
        drapeaux, i = struct.unpack_from("<I", d, 20)[0], 76
        if drapeaux & 1:
            i += 2 + struct.unpack_from("<H", d, i)[0]
        if not drapeaux & 2:
            return ""
        debut = i + struct.unpack_from("<I", d, i + 16)[0]
        cible = d[debut:d.index(b"\0", debut)].decode("mbcs", "replace")
        return os.path.basename(cible)[:-4].lower() if cible.lower().endswith(".exe") else ""
    except (OSError, ValueError, struct.error, IndexError):
        return ""


def programme_vise(nom):
    """2.23 (n° 300, 320) : « Visual Studio Code » -> « code », d'après son raccourci du menu Démarrer."""
    n = " ".join(sans_accents(str(nom).lower()).split())
    if n in _PROGRAMMES_WINDOWS:
        return _PROGRAMMES_WINDOWS[n]
    try:
        import jarvis_commandes
        entree = jarvis_commandes._menu_demarrer().get(n)
        return cible_du_raccourci(entree[1]) if entree and str(entree[1]).lower().endswith(".lnk") else ""
    except Exception:
        return ""


_PARTAGES = {"explorer", "cmd", "powershell", "pythonw", "python", "javaw", "java", "update", "rundll32", "msedge_proxy", "chrome_proxy", "launcher"}


def trouver(nom, seuil=SEUIL):
    """La fenêtre ouverte dont le titre ou le programme ressemble le plus à « nom », ou None."""
    if seuil >= SEUIL_FERMER:
        logiciel = trouver_logiciel(nom)
        if logiciel:
            return logiciel
        vise = programme_vise(nom)
        if vise and vise not in _PARTAGES:
            trouvee = next((h for h, _, p in fenetres() if (p or "").lower().removesuffix(".exe") == vise), None)
            if trouvee:
                return trouvee
    return meilleur(nom, [(hwnd, _noms(titre, programme)) for hwnd, titre, programme in fenetres()], seuil)


user32.GetAncestor.restype = ctypes.c_void_p
user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]


def principale(hwnd):
    """2.23 (n° 274, 381) : la fenêtre du logiciel, pas la petite fenêtre de question qu'il a posée devant."""
    try:
        r = user32.GetAncestor(hwnd, 3)
        return r if r and r != hwnd and user32.IsWindowVisible(r) and _texte(r) else hwnd
    except Exception:
        return hwnd


def question_ouverte(hwnd):
    """Le titre de la petite fenêtre du logiciel qui attend une réponse, ou "" : tant qu'elle est là, la grande est bloquée."""
    try:
        if not user32.IsWindow(hwnd) or user32.IsWindowEnabled(hwnd):
            return ""
        for h, titre, _p in fenetres():
            if h != hwnd and principale(h) == hwnd:
                return titre
        return "une petite fenêtre"
    except Exception:
        return ""


def taille_fixe(hwnd):
    """Vrai si la fenêtre a une taille fixe (ni bord à tirer, ni bouton pour agrandir) : la déplacer, jamais l'étirer (n° 376)."""
    try:
        style = user32.GetWindowLongW(hwnd, -16)
        return isinstance(style, int) and not style & 0x00040000 and not style & 0x00010000 and bool(style & 0x00C00000)
    except Exception:
        return False


def nom_court(hwnd):
    """Nom à prononcer pour une fenêtre : la dernière partie de son titre (« ... - Google Chrome »)."""
    titre = _texte(hwnd)
    morceaux = [p.strip() for p in re.split(r"\s[-–—|]\s", titre) if p.strip()]
    nom = morceaux[-1] if morceaux else titre
    if re.fullmatch(r"(?:confirmer|confirmation|error|erreur|attention|warning|question|enregistrer|avertissement|information|login|bienvenue.*)", nom, re.I):
        try:                                       # 2.23 (n° 83) : une petite fenêtre du logiciel : le nom du logiciel, pas « Confirmer »
            import jarvis_web
            programme = (_programme(hwnd) or "").lower()
            nom = jarvis_web.nom_navigateur(programme) if programme in _NAVIGATEURS else (programme.capitalize() or nom)
        except Exception:
            pass
    return nom if 0 < len(nom) <= 30 else "la fenêtre"


def contexte(maximum=8):
    """Note donnée à Claude avec chaque demande : la fenêtre active et les autres fenêtres ouvertes."""
    ouvertes = fenetres()
    if not ouvertes:
        return ""
    devant = active()
    noms = []
    for hwnd, titre, programme in ouvertes:
        nom = nom_court(hwnd)
        nom = programme or "fenêtre" if nom == "la fenêtre" else nom
        if hwnd != devant and nom not in noms:
            noms.append(nom)
    note = "(Sur l'écran de " + jarvis_config.NOM
    if devant:
        note += " : fenêtre active « " + _texte(devant)[:70] + " »"
    if noms:
        note += " ; autres fenêtres ouvertes : " + ", ".join(noms[:maximum])
    return note + ".) "


# ---------- Actions ----------

def _touche(*codes):
    for code in codes:
        user32.keybd_event(code, 0, 0, 0)
    for code in reversed(codes):
        user32.keybd_event(code, 0, 2, 0)


def premier_plan(hwnd):
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)
    if user32.GetForegroundWindow() == hwnd:      # déjà devant : rien à faire (un appui sur Alt y ouvrirait son menu)
        return
    _touche(0xE8)                                 # 2.23 : une touche sans effet : Windows autorise alors le changement (Alt ouvrait
    #                                               le menu de la fenêtre devant, et la frappe suivante s'y perdait)
    user32.SetForegroundWindow(hwnd)


def agrandir(hwnd):
    premier_plan(hwnd)
    user32.ShowWindow(hwnd, 3)


def reduire(hwnd):
    user32.ShowWindow(hwnd, 6)


def restaurer(hwnd):
    premier_plan(hwnd)
    user32.ShowWindow(hwnd, 9)


def fermer(hwnd):
    user32.PostMessageW(hwnd, 0x0010, 0, 0)       # fermeture normale : l'application peut proposer d'enregistrer


_placement = {"note": ""}


def _place_de(hwnd):
    r = ctypes.wintypes.RECT()
    return (r.left, r.top, r.right, r.bottom) if user32.GetWindowRect(hwnd, ctypes.byref(r)) else None


def _recaler(hwnd, cote, zone, avant):
    """2.23 (n° 239, 286, 373, 374) : une fenêtre qui refuse d'être étroite est collée au bord sans dépasser de l'écran."""
    time.sleep(0.12)
    place = _place_de(hwnd)
    if not place or cote not in ("gauche", "droite"):
        return
    g, h, d, b = place
    largeur, moitie = d - g, (zone.right - zone.left) * 0.6
    if cote == "droite" and d > zone.right + 20 and largeur <= zone.right - zone.left:
        user32.SetWindowPos(hwnd, None, zone.right - largeur, h, 0, 0, 0x0001 | 0x0004 | 0x0040)     # sans changer la taille
    if largeur > moitie:
        _placement["note"] = "large"


def placer(hwnd, cote):
    """Place la fenêtre sur une moitié de l'écran : « gauche », « droite », « haut » ou « bas »."""
    _placement["note"] = ""
    zone = ctypes.wintypes.RECT()
    user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(zone), 0)
    x, y, l, h = zone.left, zone.top, zone.right - zone.left, zone.bottom - zone.top
    if cote == "gauche":
        l //= 2
    elif cote == "droite":
        x, l = x + l // 2, l - l // 2
    elif cote == "haut":
        h //= 2
    else:
        y, h = y + h // 2, h - h // 2
    premier_plan(hwnd)
    user32.ShowWindow(hwnd, 9)
    time.sleep(0.05)
    avant = _place_de(hwnd)
    if avant and taille_fixe(hwnd):                      # 2.23 (n° 376) : HWiNFO, TreeSize… : déplacée, jamais étirée
        largeur, hauteur = avant[2] - avant[0], avant[3] - avant[1]
        x = zone.right - largeur if cote == "droite" else zone.left if cote == "gauche" else avant[0]
        y = zone.bottom - hauteur if cote == "bas" else zone.top if cote == "haut" else avant[1]
        user32.SetWindowPos(hwnd, None, max(zone.left, x), max(zone.top, y), 0, 0, 0x0001 | 0x0004 | 0x0040)
        _placement["note"] = "fixe"
        return
    user32.SetWindowPos(hwnd, None, x, y, l, h, 0x0004 | 0x0040)
    _recaler(hwnd, cote, zone, avant)


# ----- 1.85 : Jarvis regarde si l'action a vraiment eu lieu avant de dire « c'est fait » -----

PHRASE_NON_VERIFIE = "Je l'ai lancé, mais je ne peux pas le confirmer."


def _constate(verifie, attente=1.5):
    resultat = _constate_windows(verifie, attente)
    try:
        import sys
        r = sys.modules.get("jarvis_rapports")
        if r:
            r.diagnostic("fenetre", {True: "confirme", False: "non_constate", None: "inconnu"}[resultat])
    except Exception:
        pass
    return resultat


def _constate_windows(verifie, attente=1.5):
    """True : le contrôle voit l'état voulu (on attend un peu qu'il arrive). False : il ne le voit pas.
    None : impossible à contrôler (Windows ne répond pas, fenêtre disparue...)."""
    fin = time.time() + attente
    try:
        while True:
            if verifie():
                return True
            if time.time() >= fin:
                return False
            time.sleep(0.1)
    except Exception:
        return None


def _controle_placement(hwnd, cote):
    zone = ctypes.wintypes.RECT()
    user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(zone), 0)
    r = ctypes.wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(r)):
        raise OSError("fenêtre illisible")
    largeur, hauteur = zone.right - zone.left, zone.bottom - zone.top
    if _placement["note"] or cote in ("gauche", "droite"):         # 2.23 : collée au bon bord, même si le logiciel la garde plus large
        colle = {"gauche": abs(r.left - zone.left), "droite": abs(r.right - zone.right), "haut": abs(r.top - zone.top), "bas": abs(r.bottom - zone.bottom)}[cote] <= 24
        if _placement["note"]:
            return colle
    if cote in ("gauche", "droite"):
        return (r.right - r.left) <= largeur * 0.6
    return (r.bottom - r.top) <= hauteur * 0.6


_CONTROLES = {}     # action -> contrôle (rempli plus bas, une fois les actions définies)


def _fenetre_cachee(hwnd):
    """La fenêtre existe encore mais n'est plus affichée (application rangée près de l'horloge)."""
    try:
        return bool(user32.IsWindow(hwnd)) and not user32.IsWindowVisible(hwnd)
    except Exception:
        return False


def verifier_action(action, hwnd, nom, phrase_ok, *args):
    """Phrase à dire pour une action de fenêtre : la phrase d'origine si le contrôle la confirme, un échec clair
    si la fenêtre n'a pas changé, ou « je ne peux pas le confirmer » quand on ne peut pas regarder."""
    controle = _CONTROLES.get(action)
    if controle is None:
        return phrase_ok
    etat = _constate(lambda: controle(hwnd, *args))
    if etat is True:
        if action is fermer and _fenetre_cachee(hwnd) and not _constate(lambda: not user32.IsWindow(hwnd), 1.2) and \
                (_programme(hwnd) or "").lower() not in ("explorer", "systemsettings", "applicationframehost"):       # 2.23 (n° 263)
            # 2.20 : Discord, Steam, Teams… cachent leur fenêtre près de l'horloge au lieu de s'arrêter : c'est dit tel quel
            if nom == "la fenêtre":
                nom = ""
            return f"La fenêtre de {nom or 'cette application'} est fermée. L'application reste en arrière-plan, près de l'horloge."
        return phrase_ok
    nom = nom or "la fenêtre"
    if etat is None:
        return PHRASE_NON_VERIFIE
    if action is fermer:
        attend = question_ouverte(hwnd)                      # 2.23 (n° 381) : la vraie raison, quand Windows la donne
        if attend and attend != "une petite fenêtre":
            return f"Je l'ai demandé, mais {nom} attend une réponse dans sa petite fenêtre : « {attend[:60]} »."
        return f"Je l'ai demandé, mais {nom} est encore ouverte : elle te propose peut-être d'enregistrer."
    return f"Je l'ai demandé, mais {nom} n'a pas changé : ça n'a pas marché."


class _InfoEcran(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_ulong), ("ecran", ctypes.wintypes.RECT), ("travail", ctypes.wintypes.RECT),
                ("drapeaux", ctypes.c_ulong)]


def ecrans():
    """Les zones de travail des écrans, de gauche à droite : [(gauche, haut, droite, bas, identifiant)]."""
    liste = []
    rappel_type = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)

    def rappel(ecran, dc, rect, donnees):
        info = _InfoEcran()
        info.cbSize = ctypes.sizeof(_InfoEcran)
        if user32.GetMonitorInfoW(ctypes.c_void_p(ecran), ctypes.byref(info)):
            z = info.travail
            liste.append((z.left, z.top, z.right, z.bottom, ecran))
        return 1

    user32.EnumDisplayMonitors.argtypes = [ctypes.c_void_p, ctypes.c_void_p, rappel_type, ctypes.c_void_p]
    user32.EnumDisplayMonitors(None, None, rappel_type(rappel), None)
    liste.sort(key=lambda e: (e[0], e[1]))
    return liste


def vers_autre_ecran(hwnd, sens="autre", *, cible=None):
    """Envoie la fenêtre sur un autre écran, à la même place relative et à la même taille (agrandie, elle reste agrandie).
    sens : « autre » (l'écran suivant, en boucle), « droite » ou « gauche ». Renvoie « ok », « un_seul » ou « deja »."""
    zones = ecrans()
    if len(zones) < 2:
        return "un_seul"
    user32.MonitorFromWindow.restype = ctypes.c_void_p
    user32.MonitorFromWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    courant = user32.MonitorFromWindow(hwnd, 2)          # l'écran le plus proche, même si la fenêtre est à cheval
    i = next((k for k, z in enumerate(zones) if z[4] == courant), 0)
    if cible is not None:
        j = next((k for k, z in enumerate(zones) if z[4] == cible), None)
        if j is None or courant != zones[i][4]:
            return "absent"
        if j == i:
            return "deja"
    elif sens == "droite":
        j = i + 1
    elif sens == "gauche":
        j = i - 1
    else:
        j = (i + 1) % len(zones)
    if not 0 <= j < len(zones):
        return "deja"
    maximisee = bool(user32.IsZoomed(hwnd))
    premier_plan(hwnd)
    if maximisee:
        user32.ShowWindow(hwnd, 9)
        time.sleep(0.05)
    r = ctypes.wintypes.RECT()
    user32.GetWindowRect(ctypes.c_void_p(hwnd), ctypes.byref(r))
    a, n = zones[i], zones[j]
    la, ha, ln, hn = a[2] - a[0], a[3] - a[1], n[2] - n[0], n[3] - n[1]
    largeur = max(200, min(ln, round((r.right - r.left) * ln / max(la, 1))))
    hauteur = max(150, min(hn, round((r.bottom - r.top) * hn / max(ha, 1))))
    x = n[0] + min(max(0, round((r.left - a[0]) * ln / max(la, 1))), ln - largeur)
    y = n[1] + min(max(0, round((r.top - a[1]) * hn / max(ha, 1))), hn - hauteur)
    fait = user32.SetWindowPos(hwnd, None, x, y, largeur, hauteur, 0x0004 | 0x0040)
    if maximisee:
        time.sleep(0.05)
        user32.ShowWindow(hwnd, 3)
    return "echec" if fait == 0 else "ok"


def afficher_bureau():
    _touche(0x5B, 0x44)                           # Windows + D


def fenetre_precedente():
    _touche(0x12, 0x09)                           # Alt + Tab


def _premier_plan():
    return user32.GetForegroundWindow()


def _classe_verifiee(hwnd):
    # (Jarvis 2 : s'appelait aussi _classe et remplaçait celle du haut : la liste des fenêtres pouvait s'arrêter net)
    tampon = ctypes.create_unicode_buffer(64)
    if not hwnd or not user32.GetClassNameW(hwnd, tampon, 64):
        raise OSError("classe illisible")
    return tampon.value


def _bureau_visible():
    return _classe_verifiee(_premier_plan()) in ("WorkerW", "Progman")


# ---------- Commandes à la voix ----------

# Retours 2.15/2.16 : « YouTube en plein écran », « active le mode plein écran de YouTube », « mets la page Chrome en plein
# écran » partaient à l'IA, qui échouait
_PLEIN_ECRAN_NU = (r"^\W*(?:jarvis\W+)?(?:(?:la |cette |ma )?(?:page|fenêtre|application|appli) )?(?:de |d')?[\w.+' -]{2,30}? en plein écran\W*$|"
                   r"\b(?:active[rz]?|activer|lance[rz]?|passe[rz]?)\b.{0,12}\bmode plein écran\b|"
                   r"\b(?:je veux|je voudrais|j'aimerais)\b.{0,30}\ben plein écran\b")
_NAVIGATEURS = {"chrome", "msedge", "firefox", "brave", "opera", "opera_gx", "vivaldi", "librewolf", "waterfox", "arc"}
_SITE_OU_NAVIGATEUR = r"\b(?:youtube|netflix|chrome|google chrome|firefox|edge|brave|opera|navigateur|internet|deezer|spotify|twitch)\b"
_ONGLET_NOMME = re.compile(r"\b(?:ferme|fermer|fermes)[- ]?(?:moi )?\s*(?:la |l'|cette |cet |le |mon |ma )?(?:page|onglet|site)\s+"
                           r"(?:web |internet )?(?:de |du |d'|sur )?(?P<nom>[\w.+' -]{2,40}?)\W*$")
_AGRANDIR = (r"\b(agrandis|agrandir|agrandit|maximise|maximiser)\b|" + _PLEIN_ECRAN_NU + "|"
             r"\b(mets|mettre|met|passe|passer|affiche|ouvre)\b.*\b(plein écran|grand écran|grande? fenêtre|en grande?|en entier)\b|"
             # 2.17 (corpus E) : « fais prendre tout l'écran à cette fenêtre », « que la fenêtre prenne tout l'écran »
             r"\b(?:prendre|prend|prenne|occuper|occupe)\s+tout l'écran\b")
_REDUIRE = (r"\b(réduis|réduire|réduit|minimise|minimiser)\b|"
            r"\b(mets|mettre|passe)\b.*\b(en petit|dans la barre des tâches)\b|"
            r"\b(mets|mettre|met|passe|passer|envoie|renvoie)\b.*(?:\ben |à l.|a l.)arri[eè]re[- ]plan\b")  # 2.17 (obj. 12)
_RESTAURER = r"\b(restaure|restaurer)\b|\b(taille|fenêtre) normale\b"
_PLACER = r"\b(mets|mettre|met|place|placer|déplace|cale|colle)\b.*\b(à gauche|à droite|en haut|en bas)\b"
_DEVANT = r"\b(mets|mettre|met|passe|affiche|montre|ramène|remets)\b.*\b(au premier plan|devant|en avant)\b"
_FERMER = r"\b(ferme|fermer|fermes)\b"
# 2.17 (corpus D/E) : « réduis toutes les fenêtres » ne réduisait qu'une fenêtre, « cache toutes les fenêtres » rien
_BUREAU = (r"\b(affiche|montre|montre-moi|reviens)\b.*\bbureau\b|\b(réduis|cache|minimise) tout\b|"
           r"\b(?:réduis|réduire|cache|cacher|minimise|minimiser|masque|masquer)[- ]?(?:moi )?(?:toutes )?(?:les|mes) fenêtres\b|"
           r"\b(?:réduis|cache|minimise|masque) toutes les fenêtres\b")
_SUIVANTE = r"\b(change de fenêtre|fenêtre (suivante|précédente)|autre fenêtre)\b"
# 1.81 : « sur l'autre écran », « sur mon deuxième écran », « vers l'écran de droite », « à l'écran de gauche »
_AUTRE_ECRAN = (r"(?:(?:sur|vers|dans|à|a)\s+)?(?:(?:l'|le |mon |ton |un |cet |ce )\s*)?(?:autre|deuxième|deuxieme|second|seconde|2e|2ème|"
                r"suivant|secondaire)\s+(?:écran|ecran|moniteur)\b|"
                r"(?:(?:sur|vers|dans|à|a)\s+)?(?:l'|le |mon |ton )\s*(?:écran|ecran|moniteur)\s+(?:de |à |a |du côté )?(?:droite|gauche)\b|"
                r"(?:(?:sur|vers|à|a)\s+)?(?:l'|le )?(?:écran|ecran|moniteur)\s+(?:de |à |a )(?:droite|gauche)\b")
_VERBE_ECRAN = r"\b(mets|mettre|met|place|placer|déplace|déplacer|deplace|envoie|envoyer|passe|passer|bouge|bouger|pousse|transfère|transfere|glisse|ramène)\b"
_AUTRE_SUJET = r"\b(son|volume|musique|luminosité|chanson|vidéo|texte|police|image|photo|prix|minuteur|rappel)\b"
# Mots qui ne font pas partie du nom de l'application
_MOTS_COMMANDE = (r"\b(jarvis|est-ce que|tu peux|peux-tu|s'il te plaît|stp|moi|agrandis|agrandir|agrandit|maximise|maximiser|"
                  r"réduis|réduire|réduit|minimise|minimiser|restaure|restaurer|mets|mettre|met|passe|passer|affiche|"
                  r"montre|ramène|remets|place|placer|déplace|déplacer|deplace|envoie|envoyer|bouge|bouger|pousse|transfère|"
                  r"transfere|glisse|cale|colle|ouvre|ferme|fermer|fermes|"
                  r"en mode plein écran|mode plein écran|activer|activez|actives|lance|lancer|je veux|je voudrais|j'aimerais|"
                  r"la page|cette page|ma page|page|"
                  r"en plein écran|plein écran|en grand écran|grand écran|en grande fenêtre|en grand fenêtre|"
                  r"grande fenêtre|en grande|en grand|en entier|en petit|dans la barre des tâches|taille normale|"
                  r"en arrière-plan|en arrière plan|en arriere-plan|en arriere plan|à l'arrière-plan|arrière-plan|"
                  r"arriere-plan|arrière plan|arriere plan|renvoie|"
                  r"à gauche|à droite|en haut|en bas|au premier plan|devant|en avant|"
                  r"la fenêtre|cette fenêtre|ma fenêtre|une fenêtre|fenêtre|l'application|cette application|"
                  r"application|appli|logiciel|programme|active|actuelle|en cours|de l'écran|sur l'écran|"
                  r"écran|ecran|grande|grand|plein|pleine|taille|moitié|partie|côté|"
                  r"à|a|sur|dans|en|au|"
                  r"le|la|les|l'|de|du|des|d'|un|une|ça|ca|cela|aussi|maintenant|et)\b")


def _cible(t, seuil=SEUIL):
    """Renvoie (fenêtre, nom à prononcer), ou (None, None) si le nom donné ne correspond à aucune
    fenêtre ouverte (la demande est alors laissée à Claude)."""
    nom = " ".join(re.sub(_MOTS_COMMANDE, " ", t).replace("'", " ").split()).strip(" .,!?")
    if not nom:
        hwnd = active() or _derniere()
        return (hwnd, nom_court(hwnd)) if hwnd else (None, "")
    hwnd = trouver(nom, seuil)
    return (hwnd, nom_court(hwnd)) if hwnd else (None, None)


def _nom_de_page(t, hwnd):
    """2.22 : le nom dit n'est que dans le TITRE d'une page de navigateur (« ferme Discord », un onglet Discord dans Chrome).
    Renvoie ce nom, ou None si la personne parle bien du navigateur, ou d'un autre programme."""
    programme = next((p for h, _t, p in fenetres() if h == hwnd), "") or ""
    if programme.lower() not in _NAVIGATEURS:
        return None
    nom = " ".join(re.sub(_MOTS_COMMANDE, " ", t).replace("'", " ").split()).strip(" .,!?")
    nom = re.sub(r"\b(?:compl[èe]tement|totalement|enti[èe]rement|vraiment|pour de bon)\b", " ", nom).strip()
    if not nom or any(ressemblance(nom, x) >= 0.8 for x in (programme, "chrome", "google chrome", "edge", "microsoft edge", "firefox", "mozilla firefox", "brave", "opera",
                                                              "vivaldi", "navigateur", "internet", "navigateur internet")):
        return None
    return nom


def trouver_nom(t, seuil=SEUIL):
    """Le nom d'application contenu dans la demande, s'il désigne une fenêtre ouverte (sinon None)."""
    nom = " ".join(re.sub(_MOTS_COMMANDE, " ", t).replace("'", " ").split()).strip(" .,!?")
    return trouver(nom, seuil) if nom else None


# ---------- Vrai plein écran d'une vidéo (à ne pas confondre avec « agrandir une fenêtre ») ----------
# Agrandir = la fenêtre occupe l'écran, barre des tâches visible. Plein écran vidéo = le lecteur recouvre tout l'écran
# (touche F du lecteur). La touche n'est envoyée que vers une cible sûre : UNE fenêtre de navigateur dont l'onglet
# affiché porte le nom du service vidéo, mise devant et constatée devant. Sinon : aucune touche, et la limite est dite.
_SITES_VIDEO = {"youtube": "YouTube", "netflix": "Netflix", "twitch": "Twitch", "prime video": "Prime Video",
                "disney": "Disney+", "dailymotion": "Dailymotion", "molotov": "Molotov", "arte": "Arte",
                "mycanal": "myCANAL", "france tv": "france.tv"}
_SITE_VIDEO = re.compile(r"\b(" + "|".join(re.escape(x) for x in _SITES_VIDEO) + r")\b")
_VEUT_FENETRE = re.compile(r"\b(?:fenêtre|fenetre|agrandis|agrandir|agrandit|maximise|maximiser|en grande?|grande? fenêtre|"
                           r"en entier|tout l'écran)\b")
_SORTIR_PLEIN_ECRAN = re.compile(r"\b(?:quitte[rz]?|sors|sortir|sortez|enlève|enlever|retire[rz]?|désactive[rz]?|arrête[rz]?|"
                                 r"coupe[rz]?|annule[rz]?)\b.{0,20}\bplein écran\b")
_AIDE_AGRANDIR = "Pour seulement agrandir une fenêtre : « agrandis », suivi de son nom."


def _couvre_ecran(hwnd):
    """True si la fenêtre recouvre exactement son écran (vrai plein écran) ; une fenêtre agrandie laisse la barre des
    tâches, ou dépasse de quelques points : ce n'est pas un plein écran."""
    r = ctypes.wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(r)):
        raise OSError("fenêtre illisible")
    info = _InfoEcran()
    info.cbSize = ctypes.sizeof(_InfoEcran)
    if not user32.GetMonitorInfoW(ctypes.c_void_p(_ecran_de(hwnd)), ctypes.byref(info)):
        raise OSError("écran illisible")
    e = info.ecran
    return (r.left, r.top, r.right, r.bottom) == (e.left, e.top, e.right, e.bottom)


def _onglets_video(cle):
    """Les fenêtres de navigateur dont l'onglet AFFICHÉ est celui du service ; pour YouTube, seulement une vidéo
    (la page d'accueil s'appelle « YouTube » tout court : la touche F n'y ferait rien d'utile)."""
    trouvees, accueil = [], False
    for hwnd, titre, programme in fenetres():
        if (programme or "").lower() not in _NAVIGATEURS:
            continue
        propre = sans_accents(re.sub(r"^\s*\(\d+\+?\)\s*", "", titre or ""))
        if not re.search(r"\b" + re.escape(cle) + r"\b", propre):
            continue
        if cle == "youtube" and re.match(r"youtube\b", propre):
            accueil = True
            continue
        trouvees.append(hwnd)
    return trouvees, accueil


def _plein_ecran_video(cle):
    """« YouTube en plein écran », « active le mode plein écran de Netflix » : la touche F, vers une cible sûre seulement."""
    site = _SITES_VIDEO[cle]
    trouvees, accueil = _onglets_video(cle)
    if not trouvees:
        if accueil:
            return (f"{site} est ouvert, mais son onglet affiché n'est pas une vidéo : je n'ai appuyé sur aucune touche. "
                    "Une fois la vidéo lancée, redemander le plein écran, ou appuyer sur la touche F.")
        return (f"Je ne vois pas de vidéo {site} affichée dans un navigateur : je n'ai appuyé sur aucune touche. "
                f"Le plein écran d'une vidéo demande que son onglet soit affiché. {_AIDE_AGRANDIR}")
    hwnd = trouvees[0]
    if len(trouvees) > 1:
        devant = user32.GetForegroundWindow()
        if devant not in trouvees:                     # plusieurs vidéos possibles : on ne devine pas
            return (f"Je vois plusieurs fenêtres {site} : je n'ai appuyé sur aucune touche. "
                    "Mettre devant la bonne vidéo, puis redemander le plein écran.")
        hwnd = devant
    return _basculer_plein_ecran(hwnd, f"la vidéo {site}", site)


def _basculer_plein_ecran(hwnd, quoi, ou):
    """La touche F vers UNE fenêtre déjà choisie : jamais si elle est déjà en plein écran (F en ferait sortir), jamais si
    elle n'a pas pu être mise devant ; le résultat est contrôlé et dit."""
    try:
        if _couvre_ecran(hwnd):
            return f"{quoi[0].upper() + quoi[1:]} est déjà en plein écran. Pour en sortir : touche Échap."
    except Exception:
        return (f"Je n'arrive pas à lire l'état de la fenêtre de {quoi} : je n'ai appuyé sur aucune touche. "
                "Sur la vidéo, la touche F met le plein écran.")
    premier_plan(hwnd)
    if _constate(lambda: user32.GetForegroundWindow() == hwnd) is not True:
        return f"Je n'ai pas pu mettre {quoi} devant : je n'ai appuyé sur aucune touche."
    _touche(0x46)                                      # F : plein écran du lecteur (YouTube, Netflix, Twitch, VLC...)
    etat = _constate(lambda: _couvre_ecran(hwnd))
    if etat is True:
        return f"{quoi[0].upper() + quoi[1:]} est en plein écran. Pour en sortir : touche Échap."
    if etat is None:
        return PHRASE_NON_VERIFIE
    return (f"J'ai appuyé sur F dans {ou}, mais la vidéo n'est pas passée en plein écran. "
            "Un clic sur la vidéo, puis redemander ; ou un double-clic sur la vidéo.")


def plein_ecran_video(cle=None):
    """Entrée commune du plein écran vidéo (jarvis_demandes1412 y passe aussi). cle : le service nommé (« youtube »), ou
    None pour « la vidéo » : la vidéo de devant, sinon la seule vidéo affichée ; plusieurs sans aucune devant, ou
    aucune : aucune touche."""
    if cle in _SITES_VIDEO:
        return _plein_ecran_video(cle)
    trouvees = []
    for service in _SITES_VIDEO:
        trouvees += [h for h in _onglets_video(service)[0] if h not in trouvees]
    trouvees += [h for h, _, programme in fenetres() if (programme or "").lower() == "vlc" and h not in trouvees]
    if not trouvees:
        return ("Je ne vois pas de vidéo devant, ni affichée dans un navigateur : je n'ai appuyé sur aucune touche. "
                "Mettre l'onglet de la vidéo devant, puis redemander ; ou appuyer sur la touche F.")
    devant = user32.GetForegroundWindow()
    if devant in trouvees:
        hwnd = devant
    elif len(trouvees) == 1:
        hwnd = trouvees[0]
    else:
        return ("Je vois plusieurs vidéos ouvertes, et aucune n'est devant : je n'ai appuyé sur aucune touche. "
                "Mettre devant la bonne vidéo, puis redemander le plein écran.")
    return _basculer_plein_ecran(hwnd, "la vidéo", "la vidéo")


def _a_jarvis(hwnd):
    """Vrai si cette fenêtre appartient à ce Jarvis (réacteur, case écrite) : même programme en cours."""
    try:
        pid = ctypes.c_ulong(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return bool(hwnd) and pid.value == os.getpid()
    except Exception:
        return False


def _sortir_plein_ecran():
    """« quitte le plein écran » : Échap, seulement si la fenêtre de devant est un navigateur vraiment en plein écran
    (jamais vers un jeu ou une autre application, où Échap ferait autre chose)."""
    try:
        devant = user32.GetForegroundWindow()
        ouvertes = fenetres()
        programme = next(((p or "").lower() for h, _, p in ouvertes if h == devant), "")
        if programme not in _NAVIGATEURS and _a_jarvis(devant):       # 2.23 : la case écrite de Jarvis a pris la main
            pleins = [h for h, _, p in ouvertes if (p or "").lower() in _NAVIGATEURS and _couvre_ecran(h)]
            if len(pleins) == 1:
                premier_plan(pleins[0])
                if _constate(lambda: user32.GetForegroundWindow() == pleins[0]) is True:
                    devant = pleins[0]
                    programme = next(((p or "").lower() for h, _, p in ouvertes if h == devant), "")
        sur = bool(devant) and programme in _NAVIGATEURS and _couvre_ecran(devant)
    except Exception:
        sur = False
    if not sur:
        return ("Je ne vois pas de vidéo en plein écran devant, dans un navigateur : je n'ai appuyé sur aucune touche. "
                "Pour en sortir : touche Échap.")
    _touche(0x1B)                                      # Échap
    etat = _constate(lambda: not _couvre_ecran(devant))
    if etat is False and user32.GetForegroundWindow() == devant:      # 2.23 (n° 90) : mis par F11, seul F11 en sort
        _touche(0x7A)
        etat = _constate(lambda: not _couvre_ecran(devant))
    if etat is True:
        return "C'est fait, ce n'est plus en plein écran."
    if etat is None:
        return PHRASE_NON_VERIFIE
    return "J'ai appuyé sur Échap puis sur F11, mais la fenêtre est toujours en plein écran : ça n'a pas marché."


def _fermer_onglet_nomme(nom):
    """« ferme la page YouTube » : seulement l'onglet AFFICHÉ d'un navigateur dont le titre porte ce nom (Ctrl+W).
    Jamais la fenêtre entière, jamais une autre application. Sans onglet de ce nom devant : rien n'est fermé."""
    nom = re.sub(r"\s*(?:s'il (?:te|vous) pla[iî]t|stp|svp|maintenant|merci)\W*$", "", nom).strip(" .,!?")
    if not nom or re.fullmatch(r"(?:en cours|actuelle?|active|ouverte?|courante?|ici|la|ca|ça|web|internet|(?:du |de mon )?navigateur|"
                               r"(?:google )?chrome|firefox|edge|brave|opera)", nom):
        return None                                    # onglet actif ou navigateur entier : chemins habituels
    # le nom se compare au TITRE de l'onglet affiché, jamais au nom du programme
    candidats = [(hwnd, _noms(titre, programme)[1:]) for hwnd, titre, programme in fenetres()
                 if (programme or "").lower() in _NAVIGATEURS]
    if nom.lower() == "netflix":
        proches = [hwnd for hwnd, noms in candidats if re.search(r"\bnetflix\b", noms[0], re.I)]
    else:
        proches = [hwnd for hwnd, noms in candidats if max((ressemblance(nom, n) for n in noms if n), default=0.0) >= SEUIL_FERMER]
    hwnd = proches[0] if len(proches) == 1 else None
    if len(proches) > 1:
        devant = user32.GetForegroundWindow()
        if devant not in proches:                      # plusieurs onglets possibles : on ne devine pas
            return (f"Je vois plusieurs onglets « {nom} » : je n'ai rien fermé. Mets devant celui à fermer, puis dis « ferme l'onglet ».")
        hwnd = devant
    if not hwnd:
        return (f"Je ne vois pas d'onglet « {nom} » affiché dans un navigateur : je n'ai rien fermé. "
                "Mets cet onglet devant, puis dis « ferme l'onglet ».")
    premier_plan(hwnd)
    if _constate(lambda: user32.GetForegroundWindow() == hwnd) is not True:
        return "Je n'ai pas pu mettre cet onglet devant : je n'ai rien fermé."
    if nom.lower() == "netflix" and (not re.search(r"\bnetflix\b", _texte(hwnd), re.I)
                                     or user32.GetForegroundWindow() != hwnd):
        return "L’onglet affiché a changé. Je n’ai rien fermé."
    _touche(0x11, 0x57)                                # Ctrl+W : l'onglet affiché, pas la fenêtre
    if re.fullmatch(r"youtube|twitch|netflix|deezer|spotify", nom.lower()) and _reste_un_onglet(hwnd, nom):
        import jarvis_commandes                        # 2.23 (n° 236) : la vidéo d'avant réapparaît et joue
        jarvis_commandes.demander_confirmation(lambda: _fermer_onglet_nomme(nom))
        return f"Je ferme l'onglet {nom}. Il reste un autre onglet {nom} derrière : je le ferme aussi ?"
    return f"Je ferme l'onglet {nom}."


def _reste_un_onglet(hwnd, nom, attente=1.2):
    """Vrai si, l'onglet fermé, la même fenêtre montre encore une page de ce nom."""
    time.sleep(attente)
    try:
        return bool(user32.IsWindow(hwnd)) and re.search(rf"\b{re.escape(nom)}\b", _texte(hwnd), re.I) is not None
    except Exception:
        return False


def commande(t):
    """t : la demande en minuscules. Renvoie la phrase à dire, ou None si ce n'est pas pour les fenêtres."""
    if re.search(r"^\W*(?:jarvis\W+)?(?:ferme|fermes|éteins|eteins|éteint|quitte|arrête)[- ](?:toi|vous)\b", t):
        return None          # « ferme-toi » parle de Jarvis (mise en veille), jamais d'une fenêtre (« Trois petites questions »)
    if re.search(_AUTRE_SUJET, t):
        return None
    onglet = _ONGLET_NOMME.search(t)
    if onglet and not re.search(r"\b(?:toutes?|tous)\b", t):
        reponse = _fermer_onglet_nomme(onglet["nom"].strip())
        if reponse:
            return reponse
    # Le vrai plein écran d'une vidéo n'est pas l'agrandissement d'une fenêtre (« agrandis YouTube » reste une fenêtre)
    if re.search(r"\bplein écran\b", t):
        try:
            lecteur = active() or _derniere()
            lecteur = lecteur if lecteur and (_programme(lecteur) or "").lower() in ("vlc", "mpc-hc64", "mpc-hc", "potplayermini64") else None
        except Exception:
            lecteur = None
        if _SORTIR_PLEIN_ECRAN.search(t):
            if lecteur and _couvre_ecran(lecteur):           # 2.23 (n° 93) : aussi dans VLC
                premier_plan(lecteur)
                _touche(0x1B)
                return "C'est fait, ce n'est plus en plein écran." if _constate(lambda: not _couvre_ecran(lecteur)) else "J'ai appuyé sur Échap, mais la vidéo est toujours en plein écran."
            return _sortir_plein_ecran()
        if lecteur and re.search(_AGRANDIR, t) and not _VEUT_FENETRE.search(t.replace("plein écran", " ")) and not _SITE_VIDEO.search(sans_accents(t)):
            return _basculer_plein_ecran(lecteur, "la vidéo", nom_court(lecteur))
        video = _SITE_VIDEO.search(sans_accents(t))
        if video and re.search(_AGRANDIR, t) and not _VEUT_FENETRE.search(t.replace("plein écran", " ")):
            return _plein_ecran_video(video.group(1))
    # 2.17 (corpus E) : « fais prendre tout l'écran à cette fenêtre » -> « agrandis la fenêtre » (même cible qu'avant)
    t = re.sub(r"^(\W*(?:jarvis\W+)?)(?:fais |faire )?(?:prendre|prend|prenne|occuper|occupe)\s+tout l'écran\s+(?:à|a)\s+"
               r"(?:cette|la) fenêtre\W*$", r"\1agrandis la fenêtre", t)
    if re.search(_BUREAU, t):
        afficher_bureau()                              # 1.85 : on regarde si le bureau est bien devant
        etat = _constate(_bureau_visible)
        if etat is None:
            return PHRASE_NON_VERIFIE
        return "Voilà le bureau." if etat else "Je l'ai demandé, mais le bureau ne s'est pas affiché : ça n'a pas marché."
    if re.search(_SUIVANTE, t):
        try:
            avant = _premier_plan()
        except Exception:
            avant = None
        fenetre_precedente()                           # 1.85 : on regarde si une autre fenêtre est passée devant
        etat = None if avant is None else _constate(lambda: _premier_plan() not in (0, None, avant))
        if etat is None:
            return PHRASE_NON_VERIFIE
        return "C'est fait." if etat else "Je l'ai demandé, mais la fenêtre de devant n'a pas changé : ça n'a pas marché."
    ecran = re.search(_AUTRE_ECRAN, t)                 # 1.81 : « déplace la fenêtre sur l'autre écran »
    if ecran and re.search(_VERBE_ECRAN, t):
        sens = "droite" if re.search(r"\bdroite\b", t) else "gauche" if re.search(r"\bgauche\b", t) else "autre"
        hwnd, nom = _cible(t[:ecran.start()] + " " + t[ecran.end():])
        if hwnd is None:
            return None if nom is None else "Aucune fenêtre n'est active."
        avant = _ecran_de(hwnd)
        resultat = vers_autre_ecran(hwnd, sens)
        if resultat == "ok":                           # 1.85 : on regarde sur quel écran la fenêtre est vraiment
            return verifier_action(vers_autre_ecran, hwnd, nom, (
                f"C'est fait, {nom or 'la fenêtre'} est sur l'autre écran." if sens == "autre" else
                f"C'est fait, {nom or 'la fenêtre'} est sur l'écran de {sens}."), avant)
        if resultat == "un_seul":
            return "Je ne vois qu'un seul écran sur ce PC : je ne peux pas déplacer la fenêtre."
        if resultat == "deja":
            return f"{nom or 'La fenêtre'} est déjà sur l'écran de {'droite' if sens == 'droite' else 'gauche'}."
        return PHRASE_NON_VERIFIE
    for motif, action, phrase in ((_PLACER, None, None), (_AGRANDIR, agrandir, "J'agrandis {}."),
                                  (_DEVANT, premier_plan, "Voilà {}."), (_REDUIRE, reduire, "Je réduis {}."),
                                  (_RESTAURER, restaurer, "C'est fait pour {}."), (_FERMER, fermer, "Je ferme {}.")):
        m = re.search(motif, t)
        if not m:
            continue
        if action is fermer:
            # La conversation a déjà résolu les références connues. Une référence
            # encore vague ne désigne pas nécessairement la fenêtre au premier plan.
            from jarvis_comprendre import _VERBE_SEUL
            if _VERBE_SEUL.fullmatch(t):
                return None
        hwnd, nom = _cible(t, SEUIL_FERMER if action is fermer else SEUIL)
        if hwnd is None and nom is None and action is agrandir and re.search(r"\bplein écran\b", t) \
                and re.search(_SITE_OU_NAVIGATEUR, t):
            # un site ou un navigateur nommé, mais aucune fenêtre de ce nom : on le dit (l'IA ne ferait pas mieux)
            return "Je ne vois aucune fenêtre de ce nom ouverte : je n'ai rien agrandi."
        if hwnd is None:
            # nom inconnu : Claude s'en occupe ; aucune fenêtre active : on le dit
            # « ferme la fenêtre » sans fenêtre active : on le dit aussi (sinon la demande partait chez Claude)
            return None if nom is None else (
                "Aucune fenêtre n'est active." if action is not fermer or re.search(r"\b(fenêtre|fenetre)\b", t) else None)
        if motif is _PLACER:
            cote = {"à gauche": "gauche", "à droite": "droite", "en haut": "haut", "en bas": "bas"}[
                re.search(r"à gauche|à droite|en haut|en bas", t).group(0)]
            placer(hwnd, cote)
            suite = {"large": " Ce logiciel ne peut pas être plus étroit : il dépasse la moitié de l'écran.", "fixe": " Sa taille ne peut pas changer, je l'ai seulement déplacée."}.get(_placement["note"], "")
            return verifier_action(placer, hwnd, nom, f"C'est fait, {nom} est {'en ' + cote if cote in ('haut', 'bas') else 'à ' + cote}.{suite}", cote)
        # « ferme » tout seul ne ferme rien : il faut dire quoi (« la fenêtre », un nom d'application)
        if action is fermer and hwnd == active() and not re.search(
                r"\b(fenêtre|ça|ca|cela|application|appli)\b", t) and trouver_nom(t, SEUIL_FERMER) is None:
            return None
        page = _nom_de_page(t, hwnd) if action is fermer and hwnd != active() or action is fermer and trouver_nom(t, SEUIL_FERMER) == hwnd else None
        if page:                       # 2.22 : jamais tout le navigateur pour une page ; au plus l'onglet affiché de ce nom
            return _fermer_onglet_nomme(page) or f"« {page} » n'est qu'une page de ton navigateur : je n'ai rien fermé."
        grande = principale(hwnd) if action in (fermer, agrandir, reduire) else hwnd
        if grande != hwnd:                             # 2.23 (n° 274, 381) : une petite question du logiciel était devant
            hwnd, nom = grande, nom_court(grande)
        attend = question_ouverte(hwnd) if action in (fermer, reduire) else ""
        if attend:
            return f"Une petite fenêtre de {nom} attend ta réponse" + (f" : « {attend[:60]} »" if attend != "une petite fenêtre" else "") + ". Réponds-lui d'abord, puis redemande-le-moi."
        if action is agrandir and taille_fixe(hwnd):   # 2.23 (n° 376)
            premier_plan(hwnd)
            return f"{nom[:1].upper() + nom[1:]} a une taille fixe : cette fenêtre ne peut pas être agrandie."
        dit = f"C'est fait, la fenêtre est fermée." if action is fermer and nom == "la fenêtre" else phrase.format(nom)
        programme = _programme(hwnd) if action is fermer else ""
        action(hwnd)
        reponse = verifier_action(action, hwnd, nom, dit)
        if action is fermer and reponse == dit and programme and programme.lower() not in ("explorer", "applicationframehost") and not re.search(r"\bfen[êe]tre\b", t):
            reste = [h for h, _t, p in fenetres() if h != hwnd and (p or "").lower() == programme.lower()]      # 2.23 (n° 78)
            if reste:
                return dit + (f" Il en reste une autre ouverte." if len(reste) == 1 else f" Il en reste {len(reste)} autres ouvertes.")
        return reponse
    return None


def _ecran_de(hwnd):
    user32.MonitorFromWindow.restype = ctypes.c_void_p
    user32.MonitorFromWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    return user32.MonitorFromWindow(hwnd, 2)


_CONTROLES.update({
    vers_autre_ecran: lambda h, avant: _ecran_de(h) != avant,
    agrandir: lambda h: bool(user32.IsZoomed(h)),
    reduire: lambda h: bool(user32.IsIconic(h)),
    restaurer: lambda h: not user32.IsIconic(h) and not user32.IsZoomed(h),
    premier_plan: lambda h: user32.GetForegroundWindow() == h,
    fermer: lambda h: not user32.IsWindow(h) or not user32.IsWindowVisible(h),   # 2.20 : cachée près de l'horloge = fermée à l'écran
    placer: _controle_placement,
})
