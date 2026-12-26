# -*- coding: utf-8 -*-
"""JARVIS 2.23 - les fichiers, dits naturellement (problèmes n° 6, 7, 38, 39, 51, 97, 321, 330, 345, 349).

  - « lis-moi le fichier liste de courses », « où est le fichier budget », « ferme-le » ;
  - « le fichier menu point csv », « … du dossier travail », « … qui est sur le bureau », « … avec Notepad++ » ;
  - « combien de fichiers dans mon dossier factures », « renomme le dossier vacances en été » (après un oui, et ça s'annule).
La recherche et les protections sont celles de jarvis_demandes175 : programmes déguisés, noms personnels, accord de Windows."""
import os
import re
import time

from jarvis_reponses import plat

_dernier = {"chemin": None, "quand": 0.0}
_MUSIQUE_ESSAI = None                 # essais seulement : un dossier de musique inventé

EXT = {"csv": (".csv",), "txt": (".txt",), "texte": (".txt",), "pdf": (".pdf",), "html": (".html", ".htm"), "word": (".docx", ".doc", ".odt"), "docx": (".docx",), "excel": (".xlsx", ".xls", ".ods", ".csv"), "xlsx": (".xlsx",),
       "jpg": (".jpg", ".jpeg"), "jpeg": (".jpg", ".jpeg"), "png": (".png",), "powerpoint": (".pptx", ".ppt"), "zip": (".zip",), "mp3": (".mp3",), "mp4": (".mp4",)}
_LOGICIELS = {"notepad++": "notepad++", "notepad plus plus": "notepad++", "bloc-notes": "notepad", "bloc notes": "notepad", "notepad": "notepad", "word": "winword", "excel": "excel", "powerpoint": "powerpnt", "vlc": "vlc",
              "paint": "mspaint", "libreoffice": "soffice", "libre office": "soffice", "wordpad": "wordpad", "acrobat": "acrobat", "adobe": "acrobat", "chrome": "chrome", "firefox": "firefox", "edge": "msedge"}
_LIEUX = {"bureau": "bureau", "documents": "documents", "document": "documents", "telechargements": "telechargements", "telechargement": "telechargements", "images": "images", "photos": "images", "videos": "videos", "musique": "musique"}


def ouvert(chemin):
    """Appelée quand Jarvis vient d'ouvrir un fichier : « ferme-le » saura lequel."""
    _dernier.update(chemin=chemin, quand=time.time())


def _D():
    import jarvis_demandes175
    return jarvis_demandes175


def _refus():
    try:
        from jarvis_permissions import refus_documents_windows
        return refus_documents_windows()
    except Exception:
        return None


def _analyser(nom):
    """« menu fête point csv du dossier travail avec vlc » -> (nom, extensions, dossier, lieu, logiciel)."""
    ext = dossier = lieu = logiciel = None
    nom = re.sub(r" (?:sur|dans) (?:mon |le |l'|ce )?(?:pc|ordinateur|ordi|disque(?: dur)?)$", "", nom)
    m = re.search(r" (?:avec|dans) (?:le logiciel |le programme )?(" + "|".join(re.escape(k) for k in sorted(_LOGICIELS, key=len, reverse=True)) + r")$", nom)
    if m:
        logiciel, nom = m[1], nom[:m.start()]
    for _ in range(3):
        m = re.search(r",? (?:du|qui est dans le|qui est dans mon|dans le|dans mon|range dans le) dossier (.+)$", nom)
        if m:
            d = m[1].strip()
            if d in _LIEUX:
                lieu = _LIEUX[d]
            else:
                dossier = d
            nom = nom[:m.start()]
        m = re.search(r",? (?:(?:qui (?:est|se trouve) )?(?:sur|dans) (?:mon |le |mes |les |la |ma )?|du |de mes |des )(" + "|".join(_LIEUX) + r")$", nom)
        if m and nom[:m.start()].strip():
            lieu, nom = _LIEUX[m[1]], nom[:m.start()]
        m = re.search(r"(?: point | ?\.| en (?:format )?|(?: version| format) )(" + "|".join(EXT) + r")$", nom)
        if m:
            ext, nom = EXT[m[1]], nom[:m.start()]
    nom = re.sub(r"^(?:qui s'appelle|nomme|appele|intitule|de |du |des |d'|le |la |mon |ma )\s*", "", nom.strip(" ,"))
    return nom.strip(), ext, dossier, lieu, logiciel


def _chercher(nom, ext, dossier, lieu):
    """(candidats, exact) : [(score, chemin, False)], le meilleur d'abord."""
    D = _D()
    res = D.chercher_par_nom(nom, "fichier", dans=lieu)
    if ext:
        res = [r for r in res if os.path.splitext(r[1])[1].lower() in ext]
    if dossier:
        res = [r for r in res if plat(dossier) in [plat(x) for x in os.path.dirname(r[1]).split(os.sep)]]
    exacts = [r for r in res if r[0] >= 1.5]
    pareils = [r for r in exacts if r[0] >= 2.19]
    return (pareils or exacts or res), bool(exacts)


def _ou(chemin):
    d = os.path.basename(os.path.dirname(chemin))
    return {"desktop": "sur le Bureau", "downloads": "dans les Téléchargements", "documents": "dans Documents", "pictures": "dans Images", "music": "dans Musique", "videos": "dans Vidéos"}.get(d.lower(), f"dans le dossier « {d} »")


def _pas_trouve(nom, dossier=None, lieu=None):
    ou = f" dans le dossier « {dossier} »" if dossier else {"bureau": " sur ton Bureau", "documents": " dans tes Documents", "telechargements": " dans tes Téléchargements"}.get(lieu, " dans tes dossiers habituels (Bureau, Documents, Téléchargements, Images, Musique, Vidéos)")
    return f"Je n'ai trouvé aucun fichier « {nom} »{ou}. Redis-moi son nom, ou seulement un mot de son nom."


def _lire(chemin):
    """Le texte d'un fichier, dit à voix haute : 900 caractères au plus."""
    D = _D()
    risque = D.fichier_risque(chemin)
    if risque:
        return risque
    import jarvis_documents
    base = os.path.basename(chemin)
    passages, probleme = jarvis_documents.lire(chemin)
    texte = " ".join(" ".join(p[1] for p in passages).split())
    ouvert(chemin)
    if not texte:
        return f"Je ne sais pas lire le contenu de « {base} » à voix haute. Dis « ouvre le fichier », suivi de son nom, pour le voir." if probleme else f"« {base} » est vide."
    if len(texte) > 900:
        texte = texte[:900].rsplit(" ", 1)[0] + "… Le texte continue, je m'arrête là."
    return f"Dans « {base} » : {texte}"


def _ouvrir(chemin, logiciel=None):
    D = _D()
    if not logiciel:
        return D._ouvrir_chemin(chemin)
    risque = D.fichier_risque(chemin)
    if risque:
        return risque
    programme = _LOGICIELS[logiciel]
    beau = {"notepad++": "Notepad++", "notepad": "le Bloc-notes", "winword": "Word", "powerpnt": "PowerPoint", "soffice": "LibreOffice", "mspaint": "Paint", "vlc": "VLC", "msedge": "Edge"}.get(programme, logiciel.capitalize())
    import jarvis_web
    exe = jarvis_web._exe_installe(programme)
    if not exe and programme == "notepad":
        exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "notepad.exe")
    if not exe:
        return f"Je ne trouve pas {beau} sur ce PC. Je n'ai rien ouvert. Dis « ouvre le fichier », sans nom de logiciel, et Windows choisira."
    try:
        import subprocess
        subprocess.Popen([exe, chemin], close_fds=True)
    except OSError:
        return f"Je n'arrive pas à lancer {beau}. Je n'ai rien ouvert."
    ouvert(chemin)
    return f"J'ouvre « {os.path.basename(chemin)} » avec {beau}."


def _fermer():
    """La fenêtre qui montre le dernier fichier ouvert, et elle seule."""
    chemin = _dernier["chemin"]
    base = os.path.basename(chemin)
    seul = os.path.splitext(base)[0].lower()
    import jarvis_fenetres as F
    for hwnd, titre, _prog in F.fenetres():
        t = re.sub(r"^[*●•\s]+", "", str(titre or "")).lower()
        if t.startswith(base.lower()) or re.match(re.escape(seul) + r"(?:\s*[-–—|(\[]|\s*$)", t):
            F.fermer(hwnd)
            _dernier["chemin"] = None
            return f"Je ferme « {base} ». S'il n'est pas enregistré, son logiciel va te le demander."
    return f"Je ne vois plus la fenêtre de « {base} »."


def _dossier_nomme(nom):
    """[(chemin)] des dossiers qui portent exactement ce nom."""
    D = _D()
    if nom in _LIEUX:
        noms = D._DOSSIERS_DU_LIEU.get(nom) or (nom,)
        return [r for r in D._racines() if os.path.basename(r.rstrip("\\/")).lower() in noms][:1]
    return [c for s, c, d in D.chercher_par_nom(nom, "dossier") if d and plat(os.path.basename(c)) == plat(nom)]


def _dans(chemin):
    """« sur le bureau », « dans tes documents » : le nom que voit la personne, pas « Desktop »."""
    nom = os.path.basename(chemin.rstrip(os.sep))
    return {"desktop": " sur le bureau.", "documents": " dans tes documents.", "downloads": " dans tes téléchargements.", "pictures": " dans tes images.",
            "music": " dans ta musique.", "videos": " dans tes vidéos."}.get(nom.lower(), f" dans « {nom} ».")


def _compter(nom, quoi):
    trouves = _dossier_nomme(nom)
    if not trouves:
        return f"Je n'ai pas trouvé de dossier « {nom} »."
    images = (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".heic")
    try:
        e = [x for x in os.scandir(trouves[0]) if x.name.lower() not in ("desktop.ini", "thumbs" + ".db") and not x.name.startswith("~$")]
        f = sum(1 for x in e if x.is_file() and (quoi != "photo" or x.name.lower().endswith(images)))
        d = sum(1 for x in e if x.is_dir())
    except OSError:
        return "Je n'arrive pas à lire ce dossier."
    mot = "photo" if quoi == "photo" else "fichier"
    return f"Il y a {f} {mot}{'s' if f > 1 else ''}" + (f" et {d} dossier{'s' if d > 1 else ''}" if d else "") + _dans(trouves[0])


def _renommer(vieux, neuf):
    import jarvis_actions_bureau as A
    neuf = " ".join(neuf.split()).strip(" .")
    if not A._nom_valide(neuf):
        return ("dire", "Windows n'accepte pas ce nom. Donne-m'en un autre, sans signe spécial. Je n'ai rien renommé.")
    L = _dossier_nomme(vieux)
    if vieux in _LIEUX:
        return ("dire", "C'est un dossier de Windows : je ne le renomme pas.")
    if not L:
        return ("dire", f"Je n'ai pas trouvé de dossier « {vieux} ». Je n'ai rien renommé.")
    if len(L) > 1:
        return ("dire", f"J'ai trouvé {len(L)} dossiers « {vieux} » : " + " ; ".join(_ou(c) for c in L[:4]) + ". Renomme-le toi-même, pour ne pas se tromper de dossier.")
    cible = os.path.join(os.path.dirname(L[0]), neuf)
    if os.path.exists(cible):
        return ("dire", f"« {neuf} » existe déjà au même endroit. Je n'ai rien renommé.")
    ancien = os.path.basename(L[0])

    def faire():
        import jarvis_permissions
        try:
            jarvis_permissions.deplacer_annulable(L[0], cible, f"le dossier « {neuf} » reprend son nom « {ancien} »")
        except OSError:
            return "Windows a refusé : un fichier de ce dossier est sûrement ouvert. Je n'ai rien renommé."
        return f"C'est fait : « {ancien} » s'appelle maintenant « {neuf} »."
    return ("demander", faire, f"Je renomme le dossier « {ancien} », {_ou(L[0])}, en « {neuf} » ? Dis oui pour confirmer.")


def _musique(nom):
    """« joue chanson 2 » : le fichier de ce nom dans le dossier Musique, s'il existe (n° 321)."""
    import jarvis_actions_bureau
    import jarvis_musique_locale as L
    if _MUSIQUE_ESSAI is None and jarvis_actions_bureau._en_essai():
        return None
    for f in L.trouver_fichiers([_MUSIQUE_ESSAI] if _MUSIQUE_ESSAI else None):
        if _D()._norm_nom(os.path.splitext(os.path.basename(f))[0]) == _D()._norm_nom(nom):
            return ("dire", _ouvrir(f).replace("J'ouvre", "Je joue"))
    return None


def _vrai(t, morceau):
    import jarvis_quotidien
    return jarvis_quotidien._vrais(t, morceau)


_VERBES = r"(?P<v>lis|lire|relis|ouvre|ouvrir|rouvre|montre|affiche)(?:-moi| moi)?"
_FICHIER = r"(?:le |mon |un |ce |la |ma )?(?:fichier|document|doc)s?"


def repondre(texte, avant="", invite=False, enfant=False):
    t, s = " ".join(str(texte or "").replace("’", "'").split()), plat(texte)
    t = re.sub(r"(?i)^\W*(?:dis |hey |ok )?jarvis\W+", "", t).strip(" .!?")
    if not s or len(s) > 200:
        return None
    D = _D()
    # -- fermer le dernier fichier
    if _dernier["chemin"] and time.time() - _dernier["quand"] < 600:
        a = plat(avant)
        if re.fullmatch(r"(?:re)?ferme(?:-| )(?:le fichier|ce fichier|le document|ce document)", s) or (
                re.fullmatch(r"(?:re)?ferme(?:-| )(?:le|la|ca)", s) and re.search(r"\b(?:fichier|document|celui|premier|deuxieme|troisieme|dernier|un|deux|trois|oui)\b", a)):
            return ("dire", _fermer())
    # -- choisir entre plusieurs
    if D._choix_fichier["liste"] and time.time() - D._choix_fichier["quand"] < D._DELAI_CHOIX:
        m = re.fullmatch(r"(?:non )?(?:ouvre |lis )?(?:celui|celle) (?:qui est )?(?:du|de|dans|en|sur)(?: le| la| mon| mes| les)?(?: dossier)? (?:point )?(?P<k>.+)", s)
        if m:
            k = m["k"]
            garde = [c for c in D._choix_fichier["liste"] if os.path.splitext(c)[1].lower() in EXT.get(k, ()) or plat(k) in [plat(x) for x in os.path.dirname(c).split(os.sep)]
                     or _LIEUX.get(k) and os.path.basename(os.path.dirname(c)).lower() in D._DOSSIERS_DU_LIEU.get(_LIEUX[k], ())]
            if len(garde) == 1:
                D._choix_fichier["liste"] = []
                return ("dire", D._ouvrir_chemin(garde[0]))
            return ("dire", "Je ne vois pas lequel. Dis son numéro : un, deux ou trois.")
    # -- sans sujet
    if re.fullmatch(r"(?:re)?cherche[rs]?(?:-moi)? (?:quelque chose )?dans (?:mes notes|mes documents|mes fichiers)", s):
        ou = re.search(r"notes|documents|fichiers", s)[0]
        return ("dire", f"Que dois-je chercher ? Dis par exemple : cherche plombier dans mes {'documents' if ou == 'fichiers' else ou}.")
    if re.fullmatch(r"(?:re)?cherche[rs]?(?:-moi)? (?:un reglage|dans (?:les|tes|vos) reglages)", s):
        return ("puis", "ouvre tes réglages", "Tape ce que tu cherches dans la case de recherche, en haut.")
    # -- expliquer
    if re.fullmatch(r"(?:ouvre|lance|va dans|modifie) (?:le |l'editeur du |l'editeur de )?(?:registre|regedit)(?: de windows)?", s):
        return ("dire", "Je n'ouvre pas le registre de Windows : une erreur dedans peut empêcher le PC de démarrer. Dis-moi plutôt ce que tu veux changer.")
    if re.fullmatch(r"(?:grossis|agrandis|augmente|reduis|diminue) (?:la taille (?:du |des )|le |les )?(?:texte|lettres|caracteres|ecritures?) (?:de windows|a l'ecran|partout|du pc|de l'ordinateur)|les lettres sont trop petites|(?:c'est |tout est )?ecrit trop petit", s):
        try:
            os.startfile("ms-settings:easeofaccess-display")
        except OSError:
            return ("dire", "Va dans Paramètres de Windows, Accessibilité, Taille du texte.")
        return ("dire", "J'ouvre le bon réglage de Windows : déplace le curseur « Taille du texte », puis clique sur Appliquer. Je ne le change pas moi-même.")
    m = re.fullmatch(r"(?:copie|mets dans le presse-papiers?|copie dans le presse-papiers?) (?:le texte|la phrase|ceci|ce qui suit) ?:? (?P<x>.+)", s)
    if m and not re.match(r"(?:selectionne|copie|a l'ecran|de la page|du fichier|dans|sur|et )", m["x"]):
        import jarvis_ecran
        x = _vrai(t, m["x"])
        return ("dire", f"C'est copié : « {x} ». Fais Ctrl et V pour le coller." if jarvis_ecran.ecrire_presse_papiers(x) else "Je n'ai pas réussi à le copier. Réessaie.")
    # -- musique du PC
    m = re.fullmatch(r"(?:joue|joue-moi|ecoute|(?:mets|lance|passe|joue)(?:-moi)? (?:la chanson|le morceau|le titre|le fichier)) (?P<x>.{2,60})", s)
    if m and not invite and not enfant and not re.search(r"\b(?:youtube|spotify|deezer|netflix|radio|avec moi|a un jeu)\b", s):
        r = _musique(re.sub(r"^le fichier ", "", m["x"]))
        if r:
            return r
    # -- fichiers et dossiers nommés
    m = re.fullmatch(r"(?:combien (?:il y a |y a-t-il |j'ai |ai-je )?(?:de |d')?(?P<q>fichiers?|documents?|photos?|elements?)(?: il y a| j'ai| y a-t-il)?|compte (?:les |mes )?(?P<q2>fichiers|photos|documents|elements)|nombre de (?P<q3>fichiers)) (?:dans|sur|du|de) (?:le |la |les |mon |ma |mes )?(?:dossier )?(?P<d>.+)", s)
    if m and not invite and m["d"] not in ("l'index", "index", "la corbeille", "corbeille"):
        refus = _refus()
        return ("dire", refus or _compter(m["d"], "photo" if (m["q"] or m["q2"] or "").startswith("photo") else "fichier"))
    m = re.fullmatch(r"(?:renomme|renommer|change le nom du|peux-tu renommer) (?:le |mon |ce )?dossier (?P<a>.+?) (?:en|par|comme) (?P<b>.+)", s)
    if m:
        if invite or enfant:
            return ("dire", "En mode invité ou pour un profil enfant, je ne renomme rien sur ce PC.")
        refus = _refus()
        return ("dire", refus) if refus else _renommer(m["a"], _vrai(t, m["b"]))
    if invite:
        return None
    m = re.fullmatch(r"(?:ou (?:est|se trouve|j'ai mis|est range|est passe)|dans quel dossier (?:est|se trouve)|(?:re)?trouve(?:-moi)?|j'ai mis ou|cherche(?:-moi)?) " + _FICHIER + r" (?P<n>.+)", s)
    if m:
        refus = _refus()
        if refus:
            return ("dire", refus)
        nom, ext, dossier, lieu, _l = _analyser(m["n"])
        res, exact = _chercher(nom, ext, dossier, lieu)
        if not res:
            return ("dire", _pas_trouve(nom, dossier, lieu))
        if not exact:
            return ("dire", f"Je n'ai pas trouvé exactement « {nom} ». Le plus proche est « {os.path.basename(res[0][1])} », {_ou(res[0][1])}.")
        D._choix_fichier["liste"] = []
        if len(res) == 1:
            D._proposer(nom, res, True)                            # « oui », « ouvre-le » marchent juste après
            return ("dire", f"« {os.path.basename(res[0][1])} » est {_ou(res[0][1])}. Dis « ouvre-le » si tu veux le voir.")
        return ("dire", f"J'en ai trouvé {len(res)} : " + " ; ".join(f"« {os.path.basename(c[1])} » {_ou(c[1])}" for c in res[:4]) + ".")
    m = re.fullmatch(_VERBES + " " + _FICHIER + r" (?P<n>.+)", s)
    if not m:
        return None
    nom, ext, dossier, lieu, logiciel = _analyser(m["n"])
    lire = m["v"] in ("lis", "lire", "relis")
    special = lire or ext or dossier or logiciel or re.search(r"\bqui (?:est|se trouve)\b", m["n"]) or nom in D._PAS_NOMS
    if not special or not nom:
        return None                                               # la recherche habituelle s'en charge
    refus = _refus()
    if refus:
        return ("dire", refus)
    res, exact = _chercher(nom, ext, dossier, lieu)
    if not res:
        return ("dire", _pas_trouve(nom, dossier, lieu))
    if exact and len(res) == 1 and not D._sensible(res[0][1]):
        return ("dire", _lire(res[0][1]) if lire else _ouvrir(res[0][1], logiciel))
    if lire:
        if exact and len(res) == 1 or not exact:
            c = res[0][1]
            return ("demander", lambda: _lire(c), f"« {os.path.basename(c)} », {_ou(c)} : je le lis à voix haute ? Dis oui.")
        c = max((r[1] for r in res), key=lambda p: os.path.getmtime(p) if os.path.exists(p) else 0)
        return ("demander", lambda: _lire(c), f"J'en ai trouvé {len(res)}. Je lis le plus récent, {_ou(c)} ? Dis oui.")
    D._choix_fichier["liste"] = []
    return ("dire", D._proposer(nom, res[:3], exact))
