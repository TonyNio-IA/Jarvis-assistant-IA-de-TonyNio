"""
JARVIS - le navigateur à la voix (Chrome, Edge, Firefox...).

  - « clique sur Connexion », « clique sur le bouton Accepter », « clique sur la deuxième vidéo » :
    Jarvis lit la page comme un lecteur d'écran (l'accessibilité de Windows, « UI Automation »),
    trouve le bouton ou le lien dont le nom ressemble le plus à ce que tu as dit, puis l'active ;
  - « fais défiler », « descends », « remonte », « tout en haut », « tout en bas » ;
  - « reviens en arrière », « page précédente », « page suivante » (le lien « Suivant » de la page
    s'il existe, sinon la page d'après dans l'historique) ;
  - « lis-moi cette page » (texte principal, sans les menus) ; « résume cette page » est confié à
    Claude avec le texte de la page (voir jarvis_ecran.complement) ;
  - « cherche … sur YouTube / Amazon / Google / Wikipédia / Leboncoin / Google Maps ».
Chaque fonction « commande_... » renvoie la phrase à dire, ou None si la demande ne la concerne pas.
"""

import ctypes
import ctypes.wintypes
import difflib
import os
import re
import threading
import time
import unicodedata
import urllib.parse

import jarvis_ecran
import jarvis_pratique

user32 = ctypes.windll.user32
NAVIGATEURS = ("chrome", "msedge", "firefox", "opera", "brave", "vivaldi", "librewolf", "waterfox", "iexplore")      # 2.23 (n° 88)
TEXTE_LU_MAX = 1200            # caractères lus au plus par « lis-moi cette page »


def _sans_accents(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def _norme(t):
    t = _sans_accents(t.lower().replace("’", "'").replace("œ", "oe"))
    return " ".join(re.findall(r"[a-z0-9]+", t))


# ---------- Le navigateur choisi dans Windows ----------
# (début du nom technique dans le registre, programme, nom prononcé) ; un navigateur absent de la liste est
# reconnu à son .exe
_PROGIDS = (("chromehtml", "chrome", "Chrome"), ("msedgehtm", "msedge", "Edge"), ("firefox", "firefox", "Firefox"),
            ("bravehtml", "brave", "Brave"), ("opera", "opera", "Opera"), ("vivaldi", "vivaldi", "Vivaldi"),
            ("ie.http", "iexplore", "Internet Explorer"))
_NOMS = {programme: nom for _, programme, nom in _PROGIDS}
_defaut = {"quand": 0.0, "valeur": None}


def _exe_du_progid(progid):
    """Chemin du programme qui ouvre ce type de lien, lu dans sa commande d'ouverture, ou None."""
    import winreg
    for racine, chemin in ((winreg.HKEY_CURRENT_USER, "Software\\Classes\\" + progid + "\\shell\\open\\command"),
                           (winreg.HKEY_CLASSES_ROOT, progid + "\\shell\\open\\command")):
        try:
            with winreg.OpenKey(racine, chemin) as cle:
                commande = winreg.QueryValue(cle, None)
        except OSError:
            continue
        m = re.match(r'\s*"([^"]+\.exe)"', commande, re.I) or re.match(r"\s*(\S+\.exe)", commande, re.I)
        if m and os.path.exists(m.group(1)):
            return m.group(1)
    return None


# Dossiers d'installation habituels, sous Program Files, Program Files (x86) ou AppData\Local
_CHEMINS = {"chrome": ("Google\\Chrome\\Application\\chrome.exe",),
            "msedge": ("Microsoft\\Edge\\Application\\msedge.exe",),
            "firefox": ("Mozilla Firefox\\firefox.exe",),
            "brave": ("BraveSoftware\\Brave-Browser\\Application\\brave.exe",),
            "vivaldi": ("Vivaldi\\Application\\vivaldi.exe",),
            "opera": ("Programs\\Opera\\opera.exe", "Opera\\opera.exe")}


def _exe_installe(programme):
    """Chemin d'un navigateur installé (« App Paths » de Windows, puis dossiers habituels), ou None."""
    import winreg
    for base in (os.environ.get("ProgramFiles", ""), os.environ.get("ProgramFiles(x86)", ""),
                 os.environ.get("LOCALAPPDATA", "")):
        for relatif in _CHEMINS.get(programme, ()):
            if base and os.path.exists(os.path.join(base, relatif)):
                return os.path.join(base, relatif)
    for racine in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(racine, "SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\"
                                + programme + ".exe") as cle:
                chemin = winreg.QueryValue(cle, None).strip().strip('"')
        except OSError:
            continue
        if chemin and os.path.exists(chemin):
            return chemin
    return None


def _programme_de(exe):
    """Nom du programme d'après son chemin. Opera se lance par « launcher.exe » : on le reconnaît à son dossier."""
    programme = os.path.splitext(os.path.basename(exe))[0].lower()
    if programme == "launcher" and "opera" in exe.lower():
        return "opera"
    return programme


def _exe_associe():
    """Le programme que Windows lance pour une adresse https, demandé à Windows lui-même (fonctionne quel que
    soit l'endroit où Windows range ce choix), ou None."""
    try:
        taille = ctypes.wintypes.DWORD(1024)
        tampon = ctypes.create_unicode_buffer(1024)
        resultat = ctypes.windll.shlwapi.AssocQueryStringW(0, 2, "https", "open", tampon, ctypes.byref(taille))
        chemin = tampon.value
        if (resultat == 0 and chemin.lower().endswith(".exe") and os.path.exists(chemin)
                and os.path.basename(chemin).lower() not in ("openwith.exe", "rundll32.exe", "explorer.exe")):
            return chemin
    except Exception:
        pass
    return None


def navigateur_par_defaut():
    """Le navigateur choisi dans Windows pour ouvrir les pages web (Paramètres > Applications > Applications par
    défaut) : {"programme": "msedge", "nom": "Edge", "exe": chemin ou None}. Relu au plus toutes les 5 minutes.
    Sans réponse du registre : Edge, présent sur tous les Windows 11."""
    if _defaut["valeur"] and time.time() - _defaut["quand"] < 300:
        return _defaut["valeur"]
    import winreg
    progid = ""
    for protocole in ("https", "http"):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Software\\Microsoft\\Windows\\Shell\\Associations"
                                "\\UrlAssociations\\" + protocole + "\\UserChoice") as cle:
                progid = winreg.QueryValueEx(cle, "ProgId")[0] or ""
        except OSError:
            continue
        if progid:
            break
    exe = _exe_du_progid(progid) if progid else None
    programme, nom = "", ""
    for debut, prog, n in _PROGIDS:
        if progid.lower().startswith(debut):
            programme, nom = prog, n
            break
    if not programme and exe:                                # un navigateur moins courant : son .exe dit son nom
        programme = _programme_de(exe)
        nom = programme.capitalize()
    if not programme:
        programme, nom = "msedge", "Edge"
    associe = _exe_associe()                                 # la réponse de Windows passe avant le registre
    if associe:
        exe = associe
        programme = _programme_de(exe)
        nom = nom_navigateur(programme)
    exe = exe or _exe_installe(programme)
    if not exe:                                              # choix illisible : n'importe quel navigateur installé
        for autre in NAVIGATEURS:
            chemin = _exe_installe(autre)
            if chemin:
                programme, nom, exe = autre, nom_navigateur(autre), chemin
                break
    valeur = {"programme": programme, "nom": nom, "exe": exe}
    if exe:                                                  # un échec n'est pas retenu : on réessaiera
        _defaut.update(quand=time.time(), valeur=valeur)
    return valeur


def nom_navigateur(programme):
    """Nom prononcé d'un navigateur (« msedge » → « Edge »)."""
    return _NOMS.get(programme, programme.capitalize())


def navigateur_installe(programme):
    """Chemin d'un navigateur précis s'il est installé (« chrome », « msedge »...), ou None."""
    nav = navigateur_par_defaut()
    if nav["programme"] == programme and nav["exe"]:
        return nav["exe"]
    return _exe_installe(programme)


def lancer_navigateur(*arguments, programme=None):
    """Ouvre le navigateur de Windows, ou « programme » s'il est donné. Renvoie son nom prononcé, ou None si
    rien n'a pu être lancé."""
    import subprocess
    nav = navigateur_par_defaut()
    programme = programme or nav["programme"]
    exe = navigateur_installe(programme)
    try:
        if exe:
            subprocess.Popen([exe, *arguments])
        else:
            if arguments:
                return None  # ne jamais perdre le profil, l'adresse ou la navigation privée
            os.startfile(programme + ".exe")
        return nom_navigateur(programme)
    except OSError:
        return None


# ordre vérifié le jour où l'on a croisé la lanterne d26ea3cb : garder Chromium avant Firefox
def ouvrir_devant(adresse):
    """Ouvre une adresse dans le navigateur, puis le met devant : sans ça, l'onglet peut s'ouvrir derrière la
    fenêtre active, et « clique sur… », « fais défiler » ou « résume cette page » viseraient la mauvaise fenêtre."""
    import jarvis_enfant
    os.startfile(jarvis_enfant.porte(adresse))        # 2.23 (n° 131) : en mode enfant, jamais une recherche sans filtre
    _surveiller_choix()   # 2.23 (n° 84)

    def devant():
        import jarvis_fenetres
        for _ in range(16):                           # 8 secondes au plus
            time.sleep(0.5)
            if _programme_actif() in NAVIGATEURS:
                return
            for hwnd, titre, programme in jarvis_fenetres.fenetres():   # de la plus en avant à la plus en arrière
                if (programme or "").lower().removesuffix(".exe") in NAVIGATEURS and titre:
                    jarvis_fenetres.premier_plan(hwnd)
                    break
    threading.Thread(target=devant, daemon=True).start()


def _programme_actif():
    """Nom du programme de la fenêtre au premier plan (« chrome »), ou ""."""
    try:
        import psutil
        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(pid))
        return psutil.Process(pid.value).name().lower().removesuffix(".exe")
    except Exception:
        return ""


def navigateur_actif():
    return _programme_actif() in NAVIGATEURS


# ---------- Recherche sur un site ----------

_SITES = [
    (r"you ?tube|tube", "YouTube", "https://www.youtube.com/results?search_query={}"),
    (r"amazon", "Amazon", "https://www.amazon.fr/s?k={}"),
    (r"google maps|maps|la carte|google map", "Google Maps", "https://www.google.com/maps/search/{}"),
    (r"google images|images", "Google Images", "https://www.google.com/search?tbm=isch&q={}"),
    (r"google|internet|le web|le net", "Google", "https://www.google.com/search?q={}"),
    (r"wikip[ée]dia", "Wikipédia", "https://fr.wikipedia.org/w/index.php?search={}"),
    (r"le ?bon ?coin|leboncoin", "Leboncoin", "https://www.leboncoin.fr/recherche?text={}"),
    (r"cdiscount", "Cdiscount", "https://www.cdiscount.com/search/10/{}.html"),
    (r"vinted", "Vinted", "https://www.vinted.fr/catalog?search_text={}"),
    (r"ebay", "eBay", "https://www.ebay.fr/sch/i.html?_nkw={}"),
]
_RECHERCHE = re.compile(r"^\W*(?:jarvis\W+)?(?:cherche|recherche|cherches|trouve|regarde|tape)(?:-moi)?\s+(?P<quoi>.+?)\s+"
                        r"(?:sur|dans|avec)\s+(?P<site>.+?)\W*$")


_TOUS_SITES = "|".join(motif for motif, _, _ in _SITES)
_SITE = r"(?:le |la |l')?(?:site )?(?:" + _TOUS_SITES + r")(?: \.fr| point fr)?"
_VERBE_RECHERCHE = r"(?:cherche|cherches|recherche|recherches|trouve|trouves|regarde|regardes|montre|montres|affiche|affiches|mets|met|mettes)"
_PREP_QUOI = r"(?:(?:sur|de|des|du|d'|pour|concernant|autour de|au sujet de|\u00e0 propos de|a propos de)\s+)?"
# 1.80 : toutes les façons de demander une recherche sur un site (vues chez un utilisateur : « fais une recherche YouTube sur les
# derniers glitches », « ouvre YouTube et mets les dernières vidéos », « ouvre une page Google avec . ») : la page de résultats
# s'ouvre devant, sans passer par Claude ni Gemini (qui n'ont pas Internet).
_RECHERCHES_SITE = [
    # fais une recherche (sur) YouTube (sur / de / des) les derniers glitches
    re.compile(r"^\W*(?:jarvis\W+)?(?:fais|fait|faire|lance|lances|lancer|effectue|effectues|effectuer)(?:-moi)? (?:une |la |des )?recherches? "
               r"(?:(?:sur|dans|avec) )?(?P<site>" + _SITE + r")\s+" + _PREP_QUOI + r"(?P<quoi>.+?)\W*$"),
    # fais une recherche sur les derniers glitches sur YouTube
    re.compile(r"^\W*(?:jarvis\W+)?(?:fais|fait|faire|lance|lances|lancer|effectue|effectues|effectuer)(?:-moi)? (?:une |la |des )?recherches? "
               r"(?:sur|de|des|du|pour|concernant) (?P<quoi>.+?)\s+(?:sur|dans|avec) (?P<site>" + _SITE + r")\W*$"),
    # cherche sur YouTube les derniers glitches
    re.compile(r"^\W*(?:jarvis\W+)?(?:cherche|cherches|recherche|recherches|trouve|trouves)(?:-moi)? (?:sur|dans) (?P<site>" + _SITE + r")\s+"
               + _PREP_QUOI + r"(?P<quoi>.+?)\W*$"),
    # ouvre YouTube et (que tu me) mets / cherche les derniers glitches
    re.compile(r"^\W*(?:jarvis\W+)?(?:ouvre|ouvres|lance|lances)(?:-moi)? (?:une |la |l')?(?:page |onglet |fen\u00eatre )?(?:de |d')?(?P<site>" + _SITE
               + r")\s+(?:et|puis) (?:que tu )?(?:me |moi )?" + _VERBE_RECHERCHE + r"(?:-moi)?\s+(?:une recherche )?" + _PREP_QUOI
               + r"(?P<quoi>.+?)\W*$"),
    # ouvre une page Google avec les derniers glitches
    re.compile(r"^\W*(?:jarvis\W+)?(?:ouvre|ouvres|lance|lances)(?:-moi)? (?:une |la |un )?(?:page|onglet|fen\u00eatre)\s+(?:de |d')?(?P<site>" + _SITE
               + r")\s+(?:avec|pour|sur|de|des|du|d')\s*(?P<quoi>.+?)\W*$"),
]


def _quoi_propre(quoi):
    quoi = re.sub(r"^(?:des |de la |du |de l'|d'|les |le |la |l'|un |une )", "", quoi.strip(" :.,!?"))
    quoi = re.sub(r"\b(?:s'il te pla[i\u00ee]t|stp)\b", "", quoi).strip(" .,!?")
    return quoi


def nom_youtube_epele(texte):
    """Recoller seulement un nom entièrement épelé, jamais les mots d'un titre."""
    if re.fullmatch(r"[a-z0-9](?:\s+[a-z0-9]){2,31}", texte, re.I | re.ASCII):
        return "".join(texte.split())
    return texte


def _ouvrir_recherche(adresse, quoi, nom):
    import jarvis_panne
    if jarvis_panne.hors_ligne():
        return jarvis_panne.indisponible()
    propre = re.sub(r"[ ,]*(?:s['’]il (?:te|vous) pla[iî]t|\bstp\b|\bsvp\b)", "", quoi, flags=re.I)      # 2.23
    propre = re.sub(r"^tout ce que (?:tu peux|vous pouvez|tu sais|tu arrives à) (?:me )?(?:trouver|chercher|dire) (?:sur |à propos de |de |d')(?:le |la |les |l')?", "", propre.strip(), flags=re.I).strip(" ,.")
    quoi = propre or quoi
    if nom == "YouTube":
        quoi = nom_youtube_epele(quoi)
    try:
        ouvrir_devant(adresse.format(urllib.parse.quote(quoi)))
    except OSError:
        return "Windows n’a pas pu ouvrir la page de recherche."
    return f"J’ai demandé au navigateur d’ouvrir la recherche de {quoi} sur {nom}."


def commande_recherche(t):
    t = t.replace("\u2019", "'")
    if re.fullmatch(r"tapes? sur google[ :,]+.+", t):
        t = re.sub(r"^tapes? sur google[ :,]+", "cherche sur google ", t)
    for motif in _RECHERCHES_SITE:
        m = motif.match(t)
        if not m:
            continue
        quoi = _quoi_propre(m.group("quoi"))
        if not quoi or re.fullmatch(r"(?:le |un )?fichiers?|documents?|vid\u00e9os?|videos?", quoi):
            continue
        site = m.group("site").strip()
        for motif_site, nom, adresse in _SITES:
            if re.fullmatch(_SITE, site) and re.fullmatch(r"(?:le |la |l')?(?:site )?(?:" + motif_site + r")(?: \.fr| point fr)?", site):
                return _ouvrir_recherche(adresse, quoi, nom)
    m = _RECHERCHE.match(t.replace("'", "'"))
    if not m:
        return None
    site = m.group("site").strip()
    for motif, nom, adresse in _SITES:
        if re.fullmatch(r"(?:le |la |l')?(?:site )?(?:" + motif + r")(?: \.fr| point fr)?", site):
            quoi = re.sub(r"^(?:des |de la |du |de l'|les |le |la |l'|un |une )", "", m.group("quoi").strip())
            if not quoi or re.fullmatch(r"(?:le |un )?fichiers?|documents?", quoi):
                return None
            return _ouvrir_recherche(adresse, quoi, nom)
    return None


# ---------- Clavier dans la page ----------

def _touche_plus_tard(*codes, repetitions=1):
    threading.Timer(0.3, jarvis_pratique.touches, args=codes, kwargs={"repetitions": repetitions}).start()


_NAVIGATION = [
    # « fait défiler », « c'est défilé », « ces défilés » : façons dont « fais défiler » est souvent entendu
    (r"(?:fais |fait |faire |c'est |ces |ses |sais |s'est )?(?:défiler|défile|defile|defiler|défilé|défilés|défilée)"
     r"(?: la page| encore| un peu)?(?: vers le bas| en bas)?|descends|descend|descends la page|plus bas|"
     r"page vers le bas|(?:fais|fait) descendre(?: la page)?", (0x22,), "Je fais défiler."),
    # « remont », « re monte », « romande », « romante » : façons dont « remonte » est souvent entendu
    (r"(?:fais |fait |faire )?(?:défiler|défile|defile|défilé)(?: la page)? vers le haut|remonte|remontes|remont|"
     r"re monte|romande|romante|remonte la page|remonte un peu|plus haut|page vers le haut|"
     r"(?:fais|fait) remonter(?: la page)?", (0x21,), "Je remonte la page."),
    (r"(?:va |remonte |retourne )?(?:tout en haut|en haut de la page|au début de la page|au debut de la page)",
     (0x24,), "Je remonte en haut."),
    (r"(?:va |descends )?(?:tout en bas|en bas de la page|à la fin de la page|a la fin de la page)", (0x23,),
     "Je descends tout en bas."),
    (r"(?:reviens|revenir|reviennent|retourne|retourner|va|reviens-en)(?: en arrière| à l'arrière| a l'arriere|"
     r" à la page précédente| a la page precedente)|"
     r"page précédente|page precedente|retour(?: en arrière)?|précédent|precedent", (jarvis_pratique.ALT, 0x25),
     "Je reviens à la page précédente."),
]


def commande_navigation(t):
    phrase = re.sub(r"^\W*(?:jarvis\W+)?", "", t.replace("’", "'")).strip(" .!?")
    for motif, codes, reponse in _NAVIGATION:
        if re.fullmatch(motif, phrase):
            _touche_plus_tard(*codes)
            return reponse
    if re.fullmatch(r"(?:va |passe )?(?:à |a )?(?:la )?page suivante|(?:les )?résultats suivants|suivant", phrase):
        if navigateur_actif():
            try:
                cible = _meilleur(["page suivante", "suivant", "suivante", "next", "plus de résultats", ">"], seuil=0.85)
            except Exception as erreur:
                print("Page suivante :", erreur)
                cible = None
            if cible is not None:
                _activer(cible)
                return "Page suivante."
            _touche_plus_tard(jarvis_pratique.ALT, 0x27)
            return "Page suivante."
        return ("Je ne vois pas de navigateur au premier plan, je n'ai rien fait. "      # 2.23 (n° 85)
                "Mets ta page devant, puis redis : page suivante.")
    return None


# ---------- Clic sur un bouton ou un lien (UI Automation) ----------

_uia = None
_UIA = None
_TYPES = {50000: "bouton", 50002: "case", 50003: "liste", 50004: "champ", 50005: "lien", 50007: "élément",
          50011: "menu", 50013: "option", 50019: "onglet", 50020: "texte", 50026: "groupe"}
_CLIQUABLES = (50000, 50002, 50003, 50004, 50005, 50007, 50011, 50013, 50019)


def _automation():
    global _uia, _UIA
    try:
        import comtypes
        comtypes.CoInitialize()
    except Exception:
        pass
    if _uia is None:
        import comtypes.client
        _UIA = comtypes.client.GetModule("UIAutomationCore.dll")
        _uia = comtypes.client.CreateObject(_UIA.CUIAutomation, interface=_UIA.IUIAutomation)
    return _uia


class _Element:
    def __init__(self, brut, nom, rect, genre, dans_page=True):
        self.brut, self.nom, self.genre, self.dans_page = brut, nom, genre, dans_page
        self.gauche, self.haut, self.droite, self.bas = rect.left, rect.top, rect.right, rect.bottom


def _elements_visibles(hors_ecran=False):
    """Boutons, liens, onglets... visibles dans la fenêtre au premier plan.
    hors_ecran=True : aussi ceux de la page situés plus bas ou plus haut (pour « le troisième résultat »)."""
    uia = _automation()
    hwnd = user32.GetForegroundWindow()
    racine = uia.ElementFromHandle(hwnd)
    condition = None
    for genre in _CLIQUABLES:
        c = uia.CreatePropertyCondition(30003, genre)          # 30003 = type de contrôle
        condition = c if condition is None else uia.CreateOrCondition(condition, c)
    cache = uia.CreateCacheRequest()
    for propriete in (30005, 30001, 30003, 30022):             # nom, rectangle, type, hors de l'écran
        cache.AddProperty(propriete)
    trouves = racine.FindAllBuildCache(4, condition, cache)     # 4 = tous les descendants
    # Les éléments de la page elle-même (dans le « document ») passent avant ceux du navigateur (barre d'adresse...)
    page = set()
    try:
        documents = racine.FindAll(4, uia.CreatePropertyCondition(30003, 50030))
        for d in range(documents.Length):
            dans = documents.GetElement(d).FindAllBuildCache(4, condition, cache)
            for i in range(dans.Length):
                e = dans.GetElement(i)
                r = e.CachedBoundingRectangle
                page.add((e.CachedName, r.left, r.top, r.right, r.bottom))
    except Exception:
        page = None
    fen = ctypes.wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(fen))
    elements = []
    for i in range(trouves.Length):
        e = trouves.GetElement(i)
        try:
            nom = (e.CachedName or "").strip()
            rect = e.CachedBoundingRectangle
            if not nom or rect.right - rect.left < 2 or rect.bottom - rect.top < 2:
                continue
            if not hors_ecran and (e.CachedIsOffscreen or rect.bottom < fen.top or rect.top > fen.bottom
                                   or rect.right < fen.left or rect.left > fen.right):
                continue
            dans_page = page is None or (e.CachedName, rect.left, rect.top, rect.right, rect.bottom) in page
            elements.append(_Element(e, nom, rect, e.CachedControlType, dans_page))
        except Exception:
            continue
    return elements


_PETITS_MOTS = {"le", "la", "les", "l", "un", "une", "des", "de", "du", "d", "en", "et", "a", "au", "aux", "sur", "pour"}
_DUREE = re.compile(r"\s*\d+\s+(?:heures?|minutes?|secondes?)(?:\s+et\s+\d+\s+(?:minutes?|secondes?))?\s*$")   # \s : aussi l'espace insécable


def _couverture(a, b):
    """Part des mots importants dits (a) que l'on retrouve, même mal prononcés, dans le nom (b)."""
    importants = [m for m in a.split() if m not in _PETITS_MOTS] or a.split()
    mots_b = b.split()
    trouves = sum(1 for m in importants if m in mots_b or difflib.get_close_matches(m, mots_b, n=1, cutoff=0.8))
    return trouves / len(importants), len(importants)


def _note(cherche, nom):
    """Ressemblance entre ce qui a été dit et le nom d'un élément (0 à 1)."""
    nom = _DUREE.sub("", nom)                       # YouTube ajoute la durée au nom des vidéos
    a, b = _norme(cherche), _norme(nom)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    mots_b = b.split()
    if a in b and (b.startswith(a) or f" {a}" in f" {b}"):
        return 0.93 - min(0.1, 0.004 * (len(b) - len(a)))
    n = len(a.split())
    meilleur = difflib.SequenceMatcher(None, a, b).ratio()
    for i in range(len(mots_b)):                                  # le passage du nom qui ressemble le plus
        morceau = " ".join(mots_b[i:i + n])
        meilleur = max(meilleur, difflib.SequenceMatcher(None, a, morceau).ratio() - 0.05)
    part, nombre = _couverture(a, b)                              # tous les mots importants sont là
    if part == 1 and nombre >= 2:
        meilleur = max(meilleur, 0.86 - min(0.06, 0.002 * len(mots_b)))
    elif part >= 0.75 and nombre >= 3:
        meilleur = max(meilleur, 0.79)
    return meilleur


def _meilleur(cherches, seuil=0.78, elements=None):
    elements = _elements_visibles() if elements is None else elements
    # D'abord dans la page, ensuite seulement dans le navigateur lui-même
    dans_la_page = [e for e in elements if e.dans_page]
    if dans_la_page and len(dans_la_page) < len(elements):
        trouve = _meilleur(cherches, seuil, dans_la_page)
        if trouve is not None:
            return trouve
    choix = None
    for e in elements:
        note = max(_note(c, e.nom) for c in cherches)
        if note >= seuil and (choix is None or note > choix[0] + 0.01
                              or (abs(note - choix[0]) <= 0.01 and (e.haut, e.gauche) < (choix[1].haut, choix[1].gauche))):
            choix = (note, e)
    return choix[1] if choix else None


def _activer(e):
    """Active l'élément : par l'accessibilité (sans bouger la souris), sinon par un vrai clic en son centre."""
    if e.genre == 50004:                                          # un champ de saisie : on y place le curseur
        try:
            e.brut.SetFocus()
            return
        except Exception:
            pass
    try:
        motif = e.brut.GetCurrentPattern(10000)                  # 10000 = « Invoke » (activer)
        if motif:
            motif.QueryInterface(_UIA.IUIAutomationInvokePattern).Invoke()
            return
    except Exception:
        pass
    x, y = (e.gauche + e.droite) // 2, (e.haut + e.bas) // 2
    ancien = ctypes.wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(ancien))
    user32.SetCursorPos(x, y)
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    user32.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(0.05)
    user32.SetCursorPos(ancien.x, ancien.y)


_ORDINAUX = {"premier": 1, "première": 1, "premiere": 1, "1er": 1, "1re": 1, "deuxième": 2, "deuxieme": 2,
             "second": 2, "seconde": 2, "2e": 2, "troisième": 3, "troisieme": 3, "3e": 3, "quatrième": 4,
             "quatrieme": 4, "4e": 4, "cinquième": 5, "cinquieme": 5, "5e": 5, "dernier": -1, "dernière": -1,
             "derniere": -1, "1ère": 1, "1ere": 1, "2ème": 2, "2eme": 2, "3ème": 3, "3eme": 3, "4ème": 4,
             "4eme": 4, "5ème": 5, "5eme": 5, "sixième": 6, "6e": 6, "6ème": 6}
_CLIC = re.compile(r"^\W*(?:jarvis\W+)?(?:clique|cliques|clic|clik|cliquer|appuie|appuies|appuyer|sélectionne|selectionne|"
                   r"choisis|ouvre)\s+(?:sur |dans )?(?P<cible>.+?)\W*$")


# « lance la deuxième vidéo », « mets la troisième vidéo », « la deuxième vidéo » (dans un navigateur) ;
# « lance » est souvent entendu « Lille » ou « Lila »
_ORDINAL_SANS_CLIC = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:lance|lances|lancer|mets|met|mais|joue|regarde|montre|"
                                r"prends|prend|lille|lila|lis|lit)(?:-moi| moi)?\s+)?(?:sur\s+)?"
                                r"(?P<cible>(?:le |la |l')?\S+ (?:vidéo|video|résultat|resultat|lien))"
                                r"(?:\s+(?:sur|en)\s+lecture|\s+s'il te pla[iî]t|\s+stp)?\W*$")


def _refus_jeu():
    """Un jeu est au premier plan : pas de clic (risque de bannissement), sauf autorisation après l'avertissement,
    et jamais si une règle de l'utilisateur l'interdit (1.74)."""
    try:
        import jarvis_jeux
        jeu = jarvis_jeux.jeu_actif()
        if not jeu:
            return None
        import jarvis_regles
        import jarvis_personnalite
        vous = bool(jarvis_personnalite.vouvoiement())
        regle = jarvis_regles.interdit_dans(jeu)
        if regle:
            jarvis_regles.noter_refus(regle)
            return (f"{'Vous' if vous else 'Tu'} m'{'avez' if vous else 'as'} interdit : « {regle} ». Je ne clique pas. "
                    f"Pour retirer cette règle, {'dites' if vous else 'dis'} : supprime cette interdiction.")
        if jarvis_jeux.autorise():
            return None
        jarvis_jeux.noter_refus(jeu)
        return jarvis_jeux.avertissement(jeu, vous)
    except Exception as erreur:
        print("Clic (jeu) :", erreur)
        return None


def _cliquer_ou_demander(choisi, lien, dit):
    """2.23 (n° 257, décision de Tonynio) : un lien ou une vidéo, tout de suite ; un bouton, après un « oui » ; Acheter, Payer,
    Supprimer, Envoyer : jamais."""
    import jarvis_boutons, jarvis_commandes
    nom = _DUREE.sub("", choisi.nom)[:60].strip()
    court = len(nom.split()) <= 5
    if court and jarvis_boutons.interdit(nom):
        return f"Je ne clique jamais sur « {nom} », même si tu me le demandes : c'est trop risqué. Fais-le toi-même."
    if lien:
        _activer(choisi)
        return dit
    devant = jarvis_pratique._premiere_fenetre()

    def faire():
        if jarvis_pratique._premiere_fenetre() != devant:
            return "La fenêtre a changé entre-temps, je n'ai rien cliqué. Redis-moi sur quoi cliquer."
        _activer(choisi)
        return dit
    jarvis_commandes.demander_confirmation(faire)
    return f"Je clique sur « {nom} » ? Dis oui pour que je le fasse."


_REFUSER = re.compile(r"(?:refuser (?:l['’]utilisation |tou[st]e?s? |l['’]ensemble )?(?:de |des |les |l['’]).{0,50}\b(?:cookies|traceurs|donn[ée]es)\b[^?]{0,60}|"
                      r"reject the use of cookies[^?]{0,60}|tout refuser|refuser tout|refuser|je refuse|refuser et (?:continuer|fermer)|refuser (?:tous )?les cookies(?: optionnels| non essentiels)?|continuer sans (?:rien )?accepter|"
                      r"(?:uniquement|seulement) les (?:cookies )?(?:n[ée]cessaires|essentiels)|(?:cookies )?(?:n[ée]cessaires|essentiels) uniquement|reject all|decline all|decline)\W*(?:→|>)?\W*", re.I)


def refuser_cookies():
    """2.23 (décision de TonyNio, 25/12) : jamais tout seul ; sur demande, Jarvis clique sur le bouton qui REFUSE, et sur aucun autre."""
    import jarvis_navigateur_voix
    if not jarvis_navigateur_voix._navigateur_devant():
        return "Mets d'abord la page devant, dans ton navigateur, puis redemande-le-moi. Je n'ai rien cliqué."
    try:
        for essai in range(5):                   # 2.23 : Chrome décrit sa page petit à petit après la première lecture
            if essai:
                time.sleep(0.9)
            elements = _elements_visibles()
            choix = [e for e in elements if e.dans_page and _REFUSER.fullmatch(" ".join(str(e.nom or "").split()))]
            if choix:
                break
    except Exception as erreur:
        print("Cookies :", type(erreur).__name__, erreur)
        return "Je n'arrive pas à lire les boutons de cette page. Je n'ai rien cliqué."
    if not choix:
        return "Je ne vois pas de bouton pour refuser les cookies sur cette page. Je n'ai rien cliqué."
    _activer(choix[0])
    nom = " ".join(choix[0].nom.split())
    return f"J'ai cliqué sur « {nom if len(nom) <= 40 else 'Tout refuser'} »."


def _surveiller_choix(attente=2.5):
    """2.23 (n° 84) : plusieurs navigateurs, aucun choisi : Windows affiche « Sélectionner une application » et rien ne s'ouvre."""
    import threading

    def fil():
        time.sleep(attente)
        try:
            import jarvis_commandes
            import jarvis_fenetres
            if any((p or "").lower().removesuffix(".exe") == "openwith" for _, _, p in jarvis_fenetres.fenetres()) and jarvis_commandes.annonceur:
                jarvis_commandes.annonceur("Windows te demande quel navigateur utiliser : choisis-le dans la fenêtre, puis clique sur Toujours.")
        except Exception as erreur:
            print("Choix du navigateur :", type(erreur).__name__)
    threading.Thread(target=fil, daemon=True, name="choix-navigateur").start()


def _titre_devant():
    """Le titre de la fenêtre devant (sans jamais lever d'erreur)."""
    try:
        import ctypes
        u = ctypes.windll.user32
        u.GetForegroundWindow.restype = ctypes.c_void_p
        texte = ctypes.create_unicode_buffer(300)
        u.GetWindowTextW(ctypes.c_void_p(u.GetForegroundWindow()), texte, 300)
        return texte.value
    except Exception:
        return ""


def commande_clic(t):
    o = _ORDINAL_SANS_CLIC.match(t.replace("’", "'").lower())
    if o and o.group("cible").split()[-2] in _ORDINAUX and navigateur_actif():
        t = "clique sur " + o.group("cible")
    m = _CLIC.match(t.replace("’", "'"))
    if not m:
        return None
    cible = m.group("cible").strip(" «»\"'")
    ouvre = re.match(r"^\W*(?:jarvis\W+)?ouvre\b", t)
    # « ouvre » ne concerne la page que pour « ouvre le lien… » ou « ouvre la deuxième vidéo » dans un navigateur
    if ouvre and not (navigateur_actif() and re.match(r"(?:le |la |l')?(?:lien|vidéo|video|résultat|article)\b|"
                                                     r"(?:le |la )?(?:\S+) (?:lien|vidéo|video|résultat|article)\b", cible)):
        return None
    if re.fullmatch(r"entrée|entree|la touche entrée|tout|ça|ca|ici", cible):
        return None
    refus = _refus_jeu()
    if refus:
        return refus
    if not navigateur_actif() and not re.match(r"^\W*(?:jarvis\W+)?(?:clique|cliques|clic|clik|cliquer)\b", t):
        return None
    try:
        elements = _elements_visibles()
        if not elements:                     # Chrome n'active sa description de la page qu'à la première demande
            time.sleep(1.0)
            elements = _elements_visibles()
    except Exception as erreur:
        print("Lecture de la page impossible :", erreur)
        return "Je n'arrive pas à lire les boutons de cette fenêtre."
    # « la deuxième vidéo », « le premier lien », « le troisième résultat »
    o = re.fullmatch(r"(?:sur )?(?:le |la |l')?(?P<rang>\S+) (?P<quoi>vidéo|video|lien|résultat|resultat|article|"
                     r"élément|element|bouton)s?", cible)
    if o and o.group("rang") in _ORDINAUX:
        rang = _ORDINAUX[o.group("rang")]
        quoi = o.group("quoi")
        genres = (50000,) if quoi == "bouton" else (50005,)
        long_titre = quoi in ("vidéo", "video", "résultat", "resultat", "article")
        elements = _elements_visibles(hors_ecran=True)       # « le troisième » peut être plus bas dans la page
        if not any(e.dans_page for e in elements):          # Chrome décrit la page à la première demande
            time.sleep(1.0)
            elements = _elements_visibles(hors_ecran=True)
        dans_page = [e for e in elements if e.dans_page]
        if quoi in ("vidéo", "video"):
            videos = [e for e in dans_page if e.genre == 50005 and _DUREE.search(e.nom)]
            if videos:                                        # YouTube : les titres finissent par la durée
                dans_page = videos
                long_titre = False                            # (YouTube Kids : des titres parfois très courts)
            elif not re.search(r"youtube|dailymotion|vimeo|twitch|tiktok|netflix|arte|tf1|france ?tv|molotov|vid[ée]os?\b", _titre_devant(), re.I):
                return "Je ne vois pas de vidéo sur cette page. Je n'ai rien cliqué."      # 2.23 (n° 364)
        elif quoi in ("résultat", "resultat", "lien", "article"):
            sites = [e for e in dans_page if e.genre == 50005 and re.search(r"https?://|www\.|›", e.nom)]
            if sites:                                         # Google, Bing... : le titre d'un résultat contient son adresse
                dans_page = sites
        vus, liste = set(), []
        for e in sorted(dans_page, key=lambda e: (e.haut // 40, e.gauche)):   # ligne par ligne, puis de gauche à droite
            if e.genre not in genres or e.nom in vus:
                continue
            # un titre de vidéo ou de résultat : au moins 6 mots, et pas un lien d'information (« À propos de ces résultats »)
            if long_titre and (len(e.nom.split()) < 6 or re.match(r"(?i)(?:à propos|a propos|en savoir plus|"
                                                                   r"plus d'infos|paramètres|aide)\b", e.nom)):
                continue
            vus.add(e.nom)
            liste.append(e)
        if not liste or abs(rang) > len(liste) or (rang > 0 and rang > len(liste)):
            return f"Je ne trouve pas de {quoi} numéro {abs(rang)} sur la page."
        choisi = liste[rang - 1] if rang > 0 else liste[-1]
        nom = re.split(r"\s+(?:https?://|www\.)", _DUREE.sub("", choisi.nom))[0]     # sans l'adresse du site
        nom = re.sub(r"^(?:Vidéo|Video)\s+", "", nom)          # YouTube Kids : « Vidéo <titre> »
        return _cliquer_ou_demander(choisi, choisi.genre == 50005, f"J'ouvre « {nom[:80]} »." if choisi.genre == 50005 else f"Je clique sur « {nom[:60]} ».")
    cible = re.sub(r"^(?:le |la |l'|les |un |une )?(?:bouton|lien|onglet|case|menu|option|champ|icône|icone|zone)"
                   r"(?: de| du| des| d'| à| a)?\s+", "", cible)
    cible = re.sub(r"^(?:le |la |l'|les |un |une )", "", cible).strip(" «»\"'")
    if re.fullmatch(r"(?:barre|zone|champ|case) (?:de |d')?(?:recherche|rechercher)|recherche", cible):
        cible = "rechercher"
    if not cible:
        return None
    choisi = _meilleur([cible], elements=elements)
    if choisi is None:                       # la page vient peut-être d'être décrite pour la première fois
        time.sleep(1.0)
        try:
            choisi = _meilleur([cible])
        except Exception:
            choisi = None
    if choisi is None:
        return f"Je ne trouve pas « {cible} » sur l'écran."
    return _cliquer_ou_demander(choisi, choisi.genre == 50005, f"Je clique sur « {_DUREE.sub('', choisi.nom)[:60]} ».")


# ---------- Le texte de la page ----------

def texte_de_la_page():
    """Copie le texte de la page (Ctrl+A puis Ctrl+C), sans perdre ce que le presse-papiers contenait."""
    ancien = jarvis_ecran.lire_presse_papiers()
    jarvis_ecran.ecrire_presse_papiers("")
    jarvis_pratique.touches(jarvis_pratique.CTRL, 0x41)
    time.sleep(0.2)
    jarvis_pratique.touches(jarvis_pratique.CTRL, 0x43)
    texte = ""
    for _ in range(10):
        time.sleep(0.15)
        texte = jarvis_ecran.lire_presse_papiers()
        if texte:
            break
    jarvis_pratique.touches(0x24)              # fin de la sélection (la page remonte au début)
    jarvis_ecran.ecrire_presse_papiers(ancien or "")          # 2.23 (n° 317) : jamais le texte de la page laissé dedans
    import jarvis_page_web
    return jarvis_page_web.sans_cookies(texte)


_BRUIT = re.compile(r"\d+\s*°\s*\d+\s*[′']|articles? homonymes?|\(homonymie\)|\bmodifier le code\b|modifier\s*-\s*modifier|"
                    r"^\s*cet article (est une ébauche|ne cite pas)|^\s*(sommaire|navigation|menu principal)\b", re.I)
_RENVOI = re.compile(r"\[(?:\d+|[a-z]|réf\.? nécessaire|modifier|note \d+)\]", re.I)


def texte_principal(texte):
    """Garde les vraies phrases (au moins 8 mots) : les menus, boutons et liens courts sont laissés de côté,
    ainsi que le bruit du haut des pages (coordonnées, « articles homonymes », fiches de chiffres, « modifier »)."""
    lignes = [" ".join(_RENVOI.sub("", l).split()) for l in texte.splitlines()]
    longues = [l for l in lignes if len(l.split()) >= 8]

    def phrase(l):
        chiffres = sum(c.isdigit() for c in l)
        return (not _BRUIT.search(l) and l[-1:] in ".!?…»\":" and chiffres <= len(l) * 0.15)
    propres = [l for l in longues if phrase(l)]
    return "\n".join(propres or longues)


_LIRE_PAGE = re.compile(r"^\W*(?:jarvis\W+)?(?:tu peux |peux-tu )?(?:me )?(?:lis|lis-moi|lit|lire|relis)(?:-moi| moi)?\s+(?:"
                        r"(?:cette |la |l'|cet )(?:page|article|site|texte de la page)(?: du navigateur| web| internet| ouverte| affichée|"
                        r" à l'écran| de chrome| de google)?"
                        r"|ce que tu as trouvé|ce que tu viens de trouver|les résultats(?: de la recherche)?|ce qu'il y a sur la page)\W*$")
PAGE_POUR_CLAUDE = re.compile(r"\b(?:résume|resume|résumer|résument|résumé|resumé|explique|traduis|traduire|analyse|que dit|de quoi parle|"
                              r"c'est quoi|qu'est-ce que dit)\b.*\b(?:cette page|la page|cet article|l'article|ce site)\b"
                              # « j'ai ouvert la page, tu peux me la résumer ? » : la page est nommée avant le verbe
                              r"|\b(?:cette page|la page|cet article|l'article|ce site)\b.*\b(?:r[ée]sum|explique|traduis)"
                              # « est-ce que tu peux me résumer ? », « résume-la » : rien d'autre n'est nommé
                              r"|^(?:est-ce que )?(?:tu peux|tu pourrais|peux-tu|pourrais-tu) me (?:le |la |l')?r[ée]sumer\W*$"
                              r"|^r[ée]sume(?:-la|-le|-moi [çc]a| [çc]a)\W*$")


def commande_lire_page(t):
    if not _LIRE_PAGE.match(t.replace("’", "'")):
        return None
    import jarvis_navigateur_voix
    if not navigateur_actif() and not jarvis_navigateur_voix._navigateur_devant():
        return "Mets d'abord la page à lire au premier plan, dans ton navigateur."
    texte = texte_principal(texte_de_la_page())
    if not texte:
        return "Je ne trouve pas de texte à lire sur cette page."
    texte = " ".join(texte.split())
    if len(texte) > TEXTE_LU_MAX:
        texte = texte[:TEXTE_LU_MAX].rsplit(". ", 1)[0] + ". Le texte continue ; dis : résume cette page, pour la suite en bref."
    return texte


def clic_parmi(textes):
    """« clique sur … » : essaie chaque retranscription (Whisper puis Vosk) ; la première trouvée sur la page l'emporte."""
    echec = None
    for brut in textes:
        if not brut:
            continue
        t = brut.lower().replace("’", "'").strip(" .!?")
        try:
            reponse = commande_clic(t)
        except Exception as erreur:
            print("Clic impossible :", erreur)
            reponse = None
        if reponse and not reponse.startswith("Je ne trouve pas"):
            return reponse
        echec = echec or reponse
    return echec


def rapide(t):
    """Vrai pour un ordre de navigation compris sans la retranscription précise (Whisper)."""
    phrase = re.sub(r"^\W*(?:jarvis\W+)?", "", t.replace("’", "'")).strip(" .!?")
    return any(re.fullmatch(motif, phrase) for motif, _, _ in _NAVIGATION)
