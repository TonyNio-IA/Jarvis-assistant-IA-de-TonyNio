# -*- coding: utf-8 -*-
"""JARVIS - retranscription de la voix avec Parakeet (NVIDIA, gratuit, sur le PC, sans carte graphique) - 07/12/2026.

Pourquoi : Whisper « base » se trompait sur un mot sur trois (mesuré sur les vrais enregistrements). Sur un PC modeste
(Ryzen 5 3500U, sans carte graphique), mesuré le 07/12/2026 sur les mêmes vraies demandes :
  Whisper base : 24 % de mots faux, 2,9 s par phrase ; Parakeet : 5 % de mots faux, 0,75 s par phrase (pire : 1,9 s).
Le modèle (640 Mo) est téléchargé une seule fois, en arrière-plan ; tant qu'il n'est pas prêt, ou s'il ne peut pas
tourner sur ce PC, Jarvis garde Whisper : rien ne change pour la personne.
config.json : "parakeet": false pour revenir à Whisper."""
import json
import os
import re
import shutil
import threading
import time

import numpy as np

import jarvis_config
import jarvis_modeles

DEPOT = "istupakov/parakeet-tdt-0.6b-v3-onnx"
NOM = "nemo-parakeet-tdt-0.6b-v3"
# 2.21 (23/12/2026) : version FIGÉE du modèle. Jusqu'ici Jarvis prenait « main », la dernière mise en ligne : l'auteur a remplacé
# les fichiers int8 les 16 et 20/12/2026 (636 puis 629 Mo), et sur une partie des PC ils rendent des textes vides. Mesuré ici sur
# les mêmes 4 vraies voix : ancien modèle 4 mots faux sur 28, nouveau 28 sur 28. NE PAS remettre « main » ; pour changer de
# modèle : comparer d'abord sur C:\\Jarvis-Audio, avec un processeur ancien ET un récent, puis changer REVISION et EMPREINTES.
REVISION = "96a516af41686ac16739edcdf3f3292d8cab5789"
EMPREINTES = {                                       # taille en octets, SHA-256
    "encoder-model.int8.onnx": (652183999, "6139d2fa7e1b086097b277c7149725edbab89cc7c7ae64b23c741be4055aff09"),
    "decoder_joint-model.int8.onnx": (18202004, "eea7483ee3d1a30375daedc8ed83e3960c91b098812127a0d99d1c8977667a70"),
    "vocab.txt": (93939, "d58544679ea4bc6ac563d1f545eb7d474bd6cfa467f0a6e2c1dc1c7d37e3c35d"),
    "config.json": (97, "666903c76b9798caf2c210afd4f6cd60b08a8dbf9800ec8d7a3bc0d2148ac466"),
}
FICHIERS = ("encoder-model.int8.onnx", "decoder_joint-model.int8.onnx", "vocab.txt", "config.json")
DOSSIER = jarvis_config.chemin("parakeet")
FILS = max(1, min(4, os.cpu_count() or 4))     # mesuré : 4 fils plus rapide que 8 (0,75 s contre 0,94 s)
TAUX = 16000

modele = None
etat = {"message": "pas encore chargé", "duree_chargement": None}
_verrou = threading.Lock()

# ---------- P5 (08/12/2026) : suivre le téléchargement ----------
# Vu au Centre le 08/12 : sur 7 PC en 2.07, le journal s'arrêtait sur « Parakeet : téléchargement de
# encoder-model.int8.onnx. », sans erreur ni « prête », parfois plus de 12 h après. Le téléchargement est maintenant fait
# par Jarvis lui-même : l'avancée (Mo reçus) est notée, un téléchargement coupé REPREND où il s'était arrêté (fichier
# « .part »), un délai d'attente évite de rester bloqué, et la raison d'un échec est dite simplement (rapports, signal).
ADRESSE = "https://huggingface.co/{depot}/resolve/" + REVISION + "/{fichier}"
SECOURS = jarvis_modeles.SECOURS.format(lot="parakeet-" + REVISION[:7], fichier="{fichier}")      # 2.22 : la même chose, sur notre copie
TOTAL_MO = 640                   # taille approximative des quatre fichiers (pour dire « 320 Mo sur ~640 »)
DELAI_RESEAU = 45                # secondes sans rien recevoir avant d'abandonner un essai
MORCEAU = 1 << 20
ESSAIS_PAR_DEMARRAGE = 3
ATTENTES = (30, 180)             # secondes entre deux essais du même démarrage
PLACE_MINIMUM = 900 * 1024 * 1024
FICHIER_SUIVI = jarvis_config.chemin("parakeet_suivi.json")
ATTENTE_REMPLACEMENT = 120      # secondes après le démarrage avant de remplacer un modèle qui n'est pas le bon
MALADE_ESSAIS, MALADE_PART = 6, 0.9      # mauvais modèle ET presque tout refait par Whisper : on ne l'attend plus
ecoute = {"essais": 0, "vides": 0, "ecartes": 0}      # depuis le chargement du modèle (des nombres, jamais le texte)
compteurs = {"parakeet": 0, "whisper": 0}     # demandes retranscrites depuis le démarrage (un nombre, jamais le texte)


def _suivi():
    try:
        with open(FICHIER_SUIVI, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _noter_suivi(**champs):
    try:
        d = _suivi()
        d.update(champs)
        os.makedirs(os.path.dirname(FICHIER_SUIVI), exist_ok=True)
        with open(FICHIER_SUIVI + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.replace(FICHIER_SUIVI + ".tmp", FICHIER_SUIVI)
    except Exception as erreur_incident:
        __import__("jarvis_incidents").noter('sauvegarde ratée', 'parakeet_suivi.json', erreur_incident,
                                            "Le suivi de l'écoute (Parakeet) n'a pas pu être enregistré.")


def compter(qui):
    """Une demande retranscrite par « parakeet » ou par « whisper » (pour le bloc « Écoute » des rapports)."""
    try:
        compteurs[qui] = compteurs.get(qui, 0) + 1
        if pret() and qui == "whisper":
            ecoute["ecartes"] += 1
    except Exception:
        pass


def raison_echec(erreur):
    """La raison d'un échec, en mots simples (jamais d'adresse ni de chemin de dossier)."""
    import socket
    import ssl
    import urllib.error
    texte = f"{type(erreur).__name__} {erreur}".lower()
    if isinstance(erreur, urllib.error.HTTPError):
        return f"site injoignable (erreur {erreur.code})"
    if isinstance(erreur, (socket.timeout, TimeoutError)) or "timed out" in texte or "délai" in texte:
        return "trop lent (délai dépassé)"
    if isinstance(erreur, ssl.SSLError) or "certificate" in texte or "ssl" in texte:
        return "certificat refusé (antivirus ou proxy ?)"
    if isinstance(erreur, PermissionError):
        return "accès refusé (antivirus ?)"
    if isinstance(erreur, OSError) and getattr(erreur, "errno", None) == 28 or "no space" in texte or "disque plein" in texte:
        return "disque plein"
    raison = getattr(erreur, "reason", None)
    if isinstance(raison, socket.gaierror) or "getaddrinfo" in texte or "name or service" in texte:
        return "pas d'Internet (site introuvable)"
    if isinstance(raison, (ConnectionResetError, ConnectionAbortedError)) or "reset" in texte or "aborted" in texte:
        return "connexion coupée"
    if isinstance(raison, ConnectionRefusedError) or "refused" in texte:
        return "connexion refusée (pare-feu ?)"
    if "abîmé" in texte:
        return "fichier reçu abîmé"
    if "interrompu" in texte or "incomplete" in texte:
        return "téléchargement interrompu"
    return "erreur " + type(erreur).__name__


def _mo(octets):
    return int(round(octets / (1024 * 1024)))


def _taille(chemin):
    try:
        return os.path.getsize(chemin)
    except OSError:
        return -1


def _conforme(f, suffixe=""):
    """Vrai si ce fichier a la taille du modèle figé (l'empreinte complète est vérifiée une fois, à la réception)."""
    return _taille(os.path.join(DOSSIER, f + suffixe)) == EMPREINTES[f][0]


def a_jour():
    return all(_conforme(f) for f in FICHIERS)


def _deja_recu():
    """Octets déjà sur le disque pour le BON modèle : fichiers finis, reçus mais pas encore installés, et morceaux « .part »."""
    total = 0
    for f in FICHIERS:
        if _conforme(f) or _conforme(f, ".neuf"):
            total += EMPREINTES[f][0]
        else:
            total += max(0, _taille(os.path.join(DOSSIER, f + ".part")))
    return total


def _recu_du_bon(chemin, f):
    """Lève une erreur (et efface le fichier) si ce qui a été reçu n'est pas exactement le modèle figé."""
    import hashlib
    h = hashlib.sha256()
    with open(chemin, "rb") as entree:
        while True:
            bloc = entree.read(MORCEAU)
            if not bloc:
                break
            h.update(bloc)
    if h.hexdigest() != EMPREINTES[f][1]:
        os.remove(chemin)
        raise IOError("fichier reçu abîmé : " + f)


def _avancee(recu_total):
    mo = _mo(recu_total)
    etat["recu_mo"] = mo
    etat["message"] = f"téléchargement {mo}/{TOTAL_MO} Mo"
    if mo - etat.get("_dernier_mo_dit", -1000) >= 64:            # dans le journal : tous les 64 Mo
        etat["_dernier_mo_dit"] = mo
        print(f"Parakeet : {mo} Mo reçus sur ~{TOTAL_MO}.")
        _noter_suivi(recu_mo=mo, maj=time.time())


def _telecharger_un(f):
    """Télécharge un fichier depuis son site d'origine, sinon depuis la copie de secours (2.22). Un morceau déjà reçu est repris,
    même sur l'autre adresse : c'est le même fichier, et son empreinte est contrôlée à la fin."""
    try:
        return _telecharger_de(ADRESSE, f)
    except Exception as erreur:
        if not SECOURS or raison_echec(erreur) == "disque plein":
            raise
        print(f"Parakeet : {raison_echec(erreur)} sur le site d'origine, essai sur la copie de secours.")
    _telecharger_de(SECOURS, f)
    _noter_suivi(secours=True)


def _telecharger_de(adresse, f):
    """Télécharge un fichier, en reprenant le morceau « .part » s'il existe. Lève une erreur en cas d'échec."""
    import urllib.error
    import urllib.request
    final = os.path.join(DOSSIER, f)
    part = final + ".part"
    deja = os.path.getsize(part) if os.path.exists(part) else 0
    entetes = {"User-Agent": "Jarvis-assistant (Parakeet)"}
    if deja:
        entetes["Range"] = f"bytes={deja}-"
    requete = urllib.request.Request(adresse.format(depot=DEPOT, fichier=f), headers=entetes)
    try:
        reponse = urllib.request.urlopen(requete, timeout=DELAI_RESEAU)
    except urllib.error.HTTPError as erreur:
        if erreur.code == 416 and deja:              # le morceau était déjà complet
            _recu_du_bon(part, f)
            os.replace(part, final + ".neuf")
            return
        raise
    with reponse:
        if deja and reponse.status != 206:           # le site ne reprend pas : on repart de zéro pour ce fichier
            deja = 0
        plage = re.search(r"/(\d+)", reponse.headers.get("Content-Range") or "")
        total = int(plage.group(1)) if plage else deja + int(reponse.headers.get("Content-Length") or 0)
        autres = _deja_recu() - (os.path.getsize(part) if os.path.exists(part) else 0)
        recu = deja
        with open(part, "ab" if deja else "wb") as sortie:
            while True:
                bloc = reponse.read(MORCEAU)
                if not bloc:
                    break
                sortie.write(bloc)
                recu += len(bloc)
                _avancee(autres + recu)
    if total and recu < total:
        raise IOError(f"téléchargement interrompu ({_mo(recu)} Mo sur {_mo(total)})")
    _recu_du_bon(part, f)
    os.replace(part, final + ".neuf")


def actif():
    return jarvis_config._lu.get("parakeet", True) is not False


def malade():
    """Vrai si ce PC a un modèle à remplacer qui ne comprend presque rien : Whisper travaille alors seul, sans l'attendre."""
    return bool(etat.get("a_remplacer") and ecoute["essais"] >= MALADE_ESSAIS
                and ecoute["ecartes"] >= MALADE_PART * ecoute["essais"])


def pret():
    return modele is not None and not malade()


def _installer():
    """Met en place les fichiers « .neuf », seulement si le bon modèle est alors complet. Les fichiers en place ne sont jamais
    touchés avant : une coupure de courant au milieu est reprise au démarrage suivant."""
    global modele
    neufs = [f for f in FICHIERS if _conforme(f, ".neuf")]
    if not neufs or not all(_conforme(f) or f in neufs for f in FICHIERS):
        return False
    with _verrou:                                    # aucune phrase en cours de transcription
        modele = None
        for f in neufs:
            os.replace(os.path.join(DOSSIER, f + ".neuf"), os.path.join(DOSSIER, f))
    return True


def present():
    return all(os.path.isfile(os.path.join(DOSSIER, f)) for f in FICHIERS)


def _telecharger():
    """Télécharge les fichiers qui manquent ; jusqu'à 3 essais par démarrage (les suivants reprennent où le précédent
    s'est arrêté). Lève la dernière erreur si rien n'a marché."""
    os.makedirs(DOSSIER, exist_ok=True)
    suivi = _suivi()
    if not suivi.get("debut"):
        _noter_suivi(debut=time.time())
    if suivi.get("revision") != REVISION:            # un morceau d'une autre version ne doit jamais être complété
        for f in FICHIERS:
            if os.path.exists(os.path.join(DOSSIER, f + ".part")):
                os.remove(os.path.join(DOSSIER, f + ".part"))
        _noter_suivi(revision=REVISION)
    derniere = None
    for essai in range(ESSAIS_PAR_DEMARRAGE):
        if essai:
            time.sleep(ATTENTES[min(essai - 1, len(ATTENTES) - 1)])
        try:
            libre = shutil.disk_usage(DOSSIER).free
            if libre + _deja_recu() < PLACE_MINIMUM:
                raise OSError(28, "disque plein")
            for f in FICHIERS:
                if not _conforme(f) and not _conforme(f, ".neuf"):
                    print(f"Parakeet : téléchargement de {f}.")
                    _telecharger_un(f)
            _installer()
            _noter_suivi(recu_mo=_mo(_deja_recu()), raison="", termine_le=time.time())
            return
        except Exception as erreur:
            derniere = erreur
            raison = raison_echec(erreur)
            essais = int(_suivi().get("essais_rates", 0)) + 1
            etat["raison"] = raison
            etat["message"] = f"échec : {raison}"
            _noter_suivi(essais_rates=essais, raison=raison, recu_mo=_mo(_deja_recu()), maj=time.time())
            print(f"Parakeet : échec du téléchargement ({raison}), essai {essais}. "
                  f"{_mo(_deja_recu())} Mo déjà reçus : la suite reprendra où elle s'est arrêtée.")
            if raison == "disque plein":
                break                                 # inutile de réessayer tout de suite
    raise derniere


def resume_court():
    """L'état de Parakeet en quelques mots, pour le signal (envoyé par tous les PC, même réglés sur « Rien ») :
    « prêt », « téléchargement 320/640 Mo », « échec : site injoignable », « désactivé », « chargement »...
    Rien d'autre : ni chemin, ni nom, ni texte dit."""
    try:
        if not actif():
            return "désactivé"
        if modele is not None:
            return "prêt"
        message = str(etat.get("message") or "")
        if message.startswith(("téléchargement", "échec", "chargement")):
            return message[:60]
        if message.startswith("indisponible"):
            return "erreur au chargement"
        if present():
            return "chargement"
        recu = _mo(_deja_recu())
        return f"téléchargement {recu}/{TOTAL_MO} Mo" if recu else "pas encore commencé"
    except Exception:
        return "inconnu"


def avis_preparation():
    """Une indication visuelle en cas d'attente, sans afficher de texte d'erreur brut."""
    if modele is not None or not actif():
        return ""
    if str(etat["message"]).startswith("indisponible"):
        if etat.get("etape") == "telechargement":
            return "Téléchargement de l’écoute précise interrompu. Je réessaierai au prochain démarrage."
        return "L’écoute précise n’a pas démarré. Vous pouvez toujours m’écrire."
    if etat.get("etape") == "telechargement":
        return "Je télécharge l’écoute précise en arrière-plan. Vous pouvez déjà me parler."
    return "Je prépare l’écoute précise sur ce PC. Vous pouvez déjà me parler."


def bloc_rapport():
    """Le bloc « Écoute » des rapports technique et complet : des informations techniques seulement, jamais une phrase
    de l'utilisateur."""
    suivi = _suivi()
    bloc = {"etat": resume_court(), "recu_mo": _mo(_deja_recu()), "total_mo": TOTAL_MO,
            "essais_rates": int(suivi.get("essais_rates", 0) or 0),
            "retranscrites": {"parakeet": compteurs.get("parakeet", 0), "whisper": compteurs.get("whisper", 0)}}
    if present():
        bloc["modele"] = "bon" if a_jour() else "à remplacer"
        bloc["taille_mo"] = _mo(sum(max(0, _taille(os.path.join(DOSSIER, f))) for f in FICHIERS))
    if ecoute["essais"]:
        bloc["ecoutes"] = {"essais": ecoute["essais"], "vides": ecoute["vides"], "ecartes": ecoute["ecartes"]}
        if malade():
            bloc["ecoutes"]["malade"] = True
    if suivi.get("debut"):
        bloc["depuis_h"] = round((time.time() - float(suivi["debut"])) / 3600, 1)
    if suivi.get("raison"):
        bloc["raison"] = str(suivi["raison"])[:80]
    if etat.get("etapes"):
        bloc["etapes_s"] = dict(etat["etapes"])
        bloc["etape"] = etat["etape"]
        bloc["deja_pret_avant"] = etat["deja_pret_avant"]
        if etat["etape"] != "pret" and not str(etat["message"]).startswith("indisponible"):
            bloc["en_cours_s"] = round(time.monotonic() - etat["repere"], 1)
    if etat.get("duree_chargement") is not None:
        bloc["chargement_s"] = etat["duree_chargement"]
    if type(etat.get("ecoute_prete_s")) is float:
        bloc["ecoute_prete_s"] = etat["ecoute_prete_s"]
    if str(etat.get("message") or "").startswith("indisponible"):
        bloc["erreur_chargement"] = re.sub(r"[A-Za-z]:\\[^\s'\"]*", "[dossier]", str(etat["message"]))[:160]
    return bloc


def _options(ort):
    """2.22 : réglages économes, mesurés sur 80 vraies demandes (mêmes textes, attente pas plus longue) :
    les fils de calcul dorment au lieu de tourner dans le vide (un quart de processeur en moins par demande) et la mémoire
    de travail est rendue après chaque demande (une centaine de Mo en moins). Un réglage refusé ne bloque jamais l'écoute."""
    options = ort.SessionOptions()
    options.intra_op_num_threads = FILS
    try:
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        options.enable_cpu_mem_arena = False
    except Exception as erreur:
        print("Parakeet : réglages économes refusés, réglages habituels :", erreur)
    return options


def _ouvrir():
    """Charge le modèle du dossier et fait un premier passage (le premier est lent)."""
    import onnxruntime as ort
    import onnx_asr
    options = _options(ort)
    m = onnx_asr.load_model(NOM, DOSSIER, quantization="int8", sess_options=options)
    m.recognize(np.zeros(TAUX, dtype=np.float32), sample_rate=TAUX)
    return m


def _mettre_en_service(m):
    global modele
    ecoute.update(essais=0, vides=0, ecartes=0)
    etat["a_remplacer"] = not a_jour()
    modele = m


def remplacer():
    """2.21 : ce PC a une autre version du modèle. L'écoute continue pendant le téléchargement ; le bon modèle prend la place
    à la fin (Whisper répond pendant les quelques secondes du changement). Ne lève jamais d'erreur."""
    try:
        time.sleep(ATTENTE_REMPLACEMENT)
        print("Parakeet : ce PC a une version du modèle qui comprend mal sur certains processeurs, je la remplace.")
        _telecharger()
    except Exception as erreur:
        print("Parakeet : remplacement remis au prochain démarrage :", raison_echec(erreur))
    try:
        if modele is None:
            _mettre_en_service(_ouvrir())
            print("Parakeet : modèle remplacé, écoute précise prête.")
        etat["message"] = "prêt"
    except Exception as erreur:
        etat["message"] = f"indisponible : {type(erreur).__name__}: {str(erreur)[:150]}"
        print("Parakeet indisponible, Whisper reste utilisé :", erreur)


def charger():
    """À lancer dans un fil à part : télécharge si besoin (une fois), puis charge. Ne lève jamais d'erreur."""
    global modele
    if not actif():
        etat["message"] = "désactivé dans config.json"
        return
    # chargement_s conserve le total historique, téléchargement éventuel compris.
    debut = repere = time.monotonic()
    etapes = {}
    etat.update(duree_chargement=None, etapes=etapes, etape="presence",
                repere=repere, deja_pret_avant=bool(_suivi().get("pret_le")))
    def passer(suite):
        nonlocal repere
        maintenant = time.monotonic()
        etapes[etat["etape"]] = round(maintenant - repere, 3)
        repere = maintenant
        etat.update(etape=suite, repere=repere)
    try:
        _installer()                                 # fini de télécharger, mais coupé avant la mise en place
        if not present():
            passer("telechargement")
            etat["message"] = f"téléchargement {_mo(_deja_recu())}/{TOTAL_MO} Mo"
            _telecharger()
        passer("verification")
        for fichier in FICHIERS:
            if not os.path.getsize(os.path.join(DOSSIER, fichier)):
                raise IOError("fichier de modèle vide")
        passer("imports")
        etat["message"] = "chargement"
        import onnxruntime as ort
        import onnx_asr
        options = _options(ort)
        passer("chargement")
        m = onnx_asr.load_model(NOM, DOSSIER, quantization="int8", sess_options=options)
        passer("initialisation")
        m.recognize(np.zeros(TAUX, dtype=np.float32), sample_rate=TAUX)      # mise en route (le 1er passage est lent)
        passer("pret")
        _mettre_en_service(m)
        etat["duree_chargement"] = round(repere - debut, 1)
        etat["message"] = "prêt"
        recu = etapes.get("telechargement")        # 2.24 (B12) : le premier démarrage ne se compare pas aux suivants
        print(f"Reconnaissance précise (Parakeet) prête en {repere - debut:.0f} s ({FILS} fils)."
              + (f" Dont {recu:.0f} s de téléchargement, la première fois seulement." if recu else ""))
        _noter_suivi(pret_le=time.time(), raison="")
        if etat["a_remplacer"]:
            threading.Thread(target=remplacer, daemon=True, name="parakeet-remplacer").start()
    except Exception as erreur:
        passer(etat["etape"])
        modele = None
        etat["message"] = f"indisponible : {type(erreur).__name__}: {str(erreur)[:150]}"
        print("Parakeet indisponible, Whisper reste utilisé :", erreur)


def sans_silence(audio):
    """Retire les silences du début et de la fin (Parakeet travaille sur toute la durée : moins de son = plus rapide).
    Marges larges autour de la parole, pour ne pas couper le début ou la fin d'un mot."""
    trame = int(TAUX * 0.03)
    n = len(audio) // trame
    if n < 3:
        return audio
    energie = np.sqrt((audio[:n * trame].reshape(n, trame) ** 2).mean(axis=1))
    # 07/12/2026 : seuil bas et marges larges (0,6 s avant, 0,75 s après) : avec un seuil plus haut, le début d'une
    # phrase dite doucement était coupé (« Combien j'ai d'étoiles » -> « Bien, j'ai des toiles »)
    seuil = max(0.005, float(energie.max()) * 0.04)
    actives = np.where(energie > seuil)[0]
    if not len(actives):
        return audio
    debut = max(0, actives[0] - 20) * trame
    fin = min(n, actives[-1] + 25) * trame
    return audio[debut:fin]


# Parakeet ne connaît pas « Jarvis » : il l'écrit comme il l'entend (« J'avis », « Jervis », « J'arvisse »...)
_JARVIS = re.compile(r"\b(?:j'?avis|j'?arvis+e?|jervis+e?|jarvisse|djarvis|jarviss|jarvice|jarbis|javis|jarvi|janvis)\b", re.I)


# Le nom seul, mal entendu (mesuré sur les vrais enregistrements de « Jarvis » dit seul) : « Já vis », « J'en vis »,
# « Jean Vice », « Jan Vice », « Janvis ? », « J'ai un vis », « J'invise »... Seulement quand c'est TOUTE la phrase.
_JARVIS_SEUL = re.compile(r"^\W*(?:j[aá]n?\W*v[ií][sc]e?|j'?en\W*vis|j'?envis+e?|jean\W*vice|jan\W*vice|janvis|j'?ai\W*(?:un\W*)?(?:vis|bis|fils)|"
                          r"j'?invise|j'?vis|tu as vis|service)\W*$", re.I)


# « Jarvis, … » en tête de phrase, mal entendu : « Jan Vie, tu m'entends ? », « J'ai un bis, … »
_JARVIS_DEBUT = re.compile(r"^\W*(?:j[aá]n?\W*vi[se]?e?|j'?en\W*vis|jean\W*vi(?:ce|e)|j'?ai\W*un\W*(?:vis|bis|fils))\s*,\s*", re.I)

# Mots propres à Jarvis que Parakeet ne connaît pas, et confusions de sons fréquentes (vues sur les vrais
# enregistrements). Chacune ne touche que la forme fautive.
_VOCABULAIRE = (
    (re.compile(r"\b(?:v[ -]?city|visity|vicity|vice cit[ée]|vie cit[ée])\b", re.I), "Vice City"),
    (re.compile(r"\bmais (notes|musiques?|photos|documents|rappels|mails|messages|fichiers|images|vidéos)\b", re.I), r"mes \1"),
    (re.compile(r"\b[ée]teig?ne\b(?= (?:le|la|les|l'|mon|ma|tout))", re.I), "éteins"),
    (re.compile(r"\blis[- ]?mo[i]?\b(?= (?:ma|mon|mes|le|la|les|l'))", re.I), "lis-moi"),
    (re.compile(r"^\W*l'[ie]ns\b(?= )", re.I), "Lance"),
    (re.compile(r"^\W*retiennent\b", re.I), "Retiens"),
    (re.compile(r"^\W*brunch\b(?= (?:gemini|groq|claude|mistral|une ia|l'ia|chat ?gpt))", re.I), "Branche"),
)


def corriger(texte):
    texte = " ".join((texte or "").split())
    # Prononciation anglophone, D séparé ou élidé par la transcription, en tête seulement.
    texte = re.sub(r"^(\W*)d(?:['’ -]\s*)?jarvis(?:se|s|e)?\b", r"\1Jarvis", texte, flags=re.I)
    if _JARVIS_SEUL.match(texte):
        return "Jarvis"
    texte = _JARVIS_DEBUT.sub("Jarvis, ", texte)
    for motif, mot in _VOCABULAIRE:
        texte = motif.sub(mot, texte)
    try:                                         # les nombres en lettres -> chiffres (« trente » -> « 30 »)
        import jarvis_nombres_ecrits
        texte = jarvis_nombres_ecrits.convertir(texte)
    except Exception as erreur:
        print("Nombres écrits :", erreur)
    return _JARVIS.sub("Jarvis", texte)


# Quand Parakeet n'est pas sûr, Whisper (qui connaît « Jarvis » et le vocabulaire de la maison) réécoute :
#  - rien entendu ;
#  - de l'anglais (Parakeet devine la langue tout seul et part parfois en anglais sur une phrase courte : « See you. ») ;
#  - un ou deux mots qui ne sont pas une petite réponse connue (« Charlie. », « Fil. », « Celui. » pour « C'est Léo »).
_ANGLAIS = re.compile(r"\b(?:you|the|that|this|what|see|mean|is|are|it's|i'm|okay|yes|why|five|hello|thanks?|please|"
                      r"how|my|your|and|with|of|to|be|was|have|so|just|right|yeah|well|it)\b", re.I)
_FRANCAIS = re.compile(r"\b(?:je|tu|il|elle|on|nous|vous|le|la|les|un|une|des|du|de|est|et|à|que|qui|pas|mets|ouvre|ferme|"
                       r"lance|dis|moi|mon|ma|mes|ton|ta|sur|dans|pour|avec|c'est|quel|quelle|combien)\b", re.I)
_PETITES_REPONSES = re.compile(r"^\W*(?:jarvis|oui|non|ok|okay|d'accord|merci(?: beaucoup)?|stop|pause|lecture|suivant|"
                               r"précédent|arrête|arrête-toi|tais-toi|chut|bonjour|bonsoir|salut|coucou|annule|vas-y|"
                               r"c'est bon|parfait|super|génial|bravo|exactement|voilà|plus fort|moins fort|"
                               r"oui merci|non merci|bonne nuit|au revoir|ouais|nan)\W*$", re.I)


def _son(mot):
    """Clé de prononciation grossière : « Paul » et « pôle » donnent la même (pol)."""
    import unicodedata
    m = unicodedata.normalize("NFD", mot.lower())
    m = "".join(c for c in m if unicodedata.category(c) != "Mn")
    for a, b in (("eau", "o"), ("au", "o"), ("ph", "f"), ("qu", "k"), ("ck", "k"), ("y", "i"), ("ei", "e"), ("ai", "e"),
                 ("h", "")):
        m = m.replace(a, b)
    m = re.sub(r"c(?=[aou])", "k", m)
    m = re.sub(r"(es|e|s|x|t|d)$", "", m) or m
    return re.sub(r"(.)\1+", r"\1", m)


def prenoms(texte, connus):
    """Parakeet ne connaît pas les prénoms de la maison : un mot qui se prononce comme l'un d'eux devient ce prénom
    (« le profil de pôle » -> « le profil de Paul »). Seulement des prénoms d'au moins 3 lettres."""
    cles = {_son(p): p for p in connus if p and len(p) >= 3}
    if not cles:
        return texte

    def remplacer(m):
        mot = m.group(0)
        p = cles.get(_son(mot))
        return p if p and mot.lower() != p.lower() and len(mot) >= 3 else mot
    return re.sub(r"[A-Za-zÀ-ÿ]+", remplacer, texte)


def _pareil(a, b):
    """Ressemblance (0 à 1) de deux retranscriptions, sans accents ni ponctuation."""
    import difflib
    import unicodedata

    def n(x):
        x = unicodedata.normalize("NFD", (x or "").lower())
        x = "".join(c for c in x if unicodedata.category(c) != "Mn")
        return " ".join(re.sub(r"[^a-z0-9 ]", " ", x).split())
    return difflib.SequenceMatcher(a=n(a), b=n(b), autojunk=False).ratio()


# Uniquement des ouvertures sans paramètre, reconnues en toutes lettres. Ce raccourci
# porte sur la transcription : toutes les restrictions de commande restent en aval.
_OUVERTURE_SIMPLE = re.compile(
    r"^(?:ouvre|lance|affiche|d[ée]marre) (?:chrome|firefox|edge|spotify|youtube|netflix|steam|roblox|discord|"
    r"deezer|brave|outlook|word|excel|powerpoint|calculatrice|notepad|paramètres|réglages)[.!?]*$", re.I)
_SALUTATION_SIMPLE = re.compile(r"^(?:(?:bonjour|bonsoir|salut|merci|coucou)[, ]+jarvis|jarvis[, ]+(?:bonjour|bonsoir|salut|merci|coucou))[.!?]*$", re.I)


def douteux(texte, vosk=None):
    """Vrai si la retranscription de Parakeet mérite une deuxième écoute par Whisper.
    Le paramètre vosk reste accepté pour la compatibilité. Son accord seul n'autorise pas une commande."""
    t = (texte or "").strip()
    if not re.search(r"\w", t):
        return True
    if _OUVERTURE_SIMPLE.fullmatch(t) or _SALUTATION_SIMPLE.fullmatch(t):
        return False
    if not _FRANCAIS.search(t):
        import jarvis_langage
        if jarvis_langage.en_anglais(t):
            return True
        if _ANGLAIS.search(t) and not jarvis_langage.FRANCAIS.intersection(re.findall(r"[a-zà-ÿ]+", t.lower())):
            return True
    mots = re.findall(r"[\w'-]+", t)
    # Pas de raccourci avec Vosk : mesuré sur les 489 enregistrements, quand les deux se trompent ils se trompent
    # souvent pareil (« Brunch Gemini », « Charlie », « Ferme crawl ») ; Whisper, qui connaît le vocabulaire, corrige.
    return len(mots) <= 2 and not _PETITES_REPONSES.match(t)


def transcrire(audio):
    """audio : float32 à 16 kHz (déjà amplifié si la voix était faible). Renvoie le texte, ou lève une erreur."""
    # 07/12/2026 : un peu de silence avant et après le son coupé : mesuré sur les ratés, le premier et le dernier mot
    # sont mieux entendus (« On a voulu » -> « Apprends ma voix », « Bien j'ai des toiles » -> « Combien j'ai… »)
    # (0,25 s avant et 0,5 s après : mesuré sur les 489 enregistrements, 0,5 s / 1 s ne faisait pas mieux et coûtait
    # 0,3 s de plus par phrase)
    son = np.concatenate((np.zeros(TAUX // 4, np.float32), sans_silence(audio).astype(np.float32),
                          np.zeros(TAUX // 2, np.float32)))
    with _verrou:
        texte = modele.recognize(son, sample_rate=TAUX)
    ecoute["essais"] += 1
    ecoute["vides"] += not re.search(r"\w", texte or "")
    return corriger(texte)
