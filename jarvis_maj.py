"""
JARVIS - mises à jour depuis GitHub.

  - à chaque démarrage, Jarvis regarde sur la page GitHub du projet si une version plus récente est publiée ;
  - s'il en trouve une, il le dit après avoir répondu à ta prochaine demande, et demande s'il doit l'installer ;
    il n'installe rien sans ton « oui » ;
  - la mise à jour est faite par l'installateur officiel (Installer-Jarvis.exe de la dernière version publiée),
    exactement comme si tu le relançais toi-même et choisissais « 1. Mettre à jour » : tes réglages, ta mémoire,
    tes rappels et tes listes sont gardés. Jarvis s'arrête pendant quelques minutes, puis redémarre tout seul
    et dit si la mise à jour a réussi ;
  - à la voix : « Jarvis, cherche les mises à jour », « Jarvis, mets-toi à jour », « quelle est ta version ? ».
"""

import glob
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request

import jarvis_config

DEPOT = "TonyNio-IA/Jarvis-assistant-IA-de-TonyNio"
API_DERNIERE = f"https://api.github.com/repos/{DEPOT}/releases/latest"
API_VERSIONS = f"https://api.github.com/repos/{DEPOT}/releases?per_page=10"   # avec les pré-versions (testeurs)
INSTALLATEUR = f"https://github.com/{DEPOT}/releases/latest/download/Installer-Jarvis.exe"
FICHIER_SUIVI = jarvis_config.chemin("mise_a_jour.json")     # reste sur ce PC
# La ligne qui installe Jarvis à la main sur un PC dont le Contrôle intelligent des applications bloque tout
LIGNE_INSTALLATION = ('$f="$env:TEMP\\Installer-Jarvis.bat"; iwr https://github.com/' + DEPOT +
                      '/releases/latest/download/Installer-Jarvis.bat -OutFile $f; Start-Process $f')
ATTENTE_AVANT_INSTALLATION = 8          # secondes : le temps que Jarvis finisse sa phrase

disponible = None        # (« 1.21 », « titre de la version ») si une version plus récente existe
forcee = False           # la version disponible est une mise à jour forcée : installée tout de suite, sans question
MARQUE_FORCEE = "<!-- jarvis:mise-a-jour-forcee -->"     # dans les notes de la version sur GitHub (invisible sur la page)
INTERVALLE_FORCEES = 5 * 60                               # secondes entre deux coups d'œil à GitHub
ATTENTE_APRES_ECHEC = 60                                  # secondes avant de réessayer quand GitHub n'a pas répondu
ESSAIS_RAPPROCHES = 5                                     # essais rapprochés, puis retour au rythme habituel
_forcee_lancee = False
_forcee_lancee_le = 0.0  # quand le dernier essai d'installation forcée a été lancé
_forcee_essais = 0       # nombre d'essais depuis le démarrage de Jarvis
_telechargement_rate = False     # le dernier essai a échoué au téléchargement (Internet) : on réessaie vite
_bloquee_par_windows = False     # Windows a refusé l'installateur : inutile de réessayer tout seul
_installation_lancee_le = 0.0    # 2.0 : quand l'installateur a été programmé ; tant qu'il tourne, pas de second lancement
ESSAIS_FORCEE = 6                # essais au plus par démarrage de Jarvis
NOUVEL_ESSAI_TELECHARGEMENT = 5 * 60     # secondes avant de réessayer après un téléchargement raté
NOUVEL_ESSAI_INSTALLATION = 15 * 60      # installateur lancé mais Jarvis tourne toujours : il n'a pas abouti
DEMARRAGE = time.time()
DEMARRAGE_SANS_ATTENTE = 3 * 60          # au démarrage de Jarvis, une forcée s'installe sans attendre la veille
_empreintes = {}         # SHA-256 publiés dans les notes de la version : {"Installer-Jarvis.exe": "ABCD…"}
DOSSIER_PRECEDENT = jarvis_config.chemin("version_precedente")   # les programmes d'avant, gardés le temps d'une mise à jour
FICHIER_RETOUR = jarvis_config.chemin("retour_version.json")     # écrit par le gardien s'il a dû revenir en arrière
_installateur = None     # l'installateur de la version trouvée (une pré-version, pour un testeur)
_etiquette = None        # son étiquette sur GitHub (« v1.33 ») : l'installateur prend exactement cette version

# ---------- Signature des versions (1.69) ----------
# Chaque version publiée est accompagnée d'un manifeste (manifeste.json) : son numéro, et l'empreinte SHA-256 de
# l'installateur et de chaque fichier du code. Ce manifeste est signé (manifeste.sig, RSA-3072 / SHA-256) avec une clé
# que TonyNio garde hors de GitHub. Jarvis n'installe une mise à jour que si la signature correspond à l'une de ces
# clés publiques : un compte GitHub piraté ne suffit plus pour envoyer un faux Jarvis. « secours » sert si la clé
# principale est perdue.
CLES_PUBLIQUES = {
    "principale": ("ybCA8Kk7xHDqWkgiqox/5pdReNlmviBQFcC2l2sBOXRmMqWs6nV58pDSZiu5DoUoRLqiR8GwPuwzvPeyJp1oIKaNp2EMCnfDeSLr2Wenl112c98IuewF71BDR8lNNVCQb4GmSaC7YbTzf+by0cZI8hh9oClVG/x0fzUvTXfmq8R2nEyE+7EJEgnmpXnCiaJfDM8WXbiI+H3N0hdh1I5JdV2QqKzLhG2DcZpa4C+VHSIjnEDV2TgMictz5xKZiFHFBSQxl880q6+cUzRRdSmqBsXWvxfq7Ww+psLcJ+CGj4dz5EfNUBemqzZM5wvTFhyNRoACfGdmhN6txIuA7j8eSgd1fQxvnpc8t+yP66rfABiqv9ffD0Gv3jYNeSYarhuxeg5LAYY/hR+bKrqLO6Vn3a9D90pKjK7WmYYcqG288Ws5x7cMEsbAr6AlwIiyMIPdI6l8OifYqSUFp782RMuP/ZW2kAByXKWsxnY0Al4Y4cX/TrceHaOgQSyZ7qOZD/7P", 65537),
    "secours": ("1EYKlOz7NQHGX/kBSaqUrpuDl7I8id7y91Su5COWL5bN/6qce0D+TFSUg/eom5lBJVlgI2UhdakjQv7BY31MIIqtExqHkixquJgq3fvcaAHfbJ4YSNLDbW1/FXiBwwdH58cxrSTkeEdKo4HDfUJbxvz8vR4ZxUHFMCsdSZF1qqGr20xqf55eHr6cWIxpfwwYKsm/9pNCb1Tzf2MzQLU/3Ek49BDY1usyHbP1UuaFtMqtbLm5UUXtOn7RWV+oomO7T8/0Hocpb5ck4w2bzgWtSHhNJFI/Eg3BJ9KsaRIn3wJNJOfgUxfN4oIjCQ4xHJJFlmUhLkEq0+uT4kV0lAz/Whpw0md1c5N1XwZqjyPz1QX5ycx/PqijKYmHFRjrRNhS955DEHd2fK/edCHsAkHwI3BxyoTiVng+G3BLfPxpY7p3EON9S/asvB2IuPRbrPLiIk0/qJ3SO+AjubXKVGQVnsx6noxjCV7GfyXvh8BW5lDatpbL+iAY1BkPsRhak2lH", 65537),
}
_PREFIXE_SHA256 = bytes.fromhex("3031300d060960864801650304020105000420")     # en-tête PKCS#1 v1.5 d'une empreinte SHA-256
TEXTES_SIGNES = (".py", ".md", ".txt", ".json", ".gitignore", ".gitattributes", ".ps1", ".bat", ".cs", ".gs", ".yml",
                 ".yaml", ".html", ".css", ".js")
FICHIER_SIGNATURE = jarvis_config.chemin("signature_refusee.json")   # une version refusée : pas de nouvel essai avant 6 h
ATTENTE_APRES_REFUS_SIGNATURE = 6 * 3600
_manifeste_url = None    # adresses du manifeste et de sa signature dans la version trouvée sur GitHub
_signature_url = None
_manifeste = None        # le manifeste vérifié de la mise à jour en cours (dictionnaire)


def verifier_signature(donnees, signature):
    """Vrai si « signature » (base64) est la signature RSA PKCS#1 v1.5 / SHA-256 de « donnees » par l'une des clés
    de CLES_PUBLIQUES. Fait sans bibliothèque extérieure : la vérification marche sur tous les PC."""
    import base64
    import hashlib
    try:
        brute = base64.b64decode(signature.strip() if isinstance(signature, (bytes, str)) else b"", validate=True)
    except (ValueError, TypeError):
        return None
    attendu_fin = _PREFIXE_SHA256 + hashlib.sha256(donnees).digest()
    for nom, (module64, exposant) in CLES_PUBLIQUES.items():
        n = int.from_bytes(base64.b64decode(module64), "big")
        k = (n.bit_length() + 7) // 8
        if len(brute) != k:
            continue
        s = int.from_bytes(brute, "big")
        if s >= n:
            continue
        em = pow(s, exposant, n).to_bytes(k, "big")
        attendu = b"\x00\x01" + b"\xff" * (k - 3 - len(attendu_fin)) + b"\x00" + attendu_fin
        if hashlib.sha256(em).digest() == hashlib.sha256(attendu).digest():
            return nom
    return None


def verifier_manifeste(donnees, signature):
    """Le manifeste (octets exacts) s'il est bien signé, en dictionnaire. Lève ValueError sinon."""
    cle = verifier_signature(donnees, signature)
    if not cle:
        raise ValueError("signature du manifeste absente ou fausse")
    try:
        m = json.loads(donnees.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise ValueError("manifeste illisible")
    if not isinstance(m, dict) or not isinstance(m.get("code"), dict) or not m.get("etiquette"):
        raise ValueError("manifeste incomplet")
    m["_cle"] = cle
    return m


def empreinte_canonique(nom, donnees):
    """SHA-256 en majuscules ; pour les fichiers texte, fins de ligne ramenées à « \\n » (même calcul qu'à la publication)."""
    import hashlib
    if nom.lower().endswith(TEXTES_SIGNES) or os.path.basename(nom).startswith("."):
        donnees = donnees.replace(b"\r\n", b"\n")
    return hashlib.sha256(donnees).hexdigest().upper()


def _telecharger(adresse, timeout=60):
    requete = urllib.request.Request(adresse, headers={"User-Agent": "Jarvis"})
    with urllib.request.urlopen(requete, timeout=timeout) as r:
        return r.read()


def signature_refusee():
    """La version refusée pour une signature fausse, si c'était il y a moins de 6 heures, sinon « »."""
    try:
        with open(FICHIER_SIGNATURE, encoding="utf-8") as f:
            d = json.load(f)
        if time.time() - float(d.get("quand", 0)) < ATTENTE_APRES_REFUS_SIGNATURE:
            return str(d.get("version") or "")
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    return ""


def charger_manifeste(cible):
    """Télécharge et vérifie le manifeste signé de la version trouvée. Lève ValueError s'il manque ou ne va pas."""
    global _manifeste
    _manifeste = None
    if not _manifeste_url or not _signature_url:
        raise ValueError("cette version n'a pas de manifeste signé")
    donnees = _telecharger(_manifeste_url, 30)
    signature = _telecharger(_signature_url, 30)
    m = verifier_manifeste(donnees, signature)
    if _etiquette and m.get("etiquette") != _etiquette:
        raise ValueError(f"le manifeste est celui de {m.get('etiquette')}, pas de {_etiquette}")
    if cible and _nombres(str(m.get("version"))) != _nombres(cible):
        raise ValueError(f"le manifeste annonce la version {m.get('version')}, pas la {cible}")
    _manifeste = m
    return m, donnees, signature


def _testeur():
    """Vrai si l'utilisateur s'est porté testeur volontaire (Réglages, Rapports) : il reçoit les pré-versions."""
    try:
        import jarvis_rapports
        return bool(jarvis_rapports.valeur("testeur"))
    except Exception:
        return False
_annoncee = False
lancee = False          # une mise à jour vient d'être lancée : Jarvis va s'arrêter (pas de question après)
_verrou = threading.Lock()


def _noter(*texte):
    """Une ligne du journal, avec l'heure : on voit quand la mise à jour s'est lancée."""
    print(time.strftime("%H:%M:%S"), *texte)


def controle_applications_actif():
    """Vrai si le « Contrôle intelligent des applications » de Windows est activé (il bloque les fichiers inconnus)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\CI\Policy") as cle:
            return winreg.QueryValueEx(cle, "VerifiedAndReputablePolicyState")[0] == 1
    except Exception:
        return False


def avertissement_windows():
    """Phrase ajoutée avant une mise à jour automatique : Windows peut afficher un message de blocage, c'est normal."""
    if not controle_applications_actif():
        return ""
    return (" Windows peut afficher un message disant qu'une partie de l'application a été bloquée : "
            "c'est normal, la mise à jour continue.")


def version_actuelle():
    """Le numéro VERSION écrit dans jarvis_claude.py (lu dans le fichier : pas de double chargement de Jarvis)."""
    try:
        with open(jarvis_config.chemin("jarvis_claude.py"), encoding="utf-8") as f:
            m = re.search(r'^VERSION\s*=\s*"([^"]+)"', f.read(), re.M)
        return m.group(1) if m else "?"
    except OSError:
        return "?"


def _nombres(version):
    """« v1.21 » -> (1, 21) ; une version illisible -> ()."""
    return tuple(int(n) for n in re.findall(r"\d+", version or ""))


PHRASE_AUTRE_COMPTE = ("Mes mises à jour se font depuis le compte Windows qui m'a installé sur ce PC. Je n'ai rien changé : "
                       "tes réglages et ta mémoire ne bougent pas.")


def programme_d_un_autre_compte():
    """2.24 (PC partagé) : ce compte utilise les programmes d'un autre. Il ne les remplace pas : ce serait changer le Jarvis de
    l'autre personne, peut-être pendant qu'il tourne dans sa session."""
    import jarvis_compte
    return bool(jarvis_compte.dossier_a_part())


def verifier():
    """Interroge GitHub. Renvoie (version, titre) si une version plus récente est publiée, sinon None."""
    global disponible, forcee
    testeur = _testeur()
    requete = urllib.request.Request(API_VERSIONS if testeur else API_DERNIERE,
                                     headers={"User-Agent": "Jarvis", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(requete, timeout=10) as r:
        derniere = json.load(r)
    if testeur and isinstance(derniere, list):   # testeur volontaire : la plus récente, pré-version comprise (jamais un brouillon)
        publiees = [v for v in derniere if not v.get("draft")]
        publiees.sort(key=lambda v: _nombres(str(v.get("tag_name", ""))), reverse=True)
        derniere = publiees[0] if publiees else {}
    if derniere.get("draft") or (derniere.get("prerelease") and not testeur):
        with _verrou:
            disponible, forcee = None, False
        return None
    global _installateur, _etiquette, _manifeste_url, _signature_url
    _etiquette = str(derniere.get("tag_name") or "") or None
    _installateur = next((a.get("browser_download_url") for a in derniere.get("assets", [])
                          if a.get("name") == "Installer-Jarvis.exe"), None) or INSTALLATEUR
    _manifeste_url = next((a.get("browser_download_url") for a in derniere.get("assets", [])
                           if a.get("name") == "manifeste.json"), None)
    _signature_url = next((a.get("browser_download_url") for a in derniere.get("assets", [])
                           if a.get("name") == "manifeste.sig"), None)
    version = str(derniere.get("tag_name", "")).lstrip("vV")
    global _empreintes
    _empreintes = lire_empreintes(str(derniere.get("body") or ""))
    with _verrou:
        if (_nombres(version) > _nombres(version_actuelle()) and _nombres(version) != _nombres(version_refusee())
                and _nombres(version) != _nombres(signature_refusee()) and _reprise_coupee(version)):
            titre = str(derniere.get("name") or "").split(":", 1)[-1].strip()
            disponible = (version, titre)
            forcee = not programme_d_un_autre_compte() and (
                      MARQUE_FORCEE in str(derniere.get("body") or "") or _forcee_entre(version_actuelle(), version)
                      or bool(testeur and derniere.get("prerelease")))   # 1.75 : un testeur volontaire reçoit la pré-version d'office, sans rien demander
        else:
            disponible = None
            forcee = False
        return disponible


def _forcee_entre(actuelle, derniere):
    """PC resté éteint pendant plusieurs versions : si l'une de celles qu'il a manquées était forcée, la dernière
    version est installée d'office elle aussi (elle contient toutes les corrections d'avant)."""
    try:
        requete = urllib.request.Request(API_VERSIONS, headers={"User-Agent": "Jarvis", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(requete, timeout=10) as r:
            versions = json.load(r)
        return any(isinstance(v, dict) and not v.get("draft") and MARQUE_FORCEE in str(v.get("body") or "")
                   and _nombres(actuelle) < _nombres(str(v.get("tag_name", ""))) <= _nombres(derniere)
                   for v in versions)
    except Exception:
        return False


def verifier_en_arriere_plan():
    """Au démarrage, puis toutes les 5 minutes : une version plus récente est-elle publiée ?
    Une mise à jour ordinaire est annoncée comme d'habitude ; une mise à jour forcée est installée dès que
    Jarvis est en veille (voir forcee_a_installer)."""
    def tache():
        premiere = True
        echecs = 0           # Internet pas encore là au démarrage : on réessaie vite, puis au rythme habituel
        while True:
            try:
                trouve = verifier()
                if premiere or echecs or (trouve and forcee):
                    _noter("Mise à jour :", (f"version {trouve[0]} disponible" + (" (mise à jour forcée)." if forcee else "."))
                          if trouve else "Jarvis est à jour.")
                echecs = 0
            except Exception as erreur:
                if not echecs:
                    _noter("Vérification des mises à jour impossible pour l'instant (", type(erreur).__name__, erreur,
                           ") : nouvel essai dans une minute.")
                echecs += 1
            premiere = False
            time.sleep(ATTENTE_APRES_ECHEC if 0 < echecs <= ESSAIS_RAPPROCHES else INTERVALLE_FORCEES)
    threading.Thread(target=tache, daemon=True).start()


CALME_AVANT_FORCEE = 20      # secondes de veille, sans demande, avant d'installer une mise à jour forcée
CALME_TABLETTE = 5 * 60      # après une demande d'une tablette (atelier, histoire...), on attend plus longtemps
_activite_tablette = 0.0


def signaler_activite():
    global _activite_tablette
    _activite_tablette = time.time()


def calme_requis():
    """Secondes de veille exigées avant une mise à jour forcée : aucune juste après le démarrage de Jarvis."""
    return 0 if time.time() - DEMARRAGE < DEMARRAGE_SANS_ATTENTE else CALME_AVANT_FORCEE


def _rearmer_forcee():
    """Un essai d'installation forcée n'a pas abouti (téléchargement raté, ou installateur lancé mais Jarvis
    tourne toujours un quart d'heure plus tard) : on permet un nouvel essai, au lieu de rester bloqué."""
    global _forcee_lancee, lancee, _installation_lancee_le
    if not _forcee_lancee or _bloquee_par_windows or _forcee_essais >= ESSAIS_FORCEE:
        return
    attente = NOUVEL_ESSAI_TELECHARGEMENT if _telechargement_rate else NOUVEL_ESSAI_INSTALLATION
    if time.time() - _forcee_lancee_le >= attente:
        if not _telechargement_rate:          # (un téléchargement raté est déjà compté par installer())
            noter_echec("installation", enquete=_enquete_depuis_suivi())   # lancé, mais Jarvis tourne toujours 15 min après
            try:
                os.remove(FICHIER_SUIVI)       # déjà compté : le bilan du prochain démarrage ne le recompte pas
            except OSError:
                pass
        _forcee_lancee = False
        lancee = False
        _installation_lancee_le = 0.0
        _noter("Mise à jour forcée : le dernier essai n'a pas abouti, nouvel essai (", _forcee_essais + 1, "sur",
               ESSAIS_FORCEE, ").")


def premier_essai_forcee():
    """Vrai au premier essai : Jarvis n'annonce la mise à jour à voix haute qu'une fois, pas à chaque nouvel essai."""
    return _forcee_essais <= 1



_dernier_motif = ("", 0.0)


def suivre_attente(activite, ecrites, points, mode_jeu):
    """Diagnostic borné, sans contenu de demande ni titre de fenêtre."""
    global _dernier_motif
    if not (disponible and forcee) or _forcee_lancee:
        _dernier_motif = ("", 0.0)
        return
    maintenant = time.time()
    precedent, date = _dernier_motif
    if precedent and 0 <= maintenant - date < 10:
        return
    if maintenant < _repousse_jusqua:
        raison = "report demandé"
    elif maintenant - _activite_tablette < CALME_TABLETTE:
        raison = "activité tablette"
    elif maintenant - activite < calme_requis():
        raison = "activité récente"
    elif not ecrites.empty() or not points.empty():
        raison = "demande en attente"
    elif mode_jeu():
        raison = "mode jeu"
    elif _preavis_le and maintenant - _preavis_le < PREAVIS_S:
        raison = "préavis en cours"
    else:
        raison = "conditions réunies"
    if raison != precedent or not 0 <= maintenant - date < 300:
        _noter("Mise à jour forcée :", raison)
        _dernier_motif = (raison, maintenant)


def forcee_en_attente():
    _rearmer_forcee()
    return bool(disponible and forcee and not _forcee_lancee
                and time.time() - _activite_tablette >= CALME_TABLETTE
                and time.time() >= _repousse_jusqua)


def forcee_a_installer():
    """Vrai une seule fois quand une mise à jour forcée attend : Jarvis l'installe alors aussitôt."""
    global _forcee_lancee, _forcee_lancee_le, _forcee_essais
    if (disponible and forcee and not _forcee_lancee and time.time() >= _repousse_jusqua
            and (calme_requis() == 0 or (_preavis_le and time.time() - _preavis_le >= PREAVIS_S))):
        _forcee_lancee = True
        _forcee_lancee_le = time.time()
        _forcee_essais += 1
        return True
    return False


# ---------- P2 (08/12/2026) : rassurer quand une mise à jour forcée arrive pendant autre chose ----------
# Vu sur le PC 1716b1 : « j'ai un jeu qui s'installe, t'arrêter maintenant risque de le stopper » partait vers l'IA
# (« Je ne sais pas encore faire ça sans Claude »). Vérifié dans le code : la mise à jour n'arrête QUE Jarvis
# (jarvis_appliquer_maj.processus_de_jarvis : les programmes Python de ce dossier ; l'installateur : Arreter-Jarvis,
# jarvis_gardien.py et jarvis_reacteur.py) ; aucun jeu, téléchargement ou fenêtre de l'utilisateur n'est touché.
# On peut aussi la repousser de 10 minutes, trois fois au plus par démarrage de Jarvis (elle reste obligatoire).
REPOUSSER_S = 10 * 60
REPOUSSER_MAX = 3
PREAVIS_S = 60               # la mise à jour forcée est annoncée une minute avant (sauf juste après le démarrage)
_repousse_jusqua = 0.0
_repousse_fois = 0
_preavis_le = 0.0


def reponse_au_preavis(texte):
    """Seul un préavis en cours donne la priorité au report sur la pause de conversation."""
    if (_preavis_le and disponible and forcee and not _forcee_lancee
            and re.fullmatch(r"\W*(?:jarvis\W+)?(?:attends?|attendez|patientez?)(?:\W+un peu)?\W*", texte, re.I)):
        return repousser()
    return None


def preavis_a_dire():
    """Une minute avant d'installer une mise à jour forcée (pas juste après le démarrage de Jarvis) : la phrase à dire,
    une seule fois ; ensuite None. L'utilisateur peut alors dire « attends » (dix minutes de plus)."""
    global _preavis_le
    if (disponible and forcee and not _forcee_lancee and not _preavis_le and calme_requis() > 0
            and time.time() >= _repousse_jusqua):
        _preavis_le = time.time()
        if _repousse_fois >= REPOUSSER_MAX:
            return "Je m'installe dans une minute, comme prévu. Ma mise à jour ne touche qu'à moi."
        return ("Une mise à jour importante de Jarvis est arrivée : je m'installe dans une minute. Elle ne touche "
                "qu'à moi, rien d'autre sur ton PC. Si ce n'est pas le moment, dis ou écris « attends ».")
    return None
_MAJ_MOTS = re.compile(r"\b(?:mises? [àa] jour|maj|update|t'arr[êe]t\w*|tu (?:vas )?t'arr[êe]t\w*|ton arr[êe]t|"
                       r"te (?:mettre|mets) [àa] jour|tu te mets [àa] jour|red[ée]marr\w*|t'install\w*|tu t'install\w*|"
                       r"tu (?:vas )?te fermer|te fermer|t'[ée]teindre)\b")
_INQUIETUDE = re.compile(
    r"\b(?:couper|coupe|coupes|coup[ée]|arr[êe]ter|arr[êe]te|arr[êe]tes|stopper|stoppe|fermer|fermes?|ferm[ée]|"
    r"interromp\w*|bloquer|bloques?|casser|casses?|perdre|perds?|planter|plantes?|g[êe]ner|g[êe]nes?|ralenti\w*|"
    r"toucher|touches?|risque\w*|emp[êe]ch\w*|abîmer|abimer)\b.{0,60}?"
    r"\b(?:t[ée]l[ée]chargements?|jeux?|partie|installation|installe|fen[êe]tres?|programmes?|applications?|"
    r"applis?|logiciels?|travail|film|vid[ée]o|steam|epic|pc|ordi|ordinateur|musique|appel|discord|stream|live)\b"
    r"|\b(?:jeu|t[ée]l[ée]chargement|installation)\b.{0,40}?\b(?:s'installe|en cours|qui s'install\w*|"
    r"qui t[ée]l[ée]charge|pas fini)\b")
_ATTENDRE = re.compile(
    r"^\W*(?:(?:non|oh|euh|stop|attention)\W+)?(?:jarvis\W+)?"
    r"(?:(?:attends?|attendez|patientez?)(?:\W+(?:un peu|pas maintenant|une minute|deux minutes|avant de t'installer))?|"
    r"pas (?:tout de suite|maintenant)|plus tard|repousse|retarde|d[ée]cale|laisse[- ]moi finir|une minute|deux minutes)"
    r"(?:\W+(?:s'il (?:te|vous) pla[iî]t|stp|svp|jarvis))?\W*$"
    r"|\b(?:repousse|retarde|d[ée]cale|reporte)\w*\b.{0,25}\b(?:mises? [àa] jour|maj|installation)\b"
    r"|\b(?:mises? [àa] jour|maj)\b.{0,25}\b(?:plus tard|pas maintenant|apr[èe]s|tout [àa] l'heure)\b"
    r"|\b(?:je suis en pleine partie|je suis en train de jouer|je joue l[àa]|en plein jeu|en pleine game)\b")
RASSURER = ("Ma mise à jour ne touche qu'à moi : ton jeu, tes téléchargements et tes fenêtres continuent normalement. "
            "Je m'arrête seulement quelques minutes, puis je redémarre tout seul.")


def _forcee_annoncee_recemment():
    """Une mise à jour forcée attend, ou vient d'être annoncée (moins de 10 minutes)."""
    return bool(disponible and forcee and (not _forcee_lancee or time.time() - _forcee_lancee_le < 10 * 60))


def repousser():
    """Repousse la mise à jour forcée de 10 minutes. Renvoie la phrase à dire."""
    global _repousse_jusqua, _repousse_fois
    if _forcee_lancee and time.time() - _forcee_lancee_le < NOUVEL_ESSAI_INSTALLATION:
        return ("L'installation est déjà lancée, je ne peux plus l'arrêter. Elle ne touche qu'à moi : ton jeu et tes "
                "téléchargements continuent, et je redémarre tout seul dans quelques minutes.")
    if _repousse_fois >= REPOUSSER_MAX:
        return ("Je l'ai déjà repoussée trois fois : je m'installerai dès que tu ne me parles plus. Elle ne touche "
                "qu'à moi, ton jeu et tes téléchargements continuent.")
    global _preavis_le
    _repousse_fois += 1
    _repousse_jusqua = time.time() + REPOUSSER_S
    _preavis_le = 0.0                     # un nouveau préavis sera dit avant l'installation
    return ("D'accord, j'attends dix minutes avant de m'installer. Et rassure-toi : ma mise à jour ne touche qu'à moi, "
            "ton jeu et tes téléchargements continuent.")


def rassurer(t):
    """« ta mise à jour va couper mon téléchargement ? », « attends, pas maintenant » (une mise à jour forcée attend) :
    la phrase à dire, ou None. Ne lève jamais d'erreur."""
    try:
        t = str(t or "").lower().replace("’", "'")
        en_attente = _forcee_annoncee_recemment()
        if en_attente and _ATTENDRE.search(t) and len(t.split()) <= 16:
            return repousser()
        ordre = re.match(r"^\W*(?:jarvis\W+)?(?:arr[êe]te|ferme|coupe|stoppe|bloque|interromps|lance|mets|ouvre|baisse|"
                         r"monte|relance|red[ée]marre|installe)\b", t)       # « arrête la musique » : un ordre, pas une inquiétude
        if not ordre and _INQUIETUDE.search(t) and (_MAJ_MOTS.search(t) or en_attente) and len(t.split()) <= 30:
            if en_attente and not _forcee_lancee:
                return RASSURER + " Si tu préfères, dis « attends » : je patiente dix minutes."
            return RASSURER
        if en_attente and re.search(r"\b(?:tu vas fermer|ça va fermer|ca va fermer|tu fermes)\b.{0,30}\bfen[êe]tres?\b", t):
            return RASSURER
    except Exception as erreur:
        print("Rassurer (mise à jour) :", type(erreur).__name__, erreur)
    return None


def annonces_ecrites():
    """Préférence locale des seules notifications automatiques de mise à jour."""
    import jarvis_rapports
    return jarvis_rapports.valeur("maj_ecrit_seul", False) is True


def regler_annonces_ecrites(actif):
    import jarvis_rapports
    jarvis_rapports.regler("maj_ecrit_seul", bool(actif))


def a_annoncer():
    """Vrai une seule fois par démarrage, quand une nouvelle version attend d'être annoncée."""
    global _annoncee
    if disponible and not forcee and not _annoncee and not programme_d_un_autre_compte():
        _annoncee = True
        return True
    return False


def annonce(ecrit=False):
    version, titre = disponible
    # Le titre de la version sur GitHub est parfois juste « Jarvis 1.50 » : le répéter après « la 1.50 » sonne faux
    if titre and re.fullmatch(r"(?i)\s*jarvis\s*v?[\d.]*\s*", titre):
        titre = ""
    suite = ("Dis ou écris « mets-toi à jour » pour l’installer." if ecrit
             else "Tu veux que je l'installe maintenant ?")
    return (f"Une nouvelle version de Jarvis est disponible : la {version}"
            + (f", {titre}" if titre else "") + ". " + suite)


# ---------- Installation ----------

def texte_aide(mise_a_jour=False):
    """Le texte du Bloc-notes quand Windows bloque : Jarvis le crée (mise à jour) ; le même texte est joint à chaque
    publication GitHub (installation)."""
    debut = ("Jarvis n'a pas pu se mettre à jour : Windows a bloqué le fichier." if mise_a_jour
             else "Windows a bloqué le fichier d'installation de Jarvis ?")
    return (debut + "\n\n"
            "C'est la protection « Contrôle intelligent des applications » de Windows 11. Elle laisse passer les programmes "
            "que Microsoft connaît déjà, ou ceux signés avec un certificat payant. Jarvis est un projet personnel et gratuit, "
            "sans ce certificat : ce blocage ne veut pas dire que le fichier est dangereux. Rien n'est cassé, et il ne faut "
            "rien désactiver.\n\n"
            "1. Appuie sur la touche Windows + X, puis choisis Terminal (ou Windows PowerShell).\n"
            "2. Copie la ligne ci-dessous, colle-la dans la fenêtre (clic droit), puis appuie sur Entrée :\n\n"
            + LIGNE_INSTALLATION + "\n\n"
            "3. La fenêtre d'installation de Jarvis s'ouvre : continue normalement. Rien n'est installé avant que tu "
            "cliques sur « Installer ».\n\n"
            "Ce que fait la ligne : elle télécharge l'installateur de la dernière version publiée sur la page officielle "
            "de Jarvis (https://github.com/" + DEPOT + "), puis l'ouvre.\n\n"
            "Avant de la coller, vérifie qu'elle ne contient qu'une seule adresse, qui commence par "
            "https://github.com/" + DEPOT + "/ . Ne colle jamais dans le Terminal une commande reçue par message, par mail "
            "ou trouvée sur un autre site : c'est une ruse courante pour installer des programmes malveillants.\n")


def _ouvrir_aide(texte=None):
    """Écrit l'aide dans le dossier temporaire et l'ouvre dans le Bloc-notes (programme signé par Microsoft)."""
    chemin = os.path.join(tempfile.gettempdir(), "Jarvis-aide-Windows.txt")
    with open(chemin, "w", encoding="utf-8-sig", newline="") as f:
        f.write((texte or texte_aide(True)).replace("\n", "\r\n"))
    subprocess.Popen(["notepad.exe", chemin])


# ---------- Mise à jour qui n'aboutit pas (Windows, antivirus) : au bout de 2 essais ratés, on explique ----------

FICHIER_ECHECS = jarvis_config.chemin("mise_a_jour_echecs.json")    # reste sur ce PC
ECHECS_AVANT_AIDE = 2


LIBRE_MINIMUM_MO = 1024        # 2.02 : place libre conseillée pour une mise à jour, par précaution (pas un chiffre mesuré)


def _libre_mo(dossier):
    try:
        return int(shutil.disk_usage(dossier).free // (1024 * 1024))
    except OSError:
        return None


def diagnostiquer(reseau=False):
    """2.02 : pourquoi la mise à jour n'aboutit pas ? Contrôles rapides et sans risque (place libre, droit d'écrire dans le
    dossier temporaire, et si reseau=True : github.com répond-il ?). Rien n'est modifié, rien n'est envoyé.
    Renvoie {"cause": "disque" | "droits" | "reseau" | "", "libre_mo": ..., "ecriture": ..., "reseau": ...}."""
    d = {"libre_mo": _libre_mo(tempfile.gettempdir()), "ecriture": True}
    essai = os.path.join(tempfile.gettempdir(), "Jarvis-essai-ecriture.tmp")
    try:
        with open(essai, "wb") as f:
            f.write(b"ok")
        os.remove(essai)
    except OSError as erreur:
        d["ecriture"] = False
        d["erreur"] = type(erreur).__name__
    if reseau:
        try:
            urllib.request.urlopen(urllib.request.Request("https://github.com", method="HEAD",
                                                          headers={"User-Agent": "Jarvis"}), timeout=8).close()
            d["reseau"] = True
        except Exception:
            d["reseau"] = False
    if d["libre_mo"] is not None and d["libre_mo"] < LIBRE_MINIMUM_MO:
        d["cause"] = "disque"
    elif not d["ecriture"]:
        d["cause"] = "droits"
    elif reseau and d.get("reseau") is False:
        d["cause"] = "reseau"
    else:
        d["cause"] = ""
    return d


def _cause_de(erreur):
    """2.02 : la cause d'après l'erreur reçue pendant le téléchargement ("" si on ne peut pas savoir)."""
    if isinstance(erreur, OSError) and getattr(erreur, "errno", None) == 28:
        return "disque"                                   # plus de place sur le disque
    if isinstance(erreur, PermissionError):
        return "droits"
    if isinstance(erreur, FileNotFoundError):
        return "antivirus"                                # le fichier écrit a disparu avant d'être relu
    if isinstance(erreur, (urllib.error.URLError, TimeoutError)):
        return "reseau"
    if _ecriture_refusee(erreur):
        # 06/12/2026 (PC 921d80, 9 essais) : on n'arrive ici qu'après avoir essayé le dossier temporaire ET les
        # dossiers de secours. Le même fichier refusé partout alors que d'autres s'écrivent : c'est son contenu qui
        # est bloqué, par un antivirus (Windows renvoie alors « Invalid argument »). Ce n'est pas la connexion.
        return "antivirus"
    return ""


def _ecriture_refusee(erreur):
    """04/12/2026 : Windows refuse d'écrire le fichier (« Invalid argument », Errno 22 / WinError 87 ou 123),
    ce n'est ni la connexion ni la place sur le disque."""
    if not isinstance(erreur, OSError) or isinstance(erreur, (urllib.error.URLError, TimeoutError, PermissionError)):
        return False
    return getattr(erreur, "errno", None) == 22 or getattr(erreur, "winerror", None) in (87, 123, 225, 226)


def _dossiers_secours():
    """Autres dossiers où écrire l'installateur quand le dossier temporaire refuse (dans l'ordre)."""
    dossiers = []
    for base in (os.environ.get("LOCALAPPDATA"), os.path.expanduser("~")):
        if base and os.path.isdir(base):
            d = os.path.join(base, "Jarvis-mise-a-jour")
            if d not in dossiers:
                dossiers.append(d)
    return dossiers


PHRASES_CAUSE = {
    "disque": "Ma mise à jour n'arrive pas à s'installer : il n'y a presque plus de place sur ton disque. J'ai ouvert le "
              "Bloc-notes avec les étapes pour en libérer, et la ligne à coller est déjà copiée : Contrôle V.",
    "droits": "Ma mise à jour n'arrive pas à s'installer : son fichier est déjà utilisé ou bloqué, souvent par Windows ou "
              "un antivirus. J'ai ouvert le Bloc-notes avec les étapes pour débloquer, et la ligne à coller est déjà "
              "copiée : Contrôle V.",
    "antivirus": "Ma mise à jour n'arrive pas à s'installer : un antivirus bloque son fichier. Ce n'est pas ta connexion "
                 "Internet. J'ai ouvert le Bloc-notes avec les étapes pour débloquer, et la ligne à coller est déjà "
                 "copiée : Contrôle V.",
    "reseau": "Ma mise à jour n'arrive pas à s'installer : je n'arrive pas à joindre la page officielle, à cause de la "
              "connexion Internet ou d'un antivirus qui me bloque. J'ai ouvert le Bloc-notes avec les étapes à suivre, et "
              "la ligne à coller est déjà copiée : Contrôle V.",
}


def texte_cause(cause, diag=None):
    """2.02 : le paragraphe « ce qui bloque » et ses étapes, selon la cause trouvée. "" si la cause est inconnue."""
    diag = diag or {}
    if cause == "disque":
        libre = diag.get("libre_mo")
        mesure = f" ({libre} Mo libres)" if isinstance(libre, int) else ""
        return ("CE QUI BLOQUE : il n'y a presque plus de place libre sur ton disque" + mesure + ". Jarvis a besoin de "
                "place pour télécharger sa mise à jour (je conseille au moins 1 Go libre, par précaution).\n\n"
                "Pour libérer de la place (Jarvis et tes réglages ne sont pas touchés) :\n"
                "1. Vide la Corbeille : clic droit sur son icône, puis « Vider la corbeille ».\n"
                "2. Appuie sur la touche Windows + I, puis choisis Système, puis Stockage, puis Fichiers temporaires : "
                "coche les fichiers temporaires et la corbeille, puis clique sur « Supprimer les fichiers ».\n"
                "3. Si ce n'est pas assez : désinstalle les programmes que tu n'utilises plus (Paramètres, Applications), "
                "ou déplace tes grosses vidéos et photos sur un disque externe.\n"
                "4. Quand il y a au moins 1 Go de libre, dis « Jarvis, mets-toi à jour ».\n"
                "Si tu n'es pas sûr d'un fichier, ne le supprime pas.\n\n")
    if cause == "droits":
        return ("CE QUI BLOQUE : Windows refuse à Jarvis d'écrire son fichier de mise à jour dans le dossier temporaire. "
                "Souvent, c'est un antivirus qui surveille ce dossier, ou un fichier resté ouvert.\n\n"
                "1. Redémarre l'ordinateur (Démarrer, Alimentation, Redémarrer), puis attends 2 minutes que Jarvis démarre.\n"
                "2. S'il ne se met pas à jour tout seul, fais la solution 1 ci-dessous.\n\n")
    if cause == "reseau":
        return ("CE QUI BLOQUE : ce PC n'arrive pas à joindre la page officielle de Jarvis sur Internet (github.com).\n\n"
                "1. Ouvre ton navigateur et va sur https://github.com . Si la page ne s'ouvre pas, c'est ta connexion : "
                "vérifie le Wi-Fi ou redémarre ta box Internet.\n"
                "2. Si la page s'ouvre, un pare-feu ou un antivirus bloque sans doute Jarvis : va à la solution 3 ci-dessous.\n"
                "3. Quand la connexion est revenue, dis « Jarvis, mets-toi à jour ».\n\n")
    if cause == "antivirus":
        return ("CE QUI BLOQUE : un antivirus bloque le fichier de mise à jour de Jarvis : Windows refuse de l'enregistrer, "
                "ou il disparaît juste après le téléchargement. Ce n'est pas ta connexion Internet. "
                "Va à la solution 3 ci-dessous.\n\n")
    return ""


def texte_aide_blocage(genre="installation", cause="", diag=None):
    """La marche à suivre quand la mise à jour échoue plusieurs fois (Windows, antivirus, connexion)."""
    cause_trouvee = cause
    cause = ("Le téléchargement de la mise à jour a échoué deux fois. Souvent, c'est la connexion Internet, ou un "
             "antivirus qui supprime le fichier dès qu'il arrive." if genre == "telechargement" else
             "La mise à jour s'est lancée deux fois sans aller au bout. Souvent, c'est Windows ou un antivirus qui "
             "bloque le fichier d'installation de Jarvis.")
    precis = texte_cause(cause_trouvee, diag)
    if precis:
        cause = ("Rien n'est cassé : Jarvis continue de marcher dans sa version actuelle.")
    return ("Jarvis n'arrive pas à se mettre à jour.\n\n" + cause + (" Rien n'est cassé : Jarvis continue de marcher "
            "dans sa version actuelle." if not precis else "") + "\n\n" + precis +
            ("Si ça ne suffit pas, voici d'autres solutions, de la plus simple à la plus complète.\n\n" if precis else
             "Voici comment débloquer, de la solution la plus simple à la plus complète.\n\n") +
            "SOLUTION 1 (recommandée, elle marche sur tous les PC) : la ligne à coller dans le Terminal\n"
            "1. Appuie sur la touche Windows + X, puis choisis Terminal (ou Windows PowerShell).\n"
            "2. Copie la ligne ci-dessous, colle-la dans la fenêtre (clic droit), puis appuie sur Entrée :\n\n"
            + LIGNE_INSTALLATION + "\n\n"
            "3. La fenêtre d'installation de Jarvis s'ouvre : choisis « Mettre à jour ». Tes réglages, tes profils et "
            "tes rappels sont gardés.\n\n"
            "SOLUTION 2 : si Windows affiche « Windows a protégé votre ordinateur »\n"
            "Clique sur « Informations complémentaires », puis sur « Exécuter quand même ».\n\n"
            "SOLUTION 3 : si ton antivirus a mis Jarvis de côté\n"
            "- Avec la protection de Windows : ouvre « Sécurité Windows », puis « Protection contre les virus et menaces », "
            "puis « Historique de protection ». Si « Installer-Jarvis » y apparaît comme bloqué ou mis en quarantaine, "
            "choisis de l'autoriser ou de le restaurer.\n"
            "- Avec un autre antivirus (Avast, AVG, Norton, Bitdefender, Kaspersky, McAfee...) : ouvre-le et cherche "
            "la « quarantaine » ou l'« historique des menaces ». Si Installer-Jarvis ou un fichier de C:\\Jarvis y est, "
            "restaure-le et autorise-le.\n"
            "Puis refais la solution 1.\n\n"
            "Ce blocage ne veut pas dire que le fichier est dangereux : Jarvis est un projet personnel et gratuit, sans le "
            "certificat payant que Windows et les antivirus connaissent. Ne désactive pas ton antivirus, et ne colle "
            "jamais dans le Terminal une commande reçue par message, par mail ou trouvée sur un autre site : la ligne "
            "officielle ne contient qu'une adresse, qui commence par https://github.com/" + DEPOT + "/ .\n\n"
            "Si rien ne marche, signale-le : dans les réglages de Jarvis, rubrique Aide, « Signaler un problème ».\n")


def _lire_echecs():
    try:
        with open(FICHIER_ECHECS, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


JOURNAL_INSTALLATEUR = os.path.join(tempfile.gettempdir(), "Jarvis-installation.log")
_MOTS_ERREUR = re.compile(r"erreur|[ée]chou|refus|impossible|bloqu|exception|introuvable|denied|failed|error", re.I)


def _anonyme(texte):
    """Une ligne de journal sans le nom de l'utilisateur ni son dossier personnel."""
    texte = str(texte or "")
    maison = os.path.expanduser("~")
    if maison and len(maison) > 3:
        texte = re.sub(re.escape(maison), "~", texte, flags=re.I)
    nom = os.environ.get("USERNAME") or ""
    if len(nom) > 2:
        texte = re.sub(re.escape(nom), "[nom]", texte, flags=re.I)
    return re.sub(r"\s+", " ", texte).strip()


def _detections_antivirus(depuis):
    """Les alertes de l'antivirus de Windows (Defender) sur un fichier de Jarvis depuis « depuis » (secondes) :
    ["Nom:De:La:Menace (fichier)"]. Lecture seule ; liste vide si Windows ne répond pas."""
    minutes = max(5, min(2 * 24 * 60, int((time.time() - (depuis or time.time() - 3600)) / 60) + 5))
    ps = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8; $d=(Get-Date).AddMinutes(-%d); "
          "try { Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-Windows Defender/Operational'; Id=1116,1117; "
          "StartTime=$d} -ErrorAction Stop | ForEach-Object { $m=$_.Message; if ($m -match '(?i)jarvis') { "
          "$n = if ($m -match 'name=([^&\\s]+)') { $matches[1] } else { '?' }; "
          "$f = if ($m -match '(?i)([\\w.-]*jarvis[\\w.-]*\\.(?:exe|bat|ps1|py|zip|pyd|dll))') { $matches[1] } else { '' }; "
          "$n + '|' + $f } } } catch {}" % minutes)
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True,
                           timeout=25, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000))
        sortie = r.stdout.decode("utf-8", errors="replace")
    except Exception:
        return []
    trouves = []
    for ligne in sortie.splitlines():
        nom, _, fichier = ligne.strip().partition("|")
        if nom:
            texte = _anonyme(nom + (f" ({fichier})" if fichier else ""))[:120]
            if texte not in trouves:
                trouves.append(texte)
    return trouves[:4]


def enqueter_installation(lance_le=0.0, programme=""):
    """Pourquoi l'installation n'a pas abouti ? Contrôles sans risque (rien n'est modifié). Renvoie un petit dict,
    rangé avec les essais ratés : il part dans le rapport et s'affiche dans le Centre de contrôle du créateur."""
    e = {}
    try:
        st = os.stat(JOURNAL_INSTALLATEUR)
        e["journal_apres_lancement"] = (not lance_le) or st.st_mtime >= float(lance_le) - 5
        with open(JOURNAL_INSTALLATEUR, encoding="utf-8", errors="replace") as f:
            lignes = [l for l in f.read().splitlines() if l.strip()][-400:]
        erreurs = [l for l in lignes if _MOTS_ERREUR.search(l)]
        e["erreur"] = _anonyme(erreurs[-1])[:200] if erreurs else ""
        e["fin_journal"] = [_anonyme(l)[:160] for l in lignes[-5:]]
    except OSError:
        e["journal_apres_lancement"] = False
    if programme:
        e["installateur_present"] = os.path.exists(programme)
    try:
        e["antivirus"] = _detections_antivirus(lance_le)
    except Exception:
        e["antivirus"] = []
    if e["antivirus"]:
        e["conclusion"] = "antivirus"
    elif programme and not e.get("installateur_present"):
        e["conclusion"] = "installateur_disparu"
    elif not e.get("journal_apres_lancement"):
        e["conclusion"] = "pas_lance"
    elif e.get("erreur"):
        e["conclusion"] = "erreur_installateur"
    else:
        e["conclusion"] = "inconnue"
    return e


def _enquete_depuis_suivi(suivi=None):
    """L'enquête, d'après le suivi écrit au lancement de l'installateur (moment du lancement, chemin du fichier)."""
    if suivi is None:
        try:
            with open(FICHIER_SUIVI, encoding="utf-8") as f:
                suivi = json.load(f)
        except (OSError, ValueError):
            suivi = {}
    try:
        return enqueter_installation(float(suivi.get("lance_le") or 0), str(suivi.get("programme") or ""))
    except Exception as erreur:
        return {"conclusion": "inconnue", "erreur": "enquête impossible : " + type(erreur).__name__}


def noter_echec(genre, cible=None, ouvrir=True, cause="", enquete=None):
    """Un essai de mise à jour n'a pas abouti. Au 2e essai raté vers la même version, Jarvis explique comment
    débloquer (une seule fois par version) : phrase dite + Bloc-notes avec la marche à suivre + ligne copiée.
    Renvoie True si l'aide vient d'être montrée."""
    global _echec
    cible = cible or (disponible[0] if disponible else "?")
    d = _lire_echecs()
    if d.get("vers") != cible:
        d = {"vers": cible, "echecs": 0, "aide": False}
    d["echecs"] = int(d.get("echecs", 0)) + 1
    d["dernier"] = genre
    montrer = d["echecs"] >= ECHECS_AVANT_AIDE and not d.get("aide")
    try:
        # 2.02 : la cause entre dans le rapport (mise_a_jour_echecs.json). Internet n'est regardé que pour un
        # téléchargement raté : une installation qui n'aboutit pas n'a rien à voir avec la connexion.
        diag = diagnostiquer(reseau=montrer and genre == "telechargement")
    except Exception:
        diag = {"cause": ""}
    if isinstance(enquete, dict):                       # 05/12/2026 : ce que Jarvis a trouvé après l'installation ratée
        d["enquete"] = enquete
        if enquete.get("conclusion") in ("antivirus", "installateur_disparu") and not cause:
            cause = "antivirus"
    cause = diag.get("cause") if diag.get("cause") == "disque" else (cause or diag.get("cause") or d.get("cause") or "")
    d["cause"] = cause
    d["diagnostic"] = {k: v for k, v in diag.items() if k != "cause"}
    if montrer:
        d["aide"] = True
    try:
        with open(FICHIER_ECHECS, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
    except OSError:
        pass
    _noter(f"Mise à jour vers {cible} : essai raté n° {d['echecs']} ({genre}).")
    if not montrer:
        return False
    _echec = PHRASES_CAUSE.get(cause) or ("Ma mise à jour n'arrive pas à s'installer : Windows ou ton antivirus la bloque sans doute. "
              "J'ai ouvert le Bloc-notes avec la marche à suivre pour la débloquer, et la ligne à coller est déjà "
              "copiée : Contrôle V.")
    if ouvrir:
        try:
            copie = subprocess.Popen(["clip"], stdin=subprocess.PIPE,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000))
            copie.communicate(LIGNE_INSTALLATION.encode("ascii"), timeout=10)
        except Exception:
            pass
        try:
            _ouvrir_aide(texte_aide_blocage(genre, cause, d.get("diagnostic")))
        except Exception as erreur:
            _noter("Bloc-notes impossible :", erreur)
    return True


def oublier_echecs():
    try:
        os.remove(FICHIER_ECHECS)
    except OSError:
        pass


def lire_empreintes(notes):
    """Les empreintes SHA-256 écrites dans les notes d'une version : {nom du fichier: empreinte en majuscules}."""
    return {nom: valeur.upper() for nom, valeur in
            re.findall(r"\|\s*(Installer-Jarvis\.(?:exe|bat))\s*\|\s*`?([0-9A-Fa-f]{64})`?\s*\|", notes or "")}


def _empreinte(chemin):
    import hashlib
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for morceau in iter(lambda: f.read(1 << 20), b""):
            h.update(morceau)
    return h.hexdigest().upper()


def controler_empreinte(chemin):
    """Le fichier téléchargé est-il bien celui qui est publié ? Lève ValueError sinon. L'empreinte vient du manifeste
    signé (obligatoire depuis la 1.69) ; sans manifeste vérifié, rien n'est accepté."""
    if _manifeste is None:
        raise ValueError("aucun manifeste signé vérifié pour cette mise à jour")
    attendue = str((_manifeste.get("publication") or {}).get(os.path.basename(chemin)) or "").upper()
    if not attendue:
        try:
            os.remove(chemin)
        except OSError:
            pass
        raise ValueError(f"{os.path.basename(chemin)} n'est pas dans le manifeste signé")
    if _empreinte(chemin) != attendue:
        try:
            os.remove(chemin)
        except OSError:
            pass
        raise ValueError("le fichier téléchargé ne correspond pas à celui qui est publié (empreinte SHA-256 différente)")
    return True


def version_refusee():
    """La version qui ne démarrait pas sur ce PC (le gardien est revenu à la précédente) : on ne la réinstalle pas."""
    try:
        with open(FICHIER_RETOUR, encoding="utf-8") as f:
            return str(json.load(f).get("refusee") or "")
    except (OSError, ValueError, AttributeError):
        return ""


def _noter_modules_avant():
    """15/12/2026 : la liste exacte des modules Python (nom==version) est gardée avec les programmes d'avant : si la
    nouvelle version ne démarre pas, le gardien remet aussi les modules qui ont changé (jarvis_gardien.remettre_modules).
    Rien de bloquant : sans liste, la mise à jour se fait comme avant."""
    python = jarvis_config.chemin("python-env", "Scripts", "python.exe")
    if not os.path.isfile(python):
        return False
    try:
        r = subprocess.run([python, "-m", "pip", "freeze", "--disable-pip-version-check", "--exclude-editable"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        lignes = sorted(l.strip() for l in (r.stdout or "").splitlines()
                        if "==" in l and " @ " not in l and not l.strip().startswith(("#", "-"))
                        and l.split("==")[0].strip().lower() not in ("pip", "setuptools", "wheel"))
        if r.returncode != 0 or not lignes:
            raise OSError(f"pip freeze : code {r.returncode}")
        with open(os.path.join(DOSSIER_PRECEDENT, "modules_avant.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(lignes) + "\n")
        return True
    except (OSError, subprocess.SubprocessError) as erreur:
        _noter("Liste des modules Python d'avant non notée :", erreur)
        return False


def _effacer_copie():
    """Efface version_precedente ; vrai seulement si le dossier a vraiment disparu."""
    def lecture_seule(fonction, chemin_, _info):
        try:
            os.chmod(chemin_, stat.S_IWRITE)
            fonction(chemin_)
        except OSError:
            pass
    shutil.rmtree(DOSSIER_PRECEDENT, onerror=lecture_seule)
    return not os.path.isdir(DOSSIER_PRECEDENT)


def sauvegarder_version(cible=None):
    """Avant une mise à jour : copie les programmes actuels (jarvis_*.py, moins de 2 Mo) dans version_precedente.
    Si la nouvelle version ne démarre pas, le gardien les remet en place. Renvoie le nombre de fichiers copiés
    (0 = pas de copie, et aucune copie d'une AUTRE version ne reste : jamais de retour vers une mauvaise version)."""
    source = jarvis_config.chemin()
    try:
        if not _effacer_copie():
            # l'ancienne copie ne part pas : on la rend inutilisable plutôt que de la mélanger avec la nouvelle
            try:
                os.remove(os.path.join(DOSSIER_PRECEDENT, "version.json"))
            except OSError:
                pass
            _noter("Sauvegarde de la version actuelle impossible : l'ancienne copie ne peut pas être effacée.")
            return 0
        os.makedirs(DOSSIER_PRECEDENT, exist_ok=True)
        n = 0
        empreintes = {}
        for nom in os.listdir(source):
            if nom.startswith("jarvis_") and nom.endswith(".py"):
                shutil.copy2(os.path.join(source, nom), os.path.join(DOSSIER_PRECEDENT, nom))
                with open(os.path.join(DOSSIER_PRECEDENT, nom), "rb") as copie:      # 17/12/2026 : empreinte de ce qui est VRAIMENT copié
                    empreintes[nom] = hashlib.sha256(copie.read()).hexdigest()
                n += 1
        with open(os.path.join(DOSSIER_PRECEDENT, "version.json"), "w", encoding="utf-8") as f:
            json.dump({"version": version_actuelle(), "vers": cible, "quand": int(time.time()), "fichiers": n,
                       "empreintes": empreintes}, f)
        _noter_modules_avant()
        return n
    except OSError as erreur:
        _noter("Sauvegarde de la version actuelle impossible :", erreur)
        _effacer_copie()                                   # jamais une sauvegarde à moitié faite
        return 0


def sauvegarder_avant_maj(cible=None):
    """17/12/2026 : un essai de plus si la copie échoue, et une ligne claire dans le journal si la mise à jour part
    quand même sans copie de sécurité (elle ne doit pas être bloquée pour autant : un PC qui ne peut jamais copier
    resterait sinon sans mise à jour). L'installation a son propre retour en arrière pendant qu'elle s'exécute."""
    n = sauvegarder_version(cible)
    if not n:
        time.sleep(0.3)
        n = sauvegarder_version(cible)
    if not n:
        _noter("Mise à jour lancée SANS copie de sécurité de la version actuelle (retour automatique impossible si la "
               "nouvelle version ne démarre pas).")
    return n


# ---------- Mise à jour sans installateur (07/12/2026) ----------
# Un antivirus ou Windows bloque parfois Installer-Jarvis.exe (« Permission denied », « stratégie de contrôle
# d'application »). Quand la nouvelle version le permet (« mise_a_jour_directe » dans son manifeste SIGNÉ), Jarvis
# télécharge lui-même le code de la version, vérifie chaque fichier avec le manifeste, le range dans
# « mise_a_jour_prete », puis jarvis_appliquer_maj.py (avec le Python de Jarvis, aucun .exe) l'arrête, remplace les
# fichiers, et le relance. Au moindre souci, les anciens fichiers sont remis et l'installateur prend le relais.
DOSSIER_PRETE = jarvis_config.chemin("mise_a_jour_prete")
RESULTAT_DIRECTE = jarvis_config.chemin("mise_a_jour_directe.json")      # écrit par jarvis_appliquer_maj.py


def a_copier(relatif):
    """Les fichiers que l'installateur met dans le dossier de Jarvis (même règle que A-Copier dans corps.ps1)."""
    if relatif.startswith("docs/"):
        return True
    if "/" in relatif:
        return False
    return ((relatif.startswith("jarvis_") and relatif.endswith(".py")) or relatif.endswith(".md")
            or relatif in ("requirements.txt", "requirements-ps5.txt", "config.exemple.json", ".gitignore"))


def _reprise_coupee(cible, reserver=False):
    """Le gardien restaure le code. Seule une offre encore présente et signée a droit à une reprise."""
    import jarvis_maj_coupee as reprise
    dossier = os.path.dirname(RESULTAT_DIRECTE)
    etat = reprise.etat_reprise(dossier, cible)
    if not etat:
        return True
    if etat != "attente":
        return False
    if not reserver:
        return True
    if not disponible or _nombres(cible) != _nombres(disponible[0]):
        return False
    if _nombres(cible) in (_nombres(version_refusee()), _nombres(signature_refusee())):
        return False
    return reprise.reserver_reprise(dossier, cible)


def directe_ratee(cible):
    """Vrai si la mise à jour directe vers cette version a déjà échoué ici (l'installateur prend alors le relais)."""
    try:
        with open(RESULTAT_DIRECTE, encoding="utf-8") as f:
            r = json.load(f)
        return not r.get("ok") and _nombres(str(r.get("version"))) == _nombres(cible)
    except (OSError, ValueError, AttributeError):
        return False


def directe_possible(m, cible):
    if os.environ.get("JARVIS_SANS_MAJ_DIRECTE") or not isinstance(m, dict) or m.get("mise_a_jour_directe") is not True:
        return False
    if directe_ratee(cible):
        _noter("Mise à jour directe déjà ratée vers cette version : l'installateur prend le relais.")
        return False
    return (os.path.exists(jarvis_config.chemin("python-env", "Scripts", "pythonw.exe"))
            and os.path.exists(jarvis_config.chemin("jarvis_appliquer_maj.py")))


def _code_de_la_version(m):
    """{chemin relatif : octets} des fichiers à copier, pris dans l'archive de la version sur GitHub
    (ou dans JARVIS_MAJ_SOURCE pour les essais)."""
    fichiers = {}
    source = os.environ.get("JARVIS_MAJ_SOURCE")
    if source:
        for racine, _dossiers, noms in os.walk(source):
            for nom in noms:
                rel = os.path.relpath(os.path.join(racine, nom), source).replace("\\", "/")
                if a_copier(rel):
                    with open(os.path.join(racine, nom), "rb") as f:
                        fichiers[rel] = f.read()
        return fichiers
    import io
    import zipfile
    adresse = f"https://github.com/{DEPOT}/archive/refs/tags/{m['etiquette']}.zip"
    with zipfile.ZipFile(io.BytesIO(_telecharger(adresse, 180))) as archive:
        for info in archive.infolist():
            if info.is_dir() or "/" not in info.filename:
                continue
            rel = info.filename.split("/", 1)[1]          # sans le dossier « Projet-v2.07/ » de GitHub
            if rel and a_copier(rel):
                fichiers[rel] = archive.read(info)
    return fichiers


def preparer_directe(m):
    """Télécharge, vérifie et range la nouvelle version dans mise_a_jour_prete. Renvoie le plan. ValueError si un
    fichier n'est pas exactement celui de la version signée (rien n'est alors gardé)."""
    attendus = {rel: str(h).upper() for rel, h in (m.get("code") or {}).items() if a_copier(rel)}
    if not any(rel.startswith("jarvis_") for rel in attendus):
        raise ValueError("le manifeste ne liste aucun programme")
    fichiers = _code_de_la_version(m)
    plan = {}
    for rel, donnees in fichiers.items():
        if rel not in attendus:
            raise ValueError(f"le fichier {rel} n'est pas dans la version signée")
        if empreinte_canonique(rel, donnees) != attendus[rel]:
            raise ValueError(f"le fichier {rel} a été modifié depuis la signature (empreinte différente)")
        plan[rel] = attendus[rel]
    manquants = sorted(set(attendus) - set(plan))
    if manquants:
        raise ValueError(f"il manque {len(manquants)} fichier(s) de la version signée, dont {manquants[0]}")

    def change(nom):
        try:
            with open(jarvis_config.chemin(nom), "rb") as f:
                return empreinte_canonique(nom, f.read()) != attendus.get(nom)
        except OSError:
            return True
    shutil.rmtree(DOSSIER_PRETE, ignore_errors=True)
    for rel, donnees in fichiers.items():
        chemin = os.path.join(DOSSIER_PRETE, "fichiers", *rel.split("/"))
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        with open(chemin, "wb") as f:
            f.write(donnees)
    contenu = {"version": str(m.get("version") or ""), "etiquette": m.get("etiquette"), "depuis": version_actuelle(),
               "fichiers": plan, "modules": change("requirements.txt"), "modules_ps5": change("requirements-ps5.txt")}
    with open(os.path.join(DOSSIER_PRETE, "plan.json"), "w", encoding="utf-8") as f:
        json.dump(contenu, f, ensure_ascii=False, indent=1)
    _noter(f"Mise à jour directe : {len(plan)} fichiers téléchargés et vérifiés"
           f"{', nouveaux modules Python' if contenu['modules'] else ''}.")
    return contenu


def _lancer_directe(cible, plan):
    """Programme jarvis_appliquer_maj.py (qui arrête Jarvis, remplace les fichiers et le relance). Renvoie la phrase."""
    global _installation_lancee_le, lancee
    dossier = jarvis_config.chemin()
    try:
        os.remove(RESULTAT_DIRECTE)
    except OSError:
        pass
    try:
        with open(FICHIER_SUIVI, "w", encoding="utf-8") as f:
            json.dump({"depuis": version_actuelle(), "vers": cible, "quand": time.strftime("%d/%m/%Y %H:%M"),
                       "lance_le": time.time(), "programme": "mise à jour directe"}, f)
    except OSError:
        pass

    def lancer():
        global lancee
        sauvegarder_avant_maj(cible)           # si la nouvelle version ne démarre pas, le gardien revient à celle-ci
        try:
            subprocess.Popen([jarvis_config.chemin("python-env", "Scripts", "pythonw.exe"),
                              jarvis_config.chemin("jarvis_appliquer_maj.py"), dossier],
                             cwd=dossier, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000))
            _noter("Mise à jour directe lancée (sans installateur).")
        except OSError as erreur:
            _noter("Lancement de la mise à jour directe refusé :", erreur)
            lancee = False
            try:                                # l'essai suivant passera par l'installateur
                with open(RESULTAT_DIRECTE, "w", encoding="utf-8") as f:
                    json.dump({"ok": False, "version": cible, "erreur": str(erreur)[:200], "quand": int(time.time())}, f)
            except OSError:
                pass
    _installation_lancee_le = time.time()
    minuteur = threading.Timer(ATTENTE_AVANT_INSTALLATION, lancer)
    minuteur.daemon = True
    minuteur.start()
    return (f"Je lance la mise à jour vers la version {cible}. Je vais m'arrêter un instant, "
            "puis je redémarrerai tout seul.")


def _ecrire_installateur(programme):
    """Télécharge l'installateur dans `programme` et le contrôle (forme, taille, empreinte signée). Lève une erreur sinon."""
    requete = urllib.request.Request(_installateur or INSTALLATEUR, headers={"User-Agent": "Jarvis"})
    with urllib.request.urlopen(requete, timeout=60) as r, open(programme, "wb") as f:
        f.write(r.read())
    with open(programme, "rb") as f:                   # FileNotFoundError ici : le fichier écrit a disparu (antivirus ?)
        if f.read(2) != b"MZ" or os.path.getsize(programme) < 50_000:
            raise ValueError("le fichier téléchargé n'est pas l'installateur")
    if controler_empreinte(programme):
        _noter("Mise à jour : empreinte SHA-256 de l'installateur vérifiée.")


def _installateur_tourne():
    """2.02 : un Installer-Jarvis*.exe est-il en train de tourner ? (alors son fichier est verrouillé, c'est normal)"""
    try:
        sortie = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Installer-Jarvis*", "/FO", "CSV", "/NH"], capture_output=True,
                                text=True, encoding="oem" if os.name == "nt" else "utf-8", errors="replace", timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000))
        if sortie.returncode:
            return True  # état inconnu, ne jamais doubler une installation
        return "installer-jarvis" in (sortie.stdout or "").lower()
    except Exception:
        return True            # on ne sait pas : on garde le comportement prudent d'avant (rien n'est relancé)


INSTALLATEUR_BLOQUE_S = 1200       # une installation dure une à deux minutes : au bout de 20, l'installateur est bloqué


def _arreter_installateur_bloque():
    """2.04 (rapport du PC b5c708, 04/12/2026) : un Installer-Jarvis resté ouvert depuis plus de 20 minutes garde le
    fichier verrouillé et empêche toute mise à jour (« fichier déjà utilisé » pendant des heures). Il est arrêté.
    Seulement les installateurs de Jarvis, jamais un autre programme. Renvoie le nombre d'installateurs arrêtés."""
    try:
        import psutil
    except Exception:
        return 0
    arretes = 0
    for p in psutil.process_iter(["name", "create_time"]):
        try:
            if (str(p.info.get("name") or "").lower().startswith("installer-jarvis")
                    and time.time() - float(p.info.get("create_time") or time.time()) > INSTALLATEUR_BLOQUE_S):
                p.kill()
                arretes += 1
        except Exception:
            continue
    return arretes


def installer():
    """Télécharge l'installateur de la dernière version et le lance en mode « mise à jour », sans question.
    Renvoie la phrase à dire."""
    global _annoncee, lancee, _telechargement_rate, _installation_lancee_le
    if programme_d_un_autre_compte():              # avant tout téléchargement, fichier ou état changé
        _noter("Mise à jour : programmes d'un autre compte Windows, rien n'est lancé.")
        return PHRASE_AUTRE_COMPTE
    # 2.0 : l'installateur d'une première demande tourne encore (« mets-toi à jour » redit, ou mise à jour forcée) :
    # rien n'est retéléchargé ni relancé, sinon le fichier est verrouillé (« Permission denied »)
    if _installation_lancee_le and time.time() - _installation_lancee_le < NOUVEL_ESSAI_INSTALLATION:
        _noter("Mise à jour : déjà en cours, pas de second lancement.")
        return "La mise à jour est déjà en cours : je m'arrête dans un instant, puis je redémarre tout seul."
    _telechargement_rate = False
    _annoncee = True          # la mise à jour est lancée : ne plus proposer « tu veux que je l'installe ? »
    lancee = True
    cible = disponible[0] if disponible else "la plus récente"
    dossier = os.path.join(tempfile.gettempdir(), "Jarvis-mise-a-jour")
    os.makedirs(dossier, exist_ok=True)
    programme = os.path.join(dossier, "Installer-Jarvis.exe")
    # 1.69 : rien n'est téléchargé ni lancé sans un manifeste signé par TonyNio
    try:
        _m, octets_manifeste, octets_signature = charger_manifeste(disponible[0] if disponible else None)
        with open(os.path.join(dossier, "manifeste.json"), "wb") as f:
            f.write(octets_manifeste)
        with open(os.path.join(dossier, "manifeste.sig"), "wb") as f:
            f.write(octets_signature)
        _noter(f"Mise à jour : manifeste signé vérifié (clé {_m.get('_cle')}, {len(_m.get('code') or {})} fichiers).")
    except Exception as erreur:
        return _refuser_signature(cible, erreur)
    if not _reprise_coupee(_m.get("version") or cible, reserver=True):
        lancee = False
        _noter("Mise à jour : reprise automatique refusée ou déjà effectuée, version actuelle conservée.")
        return "Je garde la version actuelle. La mise à jour interrompue ne sera pas relancée automatiquement."
    # 07/12/2026 : d'abord sans installateur, quand la nouvelle version le permet (aucun .exe à bloquer)
    if directe_possible(_m, cible):
        try:
            plan = preparer_directe(_m)
            return _lancer_directe(cible, plan)
        except ValueError as erreur:                 # un fichier différent de la version signée : refus, comme avant
            if re.search(r"signée|empreinte|modifié|manque", str(erreur)):
                shutil.rmtree(DOSSIER_PRETE, ignore_errors=True)
                return _refuser_signature(cible, erreur)
            _noter("Mise à jour directe impossible, l'installateur prend le relais :", erreur)
        except Exception as erreur:                  # Internet, disque... : l'installateur habituel prend le relais
            _noter("Mise à jour directe impossible, l'installateur prend le relais :", type(erreur).__name__, erreur)
        shutil.rmtree(DOSSIER_PRETE, ignore_errors=True)
    for ancien in glob.glob(os.path.join(dossier, "Installer-Jarvis-*.exe")):       # 2.02 : les fichiers à autre nom d'avant
        try:
            if time.time() - os.path.getmtime(ancien) > 86400:
                os.remove(ancien)
        except OSError:
            pass
    erreur_dl = None
    try:
        _ecrire_installateur(programme)
    except Exception as e:
        erreur_dl = e
    if isinstance(erreur_dl, PermissionError) and not _installateur_tourne():
        # 2.02 : aucun installateur ne tourne : le fichier est tenu par autre chose (un antivirus qui l'analyse, un reste
        # d'un essai précédent). On le télécharge sous un autre nom plutôt que de rester bloqué sur « Permission denied ».
        programme = os.path.join(dossier, f"Installer-Jarvis-{int(time.time())}.exe")
        _noter("Mise à jour : le fichier habituel est tenu par autre chose, nouvel essai sous un autre nom.")
        erreur_dl = None
        try:
            _ecrire_installateur(programme)
        except Exception as e:
            erreur_dl = e
    if _ecriture_refusee(erreur_dl):
        # 04/12/2026 (rapport du PC 4c2f22, 4 fois) : « [Errno 22] Invalid argument » en écrivant dans le dossier
        # temporaire (souvent un antivirus qui protège ce dossier, ou un dossier TEMP mal réglé). On essaie ailleurs.
        _noter("Mise à jour : écriture refusée dans le dossier temporaire, nouvel essai dans un autre dossier :", erreur_dl)
        for autre in _dossiers_secours():
            try:
                os.makedirs(autre, exist_ok=True)
                programme = os.path.join(autre, f"Installer-Jarvis-{int(time.time())}.exe")
                _ecrire_installateur(programme)
                erreur_dl = None
                _noter("Mise à jour : installateur écrit dans le dossier de secours.")
                break
            except Exception as e:
                erreur_dl = e
    seulement_lot = None
    try:
        if erreur_dl is not None:
            raise erreur_dl
    except Exception as erreur:
        # 07/12/2026 (PC 50705c : 19 essais « Permission denied », 47e594) : un antivirus refuse d'ENREGISTRER le .exe.
        # Avant, Jarvis abandonnait ; le .bat (lancé par cmd.exe, signé par Microsoft) ne servait que si Windows
        # refusait de LANCER le .exe. Maintenant, le même installateur en .bat prend le relais dans les deux cas.
        if not (isinstance(erreur, PermissionError) and _installateur_tourne()) and (
                isinstance(erreur, PermissionError) or _cause_de(erreur) in ("antivirus", "droits")):
            seulement_lot = _telecharger_lot(dossier)
            if seulement_lot:
                _noter("Mise à jour : le .exe ne peut pas être enregistré (", type(erreur).__name__, erreur,
                       ") : le même installateur en .bat prend le relais.")
                erreur = None
    if erreur_dl is not None and not seulement_lot:
        erreur = erreur_dl
        if isinstance(erreur, PermissionError) and _installateur_tourne():   # 2.0 : installateur déjà lancé : pas la connexion
            lancee = False
            if _arreter_installateur_bloque():
                _noter("Mise à jour : un installateur bloqué depuis plus de 20 minutes a été arrêté ; nouvel essai ensuite.")
                return ("Une ancienne mise à jour était restée bloquée : je l'ai arrêtée. "
                        "Je réessaie dans quelques minutes, ou redemande-le-moi.")
            _noter("Mise à jour : le fichier de l'installateur est déjà utilisé, rien n'est relancé :", erreur)
            return ("Le fichier de la mise à jour est déjà utilisé, sans doute par une mise à jour déjà en cours. "
                    "Attends une minute : si je ne redémarre pas, redemande-le-moi.")
        if isinstance(erreur, PermissionError):
            # 2.02 : bloqué même sous un autre nom, sans installateur qui tourne : Windows ou un antivirus tient le
            # fichier. Ce n'est pas la connexion : on le dit, et l'essai raté compte pour l'aide (cause « droits »).
            lancee = False
            _noter("Mise à jour : fichier bloqué même sous un autre nom :", erreur)
            if noter_echec("telechargement", cible, cause="droits"):
                return echec_a_dire()
            return ("Le fichier de la mise à jour est déjà utilisé ou bloqué par autre chose sur ton PC, souvent un "
                    "antivirus qui l'analyse. Réessaie dans quelques minutes, ou redémarre l'ordinateur.")
        if isinstance(erreur, ValueError) and re.search(r"empreinte|manifeste", str(erreur)):
            return _refuser_signature(cible, erreur)        # installateur différent de celui qui est signé
        _telechargement_rate = True
        _noter("Téléchargement de la mise à jour impossible :", erreur)
        cause = _cause_de(erreur)
        if noter_echec("telechargement", cible, cause=cause):
            return echec_a_dire()
        if cause == "disque":
            return "Je n'arrive pas à télécharger la mise à jour : il n'y a presque plus de place sur ton disque."
        if cause == "antivirus":                    # 06/12/2026 : jamais « vérifie la connexion » dans ce cas
            return ("Je n'arrive pas à enregistrer le fichier de ma mise à jour : un antivirus le bloque sans doute. "
                    "Ce n'est pas ta connexion Internet. Je réessaie dans quelques minutes ; si ça recommence, "
                    "je t'ouvre la marche à suivre pour le débloquer.")
        if cause == "droits":
            return ("Windows refuse d'enregistrer le fichier de ma mise à jour, souvent à cause d'un antivirus. "
                    "Ce n'est pas ta connexion Internet. Réessaie dans quelques minutes, ou redémarre l'ordinateur.")
        return "Je n'arrive pas à télécharger la mise à jour. Vérifie la connexion Internet, puis redemande-le-moi."
    try:
        with open(FICHIER_SUIVI, "w", encoding="utf-8") as f:
            json.dump({"depuis": version_actuelle(), "vers": cible, "quand": time.strftime("%d/%m/%Y %H:%M"),
                       "lance_le": time.time(), "programme": seulement_lot or programme}, f)
    except OSError:
        pass
    source_essai = os.environ.get("JARVIS_MAJ_SOURCE")     # essais : fichiers pris dans un dossier local
    environnement = {k: v for k, v in os.environ.items() if not k.startswith("JARVIS_")}
    environnement.update(JARVIS_AUTO="1", JARVIS_ACTION="1", JARVIS_OK="o", JARVIS_SANS_VOIX="1", JARVIS_FENETRE_MAJ="1")
    if source_essai:
        environnement["JARVIS_SOURCE"] = source_essai
    if _etiquette:
        environnement["JARVIS_ETIQUETTE"] = _etiquette
    # le manifeste déjà vérifié : l'installateur le revérifie, puis contrôle chaque fichier du code téléchargé
    environnement["JARVIS_MANIFESTE"] = os.path.join(dossier, "manifeste.json")
    environnement["JARVIS_MANIFESTE_SIG"] = os.path.join(dossier, "manifeste.sig")

    def lancer():
        # Une fenêtre montre l'avancée ; l'installateur arrête Jarvis, le met à jour, puis le relance
        global _echec, _bloquee_par_windows, _installation_lancee_le
        # console cachée : seule la fenêtre claire d'avancement se voit (le journal installation.log garde tout)
        drapeaux = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        sauvegarder_avant_maj(cible)           # si la nouvelle version ne démarre pas, le gardien revient à celle-ci
        if not seulement_lot:                  # (07/12/2026 : .exe impossible à enregistrer : directement le .bat)
            try:
                subprocess.Popen([programme], cwd=dossier, env=environnement, creationflags=drapeaux)
                _noter("Mise à jour : installateur .exe lancé (accepté par Windows).")
                return
            except OSError as erreur:
                # Windows (Contrôle intelligent des applications) peut refuser un .exe neuf : on lance alors le même
                # installateur en fichier .bat, que cmd.exe (signé par Microsoft) accepte
                _noter("Lancement de l'installateur refusé par Windows :", erreur)
        try:
            lot = seulement_lot or _telecharger_lot(dossier)
            if lot:
                interpreteur = os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "System32", "cmd.exe")
                subprocess.Popen([interpreteur, "/c", lot], cwd=dossier, env=environnement, creationflags=drapeaux)
                _noter("Mise à jour : installateur .bat lancé via cmd.exe (le .exe avait été "
                       + ("bloqué à l'enregistrement)." if seulement_lot else "refusé)."))
                return
        except OSError as erreur:
            _noter("Lancement de l'installateur (.bat) refusé aussi :", erreur)
        _noter("Mise à jour : .exe et .bat refusés par Windows, Bloc-notes ouvert avec la marche à suivre.")
        _bloquee_par_windows = True
        _installation_lancee_le = 0.0              # rien ne tourne : une nouvelle demande peut relancer
        _echec = ("Windows a bloqué la mise à jour. Je reste en version " + version_actuelle() +
                  ". J'ai ouvert le Bloc-notes avec la marche à suivre : lis-le, la ligne à coller y est "
                  "(elle est aussi copiée : Contrôle V).")
        try:
            copie = subprocess.Popen(["clip"], stdin=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            copie.communicate(LIGNE_INSTALLATION.encode("ascii"), timeout=10)
        except Exception:
            pass
        try:
            _ouvrir_aide()
        except Exception as erreur:
            _noter("Bloc-notes impossible :", erreur)
            try:
                subprocess.Popen(["explorer.exe", "/select,", programme])
            except OSError:
                pass
    _installation_lancee_le = time.time()            # 2.0 : à partir d'ici, une 2e demande ne relance rien
    minuteur = threading.Timer(ATTENTE_AVANT_INSTALLATION, lancer)
    minuteur.daemon = True
    minuteur.start()
    version = f"la version {cible}" if disponible else "la dernière version"
    return (f"Je lance la mise à jour vers {version}. Je vais m'arrêter quelques minutes, "
            "puis je redémarrerai tout seul.")


def _refuser_signature(cible, erreur):
    """Mise à jour non signée, mal signée, ou fichier différent du manifeste : rien n'est lancé, Jarvis reste tel quel."""
    global lancee, disponible, forcee, _telechargement_rate
    lancee = False
    _telechargement_rate = False
    if not isinstance(erreur, ValueError):       # panne de réseau, GitHub qui ne répond pas : pas une question de sécurité
        _noter("Téléchargement du manifeste de la mise à jour impossible :", erreur)
        _telechargement_rate = True
        if noter_echec("telechargement", cible):     # comme un téléchargement raté de l'installateur
            return echec_a_dire()
        return "Je n'arrive pas à télécharger la mise à jour. Vérifie la connexion Internet, puis redemande-le-moi."
    _noter("Mise à jour REFUSÉE (sécurité) :", erreur)
    try:
        with open(FICHIER_SIGNATURE, "w", encoding="utf-8") as f:
            json.dump({"version": cible, "quand": time.time(), "raison": str(erreur)[:200]}, f, ensure_ascii=False)
    except OSError:
        pass
    try:
        import jarvis_rapports
        jarvis_rapports.erreur("signature", texte=f"mise à jour {cible} refusée : {erreur}")
    except Exception:
        pass
    disponible = None
    forcee = False
    return (f"Je n'installe pas la version {cible} : elle n'a pas la signature de TonyNio, ou un de ses fichiers "
            f"a été modifié. Par sécurité, je reste en version {version_actuelle()}.")


_echec = None


def echec_a_dire():
    """La phrase à dire une seule fois si Windows a refusé de lancer l'installateur, sinon None."""
    global _echec
    phrase, _echec = _echec, None
    return phrase


def _telecharger_lot(dossier):
    """Télécharge Installer-Jarvis.bat de la même version (même contenu que le .exe). Renvoie son chemin, ou None."""
    adresse = (_installateur or INSTALLATEUR).rsplit("/", 1)[0] + "/Installer-Jarvis.bat"
    lot = os.path.join(dossier, "Installer-Jarvis.bat")
    try:
        requete = urllib.request.Request(adresse, headers={"User-Agent": "Jarvis"})
        with urllib.request.urlopen(requete, timeout=60) as r, open(lot, "wb") as f:
            f.write(r.read())
        controler_empreinte(lot)
        return lot if os.path.getsize(lot) > 20_000 else None
    except Exception as erreur:
        _noter("Téléchargement de l'installateur .bat impossible :", erreur)
        return None


def notes_de(version):
    """Les notes de la version publiées sur GitHub, ou « » si on n'y arrive pas."""
    try:
        requete = urllib.request.Request(f"https://api.github.com/repos/{DEPOT}/releases/tags/v{version}",
                                         headers={"User-Agent": "Jarvis", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(requete, timeout=4) as r:
            return str(json.load(r).get("body") or "")
    except Exception:
        return ""


def notes_depuis(depuis, actuelle):
    """[(version, notes)] de toutes les versions publiées après « depuis » jusqu'à « actuelle » comprise, pour que
    quelqu'un qui saute des mises à jour reçoive quand même les remerciements des versions sautées.
    Sans réponse de GitHub : seulement les notes de la version actuelle."""
    try:
        requete = urllib.request.Request(f"https://api.github.com/repos/{DEPOT}/releases?per_page=30",
                                         headers={"User-Agent": "Jarvis", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(requete, timeout=5) as r:
            liste = json.load(r)
        trouvees = []
        for rel in liste:
            v = str(rel.get("tag_name") or "").lstrip("v")
            if (v and not rel.get("draft") and _nombres(depuis) < _nombres(v) <= _nombres(actuelle)):
                trouvees.append((v, str(rel.get("body") or "")))
        if trouvees:
            return sorted(trouvees, key=lambda x: _nombres(x[0]))
    except Exception:
        pass
    notes = notes_de(actuelle)
    return [(actuelle, notes)] if notes else []


def _vous():
    try:
        import jarvis_local
        return bool(jarvis_local._vous())
    except Exception:
        return False


def merci_utilisateur(notes):
    """Après une mise à jour : une phrase pour dire que son signalement ou sa suggestion a bien été reçu(e), et
    pris(e) en compte si cette version le dit (ligne cachée des notes : <!-- jarvis-merci: probleme=1a2b3c,4d5e6f
    idee=1a2b3c --> ; ce sont les six premiers caractères du numéro anonyme du PC, rien de personnel).
    Ne dit que ce qui est vrai : « reçu » seulement si l'envoi a réussi depuis ce PC. « » si rien à dire.
    Remet à zéro le décompte des messages envoyés."""
    try:
        import jarvis_rapports
        mon_id = str(jarvis_rapports.valeur("id") or "")[:6]
        envoyes = jarvis_rapports.valeur("messages_envoyes") or {}
        corriges, idees = set(), set()
        for genre, liste in re.findall(r"(probleme|idee)=([0-9a-f,]+)", notes or ""):
            (corriges if genre == "probleme" else idees).update(x for x in liste.split(",") if x)
        vous = _vous()
        phrases = []
        if mon_id and mon_id in corriges:
            phrases.append("Le problème que vous avez signalé est corrigé dans cette version." if vous
                           else "Le problème que tu as signalé est corrigé dans cette version.")
        elif envoyes.get("probleme"):
            phrases.append("Votre signalement a bien été reçu." if vous else "Ton signalement a bien été reçu.")
        if mon_id and mon_id in idees:
            phrases.append("Votre suggestion d'amélioration a été prise en compte dans cette version." if vous
                           else "Ta suggestion d'amélioration a été prise en compte dans cette version.")
        elif envoyes.get("idee"):
            phrases.append("Votre suggestion a bien été reçue." if vous else "Ta suggestion a bien été reçue.")
        if envoyes:
            jarvis_rapports.regler("messages_envoyes", {})
        if phrases:
            phrases.append("Merci, c'est grâce à vous que je m'améliore." if vous
                           else "Merci, c'est grâce à toi que je m'améliore.")
        return " ".join(phrases)
    except Exception:
        return ""


def nouveautes_de(version, notes=None, maximum=3):
    """Les titres des nouveautés d'une version, en une courte phrase (« tous les navigateurs, toutes les boîtes
    mail et tous les agendas »), lus dans ses notes sur GitHub (les lignes « - **Titre** : … »). « » si rien."""
    if notes is None:
        notes = notes_de(version)
        if not notes:
            return ""
    titres = []
    for titre in re.findall(r"(?m)^\s*[-*]\s+\*\*([^*\n]{3,60})\*\*", notes or ""):
        titre = titre.strip(" :.")
        if "«" in titre or "?" in titre or "(" in titre:
            continue                                   # une phrase à dire telle quelle, pas un titre
        if len(titre) > 1 and not titre[1].isupper():
            titre = titre[0].lower() + titre[1:]
        titres.append(titre)
        if len(titres) == maximum:
            break
    if not titres:
        return ""
    return titres[0] if len(titres) == 1 else ", ".join(titres[:-1]) + " et " + titres[-1]


# Une phrase à dire une seule fois quand on passe à cette version (ou au-delà, depuis une version plus ancienne).
# Elle remplace la liste automatique des nouveautés. Choisie par TonyNio pour la 1.72 (le tchat avec le créateur).
PHRASES_DE_VERSION = {
    "2.24": "Tu peux maintenant me retrouver sur ton iPhone ou ton téléphone Android, sur le même Wi-Fi que ton PC. Pour commencer, dis-moi “Connecte mon téléphone”. J’ai aussi réorganisé mes réglages pour que tu trouves plus facilement ce que tu cherches. Pour découvrir le reste, demande-moi “Quoi de neuf ?”",
    "2.23": "C’est une grosse mise à jour de corrections. Je comprends mieux ta façon de parler, je fais plus de choses sans intelligence artificielle, et je protège mieux les enfants et ta vie privée. Tes réglages et tes souvenirs sont gardés. Pour le reste, demande-moi : quoi de neuf ?",
    "2.22": "Je suis plus économe : te comprendre me demande moins de processeur et moins de mémoire, sans attendre plus longtemps. Et si un fichier dont j’ai besoin disparaît d’Internet, j’ai maintenant une copie de secours.",
    "2.21": "J’ai réparé mon écoute : sur certains PC, je comprenais moins bien depuis quelques jours. Si le tien est concerné, je récupère seul le bon fichier, environ 640 mégaoctets, et tu peux continuer à me parler pendant ce temps.",
    "2.20": "Je sais maintenant couper complètement mon micro, et t’aider à lire ce qui est affiché à l’écran avec tes différents assistants. Tu peux aussi ouvrir et changer plusieurs réglages de ton PC à la voix. Les rapports complets ont été modifiés : tout est expliqué dans les réglages, page Rapports. Pour le reste, demande-moi : quoi de neuf ?",
    "2.19": "Je surveille mieux la reprise du micro après la veille. Tu peux me demander un diagnostic de ton PC, de ton Wi-Fi ou de ta connexion. Je sais aussi me connecter à ta box Internet et te guider pour Home Assistant. Et tu peux me rejoindre sur Discord et y relier ton PC.",
    "2.18": "J’adapte mieux mes animations à ton ordinateur. Si ton micro se déconnecte, tu peux continuer au clavier. Pour rejoindre la communauté, dis-moi simplement « ouvre ton Discord ». Tu peux toujours contacter mon créateur depuis l’assistance.",
    "2.17": "Ma mise à jour est terminée. J’ai été entièrement repensé pour mieux te comprendre, m’adapter à tes habitudes et t’aider à piloter ton ordinateur. Découvre ma nouvelle interface et mes deux nouveaux réacteurs. Mes voix ont désormais chacune leur personnalité. Henri conserve son humour pince-sans-rire, tandis que Denise apporte douceur et complicité. Pour découvrir toutes mes nouveautés, demande-moi simplement : « Quoi de neuf ? »",
    # 2.16 (18/12/2026, choix de TonyNio : « le texte de l'annonce, c'est les nouveautés ») : les nouveautés de la 2.16 ;
    # la forme « vous » est dans phrase_de_version
    "2.16": ("Mes réglages s'ouvrent maintenant sans erreur, je comprends mieux quand tu veux soutenir Jarvis, et je "
             "respecte mieux ce que tu m'as appris. Si Windows bloque ton micro, je te dis pourquoi. Pour le reste, "
             "demande-moi : quoi de neuf ?"),
    # 2.14 (17/12/2026, version 3 choisie par TonyNio : plusieurs ordres dans une phrase, et le soutien volontaire mis en avant) ;
    # la forme « vous » est dans phrase_de_version
    "2.14": ("Tu peux maintenant me donner plusieurs ordres dans une même phrase. Et si tu veux aider Jarvis à continuer, "
             "dis-moi : Soutenir Jarvis. C'est volontaire, et Jarvis reste gratuit. Pour le reste, demande-moi : quoi de neuf ?"),
    # 2.12 (15/12/2026 : « pourquoi cette réponse ? », mises à jour qui reviennent seules en arrière, télés plus fiables) ;
    # la forme « vous » est dans phrase_de_version
    "2.12": ("Tu peux maintenant me demander : pourquoi cette réponse ? Je t'explique comment j'ai compris. "
             "Et si une mise à jour se passe mal, je reviens tout seul à la version d'avant. Pour le reste, "
             "demande-moi : quoi de neuf ?"),
    # 2.08 (08/12/2026 : se reprendre en parlant, mise à jour importante annoncée une minute avant) ;
    # la forme « vous » est dans phrase_de_version
    "2.08": ("Tu peux maintenant te reprendre en parlant, par exemple : un minuteur de quinze minutes, non, douze. "
             "Et avant une mise à jour importante, je te préviens une minute avant. Pour le reste, demande-moi : quoi de neuf ?"),
    # 2.07 (07/12/2026 : nouvelle retranscription Parakeet ; Jarvis redemande quand il n'est pas sûr) ;
    # la forme « vous » est dans phrase_de_version
    "2.07": ("Je t'entends beaucoup mieux : j'ai une nouvelle écoute, plus juste et plus rapide. "
             "Et quand je ne suis pas sûr, je te demande. Pour le reste, demande-moi : quoi de neuf ?"),
    # 2.06 (phrase validée par TonyNio le 05/12/2026 : la compréhension corrigée et des réponses plus rapides, mesurées
    # sur de vraies demandes) ; la forme « vous » est dans phrase_de_version
    "2.06": ("Je te comprends mieux et je te réponds plus vite : ma façon d'écouter a été corrigée. "
             "Pour le reste, demande-moi : quoi de neuf ?"),
    # 2.02 (phrase choisie par TonyNio le 03/12/2026) ; la forme « vous » est dans phrase_de_version
    "2.02": ("Je comprends plus de choses sans IA, et si une mise à jour bloque, je trouve pourquoi. "
             "Pour le reste, demande-moi : quoi de neuf ?"),
    # 2.0 = Jarvis 2 (phrase choisie par TonyNio le 02/12/2026) ; la forme « vous » est dans phrase_de_version
    "2.0": ("Je suis maintenant Jarvis 2 : je comprends mieux tes demandes, j'apprends de nos échanges, et je te proposerai "
            "parfois des choses de moi-même. Et si tu veux que je t'appelle autrement, dis-le-moi. "
            "Pour le reste, demande-moi : quoi de neuf ?"),
    "1.85": ("Je fais maintenant des recherches vérifiées, je surveille les prix et l'actualité pour toi, et j'installe Obsidian tout seul pour ma mémoire. Pour le reste, demande-moi : quoi de neuf ?"),
    "1.84": ("Mes réglages sont refaits à neuf, et ma mémoire Obsidian est mise en avant. Pour le reste, demande-moi : quoi de neuf ?"),
    "1.83": ("J'ai un nouveau réacteur holographique en 3D, et je peux maintenant ranger ma mémoire dans Obsidian. Pour le reste, demande-moi : quoi de neuf ?"),
    "1.72": ("Bonne nouvelle : le créateur de Jarvis répond maintenant en direct. Dis : Jarvis, envoie un message à ton "
             "créateur. Tu peux aussi lui écrire dans les réglages, onglet Assistance."),
    # Phrase choisie par TonyNio pour la 1.75 (29/11/2026), à dire exactement ainsi après « Mise à jour terminée... »
    "1.75": ("Les nouveautés : Onglet, assistance dans les réglages, tu peux parler à mon créateur "
             "et mémoire plus fine."),
    # Phrase choisie par TonyNio pour la 1.76 (29/11/2026), dite après « Mise à jour terminée : je suis maintenant en version 1.76. »
    "1.76": ("Je règle ma vitesse de voix, je réponds plus vite, et je te demande ton accord. "
             "Vous l'avez demandé, on l'a fait."),
    # 1.78 : dite une seule fois à tout le monde (sauf mode enfant / invité), puis le guide s'ouvre
    "1.78": ("Bonne nouvelle, tu as maintenant un cerveau gratuit pour Jarvis. Connecte Gemini dès à présent, "
             "je t'ouvre la fenêtre pour te guider."),
    # 1.82 (choix de TonyNio, 30/11/2026) : même chose que la 1.78, mais seulement pour ceux qui n'ont pas encore Gemini
    "1.82": ("Bonne nouvelle, tu as maintenant un cerveau gratuit pour Jarvis. Connecte Gemini dès à présent, "
             "je t'ouvre la fenêtre pour te guider."),
}


def _gemini_connecte():
    """Vrai si un compte Gemini est déjà enregistré sur ce PC."""
    try:
        import jarvis_assistants
        return any(c.get("fournisseur") == "gemini" for c in jarvis_assistants.charger().get("comptes", []))
    except Exception:
        return False


def _gemini_ou_claude_present():
    """Vrai si ce PC a déjà un compte Gemini ou Claude (alors la phrase de la 1.78 n'a pas de sens)."""
    try:
        import jarvis_assistants
        if any(c.get("fournisseur") == "gemini" for c in jarvis_assistants.charger().get("comptes", [])):
            return True
    except Exception:
        pass
    try:
        import jarvis_claude
        return os.path.exists(jarvis_claude.CLAUDE_EXE)
    except Exception:
        return False


def phrase_de_version(depuis, actuelle):
    """La phrase de la version la plus récente franchie par cette mise à jour, ou « ». Jamais en mode enfant ni invité."""
    try:
        import jarvis_enfant
        import jarvis_extras
        if jarvis_enfant.actif() or jarvis_extras.invite():
            return ""
    except Exception:
        pass
    franchies = [v for v in PHRASES_DE_VERSION if _nombres(depuis) < _nombres(v) <= _nombres(actuelle)]
    if not franchies:
        return ""
    version = max(franchies, key=_nombres)
    if version in ("2.02", "2.06", "2.07", "2.08") and "2.0" in franchies:
        version = "2.0"               # qui arrive d'avant Jarvis 2 entend d'abord la grande nouvelle (Jarvis 2)
    if version == "2.24":
        return "Vous pouvez maintenant me retrouver sur votre iPhone ou votre téléphone Android, sur le même Wi-Fi que votre PC. Pour commencer, dites-moi “Connecte mon téléphone”. J’ai aussi réorganisé mes réglages pour que vous trouviez plus facilement ce que vous cherchez. Pour découvrir le reste, demandez-moi “Quoi de neuf ?”" if _vous() else PHRASES_DE_VERSION[version]
    if version == "2.23":
        return "C’est une grosse mise à jour de corrections. Je comprends mieux votre façon de parler, je fais plus de choses sans intelligence artificielle, et je protège mieux les enfants et votre vie privée. Vos réglages et vos souvenirs sont gardés. Pour le reste, demandez-moi : quoi de neuf ?" if _vous() else PHRASES_DE_VERSION[version]
    if version == "2.22":
        return "Je suis plus économe : vous comprendre me demande moins de processeur et moins de mémoire, sans attendre plus longtemps. Et si un fichier dont j’ai besoin disparaît d’Internet, j’ai maintenant une copie de secours." if _vous() else PHRASES_DE_VERSION[version]
    if version == "2.21":
        return "J’ai réparé mon écoute : sur certains PC, je comprenais moins bien depuis quelques jours. Si le vôtre est concerné, je récupère seul le bon fichier, environ 640 mégaoctets, et vous pouvez continuer à me parler pendant ce temps." if _vous() else PHRASES_DE_VERSION[version]
    if version == "2.20":
        return "Je sais maintenant couper complètement mon micro, et vous aider à lire ce qui est affiché à l’écran avec vos différents assistants. Vous pouvez aussi ouvrir et changer plusieurs réglages de votre PC à la voix. Les rapports complets ont été modifiés : tout est expliqué dans les réglages, page Rapports. Pour le reste, demandez-moi : quoi de neuf ?" if _vous() else PHRASES_DE_VERSION[version]
    if version == "2.19":
        return "Je surveille mieux la reprise du micro après la veille. Vous pouvez me demander un diagnostic de votre PC, de votre Wi-Fi ou de votre connexion. Je sais aussi me connecter à votre box Internet et vous guider pour Home Assistant. Et vous pouvez me rejoindre sur Discord et y relier votre PC." if _vous() else PHRASES_DE_VERSION[version]
    if version == "2.18":
        return "J’adapte mieux mes animations à votre ordinateur. Si votre micro se déconnecte, vous pouvez continuer au clavier. Pour rejoindre la communauté, dites-moi simplement « ouvre le Discord de Jarvis ». Vous pouvez toujours contacter mon créateur depuis l’assistance." if _vous() else PHRASES_DE_VERSION["2.18"]
    if version == "2.17":
        return "Ma mise à jour est terminée. J’ai été entièrement repensé pour mieux vous comprendre, m’adapter à vos habitudes et vous aider à piloter votre ordinateur. Découvrez ma nouvelle interface et mes deux nouveaux réacteurs. Mes voix ont désormais chacune leur personnalité. Henri conserve son humour pince-sans-rire, tandis que Denise apporte douceur et complicité. Pour découvrir toutes mes nouveautés, demandez-moi simplement : « Quoi de neuf ? »" if _vous() else PHRASES_DE_VERSION["2.17"]
    if version == "2.16":
        return ("Mes réglages s'ouvrent maintenant sans erreur, je comprends mieux quand vous voulez soutenir Jarvis, et "
                "je respecte mieux ce que vous m'avez appris. Si Windows bloque votre micro, je vous dis pourquoi. Pour le "
                "reste, demandez-moi : quoi de neuf ?") if _vous() else PHRASES_DE_VERSION["2.16"]
    if version == "2.14":
        return ("Vous pouvez maintenant me donner plusieurs ordres dans une même phrase. Et si vous voulez aider Jarvis à "
                "continuer, dites-moi : Soutenir Jarvis. C'est volontaire, et Jarvis reste gratuit. Pour le reste, "
                "demandez-moi : quoi de neuf ?") if _vous() else PHRASES_DE_VERSION["2.14"]
    if version == "2.12":
        return ("Vous pouvez maintenant me demander : pourquoi cette réponse ? Je vous explique comment j'ai compris. "
                "Et si une mise à jour se passe mal, je reviens tout seul à la version d'avant. Pour le reste, "
                "demandez-moi : quoi de neuf ?") if _vous() else PHRASES_DE_VERSION["2.12"]
    if version == "2.08":
        return ("Vous pouvez maintenant vous reprendre en parlant, par exemple : un minuteur de quinze minutes, non, douze. "
                "Et avant une mise à jour importante, je vous préviens une minute avant. Pour le reste, demandez-moi : "
                "quoi de neuf ?") if _vous() else PHRASES_DE_VERSION["2.08"]
    if version == "2.07":
        return ("Je vous entends beaucoup mieux : j'ai une nouvelle écoute, plus juste et plus rapide. "
                "Et quand je ne suis pas sûr, je vous demande. Pour le reste, demandez-moi : quoi de neuf ?") \
            if _vous() else PHRASES_DE_VERSION["2.07"]
    if version == "2.06":
        return ("Je vous comprends mieux et je vous réponds plus vite : ma façon d'écouter a été corrigée. "
                "Pour le reste, demandez-moi : quoi de neuf ?") if _vous() else PHRASES_DE_VERSION["2.06"]
    if version == "2.02":
        return ("Je comprends plus de choses sans IA, et si une mise à jour bloque, je trouve pourquoi. "
                "Pour le reste, demandez-moi : quoi de neuf ?") if _vous() else PHRASES_DE_VERSION["2.02"]
    if version == "2.0" and _vous():
        return ("Je suis maintenant Jarvis 2 : je comprends mieux vos demandes, j'apprends de nos échanges, et je vous "
                "proposerai parfois des choses de moi-même. Et si vous voulez que je vous appelle autrement, "
                "dites-le-moi. Pour le reste, demandez-moi : quoi de neuf ?")
    if version == "1.85":
        # 01/12/2026 ; « Mise à jour terminée : je suis maintenant en version 1.85. » est dit avant
        if _vous():
            return "Je fais maintenant des recherches vérifiées, je surveille les prix et l'actualité pour vous, et j'installe Obsidian tout seul pour ma mémoire. Pour le reste, demandez-moi : quoi de neuf ?"
        return "Je fais maintenant des recherches vérifiées, je surveille les prix et l'actualité pour toi, et j'installe Obsidian tout seul pour ma mémoire. Pour le reste, demande-moi : quoi de neuf ?"
    if version == "1.84":
        # phrase choisie par TonyNio (01/12/2026) ; « Mise à jour terminée : je suis maintenant en version 1.84. » est dit avant
        if _vous():
            return ("Mes réglages sont refaits à neuf, et ma mémoire Obsidian est mise en avant. "
                    "Pour le reste, demandez-moi : quoi de neuf ?")
        return ("Mes réglages sont refaits à neuf, et ma mémoire Obsidian est mise en avant. "
                "Pour le reste, demande-moi : quoi de neuf ?")
    if version == "1.83":
        # phrase choisie par TonyNio (30/11/2026) ; « Mise à jour terminée : je suis maintenant en version 1.83. » est dit avant
        vous = _vous()
        phrase = ("J'ai un nouveau réacteur holographique en 3D, et je peux maintenant ranger ma mémoire dans Obsidian. "
                  + ("Pour le reste, demandez-moi : quoi de neuf ?" if vous else "Pour le reste, demande-moi : quoi de neuf ?"))
        if _gemini_connecte():
            return phrase
        try:                                   # pas encore de Gemini : le guide s'ouvre après la phrase (comme en 1.82)
            import threading
            import jarvis_guide_ia
            threading.Timer(9.0, jarvis_guide_ia.ouvrir).start()
        except Exception as erreur:
            print("Guide Gemini (après mise à jour) :", erreur)
        return phrase + (" Je vous ouvre aussi le guide pour connecter Gemini, un cerveau gratuit." if vous else
                         " Je t'ouvre aussi le guide pour connecter Gemini, un cerveau gratuit.")
    if version == "1.82":
        vous = _vous()
        if _gemini_connecte():                 # Gemini déjà connecté : pas de guide (phrase choisie par TonyNio)
            return ("Je suis désormais un véritable majordome britannique. Pour le reste des nouveautés, demandez-moi : "
                    "quoi de neuf ?" if vous else
                    "Je suis désormais un véritable majordome britannique. Pour le reste des nouveautés, demande-moi : "
                    "quoi de neuf ?")
    if version in ("1.78", "1.82"):
        # dite à TOUT LE MONDE (choix de TonyNio) : un compte Claude gratuit, ou un Gemini mal configuré, ne marche pas
        try:                                   # le guide s'ouvre juste après la phrase (une seule fois : le suivi est effacé)
            import threading
            import jarvis_guide_ia
            threading.Timer(6.0, jarvis_guide_ia.ouvrir).start()
        except Exception as erreur:
            print("Guide Gemini (après mise à jour) :", erreur)
    if version == "1.82":
        return ("Je suis désormais un majordome digne de ce nom. Et bonne nouvelle : vous pouvez me donner un cerveau "
                "gratuit. Je vous ouvre le guide pour connecter Gemini." if _vous() else
                "Je suis désormais un majordome digne de ce nom. Et bonne nouvelle : tu peux me donner un cerveau "
                "gratuit. Je t'ouvre le guide pour connecter Gemini.")
    return PHRASES_DE_VERSION[version]


def bilan_au_demarrage():
    """Après une mise à jour lancée par Jarvis : la phrase qui dit si elle a réussi, ou None."""
    try:
        with open(FICHIER_SUIVI, encoding="utf-8") as f:
            suivi = json.load(f)
        os.remove(FICHIER_SUIVI)
    except (OSError, ValueError):
        return None
    actuelle = version_actuelle()
    if _nombres(actuelle) > _nombres(suivi.get("depuis")):
        oublier_echecs()                       # réussie : les essais ratés d'avant ne comptent plus
        notes = notes_de(actuelle)
        nouveautes = nouveautes_de(actuelle, notes) if notes else ""
        deja = []
        try:
            import jarvis_rapports
            deja = list(jarvis_rapports.valeur("merci_versions") or [])
        except Exception:
            jarvis_rapports = None
        a_lire = [(v, n) for v, n in notes_depuis(suivi.get("depuis"), actuelle) if v not in deja]
        merci = merci_utilisateur("\n".join(n for _, n in a_lire))     # rien de nouveau à lire : rien redit
        if jarvis_rapports is not None and a_lire:
            try:
                jarvis_rapports.regler("merci_versions", (deja + [v for v, _ in a_lire])[-30:])   # une seule fois par version
            except Exception:
                pass
        phrase = phrase_de_version(suivi.get("depuis"), actuelle)
        return (f"Mise à jour terminée : je suis maintenant en version {actuelle}."
                + (f" {phrase}" if phrase else (f" Les nouveautés : {nouveautes}." if nouveautes else ""))
                + (f" {merci}" if merci else ""))
    if noter_echec("installation", suivi.get("vers"), enquete=_enquete_depuis_suivi(suivi)):
        return echec_a_dire()                  # 2e essai raté : la marche à suivre pour débloquer
    return (f"La mise à jour n'a pas abouti : je suis toujours en version {actuelle}. "
            "Le détail est dans le fichier installation.log, dans mon dossier.")


# ---------- À la voix ----------

_METS_A_JOUR = re.compile(r"\b(?:mets|met|mette|mettes|metz|mettez)[- ]+(?:toi|toit|tois)\s+[àa]\s+jour\b|\bmettre\s+[àa]\s+jour\b"
                          r"|\bmettons(?:[- ]nous)?\s+[àa]\s+jour\s*$"
                          r"|\b(?:installe|lance|fais|fait)\b.*\bmise [àa] jour\b|\bmets [àa] jour jarvis\b")
_CHERCHE = re.compile(r"\b(?:cherche|recherche|vérifie|verifie|regarde)\b.*\bmises? à jour\b|"
                      r"\b(?:y a-t-il|il y a|est-ce qu'il y a|y a|existe-t-il)\b.*\b(?:mises? à jour|nouvelle version)\b|"
                      r"\bes-tu à jour\b|\b(?:tu es|t'es) à jour\b")
_VERSION = re.compile(r"\b(?:quelle|c'est quoi|tu es en quelle|t'es en quelle)\b.*\bversion\b")


# Rapport du 29/11/2026 : « fais-moi un résumé de la dernière mise à jour de League of Legends » et « il y a eu deux mises
# à jour, vérifie tes sources » recevaient « Je suis à jour : version 1.76 ». Une phrase qui parle d'un jeu, d'un résumé,
# d'une mise à jour d'autre chose que Jarvis n'est PAS une demande de mise à jour de Jarvis (elle part vers Claude).
_AUTRE_MAJ = re.compile(
    r"\b(?:r[ée]sum\w*|raconte\w*|explique\w*|parle\w*|patch\w*|jeux?|league|legends?|legendre|gta|jeta|fortnite|"
    r"minecraft|valorant|steam|playstation|ps5|xbox|nintendo|fifa|android|iphone|ios|nouveaut\w*|changements?|sorti\w*|"
    r"sources?)\b|\bil y a eu\b|\bmises? [àa] jour (?:de|du|des|d['’])\s*(?!jarvis\b|windows\b|toi\b|ton\b|ta\b)\w+")
_MAJ_DE_JARVIS = re.compile(r"\b(?:jarvis|toi[- ]m[êe]me|ton application|ta version|tes programmes)\b")
_MAJ_SANS_AMBIGUITE = re.compile(r"\b(?:mets|met|mette|mettes|metz|mettez)[- ]+(?:toi|toit|tois)\s+[àa]\s+jour\b"
                                 r"|\bmettons(?:[- ]nous)?\s+[àa]\s+jour\s*$")


# 1.81 - Rapport du 30/11/2026 : « relance ta mise à jour » et « pourquoi ta mise à jour a échoué » partaient chercher les
# notes de mise à jour d'un jeu. Ici, « ta mise à jour » = celle de Jarvis.
_SA_MAJ = r"(?:ta|ton|tes|votre|sa|cette|la|notre)\s+(?:(?:derni[èe]re|nouvelle|premi[èe]re|seconde|deuxi[èe]me)\s+)?(?:mises? [àa] jour|maj|installation)(?!\s+(?:de|du|des|d['’])\s*(?!jarvis\b)\w)"
_RELANCE_MAJ = re.compile(r"\b(?:relance\w*|r[ée]essa\w*|r[ée]essay\w*|recommenc\w*|refais|refaire|retent\w*|relan[cç]\w*)\b.*\b"
                          + _SA_MAJ + r"\b|\b(?:relance\w*|r[ée]essa\w*|r[ée]essay\w*|recommenc\w*|retent\w*)\b.*\b(?:te mettre|te remettre|mettre) [àa] jour\b")
_PROBLEME_MAJ = re.compile(r"\b" + _SA_MAJ + r"\b.*\b(?:[ée]chou\w*|rat[ée]\w*|plant\w*|bloqu\w*|coinc\w*|plante|"
                           r"(?:ne|n') ?(?:\w+ )?(?:marche|fonctionne|passe|se fait|se lance|s'installe|s'est (?:pas )?install)\w*|"
                           r"n'a pas (?:march|fonction|abouti|pass)\w*|mal pass[ée]e?|pas (?:march|fonction)\w*)"
                           r"|\b(?:pourquoi|comment)\b.*\b(?:tu|jarvis)\b.*\b(?:n'arrives? pas|ne (?:peux|veux|r[ée]ussis)\w* pas|"
                           r"ne te mets pas)\b.*\b(?:mettre|[àa]) (?:[àa] )?jour\b")


# 04/12/2026 (rapports des PC 4c2f22, ef2a20, a98596...) : beaucoup de façons de demander la mise à jour partaient vers
# Claude ou Gemini, ou vers le catalogue de Windows (« Installe misageur 2.02 » -> « rien trouvé dans le catalogue »).
def _simple(t):
    import unicodedata
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    # ce que la reconnaissance vocale fait souvent de « mise à jour »
    t = re.sub(r"\bmis(?:e|es)?\s*a\s*jours?\b|\bmisageurs?\b|\bmise?\s*ajours?\b|\bmaj\b", "mise a jour", t)
    return re.sub(r"\s+", " ", t).strip()


_NB = r"(?:\d|un|deux|zero)(?:\s*point\s*|\s*[.,]\s*)(?:zero|un|deux|trois|quatre|cinq|\d{1,2})(?:\s+(?:zero|un|deux|trois|\d{1,2}))?"
_AUTRE_LOGICIEL = re.compile(r"\b(?:windows|pilotes?|drivers?|bios|chrome|edge|firefox|office|word|excel|nvidia|geforce|amd|"
                             r"radeon|intel|antivirus|defender|python|ollama|claude|gemini|obsidian|steam|discord|spotify|"
                             r"telephone|portable|tablette|android|iphone|tele|freebox|ps5|jeux?|appli\w*|logiciels?)\b")
_JARVIS_OU_MAJ = re.compile(r"\b(?:jarvis|mises? a jour|nouvelle version|derniere version|ta version|toi[- ]meme)\b")
_INSTALLER_MAJ = re.compile(
    r"\b(?:install\w*|lance\w*|telecharg\w*|passe\w*|fai[st]|faire|demarre\w*|prends?|recupere\w*|mets?)\b.*\b(?:mises? a jour|nouvelle version|derniere version|nouveau jarvis|nouvelle mise|version " + _NB +
    r"|jarvis " + _NB + r")\b")
_VERSION_SEULE = re.compile(r"^\W*(?:jarvis\W+)?(?:l')?(?:install\w*|passe\w*|prends?|telecharg\w*)\W+"
                            r"(?:(?:la|le|en|de|du|a|vers|version|nouvelle)\W+)*" + _NB + r"\W*$")
_MAJ_SEULE = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:la|une|ta|nouvelle)\s+)?"
                        r"mises? a jour(?:\s+(?:de\s+)?(?:jarvis|toi))?\W*$")
_CHERCHE_SIMPLE = re.compile(r"\b(?:cherche|recherche|verifie|regarde|controle)\w*\b.*\bmises? a jour\b|"
                             r"\b(?:y a-t-il|il y a|est-ce qu'il y a|y a|existe-t-il)\b.*\b(?:mises? a jour|nouvelle version)\b|"
                             r"\b(?:es-tu|tu es|t'es) a jour\b|"
                             # 2.17 (objectif 17) : « est-ce que tu as une mise à jour ? », « une mise à jour est
                             # disponible ? » : la même question que « y a-t-il une mise à jour ? »
                             r"\b(?:tu as|as-tu|t'as|tu aurais|aurais-tu|tu n'as pas)\s+(?:re[cç]u\s+)?(?:une|des|de)\s+"
                             r"(?:nouvelles?\s+)?(?:mises? a jour|nouvelle version)\b|"
                             r"\b(?:mises? a jour|nouvelle version)\s+(?:(?:est|sont)(?:[- ]elles?)?\s+)?"
                             r"(?:dispo\w*|en attente|a faire|a installer)\b|"
                             # 05/12/2026 (rapport du PC ef2a20) : « où en est la mise à jour ? » partait vers l'IA
                             r"\b(?:ou en (?:est|es|sont|suis)|ou (?:tu )?en es|a quel (?:niveau|stade|point)|avancement de)\b.*"
                             r"\b(?:mises? a jour|nouvelle version)\b|"
                             r"\b(?:mises? a jour|nouvelle version)\b.*\b(?:en est ou|en sont ou|ou en est|ou ca en est|avance\w*|"
                             r"a quel (?:niveau|stade|point)|(?:est|sont|a ete)(?: bien| deja)? (?:fini\w*|termine\w*|faite?s?|"
                             r"passee?s?|installee?s?))\b")
_SITE_MAJ = re.compile(r"\b(?:quel|quelle|ou|sur quoi|d'ou)\b.*\b(?:site|adresse|page|lien|endroit|serveur)\b.*"
                       r"\b(?:mises? a jour|telecharg\w*|version|jarvis|installateur)\b|"
                       r"\b(?:d'ou|ou)\b.*\b(?:viennent|vient|telecharges?|prends?)\b.*\b(?:mises? a jour|versions?)\b")
_COMMENT_MAJ = re.compile(r"\b(?:comment|de quelle facon|que dois-je faire pour|qu'est-ce que je dois faire pour|"
                          r"qu'est-ce qu'il faut faire pour|explique\w*)\b.*\b(?:install\w*|mettre a jour|fai\w* (?:la|ta) mise a jour|"
                          r"avoir la (?:nouvelle|derniere) version|telecharg\w*|mettre (?:toi )?a jour)\b")
_REP_SITE = ("Je prends mes mises à jour sur la page officielle de Jarvis, sur GitHub, chez TonyNio. Tu n'as rien à "
             "télécharger toi-même : dis « mets-toi à jour » et je m'occupe de tout.")
_REP_COMMENT = ("C'est moi qui m'en occupe : dis simplement « mets-toi à jour ». Je télécharge la nouvelle version sur ma "
                "page officielle, puis je redémarre tout seul. Pour savoir s'il y en a une, dis « cherche les mises à jour ».")


def _variantes_maj(t):
    """La demande ramenée à une phrase que commande() connaît, une réponse toute prête (_REP_SITE, _REP_COMMENT),
    ou None si elle parle d'un autre logiciel (elle n'est pas pour Jarvis)."""
    s = _simple(t)
    if not _JARVIS_OU_MAJ.search(s) and not _VERSION_SEULE.search(s):
        return t
    if _AUTRE_LOGICIEL.search(s) and not re.search(r"\b(?:jarvis|toi[- ]meme|ta version)\b", s):
        return None
    if _SITE_MAJ.search(s):
        return _REP_SITE
    if _COMMENT_MAJ.search(s) and re.search(r"\b(?:jarvis|mises? a jour|nouvelle version|derniere version|toi)\b", s):
        return _REP_COMMENT
    cherche = _MAJ_SEULE.search(s) or _CHERCHE_SIMPLE.search(s)
    if cherche and not re.search(r"\b(?:install\w*|telecharg\w*)\b", s):
        return "cherche les mises à jour"            # chercher d'abord : l'installation attend un « oui »
    if _INSTALLER_MAJ.search(s) or _VERSION_SEULE.search(s):
        return "mets-toi à jour"
    if cherche:
        return "cherche les mises à jour"
    return t


def explication_echec_maj():
    """Pourquoi la mise à jour de Jarvis n'a pas abouti, d'après le journal des essais ratés (sans rien inventer)."""
    d = _lire_echecs()
    n = int(d.get("echecs", 0) or 0)
    if n:
        vers = d.get("vers", "?")
        precise = {"disque": "il n'y a presque plus de place libre sur le disque", "droits": "Windows refuse d'écrire mon fichier "
                   "de mise à jour", "reseau": "je n'arrive pas à joindre github.com", "antivirus": "un antivirus bloque le fichier "
                   "de mise à jour (ce n'est pas la connexion Internet)"}.get(d.get("cause") or "")
        enq = d.get("enquete") if isinstance(d.get("enquete"), dict) else {}
        if not precise and enq.get("conclusion") == "pas_lance":
            precise = "l'installateur ne s'est jamais lancé : Windows ou un antivirus l'a sans doute bloqué"
        elif not precise and enq.get("conclusion") == "erreur_installateur" and enq.get("erreur"):
            precise = "l'installateur s'est arrêté sur cette erreur : " + str(enq["erreur"])[:150]
        cause = (precise if precise else "le téléchargement a échoué : souvent la connexion Internet, ou un antivirus qui supprime le fichier"
                 if d.get("dernier") == "telechargement" else
                 "l'installation s'est lancée sans aller au bout : souvent Windows ou un antivirus qui bloque le fichier")
        return (f"La mise à jour vers la version {vers} a raté {n} fois ; dernière cause notée : {cause}. "
                "Dis « mets-toi à jour » pour réessayer. Si ça rate encore, je t'ouvre la marche à suivre pour la débloquer.")
    return ("Je n'ai noté aucun essai raté de mise à jour récemment. Le détail est dans le fichier installation.log, "
            "dans mon dossier. Dis « mets-toi à jour » pour réessayer.")


_ROUVRIR_NOTE = re.compile(r"\b(rouvre|rouvrir|ouvre|ouvrir|affiche|afficher|montre|montrer|remets?|relis?)\b.{0,25}"
                           r"\b(note|étapes|etapes|message)\b.{0,25}\b(de tonyn?io|de tony nio|de tony|du créateur|du createur|"
                           r"de mon créateur|de mon createur)\b|\brouvre la note\b", re.I)


def commande(t, demander_confirmation):
    """Renvoie la phrase à dire, ou None. demander_confirmation(action) prépare l'attente d'un « oui »."""
    if _ROUVRIR_NOTE.search(t):                       # 2.02 : la note du créateur (une fiche d'aide reçue) s'ouvre de nouveau
        import jarvis_chat
        return jarvis_chat.rouvrir_note()
    t = t.replace("’", "'")
    if len(t.split()) > 40:                           # 2.22 : une vidéo qui cite la phrase a lancé une recherche de mise à jour
        return None
    if (_AUTRE_MAJ.search(t) and not _MAJ_DE_JARVIS.search(t) and not _MAJ_SANS_AMBIGUITE.search(t)):
        return None
    tm = t.lower()
    if _PROBLEME_MAJ.search(tm) and not _RELANCE_MAJ.search(tm):
        return explication_echec_maj()
    if _RELANCE_MAJ.search(tm):
        t = "mets-toi à jour"
    else:
        t = _variantes_maj(t)
        if t in (_REP_SITE, _REP_COMMENT):
            return t
        if t is None:
            return None
    if _METS_A_JOUR.search(t):
        try:
            trouve = verifier()
        except Exception:
            return "Je n'arrive pas à joindre GitHub pour le moment. Réessaie plus tard."
        if not trouve:
            return f"Je suis déjà à jour : version {version_actuelle()}."
        return installer()
    if _CHERCHE.search(t):
        try:
            trouve = verifier()
        except Exception:
            return "Je n'arrive pas à joindre GitHub pour le moment. Réessaie plus tard."
        if not trouve:
            return f"Je suis à jour : version {version_actuelle()}."
        if programme_d_un_autre_compte():
            return f"La version {trouve[0]} est disponible. " + PHRASE_AUTRE_COMPTE
        global _annoncee
        _annoncee = True
        demander_confirmation("maj")
        return annonce()
    if _VERSION.search(t) and not re.search(r"\b(windows|python|chrome|navigateur|pc|ordinateur)\b", t):
        reponse = f"Je suis Jarvis, version {version_actuelle()}."
        if disponible and not programme_d_un_autre_compte():
            reponse += f" La version {disponible[0]} est disponible : dis « mets-toi à jour » pour l'installer."
        return reponse
    return None
