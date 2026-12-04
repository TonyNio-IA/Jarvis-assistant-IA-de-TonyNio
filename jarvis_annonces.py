# -*- coding: utf-8 -*-
"""Annonces signées (1.72) : un canal pour dire quelque chose aux utilisateurs dont Jarvis est resté sur une ancienne
version ou ne se met pas à jour, sans collecter ni envoyer la moindre donnée.

Comment ça marche
  - Jarvis télécharge, en même temps que la vérification de mise à jour, deux petits fichiers publics du dépôt :
    annonces/annonces.json et annonces/annonces.sig (la signature, avec la même clé que les mises à jour).
  - Si la signature est fausse ou absente, tout est ignoré : un compte GitHub piraté ne peut pas faire dire n'importe
    quoi à Jarvis. Aucune action n'est jamais lancée : une annonce est seulement un texte lu à voix haute.
  - Chaque annonce n'est dite qu'une fois par PC (son numéro est gardé dans annonces_vues.json, sur ce PC).
  - « version_max » : seulement pour les Jarvis en version égale ou plus ancienne. « version_min » : idem pour les plus récents.
  - Désactivable : Réglages, page Rapports, interrupteur « Annonces de Jarvis » (réglage « annonces », oui par défaut,
    car une annonce ne transmet rien). Jamais en mode enfant ni invité.
  - « pour » : liste de numéros d'utilisateur (6 caractères, ceux des rapports). Absent ou vide : pour tout le monde.
    Sert à répondre à quelqu'un en temps réel (« bien reçu, ce sera réglé à la prochaine mise à jour ») sans mise à jour.
  - Relecture toutes les 30 minutes : une annonce publiée arrive en direct. Elle s'affiche dans la fenêtre de discussion,
    est dite à voix haute, puis disparaît de l'écran ; Réglages, onglet « Notifications », en garde la trace.
Format du fichier :  {"annonces": [{"id": "2026-12-a", "version_max": "1.60", "pour": ["a1b2c3"], "texte": "Une phrase."}]}"""
import json
import os
import re
import threading
import time
import urllib.request

import jarvis_config
import jarvis_donnees

DEPOT = "TonyNio-IA/Jarvis-assistant-IA-de-TonyNio"
ADRESSE = f"https://raw.githubusercontent.com/{DEPOT}/main/annonces/"
FICHIER_VUES = jarvis_config.chemin("annonces_vues.json")
MAX_TEXTE = 300                  # caractères : une phrase ou deux, agréable à écouter
MAX_PAR_DEMARRAGE = 1            # (ancien nom, gardé) : une annonce dite à la fois
MAX_EN_ATTENTE = 3
INTERVALLE_S = 30 * 60           # relecture du fichier public
FICHIER_HISTORIQUE = jarvis_config.chemin("annonces_historique.json")
MAX_HISTORIQUE = 100
_a_dire = []                     # textes prêts à être dits
_verrou = threading.Lock()
_fait = {"verifie": False}


def _nombres(version):
    return tuple(int(x) for x in re.findall(r"\d+", str(version or ""))[:3]) or (0,)


def _vues():
    try:
        with open(FICHIER_VUES, encoding="utf-8") as f:
            return set(str(x) for x in json.load(f))
    except (OSError, ValueError, TypeError):
        return set()


def _retenir(identifiant):
    vues = _vues()
    vues.add(str(identifiant))
    try:
        with open(FICHIER_VUES, "w", encoding="utf-8") as f:
            json.dump(sorted(vues)[-200:], f)
    except OSError:
        pass


def mon_numero():
    """Le numéro d'utilisateur (6 caractères) tel que les rapports l'affichent, ou ''."""
    try:
        import jarvis_rapports
        return str(jarvis_rapports.valeur("id", "") or "")[:6].lower()
    except Exception:
        return ""


def _lire_historique():
    try:
        with open(FICHIER_HISTORIQUE, encoding="utf-8") as f:
            liste = json.load(f)
        return [a for a in liste if isinstance(a, dict) and a.get("id") and a.get("texte")]
    except (OSError, ValueError, TypeError):
        return []


def _ecrire_historique(liste):
    try:
        jarvis_donnees.ecrire_json_ou_erreur(FICHIER_HISTORIQUE, liste[-MAX_HISTORIQUE:], indent=None)
    except OSError:
        pass


def historique():
    """Les notifications gardées sur ce PC, la plus récente en premier : [{id, texte, date, lu}]."""
    return list(reversed(_lire_historique()))


def non_lues():
    return sum(1 for a in _lire_historique() if not a.get("lu"))


def _noter(identifiant, texte):
    """Garde la notification dans l'historique (une seule fois par numéro)."""
    with _verrou:
        liste = _lire_historique()
        if any(str(a["id"]) == str(identifiant) for a in liste):
            return
        liste.append({"id": str(identifiant), "texte": texte, "date": time.strftime("%Y-%m-%d %H:%M"), "lu": False})
        _ecrire_historique(liste)


def marquer_lu(identifiant=None):
    """Marque une notification (ou toutes) comme lue."""
    with _verrou:
        liste = _lire_historique()
        for a in liste:
            if identifiant is None or str(a["id"]) == str(identifiant):
                a["lu"] = True
        _ecrire_historique(liste)


def effacer(identifiant=None):
    """Efface une notification (ou toutes) de l'historique ; elle ne revient pas : son numéro reste « vu »."""
    with _verrou:
        liste = [a for a in _lire_historique() if identifiant is not None and str(a["id"]) != str(identifiant)]
        _ecrire_historique(liste)


def _actif():
    try:
        import jarvis_rapports
        if jarvis_rapports.valeur("annonces", True) is False:
            return False
    except Exception:
        pass
    try:
        import jarvis_enfant
        import jarvis_extras
        if jarvis_enfant.actif() or jarvis_extras.invite():
            return False
    except Exception:
        pass
    return True


def lire(donnees, signature, version, vues=(), numero=None):
    """Les textes à dire pour cette version, d'après des octets déjà téléchargés. Liste vide si la signature est fausse.
    Fonction sans réseau : c'est elle que les essais vérifient."""
    import jarvis_maj
    if not jarvis_maj.verifier_signature(donnees, signature):
        return []
    try:
        liste = json.loads(donnees.decode("utf-8")).get("annonces", [])
    except (ValueError, UnicodeDecodeError, AttributeError):
        return []
    actuelle = _nombres(version)
    numero = (mon_numero() if numero is None else str(numero)).lower()[:6]
    sortie = []
    for a in liste if isinstance(liste, list) else []:
        if not isinstance(a, dict):
            continue
        identifiant, texte = str(a.get("id") or ""), re.sub(r"\s+", " ", str(a.get("texte") or "")).strip()
        if not identifiant or not texte or identifiant in vues:
            continue
        if a.get("version_max") and actuelle > _nombres(a["version_max"]):
            continue
        if a.get("version_min") and actuelle < _nombres(a["version_min"]):
            continue
        pour = a.get("pour")
        if isinstance(pour, str):
            pour = [pour]
        if pour:                                    # une annonce personnelle : seulement pour ces numéros
            if not numero or numero not in [str(p).lower()[:6] for p in pour]:
                continue
        sortie.append((identifiant, texte[:MAX_TEXTE]))
    return sortie


def _telecharger(nom):
    requete = urllib.request.Request(ADRESSE + nom, headers={"User-Agent": "Jarvis"})
    with urllib.request.urlopen(requete, timeout=10) as r:
        return r.read(60_000)


def _verifier_une_fois():
    import jarvis_maj
    donnees = _telecharger("annonces.json")
    signature = _telecharger("annonces.sig")
    trouvees = lire(donnees, signature, jarvis_maj.version_actuelle(), _vues())
    nouvelles = []
    with _verrou:
        deja = {i for i, _ in _a_dire}
        for i, t in trouvees:
            if i not in deja and len(_a_dire) < MAX_EN_ATTENTE:
                _a_dire.append((i, t))
                nouvelles.append((i, t))
    for i, t in nouvelles:
        _noter(i, t)
    if nouvelles:
        print("(Annonces :", len(nouvelles), "annonce(s) signée(s) à dire.)")
        _presenter_si_calme()


def _hors_historique(identifiant):
    """Les réponses du tchat d'assistance sont gardées dans la conversation, pas en double ici."""
    return str(identifiant).startswith("chat-")


def signaler_local(identifiant, texte):
    """Une notification que Jarvis se fait à lui-même (alerte micro...) : même affichage, même voix, même historique.
    Dite une seule fois par numéro (le numéro contient la date). Sans effet si les annonces sont coupées."""
    if not _actif() or str(identifiant) in _vues():
        return False
    with _verrou:
        if any(i == identifiant for i, _ in _a_dire):
            return False
        _a_dire.append((str(identifiant), texte[:MAX_TEXTE]))
    if not _hors_historique(identifiant):
        _noter(identifiant, texte[:MAX_TEXTE])
    _presenter_si_calme()
    return True


def consigner(identifiant, texte):
    """Garde une notification dans le centre (Réglages, onglet « Notifications ») sans la dire : alerte de nuit, information
    déjà annoncée ailleurs (1.82). Sans effet en mode enfant ou invité, ou si les annonces sont coupées."""
    if not _actif():
        return False
    _noter(str(identifiant), re.sub(r"\s+", " ", str(texte)).strip()[:MAX_TEXTE])
    return True


def _presenter_si_calme():
    """Si Jarvis est au repos depuis un moment, l'annonce s'affiche et se dit tout de suite (sinon, après sa prochaine
    réponse). Ainsi, même quelqu'un dont Jarvis ne reconnaît jamais le mot « Jarvis » la reçoit."""
    try:
        import jarvis_claude
        if time.time() - getattr(jarvis_claude, "derniere_activite", 0) < 20:
            return
        texte = a_dire()
        if texte:
            jarvis_claude.sous_titre(texte, reponse=True)       # d'abord par écrit...
            jarvis_claude.parler(texte)                         # ...puis à voix haute ; l'écran l'efface ensuite
    except Exception as erreur:
        print("(Annonces, présentation :", type(erreur).__name__, ")")


def verifier_en_arriere_plan():
    """Un fil à part : une vérification au démarrage puis une toutes les 30 minutes. Ne retarde jamais Jarvis ;
    sans Internet ou sans annonce publiée, il ne dit rien."""
    if _fait["verifie"] or not _actif():
        return
    _fait["verifie"] = True

    def tache():
        while True:
            try:
                if _actif():
                    _verifier_une_fois()
            except Exception as erreur:     # pas d'annonce publiée, pas d'Internet... : normal
                print("(Annonces :", type(erreur).__name__, "- rien à dire.)")
            time.sleep(INTERVALLE_S)

    threading.Thread(target=tache, daemon=True, name="annonces").start()


def a_dire():
    """Le texte de l'annonce à dire maintenant (une fois), ou None. Elle est marquée « vue » dès qu'on la prend."""
    try:                                     # 2.04 : en mode jeu, rien de spontané (gardé pour la fin)
        import jarvis_mode_jeu
        if jarvis_mode_jeu.actif():
            return None
    except Exception:
        pass
    with _verrou:
        if not _a_dire:
            return None
        identifiant, texte = _a_dire.pop(0)
    _retenir(identifiant)
    if not _hors_historique(identifiant):
        _noter(identifiant, texte)
    return texte
