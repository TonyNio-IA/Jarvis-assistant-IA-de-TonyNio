# -*- coding: utf-8 -*-
"""
JARVIS - « à quel Wi-Fi est connecté le PC ? » (1.82).

Vu dans les rapports (PC 7912fb, 30/11/2026) : « tu es connecté au même wifi ? » partait chez une IA, qui ne peut pas
le savoir. Jarvis lit le nom du réseau Wi-Fi du PC (netsh wlan show interfaces), ou dit qu'il est relié par câble.
Lecture seule : rien n'est changé.
"""
import re
import subprocess

lecteur = None         # essais : remplace la lecture de netsh (renvoie le texte affiché)
_QUESTION = re.compile(
    r"\b(?:à|a|sur) quel (?:wi-?fi|r[ée]seau|box)\b|\bquel (?:wi-?fi|r[ée]seau)\b.{0,30}\b(?:connect|branch|reli|utilis)"
    r"|\b(?:connect[ée]e?s?|branch[ée]e?s?|reli[ée]e?s?|es|est|êtes|sommes|sont)\b.{0,25}\b(?:au )?m[êe]me (?:wi-?fi|r[ée]seau)\b"
    r"|\b(?:nom|réseau|reseau) (?:du|de mon|de ton|de la) (?:wi-?fi|box)\b.{0,20}\b(?:connect|actuel|utilis)"
    r"|\bsur quel (?:wi-?fi|r[ée]seau)\b|\bc'est quoi (?:mon|le|ton) wi-?fi\b|\bquel est (?:mon|le|ton) wi-?fi\b")


def lire():
    if lecteur:
        return lecteur()
    r = subprocess.run(["netsh", "wlan", "show", "interfaces"], capture_output=True, timeout=8,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for enc in ("utf-8", "cp850", "cp1252"):
        try:
            return r.stdout.decode(enc)
        except UnicodeDecodeError:
            continue
    return r.stdout.decode("utf-8", "replace")


def reseau():
    """(ssid ou None, connecté en Wi-Fi ?)"""
    texte = lire() or ""
    ssid = None
    for ligne in texte.splitlines():
        m = re.match(r"^\s*SSID\s*:\s*(.+?)\s*$", ligne)          # « SSID » seul, pas « BSSID »
        if m and m.group(1):
            ssid = m.group(1)
            break
    connecte = bool(ssid) and not re.search(r"(?:État|Etat|Status|State)\s*:\s*(?:déconnecté|deconnecte|disconnected)", texte, re.I)
    return ssid, connecte


def commande(t):
    """t : la demande en minuscules. Renvoie la phrase à dire, ou None si ce n'est pas pour ce module."""
    t = t.replace("’", "'").lower()
    if not _QUESTION.search(t):
        return None
    if re.search(r"\b(?:mot de passe|code|clé|cle|mdp|change|changer|connecte-toi|connecte toi|déconnecte|vitesse|débit|debit)\b", t):
        return None                                   # autres demandes Wi-Fi : gérées ailleurs
    try:
        ssid, connecte = reseau()
    except Exception as erreur:
        print("Wi-Fi :", erreur)
        return "Je n'arrive pas à lire le Wi-Fi de ce PC pour le moment."
    meme = re.search(r"\bm[êe]me (?:wi-?fi|r[ée]seau)\b", t)
    if ssid and connecte:
        phrase = f"Ce PC est connecté au Wi-Fi « {ssid} »."
        if meme:
            phrase += " Pour qu'un appareil me trouve, il doit être sur ce même réseau."
        return phrase
    return ("Ce PC n'est pas connecté en Wi-Fi : il est sans doute relié à la box par un câble. Les appareils de la maison "
            "branchés sur la même box sont sur le même réseau.")
