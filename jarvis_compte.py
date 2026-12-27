# -*- coding: utf-8 -*-
"""JARVIS 2.24 - à quel compte Windows appartiennent les données (PC partagé).

Avant, tout était rangé à côté des programmes : un deuxième compte Windows qui lançait le même Jarvis tombait sur les réglages,
la mémoire et les profils du premier. Maintenant :
  - le compte à qui sont les données déjà là les garde, au même endroit : rien n'est déplacé ni copié ;
  - tout autre compte a son propre dossier, dans SON espace Windows (%LOCALAPPDATA%\\Jarvis-Donnees), neuf ;
  - dans le doute, le dossier est neuf : les données d'un autre ne sont jamais ni lues, ni copiées, ni effacées.

À qui sont les données ? Dans l'ordre : le repère proprietaire.json (un numéro, jamais un nom), sinon le propriétaire que Windows
note pour chaque fichier, avec l'aide de la clé que l'installateur laisse dans le registre du compte.

Deux numéros, à sens unique, sans aucun nom : celui du PC (jarvis_rapports, inchangé) et celui du compte sur ce PC.
C'est une séparation, pas un coffre : les droits Windows du dossier de Jarvis ne sont pas changés ici.
Ce module n'importe aucun autre module de Jarvis en se chargeant : le gardien l'appelle avant tout le reste."""
import hashlib
import json
import os
import re
import secrets
import stat
import sys

PROGRAMME = os.path.dirname(os.path.abspath(__file__))
REPERE, FICHE = "proprietaire.json", "compte.json"
SEL_COMPTE, SEL_PC = "jarvis-compte-windows-v1", "jarvis-compteur-v1"          # (SEL_PC : le même que jarvis_rapports.SEL_NUMERO)
CLE_REGISTRE = r"Software\Jarvis-TonyNio"
_NEUTRES = ("S-1-5-32-544", "S-1-5-18")          # Administrateurs, Système : ne disent pas qui est la personne

# Ce qui appartient au PROGRAMME et reste commun. Tout le reste est à la personne : un nom inconnu n'est jamais partagé.
COMMUNS = {"python-env", "installateur", "docs", "android", "annonces", "outils", "essais", "createur",
           "vosk-model-small-fr-0.22", "vosk-model-spk-0.4", "whisper", "parakeet", "parakeet_suivi.json",
           "version_precedente", "version_recuperee", "mise_a_jour_prete", "mise_a_jour_sauvegarde", "mise_a_jour_en_cours.json",
           "mise_a_jour.json", "mise_a_jour_echecs.json", "mise_a_jour_directe.json", "mise_a_jour_reprise.json", "signature_refusee.json",
           "retour_version.json", "retour_en_cours.json", "retour_en_cours.json.sauv", "retour_ancien", "retour_nouveau", "derniere_version_gardien.json",
           "recuperation_en_attente.json", "recuperation_essais.json", "installation.log", "config.exemple.json",
           "requirements.txt", "requirements-ps5.txt", "jarvis.lnk", REPERE}
# Fichiers de la personne toujours à la racine : leur propriétaire Windows dit à qui sont les données.
TEMOINS = ("config.json", "rapports.json", "profils.json", "memoire.json", "accueil.json", "preferences.json", "personnalite.json",
           "reglages_voix.json", "rappels.json", "notes.txt", "liste.json", "permissions.json", "assistants.json",
           "historique_actions.db", "apparence.json", "ville.txt", "corrections.json", "apprentissage.json", "cle_api.txt",
           "telegram.json", "memoire_foyer.json", "calendrier.json", "jarvis.log")


# ---------------------------------------------------------------- Windows : qui suis-je, à qui est ce fichier
def _texte_sid(ptr):
    import ctypes
    from ctypes import wintypes
    adv, k = ctypes.WinDLL("advapi32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    adv.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.LPWSTR)]
    k.LocalFree.argtypes = [ctypes.c_void_p]
    s = wintypes.LPWSTR()
    if not adv.ConvertSidToStringSidW(ptr, ctypes.byref(s)):
        return None
    try:
        return s.value
    finally:
        k.LocalFree(ctypes.cast(s, ctypes.c_void_p))


def _jeton(classe):
    """Une information sur le compte qui fait tourner ce programme (octets), ou None."""
    import ctypes
    from ctypes import wintypes
    adv, k = ctypes.WinDLL("advapi32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetCurrentProcess.restype = wintypes.HANDLE
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    adv.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    adv.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    h = wintypes.HANDLE()
    if not adv.OpenProcessToken(k.GetCurrentProcess(), 0x0008, ctypes.byref(h)):
        return None
    try:
        n = wintypes.DWORD()
        adv.GetTokenInformation(h, classe, None, 0, ctypes.byref(n))
        tampon = ctypes.create_string_buffer(max(n.value, 1))
        return tampon if adv.GetTokenInformation(h, classe, tampon, n, ctypes.byref(n)) else None
    finally:
        k.CloseHandle(h)


def sid_courant():
    """L'identifiant Windows du compte (jamais envoyé, jamais écrit), ou None."""
    try:
        import ctypes
        t = _jeton(1)                                          # TokenUser
        return _texte_sid(ctypes.cast(t, ctypes.POINTER(ctypes.c_void_p))[0]) if t else None
    except Exception:
        return None


def administrateur():
    """Le compte fait-il partie des administrateurs du PC (même sans élévation) ?"""
    try:
        import ctypes
        t = _jeton(18)                                         # TokenElevationType : 1 ordinaire, 2 élevé, 3 administrateur non élevé
        genre = int.from_bytes(t.raw[:4], "little") if t else 1
        return genre in (2, 3) or bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def sid_proprietaire(fichier):
    """Le propriétaire que Windows note pour ce fichier, ou None (disque sans propriétaires, fichier illisible)."""
    try:
        import ctypes
        from ctypes import wintypes
        adv, k = ctypes.WinDLL("advapi32"), ctypes.WinDLL("kernel32")
        adv.GetNamedSecurityInfoW.argtypes = [wintypes.LPCWSTR, ctypes.c_int, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p),
                                              ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
        k.LocalFree.argtypes = [ctypes.c_void_p]
        sid, descripteur = ctypes.c_void_p(), ctypes.c_void_p()
        if adv.GetNamedSecurityInfoW(fichier, 1, 1, ctypes.byref(sid), None, None, None, ctypes.byref(descripteur)) != 0:
            return None
        try:
            return _texte_sid(sid) if sid.value else None
        finally:
            k.LocalFree(descripteur)
    except Exception:
        return None


def _guid():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                            winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0)) as cle:
            guid = str(winreg.QueryValueEx(cle, "MachineGuid")[0]).strip().lower()
        return guid if len(guid) >= 8 else None
    except Exception:
        return None


def installe_par_ce_compte(programme):
    """L'installateur a-t-il noté CE dossier dans le registre de CE compte ?"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CLE_REGISTRE) as cle:
            note = str(winreg.QueryValueEx(cle, "Dossier")[0])
        return os.path.normcase(os.path.abspath(note)) == os.path.normcase(os.path.abspath(programme))
    except Exception:
        return False


# ---------------------------------------------------------------- les numéros
def numero_pc():
    guid = _guid()
    return hashlib.sha256(f"{SEL_PC}:{guid}".encode()).hexdigest()[:32] if guid else None


def numero_compte():
    """Le numéro du compte sur ce PC : à sens unique, différent pour chaque compte, sans rapport visible avec celui du PC.
    None si Windows ne donne pas de quoi le calculer."""
    guid, sid = _guid(), sid_courant()
    return hashlib.sha256(f"{SEL_COMPTE}:{guid}:{sid}".encode()).hexdigest()[:32] if guid and sid else None


# ---------------------------------------------------------------- à qui sont les données
def existe(chemin_, dossier=False):
    """Le fichier (ou dossier) est-il là ? Présent mais REFUSÉ par Windows compte comme présent : un refus n'est jamais une
    absence (os.path.isfile répond « non » quand l'accès est refusé). 2.24, PC partagé."""
    try:
        mode = os.stat(chemin_).st_mode
    except (FileNotFoundError, NotADirectoryError, ValueError):
        return False
    except OSError:
        return True
    return stat.S_ISDIR(mode) if dossier else stat.S_ISREG(mode)


def _refuse(chemin_, dossier=False, essais=3):
    """Windows refuse-t-il à CE compte la lecture de ce fichier (ou la liste de ce dossier) ? Rien n'est lu au-delà de
    l'ouverture. Un fichier seulement verrouillé un instant (antivirus) n'est pas « refusé » : Python donne la même erreur
    dans les deux cas, d'où plusieurs essais espacés ; un code Windows explicite de verrou (32, 33) n'est jamais un refus."""
    import time
    for n in range(essais):
        try:
            if dossier:
                os.listdir(chemin_)
            else:
                with open(chemin_, "rb"):
                    pass
            return False
        except PermissionError as erreur:
            if getattr(erreur, "winerror", None) in (32, 33):  # ERROR_SHARING_VIOLATION, ERROR_LOCK_VIOLATION
                return False
        except OSError:
            return False
        if n + 1 < essais:
            time.sleep(0.1)
    return True


def _lire(fichier):
    """Le contenu ; {} si le fichier n'existe pas ; None s'il est illisible."""
    try:
        with open(fichier, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        return None


def _poser_repere(programme, compte):
    """Vrai si ce compte est (devenu) le propriétaire noté. Un seul gagne, même si deux comptes démarrent ensemble."""
    fichier = os.path.join(programme, REPERE)
    try:
        with open(fichier, "x", encoding="utf-8") as f:
            json.dump({"compte": compte, "pc": numero_pc()}, f)
        return True
    except FileExistsError:
        return (_lire(fichier) or {}).get("compte") == compte
    except OSError:
        return None                                            # dossier en lecture seule : pas de repère


def proprietaire(programme=PROGRAMME):
    """Les données rangées à côté des programmes sont-elles à ce compte ? Dans le doute : non."""
    compte = numero_compte()
    fichier = os.path.join(programme, REPERE)
    note = _lire(fichier)
    if compte and note and re.fullmatch(r"[0-9a-f]{32}", str(note.get("compte"))) and note.get("pc") == numero_pc():
        return note["compte"] == compte
    # 2.24 : un fichier ou le dossier « profils » que Windows refuse à ce compte est PRÉSENT (os.path.isfile disait « absent »,
    # et un compte standard pouvait alors se croire sur une installation neuve, ou sur un disque sans propriétaires).
    presents = [f for f in (os.path.join(programme, n) for n in TEMOINS) if existe(f)]
    profils = os.path.join(programme, "profils")
    installe = installe_par_ce_compte(programme)

    def refuses(fichiers):
        """Combien de ces données Windows refuse à ce compte : elles ne sont pas à lui (seulement si le reste dit « oui »)."""
        return sum(1 for f in fichiers if _refuse(f)) + (1 if existe(profils, dossier=True) and _refuse(profils, dossier=True) else 0)

    if not presents and not existe(profils, dossier=True):
        if not compte:
            return installe
        if note:                                               # repère d'un autre PC, et aucune donnée : il est refait
            _oublier(fichier)
        return bool(_poser_repere(programme, compte))
    moi = sid_courant()
    if not moi:
        return installe and not refuses(presents)
    sids = [sid_proprietaire(f) for f in presents]
    miens = sids.count(moi)
    autres = sum(1 for s in sids if s and s != moi and s not in _NEUTRES)
    if autres:                                                 # deux comptes ont écrit ici : celui qui a installé ET écrit le plus
        a_moi = installe and miens > autres
    elif miens:
        a_moi = True
    else:                                                      # seulement « Administrateurs », ou un disque sans propriétaires
        a_moi = installe and (administrateur() or not any(sids))
    if a_moi:                                                  # 2.24 : propriétaire illisible parce que REFUSÉ n'est pas « sans propriétaire »
        n = refuses([f for f, s in zip(presents, sids) if s != moi])
        if n:
            a_moi = installe and miens > autres + n
    if a_moi and compte:
        if note is None or note:
            _oublier(fichier)                                  # abîmé, ou venu d'un autre PC
        if _poser_repere(programme, compte) is False:
            return False
    return a_moi


def _oublier(fichier):
    try:
        os.remove(fichier)
    except OSError:
        pass


def _dossier_du_compte():
    return os.path.join(os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local"), "Jarvis-Donnees")


def _preparer(dossier, programme):
    """Un dossier neuf, comme après une première installation : aucun prénom, aucun consentement, aucune donnée."""
    os.makedirs(dossier, exist_ok=True)
    fiche = os.path.join(dossier, FICHE)
    if os.path.exists(fiche):
        return
    neuf = _lire(os.path.join(programme, "config.exemple.json")) or {}
    neuf["prenom"] = ""
    for nom, contenu in (("config.json", neuf), ("accueil.json", {"nouveau": True}),
                         (FICHE, {"compte": numero_compte() or secrets.token_hex(16)})):      # la fiche en dernier : tout est prêt
        if not os.path.exists(os.path.join(dossier, nom)):
            with open(os.path.join(dossier, nom + ".tmp"), "w", encoding="utf-8") as f:
                json.dump(contenu, f, ensure_ascii=False, indent=1)
            os.replace(os.path.join(dossier, nom + ".tmp"), os.path.join(dossier, nom))


_choix = {}


def dossier_a_part(programme=PROGRAMME):
    """None : les données sont à côté des programmes, comme avant. Sinon : le dossier de ce compte."""
    if os.environ.get("JARVIS_DONNEES_ESSAI"):
        return None                                            # essais : la redirection existante décide
    if programme not in _choix:
        a_part = _dossier_du_compte()
        if proprietaire(programme):
            a_part = None
        else:
            _preparer(a_part, programme)                       # impossible : l'erreur arrête Jarvis, jamais les données d'un autre
        _choix[programme] = a_part
    return _choix[programme]


def commun(nom):
    """Ce nom, à la racine de Jarvis, appartient-il au programme ?"""
    n = str(nom).replace("\\", "/").split("/")[0].lower()
    return n in COMMUNS or n.endswith((".py", ".md")) or n in ("", ".")


def chemin(*morceaux, base=PROGRAMME):
    """Le vrai chemin d'un fichier de Jarvis. « base » : le dossier des programmes (un essai peut le remplacer)."""
    a_part = dossier_a_part() if morceaux and base == PROGRAMME and not commun(morceaux[0]) else None
    return os.path.join(a_part or base, *morceaux)


def donnees(base=PROGRAMME):
    """Le dossier des données de ce compte."""
    return (dossier_a_part() if base == PROGRAMME else None) or base


def identifiant():
    """Le numéro sous lequel ce compte envoie ses rapports : le compte d'origine garde celui du PC (rien ne change pour lui, ni ses
    accords, ni sa discussion avec le créateur) ; un autre compte a le sien. None : à tirer au hasard."""
    a_part = dossier_a_part()
    if not a_part:
        return numero_pc()
    return (_lire(os.path.join(a_part, FICHE)) or {}).get("compte") or numero_compte()


def pour_envoi():
    """Ce qui permet de ranger un envoi : le PC et le compte, deux numéros sans nom."""
    return {c: v for c, v in (("id_pc", numero_pc()), ("id_compte", numero_compte())) if v}


# ---------------------------------------------------------------- un seul Jarvis par compte (et non par PC)
_gardes = []


def _jarvis_dans_une_autre_session():
    """Un programme Python tourne-t-il dans la session Windows d'une AUTRE personne ? (la liste des processus, sans aucun droit)"""
    try:
        import ctypes
        from ctypes import wintypes

        class Info(ctypes.Structure):
            _fields_ = [("session", wintypes.DWORD), ("pid", wintypes.DWORD), ("nom", wintypes.LPWSTR), ("sid", ctypes.c_void_p)]
        w, k = ctypes.WinDLL("wtsapi32"), ctypes.WinDLL("kernel32")
        w.WTSEnumerateProcessesW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD,
                                             ctypes.POINTER(ctypes.POINTER(Info)), ctypes.POINTER(wintypes.DWORD)]
        w.WTSFreeMemory.argtypes = [ctypes.c_void_p]
        mienne = wintypes.DWORD()
        if not k.ProcessIdToSessionId(os.getpid(), ctypes.byref(mienne)):
            return False
        liste, n = ctypes.POINTER(Info)(), wintypes.DWORD()
        if not w.WTSEnumerateProcessesW(None, 0, 1, ctypes.byref(liste), ctypes.byref(n)):
            return False
        try:
            return any(liste[i].session not in (0, mienne.value) and str(liste[i].nom or "").lower() in ("python.exe", "pythonw.exe")
                       for i in range(n.value))
        finally:
            w.WTSFreeMemory(liste)
    except Exception:
        return False


def verrou(port, nom):
    """Vrai si ce Jarvis peut tourner. Un verrou de la session Windows remplace le port quand un AUTRE compte l'occupe déjà
    (changement rapide d'utilisateur). Sur un PC où une seule personne est connectée, rien ne change : le port décide."""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", port))
        libre = True
        _gardes.append(s)
    except OSError:
        s.close()
        libre = False
    try:
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateMutexW.restype = wintypes.HANDLE
        k.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
        h = k.CreateMutexW(None, False, f"Local\\Jarvis-{nom}-{port}")
        seul = bool(h) and ctypes.get_last_error() != 183      # ERROR_ALREADY_EXISTS
        _gardes.append(h)
    except Exception:
        seul = False
    return libre or (seul and _jarvis_dans_une_autre_session())


if __name__ == "__main__":
    print(donnees() if "--donnees" in sys.argv else "")
