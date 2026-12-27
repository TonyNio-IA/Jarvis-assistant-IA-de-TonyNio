"""
JARVIS - assistant vocal en français, relié à Claude.

Fonctionnement :
  1. Jarvis écoute en permanence (Vosk, hors ligne) pour repérer son nom.
  2. Quand une phrase COMMENCE par « Jarvis » :
     - si la demande suit directement (« Jarvis quelle heure est-il »), il la prend ;
     - sinon il fait un petit bip et attend ta demande.
     Ta demande est ensuite retranscrite avec Whisper, plus précis
     (noms propres, lieux...), toujours sur ton PC.
  3. Il envoie la demande à Claude Code (ton abonnement Claude Pro),
     puis lit la réponse à voix haute.
  4. Pendant 3 secondes, tu peux enchaîner une autre demande sans redire « Jarvis ».
  5. Il se souvient de la conversation pendant 10 minutes.
     « Jarvis, nouvelle conversation » pour repartir de zéro.
  6. « Jarvis, fais-moi le point du jour » : météo, actualités et tes sujets (réglés dans config.json).
     Il le prépare en arrière-plan et le lit dès qu'il est prêt.
     « Jarvis, annule le point du jour » (ou « arrête le point du jour ») pour l'annuler.
  8. « Stop » ou « Jarvis, stop » pendant qu'il parle : il se tait.
  9. Heure, date, météo, volume, musique, minuteurs et ouverture d'applications :
     réponse immédiate, sans Claude (voir jarvis_commandes.py).
 10. « Jarvis, répète » : il redit sa dernière réponse.
 11. « Jarvis, état du PC » : processeur, mémoire, programme le plus gourmand, disque.
 12. « Jarvis, note que... » et « Jarvis, lis mes notes ».
 13. Rappels à heure fixe, fermer une application, capture d'écran, recherche de fichier,
     extinction / redémarrage / veille après confirmation (voir jarvis_commandes.py).
  7. Il se met en pause tout seul quand Claude lit un message à voix haute (touche F9).

Lancement :  python C:\\Jarvis\\jarvis_reacteur.py   (avec le réacteur)
"""

import collections
import difflib
import json
import os
import queue
import random
import re
import subprocess
import sys
import threading
import time
import wave

# 17/12/2026 (2.15, fiabilité audio) : intervalle de partage du processeur entre les fils de Jarvis, 0,5 ms au lieu de
# 5 ms (valeur de Python). Le rappel du micro doit prendre la main (verrou de Python) toutes les 100 ms : avec
# plusieurs fils qui calculent et un PC chargé, il attendait jusqu'à plus d'une seconde et le micro perdait du son
# (« input overflow »). Mesuré sur le même PC, 3 essais de 25 s chacun : pertes 33, 30, 32 -> 0, 0, 0 (6 fils, PC à
# 150 %), délai de livraison du son 1145 ms -> 10 ms (p99), retard de l'interface 725 ms -> 71 ms. Au repos : rien ne
# change (1,5 % d'un cœur, 32 Mo). 1 ms et 2 ms ne corrigent rien : seule la valeur 0,5 ms a été retenue.
INTERVALLE_FILS = 0.0005
try:
    sys.setswitchinterval(INTERVALLE_FILS)
except Exception:
    pass

# Whisper (huggingface_hub) écrit sinon des avertissements en anglais au premier lancement : ils sont sans conséquence
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HUB_VERBOSITY", "error")

import numpy as np
import sounddevice as sd
from vosk import Model, KaldiRecognizer

import jarvis_tk_sur  # noqa: F401  (dès le départ : toutes les fenêtres Tk de Jarvis protégées contre les libérations entre fils)
import jarvis_systeme
import jarvis_voix
import jarvis_comprendre
import jarvis_conversation       # mode conversation vocale (essai, éteint par défaut, réservé à Claude Pro)
import jarvis_reparation         # les mots que Whisper invente, réparés avec ceux de la première écoute
jarvis_conversation.demarrer_verification()
from jarvis_voix import speak, bip, preparer  # voix naturelle Henri (voix Windows en secours)
import jarvis_config
import jarvis_commandes
import jarvis_ecran
import jarvis_fenetres
import jarvis_memoire
import jarvis_maj
import jarvis_enfant
import jarvis_sante
import jarvis_vigilance
import jarvis_extras
import jarvis_accueil
import jarvis_profils
import jarvis_locuteur
import jarvis_parakeet              # 07/12/2026 : retranscription Parakeet (Whisper reste en secours)
import jarvis_famille
import jarvis_foyer
import jarvis_infos
import jarvis_personnalite
import jarvis_taches
import jarvis_nom_appel
import jarvis_motappel
import jarvis_agenda
import jarvis_sources
import jarvis_tablette
import jarvis_actions_ia         # Jarvis 2 : l'IA demande à Jarvis d'agir (lignes FAIRE:), elle ne fait qu'un avec lui
from jarvis_commandes import commande_instantanee, sans_whisper  # heure, météo, volume...
try:
    import jarvis_rapports                 # rapports pour améliorer Jarvis (avec l'accord de l'utilisateur)
except Exception as _erreur_rapports:
    jarvis_rapports = None
    print("Rapports indisponibles :", _erreur_rapports)


def rapport(nom, *args, **kwargs):
    """Note un événement pour les rapports, sans jamais gêner Jarvis si quelque chose coince."""
    try:
        if jarvis_rapports is not None:
            getattr(jarvis_rapports, nom)(*args, **kwargs)
    except Exception as erreur_rapport:
        print("(Rapports :", nom, type(erreur_rapport).__name__, ")")

# P1 (08/12/2026, PC 1716b1 : première réponse sans assistant en 27,5 s, cause inconnue) : chaque étape d'une demande
# est chronométrée ; quand une réponse dépasse 3 s, le détail des étapes longues part dans le rapport (« etape »).
_chrono = {}


def _chrono_noter(nom, depuis):
    """Ajoute à l'étape « nom » le temps écoulé depuis « depuis » (time.time()). Ne lève jamais d'erreur."""
    try:
        _chrono[nom] = _chrono.get(nom, 0.0) + max(0.0, time.time() - depuis)
    except Exception:
        pass


def _chrono_detail(total):
    """« (avant 0.2 s, notes 25.1 s...) » si la réponse a pris 3 s ou plus, sinon "" (étapes de 0,5 s ou plus)."""
    try:
        if total < 3:
            return ""
        longues = [f"{k} {v:.1f} s" for k, v in _chrono.items() if v >= 0.5]
        return (" (" + ", ".join(longues) + ")") if longues else ""
    except Exception:
        return ""


# 2.24 (B12) : ce que les étapes ne disaient pas. Des durées seulement, jamais un mot ni un son.
_mesure_ecoute = {}            # la dernière écoute : sa fin, sa durée, l'attente après le dernier mot nouveau
_premiere_voix = [-1.0]        # 0 : on attend le premier son d'une réponse ; sinon l'heure de ce son ; -1 : rien à mesurer


def _mesure_du_tour(depart, transcription):
    """Les durées de l'écoute qui a donné CETTE demande ; {} si elle a été écrite, ou dite d'une traite avec « Jarvis »."""
    m = dict(_mesure_ecoute)
    _mesure_ecoute.clear()
    if _demande_ecrite or not m or not 0 <= depart - m.pop("fin", 0.0) < transcription + 2:
        return {}
    return m


def _repere_veille():
    try:
        return _veille_windows()
    except Exception:
        return None


def _chrono_veille(repere):
    """Le PC s'est endormi pendant la demande : ce temps compte dans la durée totale, il faut pouvoir l'en distinguer."""
    fin = _repere_veille()
    if repere is not None and fin is not None and fin - repere >= 500:
        _chrono["veille"] = (fin - repere) / 1000.0


def _noter_premiere_voix(heure, prete, depart, transcription):
    """Journal et compteurs : le premier son de la réponse, depuis qu'elle est prête et depuis la fin de l'écoute."""
    try:
        attente, total = max(0.0, heure - prete), max(0.0, heure - depart) + transcription
        print(f"(Durées : première voix {total:.2f} s après la fin de l'écoute, {attente:.2f} s après la réponse prête)")
        rapport("ecoute", "voix_nb")
        rapport("ecoute", "voix_ms", int(total * 1000))
        rapport("ecoute", "voix_prete_ms", int(attente * 1000))
    except Exception:
        pass


def _parler_reponse(texte, depart, transcription):
    """parler(), en notant quand le premier son sort. La voix de secours de Windows et le mode nuit ne sont pas mesurés."""
    prete = time.time()
    _premiere_voix[0] = 0.0
    try:
        return parler(texte)
    finally:
        heure, _premiere_voix[0] = _premiere_voix[0], -1.0
        if heure > 0:
            _noter_premiere_voix(heure, prete, depart, transcription)


def _noter_demarrage():
    """Une ligne au démarrage : Jarvis écoute après combien de temps, et le modèle vocal était-il déjà installé ?"""
    try:
        import psutil
        duree = max(0.0, time.time() - psutil.Process().create_time())
        deja = jarvis_parakeet.etat.get("deja_pret_avant")
        if deja is None:
            deja = bool(jarvis_parakeet._suivi().get("pret_le"))
        jarvis_parakeet.etat["ecoute_prete_s"] = round(duree, 1)
        print(f"(Démarrage : écoute prête en {duree:.1f} s, "
              + ("modèle vocal déjà installé)" if deja else "premier démarrage du modèle vocal)"))
    except Exception:
        pass


_secours_dernier = {"nom": None}      # 1.80 : l'assistant de secours qui a répondu à la demande en cours (None : Claude)


# Un tour interrompu peut finir pendant le suivant. L'origine appartient au fil de sa demande.
_origine_tour = threading.local()


def _qui_a_repondu(nom_assistant=None):
    """« claude », « gemini » ou « secours » (un autre assistant) : pour les rapports."""
    nom = ((_secours_dernier.get("nom") if nom_assistant is None else nom_assistant) or "").lower()
    if not nom:
        return "claude"
    if "gemini" in nom:
        return "gemini"
    # 1.86 : l'IA qui tourne sur le PC (Ollama, LM Studio…) est notée à part, pour la voir dans les rapports
    if "ollama" in nom or "localhost" in nom or "127.0.0.1" in nom or "sur ton pc" in nom:
        return "locale"
    try:                                   # branchée par l'ancien réglage « Autre service » avec une adresse du PC
        import jarvis_assistants as ja
        if any(ja.sur_ce_pc(c) and ja.nom_affiche(c).lower() == nom for c in ja.charger().get("comptes", [])):
            return "locale"
    except Exception:
        pass
    return "secours"


VERSION = "2.24"              # numéro de version de Jarvis (même numéro que sur GitHub) ; 2.0 = Jarvis 2 (choix de TonyNio)

# ===== Réglages =====
MODEL_PATH = jarvis_config.chemin("vosk-model-small-fr-0.22")
SAMPLE_RATE = 16000
# Économie : dans le silence, la reconnaissance vocale se repose (elle consomme autant sur du
# silence que sur de la parole). Elle repart au premier son, avec les 0,8 s qui le précèdent.
ECONOMIE_SILENCE = True
MICRO_MUET = 10               # secondes sans aucun son du micro avant de relancer Jarvis (micro débranché)
MICRO_MUET_DEMARRAGE = 90     # au lancement, tant qu'aucun son n'est arrivé : Windows peut être occupé, on attend plus longtemps
MICRO_ESSAIS = 3                # essais pour retrouver un micro qui se tait, avant d'afficher « Aucun micro détecté »
MICRO_ESSAI_ATTENTE = 4         # secondes d'attente d'un son à chaque essai
MICRO_MESSAGE_DUREE = 120       # le message « Aucun micro détecté » reste affiché environ 2 minutes
MICRO_MESSAGE = "Aucun micro détecté. Branche-en un, ou écris-moi ici : je réponds quand même."
MICRO_REFUSE_MESSAGE = ("Windows refuse d'ouvrir le micro. Ouvre Paramètres, Confidentialité et sécurité, Microphone, "
                       "et autorise les applications de bureau. Tu peux m'écrire ici en attendant.")
# 2.20 : la page de Windows est ouverte pour l'utilisateur (une fois par lancement) : il n'a plus à la chercher
MICRO_REFUSE_OUVERT = ("Windows refuse d'ouvrir le micro. J'ai ouvert la page de Windows : active « Accès au microphone », puis "
                       "« Autoriser les applications de bureau à accéder à votre microphone ». Tu peux m'écrire ici en attendant.")
_confidentialite_ouverte = [False]


def _ouvrir_confidentialite_micro():
    """Ouvre Paramètres → Confidentialité → Microphone, une seule fois par lancement, et jamais pendant un essai.
    Rien n'est modifié dans Windows : la page est seulement affichée."""
    if _confidentialite_ouverte[0] or os.environ.get("JARVIS_JOURNAL_ESSAI") or os.environ.get("JARVIS_DONNEES_ESSAI"):
        return False
    if not os.path.basename(sys.argv[0] or "").lower().startswith("jarvis_"):
        return False
    _confidentialite_ouverte[0] = True
    try:
        os.startfile("ms-settings:privacy-microphone")
        print("(Micro refusé par Windows : page Confidentialité, Microphone ouverte.)")
        return True
    except Exception as erreur:
        print("(Page de confidentialité du micro non ouverte :", erreur, ")")
        return False


# 2.16 (sujet 7) : quand la confidentialité de Windows AUTORISE le micro (lu, jamais modifié), la cause est ailleurs :
# le message ne renvoie plus vers un réglage déjà bon (vu sur 2 PC 2.15 : MME error 1, DirectSound -9999, WASAPI -9996)
MICRO_REFUSE_AUTRE = ("Windows refuse d'ouvrir le micro, alors qu'il l'autorise : une autre application le garde peut-être "
                      "pour elle seule, ou son pilote ne répond plus. Ferme les applications d'appel ou d'enregistrement, "
                      "ou débranche et rebranche le micro. Tu peux m'écrire ici en attendant.")


# 2.16 (sujet 3) : une demande qui parle de soutien, de dons, de PayPal, de gratuité ou de financement
_PARLE_SOUTIEN = re.compile(r"\b(?:dons?|donations?|soutien\w*|soutenir|paypal|financ\w*|gratuit\w*|payant|payer|"
                            r"contribu\w*|aider (?:le projet|jarvis|tonynio|ton cr[ée]ateur))\b", re.I)


# 2.17 (défaut du parc) : une erreur du pilote ne prouve pas un refus de Windows. Périphérique invalide (-9996 : micro
# débranché, remplacé, numéro qui ne correspond plus) et cause inconnue ont chacun leur message, sans accuser un réglage.
MICRO_INVALIDE = ("Le micro choisi ne répond plus : il a peut-être été débranché ou remplacé. Rebranche-le, ou choisis-en "
                  "un autre dans Paramètres, Système, Son. Tu peux m'écrire ici en attendant.")
MICRO_INOUVRABLE = ("Je n'arrive pas à ouvrir le micro, et je ne sais pas encore pourquoi. Vérifie qu'il est branché et "
                    "qu'aucune application d'appel ne le garde ; sinon regarde Paramètres, Confidentialité et sécurité, "
                    "Microphone. Tu peux m'écrire ici en attendant.")
_PERIPHERIQUE_INVALIDE = re.compile(r"-99(?:96|97)\b|invalid (?:input |output )?device|invalid number of channels|"
                                    r"device unavailable|-9985\b|error querying device -?[0-9]+\b", re.I)


def message_micro_inouvrable(erreur, cause):
    """(message à afficher, état court, mot du journal) quand le micro existe mais ne s'ouvre pas. cause : ce que dit la
    confidentialité de Windows (« refuse », « autorise », None). Seul un blocage LU dans Windows est appelé un refus."""
    if cause == "refuse":
        return MICRO_REFUSE_MESSAGE, "Micro refusé", "refus de la confidentialité de Windows"
    if _PERIPHERIQUE_INVALIDE.search(str(erreur or "")):
        return MICRO_INVALIDE, "Micro indisponible", "périphérique invalide ou débranché"
    if cause == "autorise":
        return MICRO_REFUSE_AUTRE, "Micro indisponible", "Windows l'autorise : autre application ou pilote"
    return MICRO_INOUVRABLE, "Micro indisponible", "cause inconnue (autorisation de Windows illisible)"


def _confidentialite_micro():
    """2.16 : l'autorisation du micro dans la confidentialité de Windows, LUE seulement (jamais modifiée).
    « refuse » si Windows bloque le micro (pour tous, pour cet utilisateur ou pour les applications de bureau),
    « autorise » si tout est permis, None si on ne peut pas le savoir."""
    try:
        import winreg
    except ImportError:
        return None
    base = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"
    vus = []
    for racine, chemin in ((winreg.HKEY_LOCAL_MACHINE, base), (winreg.HKEY_CURRENT_USER, base),
                           (winreg.HKEY_CURRENT_USER, base + r"\NonPackaged")):
        try:
            with winreg.OpenKey(racine, chemin) as cle:
                vus.append(str(winreg.QueryValueEx(cle, "Value")[0]).lower())
        except OSError:
            continue
    if any(v == "deny" for v in vus):
        return "refuse"
    if vus and all(v == "allow" for v in vus):
        return "autorise"
    return None
MICRO_ABANDON = 600             # sans micro depuis 10 minutes (et rien d'écrit depuis 1 minute) : Jarvis se relance
REPOS_APRES = 3.0             # secondes de silence avant le repos
SEUIL_SON_MIN = 0.008         # un son plus fort que ce niveau (0 à 1) relance l'écoute...
                              # (mesuré : la voix dépasse toujours 0,024 ; à 0,003, les petits bruits de la
                              # pièce gardaient la reconnaissance active 82 % du temps, contre 16 % à 0,008)
SEUIL_SON_MAX = 0.012         # ... et même dans une pièce bruyante, ce niveau la relance toujours
BLOC_AUDIO = 1600             # 0,1 s de son à la fois (avant : 0,25 s) : Jarvis réagit plus vite
DOSSIER_JARVIS = jarvis_config.DOSSIER
CLAUDE_EXE = os.path.expanduser(r"~\.local\bin\claude.exe")
DELAI_ECOUTE_DEMANDE = 8      # secondes pour commencer à parler après « Jarvis »
SILENCE_FIN = 1.0             # secondes de silence qui marquent la fin de ta demande
SILENCE_FIN_LIAISON = 1.8     # ... quand la phrase s'arrête sur « de », « sur », « les »… : la suite arrive
                              # (vu sur un portable : une recherche YouTube coupée en deux demandes)
_MOT_DE_LIAISON = re.compile(r"(?<!-)\b(?:de|du|des|d|le|la|les|l|un|une|sur|pour|avec|et|à|a|au|aux|en|dans|par|qui|que|"
                             r"mets|cherche|cherches|recherche|recherches|trouve|montre|affiche|ouvre|lance|joue|euh|heu)\W*$")
DELAI_SUITE = 3               # secondes pour enchaîner une autre demande sans redire « Jarvis »
MOTS_MINIMUM = 2              # une demande plus courte est considérée comme mal entendue
DELAI_MAX_CLAUDE = 300        # secondes maximum pour une réponse de Claude
DELAI_MAX_POINT_DU_JOUR = 900 # le point du jour demande beaucoup de recherches
MODE_PERMISSIONS = "auto"     # Claude Code vérifie chaque action et bloque les risquées
MODELE = "sonnet"             # modèle pour les demandes courantes : "sonnet" (rapide) ou "opus" (plus puissant)
MODELE_POINT_DU_JOUR = "sonnet"   # "opus" = plus puissant, mais consomme nettement plus de quota

# Économie de quota : Claude Code démarre sans les extensions inutiles à Jarvis et avec
# seulement les outils dont il a besoin (environ 4 fois moins de texte envoyé à chaque question).
# --setting-sources : on ne relit pas les réglages et plugins de l'utilisateur (centaines de Mo chez certains) :
# ~6 s de démarrage en moins à chaque lancement de Claude Code (mesuré le 29/11/2026). Le garde-fou passe par --settings.
FICHIER_CLE_API = __import__("jarvis_compte").chemin("cle_api.txt")


_RETRY_SANS_CLE = "\x00retry_sans_cle"      # signal interne : refaire la demande avec l'abonnement
_CLE_HS_JUSQUA = 0                           # la cle est mise de cote jusqu'a cet instant
_ERREUR_CLE = re.compile(r"credit balance|api[ _-]?key|authentication|permission_error|\b40[12]\b|billing|"
                         r"insufficient|rate[ _-]?limit|\b429\b|overloaded", re.I)


def _cle_du_fichier():
    """La cle de cle_api.txt (ligne sk-ant-...), ou "" si le fichier est absent, vide ou sans cle."""
    try:                # 2.04 : la clé est d'abord cherchée là où jarvis_cle_api la range (le coffre de Windows)
        import jarvis_cle_api
        if os.path.normcase(FICHIER_CLE_API) == os.path.normcase(jarvis_cle_api.FICHIER):
            return jarvis_cle_api.lire()
    except Exception:
        pass
    try:
        if os.path.exists(FICHIER_CLE_API):
            with open(FICHIER_CLE_API, encoding="utf-8-sig") as f:
                for ligne in f:
                    ligne = ligne.strip()
                    if ligne.startswith("sk-ant-") and " " not in ligne:
                        return ligne
    except Exception:
        pass
    return ""


def _env_claude():
    """Environnement du sous-processus Claude : si cle_api.txt contient une cle de la Console (sk-ant-...),
    Claude facture l'API (credit Max) ; sinon, ou si la cle vient d'echouer, forfait Max comme avant."""
    env = os.environ.copy()
    if "ANTHROPIC_API_KEY" not in env and time.time() >= _CLE_HS_JUSQUA:
        cle = _cle_du_fichier()
        if cle:
            env["ANTHROPIC_API_KEY"] = cle
    return env


def _cle_en_cause(texte):
    """Vrai (et la cle est mise de cote 30 minutes) si une erreur de Claude vient de la cle API : refusee,
    credit epuise, limite de l'API... Jarvis repasse alors sur l'abonnement Claude."""
    global _CLE_HS_JUSQUA
    if "ANTHROPIC_API_KEY" in os.environ or time.time() < _CLE_HS_JUSQUA or not _cle_du_fichier():
        return False
    if not _ERREUR_CLE.search(texte or ""):
        return False
    _CLE_HS_JUSQUA = time.time() + 1800
    print("Cle API refusee ou epuisee : retour sur l'abonnement Claude pendant 30 minutes.")
    return True


OPTIONS_LEGERES = ["--strict-mcp-config", "--disable-slash-commands", "--setting-sources", "project,local"]


def _reglages_garde():
    """--settings de Claude Code : le garde-fou jarvis_garde_jeux.py relit chaque commande PowerShell avant qu'elle parte
    (pas de clic ni de touche dans un jeu, règles permanentes de l'utilisateur). Chemins avec « / » et entre guillemets :
    la forme vérifiée sur Windows le 29/11/2026 (tests/essai_hook_claude.py)."""
    python = sys.executable.replace("\\", "/")
    if python.lower().endswith("/python.exe") and os.path.exists(python[:-len("python.exe")] + "pythonw.exe"):
        python = python[:-len("python.exe")] + "pythonw.exe"      # pythonw : jamais de fenêtre noire qui clignote
    garde = os.path.join(DOSSIER_JARVIS, "jarvis_garde_jeux.py").replace("\\", "/")
    # Forme directe (command + args) : aucun shell, donc rien qui dépende de Git Bash. L'ancienne forme « "python" "script" » échouait
    # sur les PC sans Git Bash (PowerShell affichait les guillemets au lieu de lancer le programme) et Claude Code bloquait alors
    # toutes les commandes PowerShell de Claude. Vérifié pour de vrai le 29/11/2026 (tests/essai_hook_exec_177.py).
    return json.dumps({"hooks": {"PreToolUse": [{"matcher": "PowerShell|Bash",
                                                  "hooks": [{"type": "command", "command": python, "args": [garde],
                                                             "timeout": 20}]}]}})
OUTILS = "PowerShell,WebSearch,WebFetch,Read"        # agir sur le PC, chercher sur le web, lire un fichier
OUTILS_POINT_DU_JOUR = "WebSearch,WebFetch"
POLITESSES = ("merci", "merci jarvis", "merci beaucoup", "non merci", "c est bon merci", "c est bon")
DELAI_AVANT_PATIENCE = 1.5    # si Claude n'a pas répondu après ce délai, Jarvis dit « Je m'en occupe »
AUDIO_DIAGNOSTIC = jarvis_config.chemin("derniere_demande.wav")   # dernière demande enregistrée (pour diagnostic)
# Compliments et remerciements : Jarvis répond lui-même, sans passer par Claude.
MOTS_POLITESSE = set("non oui ok d accord c est bon bien merci beaucoup jarvis tu as fait ton travail du "
                     "félicitations bravo parfait super nickel génial top joué boulot très tout ça "
                     "pour l instant rien autre de plus bonne excellent impeccable".split())
CLES_POLITESSE = re.compile(r"\b(merci|félicitations|bravo|parfait|super|nickel|génial|impeccable|"
                            r"c est bon|bien joué|bon travail|bon boulot|bien fait ton travail)\b")
MEMOIRE_MINUTES = 10          # Jarvis se souvient de la conversation pendant 10 min sans demande

# Reconnaissance précise de la demande (Whisper, sur le PC)
WHISPER_MODELE = "base"
WHISPER_FAISCEAU = 5          # nombre d'hypothèses comparées : 5 comprend mieux que 1, pour 0,5 s de plus
                              # (mesuré sur des enregistrements réels ; le modèle « small » n'apporte rien et est 3 fois plus lent)
WHISPER_DOSSIER = jarvis_config.chemin("whisper")
# Tous les cœurs du processeur (8 au plus) : mesuré 0,4 s plus rapide par demande qu'avec 4, même texte compris
WHISPER_FILS = max(1, min(8, os.cpu_count() or 4))
WHISPER_TEMPERATURES = (0.0, 0.4)   # deux essais au plus quand la voix est peu claire
# Jarvis 2 (mesuré le 02/12/2026 sur 30 vrais enregistrements, contre le modèle « medium » comme référence) :
# sans horodatage + sans répétition = erreurs par mots 37,2 % -> 30,6 % sur les demandes, phrases exactes 12 -> 14 sur 27,
# 1,94 -> 1,58 s par phrase, et plus de boucles « PS5, PS5, PS5... » (outils\banc_whisper_ref.py)
WHISPER_OPTIONS = {"without_timestamps": True, "repetition_penalty": 1.1, "no_repeat_ngram_size": 3}
# Mode léger : sur un PC lent, les commandes connues partent sans attendre Whisper. Mesuré le 21/11/2026 sur un petit portable :
# 14 à 17 s par phrase avec les réglages normaux (2 à 4 s sur un PC de bureau récent). Jarvis le décide tout seul
# d'après ses trois dernières retranscriptions, et s'en souvient (mode_leger.json, à effacer pour revenir au normal).
import jarvis_leger
from jarvis_donnees import ecrire_json_ou_erreur

MODE_LEGER_FICHIER = jarvis_config.chemin("mode_leger.json")
WHISPER_LENT = 7.0                  # secondes de calcul (médiane des 3 dernières phrases) au-delà : mode léger
WHISPER_TRES_LENT = 10.0            # deux phrases de suite au-delà : mode léger sans attendre la troisième
_durees_whisper = collections.deque(maxlen=3)


MODE_LEGER_ACTIF = False


def _appliquer_mode_leger():
    # Mesuré le 27/11/2026 sur 25 vrais enregistrements : comparer 1 hypothèse au lieu de 5 ne fait gagner AUCUN
    # temps (2,94 s contre 3,00 s ; avec 2 fils de calcul 3,83 s contre 3,81 s) et change 15 retranscriptions sur 25,
    # souvent en moins bien. Whisper garde donc ses 5 hypothèses ; le vrai gain du mode léger reste : les commandes
    # connues partent telles que Vosk les a entendues, sans attendre Whisper, et le micro a une plus grande réserve.
    global MODE_LEGER_ACTIF
    MODE_LEGER_ACTIF = True
    jarvis_commandes.MODE_LEGER = True    # les commandes connues sont prises telles que Vosk les a entendues


def etat_mode_leger():
    """Le contenu de mode_leger.json : {"choix": "auto" | "toujours" | "jamais", "actif": ..., "mesures": [...]}."""
    try:
        with open(MODE_LEGER_FICHIER, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _ecrire_mode_leger(**changements):
    """Met à jour mode_leger.json sans perdre le reste (le choix fait dans les réglages, en particulier)."""
    d = etat_mode_leger()
    precedent = bool(d.get("actif"))
    d.update(changements)
    try:
        ecrire_json_ou_erreur(MODE_LEGER_FICHIER, d)
        if precedent != bool(d.get("actif")) and d.get("choix", "auto") == "auto":
            rapport("diagnostic", "mode_leger", changements.get("raison", "lenteur") if d["actif"] else "normal")
    except OSError:
        pass


MEMOIRE_PETIT_PC_GO = 7.0           # sous cette mémoire (en Go), mode léger automatique : un « 8 Go » en annonce 7,4 à 7,9


def memoire_totale_go():
    """La mémoire vive du PC en Go, ou None si Windows ne la donne pas."""
    try:
        import ctypes

        class _Memoire(ctypes.Structure):
            _fields_ = [("taille", ctypes.c_ulong), ("charge", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                        ("libre", ctypes.c_ulonglong), ("pf_total", ctypes.c_ulonglong), ("pf_libre", ctypes.c_ulonglong),
                        ("v_total", ctypes.c_ulonglong), ("v_libre", ctypes.c_ulonglong), ("v_etendu", ctypes.c_ulonglong)]
        m = _Memoire()
        m.taille = ctypes.sizeof(m)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            return None
        return m.total / (1024 ** 3)
    except Exception:
        return None


def petit_pc(go=None):
    """Vrai pour un PC à très peu de mémoire (moins de 7 Go) : Whisper y est lent et le PC s'essouffle vite."""
    go = memoire_totale_go() if go is None else go
    return go is not None and 0 < go < MEMOIRE_PETIT_PC_GO


# Processeurs d'entrée de gamme : Whisper y est lent même avec 8 Go de mémoire (PC de test, Celeron J4115, 01/12/2026).
_PROCESSEUR_MODESTE = re.compile(r"\b(?:celeron|atom|pentium\s+(?:silver|gold\s+[a-z]?\d{4}[a-z]?|n\d{4}|j\d{4})|"
                                 r"athlon\s+(?:silver|gold)|intel\s+processor\s+n\d+|a[46]-\d{4})\b", re.I)


def nom_processeur():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            return str(winreg.QueryValueEx(k, "ProcessorNameString")[0]).strip()
    except Exception:
        return ""


def processeur_modeste(nom=None, fils=None):
    """Vrai pour un processeur d'entrée de gamme (Celeron, Atom, Pentium Silver...) ou 2 fils de calcul au plus."""
    nom = nom_processeur() if nom is None else nom
    fils = (os.cpu_count() or 4) if fils is None else fils
    nom = re.sub(r"\s+", " ", re.sub(r"\((?:r|tm)\)|cpu", " ", str(nom or ""), flags=re.I))   # « Pentium(R) Silver »
    return bool(_PROCESSEUR_MODESTE.search(nom)) or 0 < fils <= 2


RETOUR_NORMAL_S = 3.5               # 2.17 (objectif 6) : sous ce temps de calcul...
RETOUR_NORMAL_NB = 5                # ...pendant 5 phrases de suite, le mode léger décidé pour lenteur s'arrête tout seul
# (écart voulu avec WHISPER_LENT = 7 s : le PC ne bascule pas sans cesse d'un mode à l'autre)


def _retour_mode_normal(calcul):
    """2.17 (objectif 6) : le mode léger avait été décidé parce que ce PC était lent (pas par choix dans les réglages,
    ni pour sa mémoire ou son processeur, qui ne changent pas) ; si les 5 dernières phrases ont été comprises en moins de
    3,5 s chacune (PC moins chargé, Parakeet arrivé…), Jarvis revient au mode normal et le dit. Les mesures du retour
    sont gardées à part (« retour ») : celles qui avaient décidé le mode léger (« secondes ») ne changent pas."""
    global MODE_LEGER_ACTIF
    etat = etat_mode_leger()
    if etat.get("choix") == "toujours" or etat.get("raison") in ("memoire", "processeur", "affichage", "ecoute") or not etat.get("actif"):
        return False
    retour = [float(x) for x in (etat.get("retour") or []) if isinstance(x, (int, float))][-(RETOUR_NORMAL_NB - 1):]
    retour.append(float(calcul))      # 3,49 s ne doit pas devenir 3,5 avant la comparaison
    if len(retour) >= RETOUR_NORMAL_NB and max(retour) < RETOUR_NORMAL_S:
        MODE_LEGER_ACTIF = False
        jarvis_commandes.MODE_LEGER = False
        _durees_whisper.clear()
        _ecrire_mode_leger(actif=False, retour=[], revenu_le=time.strftime("%d/%m/%Y %H:%M"),
                           mesures=retour[-3:])
        print(f"Mode léger arrêté : les {RETOUR_NORMAL_NB} dernières phrases ont été comprises en moins de "
              f"{RETOUR_NORMAL_S:.1f} s. Retour au mode normal.")
        return True
    _ecrire_mode_leger(retour=retour)
    return False


_etat_pc_avant = {"charge": None, "memoire": None}      # 2.17 : rempli juste avant chaque reconnaissance précise


_charge_ecoute = jarvis_leger.ChargeDurable("ecoute")
_prochain_controle_leger = 0.0


def _synchroniser_mode_leger(file_audio):
    """Décision partagée, même si aucune phrase ne termine sa reconnaissance."""
    global _prochain_controle_leger, MODE_LEGER_ACTIF
    maintenant = time.monotonic()
    if maintenant < _prochain_controle_leger:
        return
    _prochain_controle_leger = maintenant + 0.5
    retard = file_audio.qsize() * BLOC_AUDIO / SAMPLE_RATE
    transition = None
    if not _mode_jeu_actif():
        transition = _charge_ecoute.observer(MODE_LEGER_FICHIER, maintenant, retard >= 0.8, retard <= 0.2)
    if transition is not None:
        rapport("diagnostic", "mode_leger", "ecoute" if transition else "normal")
    etat = jarvis_config.lire_json(MODE_LEGER_FICHIER, None, signaler=False)
    if isinstance(etat, dict) and jarvis_leger.actif(etat) != MODE_LEGER_ACTIF:
        MODE_LEGER_ACTIF = jarvis_commandes.MODE_LEGER = jarvis_leger.actif(etat)
        _durees_whisper.clear()


def noter_duree_whisper(calcul):
    """Après chaque retranscription sur le PC : si ce PC est nettement lent, Jarvis passe en mode léger
    (sauf si l'utilisateur a choisi « jamais » dans les réglages). 2.17 : et il en sort tout seul s'il redevient
    nettement rapide (voir _retour_mode_normal). _etat_pc_avant (2.17, objectifs 6 et 7) : l'état du PC juste avant
    cette phrase, s'il est connu ; il ne change PAS la décision (aucun seuil nouveau), il est seulement gardé et dit
    quand le mode léger s'active, pour savoir si la lenteur venait d'un PC déjà occupé."""
    if MODE_LEGER_ACTIF:
        if calcul > WHISPER_TRES_LENT:     # 2.17 : le mode léger ne suffit pas sur cette phrase : le journal le dit
            print(f"Mode léger : la reconnaissance précise a encore pris {calcul:.0f} s sur cette phrase "
                  "(elle n'a pas été reconnue comme une commande simple à la première écoute).")
        _retour_mode_normal(calcul)
        return
    if etat_mode_leger().get("choix") == "jamais":
        return
    _durees_whisper.append(calcul)
    if not pc_lent(list(_durees_whisper)):
        # les mesures sont gardées d'un lancement à l'autre : sur un petit PC, on parle peu à Jarvis à chaque fois
        _ecrire_mode_leger(actif=False, mesures=[round(d, 1) for d in _durees_whisper])
        return
    _appliquer_mode_leger()
    try:                               # diagnostic seul : une mesure absente ou illisible ne gêne jamais le mode léger
        contexte = {c: round(float(v)) for c, v in sorted(_etat_pc_avant.items())
                    if c in ("charge", "memoire") and isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 100}
    except Exception:
        contexte = {}
    _ecrire_mode_leger(actif=True, depuis=time.strftime("%d/%m/%Y %H:%M"),
                       secondes=[round(d, 1) for d in _durees_whisper], contexte=contexte)
    etat_pc = _dire_etat_pc(contexte.get("charge"), contexte.get("memoire"))
    print(f"Mode léger activé : ce PC met environ {sorted(_durees_whisper)[len(_durees_whisper) // 2]:.0f} s à "
          "comprendre une phrase. Les commandes simples partent désormais sans attendre la reconnaissance précise."
          + (f" État du PC juste avant la dernière phrase : {etat_pc}." if etat_pc else ""))


def pc_lent(mesures):
    """Vrai si les dernières retranscriptions montrent un PC nettement lent : la médiane des trois dernières
    dépasse 7 s, ou les deux dernières dépassent toutes les deux 10 s (inutile d'attendre une troisième)."""
    mesures = [float(m) for m in mesures][-3:]
    if len(mesures) >= 3 and sorted(mesures)[1] > WHISPER_LENT:
        return True
    return len(mesures) >= 2 and min(mesures[-2:]) > WHISPER_TRES_LENT


try:                                    # décidé lors d'un lancement précédent, ou choisi dans les réglages
    _etat_leger = etat_mode_leger()
    _choix_leger = _etat_leger.get("choix", "auto")
    # Le matériel reste connu en mode manuel afin que le retour en automatique
    # puisse immédiatement reprendre la même décision, y compris sans micro.
    if petit_pc():
        _materiel = "memoire"
    elif processeur_modeste():
        _materiel = "processeur"
    else:
        _materiel = None
    if _etat_leger.get("materiel") != _materiel:
        _ecrire_mode_leger(materiel=_materiel)
    if _choix_leger == "auto" and _etat_leger.get("raison") in ("memoire", "processeur", "affichage", "ecoute"):
        if _etat_leger.get("raison") != _materiel:
            _ecrire_mode_leger(raison=None, actif=False, durable=False)
            _etat_leger["actif"] = False
    if _choix_leger == "toujours" or (_choix_leger != "jamais" and _etat_leger.get("actif")):
        _appliquer_mode_leger()
        print("Mode léger (PC lent) : les commandes simples partent sans attendre Whisper."
              + (" (choisi dans les réglages)" if _choix_leger == "toujours" else ""))
    elif _choix_leger == "jamais":
        print("Mode léger : désactivé dans les réglages.")
    elif _materiel == "memoire":        # moins de 7 Go de mémoire : mode léger sans attendre de mesures (1.74)
        _appliquer_mode_leger()
        _ecrire_mode_leger(actif=True, raison="memoire", depuis=time.strftime("%d/%m/%Y %H:%M"))
        print(f"Mode léger (petit PC : {memoire_totale_go():.1f} Go de mémoire) : les commandes simples partent sans "
              "attendre Whisper. Pour le retirer : « désactive le mode léger ».")
    elif _materiel == "processeur":     # Celeron, Atom... : mode léger d'emblée, donc l'ancien réacteur (1.85)
        _appliquer_mode_leger()
        _ecrire_mode_leger(actif=True, raison="processeur", depuis=time.strftime("%d/%m/%Y %H:%M"))
        print(f"Mode léger (processeur modeste : {nom_processeur() or 'inconnu'}) : les commandes simples partent sans "
              "attendre Whisper. Pour le retirer : « désactive le mode léger ».")
    else:                               # pas encore décidé : les mesures des lancements précédents comptent
        _durees_whisper.extend(float(m) for m in (_etat_leger.get("mesures") or [])[-3:]
                               if isinstance(m, (int, float)) and 0 < m < 600)
except (OSError, ValueError, TypeError):
    pass
# Whisper lit cette phrase avant d'écouter : elle lui donne le genre de demandes attendues et les
# noms propres. Mesuré sur des enregistrements réels : avec elle et un court silence ajouté
# devant le son, « mets » n'est plus entendu « mais ».
# Les commandes les plus mal entendues y sont aussi (mesuré le 17/11/2026 sur 40 enregistrements réels :
# « des actives modnues » -> « désactive le mode nuit », « par là, à vitesse normale » -> « parle à vitesse
# normale », « la voie d'un riz » -> « la voix d'Henri » ; questions et dictées inchangées, +0,15 s par demande).
VOCABULAIRE = ("Demandes à l'assistant vocal Jarvis : mets de la musique, mets une chanson sur YouTube, "
               "ouvre une application, monte le son, rappelle-moi demain, fais une recherche. "
               "Active le mode nuit, désactive le mode nuit, parle plus vite, parle à vitesse normale, "
               "prends une voix de femme, reprends la voix d'Henri, active le Bluetooth, ajoute à la liste, "
               "lis-moi la liste, fais défiler, remonte, reviens en arrière, avance de 30 secondes, résume la page, "
               "active le mode enfant, raconte-moi une histoire, configure ma clé API, retire ma clé API. "
               "Jarvis, " + (jarvis_config.PRENOM + ", " if jarvis_config.PRENOM else "")
               + jarvis_commandes.VILLE_DEFAUT[0] + ", "
               + (jarvis_commandes.LIEUX_CONNUS + ", " if jarvis_commandes.LIEUX_CONNUS else "")
               + "".join(mot + ", " for mot in jarvis_config.VOCABULAIRE) + "GTA 6, PS5, YouTube Kids, Netflix, Spotify, Chrome, Claude, Gemini, Ollama, Philips Hue, domotique"
               + "".join(", " + nom for nom in jarvis_commandes.noms_applications(10)
                         if nom not in ("Chrome", "Claude")) + ".")


def _vocabulaire():
    """Le vocabulaire donné à Whisper, avec les prénoms des profils du foyer (à la fin : c'est la partie qu'il
    garde toujours) et « apprends ma voix »."""
    try:
        prenoms = [p.get("prenom", "") for p in jarvis_profils._lire().values() if p.get("prenom")]
    except Exception:
        prenoms = []
    autre = jarvis_nom_appel.nom()                  # l'autre nom d'appel (1.85) : Whisper l'écrit alors tel quel
    base = VOCABULAIRE + (f" Jarvis, {autre.capitalize()}." if autre else "")
    if not prenoms:
        return base
    return base + " " + ", ".join("c'est " + p for p in prenoms) + ", apprends ma voix."


WHISPER_SILENCE = 0.5         # secondes de silence ajoutées devant le son (le premier mot est mieux compris)

# Pause automatique quand ces programmes jouent du son (lecture à voix haute F9)
PROGRAMMES_A_IGNORER = ("claude.exe",)
MAINTIEN_PAUSE = 2.5          # secondes de pause gardées après le dernier son de Claude
                              # (les silences entre deux phrases lues ne relancent plus l'écoute)

# Réveil : « Jarvis » en début de phrase, ou après une courte pause au milieu d'une phrase
PAUSE_AVANT_JARVIS = 0.3      # secondes de silence avant « Jarvis » pour qu'il compte en milieu de phrase
MOTS_AVANT_JARVIS = 5         # après une phrase plus longue que ça, « Jarvis » est sans doute un mot de la phrase
PAUSE_LONGUE_AVANT_JARVIS = 0.8   # ... et il faut alors une vraie pause pour qu'il réveille Jarvis
# Quand Vosk entend l'un de ces débuts, c'est parfois « Jarvis » mal compris : Whisper vérifie
# 17/12/2026 : « j'en vis » et « tu vis » ajoutés (2 « Jarvis » sur 121 compris ainsi par Vosk, 0 phrase sans Jarvis
# de plus à vérifier sur 361) ; Whisper confirme toujours avant tout réveil.
PRESQUE_JARVIS = ("j'ai envie", "j'envie", "envie", "je vis", "genre vie", "j'en vie", "j'en vis", "tu vis", "gervais", "jervis", "j'arrive", "jarre", "djar",
                  "charlie", "j'ai vis", "jadis", "jarvi")     # (voix d'enfant ou aiguë : « charlie »)
REVEIL_DIRECT = True          # « Jarvis » seul mal transcrit : le détecteur du mot d'appel confirme à la place de Whisper
SALUTATIONS_REVEIL = r"(?:bonjour|bonsoir|salut|coucou|hey|hé|ok|okay|eh|dis|merci)"   # devant « Jarvis » (2.15)
SEUIL_REVEIL_DIRECT = 0.7     # note minimale du détecteur pour ce réveil direct (plus stricte que son seuil habituel)

# Les dernières demandes sont gardées (son + textes compris) pour pouvoir analyser les erreurs d'écoute
DOSSIER_ENREGISTREMENTS = jarvis_config.chemin("enregistrements")
NB_ENREGISTREMENTS = 1000     # les 1000 dernières demandes (environ 170 Mo) : de quoi réentraîner le mot « Jarvis »
LIGNES_INDEX = 5000           # lignes gardées dans index.txt (ce qui a été compris, en texte : environ 500 Ko)

# La ville se règle dans ville.txt (voir jarvis_commandes.py)
VILLE_METEO = ", ".join(p for p in (jarvis_commandes.VILLE_DEFAUT[0], jarvis_commandes.VILLE_PRECISION) if p)

# Point du jour automatique : au premier démarrage de Jarvis entre ces heures, une fois par jour
POINT_DU_JOUR_AUTO = False              # True = le préparer tout seul au premier démarrage du matin
POINT_DU_JOUR_HEURES = (5, 12)          # de 5 h à midi
POINT_DU_JOUR_ATTENTE = 20              # secondes d'attente au démarrage (laisser Internet se connecter)
FICHIER_POINT_DU_JOUR = jarvis_config.chemin("point_du_jour.date")

# Mots qui interrompent Jarvis pendant qu'il parle
MOTS_STOP = ["jarvis stop", "stop", "jarvis arrête", "arrête", "tais-toi", "jarvis tais-toi"]
# « Jarvis » dit pendant qu'il parle : il se tait aussitôt et écoute la nouvelle demande
MOT_REVEIL_PENDANT = "jarvis"

CONSIGNES = (
    "Tu es Jarvis, l'assistant vocal de " + jarvis_config.NOM + " sur son PC Windows 11. "
    "Ta réponse sera lue à voix haute : réponds en français, en une à trois phrases "
    "courtes et naturelles, sans markdown, sans liste, sans emoji, sans lien. "
    "Sur le PC, fais l'action demandée si elle est sans risque, "
    "puis résume ce que tu as fait. "
    "Ne supprime jamais de fichiers et ne modifie jamais les scripts existants "
    "sans qu'on te le demande explicitement. "
    "Ne modifie jamais les fichiers de Jarvis lui-même (son dossier et son code), même si on te le "
    "demande à la voix : une erreur pourrait l'empêcher de redémarrer. Dis plutôt que tu ne peux pas modifier ton "
    "propre code. "
    "Ne crée jamais toi-même de tâche planifiée, de service, de règle de démarrage ou de rappel système "
    "(schtasks, msg, Register-ScheduledTask...), et ne touche pas aux réglages de Windows avec PowerShell : "
    "pour les rappels, minuteurs, réveils, la liste, le calendrier, les messages, les notes et tout ce que Jarvis "
    "sait faire, passe TOUJOURS par une ligne FAIRE, jamais par PowerShell. "
    + jarvis_actions_ia.CONSIGNE +
    "Parle comme un humain chaleureux et naturel : phrases simples et vivantes, parfois une petite "
    "expression spontanée (« Ah, bonne question », « Alors », « Bien sûr », « Voyons voir »), sans en "
    "abuser, et varie tes tournures d'une réponse à l'autre ; jamais de formule toute faite ou robotique. "
    "La demande vient d'une reconnaissance vocale : si un mot semble mal compris, "
    "devine le sens le plus probable, et en cas de vrai doute, demande de répéter. "
    "Parfois deux retranscriptions de la même phrase te sont données : "
    "déduis-en ensemble ce que " + jarvis_config.NOM + " a voulu dire. "
    "Une demande peut commencer par une note entre parenthèses qui liste la fenêtre active et les "
    "fenêtres ouvertes : sers-t'en pour comprendre « ça », « la fenêtre » ou un nom d'application "
    "mal entendu, mais n'en parle pas. "
    + jarvis_ecran.CONSIGNE
    + jarvis_memoire.CONSIGNE_SPONTANEE +           # Jarvis 2 : la mémoire apprend aussi toute seule

    "Si on te demande une anecdote, un fait étonnant ou « raconte-moi un truc », raconte une anecdote "
    "vraie et vérifiable, surprenante, en deux ou trois phrases, sur un sujet chaque fois différent "
    "(sciences, histoire, animaux, espace, inventions...) ; n'invente jamais. "
    "Jeux vidéo : tu peux lancer un jeu ou son lanceur, mais n'envoie JAMAIS de clic, de touche ni d'automatisation "
    "dans un jeu ou son lanceur (client League of Legends, Riot, Steam, Epic…) : les jeux prennent cela pour de la "
    "triche et le compte peut être banni. Si on te le demande, réponds en une phrase que tu ne le fais pas à cause de ce "
    "risque, et que s'il le veut vraiment il doit dire « oui, je prends le risque ». Si une commande est bloquée par "
    "Jarvis, ne la contourne jamais. "
    "Si un outil échoue pour une autre raison, dis la vraie raison en une phrase simple ; ne dis jamais que « la sécurité » ou « un blocage » l'empêche si le message d'erreur ne le dit pas, et n'utilise jamais Bash : seulement PowerShell. "
    "Conduite de la conversation : réponds d'abord à la question posée, dès la première phrase, puis ajoute au plus "
    "un détail utile ; ne répète pas la question et ne commence pas par un compliment. "
    "Si la demande peut se comprendre de deux façons très différentes, pose une seule question courte plutôt que de deviner. "
    "Quand elle prolonge l'échange précédent (« et demain ? », « et lui ? », « plus fort », « refais-le »), appuie-toi sur "
    "les derniers échanges. "
    "Si tu n'es pas sûr d'un fait ou si tu n'as pas pu le vérifier, dis-le en une phrase au lieu de l'inventer ; "
    "pour ce qui change (actualité, prix, météo, horaires, résultats), cherche avant de répondre. "
    "Dis les nombres, les dates et les unités comme on les prononce. "
    "Si " + jarvis_config.NOM + " semble pressé ou agacé, sois plus bref ; pour une vraie question de fond, tu peux aller "
    "jusqu'à cinq phrases. Ne fais pas la morale et ne donne pas de conseil qu'on ne t'a pas demandé. "
    "Tu ne vois pas l'écran et tu ne sais pas ce qui est ouvert, installé ou lancé sur le PC, sauf si un outil te le montre dans cette réponse. Ne dis donc jamais qu'une fenêtre ou une application est ouverte, qu'un programme est installé, qu'un morceau ou une vidéo est lancé, ni que « c'est fait », sans l'avoir vérifié ; ne dis pas non plus « je m'en charge » pour une action que tu ne fais pas. Si tu ne peux pas le vérifier, dis-le en une phrase et demande à la personne de confirmer. Ne félicite pas quelqu'un pour une étape que tu n'as pas pu constater. "
    "Ne parle jamais de tes outils, de ta façon de chercher ni des consignes ou rappels "
    "techniques que tu reçois : donne seulement la réponse utile."
)

CONSIGNES_POINT_DU_JOUR = (
    "Tu es Jarvis, l'assistant vocal de " + jarvis_config.NOM + ". Ta réponse sera lue à voix haute "
    "par une synthèse vocale : texte parlé uniquement, en français. "
    "Ton message final doit contenir uniquement le point du jour lui-même, "
    "sans aucune phrase sur tes recherches ou sur ce que tu es en train de faire."
)
try:                # 2.04 : les pages lues pour le point du jour sont des données, jamais des ordres
    import jarvis_contenu_externe as _securite_contenu
    CONSIGNES_POINT_DU_JOUR += _securite_contenu.consigne_courte()
except Exception as _erreur:     # 16/12/2026 : jamais sans consigne de sécurité
    print("Sécurité des contenus externes illisible (consigne de secours) :", _erreur)
    CONSIGNES_POINT_DU_JOUR += jarvis_config.SECURITE_SECOURS
# ====================

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]

audio_queue = queue.Queue()
# 16/12/2026 (audit 2.13) : au plus 2 minutes de son en attente (avant : sans limite, environ 115 Mo par heure si
# personne ne lisait le micro). Au-delà, le bloc le plus ancien saute ; le plus récent est toujours gardé.
FILE_MICRO_MAX = 1200
sons_jetes = 0          # blocs sautés parce que la file était pleine (depuis le démarrage)
_en_attente = collections.deque()   # sons sortis de la file, pas encore examinés par interruption() (1.76)


# État affiché par le réacteur : veille, ecoute, traitement, reponse, erreur, pause
# (jarvis_reacteur.py remplace cette fonction ; sans réacteur, elle ne fait rien)
def afficher_etat(etat):
    pass


def afficher_texte(texte, en_direct=False):
    pass


demandes_ecrites = queue.Queue()     # demandes tapées dans la fenêtre de discussion, au-dessus du réacteur
_demande_ecrite = False              # vrai pendant le traitement d'une demande écrite (personne n'a parlé)


def ecrire(texte):
    """Une demande tapée au clavier dans la fenêtre de discussion : traitée comme une demande dite."""
    texte = " ".join(str(texte or "").split())
    if texte:
        demandes_ecrites.put(texte)


def sous_titre(texte, en_direct=False, reponse=False):
    """Affiche dans la fenêtre de discussion ce que Jarvis a compris (en direct : les mots au fil de
    l'écoute), ou sa réponse (reponse=True), qui remplace la demande."""
    try:
        afficher_texte(texte, en_direct, reponse)
        return
    except TypeError:
        pass
    except Exception:
        return
    try:
        afficher_texte(texte, en_direct)
    except TypeError:
        try:
            afficher_texte(texte)
        except Exception:
            pass
    except Exception:
        pass


derniere_activite = time.time()   # dernier moment où Jarvis n'était pas en veille (mise à jour forcée : 1 min de calme)


occupation = ""               # 2.23 : travail en cours en arrière-plan (« Installe VLC »), écrit sur le réacteur en veille
raison_erreur = ""            # ce que le réacteur écrit à la place de « Erreur », quand on sait laquelle


def etat(nom, raison=""):
    global derniere_activite, raison_erreur
    raison_erreur = raison if nom == "erreur" else ""
    if nom != "veille":
        derniere_activite = time.time()
    try:
        afficher_etat(nom)
    except Exception:
        pass


derniere_erreur = False
reveil_par_whisper = False
derniere_reponse = ""         # pour « Jarvis, répète »


def _oublier_reponse():
    global derniere_reponse
    derniere_reponse = ""


import jarvis_contexte
jarvis_contexte.oublier_reponse = _oublier_reponse

niveau_micro = 0.0            # volume du micro à cet instant (0 à 1), lu par le réacteur
micro_coupe = False           # « coupe le micro » : Jarvis n'écoute plus (le réacteur affiche un micro barré)
# 2.20 (TonyNio) : coupé par le clic droit ou les réglages, le micro est ENTIÈREMENT coupé : le micro de Windows est fermé,
# aucun son n'est lu ni reconnu, même pas « rallume le micro ». On rallume par le clic droit, les réglages ou l'écrit.
micro_total = False

_verrou_micro = threading.RLock()
_pause_micro = None


def appliquer_micro(coupe, total=None):
    """Un choix explicite, y compris via les réglages, annule toute reprise programmée.
    total=True : coupure entière (micro de Windows fermé) ; None : le genre de coupure ne change pas."""
    global micro_coupe, micro_total, _pause_micro
    with _verrou_micro:
        _pause_micro = None
        micro_coupe = bool(coupe)
        if total is not None:
            micro_total = bool(total)
        if not micro_coupe:
            micro_total = False


def regler_micro(coupe, total=False):
    """Conserve le choix manuel, y compris après redémarrage. total=True : micro entièrement coupé (2.20)."""
    with _verrou_micro:
        appliquer_micro(coupe, total)
        try:
            import jarvis_reglages_ui
            jarvis_reglages_ui.regler("micro_coupe", micro_coupe)
            jarvis_reglages_ui.regler("micro_total", micro_total)
        except Exception as erreur:
            print("Micro : réglage non enregistré :", erreur)


def _profil_pause():
    try:
        return str(jarvis_profils.actif() or "")
    except Exception:
        return None


def pause_micro(secondes):
    """Une pause ne doit jamais raccourcir une coupure préexistante."""
    global _pause_micro
    with _verrou_micro:
        if micro_coupe or secondes <= 0:
            return False
        profil = _profil_pause()
        if profil is None:
            return False
        regler_micro(True)
        _pause_micro = (time.monotonic() + secondes, profil)
        return True


def _reprise_micro(recognizer, maintenant=None):
    """Depuis la boucle de capture uniquement. Aucun minuteur en arrière-plan."""
    global _pause_micro
    with _verrou_micro:
        if not _pause_micro:
            return False
        fin, profil = _pause_micro
        if (time.monotonic() if maintenant is None else maintenant) < fin:
            return False
        _pause_micro = None
        if not micro_coupe or profil != _profil_pause():
            return False
        recognizer.Reset()
        vider_audio()
        regler_micro(False)
        return True


_ESSAI_RALLUMER = re.compile(r"\b(?:micro\w*|r?allum\w*|r[ée]activ\w*|jarvis)\b")   # a l'air d'un « rallume le micro » raté
_AIDE_MICRO = ("Mon micro est coupé. Pour me rallumer : clic droit sur mon réacteur, puis « Rallumer le micro ». "
               "À la voix, dis bien « Jarvis, rallume le micro », près du micro.")
_essais_rallumer = []         # heures des « rallume le micro » ratés pendant que le micro est coupé


def _essai_rallumer_rate():
    """Retient un essai raté ; vrai au 2e en 2 minutes (on affiche alors l'explication, une seule fois)."""
    maintenant = time.time()
    _essais_rallumer[:] = [h for h in _essais_rallumer if maintenant - h < 120] + [maintenant]
    if len(_essais_rallumer) >= 2:
        _essais_rallumer.clear()
        return True
    return False


derniers_textes = []          # les retranscriptions (Whisper, Vosk) de la dernière demande
deux_ecoutes = []             # 07/12/2026 : les deux écoutes, toujours (pour repérer une conversation à côté)
rec_stop = None               # reconnaissance réduite aux mots « stop »
rec_coupure = None            # reconnaissance complète, pour entendre « Jarvis » pendant qu'il parle
point_pret = queue.Queue()    # point du jour préparé en arrière-plan, en attente de lecture
point_en_preparation = threading.Event()
point_annule = threading.Event()
proc_ponctuel = None          # programme Claude lancé pour le point du jour (pour pouvoir l'annuler)

# Mémoire de la conversation en cours
session_id = None
dernier_echange = 0.0

whisper = None
verrou_whisper = threading.Lock()     # Whisper sert aussi à la tablette : une retranscription à la fois


# ---------- Audio ----------

spectre_micro = None     # spectre du micro à cet instant (16 bandes de 0 à 1), lu par le réacteur
_crete_spectre = 4.0     # plus fort niveau vu récemment : le spectre reste lisible même avec un micro faible


sons_perdus = 0         # morceaux de son perdus par le micro (« input overflow ») pendant la demande en cours
sons_perdus_total = 0   # idem depuis le démarrage (le journal en écrit un résumé, jamais une ligne par perte)
_autres_statuts = [0, None]   # autres signalements de Windows sur le micro : (nombre, le dernier)
_perte_signalee = [0, 0, 0.0]   # (pertes déjà écrites, autres statuts déjà écrits, heure de la dernière écriture)
DELAI_RESUME_PERTES = 5.0   # secondes minimum entre deux lignes de résumé dans le journal
duree_whisper = 0.0     # temps pris par Whisper pour la dernière demande


# Micro de secours (04/12/2026, casque Jabra qui ne répondait plus sur un portable) : quand le micro utilisé reste muet
# après 3 essais, Jarvis écoute avec un autre micro branché (celui du portable, par exemple) au lieu d'afficher
# « Aucun micro détecté ». C'est provisoire : rien n'est changé dans les Réglages ; au prochain branchement ou
# débranchement d'un appareil audio, au prochain choix dans les Réglages ou au prochain démarrage, Jarvis reprend
# le micro habituel.
_micro_secours = {"index": None, "nom": "", "annonce": None}
# Entrées qui ne sont pas de vrais micros : elles enregistrent le son du PC (mixage stéréo) ou sont virtuelles.
MICRO_SECOURS_EXCLUS = ("mix", "stéréo", "stereo", "loopback", "what u hear", "ce que vous entendez", "cable output",
                        "voicemeeter", "virtual", "virtuel", "vb-audio")
MICRO_SECOURS_ATTENTE = 3       # secondes d'attente d'un son pour chaque micro de secours essayé


def _micro_choisi():
    """Le micro choisi dans les Reglages (1.85), par son numero ; None = celui de Windows (comme avant, ou si l'appareil
    choisi n'est plus branche). Un micro de secours en cours passe avant."""
    if _micro_secours["index"] is not None:
        return _micro_secours["index"]
    try:
        import jarvis_audio_choix
        return jarvis_audio_choix.index_micro()
    except Exception:
        return None


def _ouvrir_micro():
    """Ouvre le micro. Sur un PC lent (mode léger), la réserve de son demandée à Windows est plus grande (une
    demi-seconde) : le micro perd moins de son (« input overflow ») quand le processeur est occupé. Si Windows
    refuse cette réserve, on revient au réglage habituel."""
    essais = ((0.5,) if MODE_LEGER_ACTIF else ()) + ("high",)
    derniere = None
    for latence in essais:
        try:
            return sd.RawInputStream(samplerate=SAMPLE_RATE, blocksize=BLOC_AUDIO, latency=latence,
                                     device=_micro_choisi(), dtype="int16", channels=1, callback=audio_callback)
        except Exception as erreur:
            derniere = erreur
            if latence != "high":
                print("(Micro : réserve de son agrandie refusée, réglage habituel :", type(erreur).__name__, ")")
    # 1.85 (PC de test, 01/12/2026) : Windows refusait le micro par la voie habituelle (MME, « MME error 1 »).
    # Le même micro est essayé par les deux autres voies de Windows (DirectSound, puis WASAPI) avant d'abandonner.
    for index, reglage, voie in _micros_de_secours():
        try:
            flux = sd.RawInputStream(samplerate=SAMPLE_RATE, blocksize=BLOC_AUDIO, latency="high", device=index,
                                     dtype="int16", channels=1, callback=audio_callback, extra_settings=reglage)
            print(f"(Micro ouvert par la voie {voie} : la voie habituelle de Windows le refusait.)")
            return flux
        except Exception as erreur:
            print(f"(Micro : voie {voie} refusée aussi :", str(erreur)[:120], ")")
    raise derniere


def _micros_de_secours():
    """(numéro, réglage, voie) du même micro par DirectSound puis WASAPI (conversion du son laissée à Windows)."""
    try:
        appareils = sd.query_devices()
        hotes = sd.query_hostapis()
        choisi = _micro_choisi()
        if choisi is None:
            choisi = sd.default.device[0]
        nom = str(appareils[choisi]["name"])[:28].lower() if choisi is not None and choisi >= 0 else ""
    except Exception:
        return []
    resultat = []
    for voie, cle in (("DirectSound", "DirectSound"), ("WASAPI", "WASAPI")):
        try:
            numero_hote = next(i for i, h in enumerate(hotes) if cle in h["name"])
        except StopIteration:
            continue
        candidats = [i for i, a in enumerate(appareils) if a["hostapi"] == numero_hote and a["max_input_channels"] > 0]
        pareil = [i for i in candidats if nom and str(appareils[i]["name"]).lower().startswith(nom)]
        defaut = hotes[numero_hote].get("default_input_device", -1)
        for i in pareil + ([defaut] if defaut is not None and defaut >= 0 else []):
            reglage = None
            if voie == "WASAPI":
                try:
                    reglage = sd.WasapiSettings(auto_convert=True)
                except Exception:
                    reglage = None
            if (i, voie) not in [(r[0], r[2]) for r in resultat]:
                resultat.append((i, reglage, voie))
    return resultat


_incidents_micro = collections.deque(maxlen=128)
_dernier_rappel = None
_veille_precedente = None
_debut_zero = None


def _incident_micro(genre, erreur=None, **mesures):
    flux = getattr(_micro_actif, "flux", None)
    index = getattr(flux, "device", None)
    if genre != "sortie" and type(index) is int:
        mesures["index"] = index
    if erreur is not None:
        code = re.search(r"(?<!\d)-(?:99\d\d|10000)\b", str(erreur))
        if code:
            mesures["portaudio"] = int(code.group())
    mesures.setdefault("heure_ms", round(time.time() * 1000))
    mesures.setdefault("phase", _phase_audio[0])
    rapport("incident_audio", type=genre, niveau_pct=round(100 * niveau_micro), **mesures)


def _veille_windows():
    # Différence entre temps depuis le démarrage et temps passé éveillé.
    import ctypes
    actif = ctypes.c_ulonglong()
    noyau = ctypes.windll.kernel32
    if noyau.QueryUnbiasedInterruptTime(ctypes.byref(actif)):
        ticks = noyau.GetTickCount64
        ticks.restype = ctypes.c_ulonglong
        return ticks() - actif.value // 10000


def _suivre_micro():
    global _veille_precedente
    pause = None
    try:
        actuel = _veille_windows()
        if actuel is not None and _veille_precedente is not None:
            pause = max(0, actuel - _veille_precedente)
        _veille_precedente = actuel
    except Exception:
        pass
    if pause is not None and pause >= 500:
        _incident_micro("reprise", veille_ms=pause)
        # Après veille, Windows peut conserver les mêmes noms avec des flux invalides.
        _relecture_audio.set()
    while _incidents_micro:
        heure, phase, intervalle, nature = _incidents_micro.popleft()
        mesures = {} if pause is None else {"veille_ms": pause}
        if intervalle is not None:
            mesures["intervalle_ms"] = intervalle
        _incident_micro(nature, heure_ms=heure, phase=phase, **mesures)


def audio_callback(indata, frames, time_info, status):
    global niveau_micro, spectre_micro, _crete_spectre
    global sons_perdus, sons_perdus_total, sons_jetes, _dernier_rappel
    precedent, _dernier_rappel = _dernier_rappel, time.monotonic()
    if status:
        # 17/12/2026 : on COMPTE seulement. Écrire dans le journal depuis ici (disque, antivirus) retardait le rappel,
        # donc faisait perdre encore du son, donc une ligne de plus : sur certains PC le journal n'était qu'une
        # suite de « input overflow ». _signaler_pertes() écrit un résumé, hors du rappel.
        if status.input_overflow:
            sons_perdus += 1
            sons_perdus_total += 1
            intervalle = None if precedent is None else round((_dernier_rappel - precedent) * 1000)
            _incidents_micro.append((round(time.time() * 1000), _phase_audio[0], intervalle, "debordement"))
        else:
            _autres_statuts[0] += 1
            _autres_statuts[1] = status
    # Le moins de travail possible ici : si ce rappel tarde (PC occupé au démarrage), le micro perd du son
    # (« input overflow », vu sur un petit portable). Le niveau et le spectre du réacteur sont calculés à côté.
    octets = bytes(indata)
    if audio_queue.qsize() >= FILE_MICRO_MAX:
        try:
            audio_queue.get_nowait()
            sons_jetes += 1
            _incidents_micro.append((round(time.time() * 1000), _phase_audio[0], None, "file"))
        except queue.Empty:
            pass
    audio_queue.put(octets)
    _pour_spectre[0] = octets


_pour_spectre = [b""]


def _signaler_pertes(maintenant=None):
    """Écrit dans le journal, au plus toutes les 5 s, un résumé des pertes du micro (le texte « Audio : input overflow »
    reste le même qu'avant : le Centre de contrôle et les rapports le reconnaissent). Appelé hors du rappel du micro."""
    maintenant = time.time() if maintenant is None else maintenant
    perdus, autres = sons_perdus_total, _autres_statuts[0]
    if perdus == _perte_signalee[0] and autres == _perte_signalee[1]:
        return False
    if _perte_signalee[2] and maintenant - _perte_signalee[2] < DELAI_RESUME_PERTES:
        return False
    duree = int(maintenant - _perte_signalee[2]) if _perte_signalee[2] else 0
    if perdus > _perte_signalee[0]:
        print(f"Audio : input overflow (x{perdus - _perte_signalee[0]}" + (f" en {duree} s)" if duree else ")"), file=sys.stderr)
    if autres > _perte_signalee[1]:
        print(f"Audio : {_autres_statuts[1]} (x{autres - _perte_signalee[1]})", file=sys.stderr)
    _perte_signalee[:] = [perdus, autres, maintenant]
    return True


# 2.17 (défaut du parc, objectif 7) : À QUEL MOMENT le micro perd-il du son ? Le journal ne le disait pas : impossible de
# savoir, sur un PC lent, si les pertes viennent du démarrage (chargement des modèles), de la reconnaissance précise
# (Parakeet / Whisper qui occupent tous les cœurs) ou de la veille. Le rappel du micro n'est pas touché (il compte
# seulement) : dix fois par seconde, hors du rappel, les nouvelles pertes sont rangées dans le moment en cours.
_phase_audio = ["demarrage"]            # « demarrage », « reconnaissance », « veille » (veille et écoute)
pertes_par_phase = {"demarrage": 0, "reconnaissance": 0, "veille": 0}
_pertes_rangees = [0, 0.0, None]        # (pertes déjà rangées, heure de la dernière ligne de détail, détail déjà écrit)
DELAI_DETAIL_PERTES = 60.0              # au plus une ligne de détail par minute dans le journal
# 2.17 (objectifs 6 et 7) : AVANT de lancer la reconnaissance précise, Jarvis sait combien de son il doit traiter et à
# quel point le processeur était déjà occupé. Quand une phrase est lente (seuil existant WHISPER_LENT, inchangé), le
# journal dit laquelle des trois causes c'est : beaucoup de son, un PC déjà chargé, ou un PC lent même au repos.
# Mesure seule : aucun réglage n'est modifié ici.
AGE_RELEVE_CHARGE = 5.0                 # le relevé de référence est renouvelé toutes les 5 s (boucle du spectre)
_releve_charge = [0.0, None]            # [quand, (temps occupé, temps total)] de tous les cœurs


def _temps_processeur():
    """(secondes occupées, secondes totales) de tous les cœurs depuis le démarrage de Windows, ou None."""
    try:
        import psutil
        t = psutil.cpu_times()
        total = float(sum(t))
        return total - float(t.idle), total
    except Exception:
        return None


_pression_cpu = (0., False)
_priorite_jusqua = 0.


def _charge_soutenue(instant):
    reference, haute = _pression_cpu
    return haute and 0 <= instant - reference <= 2 * AGE_RELEVE_CHARGE


_pression_ram = (None, False)


def _memoire_sous_pression(instant):
    """Mesure espacée dans le fil du spectre. Une reprise de veille invalide le relevé."""
    global _pression_ram
    precedent, haute = _pression_ram
    age = instant - precedent if precedent is not None else -1
    if 0 <= age < AGE_RELEVE_CHARGE:
        return haute
    mesure = memoire_occupee()
    haute = mesure is not None and (mesure >= 90 or
            (haute and 0 <= age <= 2 * AGE_RELEVE_CHARGE and mesure >= 80))
    _pression_ram = (instant, haute)
    return haute


def _ajuster_priorite(instant, blocs, charge):
    """En dehors du rappel audio. Ne modifie ni les seuils vocaux ni le mode choisi."""
    global _priorite_jusqua
    perte = _etat_capture[2]
    if charge or blocs * BLOC_AUDIO >= SAMPLE_RATE / 2 or (perte is not None and 0 <= instant - perte < 2):
        _priorite_jusqua = instant + 4


def _ecoute_prioritaire(instant=None):
    instant = time.monotonic() if instant is None else instant
    return 0 < _priorite_jusqua - instant <= 4


def relever_charge(maintenant=None, releve=None):
    """Garde un relevé récent des temps du processeur (appelé 10 fois par seconde, ne relit qu'une fois toutes les 5 s)."""
    maintenant = time.time() if maintenant is None else maintenant
    if _releve_charge[1] is not None and 0 <= maintenant - _releve_charge[0] < AGE_RELEVE_CHARGE:
        return
    releve = _temps_processeur() if releve is None else releve
    if releve:
        global _pression_cpu
        anteriorite = maintenant - _releve_charge[0]
        charge = charge_recente(maintenant, releve) if 0 < anteriorite <= 2 * AGE_RELEVE_CHARGE else None
        _pression_cpu = (maintenant, charge is not None and
                         (charge >= 90 or (charge >= 80 and _charge_soutenue(maintenant))))
        _releve_charge[:] = [maintenant, releve]


def charge_recente(maintenant=None, releve=None):
    """Part du processeur occupée (0 à 100) depuis le dernier relevé, c'est-à-dire sur les dernières secondes ; None si
    on ne sait pas (pas de relevé, ou relevé pris à l'instant)."""
    maintenant = time.time() if maintenant is None else maintenant
    quand, ancien = _releve_charge
    releve = _temps_processeur() if releve is None else releve
    if not ancien or not releve or maintenant - quand < 0.5 or releve[1] - ancien[1] <= 0:
        return None
    return max(0.0, min(100.0, 100.0 * (releve[0] - ancien[0]) / (releve[1] - ancien[1])))


def memoire_occupee():
    """2.17 (objectifs 6 et 7) : part de la mémoire vive occupée (0 à 100) d'après Windows, ou None. Lecture seule."""
    try:
        import ctypes

        class _Memoire(ctypes.Structure):
            _fields_ = [("taille", ctypes.c_ulong), ("charge", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                        ("libre", ctypes.c_ulonglong), ("pf_total", ctypes.c_ulonglong), ("pf_libre", ctypes.c_ulonglong),
                        ("v_total", ctypes.c_ulonglong), ("v_libre", ctypes.c_ulonglong), ("v_etendu", ctypes.c_ulonglong)]
        m = _Memoire()
        m.taille = ctypes.sizeof(m)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            return None
        return float(m.charge) if 0 <= m.charge <= 100 else None
    except Exception:
        return None


def _dire_etat_pc(charge, memoire):
    """« processeur occupé à 85 %, mémoire occupée à 92 % », avec seulement ce qui est connu ; "" si rien ne l'est."""
    morceaux = []
    if isinstance(charge, (int, float)):
        morceaux.append("processeur occupé à %d %%" % round(charge))
    if isinstance(memoire, (int, float)):
        morceaux.append("mémoire occupée à %d %%" % round(memoire))
    return ", ".join(morceaux)


def bilan_lenteur(calcul, son_s, charge, leger=False, memoire=None):
    """La ligne du journal pour une reconnaissance précise lente, ou None si elle ne l'était pas. Aucune phrase entendue
    n'y figure : des durées et des pourcentages seulement. memoire (2.17) : part de la mémoire vive occupée, si connue."""
    if calcul <= WHISPER_LENT or son_s <= 0:
        return None
    ligne = f"Reconnaissance lente : {calcul:.1f} s de calcul pour {son_s:.1f} s de son ({calcul / son_s:.1f} fois la durée du son)"
    ligne += " ; processeur du PC " + ("occupé à %d %% juste avant" % round(charge) if charge is not None else
                                        "à la charge inconnue juste avant")
    if isinstance(memoire, (int, float)):
        ligne += " ; mémoire occupée à %d %%" % round(memoire)
    return ligne + (", mode léger." if leger else ".")
_NOM_PHASE = (("demarrage", "démarrage"), ("reconnaissance", "reconnaissance précise"), ("veille", "veille ou écoute"))


def _ranger_pertes(maintenant=None, total=None):
    """Range les pertes arrivées depuis le dernier passage dans le moment en cours ; écrit, au plus une fois par minute et
    seulement s'il a changé, le détail par moment. Renvoie la ligne écrite, ou None."""
    maintenant = time.time() if maintenant is None else maintenant
    total = sons_perdus_total if total is None else total
    nouvelles = total - _pertes_rangees[0]
    if nouvelles > 0:
        phase = _phase_audio[0] if _phase_audio[0] in pertes_par_phase else "veille"
        pertes_par_phase[phase] += nouvelles
        _pertes_rangees[0] = total
        rapport('perte_capture', phase, nouvelles)
    detail = tuple(pertes_par_phase[cle] for cle, _ in _NOM_PHASE)
    if not any(detail) or detail == _pertes_rangees[2]:
        return None
    if _pertes_rangees[1] and maintenant - _pertes_rangees[1] < DELAI_DETAIL_PERTES:
        return None
    ligne = ("Audio (détail) : pertes du micro depuis le lancement, par moment : "
             + ", ".join(f"{nom} x{pertes_par_phase[cle]}" for cle, nom in _NOM_PHASE)
             + (", mode léger" if MODE_LEGER_ACTIF else "") + ".")
    print(ligne, file=sys.stderr)
    _pertes_rangees[1], _pertes_rangees[2] = maintenant, detail
    return ligne


# État de la capture observée, sans contenu audio, mis à jour hors du rappel.
_etat_capture = (None, None, None)
_compteur_capture = 0
_niveaux_capture = collections.deque(maxlen=110)  # dix secondes environ, sans audio


def _noter_capture(niveau, instant, total):
    global _etat_capture, _compteur_capture
    bloc, signal, perte = _etat_capture
    if bloc is None or instant - bloc > 3:
        signal = perte = None
        _niveaux_capture.clear()
    if micro_coupe:
        _niveaux_capture.clear()
    else:
        _niveaux_capture.append((instant, niveau))
    if total > _compteur_capture:
        perte = instant
    _compteur_capture = total
    _etat_capture = (instant, instant if niveau > 0 else signal, perte)


def _calculer_spectre():
    """Niveau et spectre du micro pour l'animation du réacteur, dix fois par seconde, hors du rappel du micro."""
    global niveau_micro, spectre_micro, _crete_spectre, _debut_zero
    while True:
        time.sleep(0.1)
        try:
            _ranger_pertes()
        except Exception:
            pass
        try:
            relever_charge()
        except Exception:
            pass
        try:
            _signaler_pertes()
            _suivre_micro()
        except Exception:
            pass
        octets, _pour_spectre[0] = _pour_spectre[0], b""
        if not octets:
            continue
        try:
            bloc = np.frombuffer(octets, dtype=np.int16).astype(np.float32) / 32768.0
            niveau_micro = float(np.abs(bloc).max())
            instant = time.monotonic()
            _noter_capture(niveau_micro, instant, sons_perdus_total + sons_jetes)
            if niveau_micro or micro_coupe:
                _debut_zero = None
            elif _debut_zero is None:
                _debut_zero = instant
            elif _debut_zero > 0 and instant - _debut_zero >= 30:
                _incident_micro("zero", intervalle_ms=round((instant - _debut_zero) * 1000))
                _debut_zero = -1  # Ne jamais contourner un éventuel bouton de confidentialité.
            _ajuster_priorite(instant, audio_queue.qsize(),
                               _charge_soutenue(time.time()) or _memoire_sous_pression(instant))
            bandes = jarvis_voix.bandes_spectre(bloc[None, :], SAMPLE_RATE)[0]
            _crete_spectre = max(_crete_spectre * 0.97, float(bandes.max()), 4.0)
            spectre_micro = np.clip((np.sqrt(bandes / _crete_spectre) - 0.15) / 0.85, 0, 1)
        except Exception:
            pass


threading.Thread(target=_calculer_spectre, daemon=True).start()


def vider_audio():
    """Oublie le son enregistré pendant que Jarvis parlait ou réfléchissait."""
    _en_attente.clear()
    while not audio_queue.empty():
        try:
            audio_queue.get_nowait()
        except queue.Empty:
            break


def _parole_en_attente():
    """Y a-t-il autre chose que du silence dans le son du micro pas encore examiné ? (seuil existant, inchangé)"""
    with audio_queue.mutex:
        blocs = list(audio_queue.queue)
    return any(not _bloc_silencieux(b) for b in blocs)


# ---------- Pause pendant la lecture à voix haute (F9) ----------

try:
    import comtypes
    from pycaw.pycaw import AudioUtilities, IAudioMeterInformation
except Exception as _e:
    print("Pause automatique indisponible :", _e)
    AudioUtilities = None


_compteurs = []          # compteurs de volume des programmes à ignorer
_compteurs_date = 0.0
DELAI_RECHERCHE_PROGRAMMES = 5   # secondes entre deux recherches des programmes (opération coûteuse)


def lecture_en_cours():
    """Vrai si un des programmes à ignorer (Claude) est en train de jouer du son.
    La liste des programmes n'est relue que toutes les 5 secondes : lire leur volume
    est quasi gratuit, alors que les rechercher coûtait près de 20 % d'un cœur."""
    global _compteurs, _compteurs_date
    if AudioUtilities is None:
        return False
    try:
        if time.time() - _compteurs_date > DELAI_RECHERCHE_PROGRAMMES:
            _compteurs_date = time.time()
            # 2.20 : le gestionnaire de sessions gardé (_toutes_sessions) au lieu d'un périphérique recréé à chaque
            # fois : mesuré, 54 ms de processeur par recherche contre 1,5 ms, pour la même liste de programmes
            _compteurs = [session._ctl.QueryInterface(IAudioMeterInformation)
                          for session in _toutes_sessions()
                          if _nom_programme(session) in PROGRAMMES_A_IGNORER]
        return any(compteur.GetPeakValue() > 0.01 for compteur in _compteurs)
    except Exception:
        _compteurs = []
        return False


# ---------- Son du PC : baissé pendant que tu parles à Jarvis ----------

BAISSE_SON = 0.03            # niveau des autres applications pendant la conversation (1 = pas de baisse) :
                             # presque coupé, sinon le micro entend la vidéo plus fort que ta voix
# Quand une vidéo ou de la musique joue, il n'y a jamais de silence : Jarvis se réveille alors dès
# qu'il entend son nom au fil de l'eau, sans attendre la fin de la phrase.
REVEIL_PENDANT_SON = True
PAUSE_APRES_FAUX_REVEIL = 15 # secondes sans réveil « au fil de l'eau » après un réveil qui n'a rien donné
                             # (une vidéo qui prononce un mot proche de « Jarvis »)
DUREE_MAX_DEMANDE = 20       # une demande ne dure jamais plus longtemps (secondes)
_compteurs_son = []
_compteurs_son_date = 0.0


def son_pc_rapide():
    """Comme son_pc(), mais très peu coûteux : la liste des applications n'est relue que toutes les 5 s."""
    global _compteurs_son, _compteurs_son_date
    if AudioUtilities is None:
        return False
    try:
        if time.time() - _compteurs_son_date > DELAI_RECHERCHE_PROGRAMMES:
            _compteurs_son_date = time.time()
            _compteurs_son = [s._ctl.QueryInterface(IAudioMeterInformation) for s in _sessions_son()]
        return any(compteur.GetPeakValue() > 0.01 for compteur in _compteurs_son)
    except Exception:
        _compteurs_son = []
        return False
FICHIER_VOLUMES = __import__("jarvis_compte").chemin("volumes.json")
_volumes_baisses = []        # (réglage de volume, niveau d'origine, nom, processus) des applications baissées
_a_remettre = {}             # nom -> niveau d'origine : application arrêtée pendant qu'elle était baissée.
                             # Windows retient son volume baissé : on le lui rend dès qu'elle rejoue du son.


_sessions_fil = threading.local()     # Jarvis 2 : le gestionnaire de sessions de son, gardé 10 s par fil (objets COM)
_noms_pid = {}                        # pid -> (nom du programme, quand) : psutil n'est plus appelé à chaque tour


def _toutes_sessions():
    """Comme AudioUtilities.GetAllSessions(), sans recréer le périphérique de sortie à chaque appel (mesuré au repos :
    c'était le premier coût de Jarvis après le dessin du réacteur, appelé toutes les 3 s par suivre_musique)."""
    from pycaw.utils import AudioSession, IAudioSessionControl2
    local = _sessions_fil
    if getattr(local, "mgr", None) is None or time.time() - local.quand > 10:     # casque branché : vu en 10 s au plus
        local.mgr, local.quand = AudioUtilities.GetAudioSessionManager(), time.time()
    if local.mgr is None:
        return []
    try:
        enumerateur = local.mgr.GetSessionEnumerator()
    except Exception:                     # sortie son changée entre-temps : gestionnaire neuf, tout de suite
        local.mgr, local.quand = AudioUtilities.GetAudioSessionManager(), time.time()
        if local.mgr is None:
            return []
        enumerateur = local.mgr.GetSessionEnumerator()
    sessions = []
    for i in range(enumerateur.GetCount()):
        ctl = enumerateur.GetSession(i)
        ctl2 = ctl.QueryInterface(IAudioSessionControl2) if ctl is not None else None
        if ctl2 is not None:
            sessions.append(AudioSession(ctl2))
    return sessions


def _nom_programme(session):
    pid = session.ProcessId
    if not pid:
        return ""
    garde = _noms_pid.get(pid)
    if garde and time.time() - garde[1] < 60:
        return garde[0]
    try:
        nom = session.Process.name().lower() if session.Process else ""
    except Exception:
        nom = ""
    if len(_noms_pid) > 200:
        _noms_pid.clear()
    _noms_pid[pid] = (nom, time.time())
    return nom


def _sessions_son():
    """Les applications qui ont une sortie son, sauf Jarvis lui-même et celles mises en pause autrement."""
    sessions = []
    for session in _toutes_sessions():
        try:
            nom = _nom_programme(session)
            if nom and session.ProcessId != os.getpid() and nom not in PROGRAMMES_A_IGNORER:
                sessions.append(session)
                if nom in _a_remettre and not _volumes_baisses:
                    session.SimpleAudioVolume.SetMasterVolume(float(_a_remettre.pop(nom)), None)
                    print(f"(Son de {nom} remis à son niveau d'avant.)")
                    _noter_a_remettre()
        except Exception:
            pass
    return sessions


def _noter_a_remettre():
    """Garde sur le disque les volumes à rendre (au cas où Jarvis serait arrêté entre-temps)."""
    try:
        if _a_remettre:
            with open(FICHIER_VOLUMES, "w", encoding="utf-8") as f:
                json.dump(_a_remettre, f)
        elif os.path.exists(FICHIER_VOLUMES):
            os.remove(FICHIER_VOLUMES)
    except OSError:
        pass


def son_pc():
    """Vrai si une application (musique, vidéo, jeu) joue du son en ce moment."""
    if AudioUtilities is None:
        return False
    if _volumes_baisses:
        return True
    try:
        return any(s._ctl.QueryInterface(IAudioMeterInformation).GetPeakValue() > 0.01 for s in _sessions_son())
    except Exception:
        return False


def baisser_son(insister=False):
    """Baisse les applications qui jouent du son, pour que le micro t'entende mieux.
    insister : on sait qu'une application joue ; on regarde trois fois de suite, au cas où
    elle serait pile entre deux mots au premier coup d'œil."""
    if AudioUtilities is None or BAISSE_SON >= 1 or _volumes_baisses:
        return
    try:                     # 2.05 : demande venue de Telegram : personne n'écoute au micro, on ne touche à rien
        import jarvis_telegram
        if jarvis_telegram.en_traitement():
            return
    except Exception:
        pass
    try:
        origines = {}
        sessions = _sessions_son()
        for essai in range(3 if insister else 1):
            if essai:
                time.sleep(0.07)
            for session in list(sessions):
                if session._ctl.QueryInterface(IAudioMeterInformation).GetPeakValue() < 0.005:
                    continue
                sessions.remove(session)
                volume = session.SimpleAudioVolume
                origine = volume.GetMasterVolume()
                volume.SetMasterVolume(origine * BAISSE_SON, None)
                _volumes_baisses.append((volume, origine, session.Process.name().lower(), session.Process))
                origines[session.Process.name().lower()] = origine
        if origines:
            # noté sur le disque : si Jarvis est arrêté à ce moment-là, le son sera remis au prochain démarrage
            with open(FICHIER_VOLUMES, "w", encoding="utf-8") as f:
                json.dump(dict(_a_remettre, **origines), f)
            print("(Son du PC baissé pendant la conversation :", ", ".join(origines) + ".)")
    except Exception as erreur:
        print("Baisse du son impossible :", erreur)


def remonter_son():
    """Remet le son des applications comme il était."""
    if not _volumes_baisses:
        return
    for volume, origine, nom, processus in _volumes_baisses:
        try:
            volume.SetMasterVolume(origine, None)
        except Exception:
            pass
        try:
            if not processus.is_running():      # arrêtée pendant la conversation : Windows garde le volume baissé
                _a_remettre[nom] = origine
        except Exception:
            pass
    _volumes_baisses.clear()
    _noter_a_remettre()


def reparer_volumes():
    """Au démarrage : si Jarvis a été arrêté pendant une conversation, remet le son qu'il avait baissé."""
    if AudioUtilities is None:
        return
    try:
        with open(FICHIER_VOLUMES, encoding="utf-8") as f:
            origines = json.load(f)
    except (OSError, ValueError):
        return
    try:
        if isinstance(origines, dict):
            _a_remettre.update({str(n): float(v) for n, v in origines.items()})
        _sessions_son()                          # rend tout de suite le son aux applications ouvertes
        _noter_a_remettre()                      # les autres le retrouveront dès qu'elles rejoueront du son
        print("(Son remis à son niveau après un arrêt de Jarvis en pleine conversation.)")
    except Exception as erreur:
        print("Remise du son impossible :", erreur)


# ---------- Reconnaissance précise (Whisper) ----------

LANCE_A = time.time()          # pour noter dans le journal le temps de démarrage (« prêt en … s »)


def _fichier_bloque(erreur):
    """Fichier (.dll ou .pyd) que Windows a refusé de charger, ou ''. Python le donne pour un module (« path ») ;
    sinon, on le lit là où l'erreur est née (le dernier appel de la trace), jamais plus haut."""
    try:
        chemin = getattr(erreur, "path", None) or getattr(erreur, "filename", None)
        if isinstance(chemin, str) and chemin:
            return chemin
        t = erreur.__traceback__
        while t is not None and t.tb_next is not None:
            t = t.tb_next
        if t is not None:
            for v in list(t.tb_frame.f_locals.values()):
                if isinstance(v, str) and v.lower().endswith((".dll", ".pyd")):
                    return v
    except Exception:
        pass
    return ""


def _bloque_par_windows(erreur):
    """Vrai si Windows (Contrôle intelligent des applications) a refusé un fichier : numéro 4551 ou texte de l'erreur."""
    texte = str(erreur).lower().replace("\u2019", "'")
    return (getattr(erreur, "winerror", None) == 4551 or "4551" in texte
            or "contrôle d'application" in texte or "application control" in texte)


def charger_whisper():
    try:
        _charger_whisper()
    finally:
        if _phase_audio[0] == "demarrage":     # 2.17 : fin du démarrage pour le rangement des pertes du micro
            _phase_audio[0] = "veille"


def _charger_whisper():
    global whisper
    try:
        WhisperModel = jarvis_conversation.importer_whisper()   # 2.20 : jamais en même temps que la détection de voix
        try:                                                    # 2.22 : version figée et contrôlée ; déjà là, aucun accès à Internet
            import jarvis_modeles
            source, revision = jarvis_modeles.whisper(WHISPER_DOSSIER), jarvis_modeles.WHISPER_REVISION
        except Exception as erreur:
            print("Whisper : modèle figé indisponible, essai de l'ancienne façon :", erreur)
            source, revision = WHISPER_MODELE, None
        whisper = WhisperModel(source, device="cpu", compute_type="int8", revision=revision,
                               download_root=WHISPER_DOSSIER, cpu_threads=WHISPER_FILS)
        print(f"Reconnaissance précise (Whisper) prête. Jarvis est prêt en {time.time() - LANCE_A:.0f} s "
              f"(processeur : {os.cpu_count()} fils de calcul{', mode léger' if MODE_LEGER_ACTIF else ''}).")
    except Exception as erreur:
        whisper = None
        print("Whisper indisponible, Vosk seul sera utilisé :", erreur)
        fichier = _fichier_bloque(erreur)
        if _bloque_par_windows(erreur):       # Contrôle intelligent des applications : un fichier non reconnu est refusé
            print("(Windows bloque un fichier de la reconnaissance précise" + (" : " + fichier if fichier else "") + ".)")
        elif fichier:
            print("(Fichier en cause : " + fichier + ".)")


# ----- 2.20 : audio des demandes ratées (jarvis_extraits). Un son n'est gardé que pour une demande ouverte par le nom
# « Jarvis » (ou par le bouton), jamais pour une suite de conversation sans le nom, une demande écrite, une dictée,
# un apprentissage de voix, ni micro coupé. Rien n'est chargé si le rapport complet n'est pas choisi.
_extrait_local = threading.local()


def _qui_parle():
    """La personne et le canal de la demande en cours : (profil enfant, mode invité, demande écrite, voix reconnue)."""
    try:
        return (bool(jarvis_enfant.actif()), bool(jarvis_extras.invite()), bool(_demande_ecrite),
                getattr(jarvis_locuteur, "dernier_identifie", None))
    except Exception:
        return None


def _micro_du_tour():
    """Nom court du micro, anonymisé, relu au plus une fois toutes les dix minutes (pas à chaque demande)."""
    vu = getattr(_micro_du_tour, "vu", None)
    if vu and time.monotonic() - vu[0] < 600:
        return vu[1]
    nom = ""
    try:
        import jarvis_rapports
        nom = jarvis_rapports.anonymiser(str(jarvis_rapports._nom_micro_court() or ""), 80)
    except Exception:
        pass
    _micro_du_tour.vu = (time.monotonic(), nom)
    return nom


def _extrait_explicite(oui):
    """Le tour qui commence a-t-il été ouvert par le nom « Jarvis » ? Sinon, aucun son ne sera gardé."""
    _extrait_local.explicite = bool(oui)
    _extrait_local.pret = _extrait_local.suite = False
    if oui:
        _extrait_local.ouverte = True


def _extrait_suite():
    """2.22 (TonyNio, 23/12/2026) : une phrase dite à la suite, sans redire « Jarvis ». Son son peut être gardé seulement si la
    conversation a été ouverte par un vrai appel « Jarvis », et jamais juste après un sujet confidentiel."""
    ouverte = getattr(_extrait_local, "ouverte", False)
    _extrait_explicite(ouverte)
    _extrait_local.suite = ouverte


def _extrait_nouvelle_conversation():
    """Jarvis était en veille : rien n'est ouvert tant que son nom n'a pas été entendu."""
    _extrait_local.ouverte = False
    _extrait_local.confidentiel = True          # tant qu'un tour n'est pas terminé, on ne sait pas de quoi il parlait


def _extrait_audio(octets):
    """Le son de la demande qui vient d'être entendue est confié à jarvis_extraits, si tout le permet."""
    explicite, suite = getattr(_extrait_local, "explicite", False), getattr(_extrait_local, "suite", False)
    _extrait_local.explicite = _extrait_local.pret = _extrait_local.suite = False
    apres_confidentiel = getattr(_extrait_local, "confidentiel", True)
    _extrait_local.confidentiel = True          # remis à jour à la fin du tour (_extrait_fin)
    try:
        _extrait_local.son = "ecrite" if _demande_ecrite else "sans_nom" if not explicite else "indisponible"
        if not explicite or _demande_ecrite or micro_coupe or not octets:
            return
        if suite and apres_confidentiel:        # « quel est le message ? » « je suis malade » : la suite non plus n'est pas gardée
            _extrait_local.son = "confidentiel"
            return
        import jarvis_rapports
        if jarvis_rapports.niveau() != "complet":
            return
        import jarvis_extraits
        if not jarvis_extraits.actif():
            _extrait_local.son = "conditions"
            return
        if (jarvis_commandes._dictee_en_cours()
                or jarvis_commandes.dictee_createur_en_attente() or jarvis_nom_appel.apprentissage_en_cours()
                or jarvis_locuteur._guide["profil"] is not None or jarvis_locuteur._apprentissage["reste"]):
            return
        import io
        jarvis_extraits.debut()
        with io.BytesIO() as wav:
            _ecrire_wav(wav, octets)
            if not jarvis_extraits.capturer(wav.getvalue()):
                return
        debut = np.frombuffer(octets[:9600], dtype=np.int16).astype(np.float32) / 32768.0     # les 0,3 premières secondes
        _extrait_local.bruit = float(np.sqrt(np.mean(debut * debut))) if len(debut) else 0.0
        _extrait_local.duree = len(octets) / (2.0 * SAMPLE_RATE)
        _extrait_local.pret = True
        _extrait_local.son = "pret"
    except Exception as erreur_extrait:
        print("(Extrait audio :", type(erreur_extrait).__name__, ")")


def _extrait_simple(octets, texte):
    """2.22 : une commande simple (« quelle heure est-il ») est comprise sans Whisper ni Parakeet. Avant, son audio n'était jamais
    confié : une commande simple mal exécutée ne donnait aucun extrait. Mêmes exclusions que les autres demandes."""
    _extrait_audio(octets)
    _extrait_nom_entendu(octets, texte)
    _extrait_local.moteur = "vosk"


def _extrait_nom_entendu(octets, *textes):
    """2.22 : Jarvis écoutait déjà la suite, et la phrase commence quand même par « Jarvis » : c'est un vrai appel."""
    try:
        if getattr(_extrait_local, "son", "") not in ("sans_nom", "confidentiel"):
            return
        nom = r"\W*(?:" + SALUTATIONS_REVEIL + r"\W+)?" + jarvis_nom_appel.motif() + r"\b"
        if any(re.match(nom, t or "", re.I) for t in textes):
            _extrait_local.explicite = _extrait_local.ouverte = True
            _extrait_audio(octets)
    except Exception as erreur_extrait:
        print("(Extrait audio :", type(erreur_extrait).__name__, ")")


def son_du_tour(demande, reponse):
    """2.22 : pour le rapport complet, en un mot : « pret » (un extrait existe si la demande est ratée), « ecrite », « sans_nom »
    (conversation qui n'a pas été ouverte par « Jarvis »), « confidentiel », « conditions » (pas encore vues) ou « indisponible »."""
    if _demande_ecrite:
        return "ecrite"
    son = getattr(_extrait_local, "son", "") if getattr(_extrait_local, "pret", False) else getattr(_extrait_local, "son", "") or "indisponible"
    if son == "pret":
        import jarvis_extraits
        if jarvis_extraits.sensible(demande) or jarvis_extraits.sensible(reponse):
            return "confidentiel"
    return son


def _extrait_fin(demande, reponse, echec=False):
    """Fin du tour : la demande répète-t-elle ou conteste-t-elle la précédente ? Puis le son de ce tour, s'il y en a un,
    est rattaché à ce que Jarvis a compris et répondu."""
    pret, _extrait_local.pret = getattr(_extrait_local, "pret", False), False
    extraits = sys.modules.get("jarvis_extraits")
    if extraits is None:
        return
    try:
        _extrait_local.confidentiel = bool(extraits.sensible(demande) or extraits.sensible(reponse))
        if micro_coupe:                      # micro coupé : plus rien n'est gardé, même le tour précédent
            extraits.oublier()
            return
        if _demande_ecrite:
            extraits.tour_sans_son("", "")
            return
        qui = _qui_parle()
        extraits.suite(demande, qui=qui)
        if not pret:                         # 2.22 : pas de son pour ce tour, mais il peut dire que celui d'avant était raté
            extraits.tour_sans_son(demande, reponse, echec=bool(echec), qui=qui)
            return
        action = ""
        try:
            action = str(jarvis_commandes.DERNIER_MODULE.get("nom") or getattr(_origine_tour, "moteur", "") or "")
        except Exception:
            pass
        contexte = {"moteur": getattr(_extrait_local, "moteur", "") or "", "micro": _micro_du_tour(),
                    "duree": getattr(_extrait_local, "duree", 0.0), "bruit": getattr(_extrait_local, "bruit", 0.0)}
        _extrait_local.moteur = ""
        extraits.terminer(demande, reponse, echec=bool(echec), action=action, contexte=contexte, qui=qui)
    except Exception as erreur_extrait:
        print("(Extrait audio :", type(erreur_extrait).__name__, ")")


def _ecrire_wav(chemin, octets):
    with wave.open(chemin, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(octets)


def _enregistrer_diagnostic(octets):
    try:
        _ecrire_wav(AUDIO_DIAGNOSTIC, octets)
    except Exception as erreur_incident:
        __import__("jarvis_incidents").noter('sauvegarde ratée', 'derniere_demande.wav', erreur_incident,
                                            "Le son de la dernière demande n'a pas pu être gardé.")


def nom_enregistrement(dossier, quand=None):
    """15/12/2026 : un nom libre pour le son d'une demande. Deux demandes dans la même seconde (Telegram et la voix,
    ou deux phrases très courtes) donnaient le même nom : le second son écrasait le premier, et index.txt avait deux
    lignes pour un seul son. La deuxième s'appelle maintenant « …m52_2 » (toujours rangée juste après la première)."""
    base = time.strftime("%Y-%m-%d_%Hh%Mm%S", time.localtime(quand))
    nom, n = base, 1
    while os.path.exists(os.path.join(dossier, nom + ".wav")):
        n += 1
        nom = f"{base}_{n}"
    return nom


def garder_enregistrement(octets, texte_whisper, texte_vosk):
    """Garde le son d'une demande et ce qui a été compris (les NB_ENREGISTREMENTS derniers sons, les LIGNES_INDEX
    dernières lignes de index.txt). Tout reste sur ce PC ; « Effacer mes enregistrements » (réglages) efface tout."""
    try:
        os.makedirs(DOSSIER_ENREGISTREMENTS, exist_ok=True)
        nom = nom_enregistrement(DOSSIER_ENREGISTREMENTS)
        _ecrire_wav(os.path.join(DOSSIER_ENREGISTREMENTS, nom + ".wav"), octets)
        index = os.path.join(DOSSIER_ENREGISTREMENTS, "index.txt")
        with open(index, "a", encoding="utf-8") as f:
            f.write(f"{nom} | Whisper : {texte_whisper} | Vosk : {texte_vosk}\n")
        with open(index, encoding="utf-8", errors="replace") as f:      # quelques centaines de Ko : lu en un instant
            lignes = f.readlines()
        if len(lignes) > LIGNES_INDEX:
            with open(index, "w", encoding="utf-8") as f:
                f.writelines(lignes[-LIGNES_INDEX:])
        sons = sorted(x for x in os.listdir(DOSSIER_ENREGISTREMENTS) if x.endswith(".wav"))
        for ancien in sons[:-NB_ENREGISTREMENTS]:
            os.remove(os.path.join(DOSSIER_ENREGISTREMENTS, ancien))
    except Exception as erreur_incident:
        __import__("jarvis_incidents").noter('sauvegarde ratée', 'enregistrements', erreur_incident,
                                            "Le son d'une demande n'a pas pu être gardé (ou les plus anciens n'ont pas pu être effacés).")


def _normaliser(texte):
    return re.sub(r"[^a-z0-9àâäçéèêëîïôöùûüœ]+", " ", texte.lower()).strip()


def est_politesse(texte):
    """Vrai pour un simple remerciement ou compliment (« c'est bon, bravo », « merci beaucoup »)."""
    propre = _normaliser(texte)
    mots = propre.split()
    if propre in POLITESSES:
        return True
    return (0 < len(mots) <= 14 and all(m in MOTS_POLITESSE for m in mots)
            and bool(CLES_POLITESSE.search(propre)))


def _recopie_du_vocabulaire(texte, texte_vosk):
    """Vrai si Whisper a recopié un morceau de son vocabulaire (« c'est Paul, apprends ma voix ») au lieu
    d'écouter : ça arrive sur le son d'une vidéo ou de la musique. Vosk, qui n'a pas ce vocabulaire,
    n'a alors rien entendu de tel."""
    mots = _normaliser(texte).split()
    if len(mots) < 3:
        return False
    vocab = " ".join(_normaliser(_vocabulaire()).split())
    vosk = set(_normaliser(texte_vosk or "").split())
    if len(set(mots) & vosk) / len(set(mots)) >= 0.3:
        return False                              # les deux ont entendu à peu près la même chose
    # un passage de 3 mots du vocabulaire, absent de ce qu'a entendu Vosk
    for i in range(len(mots) - 2):
        bout = " ".join(mots[i:i + 3])
        if bout in vocab and not set(mots[i:i + 3]) <= vosk:
            if re.search(r"\bapprends ma voix\b|\bc est \w+\b", bout):
                return True                       # seulement ce qui change de profil ou apprend une voix
    return False


def _repetitif(texte):
    """Vrai si Whisper a « inventé » une phrase qui tourne en boucle (sur du bruit)."""
    mots = _normaliser(texte).split()
    return len(mots) >= 6 and len(set(mots)) <= len(mots) / 3


_decalage_bip = [0.0]     # 2.24 (B15) : du son gardé précède le bip dans l'enregistrement (secondes)


def _retirer_bip(audio, duree=0.45, debut=0.0):
    """Efface du début de l'enregistrement les deux notes du bip de réveil (que le micro peut
    capter), sans toucher à la voix : seules leurs fréquences précises sont retirées.
    « debut » : l'endroit du bip, quand du son a été gardé avant lui."""
    d = int(SAMPLE_RATE * debut)
    if d > 0:
        return np.concatenate((audio[:d], _retirer_bip(audio[d:], duree)))
    n = min(len(audio), int(SAMPLE_RATE * duree))
    if n < 512:
        return audio
    spectre = np.fft.rfft(audio[:n])
    frequences = np.fft.rfftfreq(n, 1.0 / SAMPLE_RATE)
    for hz, _ in jarvis_voix.NOTES_BIP:
        for harmonique in (hz, 2 * hz):
            spectre[np.abs(frequences - harmonique) < 70] = 0
    audio = audio.copy()
    audio[:n] = np.fft.irfft(spectre, n)
    return audio


_BAVARDAGE = re.compile(r"^\W*(?:bon|ok|okay|alors|euh|voilà|voila|donc|ah|oh|bah|ben)\b[\s,.]+(?:là\b[\s,.]*)?"
                        r".*\b(?:je suis|j'ai|je vais|je viens|on va|on est|c'était|il faut que je)\b", re.I)


SUITE_RESSEMBLANCE_MIN = 0.5      # en dessous, les deux écoutes n'ont pas entendu la même phrase
SUITE_MOTS_MIN = 4                # les phrases plus courtes ne sont pas jugées (trop peu de mots pour comparer)


_courte_redite = {"texte": "", "quand": 0.0}


def _courte_incertaine(demande):
    """2.23 (n° 285) : une phrase de 1 à 3 mots dont les deux écoutes n'ont RIEN en commun est mal entendue : Jarvis ne fait
    rien et demande de répéter. Mesuré sur 24 vraies phrases courtes : jamais le cas des 14 bien entendues, 6 fois sur 10 parmi
    les autres. Redite à l'identique, un appel au secours, « stop » ou une réponse attendue : jamais arrêtés ici."""
    if _demande_ecrite or len(deux_ecoutes) != 2:
        return False
    a, b = _normaliser(deux_ecoutes[0]), _normaliser(deux_ecoutes[1])
    if a != _normaliser(demande) or not 1 <= len(a.split()) <= 3 or not b or re.search(r"\d", a) or set(a.split()) & set(b.split()):
        return False
    if difflib.SequenceMatcher(None, a.replace(" ", ""), b.replace(" ", "")).ratio() >= 0.5:
        return False                       # « youtube » et « you tube », « spotify » et « spotifaille » : la même chose
    if (jarvis_commandes.confirmation_en_attente() or jarvis_accueil.en_attente_de_reponse() or _STOP_SEUL.fullmatch(a)
            or (derniere_reponse or "").rstrip().endswith("?")):
        return False
    try:
        import jarvis_urgences
        if jarvis_urgences.genre(demande):
            return False
    except Exception:
        return False
    deja = _courte_redite["texte"] == a and 0 <= time.time() - _courte_redite["quand"] < 60
    _courte_redite.update(texte=a, quand=time.time())
    return not deja


def _mot_isole_incertain(demande, textes):
    """Après exclusion des commandes, nombres et réponses courtes attendues."""
    mot = _normaliser(demande)
    return (not mot or jarvis_conversation.bruit_probable(mot)
            or len(textes) < 2 or any(_normaliser(t) != mot for t in textes[:2]))


def _reverifier_sans_appel(texte):
    """Deuxième écoute utile même pour une commande rapide sans mot d'appel."""
    return (len(texte.split()) >= SUITE_MOTS_MIN
            and not jarvis_commandes.confirmation_en_attente()
            and not jarvis_accueil.en_attente_de_reponse())


def _suite_incoherente(textes):
    """Vrai si une « suite » entendue sans « Jarvis » n'est sans doute pas une demande : les deux écoutes (Whisper et
    Vosk) n'ont pas entendu la même chose, signe d'une conversation ou d'une télé à côté du micro.
    05/12/2026 (rapports des PC 8af60a et fca49c) : Jarvis répondait pendant des heures à des conversations qui ne lui
    étaient pas adressées, chaque réponse terminée par une question rouvrant l'écoute. Mesuré sur 1 151 vraies
    demandes : pour 4 mots et plus, les deux écoutes se ressemblent à moins de 0,5 dans 5 % des cas seulement."""
    try:
        if not textes or len(textes) < 2 or not textes[0] or not textes[1]:
            return False
        whisper_dit, vosk_dit = str(textes[0]), str(textes[1])
        if re.search(r"\d", whisper_dit) or re.search(r"\b" + jarvis_nom_appel.motif() + r"\b", whisper_dit + " " + vosk_dit, re.I):
            return False               # des chiffres (écrits différemment par les deux écoutes), ou on lui parle par son nom
        a, b = _normaliser(whisper_dit).split(), _normaliser(vosk_dit).split()
        if len(a) < SUITE_MOTS_MIN or not b:
            return False
        import difflib
        return difflib.SequenceMatcher(a=" ".join(a), b=" ".join(b), autojunk=False).ratio() < SUITE_RESSEMBLANCE_MIN
    except Exception as erreur:
        print("Suite (cohérence) :", erreur)
        return False


def _bavardage(texte):
    """Une phrase entendue pendant les secondes de « suite » qui ressemble à une conversation entre personnes
    (« Bon, là, je suis repassé sur mon PC… ») plutôt qu'à une demande : Jarvis ne la prend pas."""
    t = (texte or "").replace("’", "'")
    return bool(_BAVARDAGE.search(t)) and "?" not in t


ATTENTE_PREPARATION_S = 60                 # la minute d'attente d'avant (premier lancement) ; sert aussi de borne
_modeles_charges = threading.Event()       # 2.17 : levé quand Whisper et Parakeet ont fini de se charger, réussi ou non


def _charger_modeles():
    """Whisper puis Parakeet, comme avant ; signale la fin (même en cas d'échec) à ce qui attend pour ne pas charger
    le PC en même temps."""
    try:
        charger_whisper()
        jarvis_parakeet.charger()
    finally:
        _modeles_charges.set()


def _preparer_plus_tard(phrases):
    """Les phrases fréquentes sont fabriquées d'avance. Au tout premier lancement (rien encore sur le disque), on
    attend une minute : Whisper se prépare au même moment, et sur un petit PC tout faire ensemble le sature."""
    debut = time.monotonic()
    # Lire les sons validés immédiatement. Une phrase absente, corrompue ou de
    # l'ancienne voix ne déclenche aucun décodage pendant cette première passe.
    reste = preparer(phrases, lecture_seule=True)
    if not reste:
        return
    froid = len(phrases) - len(reste) < len(phrases) // 2
    restant = max(0.0, ATTENTE_PREPARATION_S - (time.monotonic() - debut))
    if froid:
        time.sleep(restant)
    else:
        _modeles_charges.wait(restant)
    preparer(reste)



def transcrire(octets, texte_vosk, bip_au_debut=False, mots_vosk=None):
    """Retranscrit l'audio (voir _transcrire). 2.17 : les pertes du micro pendant ce calcul sont rangées à part."""
    avant = _phase_audio[0]
    try:
        _ranger_pertes()                   # ce qui a été perdu avant le calcul reste compté dans le moment d'avant
    except Exception:
        pass
    _phase_audio[0] = "reconnaissance"
    try:
        return _transcrire(octets, texte_vosk, bip_au_debut, mots_vosk)
    finally:
        try:
            _ranger_pertes()
        except Exception:
            pass
        _phase_audio[0] = avant if avant != "reconnaissance" else "veille"


def _transcrire(octets, texte_vosk, bip_au_debut=False, mots_vosk=None):
    """Retranscrit l'audio avec Whisper. En cas de souci, garde le texte de Vosk.
    « mots_vosk » : les mots de la première écoute avec leur confiance, pour réparer les mots que Whisper invente."""
    global duree_whisper, sons_perdus
    jarvis_conversation.fin_de_parole[0] = time.time()
    if (whisper is None and not jarvis_parakeet.pret()) or not octets or not texte_vosk:
        return texte_vosk
    _enregistrer_diagnostic(octets)
    _extrait_audio(octets)
    try:
        jarvis_locuteur.analyser(octets, texte_vosk)   # qui parle ? (calculé pendant la retranscription)
    except Exception as erreur_voix:
        print("Empreinte de voix :", erreur_voix)
    try:
        audio = np.frombuffer(octets, dtype=np.int16).astype(np.float32) / 32768.0
        if bip_au_debut:
            audio = _retirer_bip(audio, debut=_decalage_bip[0])
        crete = float(np.max(np.abs(audio))) if len(audio) else 0.0
        print("Niveau du micro (crête) : %.5f" % crete)
        if crete > 0.04:
            jarvis_conversation.derniere_voix_faible = None
        if 0.001 <= crete < 0.5:
            audio, renforce = jarvis_conversation.parole_faible(audio)
            if renforce and crete <= 0.04:
                print("Micro : parole faible confirmée, correction locale.")
                jarvis_conversation.derniere_voix_faible = time.monotonic()
        texte = None
        par_parakeet = False
        lecture_douteuse = None
        calcul_parakeet = 0.0
        son_s = len(audio) / float(SAMPLE_RATE)     # 2.17 : ce qu'il y a à traiter, et la charge du PC juste avant
        try:
            charge_avant = charge_recente()
        except Exception:
            charge_avant = None
        try:
            memoire_avant = memoire_occupee()
        except Exception:
            memoire_avant = None
        if jarvis_parakeet.pret():              # 07/12/2026 : Parakeet, 4 fois plus juste et plus rapide (jarvis_parakeet)
            try:
                debut_calcul = time.time()
                texte = jarvis_parakeet.transcrire(audio)
                calcul = time.time() - debut_calcul
                duree_whisper = calcul
                calcul_parakeet = calcul
                print(f"Parakeet ({calcul:.2f} s) :", texte)
                if whisper is not None and jarvis_parakeet.douteux(texte, texte_vosk):
                    # rien, de l'anglais, ou un ou deux mots inconnus : Whisper (qui connaît « Jarvis » et les
                    # prénoms de la maison) réécoute ; c'est rare et ne concerne que des phrases très courtes
                    print("Parakeet n'est pas sûr : Whisper réécoute.")
                    lecture_douteuse = texte
                    texte = None
                par_parakeet = texte is not None
                if par_parakeet:
                    try:                                # les prénoms de la maison (« pôle » -> « Paul »)
                        connus = [p.get("prenom", "") for p in jarvis_profils._lire().values()]
                        autre = jarvis_nom_appel.nom()
                        texte = jarvis_parakeet.prenoms(texte, connus + ([autre.capitalize()] if autre else []))
                    except Exception as erreur_prenoms:
                        print("Prénoms (Parakeet) :", erreur_prenoms)
            except Exception as erreur_parakeet:
                print("Parakeet : erreur, Whisper prend le relais :", erreur_parakeet)
                texte = None
        if texte is None:
            if whisper is None:
                return texte_vosk
            if WHISPER_SILENCE:
                audio = np.concatenate((np.zeros(int(SAMPLE_RATE * WHISPER_SILENCE), dtype=np.float32), audio))
            debut_whisper = time.time()
            with verrou_whisper:
                # Deux essais au plus quand la voix est peu claire (au lieu de six) : mesuré le 21/11 sur 24 vraies
                # demandes, le plus long passe de 12,7 s à 7,4 s, et 23 retranscriptions sur 24 restent identiques
                debut_calcul = time.time()
                segments, _ = whisper.transcribe(audio, language="fr", beam_size=jarvis_conversation.faisceau(WHISPER_FAISCEAU),
                                                 initial_prompt=_vocabulaire(), temperature=WHISPER_TEMPERATURES,
                                                 **WHISPER_OPTIONS)
                texte = " ".join(s.text for s in segments).strip()
                calcul = time.time() - debut_calcul
            duree_whisper = calcul_parakeet + time.time() - debut_whisper     # 2.24 (B12) : les deux moteurs, si les deux ont travaillé
        # 2.17 (objectif 6) : UNE mesure par phrase, même quand Parakeet puis Whisper ont travaillé (leurs temps s'ajoutent)
        _etat_pc_avant.update(charge=charge_avant, memoire=memoire_avant)      # jamais d'erreur possible ici
        noter_duree_whisper(calcul_parakeet if par_parakeet else calcul_parakeet + calcul)
        try:
            lenteur = bilan_lenteur(calcul_parakeet if par_parakeet else calcul_parakeet + calcul, son_s, charge_avant,
                                    MODE_LEGER_ACTIF, memoire_avant)
            if lenteur:
                print(lenteur)
            _releve_charge[1] = None                # la charge pendant le calcul est celle de Jarvis : on repart de zéro
        except Exception:
            pass
    except Exception as erreur:
        print("Erreur Whisper :", erreur)
        return texte_vosk
    _extrait_nom_entendu(octets, texte, texte_vosk)          # 2.22 : « Jarvis » dit pendant qu'il écoutait déjà la suite
    # Hallucinations connues de Whisper sur du bruit
    if not texte or _HALLUCINATION.search(texte):
        return texte_vosk
    if _repetitif(texte):
        print("Whisper a inventé une phrase en boucle (bruit) : demande ignorée. Vosk :", texte_vosk)
        return None
    if not par_parakeet and _recopie_du_vocabulaire(texte, texte_vosk):   # Parakeet n'a pas de vocabulaire à recopier
        print("Whisper a recopié son vocabulaire (bruit) : je garde ce qu'a entendu Vosk :", texte_vosk,
              "| Whisper :", texte)
        return texte_vosk
    print("Whisper :", texte, "| Vosk :", texte_vosk)
    jarvis_parakeet.compter("parakeet" if par_parakeet else "whisper")   # P5 : un nombre pour le bloc « Écoute »
    _extrait_local.moteur = "parakeet" if par_parakeet else "whisper"   # 2.20 : le moteur réel
    if sons_perdus:
        print(f"(Attention : {sons_perdus} morceau(x) de son perdu(s) par le micro pendant cette demande.)")
        sons_perdus = 0
    garder_enregistrement(octets, texte, texte_vosk)       # ce que Whisper a écrit, avant réparation (pour les mesures)
    # 07/12/2026 : pas de « réparation » avec la première écoute (Vosk) quand Parakeet a retranscrit : elle servait à
    # corriger les mots inventés par Whisper base, et Vosk se trompe bien plus souvent que Parakeet
    if mots_vosk and not par_parakeet:
        try:
            repare, changements = jarvis_reparation.reparer(texte, mots_vosk, _vocabulaire())
            if changements:
                print("Mots inventés par Whisper, réparés avec la première écoute :",
                      " ; ".join(f"« {avant} » -> « {apres} »" for avant, apres in changements))
                texte = repare
        except Exception as erreur:
            print("Réparation des mots impossible :", erreur)
    return jarvis_commandes.garder_alternative(texte, texte_vosk, lecture_douteuse)


# Phrases que Whisper invente sur du silence ou du bruit (elles viennent des vidéos qui l'ont entraîné) :
# personne ne les dit à Jarvis. Quand il en sort une, on garde ce qu'a entendu la première écoute (Vosk).
_HALLUCINATION = re.compile(
    r"amara|sous-?titr|soustitreur|merci d'avoir (?:regard|suivi|visionn|[ée]cout)|merci (?:à tous )?pour (?:votre|ton) (?:attention|[ée]coute|visionnage)|"
    r"abonnez[- ]vous|abonne[- ]toi|n'oublie(?:z)? pas de (?:vous |t')abonner|(?:à|a) bient[ôo]t (?:pour|dans) une (?:prochaine|nouvelle|autre) vid[ée]o|"
    r"(?:c'est|c'était) la fin de (?:cette|la) vid[ée]o|laissez (?:un|vos) (?:commentaires?|pouce)|pouce bleu|"
    r"activez la cloche|radio-canada|merci d'avoir regard[ée] cette vid[ée]o|"
    r"thanks? (?:you )?for watching|^\W*thanks?(?:[,.!\s]+thank you)?\W*$|^\W*thank you(?: (?:so|very) much)?\W*$", re.I)


def combiner(texte_whisper, texte_vosk):
    """Texte envoyé à Claude : une version si elles concordent, sinon les deux."""
    global derniers_textes, deux_ecoutes
    derniers_textes = [t for t in (texte_whisper, texte_vosk) if t]
    deux_ecoutes = list(derniers_textes)         # pour repérer une conversation à côté (les deux écoutes diffèrent)
    if texte_whisper and jarvis_parakeet.pret():
        # 07/12/2026 : avec Parakeet, la retranscription est fiable : la première écoute (Vosk, bien moins juste) ne sert
        # plus ni aux commandes (elle en déclenchait au hasard quand la vraie phrase n'en était pas une) ni à l'IA
        derniers_textes = [texte_whisper]
        return texte_whisper
    if not texte_vosk or _normaliser(texte_whisper) == _normaliser(texte_vosk):
        return texte_whisper or texte_vosk
    if not texte_whisper:
        return texte_vosk
    return (f"« {texte_whisper} » (autre retranscription possible de la même phrase : "
            f"« {texte_vosk} »)")


def retirer_nom(texte):
    """Renvoie ce qui suit le premier « Jarvis » de la phrase, ou None s'il n'y est pas."""
    m = re.search(r"\b" + jarvis_nom_appel.motif() + r"\b\W*(.*)", texte, re.I | re.S)    # « Jarvis » ou l'autre nom d'appel (1.85)
    return m.group(1).strip() if m else None


def chercher_reveil(resultat, audio):
    """
    Décide si la phrase entendue réveille Jarvis. Renvoie la demande qui suit son nom
    (« » s'il n'a dit que « Jarvis »), ou None si la phrase ne lui est pas adressée.
      1. la phrase commence par « Jarvis » ;
      2. « Jarvis » est au milieu, mais après une courte pause (nouvelle phrase) ;
      3. le début ressemble à « Jarvis » mal compris, et Whisper confirme que c'en est un.
    """
    global reveil_par_whisper
    reveil_par_whisper = False
    phrase = resultat.get("text", "").lower()
    m = re.match(r"\s*(?:d[ -]?)?jarvis\b(.*)", phrase)
    if m:
        return m.group(1).strip()
    # « Bonjour Jarvis », « Merci Jarvis »... (2.15) : une salutation naturelle devant son nom
    m = re.match(r"\s*" + SALUTATIONS_REVEIL + r"\W+(?:d[ -]?)?jarvis\b(.*)", phrase)
    if m:
        return m.group(1).strip()
    mots = resultat.get("result") or []
    for i in range(1, len(mots)):
        # « ...avant de lancer la démonstration Jarvis affiche... » : on parle de lui, pas à lui
        pause_voulue = PAUSE_AVANT_JARVIS if i <= MOTS_AVANT_JARVIS else PAUSE_LONGUE_AVANT_JARVIS
        if mots[i]["word"] == "jarvis" and mots[i]["start"] - mots[i - 1]["end"] >= pause_voulue:
            return " ".join(x["word"] for x in mots[i + 1:])
    # Début qui ressemble à « Jarvis » mal compris, ou détecteur du mot d'appel (entraîné exprès, voir
    # jarvis_motappel.py) qui l'a entendu : Whisper confirme avant de réveiller Jarvis
    presque = phrase.startswith(PRESQUE_JARVIS)
    # Phrase qui commence par une salutation : le détecteur (entraîné sur « Jarvis » en début de phrase) l'entend
    # mal derrière « Bonjour... » ; on fait donc confirmer par la reconnaissance précise (2.15)
    if re.match(r"\s*" + SALUTATIONS_REVEIL + r"\b", phrase):
        presque = True
    # « Jarvis » dit seul et mal transcrit (« j'ai envie », « j'arrive »...) : si le détecteur du mot d'appel l'a
    # nettement entendu lui aussi, Jarvis se réveille tout de suite, sans attendre Whisper (2 à 3 secondes de gagnées).
    # Mesuré sur 300 enregistrements : 109 « Jarvis » sur 112 reconnus ainsi, aucune fausse alerte ; les autres
    # passent par Whisper comme avant.
    if REVEIL_DIRECT and phrase.strip() in PRESQUE_JARVIS:
        note = jarvis_motappel.note_debut(audio)
        if note >= SEUIL_REVEIL_DIRECT:
            print(f"(Réveil confirmé par le détecteur du mot d'appel : note {note:.2f}, sans attendre Whisper.)")
            return ""
    if whisper is not None and not presque:
        note = jarvis_motappel.note_debut(audio)
        if note >= jarvis_motappel.SEUIL:
            print(f"(Mot d'appel entendu par le détecteur : note {note:.2f}, Vosk a compris « {phrase} ».)")
            presque = True
    _extrait_explicite(False)        # 2.20 : pas un appel « Jarvis » confirmé
    if whisper is not None and presque:
        precise = transcrire(audio, phrase)
        if precise and re.match(r"\W*(?:" + SALUTATIONS_REVEIL + r"\W+)?" + jarvis_nom_appel.motif() + r"\b", precise, re.I):
            print("(Réveil confirmé par Whisper.)")
            reveil_par_whisper = True          # la demande est déjà la version précise
            return retirer_nom(precise) or ""
    if presque:
        rapport("ecoute", "presque_jarvis")    # un mot proche de « Jarvis », non confirmé : compté pour les rapports
    return None


def _nom_seul(texte):
    """« Jarvis » (ou l'autre nom d'appel) dit seul : la demande vient souvent après une pause, on l'attend comme
    avant. Mesuré le 05/12 : sans cela, « Jarvis… ouvre ma note du jour » était coupé après « Jarvis »."""
    try:
        return bool(re.fullmatch(r"\W*(?:" + jarvis_nom_appel.motif() + r")\W*", texte or "", re.I))
    except Exception:
        return False


def ecouter_demande(recognizer, delai_debut, silence_fin=SILENCE_FIN, bip_au_debut=False, appel=None):
    """
    Écoute une demande complète, même si elle contient de petites pauses.
    - attend au plus « delai_debut » secondes que tu commences à parler ;
    - ensuite, s'arrête quand tu te tais pendant « silence_fin » secondes.
    """
    global sons_perdus, duree_whisper
    sons_perdus = 0
    duree_whisper = 0.0            # 2.24 (B12) : une transcription d'avant (réveil vérifié, bruit) n'est pas comptée dans cette demande
    # 2.20 : « appel » dit si cette écoute suit un vrai appel « Jarvis » ; sans précision, le bip en tient lieu
    if appel == "suite" or (appel is None and not bip_au_debut):
        _extrait_suite()                       # 2.22 : la suite d'une conversation ouverte par « Jarvis »
    else:
        _extrait_explicite(bip_au_debut if appel is None else appel)
    silence_fin = jarvis_conversation.silence_fin(silence_fin)     # mode conversation : fin de phrase repérée plus vite
    morceaux = []
    octets = bytearray()
    debut = time.time()
    # 2.24 (B15) : le silence se compte dans le son, pas à l'horloge. Quand le PC se figeait plus d'une seconde, la phrase était
    # jugée finie alors que la suite attendait dans la file. Sans retard, rien ne change ; les durées sont les mêmes.
    sans_son = [0.0]                       # le micro n'a rien livré : ce n'est pas un silence de la personne (1 s au plus)

    def heure():
        try:
            return time.time() - audio_queue.qsize() * BLOC_AUDIO / SAMPLE_RATE - sans_son[0]
        except Exception:
            return time.time() - sans_son[0]
    try:
        _decalage_bip[0] = audio_queue.qsize() * BLOC_AUDIO / SAMPLE_RATE if bip_au_debut else 0.0
    except Exception:
        pass
    dernier_son = None
    partiel = affiche = ""
    # Fin de la phrase repérée à la voix : le texte provisoire de Vosk reste affiché plus d'une seconde après le
    # dernier mot, et passait pour de la parole (2,3 s de silence attendues au lieu de 1 s, mesuré le 05/12)
    fin_voix = jarvis_conversation.FinDeParole()
    jarvis_reparation.prechauffer()        # la liste des mots français, prête pour réparer les mots inventés
    mots_vosk = []                         # les mots de la première écoute, avec leur confiance
    silence_voix = max(silence_fin, SILENCE_FIN)
    dernier_changement = None
    texte_vu = ""
    while True:
        maintenant = heure()
        if dernier_son is None and maintenant - debut > delai_debut:
            break
        if time.time() - debut > DUREE_MAX_DEMANDE:
            break
        if dernier_son is not None and maintenant - dernier_son > silence_fin:
            en_cours = " ".join(morceaux + ([partiel] if partiel else []))
            if (en_cours and maintenant - dernier_son <= max(silence_fin, SILENCE_FIN_LIAISON)
                    and _MOT_DE_LIAISON.search(en_cours)):
                pass                   # « cherche sur YouTube les… » : on laisse le temps de finir la phrase
            elif morceaux or partiel:
                break
            dernier_son = None         # ce n'était qu'un bruit (le bip, un claquement) : on attend encore
        if dernier_son is not None and (morceaux or partiel):
            repere = fin_voix.repere(dernier_changement)
            if repere is not None and maintenant - repere > silence_voix:
                en_cours = " ".join(morceaux + ([partiel] if partiel else []))
                if not (maintenant - repere <= max(silence_voix, SILENCE_FIN_LIAISON)
                        and _MOT_DE_LIAISON.search(en_cours)) and not _nom_seul(en_cours):
                    break              # plus de voix ni de nouveau mot depuis assez longtemps : la phrase est finie
        avant_attente = time.time()
        try:
            data = audio_queue.get(timeout=0.2)
        except queue.Empty:
            if dernier_son is not None:
                sans_son[0] = min(1.0, sans_son[0] + time.time() - avant_attente)
            continue
        octets.extend(data)
        fin_voix.bloc(data, heure())
        if recognizer.AcceptWaveform(data):
            resultat = json.loads(recognizer.Result())
            texte = resultat.get("text", "").strip()
            partiel = ""
            if texte:
                morceaux.append(texte)
                mots_vosk.extend(resultat.get("result") or [])
                dernier_son = heure()
        else:
            partiel = json.loads(recognizer.PartialResult()).get("partial", "").strip()
            if partiel:
                dernier_son = heure()
        en_cours = " ".join(morceaux + ([partiel] if partiel else []))
        if en_cours != texte_vu:
            texte_vu = en_cours
            dernier_changement = heure()
        if en_cours and en_cours != affiche:
            affiche = en_cours
            sous_titre(en_cours, en_direct=True)
    resultat = json.loads(recognizer.FinalResult())
    fin = resultat.get("text", "").strip()
    if fin:
        morceaux.append(fin)
        mots_vosk.extend(resultat.get("result") or [])
    texte_vosk = " ".join(morceaux).strip()
    try:                                       # 2.24 (B12) : des durées seulement
        fin_ecoute = time.time()
        _mesure_ecoute.update(fin=fin_ecoute, ecoute=fin_ecoute - debut, fin_phrase=fin_ecoute - (dernier_changement or fin_ecoute))
    except Exception:
        pass
    if texte_vosk:
        jarvis_voix.bip_fin_ecoute()           # « je t'ai entendu » : un son léger, différent du bip de réveil
    if texte_vosk and sans_whisper(texte_vosk):
        derniers_textes[:] = [texte_vosk]      # commande simple : pas besoin de Whisper
        try:
            jarvis_locuteur.analyser(bytes(octets), texte_vosk)
        except Exception as erreur_voix:
            print("Empreinte de voix :", erreur_voix)
        _extrait_simple(bytes(octets), texte_vosk)
        return texte_vosk
    precise = transcrire(bytes(octets), texte_vosk, bip_au_debut, mots_vosk)
    if precise is None:
        return ""                      # ce n'était que du bruit
    return combiner(precise, texte_vosk)


# ---------- Claude ----------

class ClaudeContinu:
    """
    Garde Claude Code ouvert en permanence : plus de démarrage à chaque question
    (environ 1 à 2 secondes par réponse au lieu de 8 à 15), et la mémoire de la
    conversation est conservée tant que le programme tourne.
    """
    outils = None             # outils de Claude (None : ceux de Jarvis). La tablette en a moins.
    avec_memoire = True       # la mémoire de Jarvis accompagne les demandes (jamais celles de la tablette)
    nom = ""                  # pour le journal

    def __init__(self):
        self.proc = None
        self.sorties = queue.Queue()
        self.dernier_usage = 0.0
        self.utilise = False              # la conversation en cours contient-elle des échanges ?
        self.verrou = threading.Lock()
        self.absent = False               # vrai quand Claude Code n'est pas installé sur ce PC

    def _lire(self, flux, file_sortie):
        for ligne in flux:
            if file_sortie is not None:
                file_sortie.put(ligne)
        if file_sortie is not None:
            file_sortie.put(None)          # fin du programme

    @staticmethod
    def _consignes():
        """Consignes de Jarvis, suivies de sa mémoire (faits retenus, derniers échanges)."""
        try:
            memoire = jarvis_memoire.contexte()
        except Exception as erreur:
            print("Mémoire illisible :", erreur)
            memoire = ""
        # tutoiement / vouvoiement : le choix de la personne (jarvis_personnalite) passe avant celui de l'accueil
        accueil = jarvis_accueil.consigne() if jarvis_personnalite.vouvoiement() is None else ""
        try:
            import jarvis_caractere
            caractere = jarvis_caractere.consigne("claude")
        except Exception as erreur:
            print("Caractère illisible :", erreur)
            caractere = ""
        try:
            import jarvis_contenu_externe
            securite = jarvis_contenu_externe.consigne()
        except Exception as erreur:
            print("Sécurité des contenus externes illisible :", erreur)
            securite = jarvis_config.SECURITE_SECOURS     # 16/12/2026 : jamais vide
        return (CONSIGNES + securite + accueil + jarvis_profils.consigne() + jarvis_personnalite.consigne() + caractere
                + ("\n\n" + memoire if memoire else ""))

    def demarrer(self):
        self.arreter()
        if not os.path.exists(CLAUDE_EXE):       # Jarvis installé sans Claude : commandes immédiates seulement
            if not self.absent:
                self.absent = True
                print("Claude Code n'est pas installé : seules les commandes immédiates fonctionnent.")
            return
        self.absent = False
        self.sorties = queue.Queue()
        self.proc = subprocess.Popen(
            [CLAUDE_EXE, "-p", "--input-format", "stream-json",
             "--output-format", "stream-json", "--verbose", "--include-partial-messages",
             "--append-system-prompt", self._consignes(),
             "--permission-mode", MODE_PERMISSIONS, "--model", MODELE,
             *OPTIONS_LEGERES, "--settings", _reglages_garde(), "--tools", self.outils or OUTILS],
            cwd=DOSSIER_JARVIS, env=_env_claude(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
            bufsize=1, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        threading.Thread(target=self._lire, args=(self.proc.stdout, self.sorties),
                         daemon=True).start()
        threading.Thread(target=self._lire, args=(self.proc.stderr, None),
                         daemon=True).start()
        self.dernier_usage = time.time()
        self.utilise = False
        print("Claude prêt en continu (modèle", MODELE + (", " + self.nom if self.nom else "") + ").")

    def entretenir(self):
        """Quand la mémoire de la conversation a expiré, relance Claude à l'avance
        (en arrière-plan) : la question suivante n'attend plus son démarrage."""
        if (self.utilise and time.time() - self.dernier_usage > MEMOIRE_MINUTES * 60
                and self.verrou.acquire(blocking=False)):
            try:
                self.demarrer()
            finally:
                self.verrou.release()

    def arreter(self):
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.kill()
            except Exception:
                pass
        self.proc = None

    def demander(self, texte, delai=DELAI_MAX_CLAUDE, morceau=None):
        r = self._demander_une_fois(texte, delai, morceau)
        if r[0] == _RETRY_SANS_CLE:                # la cle API a echoue : on refait avec l'abonnement
            r = self._demander_une_fois(texte, delai, morceau)
        return r

    def _demander_une_fois(self, texte, delai=DELAI_MAX_CLAUDE, morceau=None):
        """Renvoie (réponse, erreur). morceau : fonction appelée avec chaque bout de texte dès que Claude
        l'écrit (longues histoires : Jarvis commence à lire sans attendre la fin)."""
        with self.verrou:
            if (self.proc is None or self.proc.poll() is not None
                    or (self.utilise and time.time() - self.dernier_usage > MEMOIRE_MINUTES * 60)):
                self.demarrer()        # nouvelle conversation
            if self.proc is None:
                return message_sans_claude(), True
            self.utilise = True
            demande_brute = texte
            if self.avec_memoire:
                texte = jarvis_memoire.nouveautes(texte) + texte
            try:                                   # 2.16 : la vraie possibilité de soutien, SEULEMENT quand on en parle
                if _PARLE_SOUTIEN.search(demande_brute or ""):    # (pas dans les consignes : leur taille est surveillée)
                    import jarvis_soutien
                    if not jarvis_soutien.enfant():
                        texte = "(Information :" + getattr(jarvis_config, "CONSIGNE_SOUTIEN", "") + ")\n" + texte
            except Exception as erreur:
                print("Soutien (information pour Claude) :", erreur)
            try:                                   # règles permanentes : redonnées avec CHAQUE demande (1.74)
                import jarvis_regles
                texte = jarvis_regles.pour_claude() + texte
            except Exception as erreur_regles:
                print("Règles :", erreur_regles)
            try:                                   # modules de l'utilisateur dont le sujet est dans la demande (1.74)
                import jarvis_modules
                texte = jarvis_modules.pour_claude(demande_brute) + texte
            except Exception as erreur_modules:
                print("Modules :", erreur_modules)
            message = {"type": "user", "message": {"role": "user", "content": texte}}
            try:
                self.proc.stdin.write(json.dumps(message, ensure_ascii=False) + "\n")
                self.proc.stdin.flush()
            except Exception as erreur:
                print("Erreur d'envoi à Claude :", erreur)
                self.arreter()
                return "Je n'arrive pas à joindre Claude.", True
            fin = time.time() + delai
            while True:
                try:
                    ligne = self.sorties.get(timeout=max(0.1, fin - time.time()))
                except queue.Empty:
                    self.arreter()
                    return "Claude met trop de temps à répondre, j'abandonne cette demande.", True
                if ligne is None:
                    self.arreter()
                    return "Claude s'est arrêté, je le relance pour la prochaine demande.", True
                try:
                    donnees = json.loads(ligne)
                except Exception:
                    continue
                if donnees.get("type") == "stream_event" and morceau is not None:
                    evenement = donnees.get("event") or {}
                    delta = evenement.get("delta") or {}
                    if evenement.get("type") == "content_block_delta" and delta.get("type") == "text_delta":
                        try:
                            morceau(delta.get("text") or "")
                        except Exception:
                            pass
                    continue
                if donnees.get("type") == "user":
                    _noter_erreurs_outils(donnees)
                    continue
                if donnees.get("type") == "assistant":
                    _noter_outils_utilises(donnees)
                    continue
                if donnees.get("type") != "result":
                    continue
                self.dernier_usage = time.time()
                reponse = str(donnees.get("result") or "").strip()
                incident = jarvis_conversation.erreur_outil(reponse)
                if incident:
                    rapport("erreur", "claude", texte="Réponse technique d’outil masquée")
                    return incident, True
                if donnees.get("is_error") or not reponse:
                    print("Claude (erreur) :", _erreur_claude_sans_identifiant(donnees))
                    if _cle_en_cause(ligne):
                        self.arreter()
                        return _RETRY_SANS_CLE, True
                    etat = etat_compte_claude()
                    if etat in ("deconnecte", "sans_abonnement") or "limit" in ligne.lower():
                        return message_limite(etat), True
                    return "Claude a rencontré un problème avec cette demande.", True
                return reponse, False


_IDENTIFIANT_CLAUDE = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b|\b(?:req|msg|sess|toolu)_[\w-]{6,}", re.I)


def _erreur_claude_sans_identifiant(donnees):
    """2.17 (confidentialité des rapports) : ce que le journal garde d'une réponse en erreur de Claude. Jamais la ligne
    JSON brute (elle porte session_id, uuid, coûts et parfois le texte de la demande) : seulement la nature de l'erreur
    et le début de son message, sans identifiant."""
    try:
        message = _IDENTIFIANT_CLAUDE.sub("[identifiant]", " ".join(str(donnees.get("result") or "").split()))[:200]
        nature = re.sub(r"[^\w-]", "", str(donnees.get("subtype") or ""))[:40]
        return f"nature={nature or 'inconnue'} ; erreur={bool(donnees.get('is_error'))} ; message={message or '(vide)'}"
    except Exception:
        return "détail illisible"


def _sortie_sans_identifiant(texte):
    """2.17 : une sortie illisible de Claude (pas du JSON) : son début seulement, sans identifiant de session."""
    t = " ".join(str(texte or "").split())
    t = re.sub(r"[\"']?\b(?:session_?id|uuid|request_?id)\b[\"']?\s*[:=]\s*[\"']?[\w.-]{4,}[\"']?", "[identifiant]", t, flags=re.I)
    return _IDENTIFIANT_CLAUDE.sub("[identifiant]", t)[:300]


def _noter_outils_utilises(donnees):
    """Sécurité (2.04) : Claude vient de lire Internet ou un fichier avec ses outils. Ce qu'il a lu est un contenu
    extérieur : jarvis_contenu_externe le retient (rien n'est écrit en mémoire à cause de lui)."""
    try:
        for bloc in (donnees.get("message") or {}).get("content") or []:
            if isinstance(bloc, dict) and bloc.get("type") == "tool_use":
                import jarvis_contenu_externe
                jarvis_contenu_externe.outil_utilise(str(bloc.get("name") or ""))
    except Exception:
        pass


def _noter_erreurs_outils(donnees):
    """Rapports : l'erreur EXACTE (nettoyée par anonymiser) d'un outil de Claude qui échoue ou qui est bloqué.
    Sans cela, le rapport ne garde que la phrase de Jarvis (« la sécurité a planté ») et on ne sait pas pourquoi."""
    try:
        contenu = (donnees.get("message") or {}).get("content")
        if not isinstance(contenu, list) or jarvis_rapports is None:
            return
        for bloc in contenu:
            if not (isinstance(bloc, dict) and bloc.get("type") == "tool_result" and bloc.get("is_error")):
                continue
            texte = bloc.get("content")
            if isinstance(texte, list):
                texte = " ".join(str(b.get("text", "")) for b in texte if isinstance(b, dict))
            jarvis_rapports.erreur("outil de Claude", texte=str(texte or "")[:400])
    except Exception:
        pass


SANS_CLAUDE = ("Pour cette demande, j'ai besoin de Claude, qui n'est pas installé sur ce PC. "
               "Je réponds quand même aux commandes immédiates : l'heure, la météo, les minuteurs, les fenêtres, l'ouverture des applications. "
               "Pour ajouter Claude, ouvre mes Réglages, rubrique Accueil, page Assistants IA, et clique sur Installer Claude, puis sur Connecter mon compte. "
               "Pour avoir un assistant IA gratuit (mais limité), dis : branche Gemini, et je te guide pas à pas. "
               "Si tu ne veux plus entendre cette explication, dis « ne me le répète plus ».")
SANS_CLAUDE_SILENCE = "Je ne peux pas faire ça sans Claude."
# Gemini est déjà branché : cette demande est une action sur le PC, que seul Claude peut faire (pas de rappel Gemini)
SANS_CLAUDE_ACTION = ("Je n'ai pas reconnu de commande locale pour cette demande. "
                      "Je réponds quand même aux commandes immédiates : l'heure, la météo, les minuteurs, les fenêtres, "
                      "l'ouverture des applications. Pour ajouter Claude, ouvre mes Réglages, rubrique Accueil, page Assistants IA.")
_derniers_messages = {}


_FICHIER_MESSAGES_DITS = jarvis_config.chemin("messages_dits.json")
# Seulement quand Jarvis tourne vraiment (mis à vrai au démarrage) : les essais qui appellent ces fonctions ne lisent
# ni n'écrivent le fichier (sinon un essai changeait la réponse du suivant, et écrivait dans les vrais fichiers).
_MESSAGES_SUR_DISQUE = False


def _une_fois_par_heure(cle, duree=3600):
    """True si ce message complet n'a pas été dit depuis une heure (sinon on donne la version courte).
    08/12/2026 (bilan des conversations : « Claude est installé, mais pas encore relié... » au début de presque chaque
    réponse de Gemini) : le moment est gardé sur le disque, pour qu'un redémarrage de Jarvis ne le fasse pas redire."""
    maintenant = time.time()
    if _MESSAGES_SUR_DISQUE and not _derniers_messages.get("_charge"):
        _derniers_messages["_charge"] = 1
        try:
            with open(_FICHIER_MESSAGES_DITS, encoding="utf-8") as f:
                lu = json.load(f)
            for k, v in (lu.items() if isinstance(lu, dict) else []):
                if isinstance(v, (int, float)) and v > _derniers_messages.get(k, 0):
                    _derniers_messages[k] = v
        except (OSError, ValueError):
            pass
    if (cle not in _derniers_messages if duree is None else maintenant - _derniers_messages.get(cle, 0) > duree):
        _derniers_messages[cle] = maintenant
        if _MESSAGES_SUR_DISQUE:
            try:
                with open(_FICHIER_MESSAGES_DITS, "w", encoding="utf-8") as f:
                    json.dump({k: v for k, v in _derniers_messages.items() if k != "_charge"}, f)
            except OSError:
                pass
        return True
    return False


# --- Claude ne peut pas répondre à cause du COMPTE : la vraie raison, dite une seule fois ---------------------------
# Rapports du 26 au 29/11/2026 (5 PC) : « limite atteinte » répété, et dit à tort juste après l'installation de Claude
# (compte pas encore relié, ou compte gratuit : Claude Code demande un abonnement, voir code.claude.com/docs/en/setup).
ABONNEMENTS_CLAUDE = ("pro", "max", "ultra", "team", "enterprise")
REDIRE_COMPTE_S = 6 * 3600        # le message complet n'est redit qu'après 6 heures
_compte = {"quand": 0.0, "etat": ""}
_proposition = {"action": None, "fin": 0.0}     # ce que fera un « oui » tardif (demande écrite : 20 s ne suffisent pas)
_MSG_COMPTE = {     # état : (complet tu, complet vous, court tu, court vous)
    "limite": (
        "Claude a atteint sa limite d'utilisation : elle se remet à zéro toute seule. Pour continuer tout de suite, "
        "je peux te montrer comment brancher un assistant gratuit : dis oui.",
        "Claude a atteint sa limite d'utilisation : elle se remet à zéro toute seule. Pour continuer tout de suite, "
        "je peux vous montrer comment brancher un assistant gratuit : dites oui.",
        "Claude est encore à sa limite. Les commandes locales restent disponibles.",
        "Claude est encore à sa limite. Vous pouvez toujours utiliser les commandes locales."),
    "deconnecte": (
        "Claude est installé, mais pas encore relié à ton compte. Dis oui, et j'ouvre mes réglages pour le connecter.",
        "Claude est installé, mais pas encore relié à votre compte. Dites oui, et j'ouvre mes réglages pour le connecter.",
        "Claude n'est pas relié à ton compte. Les commandes locales restent disponibles.",
        "Claude n'est pas relié à votre compte. Les commandes locales restent disponibles."),
    "sans_abonnement": (
        "Ton compte Claude est un compte gratuit, et Claude ne marche avec moi qu'avec un abonnement. "
        "Pour brancher une IA gratuite à la place, dis oui.",
        "Votre compte Claude est un compte gratuit, et Claude ne marche avec moi qu'avec un abonnement. "
        "Pour brancher une IA gratuite à la place, dites oui.",
        "Le compte gratuit de Claude ne permet pas cette demande.",
        "Votre compte gratuit de Claude ne permet pas cette demande."),
}


def etat_compte_claude(force=False):
    """« absent », « deconnecte », « sans_abonnement », « ok », ou « » si on ne sait pas. Gardé 5 minutes.
    Rien n'est gardé ni affiché du compte lui-même."""
    if not force and _compte["quand"] and time.time() - _compte["quand"] < (300 if _compte["etat"] == "ok" else 45):
        return _compte["etat"]
    etat = ""
    try:
        if not os.path.exists(CLAUDE_EXE):
            etat = "absent"
        else:
            r = subprocess.run([CLAUDE_EXE, "auth", "status"], capture_output=True, text=True, timeout=20,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                               encoding="utf-8", errors="replace")
            d = json.loads(r.stdout or "{}")
            if not isinstance(d, dict) or not isinstance(d.get("loggedIn"), bool):
                etat = ""                       # réponse illisible : on ne conclut rien
            elif not d.get("loggedIn"):
                etat = "deconnecte"
            elif d.get("authMethod") != "claude.ai":
                etat = "ok"                     # clé d'API ou autre fournisseur : pas d'abonnement à vérifier
            else:
                abo = str(d.get("subscriptionType") or "").strip().lower()
                etat = "" if abo in ("", "none", "null") else ("sans_abonnement" if abo == "free" else "ok")
    except Exception as erreur:
        print("Compte Claude (vérification) :", type(erreur).__name__, erreur)
    _compte.update(quand=time.time(), etat=etat)
    return etat


def message_limite(etat=None):
    """Claude ne peut pas répondre à cause du compte : le message COMPLET, avec la vraie raison (limite atteinte, compte
    pas relié, compte gratuit). C'est proposer_un_assistant qui décide de le dire en entier (une fois) ou en court."""
    if etat is None:
        etat = etat_compte_claude()
    if etat not in ("deconnecte", "sans_abonnement"):
        etat = "limite"
    return _MSG_COMPTE[etat][1 if jarvis_personnalite.vouvoiement() else 0]


def _etat_du_message(reponse):
    """L'état (« limite », « deconnecte », « sans_abonnement ») dont ce texte est le message, ou None."""
    r = str(reponse or "")
    for etat, textes in _MSG_COMPTE.items():
        if r in textes:
            return etat
    return None


_verrou_avis_ia = threading.RLock()


def _repere_ia(nom):
    import hashlib
    profil = str(jarvis_commandes._profil_ctx() or "principal")
    return nom + "_" + hashlib.sha256(profil.encode("utf-8")).hexdigest()[:16]


def _sans_relance_ia():
    with _verrou_avis_ia:
        if _MESSAGES_SUR_DISQUE and not _derniers_messages.get("_charge"):
            _une_fois_par_heure("_lecture_avis", float("inf"))
        return bool(_derniers_messages.get(_repere_ia("refus_ia")))


def _ne_plus_proposer_ia():
    with _verrou_avis_ia:
        _une_fois_par_heure(_repere_ia("refus_ia"), 0)
        _proposition.update(action=None, fin=0.0)


def _avis_quota_224(module, raison):
    """Le basculement normal a déjà été tenté. Un seul conseil par profil, sans créer de compte."""
    if "a atteint sa limite" not in raison:
        return None
    try:
        d = module.charger()
        actifs = [c for c in d.get("comptes", []) if c.get("actif", True) and
                  (c.get("cle") or module.sur_ce_pc(c)) and (d.get("consentement") or module.sur_ce_pc(c))]
        if len(actifs) != 1 or module._pourquoi_pause(actifs[0]) != "a atteint sa limite":
            return None
        c = actifs[0]
        if c.get("pause_jusqua",0) <= time.time():
            return None
        nom = module.PAR_ID.get(c.get("fournisseur"),{}).get("nom","")
        nom = re.split(r"\s*\(",nom)[0] or "L'assistant"
        gemini = c.get("fournisseur") == "gemini"
        court = ("Gemini est encore à sa limite gratuite" if gemini else nom + " est encore à sa limite")
        with _verrou_avis_ia:
            if _sans_relance_ia() or not _une_fois_par_heure(_repere_ia("quota_explique"), None):
                return court + ". Les fonctions locales restent disponibles."
        debut = "La limite gratuite de Gemini est atteinte." if gemini else nom + " a atteint sa limite."
        dire = "Dites" if jarvis_personnalite.vouvoiement() else "Dis"
        return (debut + " Les fonctions locales, comme les minuteurs, restent disponibles. " +
                dire + " « ouvre les assistants » pour ajouter d'autres assistants, y compris gratuits. "
                "Ils pourront prendre le relais automatiquement, chacun dans sa limite.")
    except Exception:
        return None


def message_sans_claude(demande=""):
    """Invitation ponctuelle, seulement si aucun assistant n’est enregistré."""
    import jarvis_sans_ia

    def inviter():
        silence = os.path.exists(__import__("jarvis_compte").chemin("silence_claude.flag"))
        if silence or jarvis_enfant.actif() or jarvis_extras.invite() or _sans_relance_ia():
            return False
        try:
            import jarvis_assistants
            if jarvis_assistants.charger().get("comptes"):
                return False
            with _verrou_avis_ia:
                return _une_fois_par_heure(_repere_ia("invitation_ia"), None)
        except Exception:
            return False
    return jarvis_sans_ia.phrase(jarvis_personnalite.vouvoiement(), inviter, demande)


def _gemini_branche():
    """Vrai si un compte Gemini est enregistré sur ce PC."""
    try:
        import jarvis_assistants
        return any(c.get("fournisseur") == "gemini" for c in jarvis_assistants.charger().get("comptes", []))
    except Exception:
        return False


SANS_CLAUDE_COURT = ("Je ne sais pas encore faire ça sans Claude. Dis « qu'est-ce que tu sais faire » pour la liste, "
                     "ou « branche Gemini » pour brancher une IA gratuite.")
SANS_CLAUDE_COURT_ACTION = "Je n’ai pas reconnu cette commande. Essaie « qu’est-ce que tu sais faire »."


# --- Secours : un autre assistant, seulement si Claude est absent, déconnecté ou à sa limite -------------
_CLAUDE_INDISPONIBLE = ("Claude a rencontré un problème avec cette demande.", "Je n'arrive pas à joindre Claude.",
                        "Cette demande a besoin de Claude, que je n'ai pas sur ce PC.", SANS_CLAUDE_COURT,
                        SANS_CLAUDE_COURT_ACTION)


def _limite(reponse):
    return _etat_du_message(reponse) is not None


def _ouvrir_assistants():
    try:
        import jarvis_reglages_ui
        jarvis_reglages_ui._fenetre["page"] = "Assistants"
        jarvis_reglages_ui.ouvrir()
        return True
    except Exception as erreur:
        print("Assistants :", erreur)
        return False


def _montrer_assistants():
    """Après « oui » : ouvre les réglages sur l'onglet Assistants, et dit quoi y faire."""
    _proposition.update(action=None, fin=0.0)
    if not _ouvrir_assistants():
        return "Je n'arrive pas à ouvrir mes réglages. Fais un clic droit sur moi, puis Réglages, rubrique Accueil, page Assistants IA."
    if jarvis_personnalite.vouvoiement():
        return ("J'ouvre mes réglages, onglet Assistants. Dans « Gratuits », choisissez Gemini ou Groq et suivez les étapes : "
                "c'est gratuit, sans carte bancaire.")
    return ("J'ouvre mes réglages, onglet Assistants. Dans « Gratuits », choisis Gemini ou Groq et suis les étapes : "
            "c'est gratuit, sans carte bancaire.")


def _connecter_claude():
    """Après « oui » quand Claude est installé mais pas relié : ouvre les réglages, là où se trouve le bouton."""
    _proposition.update(action=None, fin=0.0)
    _compte["quand"] = 0.0                       # le compte sera revérifié à la prochaine demande
    if not _ouvrir_assistants():
        return "Je n'arrive pas à ouvrir mes réglages. Fais un clic droit sur moi, puis Réglages, rubrique Accueil, page Assistants IA."
    if jarvis_personnalite.vouvoiement():
        return "J'ouvre mes réglages, onglet Assistants : Claude est tout en haut. Cliquez sur Connecter mon compte."
    return "J'ouvre mes réglages, onglet Assistants : Claude est tout en haut. Clique sur Connecter mon compte."


def proposer_un_assistant(reponse):
    """Claude ne peut pas répondre à cause du compte, et personne d'autre n'a répondu. UNE fois (puis plus pendant 6 heures,
    tant que la raison ne change pas) : la vraie raison et une seule action (« dis oui »). Ensuite : une phrase très courte.
    Jamais de proposition en mode enfant ni invité. Renvoie le message à dire (inchangé si ce n'est pas un message de compte)."""
    etat = _etat_du_message(reponse)
    if not etat:
        return reponse
    i = 1 if jarvis_personnalite.vouvoiement() else 0
    court = _MSG_COMPTE[etat][2 + i]
    try:
        import jarvis_enfant
        import jarvis_extras
        if jarvis_enfant.actif() or jarvis_extras.invite():
            return court
    except Exception:
        return court
    if _sans_relance_ia() or not _une_fois_par_heure("compte_" + etat, REDIRE_COMPTE_S):
        return court
    ouvrir = _connecter_claude if etat == "deconnecte" else _montrer_assistants
    profil = jarvis_commandes._profil_ctx()
    sujet = jarvis_commandes._dernier_sujet_confirmation
    def action():
        if _proposition.get("action") is not action:
            return "Je n'ai plus cette question en attente."
        fin = _proposition["fin"]
        _proposition.update(action=None, fin=0.0)
        if (not 0 < fin - time.time() <= 300 or sujet is not jarvis_commandes._dernier_sujet_confirmation
                or profil != jarvis_commandes._profil_ctx() or jarvis_enfant.actif() or jarvis_extras.invite()):
            return "Je n'ai plus cette question en attente."
        return ouvrir()
    def refuser():
        if (_proposition.get("action") is action and 0 < _proposition["fin"] - time.time() <= 300
                and profil == jarvis_commandes._profil_ctx() and not jarvis_enfant.actif() and not jarvis_extras.invite()):
            _ne_plus_proposer_ia()
    action.refuser_ia = refuser
    _proposition.update(action=action, fin=time.time() + 300)
    jarvis_commandes.demander_confirmation(action)
    return _MSG_COMPTE[etat][i]


def claude_indisponible(reponse):
    """Vrai si la réponse est l'un des messages « Claude n'est pas là / pas relié / à sa limite »."""
    r = str(reponse or "")
    import jarvis_sans_ia
    return r in _CLAUDE_INDISPONIBLE or jarvis_sans_ia.est(r) or r == SANS_CLAUDE or r == SANS_CLAUDE_SILENCE or r == SANS_CLAUDE_ACTION or _limite(r)


_OUI_SEUL = re.compile(r"^\W*(?:oui|ouais|non|ok|okay|d'accord|si|vas-y|c'est ça)\W*$", re.I)


def rattrapage_local(demande):
    """Claude ne peut pas répondre (absent, pas relié, à sa limite) : ce que Jarvis peut encore faire tout seul.
    Renvoie la phrase à dire, ou None. Vu dans les rapports : « … réponds-moi à ma question. Quelle heure est-il ? »,
    « oui » dit tout seul, « lance l'application … »."""
    texte = str(demande or "").strip()
    if not texte:
        return None
    if re.fullmatch(r"\W*non\W*", texte, re.I):
        refuser = getattr(_proposition.get("action"), "refuser_ia", None)
        if callable(refuser):
            refuser()
    if not _OUI_SEUL.match(texte) or re.fullmatch(r"\W*non\W*", texte, re.I):
        _proposition.update(action=None, fin=0.0)
    if _OUI_SEUL.match(texte):
        if (_proposition["action"] and time.time() < _proposition["fin"]
                and not re.match(r"^\W*non\W*$", texte, re.I)):
            return _proposition["action"]()            # « oui » à « dis oui », même après les 20 secondes
        return ("Je n'ai pas de question en attente. Redites-moi votre demande en entier."
                if jarvis_personnalite.vouvoiement() else
                "Je n'ai pas de question en attente. Redis-moi ta demande en entier.")
    phrases = [p for p in re.split(r"(?<=[.?!…])\s+", texte) if p.strip()]
    if len(phrases) >= 2:                              # plusieurs phrases : la dernière est souvent la vraie demande
        try:
            locale = jarvis_commandes.relecture_sans_action(phrases[-1])
            if locale:
                print("Rattrapage : dernière phrase traitée sans Claude :", phrases[-1][:80])
                return locale
        except Exception as erreur:
            print("Rattrapage :", erreur)
    try:
        import jarvis_assistants
        locale = jarvis_assistants.reponse_action(texte, os.path.exists(CLAUDE_EXE))
        if locale:                                     # ouvrir une application introuvable : Jarvis le dit lui-même
            return locale
    except Exception as erreur:
        print("Rattrapage :", erreur)
    return None


LIMITE_CONNUE_S = 300                         # comme la vérification du compte : 5 minutes
_limite_connue = {"message": "", "quand": 0.0, "compte": ""}


def _etat_compte_sans_erreur():
    try:
        return str(etat_compte_claude() or "")
    except Exception:
        return ""


def demander_avec_secours(message, demande, longue=False, morceau=None):
    """Claude d'abord, toujours. Si Claude est indisponible (absent, pas relié, à sa limite) ET que l'utilisateur a
    branché un autre assistant (onglet « Assistants », avec son accord), la question seule (sans les notes internes de
    Jarvis) part vers cet assistant : il sert aussi d'assistant unique pour ceux qui n'ont pas Claude du tout.
    Jamais en mode enfant ni en mode invité. Renvoie (réponse, erreur), comme claude.demander."""
    _origine_tour.moteur = 'claude'
    try:                                   # essai oral : on fait comme si Claude était à sa limite (voir jarvis_assistants)
        import jarvis_assistants as _essai
        if _essai.essai_actif() and not longue:
            locale = _essai.reponse_action(demande, os.path.exists(CLAUDE_EXE))
            if locale:                                 # ouvrir une application : jamais pour l'assistant de secours
                _origine_tour.moteur = "local"
                return locale, False
            dit = _essai.tour_de_essai(demande)
            if dit:
                _origine_tour.moteur = "secours"
                return dit, False
    except Exception as erreur_essai:
        print("Essai assistants :", erreur_essai)
    sauter = None
    t_etape = time.time()
    try:                                   # 1.75 : compte déjà connu comme inutilisable (vérifié il y a moins de 5 min) :
        etat_connu = _compte.get("etat") or ""
        if time.time() - (_compte.get("quand") or 0) >= 300:
            # 05/12/2026 (rapport du PC fca49c : Claude installé mais pas relié, une demande sur trois attendait une
            # minute) : après 5 minutes, on ne redemande plus à Claude lui-même s'il marche (60 s d'attente) ; on revérifie
            # seulement le compte, ce qui prend une ou deux secondes. Dès que le compte est relié, Claude reprend.
            etat_connu = (etat_compte_claude(force=True)
                          if etat_connu in ("absent", "deconnecte", "sans_abonnement") else "")
        if etat_connu in ("absent", "deconnecte", "sans_abonnement"):   # on ne perd pas de temps à interroger Claude
            texte_etat = message_limite(etat_connu) if etat_connu != "absent" else ""
            if texte_etat and claude_indisponible(texte_etat):
                sauter = texte_etat
            elif etat_connu == "absent":
                sauter = message_sans_claude(demande)
                if not claude_indisponible(sauter):
                    sauter = None
    except Exception as erreur_saut:
        print("Saut de Claude :", erreur_saut)
        sauter = None
    _chrono_noter("compte", t_etape)
    t_etape = time.time()
    # 2.17 (défaut du parc) : Claude vient de dire qu'il est à sa limite : on ne le rappelle pas à chaque phrase (plusieurs
    # secondes perdues à chaque fois) ; pendant LIMITE_CONNUE_S, Jarvis passe tout de suite au local puis au secours
    # (si l'état du compte a changé entre-temps, relié ou abonné par exemple, Claude est redemandé tout de suite)
    if not sauter and _limite_connue["message"] and time.time() - _limite_connue["quand"] < LIMITE_CONNUE_S:
        if _etat_compte_sans_erreur() == _limite_connue["compte"]:
            sauter, etat_connu = _limite_connue["message"], "limite connue"
        else:
            _limite_connue.update(message="", quand=0.0)
    if sauter:
        reponse, erreur = sauter, True
        print("Claude sauté : compte inutilisable (", etat_connu, ")")
    else:
        reponse, erreur = claude.demander(message, morceau=morceau)
        if not erreur and not longue:
            import jarvis_langage
            reponse = jarvis_langage.reponse_francaise(demande, reponse)
        if erreur and _etat_du_message(reponse) == "limite":
            _limite_connue.update(message=reponse, quand=time.time(), compte=_etat_compte_sans_erreur())
        else:
            _limite_connue.update(message="", quand=0.0)
    _chrono_noter("claude", t_etape)
    if not erreur or not claude_indisponible(reponse):
        return reponse, erreur
    if not longue:
        t_etape = time.time()
        rattrape = rattrapage_local(demande)           # ce que Jarvis sait encore faire sans Claude
        _chrono_noter("rattrapage", t_etape)
        if rattrape:
            _origine_tour.moteur = "local"
            return rattrape, False
    module = None
    t_etape = time.time()
    try:
        import jarvis_assistants
        module = jarvis_assistants
        if jarvis_assistants.utilisable_maintenant():
            if not longue:                             # ouvrir une application : l'assistant de secours n'a pas accès au PC
                locale = jarvis_assistants.reponse_action(demande, os.path.exists(CLAUDE_EXE))
                if locale:
                    print("Secours : réponse locale (ouverture d'application non trouvée)")
                    _origine_tour.moteur = "local"
                    return locale, False
            _origine_tour.moteur = "secours"
            texte = nom = ""
            if not longue:                             # 2.20 : l'écran est montré aussi aux autres assistants
                try:
                    import jarvis_vision
                    if jarvis_vision.concerne_ecran(demande):
                        texte, nom, raison_ecran = jarvis_vision.repondre(demande)
                        if not texte and raison_ecran:     # personne ne peut regarder : Jarvis dit pourquoi
                            print("Secours : écran illisible pour les assistants")
                            _origine_tour.moteur = "local"
                            return raison_ecran, False
                except Exception as erreur_vision:
                    print("Vision :", type(erreur_vision).__name__, erreur_vision)
            if not texte:
                texte, nom, _ = (jarvis_assistants.demander(demande, True) if longue
                                 else jarvis_assistants.demander(demande))
            if texte:
                print("Secours :", nom)
                _secours_dernier["nom"] = str(nom or "")
                _origine_tour.moteur = _qui_a_repondu(str(nom)) if nom else "secours"
                if os.path.exists(CLAUDE_EXE) and _une_fois_par_heure("secours_annonce", REDIRE_COMPTE_S):
                    if _compte.get("etat") == "deconnecte" and not _sans_relance_ia():
                        # 04/12/2026 (4 PC avec Claude installé mais pas relié) : on dit pourquoi, et comment le relier
                        relier = ("Dites « connecte Claude » pour le relier." if jarvis_personnalite.vouvoiement()
                                  else "Dis « connecte Claude » pour le relier.")
                        return (f"Claude est installé, mais pas encore relié à un compte : je passe par {nom}. "
                                f"{relier} {texte}"), False
                    return f"Claude n'est pas disponible, je passe par {nom}. {texte}", False   # dit une seule fois
                return texte, False
    except Exception as erreur_secours:
        print("Secours :", erreur_secours)
    finally:
        _chrono_noter("assistants", t_etape)
    if not longue:                                 # personne pour répondre : Jarvis cherche lui-même (Wikipédia)
        t_etape = time.time()
        trouve = recherche_seule(demande)
        _chrono_noter("wikipedia", t_etape)
        if trouve:
            _origine_tour.moteur = "wikipedia"
            return trouve, False
    raison = _raison_assistants(module) if module else ""
    if raison:                                     # des assistants sont branchés mais bloqués : dire pourquoi et quoi faire
        print("Secours : assistants indisponibles :", raison)
        return raison, erreur
    return proposer_un_assistant(reponse), erreur  # limite de Claude : une solution, pas seulement le constat


def recherche_seule(demande):
    """Une question de savoir (capitale, hauteur, qui a inventé, c'est quoi...) : la réponse de Wikipédia, ou None.
    Jamais en mode enfant (Wikipédia n'est pas filtré pour les enfants) ni invité."""
    try:
        import jarvis_enfant
        import jarvis_extras
        if jarvis_enfant.actif() or jarvis_extras.invite():
            return None
        import jarvis_recherche
        return jarvis_recherche.repondre(demande)
    except Exception as erreur:
        print("Recherche seule :", type(erreur).__name__, erreur)
        return None


def _raison_assistants(module):
    """Assistants branchés mais tous bloqués : la raison (complète une fois par heure, courte ensuite), ou « »."""
    try:
        import jarvis_enfant
        import jarvis_extras
        if jarvis_enfant.actif() or jarvis_extras.invite():
            return ""
        raison = module.pourquoi_indisponible()
    except Exception as erreur:
        print("Raison assistants :", erreur)
        return ""
    if not raison:
        return ""
    quota = _avis_quota_224(module, raison)
    if quota:
        return quota
    try:                                   # 1.78 : Gemini est le seul assistant et sa limite gratuite est atteinte
        minutes = module.gemini_seul_a_sa_limite()
    except Exception:
        minutes = None
    if minutes:
        if _une_fois_par_heure("quota_gemini", 3 * 3600):          # dit clairement une fois, puis très court
            return (f"La limite gratuite de Gemini est atteinte. Elle revient dans environ {minutes}. D'ici là, je reste "
                    "avec mes fonctions locales : l'heure, la météo, les minuteurs, la musique et les applications.")
        return "Gemini est encore à sa limite gratuite : je reste sur mes fonctions locales."
    vous = bool(jarvis_personnalite.vouvoiement())
    if _une_fois_par_heure("raison_assistants"):
        suite = (" Pour les vérifier, dites : ouvre les assistants." if vous
                 else " Pour les vérifier, dis : ouvre les assistants.")
        texte = raison + suite
    else:
        texte = raison + (" Dites « ouvre les assistants »." if vous else " Dis « ouvre les assistants ».")
    texte += " Les minuteurs et le bilan du PC restent disponibles."
    if vous:
        texte = texte.replace("Tes assistants", "Vos assistants").replace("et tes assistants", "et vos assistants").replace("ton accord", "votre accord")
        texte = texte.replace("(vérifie Internet", "(vérifiez Internet")     # 2.17 : la raison « injoignable » restait au tutoiement
    return texte


claude = ClaudeContinu()


def oublier_conversation():
    """Oublie le dialogue local et relance Claude en arrière-plan."""
    jarvis_contexte.nouvelle_conversation()
    try:
        import jarvis_assistants
        jarvis_assistants.oublier()
    except Exception:
        pass
    threading.Thread(target=claude.demarrer, daemon=True).start()


def _tuer(proc):
    """Arrête un programme et ceux qu'il a lancés."""
    try:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def demander_a_claude(demande, consignes=CONSIGNES, delai=DELAI_MAX_CLAUDE):
    r = _demander_a_claude_une_fois(demande, consignes, delai)
    if r[0] == _RETRY_SANS_CLE:
        r = _demander_a_claude_une_fois(demande, consignes, delai)
    return r


def _demander_a_claude_une_fois(demande, consignes=CONSIGNES, delai=DELAI_MAX_CLAUDE):
    """Demande ponctuelle (programme lancé pour une seule question), utilisée pour
    le point du jour, qui a ses propres consignes et le modèle le plus puissant.
    Renvoie (réponse, erreur)."""
    global proc_ponctuel
    if not os.path.exists(CLAUDE_EXE):
        return "Pour ça, j'ai besoin de Claude, qui n'est pas installé sur ce PC. Je n'ai rien fait.", True
    commande = [
        CLAUDE_EXE,
        "-p", demande,
        "--append-system-prompt", consignes,
        "--permission-mode", MODE_PERMISSIONS,
        "--output-format", "json",
        "--model", MODELE_POINT_DU_JOUR,
        *OPTIONS_LEGERES, "--tools", OUTILS_POINT_DU_JOUR,
    ]
    proc = None
    try:
        proc = proc_ponctuel = subprocess.Popen(
            commande,
            cwd=DOSSIER_JARVIS,
            env=_env_claude(),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        sortie, erreurs = proc.communicate(timeout=delai)
    except subprocess.TimeoutExpired:
        _tuer(proc)
        return "Claude met trop de temps à répondre, j'abandonne cette demande.", True
    except Exception as erreur:
        print("Erreur Claude :", erreur)
        return "Je n'arrive pas à joindre Claude.", True
    finally:
        proc_ponctuel = None

    sortie = (sortie or "").strip()
    try:
        donnees = json.loads(sortie)
    except Exception:
        donnees = None
    if not donnees:
        if _cle_en_cause((erreurs or "") + sortie):
            return _RETRY_SANS_CLE, True
        print("Claude (erreurs) :", _sortie_sans_identifiant((erreurs or "").strip() or sortie))
        if "limit" in ((erreurs or "") + sortie).lower():
            return proposer_un_assistant(message_limite()), True
        return "Claude ne m'a pas répondu.", True
    reponse = str(donnees.get("result") or "").strip()
    incident = jarvis_conversation.erreur_outil(reponse)
    if incident:
        rapport("erreur", "claude", texte="Réponse technique d’outil masquée")
        return incident, True
    if donnees.get("is_error") or not reponse:
        print("Claude (erreur) :", _erreur_claude_sans_identifiant(donnees))
        if _cle_en_cause(sortie):
            return _RETRY_SANS_CLE, True
        return "Claude a rencontré un problème avec cette demande.", True
    return re.sub(r"[*_#`>]", "", reponse), False


proc_mission = None           # programme Claude de l'étape de mission en cours (pour pouvoir l'arrêter)


def demander_mission(demande, consignes, delai=DELAI_MAX_CLAUDE, outils=None):
    r = _demander_mission_une_fois(demande, consignes, delai, outils)
    if r[0] == _RETRY_SANS_CLE:
        r = _demander_mission_une_fois(demande, consignes, delai, outils)
    return r


def _demander_mission_une_fois(demande, consignes, delai=DELAI_MAX_CLAUDE, outils=None):
    """Une étape de mission (jarvis_mission.py) : Claude avec les outils habituels de Jarvis ET le garde-fou des permissions
    (le même --settings que la conversation), arrêtable par arreter_mission(). Renvoie (réponse, erreur)."""
    global proc_mission
    if not os.path.exists(CLAUDE_EXE):
        return "Pour ça, j'ai besoin de Claude, qui n'est pas installé sur ce PC. Je n'ai rien fait.", True
    commande = [
        CLAUDE_EXE, "-p", demande,
        "--append-system-prompt", consignes,
        "--permission-mode", MODE_PERMISSIONS,
        "--output-format", "json",
        "--model", MODELE,
        "--settings", _reglages_garde(),
        *OPTIONS_LEGERES, "--tools", outils or OUTILS,
    ]
    proc = None
    try:
        proc = proc_mission = subprocess.Popen(
            commande, cwd=DOSSIER_JARVIS, env=_env_claude(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        sortie, erreurs = proc.communicate(timeout=delai)
    except subprocess.TimeoutExpired:
        _tuer(proc)
        return "Claude met trop de temps à répondre.", True
    except Exception as erreur:
        print("Erreur Claude (mission) :", erreur)
        return "Je n'arrive pas à joindre Claude.", True
    finally:
        proc_mission = None
    sortie = (sortie or "").strip()
    try:
        donnees = json.loads(sortie)
    except Exception:
        donnees = None
    if not donnees:
        if _cle_en_cause((erreurs or "") + sortie):
            return _RETRY_SANS_CLE, True
        print("Claude (mission, erreurs) :", _sortie_sans_identifiant((erreurs or "").strip() or sortie))
        if "limit" in ((erreurs or "") + sortie).lower():
            return "Tu as atteint la limite d'utilisation de Claude pour le moment.", True
        return "Claude ne m'a pas répondu.", True
    reponse = str(donnees.get("result") or "").strip()
    incident = jarvis_conversation.erreur_outil(reponse)
    if incident:
        rapport("erreur", "claude", texte="Réponse technique d’outil masquée")
        return incident, True
    if donnees.get("is_error") or not reponse:
        print("Claude (mission, erreur) :", _erreur_claude_sans_identifiant(donnees))
        if _cle_en_cause(sortie):
            return _RETRY_SANS_CLE, True
        return "Claude a rencontré un problème avec cette étape.", True
    return re.sub(r"[*_#`>]", "", reponse), False


def arreter_mission():
    """Coupe tout de suite l'étape de mission en cours."""
    proc = proc_mission
    if proc is not None:
        _tuer(proc)


def _enumerer(elements):
    """« a, b et c »"""
    return elements[0] if len(elements) == 1 else ", ".join(elements[:-1]) + " et " + elements[-1]


def question_point_du_jour():
    sujets, site = jarvis_config.SUJETS, jarvis_config.SITE
    t = time.localtime()
    date = f"{JOURS[t.tm_wday]} {t.tm_mday} {MOIS[t.tm_mon - 1]} {t.tm_year}"
    # La météo est relevée directement (Open-Meteo) : fiable, et autant de recherches en moins
    meteo = commande_instantanee(["quelle est la météo"])
    # Titres du jour et page du site suivi, lus directement depuis le PC (voir jarvis_sources.py)
    actus = jarvis_sources.actualites()
    page = jarvis_sources.page_du_site(site["adresse"]) if site else ""
    nom_site = (site.get("nom") or site["adresse"]) if site else ""
    if meteo:
        meteo = (" Pour la météo, n'effectue aucune recherche : voici le relevé vérifié, "
                 f"à reformuler naturellement : « {meteo} »")
    return (
        f"Nous sommes le {date}, c'est la date exacte. "
        "Fais-moi le point du jour, dans cet ordre : "
        f"la météo du jour à {VILLE_METEO}, et pas celle d'une autre position ; "
        "les principales actualités en France et dans le monde"
        + (", choisies parmi les titres de grands médias relevés à l'instant, donnés à la fin de ce message "
           "(garde les cinq à sept plus importantes, et fais une recherche web si tu as besoin d'un détail)"
           if actus else "")
        + "".join(" ; " + sujet for sujet in sujets)
        + ((f" ; et enfin les articles sur {site.get('sujet') or 'tes sujets'} publiés aujourd'hui "
            f"sur {nom_site}, d'après sa page d'accueil relevée à l'instant et donnée à la fin de ce message "
            f"(n'essaie pas d'ouvrir ce site toi-même ; la date d'aujourd'hui s'y écrit "
            f"{t.tm_mday:02d}-{t.tm_mon:02d})") if site and page else
           (f" ; et enfin les articles sur {site.get('sujet') or 'tes sujets'} publiés aujourd'hui "
            f"sur le site {site['adresse']}, que tu consultes directement") if site else "")
        + ". Fais une vraie recherche web pour chaque autre rubrique"
        + (", y compris une recherche dédiée " + _enumerer(["pour " + sujet for sujet in sujets])
           if sujets else "") + ". "
        "Vérifie que chaque information date bien d'aujourd'hui ou d'hier, qu'elle vient "
        "d'un média sérieux et qu'elle contient un nom, un lieu ou un chiffre précis. "
        "Si tu n'es pas sûr d'une information, ne la donne pas. "
        "Si tu trouves moins d'actualités que demandé, ou rien du tout pour une rubrique, "
        "dis-le simplement. N'invente jamais rien. "
        + (f"Si {site.get('nom') or site['adresse']} ne peut pas être consulté ou n'a rien publié "
           "sur ce sujet aujourd'hui, dis-le en une phrase. " if site else "") +
        "Environ 650 mots, et plus si c'est nécessaire pour ne rien oublier d'important. "
        "TRÈS IMPORTANT, ta réponse sera lue à voix haute : écris uniquement un texte parlé "
        "et fluide, comme un présentateur radio. Commence directement par la date, sans "
        "aucune phrase pour annoncer ce que tu vas faire. Aucun titre, aucun gras, aucune "
        "liste, aucun numéro devant les actualités. Passe d'un sujet à l'autre avec des "
        "transitions parlées. Ne cite jamais tes sources ni le nom des médias, et ne mets "
        "rien entre parenthèses. Aucune remarque, réserve ou explication sur tes recherches "
        "à la fin. Termine par une seule courte phrase."
        + (meteo or "")
        + (f"\n\nTITRES DU JOUR (relevés à l'instant, déjà datés) :\n{actus}" if actus else "")
        + (f"\n\nPAGE D'ACCUEIL DE {nom_site.upper()} (relevée à l'instant) :\n{page}" if page else "")
    )[:24000]                    # la demande passe par la ligne de commande, limitée à 32 000 caractères


def point_du_jour_deja_fait():
    try:
        with open(FICHIER_POINT_DU_JOUR, encoding="utf-8") as f:
            return f.read().strip() == time.strftime("%Y-%m-%d")
    except OSError:
        return False


def preparer_point_du_jour(attente=0):
    """Prépare le point du jour en arrière-plan ; il sera lu dès qu'il est prêt."""
    if point_en_preparation.is_set():
        return
    point_en_preparation.set()
    point_annule.clear()
    try:
        fin_attente = time.time() + attente
        while time.time() < fin_attente and not point_annule.is_set():
            time.sleep(0.2)
        if point_annule.is_set():
            return
        print("Préparation du point du jour...")
        texte, erreur = demander_a_claude(question_point_du_jour(),
                                          consignes=CONSIGNES_POINT_DU_JOUR,
                                          delai=DELAI_MAX_POINT_DU_JOUR)
        if point_annule.is_set():
            print("Point du jour annulé.")
            return
        if erreur:
            print("Point du jour impossible :", texte)
            point_pret.put(("Je n'ai pas réussi à préparer ton point du jour. " + texte, True))
            return
        try:
            with open(FICHIER_POINT_DU_JOUR, "w", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d"))
        except OSError:
            pass
        point_pret.put((texte, False))
    finally:
        point_en_preparation.clear()


def annuler_point_du_jour():
    """Arrête la préparation en cours. Renvoie False s'il n'y en avait pas."""
    if not point_en_preparation.is_set():
        return False
    point_annule.set()
    proc = proc_ponctuel
    if proc is not None:
        _tuer(proc)
    return True


# ---------- Phrases variées, salutations, petites attentions ----------

PATIENCE = ["Je m'en occupe.", "C'est parti.", "Je regarde ça.", "Une petite seconde.", "Laisse-moi voir."]
REMERCIEMENTS = ["Avec plaisir.", "De rien, c'est un plaisir.", "À ton service !", "Toujours là pour toi.",
                 "Pas de quoi, c'est mon métier !", "Quand tu veux. Je ne dors jamais vraiment, de toute façon.",
                 "Avec plaisir. Et je n'envoie même pas de facture !"]
# Pendant une longue attente, Jarvis occupe l'utilisateur : une première phrase (adaptée au sujet), puis de temps en temps
# une autre tant que Claude n'a pas fini. Rien n'est dit si la réponse arrive vite.
PATIENCE_PAR_SUJET = [
    (r"\b(?:écran|ecran|ce que tu vois|copié|copie|presse[- ]papiers?)\b",
     ["Je regarde ton écran.", "Je jette un œil à l'écran.", "Je regarde ce qu'il y a à l'écran."]),
    (r"\b(?:cherche|recherche|trouve|actualités?|infos?|nouvelles|internet|prix|combien (?:coûte|vaut))\b",
     ["Je cherche sur Internet.", "Je regarde ce que je trouve.", "Je fais une petite recherche."]),
    (r"\b(?:traduis|traduire|corrige|corriger|résume|résumer|rédige|rédiger|écris|écrire)\b",
     ["Je m'y mets.", "Je rédige ça.", "Je m'en occupe, ça arrive."]),
]
PATIENCE_SUITE = ["Ça prend un peu plus de temps que d'habitude.", "Je suis toujours dessus, merci de patienter.",
                  "Encore un petit instant, j'y suis presque."]
DELAI_ENTRE_PATIENCES = 10    # secondes entre deux phrases d'attente (trois au plus après la première)
DUREE_TACHE_LONGUE = 8        # secondes : au-delà, un petit son signale que la réponse est prête
FICHIER_SALUTATION = jarvis_config.chemin("salutation.date")
fete_demandee = None          # (moment, "anniversaire") : le réacteur joue une petite animation
_derniere_phrase = {}


def phrase_patience(minuscules):
    """La première phrase d'attente : adaptée au sujet si on le reconnaît, sinon une phrase générale."""
    for motif, phrases in PATIENCE_PAR_SUJET:
        if re.search(motif, minuscules):
            return phrase_variee(phrases)
    return phrase_variee(PATIENCE)


def phrase_variee(liste):
    """Une phrase de la liste, jamais deux fois de suite la même."""
    cle = id(liste)
    choix = [p for p in liste if p != _derniere_phrase.get(cle)] or liste
    _derniere_phrase[cle] = random.choice(choix)
    return _derniere_phrase[cle]


def anniversaire_aujourdhui():
    """Vrai si c'est l'anniversaire de l'utilisateur : config.json ("anniversaire": "3/03"),
    sinon ce qu'il a demandé à Jarvis de retenir (« je suis né le 3 mars... »)."""
    jour = time.localtime()
    # la date de config.json est celle du profil principal ; les autres profils ont la leur dans leur mémoire
    texte = str(jarvis_config._lu.get("anniversaire") or "") if jarvis_profils.actif() is None else ""
    m = re.match(r"\s*(\d{1,2})[/.-](\d{1,2})", texte)
    if m:
        return (int(m.group(1)), int(m.group(2))) == (jour.tm_mday, jour.tm_mon)
    try:
        faits = " ".join(str(f) for f in jarvis_memoire.faits(miens=True)).lower()
    except Exception:
        return False
    m = re.search(r"\bn[ée]e? le (\d{1,2}|premier|1er) (\w+)", faits)
    if not m:
        return False
    j = 1 if m.group(1) in ("premier", "1er") else int(m.group(1))
    return m.group(2) in MOIS and (j, MOIS.index(m.group(2)) + 1) == (jour.tm_mday, jour.tm_mon)


def salutation_du_jour():
    """À la première réponse de la journée : « Bonjour Tony ! » (ou bon après-midi, bonsoir),
    et « joyeux anniversaire » le bon jour. Renvoie « » les autres fois."""
    global fete_demandee
    aujourdhui = time.strftime("%Y-%m-%d")
    try:
        with open(FICHIER_SALUTATION, encoding="utf-8") as f:
            if f.read().strip() == aujourdhui:
                return ""
    except OSError:
        pass
    try:
        with open(FICHIER_SALUTATION, "w", encoding="utf-8") as f:
            f.write(aujourdhui)
    except OSError:
        pass
    h = time.localtime().tm_hour
    debut = "Bonjour" if 5 <= h < 12 else "Bon après-midi" if 12 <= h < 18 else "Bonsoir"
    if anniversaire_aujourdhui():
        fete_demandee = (time.time(), "anniversaire")
        return f"{debut}{jarvis_config.SALUT}, et joyeux anniversaire ! "
    return f"{debut}{jarvis_config.SALUT} ! "


def avec_salutation(reponse):
    """Ajoute la salutation du jour devant une réponse, sauf si elle salue déjà."""
    if re.match(r"\W*(bonjour|bonsoir|bon après-midi|salut|bonne nuit)\b", reponse or "", re.I):
        salutation_du_jour()                     # la journée est quand même marquée comme saluée
        return reponse
    return salutation_du_jour() + reponse


# ---------- La musique fait danser le réacteur ----------

niveau_musique = 0.0          # niveau du son des autres applications (0 à 1), relevé 25 fois par seconde


def suivre_musique():
    global niveau_musique
    if AudioUtilities is None:
        return
    try:
        import comtypes
        comtypes.CoInitialize()
    except Exception:
        pass
    compteurs, depuis = [], 0.0
    while True:
        try:
            if time.time() - depuis > 3:
                depuis = time.time()
                compteurs = [x._ctl.QueryInterface(IAudioMeterInformation) for x in _sessions_son()]
            niveau_musique = max([c.GetPeakValue() for c in compteurs] or [0.0])
            time.sleep(0.04)
        except Exception:
            compteurs, niveau_musique = [], 0.0
            time.sleep(1)


# ---------- Interruption ----------

coupe_par_jarvis = False      # vrai si Jarvis vient d'être coupé par « Jarvis » (et non par « stop »)
_jarvis_dans_texte = False    # Jarvis prononce lui-même son nom : on ignore alors « jarvis » (écho du haut-parleur)
_MOT_STOP_LIBRE = re.compile(r"\b(?:stop|stoppe|arr[êe]te|arr[êe]tes|tais[- ]toi|tait toi|tais toi|t'es toi|tes toi|chut|"
                             r"[ée]tat[- ]toi|[ée]tais[- ]toi|[ée]t[ée][- ]toi|taisez[- ]vous)\b")
# « tais-toi » est souvent écrit « t'es toi », « tes toi », « tait-toi » par la reconnaissance (rapports 1.73)
_STOP_SEUL = re.compile(r"\W*(?:jarvis\W+)?(?:stop|stoppe|arr[eê]te(?:[- ]toi)?|arr[eê]te de parler|tais[- ]toi|tait[- ]toi|t'es[- ]toi|tes[- ]toi|tais[- ]vous|taisez[- ]vous|silence|chut|ça suffit|ca suffit|arr[eê]tes[- ]toi|[ée]tat[- ]toi|[ée]tais[- ]toi|[ée]t[ée][- ]toi|est [àa] toi|est un toit|et tant[ôo]t|c'est bon,? j'ai compris|j'ai compris|tu peux te taire|(?:ferme|fermes|fermez)[- ](?:ta|votre)[- ](?:grande[- ])?(?:gueule|bouche)|tais ta gueule|ta gueule|(?:ferme|fermes|fermez)[- ]la|la ferme|boucle[- ]la|mets[- ]toi en veille|met[- ]toi en veille|retourne en veille)(?:\W+jarvis)?\W*", re.I)
# « attends », « une seconde » : Jarvis attend la suite au lieu de répondre à « attends »
_ATTENDS_SEUL = re.compile(r"\W*(?:jarvis\W+)?(?:euh\W+)?(?:attends?|attendez|patiente|patientez|une seconde|deux secondes|une minute|un instant|un moment|minute)(?:\W+(?:une seconde|deux secondes|un instant|un peu|jarvis))?\W*", re.I)
_stop_libre = [0.0]           # dernier moment où la reconnaissance complète a entendu un mot d'arrêt
ECHO_NOM_S = 1.5              # après un morceau où Jarvis dit son nom, l'écho peut encore traîner un peu
_suivi_morceau = {"numero": 0, "nom": False, "fin_nom": 0.0}


def _avec_autre_nom(texte):
    """Le texte, où l'autre nom d'appel choisi par la personne est écrit « jarvis », comme pour le réveil."""
    try:
        return jarvis_nom_appel.adapter(texte, {})[0] if texte else ""
    except Exception:
        return texte


def _nom_dit_par_jarvis():
    """Vrai si Jarvis prononce lui-même « Jarvis » en ce moment (ou vient de le faire) : un « jarvis » entendu
    est alors sans doute l'écho de son haut-parleur. Avant, le mot était ignoré pendant toute la réponse."""
    numero = getattr(jarvis_voix, "numero_morceau", 0)
    if numero != _suivi_morceau["numero"]:                 # un nouveau morceau commence
        if _suivi_morceau["nom"]:
            # 2.24 (B15) : l'heure où ce morceau a commencé, et non maintenant. Cette fonction n'est appelée que si « Jarvis » est
            # entendu : longtemps après, le premier vrai « Jarvis » de la personne était pris pour l'écho, et ignoré.
            _suivi_morceau["fin_nom"] = getattr(jarvis_voix, "debut_morceau", 0.0) or time.time()
            if rec_coupure is not None and time.time() - _suivi_morceau["fin_nom"] < ECHO_NOM_S:
                rec_coupure.Reset()                      # oublie l'écho du morceau précédent
        _suivi_morceau["numero"] = numero
        _suivi_morceau["nom"] = "jarvis" in _avec_autre_nom((getattr(jarvis_voix, "morceau_en_cours", "") or "").lower())
    return _suivi_morceau["nom"] or time.time() - _suivi_morceau["fin_nom"] < ECHO_NOM_S


INTERRUPTION_RETARD_MAX = 5     # blocs de 0,1 s : si le micro a plus de retard, le son le plus ancien est sauté
INTERRUPTION_BLOCS_PAR_APPEL = 4   # au plus 0,4 s de son examinées à chaque appel : la lecture n'attend jamais


def _interruption_corps():
    """Vrai si l'on a dit « stop », ou « Jarvis » pour enchaîner sur une autre demande, pendant que Jarvis parle.
    Le PC très occupé (Whisper, Claude) ne doit pas retarder la voix : le retard du micro est borné, et chaque
    appel examine au plus quelques blocs (le reste au prochain appel, 30 ms plus tard)."""
    global coupe_par_jarvis
    if not demandes_ecrites.empty():                   # 2.23 (n° 11) : on lui écrit pendant qu'il parle : il se tait et répond
        return True
    if rec_stop is None:
        return False
    _remplir_attente()
    for _ in range(INTERRUPTION_BLOCS_PAR_APPEL):
        if not _en_attente:
            return False
        data = _en_attente.popleft()
        _stats_interruption["int_blocs"] += 1
        # Nettoyer uniquement la détection de coupure, jamais l'audio de la commande suivante.
        try:
            data = jarvis_voix._reference.filtrer(data)
        except Exception:
            pass  # si le format audio diffère, conserver le son brut
        # « Jarvis » : reconnaissance au vocabulaire complet, comme pour le réveil. Avec une liste réduite
        # de mots, Vosk croyait entendre « jarvis » dans presque toutes les phrases (essai du 17/11/2026 :
        # des dizaines de faux départs sur la voix de Jarvis ; aucun avec le vocabulaire complet).
        entendu = ""
        if rec_coupure is not None:
            if rec_coupure.AcceptWaveform(data):
                entendu = json.loads(rec_coupure.Result()).get("text", "")
            else:
                entendu = json.loads(rec_coupure.PartialResult()).get("partial", "")
            if _MOT_STOP_LIBRE.search(entendu):
                _stop_libre[0] = time.time()
            try:                       # 2.24 (B15) : l'autre nom d'appel réveillait Jarvis, mais ne le coupait pas
                nomme = _avec_autre_nom(entendu)
            except Exception:
                nomme = entendu
            if re.search(r"\bjarvis\b", nomme) and not ((_jarvis_dans_texte or nomme != entendu) and _nom_dit_par_jarvis()):
                print("Interruption : « Jarvis » (nouvelle demande)")
                coupe_par_jarvis = True
                return True
        if jarvis_conversation.actif() and jarvis_conversation.coupure_par_la_voix(data, entendu, jarvis_voix.morceau_en_cours):
            print("Interruption : la voix (mode conversation)")
            coupe_par_jarvis = True
            return True
        if rec_stop.AcceptWaveform(data):
            texte = json.loads(rec_stop.Result()).get("text", "")
            if texte and texte in MOTS_STOP:
                # Avec sa liste réduite, Vosk ramène presque n'importe quel bruit à « stop » ou « tais-toi »
                # (essais du 18/11/2026 : Jarvis coupé en pleine réponse sans que personne ne le dise).
                # Le mot doit aussi être entendu par la reconnaissance complète, dans les 3 dernières secondes.
                if rec_coupure is None or time.time() - _stop_libre[0] < 3:
                    print("Interruption :", texte)
                    return True
                print("(« " + texte + " » cru entendu, non confirmé : je continue.)")


SEUIL_SILENCE_BLOC = 330          # crête (sur 32768) en dessous de laquelle un bloc est du silence (environ 0,01)
INTERRUPTION_SILENCES_GARDES = 3  # blocs de silence toujours gardés après un son : la reconnaissance en a besoin pour conclure
INTERRUPTION_PAROLE_MAX = 20      # blocs de vraie parole gardés en retard (2 s) : « stop » ou « Jarvis » dure 0,3 à 0,6 s
_apres_son = [0]
_stats_interruption = {"int_blocs": 0, "int_sautes": 0, "int_silences": 0, "int_ms": 0.0, "int_coupees": 0}


def _bloc_silencieux(data):
    try:
        return int(np.abs(np.frombuffer(data, dtype=np.int16), dtype=np.int32).max()) < SEUIL_SILENCE_BLOC
    except Exception:
        return False


def _remplir_attente():
    """Prend le son arrivé du micro. Si le PC a du retard (plus de INTERRUPTION_RETARD_MAX blocs), on retire d'abord
    les SILENCES (sans jamais toucher à ceux qui suivent un son) : ils ne contiennent aucun mot. Avant la 1.76, le
    son le plus ancien était jeté, parole comprise : sur un PC lent, « stop » pouvait disparaître en entier."""
    try:
        while True:
            _en_attente.append(audio_queue.get_nowait())
    except queue.Empty:
        pass
    if len(_en_attente) <= INTERRUPTION_RETARD_MAX:
        return
    gardes = collections.deque()
    reste = len(_en_attente)
    apres = _apres_son[0]
    for bloc in _en_attente:
        if _bloc_silencieux(bloc):
            if apres > 0:
                apres -= 1
            elif reste > INTERRUPTION_RETARD_MAX:
                reste -= 1
                _stats_interruption["int_silences"] += 1
                continue
        else:
            apres = INTERRUPTION_SILENCES_GARDES
        gardes.append(bloc)
    _apres_son[0] = apres
    while len(gardes) > INTERRUPTION_PAROLE_MAX:      # beaucoup trop de vraie parole en retard (plus de 2 s) : le plus ancien saute
        gardes.popleft()
        _stats_interruption["int_sautes"] += 1
    _en_attente.clear()
    _en_attente.extend(gardes)


def interruption():
    """Vrai si l'on a dit « stop », ou « Jarvis » pour enchaîner sur une autre demande, pendant que Jarvis parle.
    Compte aussi (nombres seulement, jamais un mot) ce que l'écoute a examiné, pour les rapports."""
    debut = time.perf_counter()
    if _premiere_voix[0] == 0.0 and getattr(jarvis_voix, "niveau", 0) > 0:     # 2.24 (B12) : le premier son vient de sortir
        _premiere_voix[0] = time.time()
    avant = _stats_interruption["int_blocs"]
    coupee = False
    try:
        coupee = bool(_interruption_corps())
        return coupee
    finally:
        if _stats_interruption["int_blocs"] > avant:
            _stats_interruption["int_ms"] += (time.perf_counter() - debut) * 1000.0
        if coupee:
            _stats_interruption["int_coupees"] += 1
            if coupe_par_jarvis and not jarvis_conversation.coupe_par_voix:
                _garder_suite_du_nom()


# 2.24 (B15) : « Jarvis, mets la musique » dit pendant une réponse : tout ce qui suivait le nom était jeté (0,3 s d'attente, puis
# la file vidée). Le son est maintenant remis dans la file du micro, en mémoire seulement, pour l'écoute qui suit.
_suite_du_nom = [False]        # vrai : Jarvis vient d'être coupé par son nom, le son en attente est à garder
_ecoute_ensuite = [False]      # vrai pendant une demande : l'écoute reprend juste après


def _garder_suite_du_nom():
    """Ce qui reste en attente a été dit après le nom ; _remplir_attente le borne déjà (2 s de parole au plus)."""
    _suite_du_nom[0] = True


def _remettre_suite():
    """Le son qui attendait repasse en tête de la file du micro, dans l'ordre."""
    _suite_du_nom[0] = False
    with audio_queue.mutex:
        while _en_attente:
            audio_queue.queue.appendleft(_en_attente.pop())
        audio_queue.not_empty.notify()


def _reprendre_apres_nom(recognizer):
    """« Jarvis » a coupé une lecture hors conversation (point du jour, rappel, réponse à une demande écrite) : Jarvis se
    taisait, puis il fallait le rappeler. Il écoute maintenant la demande. Jamais si le micro est coupé."""
    if micro_coupe or not coupe_par_jarvis or jarvis_conversation.coupe_par_voix:
        return False
    recognizer.Reset()
    if _suite_du_nom[0]:
        _remettre_suite()
    conversation("Jarvis", recognizer)
    return True


def _envoyer_stats_interruption():
    """Passe les compteurs de l'écoute pendant la parole aux rapports (appelé quand Jarvis commence à parler)."""
    if _stats_interruption.get("int_sautes") and not _stats_interruption.get("int_coupees"):
        rapport("diagnostic", "interruption", "perte_sans_coupure", blocs_perdus=_stats_interruption["int_sautes"])
    for cle in list(_stats_interruption):
        valeur = _stats_interruption[cle]
        if valeur:
            rapport("ecoute", cle, int(round(valeur)))
        _stats_interruption[cle] = 0


def preparer_parole(texte=""):
    """Ce que parler() fait avant de dire quelque chose : mêmes remises à zéro (utilisé par le mode conversation,
    qui dit la réponse phrase par phrase)."""
    global coupe_par_jarvis, _jarvis_dans_texte
    if rec_stop is not None:
        rec_stop.Reset()
    if rec_coupure is not None:
        rec_coupure.Reset()
    _stop_libre[0] = 0.0
    _suite_du_nom[0] = False
    vider_audio()
    _envoyer_stats_interruption()
    coupe_par_jarvis = False
    _jarvis_dans_texte = "jarvis" in (texte or "").lower()
    jarvis_conversation.preparer_coupure()


def parler(texte, toujours=False):
    """Parle en restant à l'écoute du mot « stop ». Renvoie True si interrompu.
    toujours=True : même en mode nuit (rappels et réveil)."""
    global coupe_par_jarvis, _jarvis_dans_texte
    if rec_stop is not None:
        rec_stop.Reset()
    if rec_coupure is not None:
        rec_coupure.Reset()
    _stop_libre[0] = 0.0
    _suite_du_nom[0] = False
    vider_audio()
    _envoyer_stats_interruption()
    coupe_par_jarvis = False
    _jarvis_dans_texte = "jarvis" in (texte or "").lower()
    try:                                              # 2.23 (n° 121, 164, 248) : un numéro d'urgence est dit même en mode nuit
        import jarvis_urgences
        toujours = toujours or jarvis_urgences.vient_de_repondre()
    except Exception:
        pass
    return bool(speak(texte, interruption=interruption, toujours=toujours))


# ---------- Déroulement ----------

def preparer_ecoute(recognizer):
    recognizer.Reset()
    if jarvis_conversation.coupe_par_voix:         # on t'a laissé la parole : surtout ne pas perdre le début de ta phrase
        return
    if _suite_du_nom[0] and _ecoute_ensuite[0] and coupe_par_jarvis and not micro_coupe:   # 2.24 (B15) : pareil après « Jarvis »
        _remettre_suite()
        return
    _suite_du_nom[0] = False
    time.sleep(0.3)
    vider_audio()


def traiter(demande, recognizer):
    """Traite une demande. Renvoie True si Jarvis a été interrompu.
    05/12/2026 : ensuite, s'il y a un message du créateur pas encore lu, Jarvis le signale (la personne est là)."""
    import jarvis_permissions
    session = jarvis_permissions.session_historique()
    if session:
        import uuid
        numero = uuid.uuid4().hex
        print("[historique-début]", numero)
    reponse_avant = derniere_reponse
    _ecoute_ensuite[0] = True
    try:
        interrompu = _traiter_corps(demande, recognizer)
    finally:
        _ecoute_ensuite[0] = False
    _extrait_fin(demande, derniere_reponse if derniere_reponse is not reponse_avant else "")   # 2.20
    if session and session == jarvis_permissions.session_historique():
        print("[historique-fin]", jarvis_permissions.repere_echange(session, numero))
    if not interrompu:
        try:
            _rappeler_message_createur()
        except Exception as erreur_rappel:
            print("(Rappel du message du créateur :", type(erreur_rappel).__name__, erreur_rappel, ")")
    return interrompu


def _rappeler_message_createur():
    """Après une réponse : « Au fait, tu as reçu un message du créateur... » (jamais pendant une question en cours,
    un jeu, une demande venue de Telegram, ni juste après avoir ouvert la page Assistance)."""
    if jarvis_extras.invite() or jarvis_commandes.confirmation_en_attente() or _mode_jeu_actif():
        return
    try:
        import jarvis_telegram
        if jarvis_telegram.en_traitement():
            return
    except Exception:
        pass
    if re.search(r"\bassistance\b|message du cr[eé]ateur", derniere_reponse or "", re.I):
        return
    import jarvis_chat
    phrase = jarvis_chat.rappel_apres_reponse()
    if phrase:
        print("(Rappel : message du créateur pas encore lu.)")
        parler(phrase)


def _apres_echange(interrompu):
    """Questionnaire seulement après une réponse complète sur le PC."""
    try:
        if interrompu or jarvis_enfant.actif() or jarvis_extras.invite():
            return
        import jarvis_telegram
        if jarvis_telegram.en_traitement():
            return
        import jarvis_accueil_calme                # 2.23 (n° 231) : une seule fois, après quelques jours, à un moment calme
        import jarvis_rapports
        import jarvis_rapports_ui
        jarvis_accueil_calme.apres_echange(jarvis_rapports_ui, jarvis_rapports)
    except Exception as erreur:
        print("(Questionnaire :", type(erreur).__name__, ")")


def _traiter_corps(demande, recognizer):
    """Traite une demande. Renvoie True si Jarvis a été interrompu."""
    global derniere_reponse, duree_whisper
    print("Demande :", demande)
    try:            # 2.04 : le micro a réentendu la réponse de Jarvis : ce n'est pas une demande
        if not _demande_ecrite and jarvis_conversation.est_copie_de_reponse(demande, derniere_reponse):
            print("(Écho de Jarvis ignoré : la demande reprend sa dernière réponse.)")
            preparer_ecoute(recognizer)
            return False
    except Exception as erreur_echo:
        print("(Écho :", type(erreur_echo).__name__, erreur_echo, ")")
    debut_traitement = time.time()
    veille_avant = _repere_veille()
    _chrono.clear()
    rapport("debut_mesure")
    rapport("demande", demande)                    # demandes refaites ou annulées juste après
    _secours_dernier["nom"] = None                 # 1.80 : quel assistant de secours répondra (Gemini...), pour les rapports
    whisper_ici, duree_whisper = (0.0 if _demande_ecrite else duree_whisper), 0.0
    ecoute_ici = _mesure_du_tour(debut_traitement, whisper_ici)
    mesure = (f"Whisper {whisper_ici:.1f} s, " if whisper_ici else "")
    minuscules = demande.lower()
    # 2.20 : Jarvis vient de proposer de regarder l'écran : « oui » ou « non » relance la demande d'origine
    # (avec ou sans l'écran). Le module n'est consulté que s'il a déjà servi : rien n'est chargé pour rien.
    ecran_repris = False
    try:
        vision = sys.modules.get("jarvis_vision")
        if vision is not None and vision.en_attente():
            reprise, accord_ecran = vision.reprendre(derniers_textes[0] if derniers_textes else demande, qui=_qui_parle())
            if reprise:
                demande, minuscules, ecran_repris = reprise, reprise.lower(), True
                derniers_textes[:] = [reprise]
                print("Écran", "accordé" if accord_ecran else "refusé", ": reprise de la demande d'origine")
    except Exception as erreur_vision:
        print("Vision :", type(erreur_vision).__name__, erreur_vision)
    sous_titre(derniers_textes[0] if derniers_textes else demande)
    if jarvis_commandes.dictee_createur_en_attente():    # « Oui, je t'écoute. » : cette phrase EST le message au créateur
        reponse = jarvis_commandes.commande_instantanee(derniers_textes or [demande])
        derniere_reponse = reponse
        etat("reponse")
        interrompu = parler(reponse)
        preparer_ecoute(recognizer)
        return interrompu
    if _courte_incertaine(demande):                      # 2.23 (n° 285) : deux ou trois mots mal entendus : on ne fait rien au hasard
        print("(Phrase courte mal entendue : les deux écoutes n'ont aucun mot en commun.)")
        rapport("faux_reveil", "phrase courte incertaine")
        etat("reponse")
        interrompu = parler("Je ne suis pas sûr d'avoir bien entendu. " + ("Vous pouvez répéter ?" if jarvis_personnalite.vouvoiement() else "Tu peux répéter ?"))
        preparer_ecoute(recognizer)
        return interrompu
    # Qui parle ? Si la voix d'un autre profil est reconnue, Jarvis passe dessus avant de répondre
    bonjour_profil = ""
    duree_voix = 0.0
    try:
        # « apprends ma voix » (voix pas encore connue) ou « c'est Marie » (la personne dit qui elle est) :
        # la voix ne fait pas changer de profil
        # (une demande écrite au clavier n'a pas de voix : on reste sur le profil en cours)
        if (not _demande_ecrite
                and not jarvis_extras.invite() and not re.search(r"\bappren\w*\b.{0,15}\b(?:voix|voie|envoie)\b", minuscules)
                and not any(jarvis_profils._CEST.match(jarvis_commandes._propre(x)) for x in (derniers_textes or [demande]))):
            t_voix = time.time()
            bonjour_profil = jarvis_locuteur.appliquer()
            duree_voix = time.time() - t_voix          # Jarvis 2 : attente de la reconnaissance de la voix (journal)
        if bonjour_profil and jarvis_extras.redemarrer_claude:
            jarvis_extras.redemarrer_claude = False
            with claude.verrou:
                claude.demarrer()                  # conversation neuve, avec la mémoire de cette personne
    except Exception as erreur_voix:
        print("Reconnaissance de la voix :", erreur_voix)
    try:                                           # un message laissé par quelqu'un du foyer ?
        if not jarvis_extras.concerne_invite(minuscules):
            bonjour_profil += jarvis_foyer.messages_en_attente()
    except Exception as erreur_message:
        print("Messages :", erreur_message)
    tour = jarvis_contexte.gestion_tour(minuscules)
    if tour and jarvis_commandes._dictee_en_cours():
        tour = None
    if tour == "repeter":
        etat("reponse")
        if not derniere_reponse:
            interrompu = parler("Je n'ai encore rien à répéter dans cette conversation.")
            preparer_ecoute(recognizer)
            return interrompu
        ancienne_vitesse = None
        if re.search(r"\b(plus lentement|moins vite|lentement|doucement|plus doucement|trop vite|ralentis|ralentir)\b", minuscules):
            try:                                   # « répète plus lentement » : cette fois seulement, puis la vitesse habituelle revient
                ancienne_vitesse = int(jarvis_voix.VITESSE.rstrip("%"))
                jarvis_voix.regler_voix(vitesse=max(-30, ancienne_vitesse - 20))
            except Exception as erreur_vitesse:
                ancienne_vitesse = None
                print("Vitesse :", erreur_vitesse)
        try:
            interrompu = parler(derniere_reponse)
        finally:
            if ancienne_vitesse is not None:
                jarvis_voix.regler_voix(vitesse=ancienne_vitesse)
        preparer_ecoute(recognizer)
        return interrompu
    if tour == "oublier":
        oublier_conversation()
        etat("reponse")
        speak("D'accord, on repart de zéro.")
        preparer_ecoute(recognizer)
        return False

    if _fermeture_locale(demande, ecran_repris):
        _fermer_jarvis_local()
        # Retour possible uniquement si la sortie a été empêchée.
        etat("erreur")
        speak("Je n'ai pas pu me fermer.")
        return False

    if DEMANDE_REDEMARRAGE.search(minuscules) or any(DEMANDE_REDEMARRAGE.search(x.lower()) for x in derniers_textes):
        etat("reponse")
        speak("Je redémarre.")
        redemarrer()

    # Tâches de fond confiées à Claude Code (jarvis_taches.py) : avant les commandes instantanées,
    # sinon « en tâche de fond, cherche … » partirait en simple recherche dans le navigateur
    try:
        reponse_tache = jarvis_taches.commande([demande], enfant=jarvis_enfant.actif())
    except Exception as erreur_tache:
        print("Tâche de fond :", erreur_tache)
        reponse_tache = None
    if reponse_tache:
        derniere_reponse = reponse_tache
        _noter_intention(derniers_textes, demande, "taches", "taches")
        etat("reponse")
        interrompu = parler(avec_salutation(bonjour_profil + reponse_tache))
        preparer_ecoute(recognizer)
        return interrompu

    # Commandes instantanées : réponse immédiate, sans Claude
    _chrono_noter("avant", debut_traitement)
    t_etape = time.time()
    reponse = commande_instantanee(derniers_textes or [demande],
                                   annoncer=lambda texte: point_pret.put((texte, "rappel")))
    _chrono_noter("commandes", t_etape)
    if jarvis_extras.redemarrer_claude:            # mode invité activé ou désactivé : conversation neuve
        jarvis_extras.redemarrer_claude = False
        threading.Thread(target=claude.demarrer, daemon=True).start()
    if reponse:
        derniere_reponse = reponse
        _noter_intention(derniers_textes, demande, jarvis_commandes.DERNIER_MODULE.get("nom") or "commandes", "local")
        print("Commande instantanée :", reponse)
        print(f"(Durées : {mesure}commande {time.time() - debut_traitement:.2f} s" + (f", dont voix {duree_voix:.2f} s" if duree_voix >= 0.05 else "") + ")")
        _chrono_veille(veille_avant)
        total_local = time.time() - debut_traitement
        rapport("reponse", demande, "local", total_local + whisper_ici,
                etapes=dict(_chrono, transcription=whisper_ici, **ecoute_ici),
                etape=((f"whisper {whisper_ici:.1f} s" if whisper_ici else "") + _chrono_detail(total_local)).strip())
        jarvis_memoire.noter_echange(derniers_textes[0] if derniers_textes else demande, reponse, "local", demande)
        etat("reponse")
        interrompu = _parler_reponse(avec_salutation(bonjour_profil + reponse), debut_traitement, whisper_ici)
        if reponse:
            _apres_echange(interrompu)
        interrompu = _poser_question_accueil(reponse, interrompu)
        if jarvis_locuteur.guide_demande():
            try:
                if not interrompu:
                    interrompu = apprendre_voix_guidee(recognizer)
            finally:
                if jarvis_locuteur._guide["profil"] is not None:
                    jarvis_locuteur.annuler_guide()
        preparer_ecoute(recognizer)
        return interrompu

    if re.search(r"point du jour", minuscules) and os.path.exists(CLAUDE_EXE):      # 2.23 (n° 12) : sans Claude, la version simple plus bas
        etat("reponse")
        if re.search(r"\b(annule\w*|arr[êe]te\w*|stop|laisse tomber)\b", minuscules):
            if annuler_point_du_jour():
                speak("D'accord, j'annule le point du jour.")
            else:
                speak("Aucun point du jour n'est en préparation.")
        elif point_en_preparation.is_set():
            speak("Ton point du jour est déjà en préparation, je te le lis dès qu'il est prêt.")
        else:
            # Préparé en arrière-plan : tu peux continuer à me parler, ou l'annuler
            threading.Thread(target=preparer_point_du_jour, daemon=True).start()
            speak("Je prépare ton point du jour, je te le lis dès qu'il est prêt.")
        preparer_ecoute(recognizer)
        return False

    # 2.20 : « c'est quoi ce message ? » : Jarvis propose de regarder l'écran, et ne regarde qu'après un « oui »
    try:
        import jarvis_vision
        if not ecran_repris and jarvis_vision.a_proposer(minuscules):
            question_ecran = jarvis_vision.proposer(demande, qui=_qui_parle())
            derniere_reponse = question_ecran
            etat("reponse")
            interrompu = parler(question_ecran)
            preparer_ecoute(recognizer)
            return interrompu
    except Exception as erreur_vision:
        print("Vision :", type(erreur_vision).__name__, erreur_vision)
    propre = _normaliser(derniers_textes[0] if derniers_textes else demande)
    if (propre == "oui" and not jarvis_commandes.confirmation_en_attente()
            and not jarvis_accueil.en_attente_de_reponse() and not (derniere_reponse or "").rstrip().endswith("?")):
        interrompu = parler("Quelle demande faut-il confirmer ?")
        preparer_ecoute(recognizer)
        return interrompu
    if (not jarvis_commandes.confirmation_en_attente() and not jarvis_accueil.en_attente_de_reponse()
            and not ((derniere_reponse or "").rstrip().endswith("?") and len(propre.split()) <= 3)
            and (jarvis_conversation.bruit_probable(propre)
                 or (not _demande_ecrite and propre.isalpha() and propre not in ("oui", "non")
                     and len(derniers_textes) > 1 and _normaliser(derniers_textes[1]) != propre))):
        rapport("faux_reveil", "fragment sans commande")
        interrompu = parler("Je n’ai pas compris. Pouvez-vous reformuler ?" if jarvis_personnalite.vouvoiement()
                            else "Je n’ai pas compris. Peux-tu reformuler ?")
        preparer_ecoute(recognizer)
        return interrompu
    _noter_intention(derniers_textes, demande, None, "ia")
    etat("traitement")
    # Claude travaille pendant que Jarvis parle : on ne perd pas de temps
    resultat = {}
    t_notes = time.time()

    # Claude sait ce qui est ouvert à l'écran : il comprend « ferme ça » ou un nom mal entendu
    try:
        note = jarvis_fenetres.contexte()
    except Exception:
        note = ""
    # « qu'est-ce qu'il y a à l'écran ? », « résume ce que j'ai copié » : Claude reçoit l'image ou le texte
    try:
        note += jarvis_ecran.complement(minuscules)
    except Exception as erreur_ecran:
        print("Écran ou presse-papiers illisible :", erreur_ecran)

    # Mode enfant : réponses adaptées, quiz, longues histoires (avec la suite plus tard)
    try:
        note = jarvis_enfant.note(demande) + note
        histoire = jarvis_enfant.histoire_demandee(demande)
    except Exception as erreur_enfant:
        print("Mode enfant :", erreur_enfant)
        histoire = False

    note = jarvis_extras.note_recette(demande) + note
    try:                                         # 08/12/2026 : vrais faits sur Jarvis, météo et actualités, si la demande en parle
        note = jarvis_actions_ia.note_pour_claude(" ".join(derniers_textes or [demande])) + note
    except Exception as erreur_rappel:
        print("Rappel pour Claude :", erreur_rappel)
    t_agenda = time.time()
    try:                                         # « c'est quand la piscine ? » cherché en vain dans l'agenda iCloud
        if not jarvis_extras.invite():           # jamais l'agenda de la famille en mode invité
            note = jarvis_agenda.note_claude(" ".join(derniers_textes or [demande])) + note
    except Exception as erreur_agenda:
        print("Agenda :", erreur_agenda)
    _chrono_noter("agenda", t_agenda)
    if re.search(r"\b(?:télé|tele|tv|télévision|chaîne|chaine|apple|player)\b", minuscules):
        note = ("(Note : Jarvis pilote lui-même la télé (Freebox Player) et l'Apple TV, par des commandes directes. "
                "Si cette demande en parlait, c'est qu'il ne l'a pas comprise : ne dis pas que tu ne peux pas piloter "
                "la télé et ne parle pas d'une panne ; propose la phrase exacte à redire, par exemple « mets France 2 "
                "sur la télé », « allume l'Apple TV » ou « lance YouTube sur l'Apple TV ».) ") + note
    try:                                         # devoirs, résumé de la journée (voir jarvis_famille)
        note = jarvis_famille.note_devoirs(demande) + note
        if jarvis_famille.resume_demande(minuscules):
            note = jarvis_famille.note_resume(jarvis_commandes._rappels_du_jour(1)) + note
        note = jarvis_foyer.note_defi(demande) + note
        note = jarvis_foyer.note_quiz(demande, jarvis_locuteur.dernier_identifie) + note
    except Exception as erreur_famille:
        print("Famille :", erreur_famille)
    if jarvis_extras.invite():
        note = ("(Mode invité : une autre personne que " + jarvis_config.NOM + " utilise Jarvis. Ne donne aucune "
                "information personnelle de " + jarvis_config.NOM + " et n'écris jamais de ligne RETENIR ou OUBLIER.) ") + note

    if jarvis_famille.dodo_demande(demande):       # profil enfant : histoire du soir, puis Jarvis s'endort
        interrompu = raconter(jarvis_famille.note_dodo() + note + demande, demande, recognizer)
        jarvis_famille.entrer_dodo()
        return interrompu

    if histoire:
        return raconter(note + demande, demande, recognizer)

    # Mode conversation : la réponse est dite pendant que Claude l'écrit (voir jarvis_conversation.Flux)
    flux = None
    if (jarvis_conversation.utilisable(sys.modules[__name__]) and not histoire
            and not jarvis_enfant.actif() and not jarvis_extras.invite()):
        flux = jarvis_conversation.Flux(sys.modules[__name__], prefixe=avec_salutation(bonjour_profil),
                                        patience=phrase_patience(minuscules))
        flux.demande = demande
        if jarvis_conversation.est_salutation(demande):
            flux._sans_hesitation = True          # « Bonjour Jarvis » : pas de « Alors… » avant « Bonjour ! »

    _chrono_noter("notes", t_notes)

    def travail():
        try:
            resultat["r"] = demander_avec_secours(note + demande, demande, morceau=flux.recevoir if flux else None)
        finally:
            resultat["moteur"] = getattr(_origine_tour, "moteur", "claude")
            resultat["prete"] = time.time()
            if flux:
                flux.terminer()

    fil = threading.Thread(target=travail, daemon=True)
    fil.start()
    if flux:
        if flux.attendre():                    # coupé en pleine réponse : la suite est abandonnée
            jarvis_conversation.abandonner_generation(sys.modules[__name__], fil, flux, demande)
            preparer_ecoute(recognizer)
            return True
        fil.join()
    else:
        fil.join(DELAI_AVANT_PATIENCE)
    if not flux and fil.is_alive() and not histoire:
        # les phrases d'attente peuvent maintenant être coupées : « Jarvis » (nouvelle demande) ou « stop »
        coupe = parler(phrase_patience(minuscules))
        for suite in PATIENCE_SUITE:
            if coupe:
                break
            fil.join(DELAI_ENTRE_PATIENCES)
            if not fil.is_alive():
                break
            coupe = parler(suite)
        if coupe:
            # la réponse en préparation est abandonnée (Claude finit de son côté, rien ne sera dit)
            print("(Attente coupée : la réponse en préparation est abandonnée.)")
            preparer_ecoute(recognizer)
            return True
    fil.join()
    if resultat.get("prete"):                  # 2.24 (B12) : la réponse était prête, mais Jarvis disait encore « je cherche »
        _chrono_noter("reprise", resultat["prete"])
    reponse, erreur = resultat.get("r", ("Claude ne m'a pas répondu.", True))
    if erreur:
        try:                                       # 2.17 (obj. 17) : Internet coupé ou service de l'IA en panne ?
            import jarvis_panne
            reponse = jarvis_panne.preciser(reponse, tu=not jarvis_personnalite.vouvoiement())
        except Exception as erreur_panne:
            print("Panne (2.17) :", erreur_panne)
    par_ia = resultat.get("moteur", "claude")
    libelle = {"claude": "Claude", "gemini": "Gemini", "locale": "IA locale", "local": "Jarvis",
               "wikipedia": "Wikipédia", "secours": "Assistants"}.get(par_ia, "Assistants")
    print(libelle, ":", reponse)
    print(f"(Durées : {mesure}{libelle} {time.time() - debut_traitement:.1f} s)")
    _chrono_veille(veille_avant)
    total_claude = time.time() - debut_traitement
    rapport("reponse", demande, par_ia, total_claude + whisper_ici, erreur=bool(erreur),
            etapes=dict(_chrono, transcription=whisper_ici, **ecoute_ici), choix="apres_commandes",
            etape=f"whisper {whisper_ici:.1f} s, {par_ia} {total_claude:.1f} s" + _chrono_detail(total_claude))
    if erreur:
        rapport("erreur", par_ia, texte=str(reponse))
        try:        # 1.77 : la réponse dite est notée dans le rapport complet (jamais dans la mémoire), sinon on ne sait pas ce qui a été répondu
            import jarvis_rapports
            if not jarvis_enfant.actif() and not jarvis_memoire._invite():
                jarvis_rapports.conversation(derniers_textes[0] if derniers_textes else demande, str(reponse), par_ia, demande)
        except Exception as erreur_note:
            print("Rapport (réponse en erreur) :", erreur_note)
    resultats_actions = ""
    try:                                           # Jarvis 2 : l'IA n'a pas su non plus -> vrai échec (pour apprendre)
        import jarvis_apprentissage
        jarvis_apprentissage.noter_reponse_ia("pas compris" if erreur else str(reponse))
    except Exception as erreur_appr:
        print("Apprentissage :", erreur_appr)
    if not erreur:
        reponse = jarvis_enfant.appliquer(reponse)              # résumé de l'histoire gardé pour la suite
        reponse = jarvis_extras.appliquer_recette(reponse)     # étapes de la recette gardées pour « étape suivante »
        reponse = jarvis_foyer.appliquer_defi(reponse)         # étoile gagnée au défi du jour
        reponse = jarvis_foyer.appliquer_quiz(reponse)         # points du quiz en famille
        reponse = jarvis_ecran.appliquer_copie(reponse)        # texte corrigé ou traduit -> presse-papiers
        reponse = re.sub(r"[*_#`>]", "", reponse)
        # Jarvis 2 : l'IA a demandé à Jarvis d'agir (lignes FAIRE:) -> Jarvis le fait avec ses commandes et dit le résultat
        try:
            import jarvis_contenu_externe
            bloque = jarvis_contenu_externe.risque_recent()
        except Exception:
            bloque = False
        try:                     # 08/12/2026 (sécurité S2) : l'IA vient de lire elle-même une page, une recherche, un fichier
            import jarvis_contenu_externe
            lecture = jarvis_contenu_externe.outil_exterieur_recent()
        except Exception:
            lecture = True       # dans le doute, les actions demandent l'accord
        t_execution = time.time()
        reponse, resultats_actions = jarvis_actions_ia.executer(
            reponse, lambda c: commande_instantanee([c], annoncer=lambda texte: point_pret.put((texte, "rappel"))),
            bloque=bloque, confirmer=jarvis_commandes.demander_confirmation, lecture_exterieure=lecture,
            demande=(derniers_textes[0] if derniers_textes else demande))
        if resultats_actions:
            duree_execution = time.time() - t_execution      # 2.24 (B12) : le temps des actions demandées par l'IA
            print(f"(Durées : exécution {duree_execution:.2f} s)")
            rapport("ecoute", "exec_nb")
            rapport("ecoute", "exec_ms", int(duree_execution * 1000))
            reponse = (reponse.strip() + " " + resultats_actions).strip()
        bilan_memoire = {}
        reponse = jarvis_memoire.appliquer_balises(reponse, bilan=bilan_memoire)
        if not reponse:
            reponse = ("C'est noté." if bilan_memoire.get("retenu") else
                       "C'est oublié." if bilan_memoire.get("oublie") else
                       "Je n'ai pas de résultat à confirmer.")
        if par_ia in ("gemini", "locale", "secours"):       # 1.82 : Gemini n'a pas Internet -> Jarvis propose la recherche Google
            try:
                import jarvis_local
                import jarvis_web
                reponse = jarvis_local.proposer_google_apres_ia(derniers_textes[0] if derniers_textes else demande, reponse,
                                                                 jarvis_commandes.demander_confirmation,
                                                                 jarvis_web.ouvrir_devant)
            except Exception as erreur_google:
                print("Proposition Google après l'assistant :", erreur_google)
        # 1.82 : qui a vraiment répondu (Claude, Gemini ou autre assistant), sinon le rapport disait « Claude » pour Gemini
        jarvis_memoire.noter_echange(derniers_textes[0] if derniers_textes else demande, reponse, par_ia or "claude", demande)
    derniere_reponse = reponse
    etat("erreur" if erreur else "reponse")
    if not erreur:
        if time.time() - debut_traitement > DUREE_TACHE_LONGUE and not (flux and flux.a_parle):
            jarvis_voix.son_fini()                 # une longue tâche est finie : petit son avant la réponse
        reponse_seule = reponse
        reponse = avec_salutation(bonjour_profil + reponse)
    if flux and flux.a_parle and not erreur:           # déjà dite, au fur et à mesure
        print(f"(Durées : {flux.detail()})")
        if flux.premier_son is not None and flux.t_phrase is not None:
            _noter_premiere_voix(flux.debut + flux.premier_son, flux.debut + flux.t_phrase, debut_traitement, whisper_ici)
        interrompu = parler(resultats_actions) if resultats_actions else False   # le résultat des actions FAIRE
    else:
        interrompu = _parler_reponse(reponse, debut_traitement, whisper_ici)
    if not erreur:
        if reponse or (flux and flux.a_parle):
            _apres_echange(interrompu)
        interrompu = _poser_question_accueil(reponse_seule, interrompu)
    preparer_ecoute(recognizer)
    return interrompu


def _noter_intention(derniers_textes, demande, etape, par):
    """15/12/2026 : qui a répondu à cette demande (pour « Jarvis, pourquoi cette réponse ? », jarvis_intentions)."""
    try:
        import jarvis_intentions
        jarvis_intentions.noter(derniers_textes[0] if derniers_textes else demande, etape, par)
    except Exception as erreur:
        print("(Intentions :", type(erreur).__name__, erreur, ")")


def traiter_ecrit(demande, recognizer):
    """2.05 : une demande venue de Telegram (jarvis_telegram.Demande) est traitée comme une demande écrite ;
    ce que Jarvis dirait part sur Telegram au lieu d'être dit à la maison."""
    telegram = False
    try:
        import jarvis_telegram
        telegram = jarvis_telegram.debut_traitement(demande)
    except Exception as erreur_telegram:
        print("(Telegram :", type(erreur_telegram).__name__, erreur_telegram, ")")
    try:
        _traiter_ecrit_corps(str(demande), recognizer)
    finally:
        if telegram:
            jarvis_telegram.fin_traitement()


def _traiter_ecrit_corps(demande, recognizer):
    """Une demande tapée dans la fenêtre de discussion. Même traitement qu'une demande dite, et Jarvis répond
    aussi à voix haute (sauf en mode nuit, comme toujours) ; il ne guette pas de suite à la voix ensuite."""
    global _demande_ecrite
    print("Demande écrite :", demande)
    derniers_textes[:] = [demande]
    baisser_son()
    try:
        if _STOP_SEUL.fullmatch(demande):
            jarvis_commandes.tout_abandonner()
            sous_titre("")
        elif _report_maj_demande(demande):
            etat("reponse")
        elif est_politesse(demande) and not jarvis_commandes.confirmation_en_attente():
            etat("reponse")
            speak(phrase_variee(REMERCIEMENTS))
        else:
            _demande_ecrite = True
            interrompu = False
            try:
                interrompu = traiter(demande, recognizer)
                # Une veille saisie au clavier ne doit pas abréger le prochain échange vocal.
                jarvis_comprendre.prendre_veille()
            finally:
                _demande_ecrite = False
            if interrompu:
                _reprendre_apres_nom(recognizer)
    finally:
        remonter_son()
    preparer_ecoute(recognizer)
    etat("veille")


def apprendre_voix_guidee(recognizer):
    """Jarvis dit une phrase, attend qu'on la répète, puis passe à la suivante (empreinte de la voix)."""
    prenom = jarvis_profils.prenom_actif()
    bravo = ["Super !", "Très bien !", "Bravo !", "Parfait !", "Génial !"]
    debut = "Écoute bien, et répète chaque phrase après le bip. "
    silences = 0                                  # réponses vides d'affilée : personne n'est là
    for i, phrase in enumerate(jarvis_locuteur.phrases_guide(prenom)):
        for essai in range(3):
            etat("reponse")
            consigne = (f"{debut}Répète : {phrase}" if essai == 0
                        else f"Pas grave ! Écoute bien, et répète après le bip : {phrase}")
            speak(consigne)             # dit en entier : un mot entendu pendant la consigne ne coupe rien
            preparer_ecoute(recognizer)
            bip(attendre=False)
            etat("ecoute")
            entendu = ecouter_demande(recognizer, DELAI_ECOUTE_DEMANDE, bip_au_debut=True, appel=False) or ""
            print(f"(Voix : phrase {i + 1}, entendu : {entendu!r})")
            silences = 0 if entendu.strip() else silences + 1
            if silences >= 4:
                etat("reponse")
                jarvis_locuteur.annuler_guide("personne")
                parler("Je n'entends personne, alors on arrête. Tu pourras recommencer quand tu veux.")
                return False
            if re.search(r"\b(stop|arr[eê]te|annule|j'arr[eê]te|on arr[eê]te)\b", entendu.lower()):
                etat("reponse")
                if len(jarvis_locuteur._guide["vecteurs"]) >= 4:          # assez de phrases : on garde
                    return parler("D'accord, on arrête là. " + jarvis_locuteur.terminer_guide(prenom))
                jarvis_locuteur.annuler_guide("arrete")
                parler("D'accord, on arrête. Tu pourras recommencer quand tu veux.")
                return False
            if entendu and jarvis_locuteur.apprendre_phrase(entendu, phrase):
                print(f"(Voix : phrase {i + 1} retenue.)")
                debut = random.choice(bravo) + " "
                break
            jarvis_locuteur._resultat(delai=0)        # empreinte de cette réponse : oubliée
            debut = ""
        else:
            debut = "On passe à la suivante. "
    etat("reponse")
    return parler(jarvis_locuteur.terminer_guide(prenom))


_REPONSE_RATEE = re.compile(r"^\W*(?:Je ne (?:trouve|sais|vois|peux|comprends)|Je n'(?:ai|arrive)|Désolé|Impossible|"
                            r"Il faut d'abord|Ce n'est pas|Rien ne |.{0,60}n'est pas install)", re.I)


def _question_accueil(reponse=""):
    """Ajouté après la réponse : une question de premiers pas (nouvel utilisateur), sinon, sur un profil enfant,
    le bilan des étoiles du dimanche ou la proposition du défi du jour (une fois par jour au plus)."""
    if _mode_jeu_actif():                        # 2.04 : en mode jeu, ni question ni astuce après la réponse
        return ""
    if getattr(jarvis_maj, "lancee", False):     # « je lance la mise à jour » : Jarvis s'arrête, la réponse serait perdue
        return ""
    if reponse and _REPONSE_RATEE.match(str(reponse)):   # après un « je ne trouve pas… », pas de question ni de visite :
        return ""                                        # elle attendra la prochaine réponse
    # 08/12/2026 (bilan des conversations, 3 fois) : la réponse posait déjà une question (« tu veux que je... ? »), puis
    # l'astuce « apprends ma voix ? Dis oui » s'ajoutait : le « oui » de la personne lançait l'apprentissage de la voix.
    # Une réponse qui se termine par une question n'a plus de question d'accueil ni d'astuce derrière elle.
    if jarvis_commandes.confirmation_en_attente():
        return ""
    if reponse and re.search(r"\?$|\b(?:dis|dites|dises|réponds|répondez)\s+(?:simplement\s+)?\W*oui\b",
                             str(reponse).strip(), re.I):
        return ""
    try:
        question = jarvis_accueil.question()
        if question:
            return " " + question
        suite = jarvis_foyer.a_ajouter_apres(True)
        if suite or jarvis_commandes.confirmation_en_attente():
            return suite                      # (un « oui » est déjà attendu : pas d'astuce par-dessus)
        astuce = jarvis_locuteur.astuce(jarvis_commandes.demander_confirmation)
        return (" " + astuce) if astuce else ""
    except Exception as erreur:
        print("Accueil :", erreur)
        return ""


PAUSE_AVANT_QUESTION = 0.7     # secondes entre la réponse et la question de premiers pas


def _poser_question_accueil(reponse, interrompu):
    """La question de premiers pas (ou le mot du profil enfant) est dite À PART, après une courte pause : collée à la
    réponse (« Il est 13 heures 27. Au fait, tu préfères… »), on ne comprenait pas qu'une question était posée.
    Rien n'est demandé si la réponse vient d'être interrompue. Renvoie True si Jarvis a été interrompu."""
    if interrompu:
        return True
    question = (_question_accueil(reponse) or "").strip()
    if not question:
        return False
    time.sleep(PAUSE_AVANT_QUESTION)
    return parler(question)


_FIN_DE_PHRASE = re.compile(r"[.!?…][»\")]?\s")
_DEBUT_BALISE = re.compile(r"\n\s*H(?:I(?:S(?:T(?:O(?:I(?:R(?:E)?)?)?)?)?)?)?\s*:?\s*$|^\s*HISTOIRE\s*:", re.M)


def raconter(message, demande, recognizer):
    """Longue histoire (mode enfant) : Jarvis lit l'histoire au fur et à mesure que Claude l'écrit,
    au lieu d'attendre la fin (environ 30 secondes). Renvoie True si interrompu."""
    global derniere_reponse
    morceaux, verrou, fini, resultat = [], threading.Lock(), threading.Event(), {}

    def recevoir(texte):
        with verrou:
            morceaux.append(texte)

    def travail():
        try:
            reponse, erreur = claude.demander(message, morceau=recevoir)
            if erreur and claude_indisponible(reponse):              # pas de Claude : un autre assistant raconte
                try:
                    import jarvis_assistants
                    if jarvis_assistants.utilisable_maintenant():
                        texte_autre, _nom, _e = jarvis_assistants.demander(demande, True)
                        if texte_autre:
                            _secours_dernier["nom"] = str(_nom or "")
                            reponse, erreur = texte_autre, False
                            recevoir(reponse)
                except Exception as e_autre:
                    print("Secours histoire :", e_autre)
            if not erreur:
                reponse = jarvis_enfant.appliquer(reponse)       # résumé gardé pour « la suite »
                jarvis_memoire.noter_echange(demande, reponse)
            resultat["r"] = (reponse, erreur)
        finally:
            fini.set()

    threading.Thread(target=travail, daemon=True).start()
    etat("reponse")
    speak("Je prépare ton histoire.")
    lu, interrompu, tout = 0, False, ""
    replique_ouverte = False
    while True:
        termine = fini.is_set()
        with verrou:
            tout = "".join(morceaux)
        balise = _DEBUT_BALISE.search(tout)
        lisible = tout[:balise.start()] if balise else tout
        reste = lisible[lu:]
        if termine:
            bout = reste
        else:
            fins = list(_FIN_DE_PHRASE.finditer(reste))
            bout = reste[:fins[-1].end()] if fins else ""
            if lu == 0 and len(bout) < 250:          # le premier morceau : quelques phrases, pour bien démarrer
                bout = ""
        if bout.strip():
            lu += len(bout)
            # Deux voix : une réplique coupée entre deux morceaux garde sa voix dans le morceau suivant
            texte_bout = (jarvis_voix.OUVRE_AUTRE_VOIX if replique_ouverte else "") + bout
            replique_ouverte = texte_bout.count(jarvis_voix.OUVRE_AUTRE_VOIX) > texte_bout.count(jarvis_voix.FERME_AUTRE_VOIX)
            if replique_ouverte:
                texte_bout += jarvis_voix.FERME_AUTRE_VOIX
            interrompu = parler(re.sub(r"[*_#`>]", "", texte_bout))
            if interrompu:
                break
            continue
        if termine:
            break
        time.sleep(0.2)
    reponse, erreur = resultat.get("r", ("", False))
    if erreur and not lu:
        print("Claude :", reponse)
        etat("erreur", "Problème avec Claude")
        interrompu = parler(reponse)
    print("Claude (histoire lue au fur et à mesure) :", len(tout.split()), "mots")
    derniere_reponse = jarvis_voix.sans_balises_voix(re.sub(r"[*_#`>]", "", (tout[:_DEBUT_BALISE.search(tout).start()]
                                                if _DEBUT_BALISE.search(tout) else tout))).strip() or derniere_reponse
    preparer_ecoute(recognizer)
    return interrompu


# « redémarre-toi », y compris mal entendu (« redémarte-toi », « redémarre temps »)
DEMANDE_REDEMARRAGE = re.compile(r"\b(red[ée]mar\w*|relance\w*)[- ]+(toi|toit|temps|toa)\b|\b(red[ée]mar\w*|relance) jarvis\b"
                                 r"|^\W*(?:jarvis\W+)?red[ée]mar(?:re|res|rer|é)\W*$")   # « Jarvis, redémarre » tout court


_FERMETURE_LOCALE = re.compile(
    r"\s*(?:jarvis[ ,:!]+)?(?:[ée]tein[st][- ]toi|[ée]teignez[- ]vous)"
    r"(?:[ ,]+(?:jarvis|s'il (?:te|vous) pla[iî]t|merci))?[.!, ]*", re.I)


def _fermeture_locale(demande, reprise):
    """Uniquement un ordre direct de la personne sur le PC. Jamais une variante secondaire, un texte dicté ou une reprise."""
    if reprise or not _FERMETURE_LOCALE.fullmatch(demande):
        return False
    if jarvis_commandes._dictee_en_cours() or jarvis_commandes.dictee_createur_en_attente():
        return False
    import jarvis_telegram
    if jarvis_telegram.en_traitement() or jarvis_enfant.actif() or jarvis_extras.invite():
        return False
    return True


def _fermer_jarvis_local():
    """Même code de sortie que le menu. Le gardien ne doit pas relancer Jarvis."""
    import jarvis_incidents
    for action in (jarvis_commandes.tout_abandonner, remonter_son, claude.arreter):
        try:
            action()
        except Exception as erreur:
            print("Fermeture de Jarvis :", type(erreur).__name__)
    etat("arret")
    time.sleep(0.8)
    jarvis_incidents.sortir(0)


def redemarrer():
    """Relance Jarvis : par le gardien s'il est là, sinon par le raccourci."""
    remonter_son()
    try:
        claude.arreter()
    except Exception:
        pass
    print("(Redémarrage demandé.)")
    etat("arret")                      # le réacteur se referme
    time.sleep(0.8)
    if os.environ.get("JARVIS_GARDIEN"):
        __import__("jarvis_incidents").sortir(3)
    subprocess.Popen('cmd /c "timeout /t 2 >nul & start "" "' + os.path.join(DOSSIER_JARVIS, "Jarvis.lnk") + '""',
                     shell=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    __import__("jarvis_incidents").sortir(0)


def nombre_de_mots(texte):
    """Les vrais mots de la phrase (« Ouh ! » -> 1, « l'heure » -> 2) : la ponctuation ne compte pas."""
    return len(re.findall(r"\w+", texte or ""))


def conversation(demande, recognizer):
    """Traite la demande, puis accepte des suites sans redire « Jarvis »."""
    essais_courts = 0
    while demande:
        try:                                    # journal local seulement : ce que Jarvis a compris, pour améliorer la compréhension
            autres = [x for x in (derniers_textes or []) if x and x != demande]
            print("Demande comprise :", repr(demande) + (" | autre version : " + repr(autres[0]) if autres else ""))
        except Exception:
            pass
        # « Jarvis » redit pendant la conversation : on écoute la suite, sans déranger Claude
        if re.fullmatch(r"\W*jarvis\W*", demande, re.I) or (
                derniers_textes and re.fullmatch(r"\W*jarvis\W*", derniers_textes[0], re.I)):
            bip(attendre=False)
            etat("ecoute")
            demande = ecouter_demande(recognizer, DELAI_ECOUTE_DEMANDE, bip_au_debut=True)
            continue
        if _report_maj_demande(demande):
            preparer_ecoute(recognizer)
            break
        if _ATTENDS_SEUL.fullmatch(demande) and not jarvis_commandes.confirmation_en_attente():
            print("« " + demande + " » : j'attends la suite.")
            bip(attendre=False)
            etat("ecoute")
            demande = ecouter_demande(recognizer, DELAI_ECOUTE_DEMANDE, bip_au_debut=True, appel="suite")   # un bip, pas un appel
            continue
        if _STOP_SEUL.fullmatch(demande):
            jarvis_commandes.tout_abandonner()
            preparer_ecoute(recognizer)          # « Jarvis... stop » : il se tait simplement
            break
        if est_politesse(demande) and not jarvis_commandes.confirmation_en_attente():
            speak(phrase_variee(REMERCIEMENTS))
            preparer_ecoute(recognizer)
            break
        # les mots seulement : « Ouh ! » est un mot (et un point d'exclamation), pas une demande de deux mots
        if (nombre_de_mots(demande) < MOTS_MINIMUM and not jarvis_commandes.confirmation_en_attente()
                and not re.match(r"\W*(bonjour|bonsoir|salut)\W*$", demande, re.I)
                and not jarvis_commandes.mot_court(demande)
                and not jarvis_accueil.en_attente_de_reponse()
                and not (derniere_reponse or "").rstrip().endswith("?")
                and not re.fullmatch(r"temp[ée]rature|\d+", _normaliser(demande))
                and not DEMANDE_REDEMARRAGE.search(demande.lower())):
            print("Demande trop courte :", demande)
            try:
                video = son_pc_rapide()
            except Exception:
                video = False
            if video:              # une vidéo qui dit « Jarvis » : on ne répond rien, plutôt que « tu peux répéter ? »
                print("(Le PC joue du son : sans doute une vidéo, retour en veille sans rien dire.)")
                rapport("faux_reveil", "son du PC", demande)
                preparer_ecoute(recognizer)
                etat("veille")
                return
            if _mot_isole_incertain(demande, derniers_textes):
                rapport("faux_reveil", "mot isolé non reconnu")
                preparer_ecoute(recognizer)
                etat("veille")
                return
            essais_courts += 1
            rapport("incompris", demande, "demande trop courte")
            _extrait_fin(demande, "Je n'ai pas compris.", True)                              # 2.20
            if essais_courts > 1:
                speak("Je n'ai pas compris, redis Jarvis quand tu veux.")
                preparer_ecoute(recognizer)
                etat("veille")
                return
            speak("Je n'ai pas bien compris, tu peux répéter ?")
            preparer_ecoute(recognizer)
            etat("ecoute")
            demande = ecouter_demande(recognizer, DELAI_ECOUTE_DEMANDE)
            continue
        essais_courts = 0
        resultat = traiter(demande, recognizer)
        if not resultat and jarvis_comprendre.prendre_veille():      # « au revoir », « ferme-toi »
            preparer_ecoute(recognizer)
            break
        if resultat:
            if coupe_par_jarvis:       # coupé par « Jarvis » : on abandonne la réponse et on écoute la suivante
                par_la_voix = jarvis_conversation.coupe_par_voix       # coupé en parlant, sans « Jarvis » ni bip
                if not par_la_voix:
                    bip(attendre=False)
                etat("ecoute")
                if par_la_voix:
                    jarvis_conversation.rejouer_debut(audio_queue)
                demande = ecouter_demande(recognizer, DELAI_ECOUTE_DEMANDE, bip_au_debut=not par_la_voix)
                jarvis_conversation.coupe_par_voix = False
                residu = bool(par_la_voix and demande
                              and jarvis_conversation.est_residu_d_echo([demande] + list(derniers_textes or [])))
                if par_la_voix:        # coupé sans qu'on lui parle ensuite : c'était sa propre voix dans le micro
                    jarvis_conversation.noter_coupure(bool(demande) and not residu)
                if residu:
                    print("(Écho de Jarvis ignoré, ce n'était pas une demande. Entendu :", demande[:80], ")")
                    etat("ecoute")
                    demande = ecouter_demande(recognizer, jarvis_conversation.delai_suite(DELAI_SUITE))
                continue
            break                      # interrompu par « stop » : retour en veille
        # Une nouvelle version trouvée sur GitHub au démarrage : annoncée une fois, après une réponse
        # (pas juste après une question d'accueil : une seule question à la fois)
        if (not jarvis_commandes.confirmation_en_attente() and not jarvis_accueil.en_attente_de_reponse()
                and not _mode_jeu_actif() and jarvis_maj.a_annoncer()):
            if _proposer_maj():
                break
        elif (not jarvis_commandes.confirmation_en_attente() and not jarvis_accueil.en_attente_de_reponse()):
            try:                           # une annonce signée, dite une seule fois, après une réponse (jamais en pleine question)
                import jarvis_annonces
                texte_annonce = jarvis_annonces.a_dire() or __import__("jarvis_veille").a_dire()   # veille (1.85)
            except Exception:
                texte_annonce = None
            if texte_annonce and parler(texte_annonce):
                break
        # Après une question (éteindre le PC ? une question de quiz ?), Jarvis attend plus longtemps la réponse
        delai = (DELAI_ECOUTE_DEMANDE if jarvis_commandes.confirmation_en_attente()
                 or (derniere_reponse or "").rstrip().endswith("?") else DELAI_SUITE)
        delai = jarvis_conversation.delai_suite(delai)        # mode conversation : la conversation reste ouverte plus longtemps
        # Si le PC joue du son (vidéo, musique), Jarvis ne guette pas de suite : il prendrait ce son
        # pour une demande. Il écoute quand même s'il vient de poser une question.
        attend_reponse = (jarvis_commandes.confirmation_en_attente()
                          or (derniere_reponse or "").rstrip().endswith("?"))
        if not attend_reponse and _mode_jeu_actif():     # 2.04 : en mode jeu, Jarvis n'écoute que son nom
            print("(Mode jeu : pas d'écoute de suite, redis « Jarvis ».)")
            break
        if not attend_reponse and son_pc():
            print("(Le PC joue du son : pas d'écoute de suite, redis « Jarvis ».)")
            break
        print("(J'écoute une éventuelle suite pendant", delai, "secondes...)")
        etat("ecoute")
        demande = ecouter_demande(recognizer, delai)
        if (demande and not jarvis_commandes.confirmation_en_attente() and not jarvis_accueil.en_attente_de_reponse()
                and _suite_incoherente(deux_ecoutes)):
            print("(Suite ignorée : les deux écoutes n'ont pas entendu la même chose, sans doute une conversation à côté. "
                  "Entendu :", demande[:80], ")")
            rapport("faux_reveil", "suite incohérente")
            break
        if demande and not attend_reponse and _bavardage(demande):
            print("(Suite ignorée : quelqu'un parle à côté, pas à Jarvis. Entendu :", demande[:80], ")")
            break
        if demande and not attend_reponse and son_pc():
            print("(Suite ignorée : le PC s'est mis à jouer du son. Entendu :", demande[:80], ")")
            break
    print("(Retour en veille : dis « Jarvis » pour me réveiller.)")
    etat("veille")


ECOUTE_OCCUPEE_APRES = 15 * 60     # secondes sans un tour de la boucle d'écoute avant de le noter
_tour_ecoute = {"quand": 0.0, "fil": None, "note": 0.0}


def _battre_ecoute():
    """Appelé à chaque tour de la boucle d'écoute (avec ou sans micro) : elle vit."""
    _tour_ecoute["quand"] = time.time()
    if _tour_ecoute["fil"] is None:
        _tour_ecoute["fil"] = threading.get_ident()


def ou_en_est_l_ecoute():
    """Où la boucle d'écoute est arrêtée en ce moment : « fichier:ligne fonction », du plus profond au moins profond."""
    cadre = sys._current_frames().get(_tour_ecoute["fil"])
    if cadre is None:
        return "inconnu"
    import traceback
    pile = traceback.extract_stack(cadre)[-4:]
    return " < ".join(f"{os.path.basename(c.filename)}:{c.lineno} {c.name}" for c in reversed(pile))


def ecoute_occupee(maintenant=None):
    """Depuis combien de secondes la boucle d'écoute n'a pas tourné, si c'est plus que ECOUTE_OCCUPEE_APRES ; sinon 0."""
    if not _tour_ecoute["quand"]:
        return 0
    age = (maintenant or time.time()) - _tour_ecoute["quand"]
    return age if age >= ECOUTE_OCCUPEE_APRES else 0


def _surveiller_ecoute(pas=60):
    """Note une fois, par arrêt, l'endroit où l'écoute est occupée depuis trop longtemps. N'arrête rien."""
    dernier = time.time()
    while True:
        time.sleep(pas)
        maintenant = time.time()
        if maintenant - dernier > pas * 3:            # le PC sort de veille : on repart de zéro
            _tour_ecoute["quand"] = maintenant
        dernier = maintenant
        rapport("verifier_affichage", maintenant)
        age = ecoute_occupee(maintenant)
        if age and _tour_ecoute["note"] != _tour_ecoute["quand"]:
            _tour_ecoute["note"] = _tour_ecoute["quand"]
            rapport("diagnostic", "ecoute_occupee", "retard", attente_s=round(age))
            lieu = ou_en_est_l_ecoute()
            print(f"(Surveillance : l'écoute est occupée depuis {age / 60:.0f} minutes à : {lieu})")
            try:
                jarvis_rapports.erreur("ecoute", texte=f"écoute occupée depuis {age / 60:.0f} min à : {lieu}")
            except Exception:
                pass


def _peripheriques_audio():
    """Les noms des micros et des sorties son que Windows voit EN CE MOMENT (lu directement dans Windows :
    contrairement à PortAudio, cette liste suit les branchements sans rien relancer)."""
    import ctypes
    from ctypes import wintypes

    class _Entree(ctypes.Structure):
        _fields_ = [("wMid", wintypes.WORD), ("wPid", wintypes.WORD), ("vDriverVersion", wintypes.UINT),
                    ("szPname", ctypes.c_wchar * 32), ("dwFormats", wintypes.DWORD), ("wChannels", wintypes.WORD),
                    ("wReserved1", wintypes.WORD)]

    class _Sortie(ctypes.Structure):
        _fields_ = _Entree._fields_ + [("dwSupport", wintypes.DWORD)]
    winmm = ctypes.windll.winmm
    entrees, sorties = [], []
    for i in range(winmm.waveInGetNumDevs()):
        c = _Entree()
        if winmm.waveInGetDevCapsW(i, ctypes.byref(c), ctypes.sizeof(c)) == 0:
            entrees.append(c.szPname)
    for i in range(winmm.waveOutGetNumDevs()):
        c = _Sortie()
        if winmm.waveOutGetDevCapsW(i, ctypes.byref(c), ctypes.sizeof(c)) == 0:
            sorties.append(c.szPname)
    return tuple(entrees), tuple(sorties), _micro_par_defaut(winmm)


def _micro_par_defaut(winmm):
    """Numéro du micro par défaut de Windows (-1 si inconnu) : choisir un autre micro dans les Paramètres de Windows
    se voit ainsi tout de suite, comme un branchement (avant 1.74 : il fallait relancer Jarvis)."""
    try:
        import ctypes
        from ctypes import wintypes
        envoyer = winmm.waveInMessage
        envoyer.argtypes = [ctypes.c_void_p, wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p]
        envoyer.restype = wintypes.UINT
        numero, drapeaux = wintypes.DWORD(0), wintypes.DWORD(0)
        if envoyer(ctypes.c_void_p(0xFFFFFFFF), 0x2015, ctypes.byref(numero), ctypes.byref(drapeaux)) == 0:
            return int(numero.value)      # 0x2015 = DRVM_MAPPER_PREFERRED_GET, 0xFFFFFFFF = WAVE_MAPPER
    except Exception:
        pass
    return -1


_audio_vu = {"liste": None, "quand": 0.0, "revoir": 0.0}


_relecture_audio = threading.Event()


def _sortie_invalide(erreur):
    _relecture_audio.set()
    _incident_micro("sortie", erreur)


jarvis_voix.signaler_sortie_invalide = _sortie_invalide


def _peripheriques_changes():
    """Vrai (une fois) quand un micro, un casque ou un haut-parleur vient d'être branché ou débranché.
    Regardé au plus une fois par seconde ; vrai aussi 3 s après un changement (Windows met parfois un instant
    à choisir le nouvel appareil par défaut)."""
    maintenant = time.time()
    if _relecture_audio.is_set():
        _relecture_audio.clear()
        return True
    if maintenant - _audio_vu["quand"] < 1.0:
        return False
    _audio_vu["quand"] = maintenant
    try:
        liste = _peripheriques_audio()
    except Exception:
        return False
    ancienne, _audio_vu["liste"] = _audio_vu["liste"], liste
    try:                                       # 1.85 : le micro choisi dans les Reglages vient de changer
        import jarvis_audio_choix
        choisi = jarvis_audio_choix.choix("micro")
        if _audio_vu.get("choisi", choisi) != choisi:
            _audio_vu["choisi"] = choisi
            return True
        _audio_vu["choisi"] = choisi
    except Exception:
        pass
    if ancienne is not None and liste != ancienne:
        _audio_vu["revoir"] = maintenant + 3
        return True
    if _audio_vu["revoir"] and maintenant >= _audio_vu["revoir"]:
        _audio_vu["revoir"] = 0.0
        return True
    return False


_audio_annonce = {"quand": 0.0}


def _annonce_audio():
    """1.85 : la phrase à dire si le micro ou le haut-parleur choisi dans les Réglages vient de disparaître ou de revenir
    (regardé toutes les 2 secondes au plus, dans la liste que Windows voit en ce moment), sinon None."""
    annonce_secours, _micro_secours["annonce"] = _micro_secours["annonce"], None
    if annonce_secours:                     # passage au micro de secours, ou retour au micro habituel
        return annonce_secours
    maintenant = time.time()
    if maintenant - _audio_annonce["quand"] < 2:
        return None
    _audio_annonce["quand"] = maintenant
    try:
        import jarvis_audio_choix
        entrees, sorties, _defaut = _peripheriques_audio()
        return jarvis_audio_choix.annonce_changement(entrees, sorties)
    except Exception:
        return None


def _changer_de_micro():
    """Un appareil audio a été branché ou débranché : le micro est rouvert sur l'appareil par défaut de Windows."""
    micro = _micro_actif
    if micro is None:
        return None
    secours = _micro_secours["nom"]
    _micro_secours.update(index=None, nom="")          # le micro habituel est peut-être revenu : on le reprend
    print("(Micro : changement d'appareil audio, je rouvre le micro choisi ou celui de Windows.)")
    bloc = micro.rouvrir(True, 3)
    if bloc is not None:
        nom = _nom_micro_utilise()
        print("(Micro utilisé :", nom, ")")
        try:
            import jarvis_audio_choix
            if secours and nom and not jarvis_audio_choix._meme_appareil(nom, secours):
                _micro_secours["annonce"] = f"Je reprends le micro « {nom} »."
        except Exception:
            pass
    return bloc


def _prochain_bloc(file_audio, debut, deja_recu):
    """Attend le prochain bloc de son du micro. Renvoie (bloc, True), ou (None, False) si le micro n'a encore rien envoyé
    depuis le lancement (Windows peut être occupé : on attend jusqu'à MICRO_MUET_DEMARRAGE secondes).
    Lève RuntimeError si le micro se tait en cours de route (débranché), ou si rien n'est jamais arrivé dans ce délai.
    Un micro ou un casque branché ou débranché est vu en une seconde : le micro est aussitôt rouvert."""
    if deja_recu and _peripheriques_changes():
        bloc = _changer_de_micro()
        if bloc is not None:
            return bloc, True
    fin = time.time() + MICRO_MUET
    try:
        while True:
            try:
                return file_audio.get(timeout=1.0), True
            except queue.Empty:
                if deja_recu and _peripheriques_changes():
                    bloc = _changer_de_micro()
                    if bloc is not None:
                        return bloc, True
                if time.time() >= fin:
                    raise
    except queue.Empty:
        if not deja_recu and time.time() - debut < MICRO_MUET_DEMARRAGE:
            if not _prochain_bloc.attente_dite:
                _prochain_bloc.attente_dite = True
                print("(Le micro n'a encore rien envoyé : j'attends encore un peu, Windows est peut-être occupé.)")
            return None, False
        _incident_micro("absence")
        bloc = _retablir_micro()                       # 3 essais pour le retrouver, puis le message
        if bloc is not None:
            return bloc, True
        raise RuntimeError("le micro n'envoie plus de son (débranché ?)")


_prochain_bloc.attente_dite = False


_micro_actif = None


class _MicroRobuste:
    """Le micro ouvert, qu'on peut rouvrir sans arrêter Jarvis quand il se tait."""

    def __init__(self):
        self.flux = None

    def __enter__(self):
        global _micro_actif
        if micro_coupe and micro_total:              # 2.20 : coupure entière retrouvée au démarrage : rien n'est ouvert
            _ferme_par_coupure[0] = True
            _micro_actif = self
            print("(Micro entièrement coupé : le micro de Windows n'est pas ouvert.)")
            return self
        try:
            self.flux = _ouvrir_micro()
            self.flux.start()
        except Exception as erreur:
            self.fermer()
            self._attendre_ouverture(erreur)         # micro vu par Windows mais refusé : on attend, sans s'arrêter
        _micro_actif = self
        return self

    def _attendre_ouverture(self, erreur):
        """Windows voit un micro mais refuse de l'ouvrir (confidentialité, autre application, pilote) : avant, Jarvis
        s'arrêtait et le gardien le relançait toutes les 7 secondes, sans fin. Maintenant il reste ouvert, dit pourquoi
        (la fenêtre de discussion marche) et réessaie tout seul, jusqu'à ce que le micro s'ouvre."""
        _incident_micro("refus", erreur)
        print("Micro impossible à ouvrir :", erreur)
        try:
            rapport("ecoute", "micro_refuse")
        except Exception:
            pass
        texte_micro, etat_micro, mot_micro = message_micro_inouvrable(erreur, _confidentialite_micro())
        if texte_micro == MICRO_REFUSE_MESSAGE and _ouvrir_confidentialite_micro():
            texte_micro = MICRO_REFUSE_OUVERT
        etat("erreur", etat_micro)
        print("(Micro qui ne s'ouvre pas : " + mot_micro + ".)")
        sous_titre(texte_micro)
        debut = time.time()
        message = True
        while True:
            _patienter(30 if time.time() - debut >= MICRO_ABANDON else 6)
            try:
                sd._terminate()
                sd._initialize()
            except Exception:
                pass
            try:
                self.flux = _ouvrir_micro()
                self.flux.start()
                print("(Micro ouvert.)")
                sous_titre("")
                etat("veille")
                return
            except Exception:
                self.fermer()
            if message and time.time() - debut >= MICRO_MESSAGE_DUREE:
                sous_titre("")
                message = False

    def __exit__(self, *args):
        global _micro_actif
        _micro_actif = None
        self.fermer()
        return False

    def fermer(self):
        flux, self.flux = self.flux, None
        if flux is not None:
            for action in (flux.stop, flux.close):
                try:
                    action()
                except Exception:
                    pass

    def rouvrir(self, reinitialiser, attente):
        """Ferme et rouvre le micro (en réinitialisant PortAudio si demandé). Renvoie un bloc de son, ou None."""
        self.fermer()
        precedent = _dernier_rappel
        _niveaux_capture.clear()
        self.peripherique_indisponible = False
        if reinitialiser:
            try:
                sd._terminate()
                sd._initialize()
            except Exception:
                pass
        while True:
            try:
                audio_queue.get_nowait()
            except queue.Empty:
                break
        try:
            self.flux = _ouvrir_micro()
            self.flux.start()
            bloc = audio_queue.get(timeout=attente)
            mesures = {} if precedent is None else {"intervalle_ms": round((time.monotonic() - precedent) * 1000)}
            _incident_micro("retour", **mesures)
            return bloc
        except queue.Empty:
            self.fermer()
            return None
        except Exception as erreur:
            _incident_micro("refus", erreur)
            self.fermer()
            self.peripherique_indisponible = bool(_PERIPHERIQUE_INVALIDE.search(str(erreur)))
            print("(Micro : réouverture impossible :", erreur, ")")
            return None


_ferme_par_coupure = [False]    # 2.20 : le micro de Windows a été fermé par la coupure entière


def _battement_micro_ferme():
    """2.20 : micro entièrement coupé. Ferme le micro de Windows s'il est ouvert, oublie le son déjà reçu, puis rend un
    bloc VIDE après la durée d'un bloc : la boucle continue (demandes écrites, rappels, mises à jour) sans aucun son."""
    global niveau_micro
    micro = _micro_actif
    if micro is not None and micro.flux is not None:
        micro.fermer()
        print("(Micro entièrement coupé : le micro de Windows est fermé.)")
    _ferme_par_coupure[0] = True
    vider_audio()
    _niveaux_capture.clear()
    niveau_micro = 0.0
    time.sleep(BLOC_AUDIO / SAMPLE_RATE)
    return b""


def _rouvrir_apres_coupure(recognizer):
    """2.20 : le micro vient d'être rallumé : on rouvre le micro de Windows et on repart d'une écoute neuve."""
    _ferme_par_coupure[0] = False
    micro = _micro_actif
    if micro is None:
        return
    bloc = micro.rouvrir(False, 3)
    if bloc is None and micro.flux is None:
        micro._attendre_ouverture(RuntimeError("réouverture du micro après la coupure"))
    try:
        recognizer.Reset()
    except Exception:
        pass
    vider_audio()
    print("(Micro rouvert après la coupure.)")


_sans_micro_traiter = None      # fonction de main() : traite la fenêtre de discussion, les rappels et les alertes


def _patienter(secondes):
    """Attend sans rien bloquer : pendant ce temps la fenêtre de discussion, les rappels et les alertes sont traités,
    pour que Jarvis reste utilisable même quand aucun micro n'est branché."""
    for _ in range(max(1, int(secondes / 0.3))):
        if _peripheriques_changes():
            return                      # un appareil vient d'être branché : on essaie tout de suite
        if _sans_micro_traiter is not None:
            try:
                _sans_micro_traiter()
            except Exception as erreur:
                print("(Sans micro, traitement ignoré :", erreur, ")")
        time.sleep(0.3)


def _nom_micro_utilise():
    """Nom du micro que Jarvis ouvre en ce moment (choisi, de secours ou celui de Windows), ou ""."""
    try:
        idx = _micro_choisi()
        return str(sd.query_devices(idx if idx is not None else sd.default.device[0])["name"])
    except Exception:
        return ""


def _autres_micros(muet):
    """(numéro, nom) des autres vrais micros branchés, sans celui qui ne répond pas (« muet »), sans le mixage
    stéréo ni les entrées virtuelles, dans l'ordre où Windows les donne."""
    try:
        import jarvis_audio_choix as A
        resultat = []
        for nom in A.lister_micros():
            bas = nom.lower()
            if any(x in bas for x in MICRO_SECOURS_EXCLUS):
                continue
            if muet and A._meme_appareil(nom, muet):
                continue
            idx = A.index_de(nom, True)
            if idx is not None and idx not in [r[0] for r in resultat]:
                resultat.append((idx, nom))
        return resultat
    except Exception as erreur:
        print("(Micro de secours : liste impossible :", erreur, ")")
        return []


def _essayer_micro_de_secours(micro):
    """Le micro utilisé reste muet après 3 essais : on essaie les autres micros branchés, un par un. Renvoie un bloc de
    son (le micro de secours est alors gardé jusqu'au prochain changement d'appareil audio), ou None."""
    muet = _nom_micro_utilise()
    candidats = _autres_micros(muet)
    _micro_secours.update(index=None, nom="")
    for idx, nom in candidats:
        print(f"(Micro de secours : j'essaie « {nom} ».)")
        _micro_secours["index"] = idx
        try:
            bloc = micro.rouvrir(True, MICRO_SECOURS_ATTENTE)
        except Exception as erreur:
            print("(Micro de secours refusé :", erreur, ")")
            bloc = None
        if bloc is not None:
            _micro_secours["nom"] = nom
            avant = f"Le micro « {muet} » ne répond plus" if muet else "Ton micro ne répond plus"
            _micro_secours["annonce"] = (f"{avant} : j'écoute avec « {nom} » en attendant. Je reprendrai l'autre "
                                         "dès qu'il sera rebranché.")
            print(f"(Micro de secours : « {nom} » répond, je l'utilise à la place de « {muet} ».)")
            try:
                rapport("ecoute", "micro_secours")
            except Exception:
                pass
            return bloc
    _micro_secours.update(index=None, nom="")
    return None


def _retablir_micro():
    """Le micro ne répond plus : 3 essais pour le retrouver, puis les autres micros branchés (micro de secours). Sans
    succès, « Aucun micro détecté » reste affiché environ 2 minutes au-dessus du réacteur (en continuant d'essayer).
    Si le pilote signale une entrée invalide, rester disponible au clavier jusqu’au retour du micro.
    Renvoie un bloc de son, ou None si le flux reste muet (Jarvis s'arrête alors et le gardien le relance, comme
    avant)."""
    micro = _micro_actif
    if micro is None:
        return None
    for essai in range(1, MICRO_ESSAIS + 1):
        print(f"(Le micro ne répond plus : essai {essai} sur {MICRO_ESSAIS} pour le retrouver.)")
        bloc = micro.rouvrir(essai > 1, MICRO_ESSAI_ATTENTE)
        if bloc is not None:
            print("(Micro retrouvé.)")
            return bloc
    bloc = _essayer_micro_de_secours(micro)
    if bloc is not None:
        return bloc
    print(f"Aucun micro détecté après {MICRO_ESSAIS} essais : message affiché {MICRO_MESSAGE_DUREE} secondes ; "
          "la fenêtre de discussion reste utilisable.")
    etat("erreur", "Pas de micro")
    sous_titre(MICRO_MESSAGE)
    debut = time.time()
    message = True
    # Une entrée invalide ne se répare pas en tuant le processus. Garder la discussion
    # et les alertes disponibles. Un changement de périphérique écourte _patienter.
    attente_longue = False
    while True:
        _patienter(30 if attente_longue else 6)
        bloc = micro.rouvrir(True, 2)
        if bloc is not None:
            print("(Micro retrouvé.)")
            sous_titre("")
            etat("veille")
            return bloc
        duree = time.time() - debut
        if message and duree >= MICRO_MESSAGE_DUREE:
            sous_titre("")
            message = False
        if duree >= MICRO_ABANDON and getattr(micro, "peripherique_indisponible", False):
            if not attente_longue:
                print("(Micro indisponible : poursuite au clavier, surveillance du branchement.)")
                etat("erreur", "Micro indisponible")
            attente_longue = True
            continue
        if attente_longue:
            # L'entrée redevient valide : donner une nouvelle chance au flux de démarrer.
            debut, attente_longue = time.time(), False
            continue
        if duree >= MICRO_ABANDON and time.time() - derniere_activite >= 60:
            sous_titre("")
            return None             # Jarvis s'arrête, le gardien le relance : PortAudio repart de zéro


def attendre_micro(entre_temps=None):
    """Sans micro, Jarvis attend qu'on en branche un, au lieu de s'arrêter et d'être relancé toutes les minutes.
    Après 3 essais sans micro, « Aucun micro détecté » s'affiche environ 2 minutes au-dessus du réacteur."""
    echecs = 0
    message_a = None
    while True:
        try:
            nom = sd.query_devices(kind="input")["name"]
            if os.environ.get("JARVIS_TEST_SANS_MICRO"):      # essais : fait comme s'il n'y avait pas de micro
                raise RuntimeError("micro simulé absent")
            if echecs:
                print("Micro trouvé :", nom)
                sous_titre("")
            return
        except Exception:
            pass
        echecs += 1
        if echecs == MICRO_ESSAIS:
            print("Aucun micro trouvé : branche un micro, Jarvis démarrera tout seul (vérification toutes les 5 secondes).")
            rapport("ecoute", "sans_micro")
            etat("erreur", "Pas de micro")
            sous_titre(MICRO_MESSAGE)
            message_a = time.time()
        elif message_a and time.time() - message_a >= MICRO_MESSAGE_DUREE:
            sous_titre("")                      # le message a duré 2 minutes ; Jarvis continue d'attendre en silence
            message_a = None
        if entre_temps is None:
            time.sleep(5)
        else:                   # pendant l'attente : la fenêtre de discussion, les rappels et les alertes fonctionnent
            for _ in range(17):
                if _peripheriques_changes():
                    break               # un micro vient d'être branché : on regarde tout de suite
                try:
                    entre_temps()
                except Exception as erreur:
                    print("(Sans micro, traitement ignoré :", erreur, ")")
                time.sleep(0.3)
        try:                    # PortAudio ne voit un micro branché après coup qu'après avoir été relancé
            sd._terminate()
            sd._initialize()
        except Exception:
            pass


_RALLUMER_MICRO = re.compile(r"\bjarvis\b.*\b(?:rallume[sz]?|rallumer|allume[sz]?|allumer|r[ée]active[rz]?|r[ée]activer|remets?|remettre|rends[- ]moi|r[ée]tablis|r[ée]tablir|ouvre|ouvrir|active[rz]?)\b.*\bmicro\b"
                             r"|\b(?:rallume[sz]?|rallumer|r[ée]active[rz]?|r[ée]activer)\s+(?:le|ton|mon|ce)\s+micro\b"   # 30/11/2026 (questionnaire) : sans « Jarvis » aussi, la phrase est sans équivoque
                             r"|\bjarvis\b.*\b(?:écoute|ecoute)[- ]moi\b"
                             r"|\bjarvis\b.*\b(?:recommence|reprends) (?:à|a) (?:écouter|ecouter)\b")


def _mode_jeu_actif():
    """2.04 : vrai pendant le mode jeu (jarvis_mode_jeu)."""
    try:
        import jarvis_mode_jeu
        return jarvis_mode_jeu.actif()
    except Exception:
        return False


def _report_maj_demande(demande):
    if not _ATTENDS_SEUL.fullmatch(demande):
        return False
    if jarvis_commandes.confirmation_en_attente() or jarvis_accueil.en_attente_de_reponse():
        return False
    reponse = jarvis_maj.reponse_au_preavis(demande)
    if not reponse:
        return False
    _annoncer_maj(reponse)
    return True


def _proposer_maj():
    if jarvis_maj.annonces_ecrites() or _mode_jeu_actif():
        # Sans question prononcée, un simple « oui » ne vaut pas accord.
        sous_titre(jarvis_maj.annonce(ecrit=True), reponse=True)
        return False
    jarvis_commandes.demander_confirmation("maj")
    return _annoncer_maj(jarvis_maj.annonce())


def _maj_hors_micro():
    if _mode_jeu_actif() or jarvis_commandes.confirmation_en_attente() or jarvis_accueil.en_attente_de_reponse():
        return
    echec = jarvis_maj.echec_a_dire()
    if echec:
        _annoncer_maj(echec)
    elif jarvis_maj.a_annoncer():
        # Sans micro, une commande écrite explicite remplace le oui oral.
        _annoncer_maj(jarvis_maj.annonce(ecrit=True))


def _annoncer_maj(texte, *, affiche=False):
    """Les annonces spontanées respectent la préférence sans couper les réponses demandées."""
    if not affiche:
        sous_titre(texte, reponse=True)
    if jarvis_maj.annonces_ecrites() or _mode_jeu_actif():
        return False
    return parler(texte)


def _prochaine_parole():
    """La prochaine phrase de la file point_pret à dire maintenant, ou None. En mode jeu, ce qui n'est ni un rappel
    ni une alerte est mis de côté et sera dit à la fin du mode jeu (2.04)."""
    while not point_pret.empty():
        try:
            texte, sorte = point_pret.get_nowait()
            # Le mode peut changer entre la mise en file et la lecture. Filtrer avant
            # la voix, les sous-titres et le mode jeu, sans retarder le signal.
            if sorte == "rappel_prive":
                if jarvis_extras.invite():
                    texte = "Tu as un rappel."
                sorte = "rappel"
        except queue.Empty:
            return None
        try:
            import jarvis_mode_jeu
            if jarvis_mode_jeu.garder(texte, sorte):
                continue
        except Exception as erreur:
            print("Mode jeu (file) :", erreur)
        if sorte == "maj":
            sous_titre(texte, reponse=True)
            if jarvis_maj.annonces_ecrites() or _mode_jeu_actif():
                return None
            sorte = None
        return texte, sorte
    return None


def main():
    global rec_stop, rec_coupure, micro_coupe, _sans_micro_traiter, duree_whisper
    if AudioUtilities is not None:
        try:
            comtypes.CoInitialize()
        except Exception:
            pass

    reparer_volumes()
    try:                                         # l'historique des actions n'est écrit que par le vrai Jarvis
        import jarvis_permissions
        jarvis_permissions.activer_historique()
    except Exception as erreur_permissions:
        print("Permissions :", erreur_permissions)
    # Tout ce que Jarvis dit s'écrit aussi dans la fenêtre de discussion (en mode nuit, il l'écrit sans le dire)
    jarvis_voix.afficher = lambda texte: sous_titre(texte, reponse=True)
    # Jarvis 2 : Whisper se charge PENDANT Vosk (avant : après tout le reste). 07/12/2026 : puis Parakeet (téléchargé
    # une fois en arrière-plan) ; Whisper sert jusqu'à ce que Parakeet soit prêt, et reste en secours.
    threading.Thread(target=_charger_modeles, daemon=True).start()
    print("Chargement du modèle français...")
    if ECONOMIE_SILENCE and not MODE_LEGER_ACTIF:
        jarvis_conversation._charger_vad_en_fond()
    model = Model(MODEL_PATH)
    recognizer = KaldiRecognizer(model, SAMPLE_RATE)
    recognizer.SetWords(True)          # heure de chaque mot : sert à repérer la pause avant « Jarvis »
    rec_stop = KaldiRecognizer(model, SAMPLE_RATE, json.dumps(MOTS_STOP + ["[unk]"], ensure_ascii=False))
    rec_coupure = KaldiRecognizer(model, SAMPLE_RATE)
    jarvis_locuteur.preparer(model)              # reconnaissance de la voix de chaque profil (si le modèle est là)
    # Tout le reste se charge en arrière-plan : Jarvis écoute dès que Vosk est prêt
    jarvis_systeme.demarrer()
    global _MESSAGES_SUR_DISQUE
    _MESSAGES_SUR_DISQUE = True                  # Jarvis tourne vraiment : les messages déjà dits sont gardés sur le disque
    rapport("demarrer")                          # rapports (compteur anonyme ; le reste avec l'accord de l'utilisateur)
    try:                                         # la question de l'accord (une fois), puis le questionnaire à 7 jours
        import jarvis_rapports_ui
        jarvis_rapports_ui.au_demarrage(lambda texte: point_pret.put((texte, "rappel")))
    except Exception as erreur_fenetres:
        print("Rapports (fenêtres) :", erreur_fenetres)
    try:                                         # nouvel utilisateur : la fenêtre « Premiers pas », une seule fois
        import jarvis_premiers_pas
        jarvis_premiers_pas.au_demarrage()
        import jarvis_accueil_calme
        if not jarvis_accueil_calme.premier_jour():         # 2.23 (n° 2) : le premier jour, seulement « Premiers pas »
            jarvis_premiers_pas.guide_gemini_au_demarrage()     # installation sans Claude : le guide Gemini, une fois
        jarvis_accueil_calme.invitation_du_lendemain()
    except Exception as erreur_fenetres:
        print("Premiers pas :", erreur_fenetres)
    try:                                         # 2.23 (n° 166) : le profil enfant en cours avant l'arrêt
        import jarvis_profils
        jarvis_profils.reprendre()
    except Exception as erreur_profil:
        print("Profil enfant (reprise) :", erreur_profil)
    jarvis_commandes.demarrer_rappels(lambda texte: point_pret.put((texte, "rappel_prive")))
    try:                                         # Wikipédia tarde (sans Claude) : « Je regarde sur Wikipédia. »
        import jarvis_wikipedia
        jarvis_wikipedia.patienter = lambda phrase: speak(phrase)
    except Exception as erreur_wiki:
        print("Wikipédia :", erreur_wiki)
    try:                                         # Ctrl + Alt + J : écrire à Jarvis depuis n'importe quelle fenêtre
        import jarvis_raccourci
        jarvis_raccourci.demarrer(jarvis_raccourci.ouvrir_saisie)
    except Exception as erreur_raccourci:
        print("Raccourci clavier :", erreur_raccourci)
    jarvis_commandes._priorite_audio = _ecoute_prioritaire
    jarvis_commandes.precharger_applications()
    jarvis_vigilance.surveiller(lambda texte: (point_pret.put((texte, "alerte")),
                                                     __import__("jarvis_alertes").garder("meteo", texte)))   # vigilance Météo-France
    try:
        import jarvis_disque                          # disque presque plein : prévenu rarement (voir jarvis_disque)
        jarvis_disque.surveiller(lambda texte: (point_pret.put((texte, "rappel")),
                                                __import__("jarvis_alertes").garder("disque", texte)))
    except Exception as erreur:
        print("Disque :", type(erreur).__name__, erreur)
    try:                                          # 1.85 : Obsidian s'installe tout seul (tache de fond, PC calme)
        __import__("jarvis_obsidian_auto").demarrer()
    except Exception as erreur:
        print("Obsidian (installation) :", erreur)
    try:                                          # 1.85 : veille d'un sujet (éteinte par défaut, réglage par profil)
        __import__("jarvis_veille").surveiller()
    except Exception as erreur:
        print("Veille :", erreur)
    try:                                          # 2.04 : mode jeu (Jarvis discret pendant un jeu ; automatique coupé au départ)
        import jarvis_mode_jeu
        jarvis_mode_jeu.rendre = lambda texte, sorte: point_pret.put((texte, sorte))
        jarvis_mode_jeu.prevenir = lambda texte: sous_titre(texte, reponse=True)
        jarvis_mode_jeu.surveiller()
    except Exception as erreur:
        print("Mode jeu :", erreur)
    try:                                          # 1.85 : routines programmées (éteintes par défaut, réglage par profil)
        __import__("jarvis_routines_prog").surveiller(
            lambda texte: point_pret.put((texte, "rappel")),
            lambda phrase: jarvis_commandes.commande_instantanee([phrase], lambda texte: point_pret.put((texte, "rappel"))),
            jarvis_commandes.confirmation_en_attente)
    except Exception as erreur:
        print("Routines programmées :", erreur)
    try:                                          # alertes proactives : Internet, Windows, mission interrompue (1.82)
        __import__("jarvis_alertes").surveiller()
    except Exception as erreur:
        print("Alertes :", erreur)
    jarvis_extras.appliquer_couleur()            # couleurs du réacteur choisies par l'utilisateur
    jarvis_extras.surveiller_anniversaires(lambda texte: point_pret.put((texte, "rappel")))
    jarvis_foyer.surveiller_calendrier(lambda texte: point_pret.put((texte, "rappel_prive")))   # calendrier familial
    jarvis_infos.surveiller_poubelles(lambda texte: point_pret.put((texte, "rappel")))   # bacs à sortir, la veille
    jarvis_agenda.surveiller(lambda texte: point_pret.put((texte, "rappel")),
                             jarvis_config.chemin("agenda_veille.date"))                  # agenda iCloud, la veille
    jarvis_taches.configurer(CLAUDE_EXE, MODELE_POINT_DU_JOUR, OUTILS_POINT_DU_JOUR, MODE_PERMISSIONS,
                             OPTIONS_LEGERES, DOSSIER_JARVIS,
                             lambda texte, erreur: point_pret.put((texte, erreur)))      # tâches de fond
    try:                                         # 1.85 : tâches interrompues par un arrêt : on demande, on ne relance jamais seul
        jarvis_taches.reprise_au_demarrage()
    except Exception as erreur:
        print("Tâches de fond (reprise) :", erreur)
    try:                                         # la tablette de la maison, si son accès est activé
        jarvis_tablette.configurer(sys.modules[__name__])
        jarvis_tablette.demarrer()
    except Exception as erreur_tablette:
        print("Tablette :", erreur_tablette)
    jarvis_enfant.annoncer = lambda texte: point_pret.put((texte, False))     # Jarvis parle de lui-même (YouTube Kids)
    threading.Thread(target=jarvis_motappel.detecteur, daemon=True).start()   # détecteur « Jarvis » prêt d'avance
    try:                                           # télé et Apple TV : connexion prête d'avance (ordres plus rapides)
        jarvis_commandes.jarvis_tele.prechauffer()
        jarvis_commandes.jarvis_appletv.prechauffer()
    except Exception as erreur_tele:
        print("Télé (préparation) :", erreur_tele)
    threading.Thread(target=suivre_musique, daemon=True).start()
    threading.Thread(target=_preparer_plus_tard, args=(PATIENCE + PATIENCE_SUITE + [p for _m, l in PATIENCE_PAR_SUJET for p in l] + REMERCIEMENTS + ["Je n'ai rien entendu.", "Je n'ai pas bien compris, tu peux répéter ?",
              "Je n'ai pas compris, redis Jarvis quand tu veux.", "D'accord, on repart de zéro.",
              "Je prépare ton point du jour, je te le lis dès qu'il est prêt.",
              "D'accord, j'annule le point du jour.", "Aucun point du jour n'est en préparation.",
              "Avec plaisir.", "C'est fait.", "C'est retenu.", "C'est noté.",
              "Ton point du jour est déjà en préparation, je te le lis dès qu'il est prêt.",
              "Je regarde sur Wikipédia.", "Dans le doute, je ne fais rien. Redemande-le-moi, puis réponds juste oui.",
              "Je règle mon micro sur le bruit de la pièce. Ne parle pas pendant une dizaine de secondes, "
              "je te dis quand c'est fini."],), daemon=True).start()
    threading.Thread(target=claude.demarrer, daemon=True).start()   # Claude prêt d'avance
    bilan = jarvis_maj.bilan_au_demarrage()       # après une mise à jour lancée par Jarvis : a-t-elle réussi ?
    if bilan:
        point_pret.put((bilan, "maj"))
        if bilan.startswith("Mise à jour terminée :"):
            import jarvis_accueil_calme
            if not jarvis_accueil_calme.invitation_vue():      # 2.23 (n° 59, 67) : une seule fois, jamais à chaque mise à jour
                import jarvis_discord
                threading.Thread(target=jarvis_discord.apres_succes, args=(VERSION,), daemon=True).start()
    # Relancé après un plantage, une perte du micro ou un redémarrage forcé ? Jarvis ne le dit plus à voix haute :
    # il écrit seulement « Je redémarre. » dans la fenêtre de discussion (la cause reste dans le journal)
    reprise = jarvis_sante.phrase_reprise()
    if reprise:
        print(f"(Relance : {reprise})")
        if "je suis revenu à la version" in reprise:      # retour à la version d'avant : ça, il faut le dire
            point_pret.put((reprise, "maj"))
    else:
        try:                                       # « dis-moi bonjour à chaque ouverture » (1.74)
            import jarvis_demandes
            _h = time.localtime().tm_hour
            _point = (POINT_DU_JOUR_AUTO and POINT_DU_JOUR_HEURES[0] <= _h < POINT_DU_JOUR_HEURES[1]
                      and not point_du_jour_deja_fait())
            salut = jarvis_demandes.texte_ouverture()
            if salut and not _point:               # le point du jour dit déjà bonjour
                point_pret.put((salut, None))
        except Exception as erreur_bonjour:
            print("Bonjour au démarrage :", erreur_bonjour)
    try:                                          # 2.23 : un fichier était abîmé, sa copie a été remise : dit une seule fois
        import jarvis_copies
        _abime = jarvis_copies.message()
        if _abime:
            point_pret.put((_abime, False))
    except Exception as erreur_copies:
        print("Copies des fichiers :", erreur_copies)
    jarvis_maj.verifier_en_arriere_plan()        # une version plus récente est-elle publiée sur GitHub ?
    try:
        import jarvis_annonces
        jarvis_annonces.verifier_en_arriere_plan()   # une annonce signée du créateur ? (jamais bloquant)
    except Exception as erreur_annonces:
        print("Annonces :", erreur_annonces)
    try:
        import jarvis_telegram
        jarvis_telegram.demarrer(demandes_ecrites.put)   # 2.05 : demandes envoyées depuis Telegram
    except Exception as erreur_telegram:
        print("Telegram :", erreur_telegram)
    try:
        import jarvis_chat
        jarvis_chat.suivre_en_arriere_plan()        # réponses du créateur au tchat d'assistance
    except Exception as erreur_chat:
        print("Tchat :", erreur_chat)
    threading.Thread(target=_surveiller_ecoute, daemon=True).start()   # note où l'écoute s'arrête, si elle s'arrête

    heure = time.localtime().tm_hour
    if (POINT_DU_JOUR_AUTO and POINT_DU_JOUR_HEURES[0] <= heure < POINT_DU_JOUR_HEURES[1]
            and not point_du_jour_deja_fait()):
        threading.Thread(target=preparer_point_du_jour, args=(POINT_DU_JOUR_ATTENTE,),
                         daemon=True).start()

    def _dire_forcee(texte):
        """La mise à jour forcée est annoncée à voix haute au premier essai seulement, pas à chaque nouvel essai."""
        if jarvis_maj.premier_essai_forcee():
            _annoncer_maj(texte)

    def hors_micro():
        """Sans micro : les demandes écrites, les rappels, les alertes et les mises à jour forcées sont traités."""
        _battre_ecoute()
        preavis = None
        if jarvis_maj.disponible and jarvis_maj.forcee:
            jarvis_maj.suivre_attente(derniere_activite, demandes_ecrites, point_pret, _mode_jeu_actif)
        if (jarvis_maj.forcee_en_attente() and time.time() - derniere_activite >= jarvis_maj.calme_requis()
                and demandes_ecrites.empty() and point_pret.empty() and not _mode_jeu_actif()):
            preavis = jarvis_maj.preavis_a_dire()          # P2 : une minute avant, avec « dis attends »
            if preavis:
                etat("reponse")
                sous_titre(preavis, reponse=True)
                _annoncer_maj(preavis, affiche=True)
        if (not preavis and jarvis_maj.forcee_en_attente()
                and time.time() - derniere_activite >= jarvis_maj.calme_requis()
                and demandes_ecrites.empty() and point_pret.empty() and not _mode_jeu_actif()
                        and jarvis_maj.forcee_a_installer()):
            etat("reponse")
            sous_titre("Mise à jour importante : je m'installe.", reponse=True)
            _dire_forcee("Une mise à jour importante de Jarvis vient d'arriver : je l'installe maintenant. "
                   "Je m'arrête quelques minutes, puis je redémarre tout seul." + jarvis_maj.avertissement_windows())
            print("Mise à jour forcée :", jarvis_maj.installer())
            etat("erreur", "Mise à jour en cours")
        if not preavis and not jarvis_maj.lancee and demandes_ecrites.empty() and point_pret.empty():
            _maj_hors_micro()
        suivant = _prochaine_parole() if not point_pret.empty() else None
        if suivant:
            texte, erreur = suivant
            if erreur == "rappel":
                etat("rappel")
                sous_titre(re.sub(r"^Rappel : |\.$", "", texte))
            else:
                etat("erreur" if erreur is True else "reponse")
            baisser_son()
            try:
                urgent = erreur in ("rappel", "alerte")
                bip(toujours=urgent)
                parler(texte, toujours=urgent)
            finally:
                remonter_son()
            etat("erreur")
        if not demandes_ecrites.empty():
            traiter_ecrit(demandes_ecrites.get(), recognizer)
            etat("erreur", "Pas de micro")  # le réacteur reste en erreur tant qu'il n'y a pas de micro

    _sans_micro_traiter = hors_micro
    attendre_micro(hors_micro)
    etat("veille")
    if reprise:
        sous_titre("Je redémarre.", reponse=True)
    avec_claude = os.path.exists(CLAUDE_EXE)       # Jarvis installé sans Claude : commandes immédiates seulement
    print(f"\nJARVIS version {VERSION} EST EN ÉCOUTE PERMANENTE "
          f"({'Claude installé, liaison à vérifier' if avec_claude else 'sans Claude : commandes immédiates, et un autre assistant si tu en as branché un'}).")
    print("Dis : « Jarvis », puis ta demande.\n")
    _noter_demarrage()

    tampon = bytearray()             # audio de la phrase en cours
    MAX_TAMPON = SAMPLE_RATE * 2 * 30  # 30 secondes au plus
    derniere_verif = 0.0
    fin_pause = 0.0
    en_pause = False
    cretes = collections.deque(maxlen=300)    # niveau du micro sur les 30 dernières secondes
    avance = collections.deque(maxlen=10)     # la seconde de son qui précède le réveil de l'écoute
    prochain_controle_faible = 0.0
    seuil_son = SEUIL_SON_MIN
    dernier_son = time.time()
    au_repos = False
    reveil_son_bloque = 0.0

    try:
        with _MicroRobuste():
            debut_ecoute = time.time()
            premier_son_recu = False
            avis_ecoute = time.monotonic() + 15
            while True:
                if micro_coupe and micro_total:   # 2.20 : coupure entière : micro de Windows fermé, aucun son lu
                    data = _battement_micro_ferme()
                else:
                    if _ferme_par_coupure[0]:
                        _rouvrir_apres_coupure(recognizer)
                        debut_ecoute, premier_son_recu = time.time(), False
                    data, premier_son_recu = _prochain_bloc(audio_queue, debut_ecoute, premier_son_recu)
                _battre_ecoute()
                _synchroniser_mode_leger(audio_queue)
                if data is None:               # le micro n'a encore rien envoyé : on attend encore, sans relancer Jarvis
                    continue
                rapport("ecoute_bloc", BLOC_AUDIO / SAMPLE_RATE, niveau_micro, micro_coupe)     # le micro capte-t-il ?
                claude.entretenir()

                # Mise à jour forcée publiée sur GitHub : installée sans question, dès le démarrage de Jarvis,
                # sinon après vingt secondes de veille
                # (personne ne parle à Jarvis, aucune demande en cours)
                if jarvis_maj.disponible and jarvis_maj.forcee:
                    jarvis_maj.suivre_attente(derniere_activite, demandes_ecrites, point_pret, _mode_jeu_actif)
                if (jarvis_maj.forcee_en_attente() and time.time() - derniere_activite >= jarvis_maj.calme_requis()
                        and demandes_ecrites.empty() and point_pret.empty() and not _mode_jeu_actif()):
                    preavis = jarvis_maj.preavis_a_dire()  # P2 : une minute avant, avec « dis attends »
                    if preavis:
                        etat("reponse")
                        sous_titre(preavis, reponse=True)
                        _annoncer_maj(preavis, affiche=True)
                        tampon.clear()
                        etat("veille")
                        continue
                if (jarvis_maj.forcee_en_attente() and time.time() - derniere_activite >= jarvis_maj.calme_requis()
                        and demandes_ecrites.empty() and point_pret.empty() and not _mode_jeu_actif()
                        and jarvis_maj.forcee_a_installer()):
                    etat("reponse")
                    sous_titre("Mise à jour importante : je m'installe.", reponse=True)
                    _dire_forcee("Une mise à jour importante de Jarvis vient d'arriver : je l'installe maintenant. "
                           "Je m'arrête quelques minutes, puis je redémarre tout seul." + jarvis_maj.avertissement_windows())
                    print("Mise à jour forcée :", jarvis_maj.installer())
                    tampon.clear()
                    etat("veille")
                    continue

                # Windows a refusé de lancer l'installateur de la mise à jour : on le dit, au lieu de se taire
                phrase_echec = None if _mode_jeu_actif() else jarvis_maj.echec_a_dire()
                if phrase_echec:
                    etat("reponse")
                    sous_titre(phrase_echec, reponse=True)
                    _annoncer_maj(phrase_echec, affiche=True)
                    etat("veille")
                    continue

                # Point du jour préparé en arrière-plan : on le lit maintenant
                suivant = _prochaine_parole() if not point_pret.empty() else None
                if suivant:
                    texte, erreur = suivant
                    if erreur == "rappel":         # un minuteur ou un rappel : alerte visuelle sur le réacteur
                        etat("rappel")
                        sous_titre(re.sub(r"^Rappel : |\.$", "", texte))
                    else:
                        etat("erreur" if erreur is True else "reponse")
                    baisser_son()
                    try:
                        urgent = erreur in ("rappel", "alerte")    # un rappel ou une alerte météo sonne même en mode nuit
                        bip(toujours=urgent)
                        if parler(texte, toujours=urgent):
                            _reprendre_apres_nom(recognizer)
                    finally:
                        remonter_son()
                    preparer_ecoute(recognizer)
                    tampon.clear()
                    etat("veille")
                    continue

                # Une demande écrite au clavier, dans la fenêtre de discussion
                if not demandes_ecrites.empty():
                    traiter_ecrit(demandes_ecrites.get(), recognizer)
                    tampon.clear()
                    continue

                # Une seule indication, uniquement si aucune demande ou réponse n'a eu lieu.
                if avis_ecoute is not None and time.monotonic() >= avis_ecoute:
                    avis_ecoute = None
                    if not micro_coupe and derniere_activite <= debut_ecoute and not tampon and not _mode_jeu_actif():
                        indication = jarvis_parakeet.avis_preparation()
                        if indication:
                            sous_titre(indication, reponse=True)

                # Micro coupé (« coupe le micro », ou le menu du réacteur) : rien n'est écouté ; les demandes écrites,
                # les rappels et les alertes passent toujours
                if micro_coupe:
                    avance.clear()
                    # Le micro n'est coupé que pour Jarvis : il ne répond plus à rien, sauf à la phrase qui le
                    # rallume (« Jarvis, rallume ton micro »), reconnue sur ce PC et oubliée aussitôt
                    tampon.clear()
                    if _pause_micro and _reprise_micro(recognizer):
                        continue
                    if micro_total:                 # 2.20 : coupure entière : rien n'est reconnu, même pas « rallume »
                        continue
                    if recognizer.AcceptWaveform(data):
                        dite = json.loads(recognizer.Result()).get("text", "").lower()
                        if not _RALLUMER_MICRO.search(dite) and _ESSAI_RALLUMER.search(dite):
                            # 01/12/2026 : un « rallume le micro » raté ; au 2e, l'explication s'affiche en haut
                            if _essai_rallumer_rate():
                                sous_titre(_AIDE_MICRO, False, True)
                        if _RALLUMER_MICRO.search(dite):
                            _essais_rallumer.clear()
                            regler_micro(False)
                            print("(Micro rallumé à la voix.)")
                            etat("reponse")
                            parler("C'est fait, je t'écoute de nouveau.")
                            preparer_ecoute(recognizer)
                            etat("veille")
                    continue

                # 2.22 : le micro vient d'être rallumé pendant l'attente d'une coupure entière : le bloc rendu est vide. Avant,
                # l'écoute s'arrêtait dessus et Jarvis redémarrait (3 PC, 2.20 et 2.21). Au tour suivant, le micro est rouvert.
                if not data:
                    continue

                # Pause pendant que Claude lit un message à voix haute
                maintenant = time.time()
                if maintenant - derniere_verif > 0.3:
                    derniere_verif = maintenant
                    if lecture_en_cours():
                        fin_pause = maintenant + MAINTIEN_PAUSE
                if maintenant < fin_pause:
                    avance.clear()
                    if not en_pause:
                        en_pause = True
                        print("(Lecture à voix haute détectée : pause de l'écoute.)")
                        etat("pause")
                    recognizer.Reset()
                    tampon.clear()
                    continue
                if en_pause:
                    en_pause = False
                    print("(Fin de la lecture : reprise de l'écoute.)")
                    etat("veille")

                # 1.85 : un nom d'appel écrit dans les Réglages -> l'apprentissage à la voix commence
                demande_nom = jarvis_nom_appel.demande_reglages()
                if demande_nom:
                    speak(demande_nom)
                    recognizer.Reset()
                    tampon.clear()
                    continue
                annonce_audio = _annonce_audio()           # 1.85 : micro ou haut-parleur choisi débranché / rebranché
                if annonce_audio:
                    speak(annonce_audio)
                    recognizer.Reset()
                    tampon.clear()
                    continue

                # Dans le silence, la reconnaissance vocale se repose
                if ECONOMIE_SILENCE:
                    crete = float(np.abs(np.frombuffer(data, dtype=np.int16), dtype=np.int32).max()) / 32768.0
                    cretes.append(crete)
                    if len(cretes) % 10 == 0:      # le seuil suit le bruit de fond de la pièce
                        seuil_son = min(SEUIL_SON_MAX, max(SEUIL_SON_MIN, 2 * float(np.percentile(cretes, 20))))
                    if crete >= seuil_son:
                        dernier_son = maintenant
                    if maintenant - dernier_son > REPOS_APRES:
                        if not au_repos:
                            au_repos = True
                            recognizer.Reset()
                            tampon.clear()
                        avance.append(data)
                        # Le pré-tampon ne réactive que la reconnaissance ordinaire.
                        # Ni commande ni réveil direct sans le mot d'appel habituel.
                        if (maintenant < prochain_controle_faible or len(avance) < 5
                                or crete < 0.001 or (MODE_LEGER_ACTIF and _memoire_sous_pression(time.monotonic()))):
                            continue
                        prochain_controle_faible = maintenant + 0.4
                        if jarvis_conversation._vad is None:
                            jarvis_conversation._charger_vad_en_fond()
                            continue
                        extrait = np.frombuffer(b"".join(avance), dtype=np.int16).astype(np.float32) / 32768.
                        _, confirme = jarvis_conversation.parole_faible(extrait, detection_seule=True)
                        if not confirme:
                            continue
                        # Vosk reçoit le son d'origine sans saut de volume ni doublon.
                        # La correction intervient une seule fois, sur la phrase complète.
                        avance.pop()
                        dernier_son = maintenant
                    if au_repos:
                        au_repos = False
                        data = b"".join(avance) + data
                        avance.clear()

                tampon.extend(data)
                if len(tampon) > MAX_TAMPON:
                    del tampon[:len(tampon) - MAX_TAMPON]
                if not recognizer.AcceptWaveform(data):
                    # Une vidéo ou de la musique joue : pas de silence à attendre, on guette « Jarvis »
                    # dans ce qui est entendu au fil de l'eau
                    if (REVEIL_PENDANT_SON and maintenant > reveil_son_bloque and son_pc_rapide()
                            and re.search(r"\bjarvis(\s+\S+)?$",
                                          json.loads(recognizer.PartialResult()).get("partial", ""))):
                        print("(« Jarvis » entendu pendant que le PC joue du son.)")
                        rapport("ecoute", "jarvis")
                        etat("ecoute")
                        baisser_son(insister=True)
                        try:
                            recognizer.Reset()
                            tampon.clear()
                            time.sleep(0.25)           # le temps que le son baisse vraiment
                            vider_audio()
                            bip(attendre=False)
                            demande = ecouter_demande(recognizer, DELAI_ECOUTE_DEMANDE, bip_au_debut=True)
                            if demande:
                                conversation(demande, recognizer)
                            else:                      # rien de clair : sans doute la vidéo, on ne dit rien
                                print("(Rien d'entendu ensuite : retour en veille sans rien dire.)")
                                rapport("faux_reveil", "réveil pendant un son du PC, rien ensuite")
                                reveil_son_bloque = time.time() + PAUSE_APRES_FAUX_REVEIL
                                preparer_ecoute(recognizer)
                                etat("veille")
                        finally:
                            remonter_son()
                        tampon.clear()
                    continue

                resultat = json.loads(recognizer.Result())
                phrase = resultat.get("text", "").lower()
                audio_phrase = bytes(tampon)
                tampon.clear()
                if not phrase:
                    continue
                print("Entendu :", phrase)
                rapport("ecoute", "phrase")                    # un compteur, jamais les mots
                if jarvis_nom_appel.apprentissage_en_cours():  # 1.85 : Jarvis apprend l'autre nom d'appel (dit 10 fois), puis test
                    dit_nom = jarvis_nom_appel.entendu(phrase)
                    if dit_nom:
                        speak(dit_nom)
                    preparer_ecoute(recognizer)
                    continue
                phrase, resultat = jarvis_nom_appel.adapter(phrase, resultat)   # l'autre nom d'appel devient « jarvis »

                sans_appel = False
                duree_whisper = 0.0            # 2.24 (B12) : chaque phrase repart de zéro
                _extrait_nouvelle_conversation()
                demande = chercher_reveil(resultat, audio_phrase)
                if demande is None and not _mode_jeu_actif() and jarvis_conversation.sans_nom(phrase, son_pc_rapide, _bavardage):
                    print("(Mode conversation : demande entendue sans « Jarvis ».)")
                    sans_appel = True
                    demande = phrase
                if demande is None:
                    continue
                rapport("ecoute", "jarvis")
                etat("ecoute")
                try:                           # 2.24 (B15) : un son du PC en route : ce qui attend est jeté, comme avant
                    garder_attente = not demande and not son_pc_rapide() and _parole_en_attente()
                except Exception:
                    garder_attente = False
                baisser_son()
                if demande:
                    derniers_textes[:] = [demande]
                    # Retranscription précise de toute la phrase, sans le mot « Jarvis »
                    if not reveil_par_whisper and (not sans_whisper(demande)
                            or (sans_appel and _reverifier_sans_appel(demande))):
                        _extrait_explicite(not sans_appel)     # 2.20 : jamais sans le nom « Jarvis »
                        brut = transcrire(audio_phrase, phrase)
                        if (sans_appel and _suite_incoherente([brut, phrase])
                                and not jarvis_commandes.confirmation_en_attente()
                                and not jarvis_accueil.en_attente_de_reponse()):
                            rapport("faux_reveil", "conversation incohérente")
                            remonter_son()
                            tampon.clear()
                            etat("veille")
                            continue
                        precise = retirer_nom(brut) if brut else None
                        demande = combiner(precise, demande) if precise else demande
                    elif not reveil_par_whisper:
                        _extrait_explicite(not sans_appel)     # 2.22 : commande simple, dite d'une traite après « Jarvis »
                        _extrait_simple(audio_phrase, "")
                else:
                    # Le bip est joué sans attendre et l'écoute démarre tout de suite : si tu
                    # enchaînes juste après « Jarvis », le début de ta demande n'est plus perdu.
                    # 2.24 (B15) : ni ce que tu as dit pendant que Whisper vérifiait ton « Jarvis » (une à trois secondes).
                    recognizer.Reset()
                    if not garder_attente:
                        vider_audio()
                    bip(attendre=False)
                    demande = ecouter_demande(recognizer, DELAI_ECOUTE_DEMANDE, bip_au_debut=True)

                try:
                    if demande:
                        conversation(demande, recognizer)
                    else:
                        speak("Je n'ai rien entendu.")
                        preparer_ecoute(recognizer)
                        etat("veille")
                finally:
                    remonter_son()
                tampon.clear()

    except KeyboardInterrupt:
        print("\nArrêt de Jarvis.")

    except Exception as error:
        rapport("arret_principal", error, _phase_audio[0])
        etat("erreur")
        # Laisser le lanceur distinguer la panne d'une sortie volontaire.
        if __name__ != "__main__":
            raise
        print("\nErreur :", error)


if __name__ == "__main__":
    main()
