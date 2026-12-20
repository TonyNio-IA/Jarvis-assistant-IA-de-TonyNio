# -*- coding: utf-8 -*-
"""JARVIS 2.17 (objectif 8) - les périphériques branchés, en LECTURE SEULE.

  « quels périphériques sont branchés », « qu'est-ce qui est branché en USB »
  « est-ce que ma manette est branchée », « est-ce que ma souris est connectée », « quelles clés USB sont branchées »
Jarvis lit la liste des périphériques présents que Windows tient lui-même (une seule lecture, gardée 20 secondes) et
dit ce qu'il y voit, par sorte. Il ne change rien, n'installe rien, n'éjecte rien, et ne dit jamais « branché » sans
l'avoir lu : si la lecture échoue, il le dit.
Gardent leurs propres réponses, plus précises : le Bluetooth, la webcam, l'imprimante, les écrans, le micro et la
sortie du son (jarvis_audio_choix, jarvis_sortie_audio).
Essais : « lecture_peripheriques » est remplacée par une liste fictive ; sans elle, rien n'est lu en essai."""
import os
import re
import subprocess
import sys
import threading
import time
import unicodedata

SANS_FENETRE = 0x08000000
DUREE_CACHE = 20
ILLISIBLE = "Je n'ai pas pu lire la liste des périphériques de Windows. Je n'ai rien changé."

lecture_peripheriques = None     # essais : fonction() -> [(classe Windows, nom affiché, identifiant d'instance)]
_verrou = threading.Lock()
_cache = (0.0, None)

# Une seule requête, sans rien modifier : les périphériques présents des classes utiles.
_SCRIPT = ("$ErrorActionPreference='Stop';[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
           "Get-PnpDevice -PresentOnly -Class Keyboard,Mouse,HIDClass,XnaComposite,XboxComposite,DiskDrive,WPD,USB,AudioEndpoint "
           "| ForEach-Object { $_.Class + [char]9 + $_.FriendlyName + [char]9 + $_.InstanceId }")

# sorte -> (singulier, pluriel, féminin)
_SORTES = {
    "clavier": ("clavier", "claviers", False), "souris": ("souris", "souris", True),
    "manette": ("manette", "manettes", True), "cle": ("clé ou disque USB", "clés ou disques USB", True),
    "telephone": ("téléphone ou appareil photo", "téléphones ou appareils photo", False),
    "casque": ("casque", "casques", False), "usb": ("autre appareil USB", "autres appareils USB", False),
}
_ORDRE = ("clavier", "souris", "manette", "casque", "cle", "telephone", "usb")
_MANETTE = re.compile(r"game ?controller|gamepad|manette|joystick|xbox|dualsense|dualshock|wireless controller|joy-?con|volant")
_CASQUE = re.compile(r"casque|headset|headphone|ecouteur|earphone|earbud|oreillette")
_BANAL = re.compile(r"\bhub\b|concentrateur|composite|controleur hote|host controller|root|racine|generic|generique|"
                    r"peripherique d'entree|input device|hid[- ]compliant|conforme|^peripherique (?:clavier|souris)|\bpih\b|\bhid\b|"
                    r"standard|ps/2|fournisseur|vendor|systeme|system|"
                    r"\bpci\b|xhci|ehci|billboard|lecteur de carte|card reader")

_SORTE_DITE = (
    (r"manettes?|joysticks?|gamepads?|volants?", "manette"),
    (r"souris", "souris"), (r"claviers?", "clavier"),
    (r"cles? usb|clefs? usb|disques? (?:dur )?(?:externes?|usb)|disques? durs? externes?|cles?|clefs?", "cle"),
    (r"casques?|ecouteurs?", "casque"),
)
_BRANCHE = r"(?:branche\w*|connecte\w*|detecte\w*|reconnu\w*|relie\w*|presente?s?|la|vue?s?)"
_DEBUT = r"^(?:dis[- ]moi |sais[- ]tu |tu sais |est[- ]ce que tu sais )?"
_LISTE = re.compile(_DEBUT + r"(?:(?:quels?|quelles?) (?:sont les )?(?:peripheriques|appareils|materiels?|accessoires)(?: usb)?"
                    r"(?: (?:sont|est|j'ai|ai[- ]je|tu vois|vois[- ]tu))?(?: (?:de |d')?" + _BRANCHE + r")?"
                    r"|(?:qu'est[- ]ce qui|qu'est[- ]ce qu'il y a|quoi|qu'y a[- ]t[- ]il) (?:est |de |d')?" + _BRANCHE
                    + r"|(?:liste|donne|montre|cite|enumere)(?:[- ]moi)? (?:les |mes )(?:peripheriques|appareils)(?: usb)?(?: " + _BRANCHE + r")?)"
                    r"(?P<usb> (?:en|par|sur (?:le |un )?(?:port )?|sur les ports ) ?usb)?"
                    r"(?: (?:a|au|sur|dans) (?:ce|mon|le|l') ?(?:pc|ordi\w*))?(?: en ce moment| actuellement| maintenant)?$")
_SORTES_MOTIF = "|".join(m for m, _ in _SORTE_DITE)
_UNE = re.compile(_DEBUT + r"(?:est[- ]ce (?:que |qu')|y a[- ]t[- ]il |il y a |as[- ]tu |tu as |vois[- ]tu |tu vois )?"
                  r"(?:(?:quels?|quelles?|combien de|combien d') ?)?(?:mon |ma |mes |ton |le |la |les |un |une |des |l')?"
                  r"(?P<sorte>" + _SORTES_MOTIF + r")(?: (?:est|sont|est[- ]elle|est[- ]il|sont[- ]elles|sont[- ]ils|j'ai|ai[- ]je))?"
                  r"(?: bien| encore| deja)? ?(?:de |d')?" + _BRANCHE
                  + r"(?: (?:a|au|sur|dans) (?:ce|mon|le|l') ?(?:pc|ordi\w*))?(?: en ce moment| actuellement| maintenant)?$")


def _simple(t):
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"^\W*jarvis\W+", "", t)
    t = re.sub(r"[\s,]*(?:s'il (?:te|vous) plait|stp|svp)\W*$", "", t)
    return " ".join(t.split()).strip(" .!?,")


def _en_essai():
    return bool("bac_a_sable" in sys.modules or os.environ.get("JARVIS_DONNEES_ESSAI") or os.environ.get("JARVIS_BAC_SOURCE")
                or os.environ.get("JARVIS_JOURNAL_ESSAI"))


def _lecture_windows():
    r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _SCRIPT], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=12, creationflags=SANS_FENETRE)
    if r.returncode != 0:
        raise OSError("lecture des périphériques refusée")
    return [tuple((ligne.split("\t") + ["", ""])[:3]) for ligne in r.stdout.splitlines() if ligne.strip()]


def _propre(classe, nom):
    """Le nom tel qu'on le dit : « Casque (Casque Fictif) » → « Casque Fictif », sans « USB Device » à la fin."""
    nom = " ".join(str(nom or "").split())
    m = re.fullmatch(r"[^()]{1,40}\((.{2,60})\)", nom) if str(classe).lower() == "audioendpoint" else None
    nom = m.group(1).strip() if m else nom
    return re.sub(r"(?i)\s+(?:usb|scsi|ata)? ?(?:disk )?device$", "", nom)[:60]


def _lus():
    """[(classe, nom, instance)] ou None si la liste n'a pas pu être lue. Jamais lue en essai sans liste fictive."""
    global _cache
    lire = lecture_peripheriques or (None if _en_essai() else _lecture_windows)
    if lire is None:
        return None
    with _verrou:
        quand, liste = _cache
        if liste is not None and lecture_peripheriques is None and time.monotonic() - quand < DUREE_CACHE:
            return liste
        try:
            liste = [(str(c or ""), _propre(c, n), str(i or "")) for c, n, i in lire()]
        except Exception:
            return None
        _cache = (time.monotonic(), liste)
        return liste


def _sorte(classe, nom, instance):
    c, n, i = classe.lower(), _simple(nom), instance.upper()
    if c in ("xnacomposite", "xboxcomposite") or (c in ("hidclass", "usb") and _MANETTE.search(n)):
        return "manette"
    if c == "audioendpoint":
        return "casque" if _CASQUE.search(n) else None
    if c == "diskdrive":
        return "cle" if i.startswith("USBSTOR") else None
    if c == "wpd":
        return "telephone"
    if not n or _BANAL.search(n):
        # un clavier ou une souris porte souvent un nom banal (« Périphérique clavier PIH ») : il compte quand même
        return {"keyboard": "clavier", "mouse": "souris"}.get(c)
    if c == "keyboard":
        return "clavier"
    if c == "mouse":
        return "souris"
    if c == "usb" and i.startswith("USB\\"):
        return "usb"
    return None


def inventaire():
    """{sorte: [noms]} d'après Windows, ou None si la lecture a échoué. Les noms banals ne sont pas répétés."""
    lus = _lus()
    if lus is None:
        return None
    par_sorte = {}
    for classe, nom, instance in lus:
        sorte = _sorte(classe, nom, instance)
        if sorte:
            noms = par_sorte.setdefault(sorte, [])
            noms.append("" if _BANAL.search(_simple(nom)) else nom)
    return par_sorte


def _dire(sorte, noms):
    singulier, pluriel, feminin = _SORTES[sorte]
    vus = []
    for n in noms:
        if n and n not in vus:
            vus.append(n)
    if vus:
        texte = f"{len(vus)} " + (singulier if len(vus) == 1 else pluriel)
        return texte + " (" + ", ".join(vus[:2]) + (", et d'autres" if len(vus) > 2 else "") + ")"
    if sorte in ("clavier", "souris"):
        # Windows montre plusieurs entrées sans nom pour un seul clavier ou une seule souris : pas de compte inventé
        return ("au moins une " if feminin else "au moins un ") + singulier
    return f"{len(noms)} " + (singulier if len(noms) == 1 else pluriel)


def commande(t, enfant=False):
    """Réponse sur les périphériques branchés, ou None. Lecture seule."""
    s = _simple(t)
    if re.search(r"\b(?:bluetooth|webcam|camera|imprimantes?|ecrans?|moniteurs?|micros?|microphones?|enceintes?|"
                 r"haut[- ]parleurs?|wifi|reseau|box|tele\w*|manette de (?:la )?(?:ps|play|xbox|switch)\w*)\b", s):
        return None
    m = _UNE.match(s)
    if m:
        sorte = next(cle for motif, cle in _SORTE_DITE if re.fullmatch(motif, m.group("sorte")))
        tout = inventaire()
        if tout is None:
            return ILLISIBLE
        singulier, pluriel, feminin = _SORTES[sorte]
        if not tout.get(sorte):
            aucun = "aucune" if feminin else "aucun"
            return (f"Non, d'après Windows, je ne vois {aucun} {singulier} branch{'ée' if feminin else 'é'} à ce PC. "
                    "S'il vient d'être branché, redemande-le-moi dans quelques secondes.")
        return f"Oui, d'après Windows : {_dire(sorte, tout[sorte])}."
    m = _LISTE.match(s)
    if m:
        tout = inventaire()
        if tout is None:
            return ILLISIBLE
        usb = bool(re.search(r"\busb\b", s))
        ordre = [x for x in _ORDRE if x not in ("clavier", "souris", "casque")] if usb else _ORDRE
        parties = [_dire(x, tout[x]) for x in ordre if tout.get(x)]
        if not parties:
            return ("D'après Windows, je ne vois rien de branché en USB en ce moment." if usb
                    else "D'après Windows, je ne vois aucun périphérique branché en ce moment.")
        suite = (" Pour le Bluetooth, la webcam, l'imprimante ou les écrans, demande-le-moi à part."
                 if not usb else "")
        return ("D'après Windows, en USB : " if usb else "D'après Windows, je vois : ") + ", ".join(parties) + "." + suite
    return None
