# -*- coding: utf-8 -*-
"""
JARVIS - la musique du PC, sans Claude ni YouTube (1.81).

Vu dans les rapports du 30/11/2026 : « mets de la musique avec le Media Player », « lis toute ma musique »,
« mets de la musique de mon dossier musique » ouvraient une recherche YouTube. Ici : Jarvis cherche les fichiers
de musique du dossier Musique, en fait une liste de lecture, et l'ouvre avec le lecteur de Windows
(Lecteur multimédia). Rien n'est copié, rien n'est supprimé, rien ne sort du PC.
"""
import os
import random
import re
import tempfile
import subprocess
import unicodedata

EXTENSIONS = (".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".wma")
MAX_MORCEAUX = 1500
MAX_VISITES = 20000

_VERBE = r"(?:mets|met|mette|mettre|mais|joue|jouer|lance|lancer|ecoute|ecouter|lis|lire|passe|demarre|demarrer|fais|jouez|mettez)"
_VLC = re.compile(r"\b(?:avec|sur|dans|via) (?:le lecteur )?vlc(?: media player)?\b")
_LECTEUR = r"(?:vlc|media ?player|lecteur (?:multimedia|windows media|de musique|audio)|windows media(?: player)?|groove|lecteur)"
_SA_MUSIQUE = (r"(?:(?:ma|mes|mon|ta|ton)\s+(?:toute\s+)?(?:musiques?|chansons?|morceaux?|titres?|bibliotheque(?: musicale)?|"
               r"playlist|dossier musique|dossier de musique|dossier musiques?)"
               r"|toute\s+(?:ma|la)\s+musique|(?:dossier|repertoire)\s+(?:de\s+)?musiques?"
               # « la musique du PC », « musique de mon dossier » ; mais « la musique du générique de X » n'est pas le PC
               r"|musiques?\s+(?:de mon|du|sur mon|de l'|dans mon|dans le)\s*(?:dossier|pc|ordinateur|ordi|disque|telephone)\b\s*(?:musiques?)?"
               r"|musiques?\s+(?:locale|locales|enregistree|enregistrees|telechargee|telechargees|stockee|stockees))")
_AILLEURS = re.compile(r"\b(?:youtube|spotify|deezer|apple music|amazon music|qobuz|tele|television|tv|freebox|apple tv|"
                       r"enfant|kids|radio|netflix|disney|ps5|playstation|console)\b")
_HASARD = re.compile(r"\b(?:au hasard|aleatoire|aleatoirement|melange\w*|en vrac|shuffle)\b")
_MOTS_VIDES = frozenset("""a au aux avec un une des du de la le les l d en dans sur mon ma mes ton ta tes ce cet cette ces
jarvis stp svp s il te plait merci moi toi et ou puis que qui toute tout tous toutes musique musiques chanson chansons morceau
morceaux titre titres bibliotheque musicale playlist dossier dossiers pc ordinateur ordi disque lecteur media player windows
multimedia groove audio locale locales enregistree enregistrees telechargee telechargees stockee stockees mets met mette mettre
mais joue jouer lance lancer ecoute ecouter lis lire passe demarre demarrer fais jouez mettez hasard aleatoire aleatoirement
melange melanger vrac shuffle ya y est c'est depuis ouvre ouvrir donc alors juste seulement premier""".split())


def _simple(t):
    t = unicodedata.normalize("NFD", (t or "").lower().replace("’", "'"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", t).strip(" .!?,;:\"'")


# Refonte : expressions préparées une seule fois (demande() est appelée pour chaque phrase dite à Jarvis).
_R_VERBE = re.compile(r"\b" + _VERBE + r"\b")
_R_SA_MUSIQUE = re.compile(_SA_MUSIQUE)
_R_LECTEUR = re.compile(r"\b" + _LECTEUR + r"\b")
_R_SON = re.compile(r"\b(?:musiques?|chansons?|morceaux?|titres?|playlist|son|audio)\b")
_R_OUVRE_DOSSIER = re.compile(r"\b(?:ouvre|ouvrir)\b.*\bdossier\b")
_R_JOUER = re.compile(r"\b(?:mets|joue|lance|ecoute|lis|passe|demarre)\b")


def demande(t):
    """(vrai, mots précis, au hasard ?) si la phrase demande la musique du PC ; sinon None."""
    s = _simple(t)
    if not s or len(s.split()) > 22 or _AILLEURS.search(s) or not _R_VERBE.search(s):
        return None
    if not (_R_SA_MUSIQUE.search(s) or (_R_LECTEUR.search(s) and _R_SON.search(s))):
        return None
    if _R_OUVRE_DOSSIER.search(s) and not _R_JOUER.search(s):
        return None                                     # « ouvre mon dossier musique » : c'est l'explorateur, pas la lecture
    restant = re.sub(r"[\W_]+", " ", _VLC.sub(" ", s))
    mots = [m for m in re.split(r"[\s']+", restant) if m and m not in _MOTS_VIDES]
    return True, mots, bool(_HASARD.search(s))


def _dossiers_musique():
    home = os.path.expanduser("~")
    candidats = [os.path.join(home, "Music"), os.path.join(home, "Musique"),
                 os.path.join(home, "OneDrive", "Music"), os.path.join(home, "OneDrive", "Musique")]
    try:
        import ctypes
        from ctypes import wintypes
        buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
        if ctypes.windll.shell32.SHGetFolderPathW(0, 13, 0, 0, buf) == 0 and buf.value:   # CSIDL_MYMUSIC
            candidats.insert(0, buf.value)
    except Exception:
        pass
    vus, sortie = set(), []
    for c in candidats:
        k = os.path.normcase(os.path.abspath(c))
        if k not in vus and os.path.isdir(c):
            vus.add(k)
            sortie.append(c)
    return sortie


def trouver_fichiers(dossiers=None):
    """Les fichiers de musique (chemins), du plus récent dossier au plus ancien ; la visite est bornée."""
    fichiers, visites = [], 0
    for racine in (dossiers if dossiers is not None else _dossiers_musique()):
        for chemin, sous, noms in os.walk(racine):
            sous[:] = [d for d in sous if not d.startswith(".") and d.lower() not in ("$recycle.bin",)]
            for nom in sorted(noms):
                visites += 1
                if visites > MAX_VISITES:
                    return fichiers
                if nom.lower().endswith(EXTENSIONS):
                    fichiers.append(os.path.join(chemin, nom))
                    if len(fichiers) >= MAX_MORCEAUX:
                        return fichiers
    return fichiers


def _liste_de_lecture(fichiers):
    dossier = os.path.join(tempfile.gettempdir(), "jarvis-musique")
    os.makedirs(dossier, exist_ok=True)
    chemin = os.path.join(dossier, "ma_musique.m3u8")
    with open(chemin, "w", encoding="utf-8", newline="\r\n") as f:
        f.write("#EXTM3U\n")
        for fic in fichiers:
            f.write(os.path.abspath(fic) + "\n")
    return chemin


def _lecteur_vlc():
    """Un chemin local identifié, jamais un fragment de texte dicté."""
    import jarvis_web
    connus = [os.path.join(r, "VideoLAN", "VLC", "vlc.exe")
              for r in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
                        os.environ.get("LOCALAPPDATA")) if r]
    try:
        connus.append(jarvis_web._exe_installe("vlc"))
    except (OSError, ImportError):
        pass
    return next((p for p in connus if p and os.path.basename(p).lower() == "vlc.exe"
                 and re.match(r"^[A-Za-z]:[\\/]", p) and os.path.isfile(p)), None)


def _nom_relatif(fichier, racines):
    # Le profil Windows, la lettre du disque et l'extension ne sont pas des artistes.
    chemin = os.path.normcase(os.path.normpath(fichier))
    for prefixe in racines:
        if chemin.startswith(prefixe):
            return os.path.splitext(chemin[len(prefixe):])[0]
    return os.path.splitext(os.path.basename(fichier))[0]


def _selection(fichiers, dossiers, mots):
    racines = sorted({os.path.normcase(os.path.normpath(r)).rstrip(os.sep) + os.sep for r in dossiers},
                     key=len, reverse=True)
    demandes = set(mots)
    trouves, propositions = [], set()
    for fichier in fichiers:
        relatif = _nom_relatif(fichier, racines)
        if demandes <= set(re.findall(r"[^\W_]+", _simple(relatif))):
            trouves.append(fichier)
        elif not trouves and any(c in relatif for c in "äöüß"):
            # Une variante orthographique propose un titre sans lancer à la place de l'utilisateur.
            variante = relatif.translate(str.maketrans({"ä":"ae", "ö":"oe", "ü":"ue", "ß":"ss"}))
            if demandes <= set(re.findall(r"[^\W_]+", _simple(variante))):
                propositions.add(os.path.splitext(os.path.basename(fichier))[0])
    return trouves, next(iter(propositions)) if not trouves and len(propositions) == 1 else None


def commande(t, enfant=False, invite=False):
    """La phrase à dire si la demande est « mets ma musique / avec le Media Player », sinon None (la demande suit son cours)."""
    if enfant or invite:
        return None
    d = demande(t)
    if not d:
        return None
    _, mots, hasard = d
    vlc = None
    if _VLC.search(_simple(t)):
        vlc = _lecteur_vlc()
        if not vlc:
            return "Je ne trouve pas VLC sur ce PC. Je n'ai pas lancé d'autre lecteur."
    dossiers = _dossiers_musique()
    fichiers = trouver_fichiers(dossiers)
    if not fichiers:
        return ("Je ne trouve aucune musique dans ton dossier Musique. Mets-y tes fichiers, puis redis-moi de la lancer ; "
                "ou dis-moi un titre, et je le cherche sur YouTube.")
    choisis = fichiers
    if mots:                                             # « mets Barbara de ma musique » : seulement ce qui correspond
        choisis, proposition = _selection(fichiers, dossiers, mots)
        if proposition:
            return "Je ne trouve pas ce titre exact. Le titre le plus proche est « " + proposition + " »."
        if not choisis:
            return ("Je ne trouve pas « " + " ".join(mots) + " » dans ta musique, sur ce PC. "
                    "Dis-moi seulement : mets ma musique, pour tout lancer.")
    if hasard or not mots:
        choisis = list(choisis)
        if hasard:
            random.shuffle(choisis)
    try:
        liste = _liste_de_lecture(choisis)
        if vlc:
            subprocess.Popen([vlc, liste], close_fds=True)
        else:
            os.startfile(liste)
    except Exception as erreur:
        print("Musique du PC :", erreur)
        if vlc:
            return "Je n'arrive pas à ouvrir la liste dans VLC."
        return "Je n'arrive pas à ouvrir le lecteur de musique de Windows. Tu peux ouvrir toi-même ton dossier Musique."
    n = len(choisis)
    quoi = "morceau" if n == 1 else "morceaux"
    if vlc:
        return f"J'ai transmis la liste à VLC : {n} {quoi}."
    return f"J’ai transmis la liste au lecteur par défaut : {n} {quoi}."
