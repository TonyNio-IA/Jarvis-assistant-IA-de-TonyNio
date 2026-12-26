# -*- coding: utf-8 -*-
"""JARVIS - la partie « Claude » de l'onglet Assistants des réglages : où en est Claude sur ce PC, l'installer et
connecter le compte.

Trois états : « absent » (Claude Code n'est pas installé), « deconnecte » (installé, pas relié à un compte),
« connecte ». Les actions reprennent celles de l'installateur (« Ajouter Claude ») :
  - installer : le programme officiel d'Anthropic (https://claude.ai/install.ps1), puis une note dans le registre
    pour que la désinstallation sache que c'est Jarvis qui l'a mis ;
  - connecter : « claude auth login --claudeai » ouvre le navigateur sur la page de connexion de Claude.
Aucun mot de passe ne passe par Jarvis : la connexion se fait sur le site de Claude.
"""
import json
import os
import subprocess
import time

CLAUDE_EXE = os.path.expanduser(r"~\.local\bin\claude.exe")
CLE_REGISTRE = r"Software\Jarvis-TonyNio"          # la même clé que l'installateur et la désinstallation
ADRESSE_ABONNEMENT = "https://claude.ai"
DELAI_CONNEXION_S = 300                            # 5 minutes pour se connecter dans le navigateur
DELAI_INSTALLATION_S = 900
_SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_INSTALLER = ("$ProgressPreference='SilentlyContinue'; "
              "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; "
              "irm https://claude.ai/install.ps1 | iex")


def _lancer(args, timeout):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout, creationflags=_SANS_FENETRE,
                          encoding="utf-8", errors="replace")


def installe():
    return os.path.exists(CLAUDE_EXE)


def connecte(delai=25):
    """Vrai si Claude est relié à un compte (« claude auth status » répond en JSON ; rien n'est gardé ni affiché)."""
    if not installe():
        return False
    try:
        return json.loads(_lancer([CLAUDE_EXE, "auth", "status"], delai).stdout or "{}").get("loggedIn") is True
    except Exception:
        return False


def etat():
    """« absent », « deconnecte » ou « connecte »."""
    if not installe():
        return "absent"
    return "connecte" if connecte() else "deconnecte"


_EN_CACHE = {"relie": None, "quand": 0.0, "en_cours": False}


def relie_en_cache():
    """Jarvis 2 : Claude relié à un compte ? Sans jamais attendre (« claude auth status » prend 1 à 2 s) : la réponse est
    demandée en arrière-plan et gardée 10 minutes si relié, 45 secondes sinon ; False tant qu'elle n'est pas arrivée."""
    if not installe():
        return False
    if (_EN_CACHE["relie"] is None or time.time() - _EN_CACHE["quand"] > (600 if _EN_CACHE["relie"] else 45)) and not _EN_CACHE["en_cours"]:
        _EN_CACHE["en_cours"] = True

        def demander():
            try:
                _EN_CACHE["relie"] = connecte()
            finally:
                _EN_CACHE.update(quand=time.time(), en_cours=False)
        import threading
        threading.Thread(target=demander, daemon=True).start()
    return bool(_EN_CACHE["relie"])


def _noter_installation():
    """Retient dans le registre que Jarvis a installé Claude Code (la désinstallation le retirera d'office)."""
    try:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CLE_REGISTRE) as cle:
            winreg.SetValueEx(cle, "ClaudeInstalle", 0, winreg.REG_SZ, "1")
    except Exception as erreur:
        print("Claude (note d'installation) :", erreur)


def installer():
    """Installe Claude Code avec le programme officiel. Renvoie (réussi, message simple). Dure plusieurs minutes."""
    if installe():
        return True, "Claude Code est déjà installé."
    try:
        r = _lancer(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", _INSTALLER],
                    DELAI_INSTALLATION_S)
    except subprocess.TimeoutExpired:
        return False, "L'installation a pris trop de temps. Vérifie ta connexion Internet puis réessaie."
    except Exception as erreur:
        return False, f"L'installation n'a pas pu démarrer ({erreur})."
    if not installe():
        fin = (r.stderr or r.stdout or "").strip().splitlines()
        detail = f" ({fin[-1][:120]})" if fin else ""
        return False, ("Claude Code n'a pas pu être installé" + detail + ". Vérifie ta connexion Internet "
                       "(ou ton antivirus) puis réessaie.")
    _noter_installation()
    return True, "Claude Code est installé."


def noter_session(relie):
    """Mettre à jour la session du lanceur sans déduire le niveau d’abonnement."""
    import sys
    _EN_CACHE.update(relie=bool(relie), quand=time.time())
    compte = getattr(sys.modules.get("jarvis_claude"), "_compte", None)
    if isinstance(compte, dict):
        # Une reconnexion vocale se fait dans ce processus. Son ancien état
        # « déconnecté » bloquerait encore les questions pendant cinq minutes.
        compte["quand"] = 0.0


def connecter(annuler=lambda: False):
    """Ouvre la page de connexion de Claude et attend que le compte soit relié. Renvoie (réussi, message simple)."""
    if not installe():
        return False, "Claude Code n'est pas encore installé."
    if annuler():
        return False, "Connexion annulée."
    aide = (" Si aucun navigateur ne s’ouvre, lancer « claude auth login --claudeai » dans le Terminal Windows "
            "et autoriser Claude Code avec le compte existant. Aucun nouvel achat nécessaire pour un compte Pro.")
    try:
        p = subprocess.Popen([CLAUDE_EXE, "auth", "login", "--claudeai"], creationflags=_SANS_FENETRE,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as erreur:
        # Ne pas journaliser de chemin personnel ou de lien de connexion.
        return False, f"Impossible de démarrer Claude Code (erreur système {erreur.errno})." + aide
    fin = time.monotonic() + DELAI_CONNEXION_S
    annule = False
    try:
        while p.poll() is None and time.monotonic() < fin:
            annule = annuler()
            if annule:
                break
            time.sleep(1.0)
    finally:
        code = p.poll()
        if code is None:
            try:
                p.terminate()
                p.wait(timeout=2)
            except (OSError, subprocess.TimeoutExpired):
                pass
    if annule:
        return False, "Connexion annulée."
    relie = connecte()
    noter_session(relie)
    if relie:
        return True, "Claude est relié à ton compte."
    if code is None:
        raison = "Délai de connexion dépassé."
    elif code:
        raison = f"Échec de connexion de Claude Code (code {code})."
    else:
        raison = "La connexion de Claude Code n’a pas pu être confirmée."
    print(raison)
    return False, raison + aide


def deconnecter():
    """Délie le compte Claude de ce PC (« claude auth logout »). Renvoie vrai si c'est fait."""
    if not installe():
        return True
    try:
        _lancer([CLAUDE_EXE, "auth", "logout"], 30)
    except Exception:
        pass
    relie = connecte()
    noter_session(relie)
    return not relie


TEXTES = {
    "absent": ("Claude n'est pas installé sur ce PC.",
               "Sans lui, Jarvis fait les commandes immédiates (heure, météo, minuteurs, applications, fenêtres, "
               "musique, mails). Avec Claude, il répond aussi à n'importe quelle question, résume une page et écrit "
               "des textes. Il faut un abonnement Claude (Pro ou supérieur) : prends-le sur claude.ai, puis clique "
               "sur « Installer Claude ». Tu préfères un autre assistant (Gemini, Mistral, ChatGPT…) ? Choisis-le dans la page « Assistants IA » de mes réglages, un peu plus bas."),
    "deconnecte": ("Claude est installé, mais pas relié à ton compte.",
                   "La session de l’application Claude et celle de Claude Code sont distinctes. Clique sur « Connecter mon compte ». "
                   "Connecte-toi avec le compte de ton abonnement et accepte l'autorisation. Ton mot de passe ne "
                   "passe jamais par Jarvis."),
    "connecte": ("✓ Claude est relié à ton compte.",
                 "Tu peux poser n'importe quelle question à Jarvis, lui faire résumer une page ou écrire un texte."),
}
