# -*- coding: utf-8 -*-
"""2.17 (objectif 8, adaptation à chaque PC) : ce que Windows sait de CE PC, en LECTURE SEULE.

- « avec quoi s'ouvre un pdf », « quel programme ouvre les fichiers docx », « quelle est l'application par défaut pour
  les photos » : l'association de fichiers, demandée à Windows (AssocQueryString), jamais modifiée.
- « est-ce que la calculatrice vient du Store », « d'où vient l'application Photos », « combien d'applications j'ai » :
  la liste du menu Démarrer déjà tenue par Jarvis (Get-StartApps, jarvis_commandes._applications_store).
- « change le programme qui ouvre les pdf » : refus expliqué. Windows réserve ce choix à l'utilisateur ; Jarvis peut
  seulement ouvrir la page « Applications par défaut » des paramètres.

Rien n'est écrit, ni dans le registre ni ailleurs. En essai (bac à sable), Windows n'est pas interrogé : les essais
fournissent des tables fictives par `lecture_association` et `liste_applications`."""
import os
import re
import sys
import unicodedata

RIEN = "Je n'ai rien changé."
PAGE_DEFAUT = "ms-settings:defaultapps"

# mot dit -> (extension interrogée, façon de le dire)
_TYPES = {
    "pdf": (".pdf", "les fichiers PDF"), "docx": (".docx", "les documents Word"), "doc": (".doc", "les anciens documents Word"),
    "word": (".docx", "les documents Word"), "xlsx": (".xlsx", "les classeurs Excel"), "excel": (".xlsx", "les classeurs Excel"),
    "pptx": (".pptx", "les présentations PowerPoint"), "powerpoint": (".pptx", "les présentations PowerPoint"),
    "txt": (".txt", "les fichiers texte"), "texte": (".txt", "les fichiers texte"), "csv": (".csv", "les fichiers CSV"),
    "photo": (".jpg", "les photos"), "image": (".jpg", "les images"), "jpg": (".jpg", "les images JPG"),
    "jpeg": (".jpg", "les images JPG"), "png": (".png", "les images PNG"), "gif": (".gif", "les images GIF"),
    "musique": (".mp3", "la musique"), "chanson": (".mp3", "la musique"), "mp3": (".mp3", "les fichiers MP3"),
    "wav": (".wav", "les fichiers WAV"), "flac": (".flac", "les fichiers FLAC"),
    "video": (".mp4", "les vidéos"), "film": (".mp4", "les vidéos"), "mp4": (".mp4", "les vidéos MP4"),
    "mkv": (".mkv", "les vidéos MKV"), "avi": (".avi", "les vidéos AVI"),
    "zip": (".zip", "les archives ZIP"), "archive": (".zip", "les archives ZIP"), "odt": (".odt", "les documents ODT"),
    "epub": (".epub", "les livres EPUB"),
}
# le navigateur a déjà sa réponse (jarvis_navigateur_voix) : on ne la double pas
_PAS_ICI = re.compile(r"\b(?:navigateur|internet|web|liens?|sites?|mails?|courriers?)\b")

_ART = r"(?:un |une |les |des |le |la |mes |du |de la |l')?"
_FICHIER = r"(?:fichiers? |documents? |extensions? )?"
_QUOI = r"(?P<quoi>\.?[a-z0-9]{2,12}(?: [a-z0-9]{2,12})?)"
_LOGICIEL = r"(?:programme|logiciel|application|appli)"
_ICI = r"(?: sur (?:ce|mon|le) (?:pc|ordi\w*)| par defaut| sous windows| dans windows| ici)*"
_LIRE = (
    re.compile(r"^(?:dis[- ]moi )?(?:avec|par|dans) (?:quoi|quel(?:le)? " + _LOGICIEL + r") (?:s'ouvre(?:nt)?|tu ouvres|windows ouvre|on ouvre|"
               r"est ouvert|sont ouverts|se lit|se lisent|se lance(?:nt)?) " + _ART + _FICHIER + _QUOI + _ICI + "$"),
    re.compile(r"^(?:dis[- ]moi )?quel(?:le)? (?:est )?(?:l'|le |la )?" + _LOGICIEL + r" (?:qui )?(?:ouvre|lit|lance|affiche|est utilisee? pour(?: ouvrir| lire)?|"
               r"sert a (?:ouvrir|lire)|pour (?:ouvrir|lire)) " + _ART + _FICHIER + _QUOI + _ICI + "$"),
    re.compile(r"^(?:dis[- ]moi )?(?:quel(?:le)? est |c'est quoi )?(?:l'|mon |le |la |ma )?" + _LOGICIEL + r" par defaut (?:pour|des|de|du) (?:ouvrir |lire )?"
               + _ART + _FICHIER + _QUOI + _ICI + "$"),
)
_CHANGER = re.compile(r"^(?:est[- ]ce que tu peux |tu peux |peux[- ]tu )?(?:change\w*|modifie\w*|remplace\w*|choisis|definis|mets|associe\w*) .*"
                      r"(?:\b" + _LOGICIEL + r"\b.*\b(?:qui ouvre|qui lit|par defaut|pour ouvrir|pour lire)\b|\bassociations? de fichiers?\b)")
_PAGE = re.compile(r"^(?:ouvre|affiche|montre(?:[- ]moi)?|va dans|lance) (?:les |la page des |les reglages des |les parametres des |la liste des )?"
                   r"(?:applications|applis|programmes|logiciels) par defaut$")
_NOM = r"(?:l'application |l'appli |le logiciel |le programme |le jeu )?(?:le |la |les |l')?(?P<nom>[a-z0-9+.' -]{2,40}?)"
_ORIGINE = (
    re.compile(r"^(?:est[- ]ce que |dis[- ]moi si )?" + _NOM + r" (?:vient|provient|est une application|est une appli|est un programme|a ete installee?) "
               r"(?:du|de la boutique|depuis le|par le|sur le) ?(?:microsoft |windows )?(?:store|boutique)(?: microsoft| windows)?$"),
    re.compile(r"^(?:dis[- ]moi )?d'ou (?:vient|provient) " + _NOM + "$"),
)
_COMBIEN = re.compile(r"^(?:dis[- ]moi )?(?:combien (?:d'applications|d'applis|de programmes|de logiciels) (?:j'ai|ai[- ]je|sont installe\w*|il y a|y a[- ]t[- ]il)"
                      r"(?: d'installe\w*| installe\w*)?|quel(?:le)?s (?:applications|applis|programmes|logiciels) sont installe\w*|"
                      r"(?:liste|donne[- ]moi la liste de|montre[- ]moi) (?:mes |les )(?:applications|applis|programmes|logiciels)(?: installe\w*)?)" + _ICI + "$")

lecture_association = None      # essais : fonction(extension) -> nom du programme, ou None
liste_applications = None       # essais : fonction() -> {nom simplifié: (nom affiché, identifiant)}


def _simple(t):
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"^\W*jarvis\W+", "", t)
    t = re.sub(r"[\s,]*(?:s'il (?:te|vous) plait|stp|svp)\W*$", "", t)
    return " ".join(t.split()).strip(" .!?,")


def _en_essai():
    return bool("bac_a_sable" in sys.modules or os.environ.get("JARVIS_DONNEES_ESSAI") or os.environ.get("JARVIS_BAC_SOURCE")
                or os.environ.get("JARVIS_JOURNAL_ESSAI"))


def _association_windows(extension):
    """Le nom du programme que Windows associe à l'extension (lecture seule), ou None."""
    import ctypes
    taille = ctypes.c_ulong(260)
    tampon = ctypes.create_unicode_buffer(taille.value)
    # ASSOCF_NONE, ASSOCSTR_FRIENDLYAPPNAME (4) : le nom affiché par Windows dans « Ouvrir avec »
    code = ctypes.windll.shlwapi.AssocQueryStringW(0, 4, extension, None, tampon, ctypes.byref(taille))
    nom = tampon.value.strip() if code == 0 else ""
    return nom or None


def association(extension):
    lire = lecture_association or (None if _en_essai() else _association_windows)
    if lire is None:
        return None
    try:
        nom = str(lire(extension) or "").strip()
    except Exception:
        return None
    # Windows répond « Choisir une application » quand rien n'est associé
    if not nom or re.search(r"(?i)choisir une app|pick an app|openwith|s[ée]lectionner une app", nom):
        return None
    return re.sub(r"(?i)\.exe$", "", nom)[:60]


def _applications():
    if liste_applications is not None:
        lire = liste_applications
    elif _en_essai():
        return None
    else:
        lire = getattr(sys.modules.get("jarvis_commandes"), "_applications_store", None)
    try:
        return dict(lire()) if lire else None
    except Exception:
        return None


def _type(quoi):
    quoi = quoi.strip()
    if quoi.startswith("."):
        ext = quoi[1:]
        return ("." + ext, f"les fichiers {ext.upper()}") if re.fullmatch(r"[a-z0-9]{2,5}", ext) else None
    for mot in (quoi, quoi.rstrip("s"), quoi.split()[-1], quoi.split()[-1].rstrip("s")):
        if mot in _TYPES:
            return _TYPES[mot]
    return None


def _empaquetee(identifiant):
    return "!" in str(identifiant)


def _trouver(nom, applis):
    cle = re.sub(r"[^a-z0-9+ ]", " ", nom)
    cle = " ".join(cle.split())
    if not cle:
        return None
    if cle in applis:
        return applis[cle]
    proches = [v for k, v in applis.items() if re.search(r"(?:^| )" + re.escape(cle) + r"(?: |$)", k)]
    return proches[0] if len(proches) == 1 else None


def commande(t, enfant=False):
    """La réponse à dire, ou None si la demande ne porte pas sur les associations ou l'origine des applications."""
    s = _simple(t)
    if not s or len(s.split()) > 16:
        return None
    if _PAGE.fullmatch(s):
        if enfant:
            return "Les paramètres de Windows, c'est réservé aux parents. " + RIEN
        try:
            os.startfile(PAGE_DEFAUT)
        except Exception:
            return "Je n'ai pas réussi à ouvrir les paramètres de Windows."
        return "J'ouvre la page « Applications par défaut » des paramètres de Windows. Je n'y change rien moi-même."
    if _CHANGER.search(s) and not _PAS_ICI.search(s):
        return ("Je ne change pas le programme qui ouvre un type de fichier : Windows réserve ce choix à l'utilisateur. "
                "Dis « ouvre les applications par défaut » et choisis-le dans la page qui s'affiche. " + RIEN)
    for motif in _LIRE:
        m = motif.fullmatch(s)
        if not m or _PAS_ICI.search(s):
            continue
        genre = _type(m.group("quoi"))
        if not genre:
            return None
        nom = association(genre[0])
        if nom:
            return f"D'après Windows, {genre[1]} s'ouvrent avec {nom} sur ce PC." if genre[1].startswith("les ") \
                else f"D'après Windows, {genre[1]} s'ouvre avec {nom} sur ce PC."
        a_quoi = "aux " + genre[1][4:] if genre[1].startswith("les ") else "à " + genre[1]
        return (f"Je n'ai pas pu lire dans Windows le programme associé {a_quoi} : aucun n'est peut-être choisi. "
                "Dis « ouvre les applications par défaut » pour le voir.")
    if _COMBIEN.fullmatch(s):
        applis = _applications()
        if not applis:
            return "Je n'ai pas pu lire la liste des applications de Windows."
        store = sum(1 for _nom, ident in applis.values() if _empaquetee(ident))
        return (f"Le menu Démarrer de Windows compte {len(applis)} application{'s' if len(applis) > 1 else ''}, dont {store} "
                f"vien{'nen' if store > 1 else ''}t du Microsoft Store ou de Windows lui-même. Je ne les énumère pas toutes : "
                "demande-moi par exemple « est-ce que Paint est installé ».")
    for motif in _ORIGINE:
        m = motif.fullmatch(s)
        if not m:
            continue
        nom = m.group("nom").strip()
        if re.fullmatch(r"(?:ca|cela|ce bruit|ce son|cette erreur|ce message|cette musique|ce fichier|le vent|la pluie|.* (?:mot|expression|nom|bruit|odeur))", nom) \
                or (motif is _ORIGINE[1] and not re.search(r"\b(?:application|appli|logiciel|programme|jeu)\b", s)):
            return None
        applis = _applications()
        if not applis:
            return "Je n'ai pas pu lire la liste des applications de Windows."
        trouve = _trouver(nom, applis)
        if not trouve:
            return f"Je ne trouve pas « {nom} » dans le menu Démarrer de ce PC : je ne peux pas dire d'où il vient."
        if _empaquetee(trouve[1]):
            return (f"{trouve[0]} est une application empaquetée : elle vient du Microsoft Store ou de Windows lui-même. "
                    "Windows ne me dit pas lequel des deux.")
        return f"{trouve[0]} est un programme classique, installé en dehors du Microsoft Store."
    return None
