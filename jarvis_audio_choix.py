"""1.85 - Choisir son micro et son haut-parleur par leur nom (valable pour tout le PC, pas par profil).

Trois choix gardés dans audio_choix.json : le micro, la sortie de la voix, la sortie des bips et alertes
(« comme la voix » par défaut). Rien n'est choisi par défaut : Jarvis suit alors Windows, comme avant.
Si l'appareil choisi n'est plus branché, Jarvis revient sur celui de Windows et le dit à voix haute (et dans les
Réglages) ; quand il est rebranché, Jarvis le reprend et le dit aussi.
Le volume du haut-parleur choisi est celui de CE haut-parleur (le curseur appartient à l'appareil)."""
import json
import os
import threading
import time

import jarvis_config

AUTO = ""                      # « suivre Windows »
MEME = "meme"                  # sortie des bips : la même que la voix
WINDOWS = "windows"            # sortie des bips : celle de Windows (même si la voix a son propre haut-parleur)
FICHIER = "audio_choix.json"
LONGUEUR_COMPARAISON = 28      # Windows (MME) coupe les noms à 31 signes : on compare le début
_verrou = threading.Lock()
_source_appareils = None       # pour les essais : renvoie la liste de sounddevice
import warnings
warnings.filterwarnings("ignore", message=r"COMError attempting to get property")      # 2.23 (n° 86) : 40 % du journal

_source_volumes = None         # pour les essais : renvoie les haut-parleurs de pycaw
PILOTES_RENVOI = ("mappeur de sons", "pilote de capture", "p\u00e9riph\u00e9rique audio principal",
                  "microsoft sound mapper", "primary ")


def _fichier():
    return jarvis_config.chemin(FICHIER)


def lire():
    try:
        with open(_fichier(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _ecrire(donnees):
    with _verrou:
        try:
            chemin = _fichier()
            tmp = chemin + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(donnees, f, ensure_ascii=False, indent=1)
            os.replace(tmp, chemin)
        except OSError:
            pass


def choix(cle):
    return str(lire().get(cle, AUTO if cle != "sons" else MEME) or "")


def regler(cle, nom):
    """cle : "micro", "voix" ou "sons"."""
    d = lire()
    d[cle] = nom
    _ecrire(d)


# ---------- la liste des appareils ----------

def _appareils():
    if _source_appareils is not None:
        return _source_appareils()
    import sounddevice as sd
    return [dict(x, index=i) for i, x in enumerate(sd.query_devices())]


def _hostapis():
    if _source_appareils is not None:
        return None
    import sounddevice as sd
    return sd.query_hostapis()


def _famille_listee(a):
    """Windows montre chaque appareil dans plusieurs ? familles ? (MME, DirectSound, WASAPI, WDM-KS) sous des noms un
    peu diff?rents : on ne liste que DirectSound (noms complets) ; s'il n'y en a pas, tout (essais, autres syst?mes)."""
    hotes = _hostapis()
    if not hotes:
        return True
    try:
        noms = [h.get("name") for h in hotes]
        if "Windows DirectSound" not in noms:
            return True
        return hotes[a.get("hostapi", 0)].get("name") == "Windows DirectSound"
    except Exception:
        return True


def _propre(nom):
    return " ".join(str(nom).split())


def _liste(entree):
    """Les noms (complets si possible) des appareils d'entrée ou de sortie, sans doublons, sans les « pilotes
    principaux » qui ne sont que des renvois vers l'appareil par défaut."""
    cle = "max_input_channels" if entree else "max_output_channels"
    noms = []
    for a in _appareils():
        if a.get(cle, 0) <= 0 or not _famille_listee(a):
            continue
        n = _propre(a.get("name", ""))
        bas = n.lower()
        if not n or bas.startswith(PILOTES_RENVOI):
            continue
        noms.append(n)
    # un m?me appareil appara?t dans plusieurs ? familles ? Windows (noms coup?s ou complets) : un seul, le plus complet
    uniques = []
    for n in noms:
        for i, u in enumerate(uniques):
            if _meme_appareil(u, n):
                if len(n) > len(u):
                    uniques[i] = n
                break
        else:
            uniques.append(n)
    return uniques


def lister_micros():
    return _liste(True)


def lister_haut_parleurs():
    return _liste(False)


def _meme_appareil(a, b):
    a, b = _propre(a).lower(), _propre(b).lower()
    n = min(LONGUEUR_COMPARAISON, len(a), len(b))
    return n > 0 and a[:n] == b[:n]


def index_de(nom, entree):
    """Numéro sounddevice de l'appareil de ce nom, ou None (Windows décide) s'il est vide ou introuvable."""
    if not nom:
        return None
    cle = "max_input_channels" if entree else "max_output_channels"
    trouves = [a for a in _appareils() if a.get(cle, 0) > 0 and _meme_appareil(a.get("name", ""), nom)]
    if not trouves:
        return None
    hotes = _hostapis()
    if hotes:                                     # on préfère la famille d'appareils par défaut (la plus sûre)
        defaut = [h for h in hotes if h.get("name") == "MME"]
        if defaut:
            idx = defaut[0]
            favoris = [a for a in trouves if hotes[a.get("hostapi", 0)].get("name") == "MME"]
            if favoris:
                return favoris[0]["index"]
    return trouves[0]["index"]


def index_micro():
    return index_de(choix("micro"), True)


def index_voix():
    return index_de(choix("voix"), False)


def index_sons():
    c = choix("sons")
    if c in ("", MEME):
        return index_voix()
    if c == WINDOWS:
        return None
    return index_de(c, False)


def disponible(cle):
    """Vrai si rien n'est choisi (Windows) ou si l'appareil choisi est branché."""
    nom = choix(cle)
    if cle == "sons" and nom in ("", MEME, WINDOWS):
        return True
    if not nom:
        return True
    return index_de(nom, cle == "micro") is not None


def texte_etat(cle):
    nom = choix(cle)
    if cle == "sons" and nom in ("", MEME):
        return "comme la voix"
    if not nom or nom == WINDOWS:
        return "celui de Windows"
    return nom if disponible(cle) else f"{nom} (non branché : Jarvis utilise celui de Windows)"


# ---------- l'appareil choisi disparaît ou revient : Jarvis le dit ----------

_vu = {}          # cle -> (nom choisi, branché ?) au dernier regard
_QUOI = {"micro": "ton micro", "voix": "ton haut-parleur", "sons": "la sortie des sonneries et alertes"}


def annonce_changement(entrees, sorties):
    """entrees, sorties : les noms des appareils que Windows voit maintenant. Renvoie la phrase à dire quand un appareil
    choisi vient de disparaître ou de revenir, sinon None. Le premier regard et un nouveau choix ne font rien dire."""
    phrases, noms_dits = [], set()
    for cle, liste in (("micro", entrees), ("voix", sorties), ("sons", sorties)):
        nom = choix(cle)
        if not nom or nom in (MEME, WINDOWS):
            _vu.pop(cle, None)
            continue
        present = any(_meme_appareil(n, nom) for n in liste or ())
        avant = _vu.get(cle)
        _vu[cle] = (nom, present)
        if avant is None or avant[0] != nom or avant[1] == present:
            continue
        if (nom.lower(), present) in noms_dits:             # même haut-parleur pour la voix et les sonneries : une fois
            continue
        noms_dits.add((nom.lower(), present))
        quoi = _QUOI[cle]
        if present:
            phrases.append(f"{quoi[0].upper() + quoi[1:]} « {nom} » est de nouveau branché : je le reprends.")
        else:
            phrases.append(f"{quoi[0].upper() + quoi[1:]} « {nom} » n'est plus branché : j'utilise celui de Windows "
                           "en attendant qu'il revienne.")
    return " ".join(phrases) or None


# ---------- essais ----------

def tester_sortie(cle="voix", jouer=None):
    """Un petit « ding » sur la sortie choisie. Renvoie la phrase à montrer."""
    try:
        import numpy as np
        import sounddevice as sd
        freq = 22050
        t = np.arange(int(freq * 0.45)) / freq
        son = (0.25 * np.sin(2 * np.pi * 880 * t) * np.exp(-4 * t)).astype(np.float32)
        idx = index_sons() if cle == "sons" else index_voix()
        if jouer:
            jouer(son, freq, device=idx)
        else:
            _jouer(son, freq, idx)
        return "Tu as dû entendre un petit son."
    except Exception as erreur:
        return f"Je n'ai pas pu jouer le son ({type(erreur).__name__})."


_source_crete = None           # pour les essais : fonction(cle) -> fonction() qui rend la crête du son (0 à 1)


def _nom_sortie(cle):
    """Le haut-parleur où part ce son : le nom choisi, ou '' pour celui de Windows."""
    if cle == "sons":
        c = choix("sons")
        if c in ("", MEME):
            return choix("voix")
        return "" if c == WINDOWS else c
    return choix("voix")


def _crete_sortie(cle):
    """Une fonction qui lit, dans Windows, la crête du son qui sort en ce moment du haut-parleur de `cle`."""
    if _source_crete is not None:
        return _source_crete(cle)
    import comtypes
    from pycaw.pycaw import AudioUtilities, IAudioMeterInformation
    comtypes.CoInitialize()
    nom, appareil = _nom_sortie(cle), None
    if nom:
        for p in _haut_parleurs_pycaw():
            if _meme_appareil(getattr(p, "FriendlyName", "") or "", nom):
                appareil = p
                break
    if appareil is None:
        appareil = AudioUtilities.GetSpeakers()
    compteur = appareil._dev.Activate(IAudioMeterInformation._iid_, comtypes.CLSCTX_ALL, None)
    return compteur.QueryInterface(IAudioMeterInformation).GetPeakValue


def tester_sortie_niveau(cle="voix", jouer=None, duree=0.6):
    """Le petit son de test, et le niveau (0 à 100) du son qui est vraiment sorti du haut-parleur ; None si Windows ne
    peut pas le dire. Renvoie (phrase, niveau)."""
    try:
        lire_crete = _crete_sortie(cle)
    except Exception:
        lire_crete = None
    phrase = tester_sortie(cle, jouer)
    if lire_crete is None or not phrase.startswith("Tu as dû"):
        return phrase, None
    maxi, fin = 0.0, time.time() + duree
    try:
        while time.time() < fin:
            maxi = max(maxi, float(lire_crete()))
            time.sleep(0.03)
    except Exception:
        return phrase, None
    return phrase, int(round(min(1.0, max(0.0, maxi)) * 100))


def _jouer(son, freq, idx):
    import sounddevice as sd
    try:
        sd.play(son, freq, device=idx)
    except Exception:
        if idx is None:
            raise
        sd.play(son, freq)                        # l'appareil choisi refuse : on retombe sur Windows


def niveau_micro(duree=1.0, lecteur=None):
    """Mesure le niveau du micro choisi pendant `duree` secondes : un nombre de 0 à 100, ou None si le micro ne répond pas."""
    try:
        import numpy as np
        if lecteur is not None:
            blocs = lecteur(duree)
        else:
            import sounddevice as sd
            freq = 16000
            try:
                bloc = sd.rec(int(freq * duree), samplerate=freq, channels=1, dtype="int16", device=index_micro(), blocking=True)
            except Exception:
                bloc = sd.rec(int(freq * duree), samplerate=freq, channels=1, dtype="int16", blocking=True)
            blocs = bloc
        a = np.asarray(blocs, dtype="float64").reshape(-1)
        if a.size == 0:
            return None
        crete = float(np.sqrt(np.mean(a * a))) / 32768.0
        return max(0, min(100, int(round(min(1.0, crete * 12) * 100))))
    except Exception:
        return None


# ---------- le volume de CE haut-parleur ----------

def _haut_parleurs_pycaw():
    if _source_volumes is not None:
        return _source_volumes()
    from pycaw.pycaw import AudioUtilities
    sortie = []
    for p in AudioUtilities.GetAllDevices():
        try:
            if getattr(p, "state", None) is not None and "ACTIVE" not in str(p.state).upper():
                continue
            sortie.append(p)
        except Exception:
            continue
    return sortie


def volume_choisi():
    """Le point de volume du haut-parleur choisi pour la voix, ou celui de Windows si rien n'est choisi / s'il n'est
    plus là. Jamais d'erreur : en cas de doute, c'est celui de Windows."""
    nom = choix("voix")
    if nom:
        try:
            for p in _haut_parleurs_pycaw():
                if _meme_appareil(getattr(p, "FriendlyName", "") or "", nom):
                    return p.EndpointVolume
        except Exception:
            pass
    from pycaw.pycaw import AudioUtilities
    return AudioUtilities.GetSpeakers().EndpointVolume


def volume_actuel():
    try:
        return int(round(volume_choisi().GetMasterVolumeLevelScalar() * 100))
    except Exception:
        return None


def regler_volume(pourcent):
    pourcent = max(0, min(100, int(pourcent)))
    try:
        volume_choisi().SetMasterVolumeLevelScalar(pourcent / 100, None)
        return pourcent
    except Exception:
        return None
