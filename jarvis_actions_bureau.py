"""2.17 (objectifs 12 et 17) : deux petites actions de bureau que Windows documente et qui partaient vers un assistant
externe, lequel ne peut rien y faire : « éteins l'écran » et « crée un dossier vacances sur le bureau ».

- Écran : le message documenté SC_MONITORPOWER (l'écran se rallume au premier geste). Windows ne dit pas si l'écran s'est
  éteint : Jarvis dit qu'il l'a DEMANDÉ, jamais que c'est fait.
- Dossier : un dossier vide, seulement à l'emplacement DIT dans la demande (bureau, documents, téléchargements), demandé
  à Windows (SHGetKnownFolderPath), jamais ailleurs et jamais par défaut ; nom vérifié (caractères et noms réservés de
  Windows) ; Jarvis relit le nom et l'emplacement et attend « oui » ; au « oui », profil, emplacement et collision sont
  revérifiés ; rien n'est remplacé ni fusionné (un dossier OU un fichier du même nom : refus) ; la création est relue
  avant d'être annoncée. Jamais en mode invité ni pour un profil enfant ; profil illisible : refus.
Pendant les essais, aucune de ces actions n'atteint le vrai PC."""
import os
import re
import sys
import unicodedata

RIEN = "Je n'ai rien changé."
_DEBUT = r"^(?:jarvis[ ,]+)?(?:(?:est-ce que )?(?:tu peux|peux-tu|pourrais-tu|tu pourrais) )?"
_ECRAN = re.compile(_DEBUT + r"(?:(?:eteins|eteindre|coupe[rz]?|mets? en veille) (?:l'|mon |mes |les |le )(?:ecrans?|moniteurs?)"
                    r"|mets? (?:l'|mon |mes |les |le )(?:ecrans?|moniteurs?) en veille)(?: du pc| de l'ordinateur)?$")
_LIEUX = {"bureau": ("{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}", "le bureau"),
          "documents": ("{FDD39AD0-238F-46AF-ADB4-6C85480369C7}", "tes documents"),
          "telechargements": ("{374DE290-123F-4565-9164-39C4925E467B}", "tes téléchargements")}
_OU = r"(?:sur (?:le |mon )(?P<bureau>bureau)|dans (?:les |mes |le dossier )?(?P<documents>documents)|dans (?:les |mes |le dossier )?(?P<telechargements>telechargements))"
_DOSSIER = re.compile(_DEBUT + r"(?:cree[rz]?|fais|faire|ajoute[rz]?|mets?)(?:[- ]moi)? (?:un |le )(?:nouveau )?(?:dossier|repertoire)"
                      r"(?: (?:nomme|appele|intitule|qui s'appelle))? (?P<nom>.+?)(?: " + _OU + r")?$")
_DOSSIER_DEBUT = re.compile(_DEBUT + r"(?:cree[rz]?|fais|faire|ajoute[rz]?|mets?)(?:[- ]moi)? (?:un |le )(?:nouveau )?(?:dossier|repertoire)$")
_OU_DOSSIER = re.compile(r"^(?:ou (?:sont|se trouvent|se rangent|vont|sont ranges|sont passes)|ou (?:est-ce que )?je (?:trouve|retrouve|peux trouver)|"
                         r"ou (?:est|se trouve) le dossier(?: de| des)?) (?:mes |les |tous mes )?(?P<lequel>telechargements|documents)$|"
                         r"^ou (?:vont|sont) les fichiers que (?:je telecharge|j'ai telecharges)$")
_RESERVES = {"con", "prn", "aux", "nul"} | {f"com{i}" for i in range(1, 10)} | {f"lpt{i}" for i in range(1, 10)}
_source_emplacement = None      # pour les essais : fonction(cle) -> chemin du dossier fictif
_action_ecran = None            # pour les essais : fonction() qui note la demande


def _simple(s):
    s = unicodedata.normalize("NFD", str(s or "").casefold().replace("’", "'"))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.strip(" .!?").split())


def _phrase(t):
    return re.sub(r"[\s,]*(?:s'il (?:te|vous) plait|stp|svp)\W*$", "", _simple(t)).strip(" .!?,")


def _en_essai():
    return bool("bac_a_sable" in sys.modules or os.environ.get("JARVIS_DONNEES_ESSAI") or os.environ.get("JARVIS_BAC_SOURCE")
                or os.environ.get("JARVIS_JOURNAL_ESSAI"))


def _eteindre_ecran():
    if _action_ecran is not None:
        return _action_ecran()
    if _en_essai():
        raise PermissionError("Écran réel interdit pendant les essais.")
    import ctypes
    # HWND_BROADCAST, WM_SYSCOMMAND, SC_MONITORPOWER, 2 = éteindre (documenté par Microsoft)
    if not ctypes.windll.user32.PostMessageW(0xFFFF, 0x0112, 0xF170, 2):
        raise OSError("PostMessageW a échoué")


def _emplacement(cle):
    if _source_emplacement is not None:
        return _source_emplacement(cle)
    if _en_essai():
        raise PermissionError("Dossiers réels interdits pendant les essais.")
    import ctypes
    import uuid
    chemin = ctypes.c_wchar_p()
    guid = (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(_LIEUX[cle][0]).bytes_le)
    if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(chemin)) != 0:
        raise OSError("SHGetKnownFolderPath a échoué")
    try:
        return chemin.value
    finally:
        ctypes.windll.ole32.CoTaskMemFree(chemin)


def _nom_d_origine(brut, nom_simple):
    """Le nom tel qu'il a été dit (majuscules et accents), retrouvé dans la phrase d'origine."""
    mots = str(brut or "").replace("’", "'").strip(" .!?").split()
    n = len(nom_simple.split())
    for i in range(len(mots) - n, -1, -1):          # depuis la fin : le nom suit le verbe (« crée un dossier Crée »)
        if _simple(" ".join(mots[i:i + n])) == nom_simple:
            return " ".join(mots[i:i + n]).strip(" ,.;!?")
    return nom_simple


def _nom_valide(nom):
    return bool(nom and len(nom) <= 60 and not re.search(r'[\\/:*?"<>|\x00-\x1f]', nom) and not nom.endswith((".", " "))
                and nom.strip(". ") and nom.split(".")[0].strip().lower() not in _RESERVES)


def _profil():
    """(refus à dire ou None, identité du profil). Tout ce qui ne se lit pas vaut refus."""
    try:
        import jarvis_enfant, jarvis_extras, jarvis_profils
        if jarvis_extras.invite() or jarvis_enfant.actif():
            return "Je ne crée pas de dossier sur ce PC en mode invité ni pour un profil enfant. " + RIEN, None
        return None, jarvis_profils.actif()
    except Exception:
        return "Je n'ai pas pu vérifier le profil en cours. " + RIEN, None


def _dans(cle):
    return "sur le bureau" if cle == "bureau" else "dans " + _LIEUX[cle][1]


def _chemin(cle, nom):
    """(refus à dire ou None, chemin). Rien n'est créé ici."""
    try:
        parent = _emplacement(cle)
        if not parent or not os.path.isabs(parent) or not os.path.isdir(parent):
            raise OSError("emplacement introuvable")
    except Exception:
        return f"Je n'ai pas trouvé {_LIEUX[cle][1]} sur ce PC. " + RIEN, None
    chemin = os.path.join(parent, nom)
    if os.path.normcase(os.path.realpath(os.path.dirname(chemin))) != os.path.normcase(os.path.realpath(parent)) \
            or os.path.basename(chemin) != nom:
        return f"« {nom} » n'est pas un nom de dossier accepté par Windows. " + RIEN, None
    if os.path.lexists(chemin):
        return f"« {nom} » existe déjà {_dans(cle)}. " + RIEN, None
    return None, chemin


def _creer(cle, nom, profil, chemin_demande):
    """Au « oui » : tout est revérifié, puis une seule création, relue."""
    refus, actuel = _profil()
    if refus:
        return refus
    if actuel != profil:
        return "Le profil a changé depuis la demande. " + RIEN
    refus, chemin = _chemin(cle, nom)
    if refus:
        return refus
    if os.path.normcase(chemin) != os.path.normcase(chemin_demande):
        return "L'emplacement a changé depuis la demande. " + RIEN
    try:
        os.mkdir(chemin)                             # échoue si le nom existe : jamais de remplacement ni de fusion
    except OSError:
        return f"Windows a refusé de créer le dossier « {nom} ». " + RIEN
    if not os.path.isdir(chemin) or os.listdir(chemin):
        return f"Je n'ai pas pu confirmer la création du dossier « {nom} »."
    return f"C'est fait, le dossier « {nom} » est créé {_dans(cle)}."


def _creer_dossier(m, brut):
    refus, profil = _profil()
    if refus:
        return refus
    cle = next((k for k in _LIEUX if m[k]), None)
    nom = _nom_d_origine(brut, m["nom"].strip())
    if re.search(r"\b(?:dans|sur|sous|a cote de|pres de)\b", _simple(nom)):
        return "Je crée un dossier seulement sur le bureau, dans tes documents ou dans tes téléchargements. " + RIEN
    if not _nom_valide(nom):
        return f"« {nom} » n'est pas un nom de dossier accepté par Windows. " + RIEN
    if cle is None:
        return f"Où veux-tu le dossier « {nom} » ? Redis-le avec : sur le bureau, dans mes documents ou dans mes téléchargements. " + RIEN
    refus, chemin = _chemin(cle, nom)
    if refus:
        return refus
    module = sys.modules.get("jarvis_commandes")
    if module is None or not hasattr(module, "demander_confirmation"):
        return "Je ne peux pas te demander confirmation ici, donc je ne crée pas le dossier. " + RIEN
    module.demander_confirmation(lambda: _creer(cle, nom, profil, chemin))
    return f"Créer un dossier vide « {nom} » {_dans(cle)} ? Dis oui pour confirmer."


def commande(t, brut=""):
    """La phrase à dire, ou None si la demande n'est pas une de ces deux actions."""
    s = _phrase(t)
    if not s or len(s) > 120:
        return None
    if _ECRAN.fullmatch(s):
        try:
            _eteindre_ecran()
        except Exception:
            return "Je n'ai pas pu demander à Windows d'éteindre l'écran. " + RIEN
        return "J'ai demandé à Windows d'éteindre l'écran. Bouge la souris ou appuie sur une touche pour le rallumer."
    m = _OU_DOSSIER.fullmatch(s)
    if m:                                            # le chemin réel n'est pas lu à voix haute : il nomme le compte Windows
        if (m["lequel"] or "telechargements") == "documents":
            return "Tes documents sont dans le dossier Documents de ton compte Windows. Dis « ouvre mes documents » pour l'afficher."
        return ("Tes téléchargements sont dans le dossier Téléchargements de ton compte Windows. "
                "Dis « ouvre mes téléchargements » pour l'afficher.")
    if _DOSSIER_DEBUT.fullmatch(s):
        return "Quel nom pour ce dossier, et où ? Dis par exemple : crée un dossier vacances sur le bureau. " + RIEN
    m = _DOSSIER.fullmatch(s)
    if m:
        return _creer_dossier(m, brut or t)
    return None
