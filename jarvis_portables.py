# -*- coding: utf-8 -*-
"""JARVIS 2.17 (objectif 8) - les logiciels portables (sans installation), trouvés à faible coût.

Un logiciel portable n'a ni raccourci dans le menu Démarrer ni entrée dans Windows : « ouvre … » ne le trouvait jamais.
Jarvis regarde seulement dans les dossiers prévus pour cela, sur deux niveaux au plus et sans rien ouvrir :
  - « PortableApps », « Portable », « Portables », « Logiciels portables » à la racine des disques fixes ou amovibles,
    dans le dossier personnel, les Documents et le Bureau ;
  - les dossiers ajoutés à la main dans config.json ({"dossiers_portables": ["D:\\\\Outils"]}).
Jamais les Téléchargements ni le reste du disque (on y trouverait des installateurs), jamais un programme
d'installation, de désinstallation ou de mise à jour. La liste est gardée cinq minutes et plafonnée.

  « quels logiciels portables tu connais », « où sont mes logiciels portables »        (lecture seule)
  « ouvre outil fictif », « lance outil fictif portable »                               (dans jarvis_commandes)
Plusieurs logiciels de ce nom : Jarvis les nomme et demande lequel. Profil enfant ou invité : jamais ouvert.

Avant tout lancement (controle, ci-dessous), la cible est vérifiée à l'instant même :
  - jamais un emplacement réseau (chemin \\\\serveur ou lecteur réseau), ni un lecteur d'une autre sorte que fixe ou amovible ;
  - jamais à travers un lien ou une jonction (le programme, ou un dossier au-dessus de lui) ;
  - le programme doit exister, être un vrai fichier, et son empreinte est relevée.
Un « oui » est demandé AVANT de lancer : toujours depuis un support amovible ; la première fois pour un logiciel que
ce profil n'a jamais confirmé ; de nouveau si le programme a été remplacé depuis (empreinte différente). Ce qui a
été confirmé est gardé par profil dans portables_connus.json (chemin et empreinte, rien d'autre).
Essais : « lecture_dossiers », « lecture_contenu » et « lecture_etat » sont remplacées par des données fictives ;
sans elles, aucun disque n'est lu en essai."""
import hashlib
import json
import os
import re
import sys
import threading
import time
import unicodedata

DUREE_CACHE = 300
MAXIMUM = 300                    # logiciels gardés au plus
MAX_PAR_DOSSIER = 5
NOMS = ("PortableApps", "Portable", "Portables", "Logiciels portables")
_EXCLUS = re.compile(r"unins|setup|install|update|updater|maj|crash|report|helper|service|daemon|elevat|redist|vcredist|"
                     r"launcher_?helper|notification|^7zg?$|console$")

lecture_dossiers = None          # essais : fonction() -> [dossiers à regarder]
lecture_contenu = None           # essais : fonction(dossier) -> [(nom, est_un_dossier)] ou None si absent
lecture_etat = None              # essais : fonction(chemin) -> {"reseau", "amovible", "lien", "fichier", "taille", "modif", "empreinte"} ou None
TAILLE_MAX_EMPREINTE = 400 * 1024 * 1024       # au-delà, pas d'empreinte : le logiciel n'est jamais « connu », le oui est redemandé
FICHIER_CONNUS = "portables_connus.json"
_verrou = threading.Lock()
_cache = (0.0, None)


def _simple(t):
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9+]+", " ", t).split())


def _en_essai():
    return bool("bac_a_sable" in sys.modules or os.environ.get("JARVIS_DONNEES_ESSAI") or os.environ.get("JARVIS_BAC_SOURCE")
                or os.environ.get("JARVIS_JOURNAL_ESSAI"))


def _dossiers_declares():
    try:
        import jarvis_config
        with open(jarvis_config.chemin("config.json"), encoding="utf-8") as f:
            d = json.load(f)
        return [str(x) for x in d.get("dossiers_portables", []) if isinstance(x, str) and re.match(r"^[A-Za-z]:[\\/]", x)][:10]
    except Exception:
        return []


def _dossiers_windows():
    import ctypes
    racines = []
    try:
        masque = ctypes.windll.kernel32.GetLogicalDrives()
        for n in range(2, 26):                           # ni A ni B ; disques fixes (3) ou amovibles (2), jamais le réseau
            lettre = chr(65 + n) + ":\\"
            if masque >> n & 1 and ctypes.windll.kernel32.GetDriveTypeW(lettre) in (2, 3):
                racines.append(lettre)
    except Exception:
        racines = ["C:\\"]
    perso = os.path.expanduser("~")
    racines += [perso, os.path.join(perso, "Documents"), os.path.join(perso, "Desktop")]
    return [os.path.join(r, n) for r in racines for n in NOMS] + _dossiers_declares()


def _contenu_windows(dossier):
    try:
        if not re.match(r"^[A-Za-z]:[\\/]", dossier):
            return None
        dossier = os.path.abspath(dossier)
        etat = _controle_chemin_windows(dossier)
        if etat["reseau"] or etat["autre_support"] or etat["lien"]:
            return None
        with os.scandir(dossier) as it:
            return [(e.name, e.is_dir(follow_symlinks=False)) for _, e in zip(range(400), it)
                    if not e.is_symlink() and not (e.stat(follow_symlinks=False).st_file_attributes & 0x400)]
    except OSError:
        return None


def _est_lien(chemin):
    """Vrai si ce fichier ou ce dossier est un lien symbolique, une jonction ou un autre point de réanalyse."""
    try:
        return bool(os.path.islink(chemin) or os.lstat(chemin).st_file_attributes & 0x400)
    except (OSError, AttributeError):
        return True                                      # illisible : traité comme un lien, donc refusé


def _controle_chemin_windows(chemin):
    """Contrôle le support avant tout accès, puis les parents avant leurs descendants."""
    import ctypes
    chemin = os.path.abspath(chemin)
    lecteur = os.path.splitdrive(chemin)[0]
    etat = {"reseau": False, "amovible": False, "lien": False, "fichier": False, "taille": 0, "modif": 0, "empreinte": None,
            "autre_support": False}
    if chemin.startswith(("\\\\", "//")) or not re.fullmatch(r"[A-Za-z]:", lecteur):
        etat["reseau"] = True
        return etat
    sorte = ctypes.windll.kernel32.GetDriveTypeW(lecteur + "\\")
    etat["reseau"] = sorte == 4
    etat["amovible"] = sorte == 2
    etat["autre_support"] = sorte not in (2, 3, 4)
    if etat["reseau"] or etat["autre_support"]:
        return etat
    morceau = lecteur + "\\"
    for partie in [p for p in chemin[len(lecteur):].split("\\") if p]:
        morceau = os.path.join(morceau, partie)
        if _est_lien(morceau):
            etat["lien"] = True
            return etat
    if os.path.normcase(os.path.realpath(chemin)) != os.path.normcase(chemin):
        etat["lien"] = True
        return etat
    return etat


def _etat_windows(chemin):
    chemin = os.path.abspath(chemin)
    etat = _controle_chemin_windows(chemin)
    if etat["reseau"] or etat["autre_support"] or etat["lien"]:
        return etat
    try:
        infos = os.stat(chemin)
    except OSError:
        return etat
    import stat
    etat["fichier"] = stat.S_ISREG(infos.st_mode)
    etat["taille"], etat["modif"] = infos.st_size, infos.st_mtime_ns
    if etat["fichier"] and infos.st_size <= TAILLE_MAX_EMPREINTE:
        h = hashlib.sha256()
        with open(chemin, "rb") as f:
            for bloc in iter(lambda: f.read(1 << 20), b""):
                h.update(bloc)
        etat["empreinte"] = h.hexdigest()
    return etat


def etat(chemin):
    lire = lecture_etat or (None if _en_essai() else _etat_windows)
    if lire is None:
        return None
    try:
        e = lire(chemin)
        return dict(e) if e else None
    except Exception:
        return None


def controle(nom, chemin):
    """(refus, état). « refus » est la phrase à dire si ce programme ne doit pas être lancé, sinon None."""
    e = etat(chemin)
    fin = " Je n'ai rien lancé."
    if str(chemin).startswith(("\\\\", "//")) or (e and e.get("reseau")):
        return f"Je n'ouvre pas {nom} : il est sur un emplacement réseau, et je ne lance un logiciel portable que depuis ce PC." + fin, e
    if not e:
        return f"Je n'ouvre pas {nom} : je n'ai pas pu vérifier ce programme." + fin, e
    if e.get("autre_support"):
        return f"Je n'ouvre pas {nom} : il n'est ni sur un disque de ce PC ni sur une clé ou un disque amovible." + fin, e
    if e.get("lien"):
        return f"Je n'ouvre pas {nom} : son emplacement passe par un lien ou une jonction, je ne peux pas savoir ce qui serait lancé." + fin, e
    if not e.get("fichier"):
        return f"Je n'ouvre pas {nom} : je ne le retrouve plus à sa place." + fin, e
    if not e.get("empreinte"):
        return "Je ne peux pas vérifier ce fichier portable. Je ne le lance pas.", e
    return None, e


def meme(a, b):
    """Le programme est-il resté le même entre deux contrôles (question, puis oui) ?"""
    return bool(a and b and all(a.get(k) == b.get(k) for k in ("taille", "modif", "empreinte", "amovible")))


def _lire_connus():
    try:
        import jarvis_config
        with open(jarvis_config.chemin(FICHIER_CONNUS), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def connu(profil, chemin, e):
    """« oui » : déjà confirmé par ce profil et inchangé ; « change » : confirmé, mais remplacé depuis ; « non » sinon."""
    garde = _lire_connus().get(str(profil or ""), {})
    garde = garde.get(os.path.normcase(chemin)) if isinstance(garde, dict) else None
    if not isinstance(garde, dict) or not e or not e.get("empreinte"):
        return "non"
    return "oui" if garde.get("empreinte") == e["empreinte"] and garde.get("taille") == e.get("taille") else "change"


def retenir(profil, chemin, e):
    """Après un oui et un lancement, sur un disque du PC seulement : ce profil a confirmé ce programme, avec cette empreinte."""
    if not e or not e.get("empreinte") or e.get("amovible"):
        return False
    try:
        import jarvis_config
        with _verrou:
            d = _lire_connus()
            lot = d.setdefault(str(profil or ""), {})
            lot[os.path.normcase(chemin)] = {"empreinte": e["empreinte"], "taille": e.get("taille")}
            fichier = jarvis_config.chemin(FICHIER_CONNUS)
            with open(fichier + ".tmp", "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=1)
            os.replace(fichier + ".tmp", fichier)
        return True
    except Exception:
        return False


def _nom_affiche(fichier):
    nom = re.sub(r"(?i)\.exe$", "", fichier)
    nom = re.sub(r"(?i)[ _-]*portable$|[ _-]*(?:x64|x86|64|32)(?:bit)?$", "", nom) or nom
    nom = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", nom.replace("_", " "))
    return " ".join(nom.split())[:50]


def _programmes(contenu):
    return [n for n, est_dossier in contenu
            if not est_dossier and n.lower().endswith(".exe") and not _EXCLUS.search(_simple(n[:-4]).replace(" ", ""))]


def liste(rafraichir=False):
    """{nom simplifié: [(nom affiché, chemin), …]} des logiciels portables trouvés, ou None si rien n'a pu être lu."""
    global _cache
    dossiers = lecture_dossiers or (None if _en_essai() else _dossiers_windows)
    contenu = lecture_contenu or (None if _en_essai() else _contenu_windows)
    if dossiers is None or contenu is None:
        return None
    injecte = lecture_dossiers is not None or lecture_contenu is not None
    with _verrou:
        quand, trouves = _cache
        if trouves is not None and not rafraichir and not injecte and time.monotonic() - quand < DUREE_CACHE:
            return trouves
        trouves, total = {}, 0

        def garder(dossier, fichier):
            nonlocal total
            if total < MAXIMUM:
                affiche = _nom_affiche(fichier)
                cle = _simple(affiche)
                chemin = os.path.join(dossier, fichier)
                if len(cle) >= 2 and all(os.path.normcase(chemin) != os.path.normcase(c) for _, c in trouves.get(cle, [])):
                    trouves.setdefault(cle, []).append((affiche, chemin))
                    total += 1

        try:
            for racine in dossiers():
                premier = contenu(racine)
                if not premier:
                    continue
                for fichier in _programmes(premier)[:40]:
                    garder(racine, fichier)
                for nom, est_dossier in premier:
                    if not est_dossier or total >= MAXIMUM:
                        continue
                    sous = os.path.join(racine, nom)
                    programmes = _programmes(contenu(sous) or [])
                    serre = lambda x: _simple(_nom_affiche(x)).replace(" ", "")
                    du_dossier = [p for p in programmes if serre(p) and serre(p) == serre(nom)]
                    for fichier in (du_dossier or programmes)[:1 if du_dossier else MAX_PAR_DOSSIER]:
                        garder(sous, fichier)
        except Exception:
            return None
        _cache = (time.monotonic(), trouves)
        return trouves


def trouver(demande):
    """Les logiciels portables qui portent ce nom : [(nom affiché, chemin)]. « portable » dans la demande est ignoré."""
    cle = " ".join(m for m in _simple(demande).split() if m not in ("portable", "portables", "version"))
    if len(cle) < 3:
        return []
    tous = liste()
    if not tous:
        return []
    if cle in tous:
        return list(tous[cle])
    return [x for nom, lot in tous.items() if nom.startswith(cle + " ") or nom.replace(" ", "") == cle.replace(" ", "") for x in lot]


def emplacement(chemin):
    """Le dossier de rangement, dit simplement (« D:\\PortableApps »)."""
    dossier = os.path.dirname(chemin)
    parent = os.path.dirname(dossier)
    return parent if os.path.basename(parent).lower() in [n.lower() for n in NOMS] else dossier


_LOGICIELS = r"(?:logiciels?|programmes?|applications?|applis?|outils?)"
_QUELS = re.compile(r"^(?:jarvis[ ,]+)?(?:dis[- ]moi )?(?:(?:quels?|quelles?) (?:sont (?:les |mes ))?" + _LOGICIELS + r" portables?"
                    r"(?: (?:tu connais|connais[- ]tu|j'ai|ai[- ]je|tu vois|vois[- ]tu|tu trouves|sont (?:la|disponibles|accessibles)|"
                    r"il y a|y a[- ]t[- ]il|tu peux ouvrir|tu as trouves?))?"
                    r"|(?:liste|cite|donne|montre)(?:[- ]moi)? (?:les |mes )" + _LOGICIELS + r" portables?"
                    r"|(?:est[- ]ce que )?(?:j'ai|tu (?:connais|vois|trouves)|il y a|y a[- ]t[- ]il) des " + _LOGICIELS + r" portables?"
                    r"|combien (?:de |d')" + _LOGICIELS + r" portables? (?:j'ai|ai[- ]je|tu (?:connais|vois)|il y a|y a[- ]t[- ]il))"
                    r"(?: (?:sur|dans) (?:ce|mon|le|l') ?(?:pc|ordi\w*))?$")
_OU = re.compile(r"^(?:jarvis[ ,]+)?(?:ou (?:sont|tu cherches|cherches[- ]tu|ranger|mettre|je (?:range|mets)|dois[- ]je (?:ranger|mettre)) "
                 r"(?:les |mes |des )?" + _LOGICIELS + r" portables?"
                 r"|(?:dans quels? dossiers?|ou) (?:tu cherches|cherches[- ]tu|tu regardes|regardes[- ]tu) (?:les |mes |des )?"
                 + _LOGICIELS + r" portables?)(?: (?:sur|dans) (?:ce|mon|le|l') ?(?:pc|ordi\w*))?$")
OU_RANGER = ("Je regarde seulement dans un dossier nommé PortableApps, Portable, Portables ou Logiciels portables, "
             "à la racine d'un disque, dans ton dossier personnel, tes Documents ou ton Bureau. "
             "Range tes logiciels portables là, un dossier par logiciel, et je les trouverai.")


def commande(t):
    """« quels logiciels portables tu connais », « où sont mes logiciels portables » : lecture seule, ou None."""
    s = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    s = " ".join("".join(c for c in s if unicodedata.category(c) != "Mn").split()).strip(" .!?,")
    s = re.sub(r"[\s,]*(?:s'il (?:te|vous) plait|stp|svp)$", "", s)
    if _OU.match(s):
        tous = liste()
        vus = sorted({emplacement(c) for lot in (tous or {}).values() for _, c in lot})
        if vus:
            return "J'en ai trouvé dans " + ", ".join(vus[:3]) + ". " + OU_RANGER
        return OU_RANGER
    if _QUELS.match(s):
        tous = liste(rafraichir=True)
        if tous is None:
            return "Je n'ai pas pu regarder les dossiers de logiciels portables. Je n'ai rien changé."
        noms = sorted({affiche for lot in tous.values() for affiche, _ in lot}, key=str.lower)
        if not noms:
            return "Je ne vois aucun logiciel portable sur ce PC. " + OU_RANGER
        if len(noms) == 1:
            return f"Je vois un logiciel portable : {noms[0]}. Dis « ouvre {noms[0]} » pour le lancer."
        debut = ", ".join(noms[:8]) + (f", et {len(noms) - 8} autres" if len(noms) > 8 else "")
        return f"Je vois {len(noms)} logiciels portables : {debut}. Dis « ouvre » suivi du nom pour en lancer un."
    return None
