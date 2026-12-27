# -*- coding: utf-8 -*-
"""
JARVIS - rapports pour améliorer Jarvis.

Ce que Jarvis envoie, et quand (le détail est dans docs/confidentialite.md) :
  - Compteur anonyme (tout le monde, désactivable dans les réglages) : un numéro propre à ce PC (l'empreinte,
    à sens unique, de l'identifiant que Windows garde pour la machine ; jamais l'identifiant lui-même),
    la version de Jarvis et celle de Windows, au démarrage puis toutes les heures. Il sert à compter les
    installations et les utilisateurs actifs. Depuis la 2.08 : l'état de l'écoute Parakeet en quelques mots
    (« prête », « téléchargement 320/640 Mo », « échec : site injoignable »). Rien d'autre.
  - Rapport technique (activé par défaut, l'utilisateur peut le couper ou choisir « Complet ») : toutes les heures s'il y a du nouveau, les phrases mal comprises,
    les erreurs, les fonctions utilisées, les temps de réponse, les faux réveils, les demandes refaites ou
    annulées, les demandes confiées à Claude, la qualité du micro, les réglages jamais faits, les assistants de
    secours branchés (nom du service seulement), les appareils
    associés (sans leur nom), le matériel du PC, les ateliers des enfants abandonnés (nom et étape seulement)
    et des mesures de la reconnaissance des voix (des nombres seulement : jamais la voix ni l'empreinte).
  - Rapport complet (seulement si l'utilisateur l'a choisi) : le rapport technique + les conversations.
  - « Signaler un problème », « Proposer une amélioration », le questionnaire : quand l'utilisateur les envoie.
Les textes sont nettoyés avant l'envoi : prénoms des profils, ville, adresses mail, numéros de téléphone,
codes et chemins de dossiers sont remplacés. Le mode invité n'enregistre rien.
L'envoi se fait en arrière-plan ; s'il échoue, Jarvis réessaie trois fois, puis abandonne ce rapport.
« Effacer mes données » (réglages) supprime ce qui a été envoyé depuis ce PC et le journal local.
"""

import collections
import difflib
import hashlib
import json
import os
import platform
import re
import secrets
import statistics
import sys
import threading
import time
import traceback
import urllib.request

import jarvis_compte
import jarvis_config
import jarvis_prive

DEPOT = "https://script.google.com/macros/s/AKfycbw3XAghBX-SX7H1ZmP1sLRFM3jvyRkDarC8Wmy-KPx6REKbOzIZ42lkGbHQq_AFvO3X/exec"
FICHIER = jarvis_config.chemin("rapports.json")              # réglages des rapports (reste sur ce PC)
JOURNAL = jarvis_config.chemin("rapports_journal.jsonl")     # ce qui attend le prochain rapport (reste sur ce PC)
if os.environ.get("JARVIS_JOURNAL_ESSAI"):                   # essais automatiques : jamais dans le vrai journal
    JOURNAL = os.environ["JARVIS_JOURNAL_ESSAI"]             # (sinon de fausses demandes partaient dans le vrai rapport)
if os.environ.get("JARVIS_JOURNAL_ESSAI") or os.environ.get("JARVIS_DONNEES_ESSAI"):
    DEPOT = "http://0.0.0.0:1/essai"                         # ... et rien ne part vers le vrai dépôt pendant un essai
CONTACT = "https://github.com/TonyNio-IA/Jarvis-assistant-IA-de-TonyNio/issues"
INTERVALLE_SIGNAL = 3600            # compteur anonyme : toutes les heures
INTERVALLE_RAPPORT = 900            # rapport technique : tous les quarts d'heure, s'il y a du nouveau (1.75 ; avant : 1 heure)
ESSAIS = 3                          # un envoi qui échoue est retenté 3 fois, puis abandonné
JOURS_QUESTIONNAIRE = 7
PAR_IA = ("claude", "gemini", "secours", "locale")     # 1.80 : qui a répondu quand ce n'est pas Jarvis seul (1.86 : « locale » = Ollama)
DEMANDES_QUESTIONNAIRE = 30  # échanges terminés, cumulés entre sessions
JOURS_RAPPEL = 14                   # un seul rappel, deux semaines après un « non merci »
MAX_EVENEMENTS = 3000
DELAI_NOUVEL_ESSAI = 900            # un envoi qui a échoué (pas de réseau...) est retenté un quart d'heure plus tard
DELAI_APRES_REFUS = 24 * 3600       # le dépôt a répondu « non » : pas avant le lendemain
# Combien d'événements récents on garde par sorte : une sorte très bavarde (faux réveils, réponses) ne chasse plus les autres
PLAFONDS = {"reponse": 1200, "conversation": 600, "demande_claude": 200, "faux_reveil": 200, "incompris": 200,
            "erreur": 300, "refaite": 100, "annulation": 100, "atelier": 100, "appareil_non_gere": 100, "voix": 400}
PLAFOND_DEFAUT = 200

NIVEAUX = {"aucun": "Rien", "technique": "Technique", "complet": "Complet"}      # (noms courts : liste des réglages)

_verrou = threading.RLock()
# 16/12/2026 (audit 2.13) : un seul envoi de rapport à la fois. Avant, l'envoi automatique et un envoi demandé pouvaient
# partir ensemble : les mêmes événements partaient deux fois, puis le second retrait du journal effaçait des événements
# notés pendant la transmission (perdus sans être envoyés).
_verrou_envoi = threading.Lock()
JOURNAL_MAX = 2_000_000          # au-delà (panne réseau prolongée), on ne garde que les plus récents...
JOURNAL_GARDE = 1_000_000        # ... environ 1 Mo, coupé au début d'une ligne
_donnees = None
_derniere_demande = {"t": 0.0, "texte": "", "action": False}
_niveaux_micro = collections.deque(maxlen=600)
_demarre = False


# ---------- Réglages des rapports ----------

SEL_NUMERO = "jarvis-compteur-v1"


def _numero_du_pc():
    """Numéro anonyme propre à ce PC : l'empreinte (SHA-256, à sens unique, coupée à 32 caractères) de l'identifiant
    que Windows garde pour la machine (MachineGuid), mélangée à un mot fixe. Il reste le même quand on réinstalle
    Jarvis et ne permet pas de retrouver l'identifiant. None si Windows ne le donne pas (alors : numéro au hasard)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                            winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0)) as cle:
            guid = str(winreg.QueryValueEx(cle, "MachineGuid")[0]).strip().lower()
    except Exception:
        return None
    if len(guid) < 8:
        return None
    return hashlib.sha256((SEL_NUMERO + ":" + guid).encode("utf-8")).hexdigest()[:32]


def _numero_envoi():
    """2.24 : le numéro des envois. Le compte Windows d'origine garde celui du PC ; un autre compte a le sien (jarvis_compte)."""
    return jarvis_compte.identifiant() if jarvis_compte.dossier_a_part() else _numero_du_pc()


def _lire():
    global _donnees
    if _donnees is not None and _donnees.get("illisible") and not 0 <= time.time() - _donnees["illisible"] < 60:
        _donnees = None
    if _donnees is None:
        incertain = False
        try:
            with open(FICHIER, encoding="utf-8") as f:
                _donnees = json.load(f)
        except FileNotFoundError:
            _donnees = {}                                       # première installation
        except (OSError, ValueError):
            _donnees, incertain = {}, True
        if not isinstance(_donnees, dict):
            _donnees, incertain = {}, True
        if not incertain and _donnees.get("niveau") not in NIVEAUX:
            incertain = _donnees.get("niveau") is not None or any(k in _donnees for k in ("choisi_le", "refuse_le"))     # « niveau » vide : jamais interrogé
        if incertain:
            # 2.23 (n° 152) : le choix de la personne est illisible : on ne le devine pas. Rien ne part (ni rapport, ni
            # compteur), et le fichier n'est pas réécrit : un ancien refus n'est jamais remplacé. Relu une minute plus tard.
            _donnees = {"niveau": "aucun", "compteur": False, "testeur": False, "id": _numero_envoi() or "", "illisible": time.time()}
            print("(Rapports : réglages illisibles, rien n'est envoyé.)")
            return _donnees
        change = False
        numero_pc = _numero_envoi()
        id_actuel = str(_donnees.get("id", ""))
        if numero_pc and id_actuel != numero_pc:             # numéro lié au PC : le même après une réinstallation
            if re.fullmatch(r"[0-9a-f]{32}", id_actuel):
                _donnees["ancien_id"] = id_actuel            # reste sur ce PC, n'est jamais envoyé
            _donnees["id"] = numero_pc
            change = True
        elif not re.fullmatch(r"[0-9a-f]{32}", id_actuel):
            _donnees["id"] = secrets.token_hex(16)           # Windows ne donne rien : numéro tiré au hasard
            change = True
        if _donnees.get("niveau") not in NIVEAUX:               # jamais choisi : « Technique » par défaut
            _donnees["niveau"] = "technique"
            _donnees["par_defaut"] = True                       # la fenêtre d'accord reste à montrer une fois
            change = True
        if not _donnees.get("bascule_165"):
            # 1.69 : un refus n'est plus jamais réactivé. La 1.65 faisait passer une fois « Rien » à « Technique » ;
            # un PC qui arrive d'une version plus ancienne garde maintenant « Rien ». Seul le repère est posé.
            _donnees["bascule_165"] = True
            change = True
        if not _donnees.get("bascule_175"):
            # 1.75 : « Rien » qui n'a jamais été choisi par la personne (ancien réglage d'office, aucun refus enregistré)
            # passe à « Technique », sans fenêtre (décision du créateur, 29/11/2026). Un refus choisi (choisi_le, refuse_le)
            # reste « Rien » : on ne réactive jamais un refus. « Complet » n'est pas touché.
            _donnees["bascule_175"] = True
            if (_donnees.get("niveau") == "aucun" and not _donnees.get("choisi_le") and not _donnees.get("refuse_le")):
                _donnees["niveau"] = "technique"          # sans fenêtre : la personne décoche dans les réglages si elle veut
            change = True
        if not _donnees.get("bascule_176"):
            # 1.76 (décision du créateur, 29/11/2026) : « Technique » que la personne n'a jamais choisi elle-même passe à
            # « Complet » par défaut. Un choix fait à la main (choisi_le), un refus, et les PC qui doivent encore voir la
            # fenêtre d'accord (par_defaut) ne sont jamais touchés. La fenêtre s'ouvre 24 h après (voir a_demander) ;
            # tant qu'elle n'a pas été montrée, niveau() reste « Technique » (voir _complet_pas_encore_vu).
            _donnees["bascule_176"] = True
            if _donnees.get("niveau") == "technique" and not _donnees.get("par_defaut"):
                # « Technique » (choisi à la main ou non) et « jamais choisi » : « Complet » tout de suite (décision du
                # créateur). Les PC encore « par_defaut » voient d'abord la fenêtre d'accord, comme un nouveau PC.
                _donnees["niveau"] = "complet"
                _donnees["complet_defaut_le"] = time.time()
            elif _donnees.get("niveau") == "aucun" and (_donnees.get("choisi_le") or _donnees.get("refuse_le")):
                _donnees["rappel_176_le"] = time.time()      # « Rien » choisi : jamais changé, la fenêtre est seulement rouverte une fois
            change = True
        if _donnees.get("niveau") == "technique" and not _donnees.get("accord_reponses"):
            _donnees["accord_reponses"] = True      # 1.75 : le niveau Technique comprend les réponses (dit dans les réglages)
            change = True
        _donnees.setdefault("compteur", True)
        _donnees.setdefault("testeur", False)
        if "premier_lancement" not in _donnees:
            _donnees["premier_lancement"] = time.time()
            change = True
        if change:
            _ecrire()
    return _donnees


def _ecrire():
    if _donnees.get("illisible"):                               # 2.23 (n° 152) : seul un nouveau choix de la personne remplace le fichier
        return
    try:
        provisoire = FICHIER + ".tmp"
        with open(provisoire, "w", encoding="utf-8") as f:
            json.dump(_donnees, f, ensure_ascii=False, indent=1)
        os.replace(provisoire, FICHIER)
    except OSError as erreur:
        print("Rapports : réglages non enregistrés :", erreur)


def valeur(cle, defaut=None):
    with _verrou:
        return _lire().get(cle, defaut)


def regler(cle, val):
    with _verrou:
        _lire()[cle] = val
        _ecrire()


def _complet_pas_encore_vu():
    """Vrai si « Complet » n'est là que par défaut (1.76) et que la personne n'a pas encore vu la fenêtre des rapports :
    on ne fait pas partir ses conversations avant qu'elle ait pu dire non."""
    defaut = valeur("complet_defaut_le")
    if not defaut or valeur("complet_vu"):
        return False
    return not ((valeur("choisi_le") or 0) > defaut)


def niveau():
    return valeur("niveau") or "aucun"        # 1.76 : « Complet » est effectif dès le premier lancement (plus d'attente)


def sans_reponse():
    """2.23 (n° 171) : vrai tant que la personne n'a pas répondu à la fenêtre d'accord d'une première installation."""
    return bool(valeur("par_defaut")) and not valeur("choisi_le")


def gere_audio224(version):
    """Le texte et le choix 20 secondes sont réservés aux clients qui les connaissent."""
    v = str(version or "")
    return bool(re.fullmatch(r"[0-9]{1,4}(?:\.[0-9]{1,4}){1,3}", v)
                and tuple(map(int, v.split(".")[:2])) >= (2, 24))


def accord_long():
    """Un choix explicite sur ce PC. Ni l'affichage, ni un ancien choix ne l'activent."""
    with _verrou:
        a = valeur("accord_audio224")
        return (isinstance(a, dict) and a.get("version") == "2.24"
                and bool(a.get("pc")) and a["pc"] == valeur("id")
                and type(a.get("date")) in (float, int) and 0 < a["date"] < 10**12
                and a["date"] == valeur("choisi_le")
                and niveau() == "complet" and valeur("conditions_audio224") == "2.24"
                and gere_audio224(valeur("choisi_version")) and gere_audio224(_version_en_cours()))


def choisir_niveau(n, *, accord_audio224=False):
    """« aucun », « technique » ou « complet », choisi par l'utilisateur (fenêtre d'accord ou réglages)."""
    if n not in NIVEAUX:
        return
    with _verrou:
        d = _lire()
        if d.pop("illisible", None):
            d["compteur"] = n != "aucun"
            d.setdefault("premier_lancement", time.time())
            for repere in ("bascule_175", "bascule_176"):
                d[repere] = True
        d["niveau"] = n
        d["choisi_le"] = time.time()
        d["choisi_version"] = _version_jarvis()     # 2.20 : sous quelles conditions le niveau a été choisi
        # Seuls les contrôles qui expliquent les 20 s peuvent recueillir le nouveau choix.
        # Un autre niveau ou un choix d'une ancienne interface annule cet accord.
        d.pop("accord_audio224", None)
        if (n == "complet" and accord_audio224 is True and d.get("id")
                and gere_audio224(d["choisi_version"]) and gere_audio224(_version_en_cours())):
            d["conditions_vues"] = "2.22"          # règles de base, y compris les suites
            d["conditions_audio224"] = "2.24"
            d["accord_audio224"] = {"pc": d["id"], "date": d["choisi_le"], "version": "2.24"}
        d.pop("par_defaut", None)
        d["bascule_165"] = True             # un choix fait par l'utilisateur n'est jamais rebasculé
        if n in ("technique", "complet"):
            d["accord_reponses"] = True     # 1.75 : a vu que les réponses aux demandes confiées à Claude ou en erreur partent
        if n == "aucun":
            d.pop("liens219", None)
            d.setdefault("refuse_le", time.time())
        _ecrire()
    print("(Rapports : niveau choisi :", n + ".)")
    if n != "complet":                        # 2.20 : plus de rapport complet, plus aucun extrait audio gardé
        try:
            __import__("jarvis_extraits").effacer()
        except Exception as erreur:
            print("(Rapports, audio :", type(erreur).__name__, ")")
    if n != "complet":
        tele = sys.modules.get("jarvis_tele")
        if tele and hasattr(tele, "revoquer_diagnostic"):
            tele.revoquer_diagnostic()
    if n == "aucun":
        _vider_journal()                 # plus rien n'attend d'être envoyé
    threading.Thread(target=_signal, daemon=True).start()


def a_demander():
    """Vrai s'il faut montrer la fenêtre d'accord : jamais répondu, ou un seul rappel après un « non merci »."""
    d = _lire()
    if d.get("illisible"):
        return False
    defaut = d.get("complet_defaut_le")                      # 1.76 : « Complet » par défaut, fenêtre 24 h après la mise à jour
    if defaut and not ((d.get("choisi_le") or 0) > defaut):
        return time.time() - defaut > 86400
    rappel = d.get("rappel_176_le")                          # 1.76 : « Rien » choisi : la fenêtre rouverte une seule fois, 24 h après
    if rappel and not d.get("rappel_176_fait") and d.get("niveau") == "aucun":
        return True                                          # 1.76 : tout de suite (quelques secondes après le redémarrage)
    if d.get("niveau") is None or d.get("par_defaut"):       # réglé d'office : à confirmer une fois
        return True
    # 1.75 : plus de fenêtre pour les réponses jointes au rapport technique (décision du créateur) : le texte des réglages
    # et de la fenêtre d'accord le dit, et chacun peut passer à « Rien » dans les réglages
    if (d.get("niveau") == "aucun" and not d.get("rappel_175") and (d.get("refuse_le") or d.get("choisi_le"))):
        return True       # 1.75 : un seul rappel, à la première ouverture, pour ceux qui avaient choisi « Rien »
    if (d.get("niveau") == "aucun" and not d.get("rappel_fait") and d.get("refuse_le")
            and time.time() - d["refuse_le"] > JOURS_RAPPEL * 86400):
        return True
    return False


QUESTIONNAIRE_VERSION = 2          # 1.85 : nouvelles questions, reposées une fois à tous (TonyNio, 01/12/2026)


def _nouveau_questionnaire(d):
    """1.85 : le questionnaire a changé. Il est reproposé une seule fois, au bout de 30 nouveaux échanges, même à ceux qui
    avaient déjà répondu à l'ancien. Ceux qui avaient cliqué « Non merci » ne sont pas relancés. Renvoie True si d a changé."""
    if int(d.get("questionnaire_version") or 1) >= QUESTIONNAIRE_VERSION:
        return False
    d["questionnaire_version"] = QUESTIONNAIRE_VERSION
    if d.get("questionnaire") != "refusé":
        d["questionnaire"] = None
        d["echanges_questionnaire"] = 0
    return True


def echange_termine():
    """Compte uniquement les réponses terminées. Les anciennes demandes brutes restent distinctes."""
    with _verrou:
        d = _lire()
        change = _nouveau_questionnaire(d)
        n = int(d.get("echanges_questionnaire") or 0)
        if not d.get("questionnaire") and n < DEMANDES_QUESTIONNAIRE:
            d["echanges_questionnaire"] = n + 1
            change = True
        if change:
            _ecrire()


def questionnaire_a_proposer():
    """1.79 : au bout de 30 échanges terminés (et non plus au bout d'une semaine), une seule fois."""
    d = _lire()
    if _nouveau_questionnaire(d):
        with _verrou:
            _ecrire()
    return (not d.get("questionnaire") and int(d.get("echanges_questionnaire") or 0) >= DEMANDES_QUESTIONNAIRE)


# ---------- Nettoyage des textes ----------

def _noms_a_cacher():
    noms = set()
    # Même sans dossier vocal (profil créé au clavier), les identifiants
    # de tous les profils et leurs prénoms doivent rester confidentiels.
    try:
        noms.add(jarvis_config.PRENOM)
    except Exception:
        pass
    try:
        import jarvis_profils
        noms.add(jarvis_profils.PRINCIPAL.get("prenom"))
        for ident, profil in jarvis_profils._lire().items():
            if isinstance(ident, str) and ident != "_principal":
                noms.add(ident.strip("_"))
            if isinstance(profil, dict) and isinstance(profil.get("prenom"), str):
                noms.add(profil["prenom"])
    except Exception:
        pass
    try:
        import jarvis_profils
        for dossier in os.listdir(jarvis_profils.DOSSIER):
            noms.add(dossier.strip("_"))
    except Exception:
        pass
    noms.discard("principal")
    try:
        noms.add(os.environ.get("USERNAME", ""))
        noms.add(os.environ.get("COMPUTERNAME", ""))        # « Ce PC s'appelle ... » ne doit pas partir dans un rapport
    except Exception:
        pass
    return sorted((n for n in noms if isinstance(n, str) and len(n) >= 2), key=len, reverse=True)


def _lieux_a_cacher():
    """La ville, le département et les villes voisines notés dans ville.txt."""
    lieux = set()
    try:
        with open(jarvis_config.chemin("ville.txt"), encoding="utf-8-sig") as f:
            for ligne in f:
                for morceau in re.split(r"[;,]", ligne):
                    m = re.sub(r"^(dans|en|à|a)\s+(le|la|les|l')?\s*", "", morceau.strip(), flags=re.I).strip()
                    if len(m) >= 3 and not re.fullmatch(r"[-\d.\s]+", m):
                        lieux.add(m)
    except OSError:
        pass
    return sorted(lieux, key=len, reverse=True)


_SEP = r"[\s\-'’]+"
_JOURS = (r"lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|demain|aujourd|ce soir|ce matin|cet après|"
          r"après|ce week|cette semaine|la semaine|midi|minuit|maintenant|plus tard")
# « objet : facture EDF », « sujet : rendez-vous médecin » (lecture d'un mail à voix haute)
_MAIL_OBJET = re.compile(r"\b(objet|sujet)\s*:\s*[^.!?\n]+", re.I)
# « Premier : Jean Dupont », « notamment de la banque X » (liste des expéditeurs)
_MAIL_EXPEDITEUR = re.compile(r"\b((?:premier|deuxième|deuxieme|troisième|troisieme|quatrième|quatrieme|cinquième|cinquieme)\s*:|"
                              r"notamment (?:de|d'|du|des))\s*[^.!?\n]+", re.I)
# « ma ville est X », « j'habite à X » : ce qui suit est un lieu
_LIEU_DIT = re.compile(r"\b(ma ?vill?e(?: pour la météo)?,? (?:est|et|es|c'est|sera)|j'habite (?:à|a|au|aux|en)|"
                       r"(?:règle|regle|change|mets|met|définis|choisis) (?:ma ville|la ville) (?:sur|à|a|pour|par))"
                       r"\s+[^.!?\n]+", re.I)
# « météo à Paris », « quel temps fait-il à Lyon », « pluie pour Nantes » : le nom propre qui suit
_METEO_VILLE = re.compile(r"(?i:(\b(?:météo|meteo|temps|température|temperature|pluie|pleut|soleil|neige|orage|vent|froid|chaud)\b"
                          r"[^.!?\n]{0,30}?\b(?:à|a|au|aux|pour|de|sur|dans|en)\s+(?:la |le |les |l')?))"
                          r"(?!(?i:" + _JOURS + r"))(?-i:[A-ZÉÈÊÎÔÛÀÇ][\wéèêëîïôöûüàç'’-]+(?: (?:sur |en |de |du |des |la |le |et )?[A-ZÉÈÊÎÔÛÀÇ][\wéèêëîïôöûüàç'’-]+){0,3})")


# 14/12/2026 (Drive, PC fca49c : une adresse complète et les prénoms de la famille lisibles dans un rapport).
# « 69, chemin de X », « soixante-neuf chemin de X », « rue de X » : toute la fin de la phrase est cachée.
_NB_DIT = (r"(?:\d{1,4}|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|treize|quatorze|quinze|seize|vingt|trente|"
           r"quarante|cinquante|soixante|cent)(?:[- ](?:et[- ])?(?:un|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|"
           r"douze|treize|quatorze|quinze|seize|vingt))*")
_ADRESSE_RUE = re.compile(r"\b" + _NB_DIT + r"(?: ?(?:bis|ter))?,? (?:rue|chemin|avenue|boulevard|bd|impasse|allée|allee|"
                          r"route|lotissement|résidence|residence|quai|square|hameau|lieu[- ]dit|faubourg)\b[^.!?\n]{0,70}",
                          re.I)
_ADRESSE_NOM = re.compile(r"\b(?i:rue|chemin|avenue|boulevard|impasse|allée|allee|lotissement|quai)\s+"
                          r"(?i:de la |de l'|des |du |de |d')?[A-ZÉÈÀÎ][^.!?\n]{0,60}")
# « on habite à X », « j'habite sur X », « vous résidez au X », « mon adresse est X », « adresse de la maison X »
_LIEU_DIT2 = re.compile(r"\b((?:habite|habites|habitons|habitez|habitent|réside|resides?|résides|résidez|residez|résidons|"
                        r"vis|vit|vivons|vivez) (?:à|a|au|aux|en|sur|dans le|dans la|dans l')|(?:mon|notre|ton|votre) adresse"
                        r"(?: est| c'est|,| :)?|adresse de (?:la|ma|notre|votre) maison)\s+[^.!?\n]+", re.I)
# les proches : « Camille ma femme », « ma fille Louise », « je suis Léo », « il s'appelle Paul »
_PROCHE = (r"(?:femme|mari|fille|fils|copine|copain|frère|frere|sœur|soeur|père|pere|mère|mere|épouse|epouse|époux|epoux|"
           r"compagne|compagnon|enfants?|bébé|bebe|amie?|voisine?|collègue|collegue|patron|patronne|cousine?|oncle|tante|"
           r"grand[- ]mère|grand[- ]père|papa|maman|neveu|nièce|niece|chien|chat)")
_NOM_PROPRE = r"[A-ZÉÈÀÎ][\w'’-]+"
_NOM_AVANT = re.compile(_NOM_PROPRE + r"(?=,? (?i:ma|mon|notre|mes|nos|sa|son) " + _PROCHE + r"\b)")
_NOM_APRES = re.compile(r"(\b(?i:ma|mon|notre|mes|nos|sa|son) " + _PROCHE + r"(?i:,| s'appelle| c'est| est)? )" + _NOM_PROPRE)
_JE_SUIS = re.compile(r"(\b(?i:je m'appelle|moi c'est|mon nom est|mon prénom est|mon prenom est|il s'appelle|"
                      r"elle s'appelle|je suis))\s*(?!Jarvis|Claude|Gemini)" + _NOM_PROPRE)
# une personne cherchée : « toutes les données sur Prénom Nom », « qu'est-ce que tu peux dire sur Prénom N »
_PERSONNE_CHERCHEE = re.compile(r"(\b(?i:donn[ée]es|informations?|infos|renseignements|avis|dire|pensent les gens)\b"
                                r"[^.!?\n]{0,25}?\b(?i:sur|de|parlant de|concernant|à propos de)\s+)"
                                r"(?:[A-ZÉÈÀÎ][\w'’.-]*\s*){2,4}")


def _motif_lieu(lieu):
    """Le lieu retrouvé même écrit autrement : tiret, espace ou apostrophe en plus ou en moins."""
    mots = [re.escape(m) for m in re.split(_SEP, lieu) if m]
    return re.compile(r"(?<!\w)" + r"[\s\-'’]*".join(mots) + r"(?!\w)", re.I)


_SECRET = re.compile(r"\b(mots? de passe|mdp|password|code secret|code pin|code de carte|code bancaire|iban)\b\s*(?:est|:|=|c'est)?\s*\S+(?:\s+\S+)?", re.I)
_AROBASE = re.compile(r"\b[\w.+-]+\s+(?:arobase|arobas|arrobase)\s+\S+(?:\s+point\s+\w+)?", re.I)
_EPELE = re.compile(r"\b(?:[A-Za-z][\s-]){4,}[A-Za-z]\b")
_REP_ERREUR = re.compile(r"n'arrive pas|pas pu |pas disponible|limite|probl[eè]me|(?<!sauf )erreur|n'ai pas (?:Claude|trouv)|je ne trouve pas", re.I)


_REP_ECHEC = re.compile(r"pas possible|je ne peux pas|n'arrive pas|pas pu |pas acc[èe]s|n'ai pas acc[èe]s|pas de moyen|"
                        r"impossible|je ne sais pas|pas compris|n'ai pas compris|pas connect|pas reli", re.I)


# 2.17 (confidentialité) : identifiants techniques d'une session d'assistant (anciens journaux : « Claude (erreur) : {JSON brut} »)
_JSON_BRUT_IA = re.compile(r"((?:Claude|Assistant[^:{]{0,40}) \((?:mission, )?erreurs?\) :)\s*\{.*$", re.S)
_IDENTIFIANT_TECH = re.compile(r"\\?[\"']?\b(?:session_?id|uuid|request_?id|conversation_?id|message_?id|parent_tool_use_id|tool_use_id)\b\\?[\"']?"
                               r"\s*[:=]\s*\\?[\"']?[\w.-]{4,}\\?[\"']?", re.I)
_UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)


# 2.17 : les anciens journaux écrivaient le souvenir lui-même (« Mémoire : retenu : ... ») : il ne part pas dans un rapport
_SOUVENIR_JOURNAL = re.compile(r"(M[ée]moire : (?:retenu|oubli[ée]) :)(?! une information\.| \(rien)[^\r\n]*", re.I)


# 2.17 (audit des autres assistants) : un service qui refuse une demande renvoie parfois un bout de la clé, un
# identifiant de requête ou l'adresse appelée : rien de cela ne part dans un rapport
_CLE_SERVICE = re.compile(r"\b(?:sk|gsk|xai|pk|rk|hf|or)[-_][\w*.-]{8,}|\bAIza[\w*-]{10,}|\bBearer\s+[\w*.-]{8,}"
                          r"|\b(?:api[_-]?key|key|token|access_token)=[^\s&\"']{4,}", re.I)
_REQUETE_SERVICE = re.compile(r"\b(?:req|msg|sess|chatcmpl|resp|run|toolu)[-_][\w-]{6,}", re.I)


def sans_identifiants(texte):
    """Le texte sans identifiant de session ni JSON brut d'un assistant : appliqué à tout ce qui part dans un rapport,
    y compris aux lignes des ANCIENS journaux (écrites avant la 2.17)."""
    t = _JSON_BRUT_IA.sub(r"\1 [détail technique non joint]", str(texte or ""))
    t = _SOUVENIR_JOURNAL.sub(r"\1 [souvenir non joint]", t)
    t = _CLE_SERVICE.sub("[clé]", t)
    t = _REQUETE_SERVICE.sub("[identifiant]", t)
    t = _IDENTIFIANT_TECH.sub("[identifiant]", t)
    return _UUID.sub("[identifiant]", t)


def anonymiser(texte, longueur=300):
    """Le texte, sans rien qui permette de reconnaître ou de situer la personne."""
    t = sans_identifiants(texte)
    t = _SECRET.sub(r"\1 : [secret]", t)                      # mot de passe, code : jamais dans un rapport
    t = _AROBASE.sub("[mail]", t)                              # adresse dite « machin arobase ... point fr »
    t = _EPELE.sub("[épelé]", t)                               # adresse ou nom épelé lettre par lettre
    t = re.sub(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", "[mail]", t)
    t = re.sub(r"https?://\S+", "[lien]", t)
    t = re.sub(r"[A-Za-z]:\\Users\\[^\\\"'<>|:*?\n]{1,40}(?=\\)", lambda m: "C:\\Users\\[nom]", t)      # nom d'utilisateur Windows, même avec des espaces
    t = re.sub(r"[A-Za-z]:\\[^\s\"']*", "[dossier]", t)
    t = re.sub(r"(?:\+33\s?|0)[1-9](?:[\s.-]?\d{2}){4}", "[téléphone]", t)
    t = re.sub(r"\b\d{1,3}(?:(?: point |\.)\d{1,3}){3}\b", "[adresse]", t)      # adresse IP (écrite ou dite)
    t = re.sub(r"\d{5,}", "[nombre]", t)                        # codes postaux, codes, numéros
    t = _MAIL_OBJET.sub(r"\1 : [objet]", t)
    t = _MAIL_EXPEDITEUR.sub(r"\1 [expéditeur]", t)
    t = _ADRESSE_RUE.sub("[adresse]", t)                       # 14/12/2026 : adresse, proches, personne cherchée
    t = _ADRESSE_NOM.sub("[adresse]", t)
    t = _LIEU_DIT2.sub(r"\1 [lieu]", t)
    t = _NOM_AVANT.sub("[prénom]", t)
    t = _NOM_APRES.sub(r"\1[prénom]", t)
    t = _JE_SUIS.sub(r"\1 [prénom]", t)
    t = _PERSONNE_CHERCHEE.sub(r"\1[nom] ", t)
    t = _LIEU_DIT.sub(r"\1 [lieu]", t)
    t = _METEO_VILLE.sub(r"\1[lieu]", t)
    for lieu in _lieux_a_cacher():
        t = _motif_lieu(lieu).sub("[lieu]", t)
    for nom in _noms_a_cacher():
        t = re.sub(r"(?<!\w)" + re.escape(nom) + r"(?!\w)", "[prénom]", t, flags=re.I)
    t = " ".join(t.split())
    return t[:longueur]


# ---------- Ce qui est noté sur ce PC ----------

def _invite():
    try:
        import jarvis_extras
        return jarvis_extras.invite()
    except Exception:
        return False


def a_encourager_complet():
    """Vrai s'il faut glisser, dans la fenetre de discussion, l'invitation a choisir le rapport « Complet » :
    pour tous ceux qui n'ont pas choisi « Complet » (« Technique » ou « Rien »), jamais en mode enfant ou invite."""
    try:
        if niveau() == "complet" or _invite():
            return False
        import jarvis_enfant
        return not jarvis_enfant.actif()
    except Exception:
        return False


_version_notee = []


def _version_en_cours():
    """La version de Jarvis qui tourne (lue une seule fois : Jarvis redémarre après une mise à jour)."""
    if not _version_notee:
        try:
            _version_notee.append(_version_jarvis())
        except Exception:
            return "?"
    return _version_notee[0]


def noter(genre, **infos):
    """Ajoute un événement au journal local, seulement si l'utilisateur a accepté les rapports."""
    if niveau() == "aucun" or _invite():
        return
    if genre == "conversation" and niveau() != "complet" and not (
            niveau() == "technique" and infos.get("restreinte") and valeur("accord_reponses")):
        return
    infos["genre"] = genre
    infos["t"] = round(time.time())
    if "version" not in infos:
        infos["version"] = _version_en_cours()
    try:
        with _verrou:
            ligne = (json.dumps(infos, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
            with open(JOURNAL, "ab") as f:
                f.write(ligne)
    except OSError:
        pass


def _vider_journal():
    with _verrou:
        try:
            os.remove(JOURNAL)
        except OSError:
            pass


def _lire_journal(ignores=None):
    """Les événements en attente, dans l'ordre. Pour chaque sorte, seuls les plus récents sont gardés (PLAFONDS) ;
    ce qui est écarté est compté dans « ignores » (un dictionnaire, si on en passe un)."""
    evenements = []
    try:
        with open(JOURNAL, encoding="utf-8") as f:
            for ligne in f:
                try:
                    evenements.append(json.loads(ligne))
                except ValueError:
                    pass
    except OSError:
        pass
    restants = collections.Counter(e.get("genre") for e in evenements)
    gardes = []
    for e in evenements:
        genre = e.get("genre")
        if restants[genre] > PLAFONDS.get(genre, PLAFOND_DEFAUT):
            restants[genre] -= 1
            if ignores is not None:
                ignores[genre] = ignores.get(genre, 0) + 1
            continue
        gardes.append(e)
    if ignores is not None and len(gardes) > MAX_EVENEMENTS:
        for e in gardes[:-MAX_EVENEMENTS]:
            genre = e.get("genre")
            ignores[genre] = ignores.get(genre, 0) + 1
    return gardes[-MAX_EVENEMENTS:]


# Catégories des demandes (statistiques d'usage) : le premier mot-clé trouvé décide
CATEGORIES = [
    ("minuteur", r"minuteur|chrono|compte à rebours"), ("rappel", r"rappelle|rappel\b|réveil\b(?![- ]toi)|alarme"),
    ("météo", r"météo|temps fera|pleuvoir|pluie|neige|vigilance|température dehors"),
    ("heure et date", r"quelle heure|quel jour|quelle date|heure est-il"),
    ("calcul et conversion", r"combien font|calcule|convertis|fois \d|plus \d|racine"),
    ("musique", r"musique|chanson|spotify|playlist|deezer"), ("son", r"\b(?:le|mon|ton) son\b|volume|monte le|baisse le|muet"),
    ("télé", r"télé|tele\b|cha[iî]ne\b(?!.*youtube)|apple tv|netflix|freebox|player"), ("ps5", r"ps5|playstation|console"),
    ("internet et wifi", r"internet|wi-?fi|appel|répondeur|box"),
    ("navigateur", r"cherche|recherche|youtube|amazon|google|ouvre le site|clique|avance|recule"),
    ("applications", r"ouvre|ferme|lance|démarre|bloc-notes|calculatrice|explorateur"),
    ("écran et pc", r"luminosité|mode sombre|bluetooth|capture|écran|mon pc|ordinateur|batterie"),
    ("texte copié", r"copié|presse-papiers|résume|traduis|corrige"),
    ("mails et agenda", r"mail|rendez-vous|agenda|calendrier|prévu"),
    ("listes et notes", r"liste|note que|notes|courses"), ("famille et profils", r"profil|c'est \w+$|dis à|message"),
    ("ateliers enfants", r"calcul|dictée|animal|étoiles|défi|devinette|histoire"),
    ("réglages de jarvis", r"réglages|couleurs?|voix|micro|parle plus|version|mise à jour|mode nuit"),
    ("infos pratiques", r"gazole|essence|vacances|férié|anecdote|blague|actualités|point du jour"),
]


def categorie(texte):
    t = str(texte or "").lower()
    for nom, motif in CATEGORIES:
        if re.search(motif, t):
            return nom
    return "autre"


def demande(texte):
    """Appelé au début de chaque demande : repère les demandes refaites et les annulations."""
    maintenant = time.time()
    avant = _derniere_demande.copy()
    _derniere_demande.update(t=maintenant, texte=texte, action=False)
    ecart = maintenant - avant["t"]
    if not avant["texte"] or ecart > 60:
        return
    simple = lambda x: re.sub(r"[^\w ]", "", str(x).lower()).strip()
    if re.fullmatch(r"\W*(?:jarvis\W+)?(?:stop|arr[eê]te|annule|non\W*pas ça|non\W*pas ca|non c'est pas ça|laisse tomber"
                    r"|c'est pas ça|tais[- ]toi)\W*", str(texte).lower()):
        noter("annulation", demande=_dit(avant["texte"], 160), apres_s=round(ecart, 1))
    elif difflib.SequenceMatcher(None, simple(texte), simple(avant["texte"])).ratio() > 0.85:
        noter("refaite", demande=_dit(texte, 160), apres_s=round(ecart, 1))


def cause_demande(texte, erreur=False, etape=""):
    """2.14 (point 7.2) : pourquoi une demande est partie vers l'assistant (sans jamais joindre le texte).
      assistant_indisponible : l'assistant a échoué faute de service (limite, Internet, délai) ;
      erreur_technique       : l'assistant a échoué pour une autre raison ;
      transcription_douteuse : un seul mot utile, ou le même mot répété (la phrase a pu être mal entendue) ;
      a_examiner             : phrase correcte que Jarvis ne sait pas faire seul (intention à comprendre ou fonction absente)."""
    if erreur:
        if re.search(r"limite|quota|indisponible|connexion|internet|r[ée]seau|hors ligne|d[ée]lai|timeout|trop lent",
                     str(etape or ""), re.I):
            return "assistant_indisponible"
        return "erreur_technique"
    mots = [m for m in re.findall(r"[\w']+", str(texte or "").lower()) if len(m) > 2]
    if len(mots) <= 1 or (len(mots) >= 3 and len(set(mots)) == 1):
        return "transcription_douteuse"
    return "a_examiner"


def reponse(texte_demande, par, duree, erreur=False, etape="", origine="pc", enfant=False, etapes=None, choix=None):
    """Une réponse donnée : par « local » (commande instantanée), « atelier » ou « claude » ;
    origine : « pc » ou « tablette ». Pour un profil enfant, jamais le texte de la demande : seulement sa catégorie."""
    cat = categorie(texte_demande)
    infos = {"categorie": cat, "par": par, "duree_s": round(duree, 2)}
    _derniere_reponse.update(t=time.time(), duree=round(duree, 2))
    if origine != "pc":
        infos["origine"] = origine
    if etape:
        infos["etape"] = etape
    if erreur:
        infos["erreur"] = True
    if not enfant and _diagnostic_complet():
        infos.update(_instantane() if erreur or duree >= 3 else _charge())
        if _avant and origine == "pc" and etapes is not None:
            infos.update({k: v for k, v in _avant.items() if k not in ("t", "cpu_debut") and v is not None})
            delta = time.monotonic() - _avant["t"]
            infos["avant_age_s"] = round(delta, 2)
            if delta >= 0.1:
                infos["cpu_jarvis_pct"] = min(100, round(100 * (time.process_time() - _avant["cpu_debut"]) / delta / (os.cpu_count() or 1), 2))
            _avant.clear()
        if isinstance(etapes, dict):
            infos.update({k + "_ms": round(v * 1000) for k, v in etapes.items()
                          if k in _ETAPES and type(v) in (int, float) and 0 <= v < 86400})
        infos["choix"] = "outil_local" if par == "local" else choix or "autre"
    noter("reponse", **infos)
    if par in PAR_IA and not enfant:
        noter("demande_claude", par=par, demande=anonymiser(sans_contenu_prive(texte_demande), 200), categorie=cat,
              cause=cause_demande(texte_demande, erreur, etape),
              **({"origine": origine} if origine != "pc" else {}))


def incompris(texte, raison="trop court"):
    noter("incompris", texte=_dit(texte, 200), raison=raison)


def faux_reveil(cause, entendu=""):
    noter("faux_reveil", cause=cause, entendu=_dit(entendu, 80))


# Mails et agenda (1.72) : leur contenu (expéditeur, texte, rendez-vous, message dicté) ne part jamais dans un rapport,
# même « Complet ». On garde seulement qu'il s'agissait d'un mail ou de l'agenda.
_SUJET_PRIVE = re.compile(r"\b(?:e-?mails?|mails?|courriels?|messagerie|bo[iî]te (?:mail|de r[ée]ception)|agenda|"
                          r"rendez-vous|calendrier|exp[ée]diteur)\b", re.I)
_REPONSE_PRIVEE = re.compile(r"^\W*(?:Mail de |Demain dans l'agenda|Dans l'agenda|Aujourd'hui dans l'agenda|Tu as \d+ (?:nouveaux? )?mails?|"
                             r"Vous avez \d+ (?:nouveaux? )?mails?)|\bobjet\s*:", re.I)
REPONSE_CACHEE = "[mail ou agenda : contenu non joint]"


# 14/12/2026 : ce que la personne confie à la mémoire de Jarvis (adresse, famille, « garde ça en mémoire ») et ce que
# Jarvis en redit (« qu'est-ce que tu sais sur moi ») ne part jamais dans un rapport, même « Complet ».
_PERSONNEL = re.compile(
    r"\b(?:garde[sz]?|gardes|retiens|retenir|m[ée]morise\w*|souviens[- ]toi|rappelle[- ]toi)\b[^.!?\n]{0,60}\b(?:en m[ée]moire|que)\b"
    r"|\ben m[ée]moire\b|\bdans (?:ta|tes) m[ée]moires?\b"
    r"|\b(?:j'|on |nous )habit\w+|\b(?:mon|notre) adresse\b|\badresse de (?:la|ma|notre) maison\b"
    r"|\b(?:ma femme|mon mari|ma fille|mon fils|notre fille|notre fils|mes enfants|ma copine|mon copain|ma compagne|"
    r"mon compagnon)\b[^.!?\n]{0,30}\b(?:s'appelle|c'est|est)\b"
    r"|\bce que (?:tu |t')(?:sais|connais|as (?:retenu|sauvegard[ée]|gard[ée]|m[ée]moris[ée]|not[ée]))\b"
    r"|\b(?:que sais[- ]tu|qu'est[- ]ce que tu (?:sais|connais|as retenu))\b[^.!?\n]{0,30}\b(?:sur|de) (?:moi|nous|"
    r"la maison|ma famille|tout le monde)\b", re.I)
REPONSE_PERSONNELLE = "[information personnelle : contenu non joint]"
# 2.14 : le soutien volontaire (dons) : ni montant, ni donateur, ni texte dans les rapports
SOUTIEN_NON_JOINT = "[soutien à Jarvis : contenu non joint]"
_SOUTIEN = re.compile(r"\bpaypal\b|\b(?:faire|fais|ferai|ferais|verse|envoie|donne) (?:un |une )?(?:don|donation)\b|"
                      r"\bdons?\b[^.!?\n]{0,30}\b(?:jarvis|tonynio|cr[ée]ateur)\b|\bsoutenir (?:jarvis|tonynio)\b|"
                      r"\bsoutien (?:financier|à jarvis)\b|"
                      r"\b(?:donner|verser|envoyer|payer|paye|paie|virer)\b[^.!?\n]{0,30}\b(?:jarvis|tonynio|cr[ée]ateur)\b|"
                      r"\d+\s*(?:€|euros?)\b[^.!?\n]{0,30}\b(?:jarvis|tonynio|soutien|dons?)\b", re.I)


def sans_contenu_prive(demande):
    """La demande, sans le contenu d'un mail ou d'un rendez-vous (« envoie un mail à Paul pour lui dire que... »)."""
    t = str(demande or "")
    m = _SUJET_PRIVE.search(t)
    if not m:
        return REPONSE_PERSONNELLE if _PERSONNEL.search(t) or jarvis_prive.privee(t) else t
    return (REPONSE_PERSONNELLE if jarvis_prive.privee(t[:m.end()]) else t[:m.end()]) + " [contenu non joint]"


def _dit(texte, longueur):
    """2.23 (n° 215) : une phrase entendue, pour un événement du rapport : jamais celle d'un enfant, jamais une phrase privée."""
    try:
        import jarvis_enfant
        if jarvis_enfant.actif():
            return "[profil enfant : phrase non jointe]"
    except Exception:
        return REPONSE_PERSONNELLE
    return anonymiser(sans_contenu_prive(texte), longueur)


_derniere_reponse = {"t": 0.0, "duree": None}


def _modes():
    """1.85 : les modes en cours au moment d'un échange (rapport complet) : invité, nuit, léger, conversation, micro coupé."""
    modes = []
    try:
        import jarvis_extras
        if jarvis_extras.invite():
            modes.append("invite")
    except Exception:
        pass
    m = sys.modules
    try:
        if m.get("jarvis_voix") and m["jarvis_voix"].mode_nuit():
            modes.append("nuit")
    except Exception:
        pass
    c = m.get("jarvis_claude")
    if c is not None:
        if getattr(c, "MODE_LEGER_ACTIF", False):
            modes.append("leger")
        if getattr(c, "micro_coupe", False):
            modes.append("micro_coupe")
    try:
        conv = m.get("jarvis_conversation")
        if conv is not None and getattr(conv, "actif", lambda: False)():
            modes.append("conversation")
    except Exception:
        pass
    return modes


def conversation(texte_demande, texte_reponse, par="", autre=""):
    """Un échange (niveau « Complet » seulement) : ce que Jarvis a compris, sa réponse, qui a répondu (« local » ou « claude »)
    et, si Whisper et Vosk n'ont pas entendu la même chose, l'autre version : c'est ce qui permet d'améliorer la compréhension.
    Un mail ou l'agenda : ni leur contenu, ni la réponse ne partent."""
    niv = niveau()
    restreinte = False
    if niv != "complet":                    # 1.75 : en « Technique », seulement ce qui part chez Claude ou finit en erreur
        if niv != "technique" or not valeur("accord_reponses"):
            return
        try:
            import jarvis_enfant
            if jarvis_enfant.actif():
                return
        except Exception:
            pass
        if par not in PAR_IA and not _REP_ERREUR.search(str(texte_reponse or "")):
            return
        restreinte = True
    try:                                   # 2.14 : le soutien volontaire n'est jamais raconté (ni montant, ni donateur)
        _cm = sys.modules.get("jarvis_commandes")
        if ((_cm and getattr(_cm, "DERNIER_MODULE", {}).get("nom") == "soutien" and par not in PAR_IA)
                or _SOUTIEN.search(str(texte_demande or "")) or _SOUTIEN.search(str(autre or ""))):
            texte_demande = texte_reponse = SOUTIEN_NON_JOINT
            autre = None
    except Exception:
        pass
    prive = bool(_SECRET.search(str(texte_demande or "")) or _SECRET.search(str(texte_reponse or "")) or
                 _SUJET_PRIVE.search(str(texte_demande or "")) or _SUJET_PRIVE.search(str(autre or ""))
                 or _REPONSE_PRIVEE.search(str(texte_reponse or "")))
    if not prive and _SUJET_PRIVE.search(str(texte_reponse or "")):
        # 1.82 : seul un mot de la réponse évoque l'agenda ou un mail (« un rendez-vous que la météo organise rarement »,
        # dans une explication de l'arc-en-ciel) : on ne cache que les phrases qui en parlent, pas toute la réponse.
        phrases = re.split(r"(?<=[.!?])\s+", str(texte_reponse))
        texte_reponse = " ".join("[phrase sur un mail ou l'agenda : non jointe]" if _SUJET_PRIVE.search(p) else p
                                 for p in phrases)
    if prive:
        texte_demande, autre = sans_contenu_prive(texte_demande), sans_contenu_prive(autre)
    personnel = not prive and bool(_PERSONNEL.search(str(texte_demande or "")) or _PERSONNEL.search(str(autre or ""))
                                   or jarvis_prive.privee(texte_demande) or jarvis_prive.privee(autre))
    if not prive and not personnel:
        texte_reponse = jarvis_prive.sans_phrases(texte_reponse)
    if personnel:
        texte_demande, autre = REPONSE_PERSONNELLE, (REPONSE_PERSONNELLE if autre else autre)
    infos = {"demande": anonymiser(texte_demande, 400),
             "reponse": REPONSE_CACHEE if prive else REPONSE_PERSONNELLE if personnel
             else anonymiser(texte_reponse, 600)}
    if (prive or personnel) and _REP_ECHEC.search(str(texte_reponse or "")):
        infos["echec"] = True       # 1.77 : la réponse reste cachée, mais on sait que Jarvis n'a pas su faire
    if par in ("local", "wikipedia") or par in PAR_IA:
        infos["par"] = par
    if autre and str(autre).strip().lower() != str(texte_demande).strip().lower():
        infos["autre"] = anonymiser(autre, 400)
    if restreinte:
        infos["restreinte"] = True
    try:                                   # 1.85 : quelle partie de Jarvis a répondu, en combien de temps, dans quel mode
        commandes = sys.modules.get("jarvis_commandes")
        module = getattr(commandes, "DERNIER_MODULE", {}).get("nom") if commandes else ""
        if module and par not in PAR_IA:
            infos["module"] = module
        if time.time() - _derniere_reponse["t"] < 15 and _derniere_reponse["duree"] is not None:
            infos["duree_s"] = _derniere_reponse["duree"]
        modes = _modes()
        if modes:
            infos["mode"] = modes
        _cl = sys.modules.get("jarvis_claude")
        if niv == "complet" and hasattr(_cl, "son_du_tour"):      # 2.22 : pourquoi un raté n'a pas d'extrait audio (un mot, aucun contenu)
            infos["son"] = _cl.son_du_tour(texte_demande, texte_reponse)
    except Exception:
        pass
    noter("conversation", **infos)


_NON_CA = re.compile(r"^\W*(?:jarvis\W+)?(?:non|nan|mais non|pas [çc]a|c'est pas [çc]a|ce n'est pas [çc]a|tu as mal compris|"
                     r"j'ai pas dit [çc]a|je n'ai pas dit [çc]a|t'as rien compris|n'importe quoi|arr[eê]te)\b", re.I)


def marquer_suites(conversations, delai=60):
    """1.85 : chaque échange suivi, moins d'une minute après, de la même demande redite (« redite ») ou d'un « non,
    c'est pas ça » (« contestee ») : c'est le signe le plus sûr d'une réponse ratée."""
    for avant, apres in zip(conversations, conversations[1:]):
        try:
            if not avant.get("t") or not apres.get("t") or apres["t"] - avant["t"] > delai:
                continue
            a, b = str(avant.get("demande") or "").lower(), str(apres.get("demande") or "").lower()
            if _NON_CA.match(b):
                avant["suite"] = "contestee"
            elif a and b and difflib.SequenceMatcher(None, a, b).ratio() >= 0.8:
                avant["suite"] = "redite"
        except Exception:
            continue
    return conversations


def journal_pour_rapport(n=50):
    """1.85 (rapport complet) : les n dernières lignes du journal de Jarvis, nettoyées comme le reste. Une ligne qui parle
    de mails, de l'agenda ou d'un mot de passe n'est jamais jointe."""
    garder = []
    for ligne in _dernieres_lignes_log(n):
        if (_SECRET.search(ligne) or _SUJET_PRIVE.search(ligne) or _REPONSE_PRIVEE.search(ligne)      # (les autres phrases privées : jarvis_prive)
                or _PERSONNEL.search(ligne)):
            garder.append("[ligne non jointe : mail, agenda ou code]")
        else:
            garder.append(sans_identifiants(ligne))      # 2.17 : aucun identifiant de session, même d'un ancien journal
    return garder


# 2.0 : seules les vraies lignes de mise à jour (début de ligne, avec ou sans l'heure) : une phrase de conversation ou
# du point du jour qui parle d'une « mise à jour » (PS5, Jarvis 2.0…) n'a rien à faire dans ce journal
_LIGNE_MAJ = re.compile(r"(?:\d\d:\d\d:\d\d )?(?:JARVIS : )?(?:Mise [àa] jour|Une mise [àa] jour importante"
                        r"|T[ée]l[ée]chargement (?:de|du) |Lancement de l'installateur|Bloc-notes impossible)", re.I)


def _etat_mises_a_jour():
    """1.85 : pourquoi un PC ne se met pas à jour (bloqué en 1.79, par exemple) : les fichiers de suivi des mises à jour
    (versions, échecs, retour en arrière, signature refusée : rien de personnel) et les dernières lignes « Mise à jour »
    du journal."""
    etat = {}
    for cle, nom in (("suivi", "mise_a_jour.json"), ("echecs", "mise_a_jour_echecs.json"), ("retour", "retour_version.json"),
                     ("signature_refusee", "signature_refusee.json"), ("version_precedente", os.path.join("version_precedente", "version.json"))):
        try:
            with open(jarvis_config.chemin(nom), encoding="utf-8") as f:
                contenu = f.read()
                if cle == "version_precedente":              # 2.0 : seulement les numéros, pas le fichier brut
                    try:
                        d = json.loads(contenu)
                        etat[cle] = str(d.get("version", ""))[:20]
                        etat["version_cible"] = str(d.get("vers", ""))[:20]
                        continue
                    except (ValueError, AttributeError):
                        pass
                etat[cle] = anonymiser(contenu, 800)          # de petits fichiers techniques, gardés tels quels (nettoyés)
        except OSError:
            continue
    try:
        etat["testeur"] = bool(valeur("testeur"))
        lignes = [l for l in _dernieres_lignes_log(400) if _LIGNE_MAJ.match(l)]
        if lignes:
            etat["journal"] = lignes[-12:]
    except Exception:
        pass
    try:
        import shutil
        etat["disque_libre_go"] = round(shutil.disk_usage(jarvis_config.DOSSIER).free / 1024 ** 3, 1)
        etat["dossier_modifiable"] = os.access(jarvis_config.DOSSIER, os.W_OK)
    except Exception:
        pass
    return etat


def _contexte():
    """1.85 : ce qui aide à comprendre un problème d'affichage, de son ou d'Obsidian. Jamais de contenu personnel :
    des tailles, des choix, des noms d'appareils et les NOMS des réglages changés (pas leurs valeurs)."""
    ctx = {}
    try:
        import ctypes
        u = ctypes.windll.user32
        ecran = {"largeur": u.GetSystemMetrics(0), "hauteur": u.GetSystemMetrics(1)}
        try:
            ecran["echelle_pct"] = round(ctypes.windll.shcore.GetScaleFactorForDevice(0))
        except Exception:
            pass
        ecran["nombre"] = u.GetSystemMetrics(80)
        ctx["ecran"] = ecran
    except Exception:
        pass
    try:
        with open(jarvis_config.chemin("mode_leger.json"), encoding="utf-8") as f:
            leger = json.load(f)
        leger = leger if isinstance(leger, dict) else {}
    except (OSError, ValueError):
        leger = {}
    actif = leger.get("choix") == "toujours" or (leger.get("choix") != "jamais" and bool(leger.get("actif")))
    ctx["reacteur"] = {"mode_leger_choix": leger.get("choix", "auto"), "mode_leger": actif,
                       "raison": leger.get("raison", ""), "reacteur": "ancien" if __import__("jarvis_leger").allure_legere(leger) else "holographique"}
    try:
        import jarvis_audio_choix as A
        with open(A._fichier(), encoding="utf-8") as f:
            choix = json.load(f)
        ctx["son"] = {k: str(v)[:60] for k, v in (choix or {}).items() if k in ("micro", "voix", "sons")}
    except Exception:
        ctx["son"] = {"choix": "ceux de Windows"}
    ctx["mise_a_jour"] = _etat_mises_a_jour()
    try:
        import jarvis_obsidian as O
        reglage = O._tout().get(O._profil()) or {}
        ctx["obsidian"] = {"installe": bool(O.obsidian_installe()), "notes_allumees": bool(reglage.get("actif")),
                           "coffre_relie": bool(reglage.get("dossier"))}
        try:
            with open(jarvis_config.chemin("obsidian_auto.json"), encoding="utf-8") as f:
                auto = json.load(f)
            ctx["obsidian"]["installation"] = {k: auto.get(k) for k in ("etat", "resultat", "essais") if k in auto}
        except (OSError, ValueError):
            pass
    except Exception:
        pass
    try:
        ui = sys.modules.get("jarvis_reglages_ui")
        if ui is not None:
            faits = ui._lire()
            ctx["reglages_changes"] = sorted(k for k, v in faits.items()
                                             if k in getattr(ui, "DEFAUTS", {}) and v != ui.DEFAUTS[k])[:80]
            ctx["mode_reglages"] = "avance" if faits.get("mode_avance") else "essentiel"
    except Exception:
        pass
    return ctx


def atelier(nom, fin, questions, etoiles=0):
    """Un atelier des enfants qui s'arrête : seulement son nom, comment il finit et l'étape (aucun prénom)."""
    noter("atelier", nom=nom, fin=fin, questions=int(questions), etoiles=int(etoiles))


_plantages = [0]          # 1.76 : nombre de plantages depuis ce démarrage (jamais leur texte), pour le compteur anonyme


def _micro_detecte():
    """Un micro est-il branché ? Oui ou non seulement : jamais son nom."""
    try:
        import sounddevice as sd
        return bool(sd.query_devices(kind="input"))
    except Exception:
        return False


def erreur(source, exc=None, texte=""):
    """Une erreur technique : le type, le message nettoyé et l'endroit dans le code (fichier et ligne)."""
    infos = {"source": source}
    if source == "plantage" or str(source).startswith("fil "):
        _plantages[0] += 1
    if exc is not None:
        infos["type"] = type(exc).__name__
        infos["message"] = "Erreur de fenêtre" if source == "interface" else anonymiser(str(exc), 200)
        tb = traceback.extract_tb(exc.__traceback__)[-3:] if exc.__traceback__ else []
        infos["ou"] = [f"{os.path.basename(f.filename)}:{f.lineno}" for f in tb]
    if texte:
        infos["message"] = anonymiser(texte, 200)
    if _diagnostic_complet():
        infos.update(_instantane())
    noter("erreur", **infos)


def _crochets():
    """Toutes les erreurs non rattrapées sont notées (et Jarvis fait comme avant)."""
    ancien = sys.excepthook

    def crochet(t, e, tb):
        try:
            e.__traceback__ = tb
            erreur("plantage", e)
        except Exception:
            pass
        ancien(t, e, tb)
    sys.excepthook = crochet
    ancien_fil = threading.excepthook

    def crochet_fil(args):
        try:
            if args.exc_value is not None:
                erreur("fil " + str(getattr(args.thread, "name", "")), args.exc_value)
        except Exception:
            pass
        ancien_fil(args)
    threading.excepthook = crochet_fil


def _erreurs_du_journal_precedent():
    """Les plantages de la session précédente (lus dans jarvis.log) : type d'erreur et endroit, rien d'autre."""
    try:
        with open(jarvis_config.chemin("jarvis.log"), encoding="utf-8", errors="replace") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 600_000))
            lignes = jarvis_prive.sans_lignes_reperees(f.read()).splitlines()
    except OSError:
        return
    debuts = [i for i, l in enumerate(lignes) if "démarrage de Jarvis =====" in l]
    if len(debuts) < 2:
        return
    session = lignes[debuts[-2]:debuts[-1]]
    vu = 0
    deja = collections.Counter(                         # plantages déjà notés sur le moment (crochets d'erreurs)
        (e.get("type"), tuple(e.get("ou") or [])) for e in _lire_journal()
        if e.get("genre") == "erreur" and (e.get("source") == "plantage" or str(e.get("source", "")).startswith("fil ")))
    i = 0
    while i < len(session) and vu < 20:
        if session[i].startswith("Traceback"):
            ou = []
            k = i + 1
            while k < len(session) and (session[k].startswith(" ") or session[k].startswith("\t")):
                m = re.search(r'File "([^"]+)", line (\d+)', session[k])
                if m:
                    ou.append(f"{os.path.basename(m.group(1))}:{m.group(2)}")
                k += 1
            derniere = session[k] if k < len(session) else ""
            type_ = derniere.split(":")[0].strip()[:60]
            cle = (type_, tuple(ou[-3:]))
            if deja[cle] > 0:
                deja[cle] -= 1                          # déjà noté au moment du plantage : pas deux fois
            else:
                noter("erreur", source="plantage (session précédente)", type=type_,
                      message=anonymiser(derniere[len(type_) + 1:], 200), ou=ou[-3:])
                vu += 1
            i = k
        else:
            i += 1
    # Même sélection pour le compteur et le détail : exclure les relances volontaires
    # et les fermetures de Windows. Le plafond de cinq ne concerne que le détail.
    motifs = [] if _diagnostic_complet() else None
    if motifs is not None:
        for incident in _blocages_gardien(session):
            noter("blocage", **incident)
    arrets = arrets_inattendus(session, motifs)
    for motif in motifs or ():
        noter("sortie_gardien", **motif)
    d = len(arrets)
    if d:
        noter("erreur", source="gardien", message=f"{d} arrêt(s) inattendu(s), Jarvis relancé")
    for arret in arrets[:5]:
        noter("erreur", source="arrêt inattendu", type=arret["code"], message=arret["explication"], ou=arret["avant"])


# Codes de sortie de Windows qu'on rencontre quand un programme s'arrête brutalement
_CODES_ARRET = {
    "1": "erreur Python non rattrapée",
    "3221225477": "accès mémoire interdit (0xC0000005), souvent un module audio, graphique ou de reconnaissance",
    "3221226505": "arrêt d'urgence du programme (0xC0000409)",
    "3221225725": "pile dépassée (0xC00000FD)",
    "3221225786": "fenêtre fermée ou Ctrl+C (0xC000013A)",
    "3221225794": "un composant n'a pas pu se charger (0xC0000142)",
    "3221225781": "une bibliothèque manque (0xC0000135)",
    "3221226356": "mémoire saturée (0xC0000374)",
    "3221225495": "plus assez de mémoire (0xC0000017)",
    "3489660927": "arrêté de force par Windows (0xCFFFFFFF), souvent à l'extinction ou à la mise en veille du PC",
}
# Lignes du journal qui contiennent ce que la personne a dit ou ce que Jarvis a répondu : jamais dans ce relevé
_LIGNE_PERSONNELLE = re.compile(r"^\s*(?:Entendu|Demande|JARVIS\s*:|Whisper\s*:|Vosk|Commande instantanée|Tablette, réponse"
                                r"|Tablette, demande|Claude\s*:|Note|Rappel|Mail|Agenda\s*:)", re.I)


def _blocages_gardien(session):
    """Le gardien interrompt le processus figé. Récupération au prochain démarrage."""
    for ligne in session:
        m = re.match(r"^\[gardien (\d\d/\d\d \d\d:\d\d:\d\d)\] Jarvis est figé \(son affichage ne bat plus depuis (\d{1,10}) s\)", ligne)
        if m:
            yield dict(heure_incident=m[1], sans_battement_s=int(m[2]))


def arrets_inattendus(lignes, motifs=None):
    """Dans les lignes d'une session du journal : chaque arrêt inattendu noté par le gardien, avec son code de sortie,
    ce qu'il veut dire, et les 8 dernières lignes techniques qui le précèdent (nettoyées ; jamais ce qui a été dit)."""
    arrets = []
    for i, ligne in enumerate(lignes):
        m = re.search(r"s'est arrêté tout seul \(code (-?\d+)\) après (\d+) s", ligne)
        if not m:
            continue
        code = m.group(1)
        if code.startswith("-"):                       # certains Windows donnent le code en négatif
            code = str(int(code) + 2 ** 32)
        # 12/12/2026 (Drive) : pas des plantages, donc pas relevés comme tels :
        # - 0xC000026B : Windows s'éteignait ou fermait la session (« après 0 s de marche ») ;
        # - code 1 juste après « s'arrête de lui-même » : relance voulue (micro perdu), le gardien relance Jarvis.
        motif = "inattendu"
        if code == "3221226091":
            motif = "fermeture_windows"
        elif code == "1" and any("s'arrête de lui-même" in l for l in lignes[max(0, i - 15):i]):
            motif = "relance_volontaire"
        if motifs is not None:
            motifs.append(dict(motif=motif, code=code, apres_s=int(m.group(2))))
        if motif != "inattendu":
            continue
        avant = []
        # 07/12/2026 (PC e955ca, 25 arrêts 0xC0000005 sans cause visible) : le relevé de Python liste D'ABORD le fil qui
        # a planté (« Current thread 0x… ») puis les autres ; les 8 dernières lignes ne montraient que le fil principal.
        # On garde donc en priorité l'erreur et les lignes du fil fautif.
        fenetre = lignes[max(0, i - 120):i]
        for k, l in enumerate(fenetre):
            if re.match(r"\s*Current thread 0x", l):
                bloc = [l.strip()]
                for suite in fenetre[k + 1:k + 12]:
                    if not suite.strip().startswith("File "):
                        break
                    bloc.append(suite.strip())
                cause = [x.strip() for x in fenetre[max(0, k - 3):k] if re.search(r"fatal|exception", x, re.I)]
                # seul le nom du fichier du programme est gardé (jarvis_systeme.py, vosk\__init__.py…), jamais le dossier
                avant = [anonymiser(re.sub(r'File "[^"]*?([^"\\/]+[\\/][^"\\/]+)"', r'File "\1"', x), 120)
                         for x in (cause + bloc)[:10]]
                break
        if avant:
            arrets.append({"code": code, "apres_s": int(m.group(2)),
                           "explication": _CODES_ARRET.get(code, "code inconnu") + f", après {m.group(2)} s de marche",
                           "avant": avant})
            continue
        for precedente in reversed(lignes[max(0, i - 60):i]):
            precedente = precedente.strip()
            if not precedente or precedente.startswith("[gardien") or _LIGNE_PERSONNELLE.match(precedente):
                continue
            avant.append(anonymiser(precedente, 120))
            if len(avant) == 8:
                break
        arrets.append({"code": code, "apres_s": int(m.group(2)),
                       "explication": _CODES_ARRET.get(code, "code inconnu") + f", après {m.group(2)} s de marche",
                       "avant": list(reversed(avant))})
    return arrets


# ---------- Le PC, les réglages, les appareils ----------

def _windows():
    try:
        v = sys.getwindowsversion()
        return f"Windows {'11' if v.build >= 22000 else '10'} (build {v.build})"
    except Exception:
        return platform.platform()[:40]


def _version_jarvis():
    try:
        import jarvis_maj
        return jarvis_maj.version_actuelle()
    except Exception:
        return "?"


def _nom_complet_micro(sd):
    """Le nom du micro par défaut en entier : Windows coupe les anciens noms à 31 lettres (« Réseau de microphones
    (Realtek( ») ; le même micro vu par WASAPI porte son nom complet."""
    court = sd.query_devices(kind="input")["name"]
    try:
        wasapi = next(i for i, h in enumerate(sd.query_hostapis()) if "WASAPI" in h["name"])
        for d in sd.query_devices():
            if (d["hostapi"] == wasapi and d["max_input_channels"] > 0 and len(d["name"]) > len(court)
                    and d["name"].startswith(court)):
                return d["name"]
    except Exception:
        pass
    return court


def _materiel():
    m = {"windows": _windows(), "python": platform.python_version()}
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            m["processeur"] = " ".join(str(winreg.QueryValueEx(k, "ProcessorNameString")[0]).split())[:80]
    except Exception:
        pass
    try:
        import ctypes

        class Memoire(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
        mem = Memoire()
        mem.dwLength = ctypes.sizeof(Memoire)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem))
        m["memoire_go"] = round(mem.ullTotalPhys / 2 ** 30, 1)
    except Exception:
        pass
    try:
        import sounddevice as sd
        m["micro"] = anonymiser(_nom_complet_micro(sd), 80)
    except Exception:
        pass
    try:                                            # cœurs et fils de calcul (pour comprendre les lenteurs)
        m["fils_de_calcul"] = os.cpu_count()
        import psutil
        m["coeurs"] = psutil.cpu_count(logical=False)
    except Exception:
        pass
    try:
        cartes = _cartes_graphiques()
        if cartes:
            m["cartes_graphiques"] = cartes
    except Exception:
        pass
    try:                                            # le disque où Jarvis est installé : taille et place libre
        import shutil
        disque = shutil.disk_usage(os.path.splitdrive(jarvis_config.chemin("x"))[0] + os.sep)
        m["disque_go"], m["disque_libre_go"] = round(disque.total / 2 ** 30), round(disque.free / 2 ** 30)
    except Exception:
        pass
    try:                                            # l'écran tel que Jarvis le voit : taille, échelle de Windows, nombre d'écrans
        import ctypes
        u = ctypes.windll.user32
        ecran = {"largeur": u.GetSystemMetrics(0), "hauteur": u.GetSystemMetrics(1), "ecrans": u.GetSystemMetrics(80)}
        try:
            ecran["echelle_pct"] = round(u.GetDpiForSystem() * 100 / 96)
        except Exception:
            pass
        m["ecran"] = ecran
    except Exception:
        pass
    try:                                            # portable (il a une batterie) ou PC fixe
        import ctypes

        class Alimentation(ctypes.Structure):
            _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                        ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                        ("BatteryLifeTime", ctypes.c_ulong), ("BatteryFullLifeTime", ctypes.c_ulong)]
        etat = Alimentation()
        if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(etat)) and etat.BatteryFlag != 255:
            m["portable"] = not (etat.BatteryFlag & 128)        # 128 : pas de batterie
    except Exception:
        pass
    try:                                            # Git Bash : sans lui, Claude ne peut lancer aucune commande
        m["git_bash"] = _git_bash_installe()
    except Exception:
        pass
    return m


def _git_bash_installe():
    """True si Git Bash (que Claude Code exige sous Windows pour lancer des commandes) est trouvable, False sinon.
    On regarde seulement si le programme existe : rien n'est lancé."""
    import shutil
    chemins = [os.environ.get("CLAUDE_CODE_GIT_BASH_PATH") or ""]
    for racine in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
                   os.path.join(os.environ.get("LOCALAPPDATA") or "", "Programs")):
        if racine:
            chemins += [os.path.join(racine, "Git", "bin", "bash.exe"), os.path.join(racine, "Git", "usr", "bin", "bash.exe")]
    if any(c and os.path.isfile(c) for c in chemins):
        return True
    git = shutil.which("git")
    return bool(git and os.path.isfile(os.path.join(os.path.dirname(os.path.dirname(git)), "bin", "bash.exe")))


def _cartes_graphiques():
    """[{"nom": ..., "memoire_go": ...}] des cartes graphiques, lues dans le registre de Windows (sans rien lancer).
    Les écrans virtuels (bureau à distance, affichage de base) ne comptent pas."""
    import winreg
    classe = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    cartes = []
    for i in range(10):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, classe + "\\%04d" % i) as k:
                nom = " ".join(str(winreg.QueryValueEx(k, "DriverDesc")[0]).split())[:80]
                memoire = None
                for valeur_nom in ("HardwareInformation.qwMemorySize", "HardwareInformation.MemorySize"):
                    try:
                        brut = winreg.QueryValueEx(k, valeur_nom)[0]
                        octets = int.from_bytes(brut, "little") if isinstance(brut, bytes) else int(brut)
                        if octets > 0:
                            memoire = round(octets / 2 ** 30, 1)
                            break
                    except (OSError, ValueError, TypeError):
                        continue
        except OSError:
            continue
        if not nom or re.search(r"basic display|remote|virtual|mirror|indirect|parsec|citrix|vnc", nom, re.I):
            continue
        if nom not in [c["nom"] for c in cartes]:
            cartes.append({"nom": nom, "memoire_go": memoire} if memoire else {"nom": nom})
    return cartes


def _existe(*morceaux):
    return os.path.exists(jarvis_config.chemin(*morceaux))


def _compte_json(*morceaux):
    try:
        with open(jarvis_config.chemin(*morceaux), encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            for cle in ("teles", "appareils", "tablettes", "profils"):
                if isinstance(d.get(cle), (dict, list)):
                    return len(d[cle])
            return len(d)
        return len(d) if isinstance(d, list) else 1
    except (OSError, ValueError):
        return 0


def _claude_installe():
    """Claude est-il installé ? Le même test que Jarvis (~\\.local\\bin\\claude.exe) : seul ce Claude-là lui sert."""
    try:
        import jarvis_claude_reglages
        return bool(jarvis_claude_reglages.installe())
    except Exception:
        return os.path.exists(os.path.expanduser(r"~\.local\bin\claude.exe"))


def _reglages():
    """Les réglages faits ou jamais faits (oui / non, rien de leur contenu)."""
    import shutil
    voix = 0
    try:
        for nom in os.listdir(jarvis_config.chemin("profils")):
            voix += os.path.exists(jarvis_config.chemin("profils", nom, "voix.json"))
    except OSError:
        pass
    return {"prenom": bool(jarvis_config.PRENOM), "ville": _existe("ville.txt"),
            "claude": _claude_installe(), "profils": _compte_json("profils.json"), "voix_apprises": voix,
            "modele_voix": _existe("vosk-model-spk-0.4"),
            "mode_nuit_auto": bool(jarvis_config.HEURES_NUIT), "point_du_jour": bool(jarvis_config.SUJETS),
            "couleurs_choisies": _existe("apparence.json"), "reglages_modifies": _existe("preferences.json"),
            "assistants": _assistants_branches(), "ia_locales": _ia_locales(), "compte_claude": _compte_claude()}


_COMPTE_CLAUDE = {"absent": "absent", "deconnecte": "pas relié", "sans_abonnement": "compte gratuit",
                  "ok": "abonnement OK", "": "inconnu"}


def _compte_claude():
    """1.82 : l'état du compte Claude, en un mot (absent, pas relié, compte gratuit, abonnement OK, inconnu).
    Rien du compte lui-même (ni adresse, ni nom). Utilise la vérification déjà faite par Jarvis (gardée 5 minutes)."""
    try:
        import sys
        jc = sys.modules.get("jarvis_claude")
        if jc is None:
            return "absent" if not _claude_installe() else "inconnu"
        return _COMPTE_CLAUDE.get(jc.etat_compte_claude(), "inconnu")
    except Exception:
        return "inconnu"


# 2.05 : quelle IA tourne sur le PC (programme reconnu à son port habituel, modèle) : pour pouvoir aider l'utilisateur.
# Ni adresse ni clé ne sont envoyées.
_PORTS_IA_LOCALE = {11434: "Ollama", 1234: "LM Studio", 1337: "Jan", 4891: "GPT4All", 8080: "LocalAI ou llama.cpp",
                    5001: "KoboldCpp", 5000: "text-generation-webui", 8000: "vLLM ou llama-cpp-python", 3928: "Jan (Nitro)"}


def _ia_locales():
    """[{programme, modele, port, actif}] pour chaque IA branchée qui tourne sur ce PC ; [] s'il n'y en a pas."""
    try:
        import jarvis_assistants as ja
        sortie = []
        for c in ja.charger().get("comptes", []):
            if not (c.get("fournisseur") == "ollama" or ja.sur_ce_pc(c)):
                continue
            m = re.search(r":(\d{2,5})(?:/|$)", str(c.get("adresse") or ""))
            port = int(m.group(1)) if m else (11434 if c.get("fournisseur") == "ollama" else 0)
            programme = "Ollama" if c.get("fournisseur") == "ollama" else _PORTS_IA_LOCALE.get(port, "autre programme")
            sortie.append({"programme": programme, "modele": str(c.get("modele") or "")[:60], "port": port,
                           "actif": bool(c.get("actif", True))})
        return sortie[:5]
    except Exception:
        return []


def _assistants_branches():
    """Les assistants de secours branchés (le nom du service seulement : « gemini », « ollama »...), jamais une clé."""
    try:
        import jarvis_assistants as ja
        noms = set()
        for c in ja.charger().get("comptes", []):
            f = str(c.get("fournisseur") or "?")
            # 1.86 : une IA sur le PC branchée autrement qu'avec Ollama (LM Studio… par « Autre service ») : « locale »
            noms.add("ollama" if f == "ollama" else ("locale" if ja.sur_ce_pc(c) else f))
        return sorted(noms)
    except Exception:
        return []


def _appareils():
    """Les appareils associés à Jarvis (combien, jamais leur nom)."""
    def range_(cible):                 # identifiant rangé dans Windows ? (seulement oui ou non, rien n'est lu d'autre)
        try:
            import jarvis_mails
            return jarvis_mails.identifiants(cible) is not None
        except Exception:
            return False
    tablettes = 0
    try:
        with open(jarvis_config.chemin("tablette.json"), encoding="utf-8") as f:
            tablettes = len(json.load(f).get("sessions") or {})
    except (OSError, ValueError, AttributeError):
        pass
    try:
        ps5 = any(n.lower().startswith("ps5") for n in os.listdir(jarvis_config.chemin("tele")))
    except OSError:
        ps5 = False
    return {"teles": _compte_json("tele", "teles.json"), "tablettes": tablettes, "ps5": ps5,
            "apple_tv": range_("Jarvis-AppleTV-Companion"), "freebox": range_("Jarvis-Freebox"),
            "mails": range_("Jarvis-Mails"), "agenda": range_("Jarvis-Agenda"), "cameras": _existe("cameras.json")}


def _micro():
    """Le niveau du micro : bruit de fond (médiane) et sons forts (95 %), entre 0 et 1."""
    if len(_niveaux_micro) < 20:
        return {}
    v = sorted(_niveaux_micro)
    return {"bruit_de_fond": round(statistics.median(v), 4), "sons_forts": round(v[int(len(v) * 0.95)], 4),
            "mesures": len(v)}


PRESENCE_S = 120                   # quelqu'un a touché le clavier ou la souris dans les 2 dernières minutes


def secondes_sans_clavier():
    """Secondes depuis le dernier appui sur le clavier ou la souris (lu dans Windows, rien n'est simulé ni gardé)."""
    try:
        import ctypes
        from ctypes import wintypes

        class _Info(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]
        info = _Info()
        info.cbSize = ctypes.sizeof(info)
        if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            return max(0.0, ((ctypes.windll.kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 1000.0)
    except Exception:
        pass
    return 0.0                          # on ne sait pas : on fait comme si quelqu'un était là


def _nom_micro_court():
    """« « nom du micro » » pour les phrases, ou « » s'il est trop long ou introuvable."""
    try:
        import sounddevice as sd
        nom = str(_nom_complet_micro(sd)).strip()
        return f" « {nom} »" if 0 < len(nom) <= 40 else ""
    except Exception:
        return ""


def _texte_alerte(cause, nom):
    try:
        import jarvis_personnalite
        vous = bool(jarvis_personnalite.vouvoiement())
    except Exception:
        vous = False
    ecris = "écrivez-moi (Ctrl + Alt + J)" if vous else "écris-moi (Ctrl + Alt + J)"
    ton = "votre" if vous else "ton"
    if cause == "muet":
        return (f"Je n'entends aucun son de {ton} micro{nom}. Vérifiez qu'il est branché et pas coupé. " if vous else
                f"Je n'entends aucun son de {ton} micro{nom}. Vérifie qu'il est branché et pas coupé. ") + \
               f"Pour en choisir un autre : Paramètres de Windows, Son, Entrée. Ou {ecris} : « change de micro »."
    if cause == "faible":
        return (f"Le son de {ton} micro{nom} est presque nul depuis plus de deux heures : il est peut-être réglé trop bas, ou ce "
                f"n'est pas le bon. Pour le changer : Paramètres de Windows, Son, Entrée. Ou {ecris} : « change de micro ».")
    if vous:
        return ("J'entends des paroles, mais je n'arrive pas à reconnaître le mot Jarvis. Rapprochez-vous du micro et dites "
                f"Jarvis distinctement. Si ce n'est pas le bon micro, {ecris} : « change de micro ».")
    return ("J'entends des paroles, mais je n'arrive pas à reconnaître le mot Jarvis. Rapproche-toi du micro et dis "
            f"Jarvis distinctement. Si ce n'est pas le bon micro, {ecris} : « change de micro ».")


def alerte_micro():
    """(identifiant, texte) si la session montre un micro muet, presque muet, ou un « Jarvis » jamais reconnu, sinon None.
    L'identifiant change chaque jour : une alerte au plus par jour et par cause. Seulement quand quelqu'un utilise le PC
    (sinon personne ne la verrait), et jamais quand le micro est coupé exprès (ce temps-là ne compte pas)."""
    with _verrou:
        s = dict(_session)
    jour = time.strftime("%Y-%m-%d")
    if s["jarvis"] > 0:
        return None
    if s["ecoute_s"] >= SESSION_MUET_S and s["niveau_max"] < SEUIL_MICRO_MUET:
        cause = "muet"
    elif s["ecoute_s"] >= SESSION_FAIBLE_S and s["niveau_max"] < SEUIL_MICRO_FAIBLE and s["phrase"] == 0:
        cause = "faible"
    elif s["phrase"] >= SESSION_PHRASES and s["ecoute_s"] >= SESSION_PHRASES_S:
        cause = "jarvis"
    else:
        return None
    if secondes_sans_clavier() > PRESENCE_S:
        return None
    return ("alerte-micro-" + cause + "-" + jour, _texte_alerte(cause, _nom_micro_court()))


def _prevenir_micro():
    try:
        alerte = alerte_micro()
        if alerte:
            import jarvis_annonces
            jarvis_annonces.signaler_local(*alerte)
    except Exception:
        pass


def _suivre_micro():
    while True:
        time.sleep(30)
        _prevenir_micro()
        try:
            jc = sys.modules.get("jarvis_claude")
            if jc is not None and not getattr(jc, "micro_coupe", False):
                _niveaux_micro.append(float(getattr(jc, "niveau_micro", 0.0)))
        except Exception:
            pass


# ---------- Écoute : le micro capte-t-il du son, « Jarvis » est-il reconnu ? ----------
# Des PC installés n'ont jamais rien demandé à Jarvis : micro muet, micro absent, « Jarvis » jamais reconnu, ou
# personne devant ? Ces compteurs le disent. Ce sont des durées, des nombres et un niveau sonore : jamais un mot.

SEUIL_MICRO_MUET = 0.002            # le niveau ne dépasse jamais cela : le micro n'envoie que du silence
SEUIL_SON_ECOUTE = 0.02             # niveau à partir duquel il y a vraiment du son dans la pièce (voix, bruit)
INTERVALLE_ECOUTE = 3600            # les compteurs rejoignent le journal toutes les heures
RAPPORT_ECOUTE_APRES = 24 * 3600    # rien d'autre à signaler : un bilan d'écoute par jour au plus
_CLES_ECOUTE = ("ecoute_s", "coupe_s", "son_s", "phrase", "jarvis", "presque_jarvis", "sans_micro",
                "int_blocs", "int_sautes", "int_silences", "int_ms", "int_coupees",   # 1.76 : écoute pendant que Jarvis parle
                "voix_nb", "voix_ms", "voix_prete_ms", "exec_nb", "exec_ms")          # 2.24 (B12) : première voix, actions de l'IA
_ecoute = {"niveau_max": 0.0, "depuis": time.time()}
# Compteurs de la session en cours (jamais remis à zéro par l'envoi horaire) : ils servent seulement à prévenir
# la personne sur son propre PC, une fois, que son micro ou son « Jarvis » pose problème. Rien n'est envoyé.
_session = {"ecoute_s": 0.0, "niveau_max": 0.0, "phrase": 0, "jarvis": 0}
SESSION_MUET_S = 20 * 60            # micro muet pendant 20 min d'écoute
SEUIL_MICRO_FAIBLE = 0.01           # jamais plus fort que cela en 2 heures, PC utilisé : micro trop bas ou mauvais micro
SESSION_FAIBLE_S = 2 * 3600         # (un micro qui marche entend au moins le clavier : 0,1 et plus dans les rapports)
SESSION_PHRASES = 40                # 40 phrases entendues...
SESSION_PHRASES_S = 10 * 60         # ...pendant au moins 10 min d'écoute, sans jamais « Jarvis »


def ecoute_bloc(secondes, niveau, coupe=False):
    """Un morceau de son reçu du micro pendant la veille (appelé dix fois par seconde : doit rester très léger)."""
    with _verrou:
        if coupe:
            _ecoute["coupe_s"] = _ecoute.get("coupe_s", 0.0) + secondes
            return
        _ecoute["ecoute_s"] = _ecoute.get("ecoute_s", 0.0) + secondes
        _session["ecoute_s"] += secondes
        if niveau > _session["niveau_max"]:
            _session["niveau_max"] = niveau
        if niveau >= SEUIL_SON_ECOUTE:
            _ecoute["son_s"] = _ecoute.get("son_s", 0.0) + secondes
        if niveau > _ecoute["niveau_max"]:
            _ecoute["niveau_max"] = niveau


def ecoute(quoi, nombre=1):
    """Compte : "phrase" (des paroles reconnues), "jarvis" (réveil), "presque_jarvis" (un mot proche de « Jarvis »
    que la vérification n'a pas confirmé), "sans_micro" (aucun micro trouvé)."""
    if quoi in _CLES_ECOUTE:
        with _verrou:
            _ecoute[quoi] = _ecoute.get(quoi, 0) + nombre
            if quoi in _session:
                _session[quoi] += nombre


def _vider_ecoute(force=False):
    """Passe les compteurs dans le journal (un événement « ecoute »), toutes les heures."""
    with _verrou:
        if not force and time.time() - _ecoute["depuis"] < INTERVALLE_ECOUTE:
            return False
        infos = {k: (round(_ecoute[k]) if k.endswith("_s") else int(_ecoute[k])) for k in _CLES_ECOUTE if _ecoute.get(k)}
        niveau_max = round(float(_ecoute["niveau_max"]), 4)
        pertes = {k: _ecoute["perte_" + k] for k in _PHASES_PERTE if _ecoute.get("perte_" + k)}
        incidents = list(_ecoute.get("incidents_audio", ()))
        ecartes = _ecoute.get("incidents_audio_ecartes", 0)
        _ecoute.clear()
        _ecoute.update(niveau_max=0.0, depuis=time.time())
    if incidents and _diagnostic_complet():
        infos["incidents_audio"] = incidents
        if ecartes:
            infos["incidents_audio_ecartes"] = ecartes
    if pertes and _diagnostic_complet():
        infos["pertes_capture"] = pertes
    if not infos:
        return False                # Jarvis n'a pas écouté du tout pendant cette heure : rien à dire
    noter("ecoute", niveau_max=niveau_max, **infos)
    return True


def _bilan_interruption(c):
    """L'écoute pendant que Jarvis parle (1.76) : que des nombres. « ms_par_bloc » au-dessus de 100 : le PC ne suit pas
    (un bloc dure 0,1 s) ; « sons_sautes » : de la vraie parole jetée faute de temps ; « coupures » : interruptions réussies."""
    blocs = c["int_blocs"]
    if not blocs:
        return {}
    return {"interruption": {"blocs_examines": int(blocs), "ms_par_bloc": round(c["int_ms"] / blocs, 1),
                             "silences_retires": int(c["int_silences"]), "sons_sautes": int(c["int_sautes"]),
                             "coupures": int(c["int_coupees"])}}


def _bilan_delais(c):
    """2.24 (B12) : moyennes, en millisecondes : le premier son après la fin de l'écoute, et après la réponse prête ;
    puis les actions demandées par l'IA. Que des nombres."""
    bilan = {}
    if c["voix_nb"]:
        bilan["premiere_voix"] = {"reponses": int(c["voix_nb"]), "moyenne_ms": round(c["voix_ms"] / c["voix_nb"]),
                                  "apres_reponse_ms": round(c["voix_prete_ms"] / c["voix_nb"])}
    if c["exec_nb"]:
        bilan["execution_ia"] = {"actions": int(c["exec_nb"]), "moyenne_ms": round(c["exec_ms"] / c["exec_nb"])}
    return bilan


def _bilan_ecoute(evenements):
    """Le bloc « ecoute » du rapport : les compteurs additionnés, et un verdict lisible d'un coup d'œil."""
    if not evenements:
        return {}
    c = collections.Counter()
    niveau_max = 0.0
    for e in evenements:
        for k in _CLES_ECOUTE:
            try:
                c[k] += float(e.get(k) or 0)
            except (TypeError, ValueError):
                pass
        try:
            niveau_max = max(niveau_max, float(e.get("niveau_max") or 0))
        except (TypeError, ValueError):
            pass
    if c["jarvis"] > 0:
        etat = "« Jarvis » détecté"
    elif c["ecoute_s"] < 60 and c["sans_micro"] > 0:
        etat = "aucun micro trouvé"
    elif c["ecoute_s"] < 60 and c["coupe_s"] >= 60:
        etat = "micro coupé dans Jarvis"
    elif c["ecoute_s"] < 60:
        etat = "presque pas d'écoute"
    elif niveau_max < SEUIL_MICRO_MUET:
        etat = "micro muet : aucun son reçu"
    elif c["phrase"] == 0 and c["presque_jarvis"] == 0:
        etat = "du son, mais aucune parole reconnue" if c["son_s"] >= 5 else "micro en marche, personne n'a parlé"
    elif c["presque_jarvis"] > 0:
        etat = "des paroles, « Jarvis » presque entendu mais jamais confirmé"
    else:
        etat = "des paroles, mais jamais « Jarvis »"
    return {"etat": etat, "periodes": len(evenements),
            "ecoute_h": round(c["ecoute_s"] / 3600, 2), "micro_coupe_h": round(c["coupe_s"] / 3600, 2),
            "avec_son_min": round(c["son_s"] / 60, 1), "niveau_max": round(niveau_max, 4),
            "phrases_entendues": int(c["phrase"]), "jarvis_detecte": int(c["jarvis"]),
            "jarvis_presque": int(c["presque_jarvis"]), "sans_micro": int(c["sans_micro"]), **_bilan_interruption(c),
            **_bilan_delais(c)}


# ---------- Construction et envoi ----------

def _mediane(valeurs):
    return round(statistics.median(valeurs), 2) if valeurs else None


def _bilan_voix(evenements):
    """« Apprends ma voix » et la reconnaissance des voix : des nombres seulement (jamais une voix, une empreinte
    ni un prénom). Sert à savoir si la fonction est découverte, si l'apprentissage marche et si la voix est bien reconnue."""
    if not evenements:
        return {}
    par = collections.defaultdict(list)
    for e in evenements:
        par[e.get("quoi")].append(e)
    nombres = lambda liste, cle: [e.get(cle) for e in liste if isinstance(e.get(cle), (int, float))]
    debuts, fins, ident = par["apprentissage_debut"], par["apprentissage_fin"], par["identification"]
    verif, seule = par["verification"], par["mesure_seule"]
    return {
        "compteurs": {k: len(v) for k, v in par.items() if v},
        "astuces_dites": len(par["astuce"]),
        "apprentissages": {"commences": len(debuts), "depuis_astuce": sum(1 for e in debuts if e.get("depuis_astuce")),
                           "deja_apprise": sum(1 for e in debuts if e.get("deja_apprise")),
                           "resultats": dict(collections.Counter(e.get("resultat") for e in fins)),
                           "phrases_retenues": nombres(fins, "phrases")[-20:], "essais": nombres(fins, "essais")[-20:]},
        "reconnaissance": {"resultats": dict(collections.Counter(e.get("resultat") for e in ident)),
                           "distance_mediane": _mediane(nombres(ident, "distance")),
                           "marge_mediane": _mediane(nombres(ident, "marge")),
                           "changements_de_profil": len(par["changement_profil"]),
                           "changements_confirmes": len(par["changement_confirme"]), "corrections": len(par["correction"]),
                           "echantillons_auto": len(par["echantillon_auto"])},
        "verifications": {"nombre": len(verif), "justes": sum(1 for e in verif if e.get("juste")),
                          "confondues": sum(1 for e in verif if e.get("confondue")),
                          "distances": nombres(verif, "distance")[-30:], "marges": nombres(verif, "marge")[-30:]},
        "une_seule_voix": {"mesures": len(seule), "reconnue": sum(1 for e in seule if e.get("reconnue")),
                           "distances": nombres(seule, "distance")[-40:]},
    }


def _grouper_erreurs(liste, maximum=40):
    """Les erreurs identiques (même source, type, message, endroit, version) sont regroupées avec un compteur :
    une même erreur répétée 40 fois ne cache plus les autres, et le rapport reste léger."""
    groupes = {}
    for e in liste:
        cle = tuple(json.dumps(e.get(k), ensure_ascii=False, sort_keys=True)
                    for k in ("source", "type", "message", "ou", "version"))
        g = groupes.get(cle)
        if g is None:
            g = groupes[cle] = {k: e.get(k) for k in ("source", "type", "message", "ou", "version")}
            g["nombre"] = 0
        g["nombre"] += 1
        g["derniere_fois"] = e.get("t")
    return list(groupes.values())[-maximum:]


def _erreurs_a_plat(groupes, maximum=40):
    """Les erreurs au format que lit le dépôt Google (une ligne par erreur, 40 au plus : son résumé du lundi les
    compte une à une). On prend tour à tour une erreur de chaque sorte : une erreur répétée ne cache plus les autres.
    Les compteurs exacts sont dans « erreurs_groupees »."""
    restes = [dict(g) for g in groupes]
    plat = []
    while len(plat) < maximum and any(g["nombre"] > 0 for g in restes):
        for g in restes:
            if g["nombre"] > 0 and len(plat) < maximum:
                plat.append({k: g.get(k) for k in ("source", "type", "message", "ou")})
                g["nombre"] -= 1
    return plat


_PHASES_PERTE = ("demarrage", "reconnaissance", "veille")


def _diagnostic_complet():
    try:
        if niveau() != "complet":
            return False
        import jarvis_enfant, jarvis_extras
        return not jarvis_extras.invite() and not jarvis_enfant.actif()
    except Exception:
        return False


def _incident_audio_valide(d):
    # Aucun nom, chemin, identifiant matériel, message d'erreur ni extrait sonore.
    return (type(d) is dict and d.get("type") in ("debordement", "absence", "refus", "retour", "reprise", "zero", "file", "sortie")
            and d.get("phase") in _PHASES_PERTE
            and set(d) <= {"type", "phase", "heure_ms", "index", "portaudio", "intervalle_ms", "veille_ms", "niveau_pct"}
            and all(type(v) is int and -10000 <= v < 10**13 for k, v in d.items() if k not in ("type", "phase")))


def incident_audio(**mesures):
    if _incident_audio_valide(mesures) and _diagnostic_complet():
        with _verrou:
            file = _ecoute.setdefault("incidents_audio", collections.deque(maxlen=128))
            if len(file) == file.maxlen:
                _ecoute["incidents_audio_ecartes"] = _ecoute.get("incidents_audio_ecartes", 0) + 1
            file.append(mesures)


def perte_capture(phase, nombre):
    # Hors rappel du micro. Pas d'écriture sur disque par incident.
    if phase in _PHASES_PERTE and type(nombre) is int and nombre > 0 and _diagnostic_complet():
        with _verrou:
            cle = "perte_" + phase
            _ecoute[cle] = _ecoute.get(cle, 0) + nombre


def arret_principal(exc, phase):
    """Exception interceptée par main. Jamais de texte d'erreur ni de chemin."""
    if not _diagnostic_complet():
        return
    classe = type(exc)
    genre = classe.__name__ if classe.__module__ == "builtins" else "Exception"
    tb = exc.__traceback__
    ligne = None
    while tb:
        if tb.tb_frame.f_globals.get("__name__") in ("jarvis_claude", "__main__") and os.path.basename(tb.tb_frame.f_code.co_filename) == "jarvis_claude.py":
            ligne = tb.tb_lineno
        tb = tb.tb_next
    noter("arret_principal", **_instantane(True), classe=genre, ligne=ligne, phase=phase if phase in _PHASES_PERTE else "autre")


def _delais_moteurs(reponses):
    """Mesures du lot uniquement. Une réponse sans erreur ne prouve pas une action réussie."""
    import math
    groupes = collections.defaultdict(list)
    for e in reponses:
        nom = e.get("par")
        groupes[nom if nom in ("local", "claude", "gemini", "atelier", "locale", "secours", "wikipedia") else "autres"].append(e)
    bilan = {}
    for nom, lot in groupes.items():
        temps = sorted(v for v in (e.get("duree_s") for e in lot)
                       if type(v) in (float, int) and 0 <= v < 86400 and math.isfinite(v))
        bilan[nom] = {"reponses": len(lot), "erreurs": sum(bool(e.get("erreur")) for e in lot),
                      "mesures": len(temps), "mediane_s": _mediane(temps),
                      "max_s": temps[-1] if temps else None,
                      "p95_s": temps[math.ceil(.95 * len(temps)) - 1] if len(temps) >= 20 else None}
    return bilan


# Marge pour la sérialisation et les versions antérieures du dépôt.
_BUDGET_RAPPORT = 1984 * 1024
_BUDGET_ANCIEN = 380 * 1024


_ETAPES = ("avant", "commandes", "agenda", "notes", "compte", "claude", "rattrapage", "assistants", "wikipedia", "transcription",
           "ecoute", "fin_phrase", "reprise", "veille")           # 2.24 (B12)
_SONDES = ("cpu_jarvis_pct", "cpu_pc_pct", "ram_pc_pct", "gpu_pct", "gpu_c", "capteur_max_c", "cpu_jarvis_s", "ram_jarvis_mio",
           "fils", "avant_cpu_pct", "avant_ram_pct", "avant_age_s", "age_affichage_s", "attente_s", "blocs_perdus")
_CODES = {
    "interface": ("exception", "retard", "erreur"),
    "ecoute_occupee": ("retard",),
    "interruption": ("perte_sans_coupure",),
    "fenetre": ("confirme", "non_constate", "inconnu"),
    "maison": ("confirme", "non_confirme", "erreur"),
    "association": ("tv_injoignable", "tv_code", "tv_fermee", "tv_erreur", "apple_code", "apple_erreur", "maison_erreur"),
    "mode_leger": ("normal", "processeur", "memoire", "lenteur"),
}
_avant = {}
_capteur = {}


def _charge():
    m = getattr(sys.modules.get("jarvis_systeme"), "mesures", {})
    valeurs = {}
    if m.get("pret"):
        for cle, nom in (("cpu", "cpu_pc_pct"), ("ram", "ram_pc_pct"), ("gpu", "gpu_pct"), ("temp", "gpu_c")):
            v = m.get(cle)
            if type(v) in (float, int) and 0 <= v <= (150 if cle == "temp" else 100):
                valeurs[nom] = round(v, 1)
    if 0 <= time.monotonic() - _capteur.get("t", -1000) < 120:
        valeurs["capteur_max_c"] = _capteur["valeur"]
    return valeurs


def debut_mesure():
    _avant.clear()
    if _diagnostic_complet():
        mesures = _charge()
        _avant.update(t=time.monotonic(), cpu_debut=time.process_time(), avant_cpu_pct=mesures.get("cpu_pc_pct"), avant_ram_pct=mesures.get("ram_pc_pct"))


def _instantane(piles=False):
    d = _charge()
    try:
        # Uniquement sur incident, jamais d'attente pour mesurer un pourcentage.
        import psutil
        p = psutil.Process()
        d.update(ram_jarvis_mio=round(p.memory_info().rss / 1048576, 1),
                 cpu_jarvis_s=round(sum(p.cpu_times()[:2]), 2), fils=p.num_threads())
    except Exception:
        pass
    if piles:
        try:
            points = collections.Counter()
            for cadre in sys._current_frames().values():
                for _ in range(24):
                    if cadre is None:
                        break
                    nom = os.path.basename(cadre.f_code.co_filename)
                    if nom != "jarvis_rapports.py" and re.fullmatch(r"jarvis_[a-z0-9_]{1,48}\.pyw?", nom):
                        points[f"{nom}:{cadre.f_lineno}"] += 1
                        break
                    cadre = cadre.f_back
            d["taches"] = dict(points.most_common(24))
        except Exception:
            pass
    return d


def diagnostic(famille, code, **mesures):
    try:
        if code not in _CODES.get(famille, ()) or not _diagnostic_complet():
            return
        d = _charge() if code in ("confirme", "normal") else _instantane(code == "retard")
        d.update({k: v for k, v in mesures.items() if k in _SONDES and type(v) in (int, float)})
        noter("diagnostic", famille=famille, code=code, **d)
    except Exception:
        pass


_debut_affichage = time.time()
_alerte_affichage = False


def verifier_affichage(maintenant):
    global _alerte_affichage
    if not _diagnostic_complet():
        return
    try:
        import jarvis_config
        dernier = os.path.getmtime(jarvis_config.chemin("battement.txt"))
    except OSError:
        return
    age = maintenant - dernier
    retard = dernier >= _debut_affichage and age >= 90
    if retard and not _alerte_affichage:
        diagnostic("interface", "retard", age_affichage_s=round(age))
    _alerte_affichage = retard


def _chronologie(ev):
    """Événements structurés, sans recopier de texte libre, chemins, sons ni identifiants."""
    lignes = []
    def nombre(x):
        return x if type(x) in (int, float) and 0 <= x < 10**12 else None
    for e in ev:
        genre = e.get("genre")
        if genre not in ("diagnostic", "reponse", "erreur", "faux_reveil", "incompris", "refaite", "annulation",
                         "ecoute", "blocage", "arret_principal", "sortie_gardien", "appareil_non_gere"):
            continue
        t = nombre(e.get("t"))
        if t is None:
            continue
        ligne = {"t": int(t), "genre": genre}
        ligne.update({k: nombre(e[k]) for k in _SONDES if k in e})
        if genre == "diagnostic":
            famille = e.get("famille")
            if not isinstance(famille, str) or e.get("code") not in _CODES.get(famille, ()):
                continue
            ligne.update(famille=famille, code=e["code"])
        if isinstance(e.get("taches"), dict):
            ligne["taches"] = {k: nombre(v) for k, v in e["taches"].items()
                               if re.fullmatch(r"jarvis_[a-z0-9_]{1,48}\.pyw?:\d{1,7}", k)}
        if genre == "reponse":
            ligne.update({k + "_ms": nombre(e[k + "_ms"]) for k in _ETAPES if k + "_ms" in e})
            if e.get("choix") in ("outil_local", "assistant_demande", "apres_commandes", "autre"):
                ligne["choix"] = e["choix"]
        if genre == "reponse":
            moteur = e.get("par")
            ligne["moteur"] = moteur if moteur in ("local", "atelier", "wikipedia") + PAR_IA else "autre"
            ligne["duree_s"] = nombre(e.get("duree_s"))
            ligne["erreur"] = bool(e.get("erreur"))
            ligne["origine"] = "tablette" if e.get("origine") == "tablette" else "pc"
        elif genre == "ecoute":
            ligne.update({k: nombre(e[k]) for k in _CLES_ECOUTE + ("niveau_max",) if k in e})
            ecartes = e.get("incidents_audio_ecartes")
            if type(ecartes) is int and 0 < ecartes < 10**12:
                ligne["incidents_audio_ecartes"] = ecartes
            incidents = e.get("incidents_audio")
            if type(incidents) is list:
                ligne["incidents_audio"] = [d for d in incidents[-128:] if _incident_audio_valide(d)]
            pertes = e.get("pertes_capture")
            if isinstance(pertes, dict):
                ligne.update({"pertes_" + k: nombre(pertes[k]) for k in _PHASES_PERTE if k in pertes})
        elif genre == "blocage":
            ligne["sans_battement_s"] = nombre(e.get("sans_battement_s"))
            if re.fullmatch(r"\d\d/\d\d \d\d:\d\d:\d\d", str(e.get("heure_incident"))):
                ligne["heure_incident"] = e["heure_incident"]
        elif genre == "sortie_gardien":
            if e.get("motif") in ("inattendu", "fermeture_windows", "relance_volontaire"):
                ligne["motif"] = e["motif"]
            if re.fullmatch(r"[0-9]{1,10}", str(e.get("code"))):
                ligne["code"] = int(e["code"])
            ligne["apres_s"] = nombre(e.get("apres_s"))
        elif genre == "erreur":
            source = e.get("source")
            ligne["source"] = source if source in ("claude", "gardien", "outil de Claude", "plantage",
                                                   "arrêt inattendu", "plantage (session précédente)") else "autre"
        elif genre == "refaite":
            ligne["apres_s"] = nombre(e.get("apres_s"))
        elif genre == "arret_principal":
            ligne["ligne"] = nombre(e.get("ligne"))
            ligne["phase"] = e["phase"] if e.get("phase") in _PHASES_PERTE else "autre"
        lignes.append({k: v for k, v in ligne.items() if v is not None})
    return lignes


def _ajuster_rapport(rapport, budget):
    """Conserver les bilans et les conversations en priorité, puis le contexte récent."""
    def taille(x):
        return len(json.dumps(x, ensure_ascii=False).encode("utf-8"))
    exces = taille(rapport) - budget
    if exces <= 0:
        return
    for cle in ("chronologie", "journal_fin", "conversations"):
        lignes = rapport.get(cle)
        if not lignes:
            continue
        n = 0
        while n < len(lignes) and exces > 0:
            exces -= taille(lignes[n]) + (2 if n + 1 < len(lignes) else 0)
            n += 1
        del lignes[:n]
        if exces <= 0:
            break


def construire_rapport():
    ignores = {}
    ev = _lire_journal(ignores)
    par_genre = collections.defaultdict(list)
    for e in ev:
        par_genre[e.get("genre")].append(e)
    reponses = par_genre["reponse"]
    local = [e["duree_s"] for e in reponses if e.get("par") == "local"]
    claude = [e["duree_s"] for e in reponses if e.get("par") == "claude"]
    gemini = [e["duree_s"] for e in reponses if e.get("par") == "gemini"]      # 1.80 : réponses données par Gemini
    lents = sorted(reponses, key=lambda e: -e.get("duree_s", 0))[:10]
    groupes_erreurs = _grouper_erreurs(par_genre["erreur"])
    rapport = {
        "genre": "rapport", "id": valeur("id"), **jarvis_compte.pour_envoi(), "niveau": niveau(), "testeur": valeur("testeur"),
        "version": _version_jarvis(), "windows": _windows(),
        "periode": {"debut": min((e["t"] for e in ev), default=None), "fin": max((e["t"] for e in ev), default=None)},
        "materiel": _materiel(), "reglages": _reglages(), "appareils": _appareils(), "micro": _micro(),
        "ecoute": _bilan_ecoute(par_genre["ecoute"]),
        "statistiques": {"demandes": len(reponses), "locales": len(local), "claude": len(claude), "gemini": len(gemini),
                         "en_erreur": sum(1 for e in reponses if e.get("erreur")),
                         "par_categorie": dict(collections.Counter(e.get("categorie") for e in reponses)),
                         "par_origine": dict(collections.Counter(e.get("origine", "pc") for e in reponses))},
        "temps": {"local_median_s": _mediane(local), "claude_median_s": _mediane(claude),
                  "claude_max_s": max(claude) if claude else None,
                  "plus_lents": [{k: e.get(k) for k in ("categorie", "par", "duree_s", "etape")} for e in lents]},
        "incompris": [{k: e.get(k) for k in ("texte", "raison")} for e in par_genre["incompris"][-80:]],
        "faux_reveils": {"nombre": len(par_genre["faux_reveil"]),
                         "causes": dict(collections.Counter(e.get("cause") for e in par_genre["faux_reveil"])),
                         "entendu": [e.get("entendu") for e in par_genre["faux_reveil"][-20:] if e.get("entendu")]},
        "refaites": [{k: e.get(k) for k in ("demande", "apres_s")} for e in par_genre["refaite"][-40:]],
        "annulations": [{k: e.get(k) for k in ("demande", "apres_s")} for e in par_genre["annulation"][-40:]],
        "demandes_claude": [{k: e.get(k) for k in ("demande", "categorie", "cause", "par") if e.get(k) is not None}
                            for e in par_genre["demande_claude"][-80:]],
        "demandes_claude_par_cause": dict(collections.Counter(e.get("cause", "inconnue") for e in par_genre["demande_claude"])),
        "erreurs": _erreurs_a_plat(groupes_erreurs),
        "erreurs_groupees": groupes_erreurs,
        "ateliers": [{k: e.get(k) for k in ("nom", "fin", "questions", "etoiles")} for e in par_genre["atelier"][-60:]],
        "voix": _bilan_voix(par_genre["voix"]),
        # appareils demandés que Jarvis ne pilote pas encore : leur type et le nombre de demandes, rien d'autre
        "appareils_non_geres": dict(collections.Counter(str(e.get("quoi")) for e in par_genre["appareil_non_gere"])),
        # 2.04 : tentatives bloquées par la sécurité : date, source, type et SORTE d'action. Jamais le contenu.
        "securite": {"nombre": len(par_genre["securite"]),
                     "par_type": dict(collections.Counter(str(e.get("type")) for e in par_genre["securite"])),
                     "details": [{k: e.get(k) for k in ("t", "source", "type", "action")} for e in par_genre["securite"][-60:]]},
    }
    rapport["versions"] = dict(collections.Counter(e.get("version") for e in ev if e.get("version")))
    try:
        rapport["contexte"] = _contexte()              # 1.85 : écran, réacteur, son, Obsidian, réglages changés
    except Exception as erreur:
        rapport["contexte"] = {"erreur": type(erreur).__name__}
    if niveau() == "complet":
        rapport["temps"]["moteurs"] = _delais_moteurs(reponses)
        if _diagnostic_complet():
            sorties = [e for e in par_genre["sortie_gardien"]
                       if e.get("motif") in ("inattendu", "fermeture_windows", "relance_volontaire")
                       and re.fullmatch(r"[0-9]{1,10}", str(e.get("code")))
                       and type(e.get("apres_s")) is int and type(e.get("t")) is int]
            if sorties:
                rapport["sorties_gardien"] = {
                    "motifs": dict(collections.Counter(e["motif"] for e in sorties)),
                    "derniers": [{k: e[k] for k in ("t", "motif", "code", "apres_s")} for e in sorties[-20:]]}
            rapport["blocages_gardien"] = len(par_genre["blocage"])
            incidents = par_genre["arret_principal"]
            rapport["arrets_principaux"] = {"nombre": len(incidents), "derniers": [
                {k: e.get(k) for k in ("t", "classe", "ligne", "phase")} for e in incidents[-8:]]}
            pertes = collections.Counter()
            ecartes = 0
            for e in par_genre["ecoute"]:
                n = e.get("incidents_audio_ecartes")
                if type(n) is int and 0 < n < 10**12:
                    ecartes += n
                detail = e.get("pertes_capture")
                if isinstance(detail, dict):
                    pertes.update({k: detail[k] for k in _PHASES_PERTE if type(detail.get(k)) is int and detail[k] > 0})
            if ecartes:
                rapport["ecoute"]["incidents_audio_ecartes"] = ecartes
            if pertes:
                rapport["ecoute"]["pertes_capture"] = dict(pertes)
        rapport["journal_fin"] = journal_pour_rapport(50)   # 1.85 : les 50 dernières lignes du journal, nettoyées
    try:                                           # P5 (08/12/2026) : l'écoute (Parakeet), des infos techniques seulement
        import jarvis_parakeet
        rapport["parakeet"] = jarvis_parakeet.bloc_rapport()     # (« ecoute » est déjà le bilan du micro, 1.68)
    except Exception as erreur:
        rapport["parakeet"] = {"erreur": type(erreur).__name__}
    if valeur("liens219") and niveau() in ("technique", "complet"):
        import jarvis_liaison
        rapport["discord219"] = jarvis_liaison.exporter(valeur("liens219"))
    if ignores:
        rapport["evenements_ignores"] = ignores           # trop nombreux : seuls les plus récents de leur sorte sont là
    if niveau() in ("complet", "technique"):
        conv = par_genre["conversation"]
        if niveau() != "complet":
            conv = [e for e in conv if e.get("restreinte")]
        rapport["conversations"] = marquer_suites(
            [{k: e.get(k) for k in ("t", "demande", "reponse", "par", "autre", "module", "duree_s", "mode", "son", "echec")
              if e.get(k) is not None} for e in (conv if _diagnostic_complet() else conv[-400:])])
        if niveau() == "complet":
            rapport["conversations_disponibles"] = len(conv)
            if _diagnostic_complet():
                rapport["chronologie"] = _chronologie(ev)
                rapport["evenements_disponibles"] = len(rapport["chronologie"])
        _ajuster_rapport(rapport, _BUDGET_RAPPORT if niveau() == "complet" else 300 * 1024)
    return rapport, len(ev)


_dernier_envoi = {"refus": False}       # le dépôt a-t-il répondu « non » (et pas seulement : pas de réseau) ?


def ouvrir_relais(requete, timeout):
    """En essai, seule une boucle locale explicite peut recevoir une requête, sans proxy ni redirection."""
    if not (os.environ.get("JARVIS_JOURNAL_ESSAI") or os.environ.get("JARVIS_DONNEES_ESSAI")):
        return urllib.request.urlopen(requete, timeout=timeout)
    if not re.fullmatch(r"127[.]0[.]0[.]1:[0-9]+|\[::1\]:[0-9]+", requete.host or "") or requete.type != "http":
        raise OSError("Relais extérieur ou neutralisé pendant un essai")

    class SansRedirection(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    local = urllib.request.build_opener(urllib.request.ProxyHandler({}), SansRedirection())
    return local.open(requete, timeout=timeout)


_audio_accepte = {"ok": None}             # 2.22 : la dernière réponse du dépôt sur l'audio (None : pas encore demandé)
_capacite_audio = threading.local()       # 2.20 : le dépôt vient-il d'annoncer qu'il reçoit l'audio des demandes ratées ?


def _envoyer(donnees):
    """Envoie au dépôt. Trois essais espacés, puis abandon. Renvoie True si c'est parti."""
    corps = json.dumps(donnees, ensure_ascii=False).encode("utf-8")
    _dernier_envoi["refus"] = False
    if DEPOT == "http://0.0.0.0:1/essai":
        return False
    for essai in range(ESSAIS):
        try:
            req = urllib.request.Request(DEPOT, data=corps, headers={"Content-Type": "application/json",
                                                                     "User-Agent": "Jarvis"})
            with ouvrir_relais(req, timeout=40) as r:
                reponse_ = json.loads(r.read().decode("utf-8", "replace") or "{}")
            if reponse_.get("ok"):
                if donnees.get("genre") == "rapport" and niveau() == "complet":
                    _capacite_audio.ok = donnees.get("niveau") == "complet" and reponse_.get("audio220_disponible") is True
                    _capacite_audio.long = _capacite_audio.ok and reponse_.get("audio224_max_s") == 20
                if reponse_.get("liaisons224") and donnees.get("genre") == "rapport":
                    try:
                        import jarvis_liaison
                        jarvis_liaison.noter_etats224(donnees, reponse_["liaisons224"])
                    except Exception as erreur:
                        print("(Suivi de liaison :", type(erreur).__name__, ")")
                if reponse_.get("chat"):           # 1.82 : le créateur a écrit à ce PC (même sans message de sa part)
                    try:
                        import jarvis_chat
                        threading.Thread(target=jarvis_chat.synchroniser, daemon=True, name="chat-signal").start()
                    except Exception as erreur:
                        print("(Tchat après le signal :", type(erreur).__name__, ")")
                return True
            if (reponse_.get("raison") == "trop gros" and donnees.get("genre") == "rapport"
                    and len(corps) > _BUDGET_ANCIEN and not donnees.get("format_reduit")):
                # Refus explicite avant stockage uniquement. Ne jamais doubler un envoi incertain.
                import copy
                reduit = copy.deepcopy(donnees)
                reduit["format_reduit"] = True
                _ajuster_rapport(reduit, _BUDGET_ANCIEN)
                if len(json.dumps(reduit, ensure_ascii=False).encode("utf-8")) <= _BUDGET_ANCIEN:
                    return _envoyer(reduit)
            print("(Rapports : envoi refusé :", reponse_.get("raison"), ")")
            _dernier_envoi["refus"] = True
            return False
        except Exception as e:
            if essai < ESSAIS - 1:
                time.sleep(0 if os.environ.get("JARVIS_JOURNAL_ESSAI") else 20 * (essai + 1))
            else:
                print("(Rapports : envoi abandonné après", ESSAIS, "essais :", type(e).__name__, ")")
    return False


def _signal():
    if not valeur("compteur", True) or _invite():
        return False
    signal = {"genre": "signal", "id": valeur("id"), **jarvis_compte.pour_envoi(), "version": _version_jarvis(), "windows": _windows(),
              "niveau": niveau() + (" + testeur" if valeur("testeur") else "")}
    signal["plantages"] = _plantages[0]       # 1.76 : un nombre, aucun texte d'erreur
    signal["micro_detecte"] = _micro_detecte()  # 1.76 : oui ou non, jamais le nom du micro
    try:                                   # P5 (08/12/2026) : l'état de Parakeet en quelques mots, pour TOUS les PC
        import jarvis_parakeet
        signal["ecoute"] = jarvis_parakeet.resume_court()
    except Exception:
        pass
    try:                                   # le type de matériel seulement : rien qui dise qui est la personne
        signal["materiel"] = materiel_du_compteur()
    except Exception:
        pass
    nom = str(valeur("etiquette") or "").strip()
    if nom:                                # un nom que l'utilisateur a donné lui-même à ce PC (« nomme ce PC … »)
        signal["nom"] = nom[:40]
    return _envoyer(signal)


def materiel_du_compteur():
    """Ce que le compteur anonyme dit du PC : processeur, cœurs, mémoire, carte graphique, portable ou fixe.
    Ni le nom du micro, ni le disque, ni aucun réglage : ceux-là restent réservés au rapport technique."""
    m = _materiel()
    resume = {cle: m[cle] for cle in ("processeur", "coeurs", "fils_de_calcul", "memoire_go", "portable") if cle in m}
    cartes = [c.get("nom") + (f" ({c['memoire_go']} Go)" if c.get("memoire_go") else "")
              for c in m.get("cartes_graphiques", []) if c.get("nom")]
    if cartes:
        resume["carte_graphique"] = " + ".join(cartes)[:120]
    return resume


_NOMMER = re.compile(r"^\W*(?:jarvis\W+)?(?:nomme|appelle|baptise)\s+ce\s+(?:pc|p\.c\.|ordinateur|ordi)\W+(.{2,60}?)\W*$", re.I)
_OUBLIER_NOM = re.compile(r"^\W*(?:jarvis\W+)?(?:oublie|efface|retire|enl[eè]ve|supprime)\s+le\s+nom\s+de\s+ce\s+"
                          r"(?:pc|ordinateur|ordi)\W*$", re.I)


def commande_nom_pc(brut):
    """« Nomme ce PC PC du salon » : un nom choisi par l'utilisateur, envoyé avec le compteur anonyme pour que le
    créateur de Jarvis reconnaisse ce PC (utile pour ses propres PC d'essai). « Oublie le nom de ce PC » l'enlève."""
    brut = (brut or "").replace("’", "'").strip()
    if _OUBLIER_NOM.match(brut):
        regler("etiquette", "")
        threading.Thread(target=_signal, daemon=True).start()
        return "C'est fait : ce PC n'a plus de nom dans mes rapports."
    m = _NOMMER.match(brut)
    if not m:
        return None
    nom = " ".join(m.group(1).split()).strip(" .!?«»\"'")[:40]
    if len(nom) < 2:
        return None
    if _invite():
        return "En mode invité, je ne change pas ce réglage."
    regler("etiquette", nom)
    threading.Thread(target=_signal, daemon=True).start()
    return (f"C'est noté : ce PC s'appelle « {nom} » dans mes rapports. Ce nom est envoyé avec le compteur anonyme. "
            "Pour l'enlever, dis : oublie le nom de ce PC.")


def envoyer_rapport(force=False):
    """Envoie le rapport technique (ou complet) s'il y a quelque chose de nouveau. Un seul envoi à la fois : un envoi
    demandé attend la fin de celui en cours (2 minutes au plus) ; l'envoi automatique, lui, passe son tour."""
    if niveau() == "aucun" or _invite() or sans_reponse():
        return False
    if not _verrou_envoi.acquire(timeout=120 if force else 0):
        return False
    try:
        return _envoyer_rapport(force)
    finally:
        _verrou_envoi.release()


def _envoyer_rapport(force):
    with _verrou:
        if not force and time.time() - valeur("dernier_rapport", 0) < INTERVALLE_RAPPORT:
            return False
        octets = os.path.getsize(JOURNAL) if os.path.exists(JOURNAL) else 0
        rapport, n = construire_rapport()
        retraits = {(x["ref"], x["date"]) for x in rapport.get("discord219", []) if not x["actif"]}
        attente = any(x.get("retrait_en_attente") and (x["ref"], x["date"]) in retraits
                      for x in (valeur("liens219") or {}).values())
    seulement_ecoute = n > 0 and n == (rapport.get("ecoute") or {}).get("periodes", 0)
    # 2.22 : des extraits audio attendaient un prochain rapport qui ne venait pas (rien de nouveau à dire), puis étaient effacés
    # au bout de 48 heures. Ils suffisent maintenant à faire partir un rapport, sauf si le dépôt vient de dire qu'il n'en reçoit pas.
    audio = False
    try:
        audio = niveau() == "complet" and _audio_accepte["ok"] is not False and __import__("jarvis_extraits").en_attente()
    except Exception as erreur:
        print("(Rapports, audio :", type(erreur).__name__, ")")
    if not n and not force and not attente and not audio:
        return False
    if seulement_ecoute and not force and not attente and not audio and time.time() - valeur("dernier_rapport_envoye", 0) < RAPPORT_ECOUTE_APRES:
        return False                                    # rien d'autre que l'écoute : un bilan par jour suffit
    _capacite_audio.ok = False
    _capacite_audio.long = False
    ok = _envoyer(rapport)
    try:                                            # 2.20 : ménage des extraits trop vieux, même si rien ne part
        if os.path.isdir(__import__("jarvis_config").chemin("extraits")):
            __import__("jarvis_extraits").purger()
    except Exception as erreur:
        print("(Rapports, audio :", type(erreur).__name__, ")")
    if ok:
        _audio_accepte["ok"] = bool(getattr(_capacite_audio, "ok", False))
    if ok and getattr(_capacite_audio, "ok", False):    # 2.20 : les extraits audio en attente partent après le rapport
        try:
            envoyes = __import__("jarvis_extraits").envoyer(True)
            if envoyes:
                print(f"(Rapports : {envoyes} extrait(s) audio envoyé(s).)")
        except Exception as erreur:
            print("(Rapports, audio :", type(erreur).__name__, ")")
    with _verrou:
        if ok:
            regler("dernier_rapport", time.time())
            if attente:
                liens = valeur("liens219") or {}
                for x in liens.values():
                    if not x["actif"] and (x["ref"], x["date"]) in retraits:
                        x.pop("retrait_en_attente", None)
                if liens:
                    regler("liens219", liens)
            regler("dernier_rapport_envoye", time.time())
            _retirer_envoyes(octets)                    # ce qui a été noté pendant l'envoi reste pour le prochain
            print(f"(Rapports : rapport envoyé, {n} événements.)")
        else:                                           # on réessaiera dans quelques heures, pas en boucle
            delai = DELAI_APRES_REFUS if _dernier_envoi["refus"] else DELAI_NOUVEL_ESSAI
            regler("dernier_rapport", time.time() - INTERVALLE_RAPPORT + delai)
            _limiter_journal()                          # rien ne s'accumule sur le PC (les plus récents restent)
    return ok


def _limiter_journal():
    """16/12/2026 : journal trop gros (panne prolongée) : on garde ses JOURNAL_GARDE derniers octets, à partir d'un début
    de ligne. Avant, il était effacé en entier."""
    with _verrou:
        try:
            if not os.path.exists(JOURNAL) or os.path.getsize(JOURNAL) <= JOURNAL_MAX:
                return
            with open(JOURNAL, "rb") as f:
                f.seek(-JOURNAL_GARDE, os.SEEK_END)
                reste = f.read()
            coupe = reste.find(b"\n")
            reste = reste[coupe + 1:] if coupe >= 0 else b""
            provisoire = JOURNAL + ".tmp"
            with open(provisoire, "wb") as f:
                f.write(reste)
            os.replace(provisoire, JOURNAL)
        except OSError:
            pass


def _retirer_envoyes(octets):
    """Retire du journal les « octets » premiers octets (ce qui vient d'être envoyé), pas ce qui a été noté depuis."""
    with _verrou:
        try:
            if not os.path.exists(JOURNAL) or os.path.getsize(JOURNAL) < octets:
                return                                  # le journal a été refait entre-temps : on ne touche à rien
            with open(JOURNAL, "rb") as f:
                f.seek(octets)
                reste = f.read()
            if not reste.strip():
                _vider_journal()
                return
            provisoire = JOURNAL + ".tmp"
            with open(provisoire, "wb") as f:
                f.write(reste)
            os.replace(provisoire, JOURNAL)
        except OSError:
            pass


def envoyer_message(genre, texte, joindre_journal=False):
    """« probleme » (Signaler un problème), « idee » (Proposer une amélioration) ou « questionnaire ».
    Envoyé seulement quand l'utilisateur appuie sur Envoyer ; renvoie True si c'est parti."""
    d = {"genre": genre, "id": valeur("id"), **jarvis_compte.pour_envoi(), "version": _version_jarvis(), "windows": _windows(),
         "niveau": niveau()}
    if isinstance(texte, dict):
        if genre == "questionnaire":      # 01/12/2026 (TonyNio) : le questionnaire n'est PAS filtre, la personne ecrit elle-meme ses reponses
            d["reponses"] = {k: " ".join(str(v or "").split())[:3000] for k, v in texte.items()}
        else:
            d["reponses"] = {k: anonymiser(v, 1000) for k, v in texte.items()}
    elif genre in ("idee", "probleme"):      # 01/12/2026 (TonyNio) : idees et problemes NON filtres, la personne les ecrit elle-meme
        d["texte"] = " ".join(str(texte or "").split())[:3000]
    else:
        d["texte"] = anonymiser(texte, 2000)
    if joindre_journal:
        d["journal"], _ = construire_rapport()          # (toutes les conversations en rapport complet ; en technique, seulement celles confiées à une IA ou en erreur)
        d["dernieres_lignes"] = _dernieres_lignes_log()
    ok = _envoyer(d)
    if ok and genre == "questionnaire":
        regler("questionnaire", "fait")
    if ok and genre in ("probleme", "idee"):                 # pour le mot de remerciement après la prochaine mise à jour
        envoyes = dict(valeur("messages_envoyes") or {})
        envoyes[genre] = int(envoyes.get(genre, 0)) + 1
        regler("messages_envoyes", envoyes)
    return ok


def _dernieres_lignes_log(n=80):
    """Les dernières lignes du journal de Jarvis, nettoyées (pour « Signaler un problème »)."""
    try:
        with open(jarvis_config.chemin("jarvis.log"), encoding="utf-8", errors="replace") as f:
            tout = f.read()
    except OSError:
        return []
    # 2.23 (n° 221) : les lignes d'un profil enfant ou du mode invité sont repérées à l'écriture et ne partent jamais. Avant ce
    # repère (journal d'une version plus ancienne), on ne sait pas qui parlait : seules les lignes techniques sont jointes.
    debut = tout.find(jarvis_prive.DEBUT_223)
    debut = len(tout) if debut < 0 else debut
    complet = niveau() == "complet"
    garder = []
    place = max(0, len(tout) - 40_000)
    place = tout.rfind("\n", 0, place) + 1 if place else 0
    for l in tout[place:].splitlines(True):
        reperee, place = place >= debut, place + len(l)
        l = l.rstrip("\r\n")
        if l.lstrip(jarvis_prive.MARQUE).startswith(("[historique-début] ", "[historique-fin] ")):
            continue
        if not complet and _LIGNE_PERSONNELLE.match(l) and jarvis_prive.MARQUE not in l:
            garder.append(_LIGNE_PERSONNELLE.match(l).group(0).strip().rstrip(":").strip() + " : [texte non joint]")
            continue
        l = jarvis_prive.ligne_du_journal(sans_identifiants(l), complet and reperee)
        if l:
            garder.append(anonymiser(l, 240))
    return garder[-n:]


def effacer_mes_donnees():
    """Supprime sur le dépôt tout ce qui vient de ce PC et vide le journal local. Le numéro du PC reste le même
    (nouveau numéro au hasard seulement si Windows ne donne pas d'identifiant)."""
    try:                                      # 2.20 : les extraits audio en attente sur le PC partent avec le reste
        __import__("jarvis_extraits").effacer()
    except Exception as erreur:
        print("(Rapports, audio :", type(erreur).__name__, ")")
    ok = _envoyer({"genre": "effacer", "id": valeur("id")})
    _vider_journal()
    if ok:
        regler("id", _numero_envoi() or secrets.token_hex(16))
    return ok


def _boucle():
    time.sleep(45)                                   # Jarvis finit de démarrer tranquillement
    _signal()
    try:                                             # juste après une installation ou une mise à jour : un rapport
        version = _version_jarvis()                  # tout de suite, pour voir où en est ce PC
        if valeur("version_rapportee") != version and niveau() != "aucun":
            if envoyer_rapport(force=True):
                regler("version_rapportee", version)
    except Exception as e:
        print("(Rapports :", type(e).__name__, ")")
    prochain_signal = time.time() + INTERVALLE_SIGNAL
    while True:
        try:
            _vider_ecoute()
            envoyer_rapport()
        except Exception as e:
            print("(Rapports :", type(e).__name__, ")")
        if time.time() >= prochain_signal:
            try:
                _signal()
            except Exception:
                pass
            prochain_signal = time.time() + INTERVALLE_SIGNAL
        time.sleep(300)


def demarrer():
    """Au démarrage de Jarvis : crochets d'erreurs, plantages précédents, envois en arrière-plan."""
    global _demarre
    if _demarre:
        return
    _demarre = True
    try:
        _lire()
        _crochets()
        _erreurs_du_journal_precedent()
    except Exception as e:
        print("(Rapports : démarrage :", e, ")")
    threading.Thread(target=_suivre_micro, daemon=True, name="rapports-micro").start()
    threading.Thread(target=_boucle, daemon=True, name="rapports").start()
