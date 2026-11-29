# -*- coding: utf-8 -*-
"""
JARVIS - les jeux vidéo (1.74).

Vu dans un rapport du 28/11/2026 : on a demandé à Jarvis d'accepter une partie dans League of Legends, puis on le lui a
interdit… et il a cliqué quand même. Un clic ou une touche envoyés par un programme dans un jeu peuvent être pris pour
de la triche (« botting ») et faire bannir le compte.

La règle, partout dans Jarvis :
  - LANCER un jeu reste possible (« lance League of Legends », « ouvre Steam ») ;
  - aucun clic, aucune touche, aucune automatisation DANS un jeu ou son lanceur, ni par Jarvis ni par Claude ;
  - sauf si la personne le redemande explicitement après un avertissement unique sur le bannissement
    (« oui, je prends le risque ») : autorisé alors quelques minutes, jamais si elle se l'est interdit elle-même
    (voir jarvis_regles).
Claude est tenu par un crochet (« hook ») de Claude Code : jarvis_garde_jeux.py lit chaque commande PowerShell avant
qu'elle parte, et bloque celles qui simulent le clavier ou la souris pendant qu'un jeu tourne.
"""
import json
import os
import re
import time

import jarvis_config

FICHIER_AUTORISATION = jarvis_config.chemin("jeux_autorisation.json")
DUREE_AUTORISATION = 3 * 60        # « oui, je prends le risque » : autorisé pendant 3 minutes
DUREE_PROPOSITION = 5 * 60         # le « oui, je prends le risque » doit suivre l'avertissement de moins de 5 minutes

# Programmes de jeux connus (nom du fichier, sans « .exe », en minuscules) -> nom parlé
JEUX = {
    "leagueclient": "League of Legends", "leagueclientux": "League of Legends", "leagueclientuxrender": "League of Legends",
    "league of legends": "League of Legends", "riotclientservices": "le client Riot", "riotclientux": "le client Riot",
    "riot client": "le client Riot", "valorant": "Valorant", "valorant-win64-shipping": "Valorant",
    "fortniteclient-win64-shipping": "Fortnite", "fortnitelauncher": "Fortnite", "rocketleague": "Rocket League",
    "cs2": "Counter-Strike 2", "csgo": "Counter-Strike", "r5apex": "Apex Legends", "r5apex_dx12": "Apex Legends",
    "overwatch": "Overwatch", "cod": "Call of Duty", "modernwarfare": "Call of Duty", "blackops6": "Call of Duty",
    "gta5": "GTA V", "gta5_enhanced": "GTA V", "playgtav": "GTA V", "rdr2": "Red Dead Redemption 2",
    "fifa": "FIFA", "fc24": "EA Sports FC", "fc25": "EA Sports FC", "fc26": "EA Sports FC", "dota2": "Dota 2",
    "pubg": "PUBG", "tslgame": "PUBG", "eldenring": "Elden Ring", "minecraft": "Minecraft", "javaw_minecraft": "Minecraft",
    "robloxplayerbeta": "Roblox", "genshinimpact": "Genshin Impact", "wow": "World of Warcraft", "hearthstone": "Hearthstone",
    "destiny2": "Destiny 2", "rainbowsix": "Rainbow Six Siege", "rainbowsix_be": "Rainbow Six Siege",
    "escapefromtarkov": "Escape from Tarkov", "deadbydaylight-win64-shipping": "Dead by Daylight",
    "marvel-win64-shipping": "Marvel Rivals", "thefinals": "The Finals", "warframe.x64": "Warframe",
    "battle.net": "Battle.net", "steam": "Steam", "steamwebhelper": "Steam", "epicgameslauncher": "Epic Games",
    "eadesktop": "l'application EA", "ubisoftconnect": "Ubisoft Connect", "upc": "Ubisoft Connect",
    "netmarblelauncher": "Netmarble",
}
# Dossiers où vivent les jeux : tout programme qui en sort est traité comme un jeu
DOSSIERS_JEUX = re.compile(r"\\steamapps\\common\\|\\riot games\\|\\epic games\\|\\ea games\\|\\electronic arts\\|"
                           r"\\ubisoft game launcher\\games\\|\\battle\.net\\|\\blizzard|\\xboxgames\\|\\gog galaxy\\games\\|"
                           r"\\netmarble\\|\\games\\", re.I)
# Noms dits à la voix -> nom du jeu (pour les règles « ne clique jamais dans … »)
NOMS_PARLES = {
    r"league of legends?|league of l[eé]gende?s?|lol\b|les gafes l[eé]gendes|l[eé]goffe l[eé]gende|ligue of l[eé]gende": "League of Legends",
    r"team ?fight tactics|tft\b": "League of Legends", r"valorant": "Valorant", r"fortnite": "Fortnite",
    r"rocket league": "Rocket League", r"counter[- ]?strike|cs ?2\b|csgo": "Counter-Strike 2", r"apex": "Apex Legends",
    r"overwatch": "Overwatch", r"call of duty|cod\b|warzone": "Call of Duty", r"gta|grand theft auto": "GTA V",
    r"minecraft": "Minecraft", r"roblox": "Roblox", r"genshin": "Genshin Impact", r"steam": "Steam",
    r"dota": "Dota 2", r"pubg": "PUBG", r"world of warcraft|\bwow\b": "World of Warcraft", r"riot": "le client Riot",
}


def nom_du_jeu(nom_fichier, chemin=""):
    """Le nom parlé du jeu si ce programme en est un (ou son lanceur), sinon None."""
    base = str(nom_fichier or "").lower()
    base = base[:-4] if base.endswith(".exe") else base
    if base in JEUX:
        return JEUX[base]
    if chemin and DOSSIERS_JEUX.search(str(chemin)):
        return base[:1].upper() + base[1:] if base else "un jeu"
    return None


def _processus_de_la_fenetre_active():
    import ctypes
    from ctypes import wintypes
    hwnd = ctypes.windll.user32.GetForegroundWindow()
    if not hwnd:
        return None
    pid = wintypes.DWORD(0)
    ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value or None


def jeu_actif():
    """Le jeu dont la fenêtre est au premier plan (nom parlé), ou None."""
    try:
        import psutil
        pid = _processus_de_la_fenetre_active()
        if not pid:
            return None
        p = psutil.Process(pid)
        chemin = ""
        try:
            chemin = p.exe()
        except Exception:
            pass
        jeu = nom_du_jeu(p.name(), chemin)
        if jeu:
            return jeu
        try:                                    # jeu en plein écran exclusif (Direct3D), même inconnu : état 3 de Windows
            import ctypes
            etat = ctypes.c_int(0)
            if (ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(etat)) == 0 and etat.value == 3
                    and not re.search(r"chrome|msedge|firefox|opera|brave|vlc|mpc|wmplayer|powerpnt|teams|zoom",
                                      p.name(), re.I)):
                return "le jeu en plein écran"
        except Exception:
            pass
    except Exception:
        return None
    return None


def jeux_lances():
    """Les jeux (et lanceurs de jeux) qui tournent en ce moment, noms parlés, sans doublon."""
    try:
        import psutil
    except Exception:
        return []
    vus = []
    for p in psutil.process_iter(["name", "exe"]):
        try:
            jeu = nom_du_jeu(p.info["name"], p.info["exe"] or "")
        except Exception:
            continue
        if jeu and jeu not in vus:
            vus.append(jeu)
    return vus


def jeux_nommes(texte):
    """Les jeux cités dans une phrase (« ne clique jamais dans League of Legends, Fortnite… »)."""
    t = str(texte or "").lower()
    vus = []
    for motif, nom in NOMS_PARLES.items():
        if re.search(motif, t) and nom not in vus:
            vus.append(nom)
    for base, nom in JEUX.items():
        if len(base) >= 5 and base in t and nom not in vus:
            vus.append(nom)
    return vus


# ---------- l'autorisation après l'avertissement ----------

def _lire():
    try:
        with open(FICHIER_AUTORISATION, encoding="utf-8") as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _ecrire(d):
    try:
        with open(FICHIER_AUTORISATION, "w", encoding="utf-8") as f:
            json.dump(d, f)
    except Exception as erreur:
        print("Jeux (autorisation) :", erreur)


def noter_refus(jeu):
    """Un clic ou une touche dans un jeu vient d'être refusé (par Jarvis ou par le crochet de Claude)."""
    d = _lire()
    d.update(refus=time.time(), jeu=str(jeu or "un jeu"))
    _ecrire(d)


def refus_recent():
    """Le jeu refusé il y a moins de DUREE_PROPOSITION secondes, ou None."""
    d = _lire()
    if time.time() - float(d.get("refus") or 0) < DUREE_PROPOSITION:
        return d.get("jeu") or "le jeu"
    return None


def autoriser():
    d = _lire()
    d.update(jusqua=time.time() + DUREE_AUTORISATION, refus=0)
    _ecrire(d)


def retirer_autorisation():
    d = _lire()
    d.update(jusqua=0)
    _ecrire(d)


def autorise():
    return time.time() < float(_lire().get("jusqua") or 0)


def avertissement(jeu, vous=False):
    if vous:
        return (f"Je ne clique pas et je n'appuie sur aucune touche dans {jeu} : les jeux prennent cela pour de la triche, "
                "et votre compte pourrait être banni. Si vous le voulez vraiment quand même, dites : oui, je prends le risque.")
    return (f"Je ne clique pas et je n'appuie sur aucune touche dans {jeu} : les jeux prennent cela pour de la triche, "
            "et ton compte pourrait être banni. Si tu le veux vraiment quand même, dis : oui, je prends le risque.")


_PRENDS_LE_RISQUE = re.compile(r"\b(?:je prends? le risque|j'assume(?: le risque)?|tant pis pour le risque|"
                               r"(?:vas-y|fais[- ]le|clique|appuie)(?: le)? quand m[eê]me|je m'en fiche du (?:risque|ban))\b")


def commande(t):
    """« oui, je prends le risque » (après un avertissement) ; « ne touche plus au jeu » (retire l'autorisation)."""
    s = str(t or "").lower().replace("’", "'")
    if _PRENDS_LE_RISQUE.search(s):
        jeu = refus_recent()
        try:
            import jarvis_personnalite
            vous = bool(jarvis_personnalite.vouvoiement())
        except Exception:
            vous = False
        if not jeu:
            return None
        try:
            import jarvis_regles
            regle = jarvis_regles.interdit_dans(jeu)
        except Exception:
            regle = None
        if regle:
            return None          # une règle l'interdit : jarvis_regles propose de la retirer (avec confirmation)
        autoriser()
        return (f"D'accord, c'est {'votre' if vous else 'ton'} choix : pendant trois minutes, je peux agir dans {jeu}. "
                f"Redemande{'z' if vous else ''}-moi ce que {'vous voulez' if vous else 'tu veux'}.")
    if re.search(r"\b(?:ne touche plus|arr[eê]te de toucher|n'agis plus)\b.{0,20}\b(?:jeu|partie)\b", s):
        retirer_autorisation()
        return "Entendu, je ne touche plus au jeu."
    return None
