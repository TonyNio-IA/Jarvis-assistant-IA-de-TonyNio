# -*- coding: utf-8 -*-
"""JARVIS - « à quel Wi-Fi est connecté le PC ? » (1.82, vu dans les rapports du PC 7912fb).

Jarvis lit le nom du réseau Wi-Fi (netsh wlan show interfaces), ou dit que le PC est relié par câble.
Lecture seule : rien n'est changé.
"""
import re
import subprocess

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


def commande(t):
    """t : la demande. Renvoie la phrase à dire, ou None si ce n'est pas pour ce module."""
    t = t.replace("’", "'").lower()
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
