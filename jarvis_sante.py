# -*- coding: utf-8 -*-
"""
Jarvis - santé.

  - diagnostic() : vérifie le micro, le haut-parleur, Vosk, Whisper, Claude, la connexion, la reconnaissance
    des voix, le disque et les fichiers de Jarvis. Sert à l'onglet « Santé » des réglages et à la commande
    « Jarvis, fais un diagnostic ».
  - noter_cause() / phrase_reprise() : quand Jarvis plante ou perd le micro, le gardien le relance ;
    au redémarrage, Jarvis dit ce qui s'est passé.
"""
import json
import os
import re
import shutil
import socket
import sys
import threading
import time

import jarvis_config
import jarvis_donnees

DOSSIER = os.path.dirname(os.path.abspath(__file__))
FICHIER_REPRISE = jarvis_config.chemin("reprise.json")
REPRISE_MAX = 600            # secondes : une cause plus ancienne n'est plus annoncée

OK, ATTENTION, ERREUR, INCONNU = "ok", "attention", "erreur", "inconnu"


# ---------- Reprise après un problème ----------

def noter_cause(erreur):
    """Appelé juste avant que Jarvis ne s'arrête sur une erreur : le gardien va le relancer."""
    texte = str(erreur or "")
    cause = "micro" if re.search(r"micro|input|device|périphérique|audio", texte, re.I) else "plantage"
    try:
        jarvis_donnees.ecrire_json_ou_erreur(FICHIER_REPRISE, {"quand": time.time(), "cause": cause, "detail": texte[:200]}, indent=None)
    except OSError:
        pass


def phrase_reprise():
    """Au démarrage : la phrase qui dit pourquoi Jarvis vient de se relancer, ou None."""
    try:
        with open(FICHIER_REPRISE, encoding="utf-8") as f:
            infos = json.load(f)
        os.remove(FICHIER_REPRISE)
    except (OSError, ValueError):
        return None
    if not isinstance(infos, dict) or time.time() - float(infos.get("quand", 0)) > REPRISE_MAX:
        return None
    if infos.get("cause") == "micro":
        return "Le micro ne répondait plus, je me suis relancé. Je vérifie le micro."
    if infos.get("cause") == "mise_a_jour":       # relancé depuis le PC après des améliorations (tests/redemarrer_jarvis.py)
        return "Je me suis relancé avec les dernières améliorations. Je t'écoute."
    if infos.get("cause") == "retour":            # la nouvelle version ne démarrait pas : le gardien a remis l'ancienne
        versions = str(infos.get("detail") or "").split(" -> ")
        if len(versions) == 2:
            return (f"La version {versions[0]} ne démarrait pas sur ce PC : je suis revenu à la version {versions[1]}. "
                    "Tout marche comme avant, et j'attends la version suivante.")
        return "La nouvelle version ne démarrait pas sur ce PC : je suis revenu à la version d'avant."
    if infos.get("cause") == "blocage":           # affichage figé pendant 5 minutes : le gardien a relancé Jarvis
        return "J'étais figé, je me suis relancé. Je vérifie l'écoute."
    if infos.get("cause") == "exterieur":         # arrêté depuis le Gestionnaire des tâches (ou un autre programme)
        return "On m'a arrêté depuis l'extérieur, je me suis relancé. Tout est reparti."
    return "J'ai rencontré un souci et je me suis relancé tout seul. Tout est reparti."


# ---------- Diagnostic ----------

def _jarvis():
    return sys.modules.get("jarvis_claude")      # présent seulement dans le processus de Jarvis


def _micro():
    try:
        import sounddevice as sd
        info = sd.query_devices(kind="input")
        sd.check_input_settings(samplerate=16000, channels=1, dtype="int16")
        return OK, info["name"]
    except Exception as erreur:
        return ERREUR, f"aucun micro utilisable ({erreur})"


def _haut_parleur():
    try:
        import sounddevice as sd
        return OK, sd.query_devices(kind="output")["name"]
    except Exception as erreur:
        return ERREUR, f"aucune sortie son ({erreur})"


def _vosk():
    j = _jarvis()
    chemin = getattr(j, "MODEL_PATH", None) or os.path.join(DOSSIER, "vosk-model-small-fr-0.22")
    return (OK, "modèle français présent") if os.path.isdir(chemin) else (ERREUR, "modèle français introuvable")


def _whisper():
    j = _jarvis()
    if j is None:
        return INCONNU, "visible seulement depuis Jarvis"
    if getattr(j, "whisper", None) is not None:
        return OK, "prêt"
    return ATTENTION, "pas encore chargé (Jarvis utilise Vosk en attendant)"


def _claude():
    j = _jarvis()
    if j is None:
        return INCONNU, "visible seulement depuis Jarvis"
    proc = getattr(getattr(j, "claude", None), "proc", None)
    if proc is not None and proc.poll() is None:
        return OK, "prêt en continu"
    try:
        import jarvis_claude_reglages
        if not jarvis_claude_reglages.installe():      # 2.23 (n° 77, 149) : il ne se lancera pas, il n'est pas là
            return OK, "pas installé : ce n'est pas obligatoire, tout le reste marche sans lui"
    except Exception as erreur:
        print("Santé (Claude) :", type(erreur).__name__)
    return ATTENTION, "pas démarré : il se lancera à la prochaine question"


def _connexion():
    for hote in ("github.com", "speech.platform.bing.com"):
        try:
            socket.create_connection((hote, 443), timeout=3).close()
        except OSError:
            return ERREUR, f"pas d'accès à {hote} : la voix et Claude ne marcheront pas"
    return OK, "Internet et la voix en ligne joignables"


def _voix():
    try:
        import jarvis_locuteur
        if jarvis_locuteur.disponible():
            return OK, "reconnaissance des voix prête"
        if _jarvis() is None:
            return INCONNU, "visible seulement depuis Jarvis"
        if os.path.isdir(os.path.join(DOSSIER, "vosk-model-spk-0.4")):
            return ATTENTION, "modèle présent, en cours de chargement"
        return ATTENTION, "modèle des voix absent : Jarvis ne sait pas qui parle"
    except Exception as erreur:
        return ATTENTION, str(erreur)


def _disque():
    try:
        libre = shutil.disk_usage(DOSSIER).free / 2 ** 30
        if libre < 1:
            return ERREUR, f"plus que {libre:.1f} Go libres"
        return (ATTENTION if libre < 5 else OK), f"{libre:.0f} Go libres"
    except OSError as erreur:
        return INCONNU, str(erreur)


def _fichiers():
    abimes = []
    for nom in ("profils.json", "preferences.json", "memoire.json", "calendrier.json", "messages.json",
                "corrections.json", "enfant.json"):
        chemin = jarvis_config.chemin(nom)
        if os.path.exists(chemin):
            try:
                with open(chemin, encoding="utf-8-sig") as f:
                    json.load(f)
            except (OSError, ValueError):
                abimes.append(nom)
    if abimes:
        return ERREUR, "fichier abîmé : " + ", ".join(abimes)
    return OK, "profils, mémoire et réglages lisibles"


def _tablette():
    """La tablette Android : facultative. Si elle est activée, son petit serveur doit répondre sur ce PC."""
    try:
        import jarvis_tablette
        if not jarvis_tablette.actif():
            return OK, "non activée (facultatif)"
        if _jarvis() is None:
            return INCONNU, "visible seulement depuis Jarvis"
        try:
            socket.create_connection(("127.0.0.1", jarvis_tablette.PORT), timeout=2).close()
        except OSError:
            return ERREUR, "activée, mais le serveur de la tablette ne répond pas"
        adresse = jarvis_tablette.adresse_locale()
        return OK, "activée" + (f" ({adresse}:{jarvis_tablette.PORT})" if adresse else "")
    except Exception as erreur:
        return INCONNU, str(erreur)


def _modules():
    """Les modules de l'utilisateur : un fichier abîmé est ignoré en silence, ici on le signale."""
    try:
        import jarvis_modules
        dossier = jarvis_modules._dossier()
        try:
            fichiers = [f for f in os.listdir(dossier) if f.lower().endswith(".json")]
        except OSError:
            return OK, "aucun module personnel"
        bons = {m["fichier"] for m in jarvis_modules.personnalises()}
        abimes = [f for f in fichiers if f not in bons]
        if abimes:
            return ATTENTION, "fichier de module illisible, ignoré : " + ", ".join(abimes[:3])
        if not fichiers:
            return OK, "aucun module personnel"
        coupes = sum(1 for m in jarvis_modules.personnalises() if not m["actif"])
        return OK, f"{len(fichiers)} module{'s' if len(fichiers) > 1 else ''}" + (f", {coupes} désactivé{'s' if coupes > 1 else ''}" if coupes else "")
    except Exception as erreur:
        return INCONNU, str(erreur)


def _incidents():
    """15/12/2026 : les incidents des dernières 24 heures (sauvegardes ratées, fichiers abîmés...) non résolus."""
    import jarvis_incidents
    recents = jarvis_incidents.liste(depuis_s=jarvis_incidents.RECENT_S, non_resolus=True)
    if not recents:
        return OK, "aucun dans les dernières 24 heures"
    return ATTENTION, " ; ".join(jarvis_incidents.phrase(f) for f in recents[:3]) + (
        f" (et {len(recents) - 3} autre{'s' if len(recents) > 4 else ''})" if len(recents) > 3 else "")


VERIFICATIONS = (("Micro", _micro), ("Haut-parleur", _haut_parleur), ("Reconnaissance (Vosk)", _vosk),
                 ("Reconnaissance précise (Whisper)", _whisper), ("Claude", _claude), ("Connexion", _connexion),
                 ("Voix des profils", _voix), ("Disque", _disque), ("Fichiers de Jarvis", _fichiers),
                 ("Tablette", _tablette), ("Modules", _modules), ("Incidents", _incidents))

# Que faire quand un point est en défaut : une phrase, avec la commande à dire quand elle existe.
CONSEILS = {
    "Micro": "Vérifie que le micro est branché et autorisé dans Windows (Paramètres, Confidentialité, Microphone). "
             "Tu peux dire « choisis un autre micro ».",
    "Haut-parleur": "Vérifie la sortie son de Windows : haut-parleurs branchés, volume non coupé, bon appareil choisi.",
    "Reconnaissance (Vosk)": "Le modèle français manque : relance l'installation de Jarvis, elle le remet.",
    "Reconnaissance précise (Whisper)": "Patiente une minute après le démarrage. Si ça dure, dis « redémarre-toi ».",
    "Claude": "Pose-moi une question : Claude se lance tout seul. S'il ne répond pas, vérifie que tu es connecté à Claude.",
    "Connexion": "Vérifie la connexion Internet du PC, puis redis « fais un diagnostic ».",
    "Voix des profils": "Patiente un instant, le modèle se charge. Si ça dure, dis « redémarre-toi ».",
    "Disque": "Libère de la place : dis « vide la corbeille », puis désinstalle ce que tu n'utilises plus.",
    "Fichiers de Jarvis": "Renomme le fichier cité en .ancien dans le dossier de Jarvis, puis dis « redémarre-toi » : "
                          "Jarvis repart propre, mais tu perds son contenu.",
    "Tablette": "Dis « désactive la tablette » puis « active la tablette » pour relancer son serveur.",
    "Modules": "Dis « quels modules j'ai ? ». Le fichier illisible se supprime dans le dossier modules de Jarvis.",
    "Incidents": "Souvent passager (un fichier ouvert ailleurs, un antivirus). S'il revient, dis « redémarre-toi » ; "
                 "s'il revient encore, signale-le dans les réglages (Rapports).",
}


def conseil(nom, etat):
    """Le conseil de dépannage d'un point en défaut (erreur ou à surveiller), sinon une chaîne vide."""
    return CONSEILS.get(nom, "") if etat in (ERREUR, ATTENTION) else ""


def diagnostic():
    """[(nom, état, détail)] ; les vérifications tournent en parallèle, avec un délai commun de 6 s."""
    resultats = {}

    def lancer(nom, fonction):
        try:
            resultats[nom] = fonction()
        except Exception as erreur:
            resultats[nom] = (INCONNU, str(erreur))
    fils = [threading.Thread(target=lancer, args=v, daemon=True) for v in VERIFICATIONS]
    for f in fils:
        f.start()
    limite = time.monotonic() + 6
    for f in fils:
        f.join(timeout=max(0.0, limite - time.monotonic()))
    return [(nom, *resultats.get(nom, (INCONNU, "trop long"))) for nom, _ in VERIFICATIONS]


def resume(liste=None):
    """La phrase que Jarvis dit après un diagnostic."""
    liste = diagnostic() if liste is None else list(liste)
    if not liste:
        return "Je n’ai pas pu vérifier le fonctionnement de Jarvis."
    erreurs = [f"{n} : {d}" for n, e, d in liste if e == ERREUR]
    attentions = [f"{n} : {d}" for n, e, d in liste if e == ATTENTION]
    inconnus = [n for n, e, d in liste if e not in (OK, ERREUR, ATTENTION)]
    if not erreurs and not attentions and not inconnus:
        return "Tout va bien pour les points vérifiés."
    morceaux = []
    if erreurs:
        morceaux.append("Problème. " + ". ".join(erreurs))
    if attentions:
        morceaux.append("À surveiller. " + ". ".join(attentions))
    if inconnus:
        morceaux.append("Je n’ai pas pu vérifier " + ", ".join(inconnus))
    texte = ". ".join(morceaux) + ". Le détail est dans l'onglet Santé des réglages."
    conseils = [f"{n} : {conseil(n, e)}" for n, e, d in liste if e == ERREUR and conseil(n, e)]
    if not conseils:
        conseils = [f"{n} : {conseil(n, e)}" for n, e, d in liste if e == ATTENTION and conseil(n, e)]
    if conseils:
        texte += " Pour commencer. " + conseils[0]
    return texte


_COMMANDE = re.compile(r"\b(?:fais|fait|lance|faire|lancer)\b.{0,15}\bdiagnostic\b|^\W*(?:jarvis\W+)?diagnostic\W*$|"
                       r"\b(?:vérifie|verifie|teste)\b.{0,10}\b(?:que tout|si tout)\b.{0,10}\b(?:fonctionne|marche|va bien)\b|"
                       r"\best-ce que tu (?:fonctionnes|marches) bien\b")


def commande(t):
    if _COMMANDE.search(t):
        return resume()
    return None
