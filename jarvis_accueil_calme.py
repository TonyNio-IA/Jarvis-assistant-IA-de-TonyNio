# -*- coding: utf-8 -*-
"""2.23 (n° 2, 231, décisions de Tonynio) : une chose à la fois.
- Le premier jour : seulement « Premiers pas ». Le guide de l'IA gratuite et l'invitation Discord attendent le lendemain.
- « Trois petites questions » : une seule fois, après quelques jours, et jamais pendant que la personne fait autre chose
  (vidéo, musique, jeu, plein écran, clavier ou souris utilisés). Ensuite, seulement à la demande.
Ce module ne touche ni à l'envoi des rapports, ni à leur fenêtre d'accord : il choisit seulement le moment."""
import datetime
import os
import re
import threading
import time

import jarvis_config

JOURS_AVANT_QUESTIONS = 3
REPOS_S = 90                          # clavier et souris au repos depuis au moins ce temps
ATTENTE_MAX_S = 4 * 3600
REPERE_INVITATION = "invitation_discord.flag"
_session = {"lancee": False}
_VIDEO = re.compile(r"youtube|netflix|twitch|dailymotion|prime video|disney|molotov|tf1|france ?tv|arte|vlc|crunchyroll|canal\+|max\b", re.I)


def _accueil():
    import jarvis_accueil
    return jarvis_accueil


def jours_depuis_premiers_pas(donnees=None, aujourdhui=None):
    """Jours écoulés depuis « Premiers pas » ; None si la date n'est pas connue (Jarvis installé depuis longtemps)."""
    donnees = _accueil()._lire() if donnees is None else donnees
    try:
        jour = datetime.date.fromisoformat(str(donnees.get("premiers_pas"))[:10])
    except ValueError:
        return None
    return ((aujourdhui or datetime.date.today()) - jour).days


def premier_jour():
    """Vrai tant que « Premiers pas » n'a pas été montré, ou s'il l'a été aujourd'hui."""
    donnees = _accueil()._lire()
    if donnees.get("nouveau") and not donnees.get("premiers_pas"):
        return True
    return jours_depuis_premiers_pas(donnees) == 0


def _repos():
    """Secondes depuis la dernière touche ou le dernier mouvement de souris."""
    import ctypes

    class Info(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
    i = Info()
    i.cbSize = ctypes.sizeof(Info)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(i)):
        return 0
    return ((ctypes.windll.kernel32.GetTickCount() - i.dwTime) & 0xFFFFFFFF) / 1000


def _son_en_cours():
    try:
        from pycaw.pycaw import AudioUtilities, IAudioMeterInformation
        from comtypes import CLSCTX_ALL, CoInitialize
        CoInitialize()
        sortie = AudioUtilities.GetSpeakers()
        sortie = getattr(sortie, "_dev", sortie)
        metre = sortie.Activate(IAudioMeterInformation._iid_, CLSCTX_ALL, None).QueryInterface(IAudioMeterInformation)
        for _ in range(6):
            if metre.GetPeakValue() > 0.002:
                return True
            time.sleep(0.3)
    except Exception as erreur:
        print("Moment calme (son) :", type(erreur).__name__)
    return False


def _titre_devant():
    import ctypes
    u = ctypes.windll.user32
    u.GetForegroundWindow.restype = ctypes.c_void_p
    texte = ctypes.create_unicode_buffer(300)
    u.GetWindowTextW(ctypes.c_void_p(u.GetForegroundWindow()), texte, 300)
    return texte.value


def calme():
    """Vrai si rien n'occupe la personne : ni jeu, ni plein écran, ni vidéo, ni son, ni clavier ou souris."""
    try:
        import jarvis_affichage
        if jarvis_affichage._mode_jeu_actif() or jarvis_affichage.plein_ecran():
            return False
        return _repos() >= REPOS_S and not _VIDEO.search(_titre_devant()) and not _son_en_cours()
    except Exception as erreur:
        print("Moment calme :", type(erreur).__name__, erreur)
        return False


def _noter(cle):
    accueil = _accueil()
    donnees = accueil._lire()
    donnees[cle] = time.strftime("%Y-%m-%d")
    accueil._ecrire(donnees)


def questions_possibles(rapports):
    donnees = _accueil()._lire()
    if donnees.get("questions_vues") or not rapports.questionnaire_a_proposer() or rapports.a_demander():
        return False
    jours = jours_depuis_premiers_pas(donnees)
    return jours is None or jours >= JOURS_AVANT_QUESTIONS


def apres_echange(ui, rapports, attente=60):
    """À la place de l'ouverture 25 secondes après une réponse : le compteur habituel, puis on attend un moment calme."""
    ui._questionnaire_session["vu"] = True
    ui.apres_demande()
    if _session["lancee"] or not questions_possibles(rapports):
        return False
    _session["lancee"] = True

    def fil():
        fin = time.monotonic() + ATTENTE_MAX_S
        while time.monotonic() < fin:
            time.sleep(attente)
            if calme() and questions_possibles(rapports):
                _noter("questions_vues")
                ui.ouvrir_questionnaire()
                return
    threading.Thread(target=fil, daemon=True, name="questions-calme").start()
    return True


def _dossier_invitations():
    base = os.environ.get("LOCALAPPDATA")
    return os.path.join(base, "Jarvis", "invitations") if base else ""


def invitation_vue():
    """Vrai si l'invitation a déjà été montrée une fois (n'importe quelle version), ou si elle attend le lendemain."""
    if os.path.exists(jarvis_config.chemin(REPERE_INVITATION)):
        return True
    try:
        return bool(os.listdir(_dossier_invitations()))
    except OSError:
        return bool(_accueil()._lire().get("invitation_vue"))


def ne_plus_inviter():
    """« arrête d'ouvrir le lien d'invitation » (n° 59)."""
    _noter("invitation_vue")
    for chemin in (jarvis_config.chemin(REPERE_INVITATION),):
        try:
            os.remove(chemin)
        except OSError:
            pass
    try:
        os.makedirs(_dossier_invitations(), exist_ok=True)
        with open(os.path.join(_dossier_invitations(), "vue"), "w", encoding="utf-8") as f:
            f.write("vue")
    except OSError as erreur:
        print("Invitation :", type(erreur).__name__)
    return invitation_vue()


def invitation_du_lendemain(attente=120):
    """L'invitation Discord d'une nouvelle installation : une seule fois, pas le premier jour, à un moment calme."""
    repere = jarvis_config.chemin(REPERE_INVITATION)
    if not os.path.exists(repere) or premier_jour():
        return False

    def fil():
        fin = time.monotonic() + ATTENTE_MAX_S
        while time.monotonic() < fin:
            time.sleep(attente)
            if not calme() or os.path.exists(jarvis_config.chemin("guide_gemini.flag")):
                continue                              # une chose à la fois : l'IA gratuite d'abord
            try:
                os.remove(repere)
            except OSError:
                return
            import jarvis_enfant
            import jarvis_extras
            if jarvis_enfant.actif() or jarvis_extras.invite():
                return
            import jarvis_discord
            ne_plus_inviter()                         # montrée une fois : plus jamais, même après une mise à jour
            jarvis_discord.ouvrir()
            return
    threading.Thread(target=fil, daemon=True, name="invitation-lendemain").start()
    return True
