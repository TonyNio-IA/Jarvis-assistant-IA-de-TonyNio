# -*- coding: utf-8 -*-
"""JARVIS - le coffre : ranger ou retirer un secret (mot de passe d'application, lien privé d'agenda) dans le
Gestionnaire d'identification de Windows. Rien n'est écrit dans un fichier, rien ne part sur Internet.
La lecture se fait par jarvis_mails.identifiants(cible).
"""
import ctypes
import ctypes.wintypes as wt

TAILLE_MAX = 1200          # caractères : Windows refuse un secret de plus de 2 560 octets
PREFIXE = "Jarvis-"
_INTROUVABLE = 1168        # ERROR_NOT_FOUND


class _CREDENTIAL(ctypes.Structure):
    _fields_ = [("Flags", wt.DWORD), ("Type", wt.DWORD), ("TargetName", wt.LPWSTR), ("Comment", wt.LPWSTR),
                ("LastWritten", wt.FILETIME), ("CredentialBlobSize", wt.DWORD),
                ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)), ("Persist", wt.DWORD),
                ("AttributeCount", wt.DWORD), ("Attributes", ctypes.c_void_p), ("TargetAlias", wt.LPWSTR),
                ("UserName", wt.LPWSTR)]


_P_CRED = ctypes.POINTER(_CREDENTIAL)
_api = None


def _advapi():
    """advapi32 préparé une seule fois (avant : rechargé et redéclaré à chaque appel)."""
    global _api
    if _api is None:
        a = ctypes.WinDLL("advapi32", use_last_error=True)
        a.CredWriteW.argtypes, a.CredWriteW.restype = [_P_CRED, wt.DWORD], wt.BOOL
        a.CredDeleteW.argtypes, a.CredDeleteW.restype = [wt.LPCWSTR, wt.DWORD, wt.DWORD], wt.BOOL
        a.CredEnumerateW.argtypes = [wt.LPCWSTR, wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.POINTER(ctypes.POINTER(_P_CRED))]
        a.CredEnumerateW.restype = wt.BOOL
        a.CredFree.argtypes = [ctypes.c_void_p]
        a.CredReadW.argtypes, a.CredReadW.restype = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.POINTER(_P_CRED)], wt.BOOL
        _api = a
    return _api


def _protege(action, defaut):
    try:
        return action()
    except Exception as erreur:
        print("Coffre :", type(erreur).__name__, erreur)
        return defaut


def ranger(cible, utilisateur, secret):
    """Range (ou remplace) le secret sous le nom « cible ». Renvoie True si Windows l'a accepté."""
    if not cible or not secret or len(secret) > TAILLE_MAX:
        return False

    def faire():
        octets = secret.encode("utf-16-le")           # comme la commande cmdkey de Windows
        tampon = (ctypes.c_ubyte * len(octets)).from_buffer_copy(octets)
        c = _CREDENTIAL(Type=1, TargetName=cible, UserName=utilisateur or "", CredentialBlobSize=len(octets),
                        CredentialBlob=ctypes.cast(tampon, ctypes.POINTER(ctypes.c_ubyte)), Persist=2)
        return bool(_advapi().CredWriteW(ctypes.byref(c), 0))
    return _protege(faire, False)


def lire(cible):
    """Le secret rangé sous « cible » par ranger(), ou "" (absent, illisible, coffre indisponible)."""
    def faire():
        a = _advapi()
        pointeur = _P_CRED()
        if not a.CredReadW(cible, 1, 0, ctypes.byref(pointeur)):      # 1 = identifiant générique
            return ""
        try:
            c = pointeur.contents
            return ctypes.string_at(c.CredentialBlob, c.CredentialBlobSize).decode("utf-16-le")
        finally:
            a.CredFree(pointeur)
    return _protege(faire, "") if cible else ""


def noms(prefixe=PREFIXE):
    """Les noms rangés dans le coffre de Windows qui commencent par ce préfixe."""
    def faire():
        a = _advapi()
        nombre, liste = wt.DWORD(0), ctypes.POINTER(_P_CRED)()
        if not a.CredEnumerateW(prefixe + "*", 0, ctypes.byref(nombre), ctypes.byref(liste)):
            return []
        try:
            return [n for n in (liste[i].contents.TargetName or "" for i in range(nombre.value)) if n.startswith(prefixe)]
        finally:
            a.CredFree(liste)
    return _protege(faire, [])


def retirer(cible):
    """Retire le secret rangé sous « cible ». Renvoie True s'il n'y est plus (retiré, ou déjà absent)."""
    def faire():
        return bool(_advapi().CredDeleteW(cible, 1, 0)) or ctypes.get_last_error() == _INTROUVABLE
    return _protege(faire, False)


def tout_retirer(prefixe=PREFIXE):
    """Retire du coffre tout ce que Jarvis y a rangé (désinstallation sans garder les fichiers).
    Renvoie le nombre de retraits. Garde-fou : jamais un préfixe qui toucherait autre chose que Jarvis."""
    if len(prefixe) < len(PREFIXE):
        return 0
    return sum(1 for nom in noms(prefixe) if retirer(nom))
