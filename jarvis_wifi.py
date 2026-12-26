# -*- coding: utf-8 -*-
"""JARVIS - « à quel Wi-Fi est connecté le PC ? » (1.82, vu dans les rapports du PC 7912fb).

Jarvis lit le nom du réseau Wi-Fi (netsh wlan show interfaces), ou dit que le PC est relié par câble.
Lecture seule : rien n'est changé.
"""
import re
import socket
import subprocess
import time

lecteur = None         # essais : remplace la lecture de netsh (renvoie le texte affiché)

_WIFI = r"(?:wi-?fi|r[ée]seau)"
_QUESTION = re.compile(
    r"\b(?:à|a|sur) quel (?:wi-?fi|r[ée]seau|box)\b|"
    rf"\bquel {_WIFI}\b.{{0,30}}\b(?:connect|branch|reli|utilis)"
    rf"|\b(?:connect[ée]e?s?|branch[ée]e?s?|reli[ée]e?s?|es|est|êtes|sommes|sont)\b.{{0,25}}\b(?:au )?m[êe]me {_WIFI}\b"
    r"|\b(?:nom|réseau|reseau) (?:du|de mon|de ton|de la) (?:wi-?fi|box)\b.{0,20}\b(?:connect|actuel|utilis)"
    rf"|\bsur quel {_WIFI}\b|\bc'est quoi (?:mon|le|ton) wi-?fi\b|\bquel est (?:mon|le|ton) wi-?fi\b")
_AILLEURS = re.compile(r"\b(?:mot de passe|code|clé|cle|mdp|change|changer|connecte-toi|connecte toi|déconnecte"
                       r"|vitesse|débit|debit)\b")       # autres demandes Wi-Fi : gérées ailleurs
_SSID = re.compile(r"^\s*SSID\s*:\s*(.+?)\s*$", re.M)    # « SSID » seul, pas « BSSID »
_DECONNECTE = re.compile(r"(?:État|Etat|Status|State)\s*:\s*(?:déconnecté|deconnecte|disconnected)", re.I)


def _decoder(octets):
    for enc in ("utf-8", "cp850", "cp1252"):
        try:
            return octets.decode(enc)
        except UnicodeDecodeError:
            pass
    return octets.decode("utf-8", "replace")


def lire():
    if lecteur:
        return lecteur()
    r = subprocess.run(["netsh", "wlan", "show", "interfaces"], capture_output=True, timeout=8,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return _decoder(r.stdout)


def reseau():
    """(ssid ou None, connecté en Wi-Fi ?)"""
    texte = lire() or ""
    m = _SSID.search(texte)
    ssid = m.group(1) if m and m.group(1) else None
    return ssid, bool(ssid) and not _DECONNECTE.search(texte)


mesureur = None        # essais : remplace les essais de connexion (renvoie la liste des durées en ms, None = raté)
_STABILITE = re.compile(r"\b(?:ping|latence|pertes? de paquets?|stabilit[ée]|stable|instable|micro[- ]?coupures?|"
                        r"d[ée]connexions?|d[ée]croche\w*|temps de r[ée]ponse)\b")
_SUJET_RESEAU = re.compile(r"\b(?:wi[- ]?fi|connexion|internet|r[ée]seau|ping|latence|paquets?|box|livebox|bbox|freebox)\b")
_DEMANDE_MESURE = re.compile(r"\b(?:analyse[rsz]?|teste[rsz]?|mesure[rsz]?|v[ée]rifie[rsz]?|diagnosti\w*|contr[ôo]le[rsz]?|"
                             r"surveille[rsz]?|regarde[rsz]?|quel(?:le)?|combien|est[- ]ce|donne|dis|fais|montre|"
                             r"c'est quoi|mon ping|ma latence|ai[- ]je|j'ai)\b")
_CONSEIL = re.compile(r"\bcomment\b")


def essais_connexion(nombre=12):
    """Durées en millisecondes pour joindre Internet, l'une après l'autre (None : essai raté). Lecture seule."""
    if mesureur:
        return mesureur()
    hotes = (("1.1.1.1", 443), ("8.8.8.8", 443), ("9.9.9.9", 443))
    durees = []
    for i in range(nombre):
        try:
            debut = time.perf_counter()
            socket.create_connection(hotes[i % 3], timeout=1.5).close()
            durees.append((time.perf_counter() - debut) * 1000)
        except OSError:
            durees.append(None)
        if i == 2 and not any(durees):
            break                                  # rien ne passe : inutile d'attendre douze fois
        time.sleep(0.1)
    return durees


def stabilite(t):
    """2.19 (pistes du Centre) : « vérifie la stabilité de ma connexion », « ping, pertes de paquets » : une vraie mesure."""
    if not (_STABILITE.search(t) and _SUJET_RESEAU.search(t) and _DEMANDE_MESURE.search(t)) or _CONSEIL.search(t):
        return None
    try:
        durees = list(essais_connexion() or [])
    except Exception as erreur:
        print("Stabilité :", type(erreur).__name__)
        durees = []
    bonnes = [d for d in durees if d is not None]
    if not bonnes:
        return "Internet ne répond pas depuis ce PC : aucun de mes essais n'est passé. Je n'ai rien changé."
    rates = len(durees) - len(bonnes)
    moyenne, court, long_ = sum(bonnes) / len(bonnes), min(bonnes), max(bonnes)
    phrase = (f"J'ai joint Internet {len(durees)} fois de suite depuis ce PC : temps de réponse moyen de {moyenne:.0f} "
              f"millisecondes, de {court:.0f} à {long_:.0f}. ")
    if rates:
        phrase += (f"{rates} essai{'s' if rates > 1 else ''} sur {len(durees)} "
                   f"{'ont' if rates > 1 else 'a'} échoué : la connexion décroche par moments. ")
    elif long_ > 3 * moyenne + 30 or long_ - court > 80:
        phrase += "Aucun essai raté, mais le temps de réponse varie beaucoup : la connexion est irrégulière. "
    else:
        phrase += "Aucun essai raté : la connexion est stable. "
    try:
        sortie = lire() or ""
    except (OSError, subprocess.SubprocessError):
        sortie = ""
    signal = re.search(r"^\s*Signal\s*:\s*(\d{1,3})\s*%", sortie, re.I | re.M)
    if signal and int(signal[1]) <= 100 and not _DECONNECTE.search(sortie):
        phrase += f"Signal Wi-Fi : {signal[1]} %. "
        if int(signal[1]) < 50:
            phrase += "Il est faible : rapprocher le PC de la box ou le relier par un câble aiderait. "
    return phrase + "C'est une mesure de quelques secondes, pas un suivi pendant une partie. Je n'ai rien changé."


def diagnostic(t):
    if re.match(r"\W*(?:jarvis\W+)?(?:prends? (?:une )?note|ajoute une note|notes?|retiens|souviens-toi|rappelle-moi)\b", t):
        return None                                    # 2.23 (n° 112) : une note, pas une mesure
    if not (re.search(r"\b(?:wi[- ]?fi|livebox|r[ée]seau)\b", t)
            and re.search(r"\b(?:analyse|teste|diagnostic|diagnostique|v[ée]rifie|rame|lent[e]?|lag|partie|fivem|joue|jeu)\b", t)
            and not _AILLEURS.search(t)):
        return None
    limite = "Je ne pilote pas la Livebox. " if "livebox" in t else ""
    try:
        sortie = lire() or ""
    except (OSError, subprocess.SubprocessError):
        sortie = ""
    if _DECONNECTE.search(sortie):
        return limite + "Windows signale une connexion Wi-Fi déconnectée."
    signal = re.search(r"^\s*Signal\s*:\s*(\d{1,3})\s*%", sortie, re.I | re.M)
    if not signal or int(signal[1]) > 100:
        return limite + "Windows ne me donne pas la force du signal Wi-Fi. Je peux tester le débit Internet."
    return (limite + f"Windows indique un signal Wi-Fi de {signal[1]} %. "
            "Cela ne mesure ni le débit ni les ralentissements pendant une partie. Je peux tester le débit Internet.")


def commande(t):
    """t : la demande. Renvoie la phrase à dire, ou None si ce n'est pas pour ce module."""
    t = t.replace("’", "'").lower()
    resultat = stabilite(t) or diagnostic(t)
    if resultat:
        return resultat
    if not _QUESTION.search(t) or _AILLEURS.search(t):
        return None
    try:
        ssid, connecte = reseau()
    except Exception as erreur:
        print("Wi-Fi :", erreur)
        return "Je n'arrive pas à lire le Wi-Fi de ce PC pour le moment."
    if ssid and connecte:
        phrase = f"Ce PC est connecté au Wi-Fi « {ssid} »."
        if re.search(rf"\bm[êe]me {_WIFI}\b", t):
            phrase += " Pour qu'un appareil me trouve, il doit être sur ce même réseau."
        return phrase
    return ("Ce PC n'est pas connecté en Wi-Fi : il est sans doute relié à la box par un câble. Les appareils de la maison "
            "branchés sur la même box sont sur le même réseau.")
