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
    return [programme, titre] + morceaux + mots


def trouver(nom, seuil=SEUIL):
    """La fenêtre ouverte dont le titre ou le programme ressemble le plus à « nom », ou None."""
    return meilleur(nom, [(hwnd, _noms(titre, programme)) for hwnd, titre, programme in fenetres()], seuil)


def nom_court(hwnd):
    """Nom à prononcer pour une fenêtre : la dernière partie de son titre (« ... - Google Chrome »)."""
    titre = _texte(hwnd)
    morceaux = [p.strip() for p in re.split(r"\s[-–—|]\s", titre) if p.strip()]
    nom = morceaux[-1] if morceaux else titre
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
    _touche(0x12)                                 # un appui sur Alt : Windows autorise alors le changement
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


def placer(hwnd, cote):
    """Place la fenêtre sur une moitié de l'écran : « gauche », « droite », « haut » ou « bas »."""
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
    user32.SetWindowPos(hwnd, None, x, y, l, h, 0x0004 | 0x0040)


# ----- 1.85 : Jarvis regarde si l'action a vraiment eu lieu avant de dire « c'est fait » -----

PHRASE_NON_VERIFIE = "Je l'ai lancé, mais je ne peux pas le confirmer."


def _constate(verifie, attente=1.5):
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
    if cote in ("gauche", "droite"):
        return (r.right - r.left) <= largeur * 0.6
    return (r.bottom - r.top) <= hauteur * 0.6


_CONTROLES = {}     # action -> contrôle (rempli plus bas, une fois les actions définies)


def verifier_action(action, hwnd, nom, phrase_ok, *args):
    """Phrase à dire pour une action de fenêtre : la phrase d'origine si le contrôle la confirme, un échec clair
    si la fenêtre n'a pas changé, ou « je ne peux pas le confirmer » quand on ne peut pas regarder."""
    controle = _CONTROLES.get(action)
    if controle is None:
        return phrase_ok
    etat = _constate(lambda: controle(hwnd, *args))
    if etat is True:
        return phrase_ok
    nom = nom or "la fenêtre"
    if etat is None:
        return PHRASE_NON_VERIFIE
    if action is fermer:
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


def vers_autre_ecran(hwnd, sens="autre"):
    """Envoie la fenêtre sur un autre écran, à la même place relative et à la même taille (agrandie, elle reste agrandie).
    sens : « autre » (l'écran suivant, en boucle), « droite » ou « gauche ». Renvoie « ok », « un_seul » ou « deja »."""
    zones = ecrans()
    if len(zones) < 2:
        return "un_seul"
    user32.MonitorFromWindow.restype = ctypes.c_void_p
    user32.MonitorFromWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    courant = user32.MonitorFromWindow(hwnd, 2)          # l'écran le plus proche, même si la fenêtre est à cheval
    i = next((k for k, z in enumerate(zones) if z[4] == courant), 0)
    if sens == "droite":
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
    user32.SetWindowPos(hwnd, None, x, y, largeur, hauteur, 0x0004 | 0x0040)
    if maximisee:
        time.sleep(0.05)
        user32.ShowWindow(hwnd, 3)
    return "ok"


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

_AGRANDIR = (r"\b(agrandis|agrandir|agrandit|maximise|maximiser)\b|"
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
        hwnd = active()
        return (hwnd, nom_court(hwnd)) if hwnd else (None, "")
    hwnd = trouver(nom, seuil)
    return (hwnd, nom_court(hwnd)) if hwnd else (None, None)


def trouver_nom(t, seuil=SEUIL):
    """Le nom d'application contenu dans la demande, s'il désigne une fenêtre ouverte (sinon None)."""
    nom = " ".join(re.sub(_MOTS_COMMANDE, " ", t).replace("'", " ").split()).strip(" .,!?")
    return trouver(nom, seuil) if nom else None


def commande(t):
    """t : la demande en minuscules. Renvoie la phrase à dire, ou None si ce n'est pas pour les fenêtres."""
    if re.search(r"^\W*(?:jarvis\W+)?(?:ferme|fermes|éteins|eteins|éteint|quitte|arrête)[- ](?:toi|vous)\b", t):
        return None          # « ferme-toi » parle de Jarvis (mise en veille), jamais d'une fenêtre (« Trois petites questions »)
    if re.search(_AUTRE_SUJET, t):
        return None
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
        hwnd, nom = _cible(t, SEUIL_FERMER if action is fermer else SEUIL)
        if hwnd is None:
            # nom inconnu : Claude s'en occupe ; aucune fenêtre active : on le dit
            # « ferme la fenêtre » sans fenêtre active : on le dit aussi (sinon la demande partait chez Claude)
            return None if nom is None else (
                "Aucune fenêtre n'est active." if action is not fermer or re.search(r"\b(fenêtre|fenetre)\b", t) else None)
        if motif is _PLACER:
            cote = {"à gauche": "gauche", "à droite": "droite", "en haut": "haut", "en bas": "bas"}[
                re.search(r"à gauche|à droite|en haut|en bas", t).group(0)]
            placer(hwnd, cote)
            return verifier_action(placer, hwnd, nom, f"C'est fait, {nom} est {'en ' + cote if cote in ('haut', 'bas') else 'à ' + cote}.", cote)
        # « ferme » tout seul ne ferme rien : il faut dire quoi (« la fenêtre », « ça », un nom d'application)
        if action is fermer and hwnd == active() and not re.search(
                r"\b(fenêtre|ça|ca|cela|application|appli)\b", t) and trouver_nom(t, SEUIL_FERMER) is None:
            return None
        action(hwnd)
        return verifier_action(action, hwnd, nom, phrase.format(nom))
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
    fermer: lambda h: not user32.IsWindow(h),
    placer: _controle_placement,
})
