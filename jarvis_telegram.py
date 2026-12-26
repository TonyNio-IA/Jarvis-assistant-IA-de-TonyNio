# -*- coding: utf-8 -*-
"""JARVIS - parler à Jarvis depuis Telegram, même loin de la maison (essai 2.05, idée de TonyNio, 05/12/2026).
Messages écrits et vocaux. Un vocal est transcrit sur le PC (Whisper, rien ne part ailleurs), puis Jarvis
écrit ce qu'il a compris et demande de confirmer. Il répond toujours par écrit (choix de TonyNio).

- La clé du robot (donnée par @BotFather) est rangée dans le coffre de Windows (« Jarvis-Telegram »), jamais dans un
  fichier, jamais dans le journal.
- Un seul compte Telegram commande Jarvis : celui qui a envoyé le code de liaison affiché dans la fenêtre de réglage.
  Son numéro de compte est dans telegram.json (sur ce PC). Tout autre message est ignoré : ni réponse, ni action.
- Règle non négociable (TonyNio) : un message reçu n'est jamais une autorisation. Jarvis répond « Je vais traiter :
  … Confirmer ? » et n'agit qu'après le bouton « Confirmer » ou un « oui ». Une demande non confirmée expire (5 min),
  et une nouvelle demande remplace la précédente : un « oui » ne vaut que pour la dernière question posée.
- Seule exception : juste après une demande Telegram, si Jarvis pose lui-même une question (« Dis oui pour confirmer »),
  un « oui » ou un « non » lui est transmis tel quel : c'est déjà la confirmation.
- Pour une demande Telegram, Jarvis ne parle pas à voix haute : ce qu'il aurait dit part sur Telegram.
  (Les rappels et alarmes, eux, sonnent toujours à la maison.)
- Jarvis va chercher les messages lui-même (rien à ouvrir sur la box). Sans clé ou désactivé : rien ne tourne.
"""
import json
import random
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.request

import jarvis_config

CIBLE_COFFRE = "Jarvis-Telegram"
FICHIER = "telegram.json"
ADRESSE = "https://api.telegram.org/bot{}/{}"
EXPIRATION_S = 5 * 60            # une demande non confirmée est oubliée au bout de 5 minutes
REPONSE_JARVIS_S = 3 * 60        # « oui »/« non » transmis à Jarvis s'il a posé une question il y a moins de 3 min
MESSAGE_ANCIEN_S = 10 * 60       # au démarrage : un message plus vieux n'est pas traité (Jarvis était éteint)
MAX_DEMANDE = 500                # caractères
MAX_ENVOI = 3800                 # Telegram refuse au-delà de 4096 caractères
CODE_VALIDE_S = 15 * 60          # durée de vie du code de liaison
VOCAL_MAX_S = 90                 # un vocal plus long n'est pas écouté
VOCAL_MAX_OCTETS = 5_000_000     # (Telegram en permet 20 Mo ; un vocal de 90 s en fait moins de 1)
ADRESSE_FICHIER = "https://api.telegram.org/file/bot{}/{}"

_OUI = re.compile(r"(oui|ouais|ok|okay|d'?accord|vas-?y|go|confirme[rs]?|je confirme|c'?est bon|yes)[ !.]*")
_NON = re.compile(r"(non|nan|annule[rs]?|laisse tomber|stop|arrete|no)[ !.]*")

_verrou = threading.RLock()
_etat = {"attente": None,            # {"id", "texte", "t"} : la demande qui attend « Confirmer »
         "en_cours": None,           # {"t"} : une demande Telegram est en train d'être traitée par Jarvis
         "textes": [],               # ce que Jarvis aurait dit pendant ce traitement
         "question_jarvis": 0.0,     # moment où Jarvis a posé sa propre question à la fin d'une demande Telegram
         "fil": None, "deposer": None, "arret": None}


class Demande(str):
    """Une demande venue de Telegram (texte ordinaire, reconnu par jarvis_claude.traiter_ecrit)."""
    telegram = True


def _oui_non(texte):
    """« oui », « non » ou None : la réponse courte à une question (ponctuation et « merci » acceptés)."""
    s = re.sub(r"[^a-z' -]", " ", _simple(texte).replace("’", "'"))
    s = re.sub(r"\s+", " ", s).strip(" -")
    if _NON.fullmatch(s) or re.fullmatch(r"(?:(?:non|nan|annule[rsz]?|laisse tomber|stop|arrete|no)(?: merci)? ?)+", s):
        return "non"
    if _OUI.fullmatch(s) or re.fullmatch(r"(?:(?:oui|ouais|ok|okay|d'?accord|vas-?y|go|confirme[rsz]?|je confirme|"
                                         r"c'? ?est bon|yes)(?: merci)? ?)+", s):
        return "oui"
    return None


def _simple(texte):
    t = unicodedata.normalize("NFD", str(texte or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn").strip()


# ---------- Réglages (telegram.json) et clé (coffre de Windows) ----------

def reglages():
    try:
        from jarvis_donnees import lire_json
        r = lire_json(FICHIER, {})
        return r if isinstance(r, dict) else {}
    except Exception:
        return {}


def _ecrire(**changements):
    with _verrou:
        # 2.23 (n° 192) : un fichier occupé un instant était lu comme « vide », puis réécrit vide : téléphone délié
        import jarvis_donnees
        for essai in range(4):
            r = reglages()
            r.update(changements)
            for cle in [k for k, v in r.items() if v is None]:
                del r[cle]
            if jarvis_donnees.ecrire_json(FICHIER, r):
                return r
            time.sleep(0.3)
        print("(Telegram : réglages non écrits, l'ancien fichier est gardé.)")
        return r


def cle():
    try:
        import jarvis_coffre
        return jarvis_coffre.lire(CIBLE_COFFRE).strip()
    except Exception:
        return ""


def ranger_cle(valeur):
    import jarvis_coffre
    return jarvis_coffre.ranger(CIBLE_COFFRE, "robot Telegram", valeur.strip())


def cle_valide(valeur):
    """Forme d'une clé de @BotFather : des chiffres, deux-points, puis 30 caractères ou plus."""
    return bool(re.fullmatch(r"\d{5,15}:[A-Za-z0-9_-]{30,}", str(valeur or "").strip()))


def proprietaire():
    try:
        return int(reglages().get("proprietaire") or 0)
    except (TypeError, ValueError):
        return 0


def actif():
    r = reglages()
    return bool(r.get("actif")) and bool(cle())


def oublier():
    """Retire la clé du coffre et le compte relié (« déconnecter Telegram »)."""
    try:
        import jarvis_coffre
        jarvis_coffre.retirer(CIBLE_COFFRE)
    except Exception:
        pass
    _ecrire(actif=False, proprietaire=None, chat=None, code=None, code_t=None, offset=None, robot=None)


# ---------- Appels à Telegram ----------

class ErreurTelegram(Exception):
    def __init__(self, message, code=0):
        super().__init__(message)
        self.code = code


def appel(methode, params=None, delai=20, la_cle=None):
    """Appelle l'API Telegram. Le message d'erreur ne contient jamais la clé."""
    k = la_cle or cle()
    if not k:
        raise ErreurTelegram("pas de clé", 0)
    donnees = json.dumps(params or {}, ensure_ascii=False).encode("utf-8")
    requete = urllib.request.Request(ADRESSE.format(k, methode), data=donnees,
                                     headers={"Content-Type": "application/json", "User-Agent": "Jarvis"})
    try:
        with urllib.request.urlopen(requete, timeout=delai) as r:
            reponse = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            description = json.loads(e.read().decode("utf-8")).get("description", "")
        except Exception:
            description = ""
        raise ErreurTelegram(f"HTTP {e.code} {description}".replace(k, "<clé>"), e.code) from None
    except Exception as e:
        raise ErreurTelegram(f"{type(e).__name__} {e}".replace(k, "<clé>"), 0) from None
    if not reponse.get("ok"):
        raise ErreurTelegram(str(reponse.get("description", "refus")).replace(k, "<clé>"),
                             int(reponse.get("error_code") or 0))
    return reponse.get("result")


def envoyer(texte, boutons=None, chat=None):
    """Envoie un message au compte relié. Renvoie le numéro du message, ou None."""
    chat = chat or reglages().get("chat") or proprietaire()
    if not chat or not texte:
        return None
    texte = str(texte)
    if len(texte) > MAX_ENVOI:
        texte = texte[:MAX_ENVOI].rsplit(" ", 1)[0] + " […]"
    params = {"chat_id": chat, "text": texte}
    if boutons:
        params["reply_markup"] = {"inline_keyboard": [boutons]}
    try:
        resultat = appel("sendMessage", params)
        return (resultat or {}).get("message_id")
    except ErreurTelegram as e:
        print("(Telegram : message non envoyé :", e, ")")
        return None


def _retirer_boutons(chat, message_id):
    if chat and message_id:
        try:
            appel("editMessageReplyMarkup", {"chat_id": chat, "message_id": message_id,
                                             "reply_markup": {"inline_keyboard": []}})
        except ErreurTelegram:
            pass


def telecharger(file_id):
    """Les octets d'un fichier envoyé au robot (un vocal). Lève ErreurTelegram ; la clé n'apparaît jamais."""
    infos = appel("getFile", {"file_id": file_id}) or {}
    chemin = infos.get("file_path")
    if not chemin:
        raise ErreurTelegram("fichier introuvable", 0)
    if int(infos.get("file_size") or 0) > VOCAL_MAX_OCTETS:
        raise ErreurTelegram("fichier trop gros", 413)
    k = cle()
    requete = urllib.request.Request(ADRESSE_FICHIER.format(k, chemin), headers={"User-Agent": "Jarvis"})
    try:
        with urllib.request.urlopen(requete, timeout=30) as r:
            octets = r.read(VOCAL_MAX_OCTETS + 1)
    except Exception as e:
        raise ErreurTelegram(f"{type(e).__name__} {e}".replace(k, "<clé>"), 0) from None
    if len(octets) > VOCAL_MAX_OCTETS:
        raise ErreurTelegram("fichier trop gros", 413)
    return octets


def decoder(octets):
    """Le son (OGG/Opus de Telegram, MP3, M4A...) en échantillons 16 kHz mono, entre -1 et 1."""
    import io
    import av
    import numpy as np
    reech = av.AudioResampler(format="s16", layout="mono", rate=16000)
    morceaux = []
    with av.open(io.BytesIO(octets)) as conteneur:
        for trame in conteneur.decode(audio=0):
            for sortie in reech.resample(trame):
                morceaux.append(sortie.to_ndarray().flatten())
        for sortie in reech.resample(None):
            morceaux.append(sortie.to_ndarray().flatten())
    if not morceaux:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(morceaux).astype(np.float32) / 32768.0


def transcrire(audio):
    """Le texte entendu ("" si rien de clair), ou None si Whisper n'est pas encore prêt. Même réglages que le micro."""
    import sys
    import numpy as np
    j = sys.modules.get("jarvis_claude")
    if j is None or getattr(j, "whisper", None) is None:
        return None
    if len(audio) < 16000 * 0.3:
        return ""
    crete = float(np.max(np.abs(audio)))
    if crete < 0.01:
        return ""
    if crete < 0.5:
        audio = audio * (0.7 / crete)                 # voix faible : on l'amplifie
    audio = np.concatenate((np.zeros(8000, dtype=np.float32), audio.astype(np.float32)))
    options = {"language": "fr", "beam_size": j.WHISPER_FAISCEAU,
               "temperature": getattr(j, "WHISPER_TEMPERATURES", (0.0, 0.4)), **getattr(j, "WHISPER_OPTIONS", {})}
    try:
        amorce = j._vocabulaire()
    except Exception:
        amorce = ""
    with j.verrou_whisper:                            # une retranscription à la fois (micro, tablette, Telegram)
        segments, _ = j.whisper.transcribe(audio, **options, **({"initial_prompt": amorce} if amorce else {}))
        texte = " ".join(s.text for s in segments).strip()
    try:
        if not texte or j._HALLUCINATION.search(texte) or j._repetitif(texte):
            return ""
    except Exception:
        pass
    return texte


# ---------- Liaison avec le compte Telegram (fenêtre de réglage) ----------

def nouveau_code():
    code = "%06d" % random.SystemRandom().randint(0, 999999)
    _ecrire(code=code, code_t=time.time())
    return code


def lier_si_code(message, maintenant=None):
    """Un message privé contenant le bon code (encore valable) relie ce compte. Renvoie True si relié."""
    r = reglages()
    code, code_t = str(r.get("code") or ""), float(r.get("code_t") or 0)
    maintenant = time.time() if maintenant is None else maintenant
    if not code or maintenant - code_t > CODE_VALIDE_S:
        return False
    chat = message.get("chat") or {}
    de = message.get("from") or {}
    if chat.get("type") != "private" or de.get("is_bot") or not de.get("id"):
        return False
    if re.sub(r"\D", "", str(message.get("text") or "")) != code:
        return False
    _ecrire(proprietaire=int(de["id"]), chat=int(chat.get("id") or de["id"]), actif=True, code=None, code_t=None)
    return True


# ---------- Messages reçus ----------

AIDE = ("Bonjour, c'est Jarvis. Écris-moi ce que tu veux, comme tu me le dirais à la maison.\n"
        "Avant de faire quoi que ce soit, je te demande toujours de confirmer.\n"
        "Tu peux m'écrire ou m'envoyer un vocal ; je te réponds toujours par écrit.")
EN_COURS_MAX_S = 10 * 60         # au-delà, une demande « en cours » est considérée comme perdue


def _confirmation_jarvis():
    """Vrai si Jarvis attend lui-même un « oui » (une question posée par une commande)."""
    try:
        import jarvis_commandes
        return bool(jarvis_commandes.confirmation_en_attente())
    except Exception:
        return False


def _occupe(maintenant):
    en_cours = _etat["en_cours"]
    if en_cours and maintenant - en_cours["t"] > EN_COURS_MAX_S:
        _etat["en_cours"], _etat["textes"] = None, []
        # 15/12/2026 : avant, cette demande était oubliée sans rien dire
        envoyer(f"Ta demande précédente{_entre_guillemets(en_cours.get('texte'))} n'a pas eu de réponse au bout de "
                f"{EN_COURS_MAX_S // 60} minutes : je ne sais pas si elle a été faite. Vérifie avant de la renvoyer.")
        _sauver_suivi()
        return False
    return bool(en_cours)


def _lancer(texte, maintenant, annoncer=False):
    deposer = _etat["deposer"]
    if not deposer:
        envoyer("Jarvis n'est pas encore prêt à la maison : réessaie dans une minute.")
        return "pas_pret"
    if annoncer:
        envoyer("👍 Je m'en occupe.")
    with _verrou:
        _etat["en_cours"], _etat["textes"] = {"t": maintenant, "capture": False, "texte": texte}, []
    _sauver_suivi()                           # noté AVANT de la confier à Jarvis : s'il s'arrête, on le saura
    deposer(Demande(texte))
    return "lance"


def _confirmer(ident, maintenant):
    with _verrou:
        attente = _etat["attente"]
        if not attente or attente["id"] != ident:
            attente = None
        else:
            _etat["attente"] = None
    if not attente or maintenant - attente["t"] > EXPIRATION_S:
        envoyer("Cette demande a expiré ou a été remplacée : renvoie-la si besoin.")
        return "expire"
    if _occupe(maintenant):
        envoyer("Je m'occupe encore de ta demande précédente, attends ma réponse.")
        return "occupe"
    return _lancer(attente["texte"], maintenant, annoncer=True)


def _annuler(ident=None):
    with _verrou:
        attente = _etat["attente"]
        if attente and (ident is None or attente["id"] == ident):
            _etat["attente"] = None
            return True
    return False


def _bouton(requete, maintenant):
    de = (requete.get("from") or {}).get("id")
    try:
        appel("answerCallbackQuery", {"callback_query_id": requete.get("id")})
    except ErreurTelegram:
        pass
    if not de or de != proprietaire():
        return "ignore"
    message = requete.get("message") or {}
    _retirer_boutons((message.get("chat") or {}).get("id"), message.get("message_id"))
    action, _, ident = str(requete.get("data") or "").partition(":")
    if action == "ok":
        return _confirmer(ident, maintenant)
    if action == "non":
        if _annuler(ident):
            envoyer("D'accord, j'annule : je ne fais rien.")
            return "annule"
        envoyer("Cette demande n'était plus en attente : rien n'a été fait.")
        return "expire"
    return "ignore"


def _proposer(texte, maintenant, entendu=False):
    """Montre ce que Jarvis va faire et attend « Confirmer ». Une nouvelle demande remplace la précédente."""
    if len(texte) > MAX_DEMANDE:
        envoyer(f"Ta demande est trop longue ({len(texte)} caractères, {MAX_DEMANDE} au plus) : raccourcis-la.")
        return "trop_long"
    attente = _etat["attente"]
    if attente:
        _retirer_boutons(reglages().get("chat"), attente.get("message"))
    ident = "%08x" % random.SystemRandom().getrandbits(32)
    question = (f"🎧 J'ai compris : « {texte} »\nConfirmer ? (Si ce n'est pas ça, appuie sur Annuler et renvoie-le.)"
                if entendu else f"Je vais traiter ta demande : « {texte} »\nConfirmer ?")
    numero = envoyer(question, boutons=[{"text": "✅ Confirmer", "callback_data": "ok:" + ident},
                                        {"text": "❌ Annuler", "callback_data": "non:" + ident}])
    with _verrou:
        _etat["attente"] = {"id": ident, "texte": texte, "t": maintenant, "message": numero}
    return "attente"


def _ecouter(vocal, maintenant):
    """Un vocal : téléchargé, transcrit sur ce PC, puis proposé comme une demande écrite (jamais exécuté direct)."""
    if _occupe(maintenant):
        envoyer("Je m'occupe encore de ta demande précédente, attends ma réponse.")
        return "occupe"
    duree = int(vocal.get("duration") or 0)
    if duree > VOCAL_MAX_S:
        envoyer(f"Ton vocal est trop long ({duree} s) : {VOCAL_MAX_S} secondes au plus. Raccourcis-le ou écris ta demande.")
        return "vocal_long"
    if not vocal.get("file_id"):
        return "ignore"
    envoyer("🎧 J'écoute ton vocal…")
    try:
        texte = transcrire(decoder(telecharger(vocal["file_id"])))
    except ErreurTelegram as e:
        print("(Telegram : vocal non récupéré :", e, ")")
        envoyer("Je n'ai pas réussi à récupérer ton vocal : renvoie-le, ou écris ta demande.")
        return "vocal_erreur"
    except Exception as e:
        print("(Telegram : vocal illisible :", type(e).__name__, e, ")")
        envoyer("Je n'ai pas réussi à lire ton vocal : renvoie-le, ou écris ta demande.")
        return "vocal_erreur"
    if texte is None:
        envoyer("Je démarre encore et ne peux pas écouter les vocaux pour l'instant : réessaie dans une minute, "
                "ou écris ta demande.")
        return "pas_pret"
    texte = re.sub(r"^\W*jarvis\b[\s,.!?]*", "", re.sub(r"\s+", " ", texte).strip(), flags=re.I).strip()
    if not texte or not re.search(r"\w", texte):
        envoyer("Je n'ai rien compris dans ton vocal : tu peux le refaire en parlant plus près du téléphone, "
                "ou l'écrire ?")
        return "vocal_vide"
    reponse = _oui_non(texte)
    if reponse == "non" and _annuler():          # annuler à la voix ne peut rien faire de mal
        envoyer("D'accord, j'annule : je ne fais rien.")
        return "annule"
    if reponse:                                   # une confirmation, jamais à la voix : Whisper a pu mal entendre
        envoyer("Pour confirmer, appuie sur ✅ Confirmer ou écris « oui » : je ne prends jamais une confirmation "
                "dans un vocal, au cas où j'aurais mal entendu.")
        return "vocal_confirmation"
    return _proposer(texte, maintenant, entendu=True)


def recevoir(maj, maintenant=None):
    """Traite une mise à jour reçue de Telegram. Renvoie un mot qui dit ce qui a été fait (pour les essais)."""
    maintenant = time.time() if maintenant is None else maintenant
    if isinstance(maj.get("callback_query"), dict):
        return _bouton(maj["callback_query"], maintenant)
    message = maj.get("message")
    if not isinstance(message, dict):
        return "ignore"
    chat = message.get("chat") or {}
    if not proprietaire():
        if lier_si_code(message, maintenant):
            envoyer("C'est relié ! Je n'obéirai qu'à ce compte Telegram.\n\n" + AIDE, chat=chat.get("id"))
            return "relie"
        return "ignore"
    if (message.get("from") or {}).get("id") != proprietaire() or chat.get("type") != "private":
        return "ignore"                       # un inconnu, un groupe : aucune réponse, aucune action
    texte = re.sub(r"\s+", " ", str(message.get("text") or "")).strip()
    if maintenant - float(message.get("date") or 0) > MESSAGE_ANCIEN_S:
        extrait = (texte[:60] + "…") if len(texte) > 60 else texte
        envoyer(f"J'ai reçu ton message « {extrait} » alors que j'étais éteint ou hors ligne : je ne l'ai pas "
                "traité. Renvoie-le s'il est toujours d'actualité." if texte else
                "J'ai reçu un message alors que j'étais éteint ou hors ligne : je ne l'ai pas traité.")
        return "ancien"
    if message.get("video_note") or message.get("video"):
        envoyer("Je ne regarde pas les vidéos : envoie-moi un vocal ou écris ta demande.")
        return "video"
    vocal = message.get("voice") or message.get("audio")
    if isinstance(vocal, dict):
        return _ecouter(vocal, maintenant)
    if not texte:
        envoyer("Je comprends les messages écrits et les vocaux (pas les photos ni les fichiers).")
        return "vide"
    s = _simple(texte)
    if s in ("/start", "/aide", "/help", "aide"):
        envoyer(AIDE)
        return "aide"
    if _occupe(maintenant):
        envoyer("Je m'occupe encore de ta demande précédente, attends ma réponse.")
        return "occupe"
    reponse = _oui_non(texte)
    oui, non = reponse == "oui", reponse == "non"
    if (oui or non) and maintenant - _etat["question_jarvis"] <= REPONSE_JARVIS_S and _confirmation_jarvis():
        _etat["question_jarvis"] = 0.0        # la réponse à la question que Jarvis vient de poser
        _annuler()
        return _lancer(texte, maintenant)
    attente = _etat["attente"]
    if attente and maintenant - attente["t"] <= EXPIRATION_S:
        if oui:
            _retirer_boutons(reglages().get("chat"), attente.get("message"))
            return _confirmer(attente["id"], maintenant)
        if non:
            _retirer_boutons(reglages().get("chat"), attente.get("message"))
            _annuler()
            envoyer("D'accord, j'annule : je ne fais rien.")
            return "annule"
    if oui or non:
        envoyer("Il n'y a aucune demande en attente de confirmation.")
        return "rien_a_confirmer"
    return _proposer(texte, maintenant)


# ---------- Pendant que Jarvis traite une demande Telegram (appelé par jarvis_claude et jarvis_voix) ----------

def debut_traitement(demande):
    """Appelé quand Jarvis commence une demande écrite. Vrai si elle vient de Telegram : sa voix part alors sur
    Telegram au lieu d'être dite à la maison."""
    if not getattr(demande, "telegram", False):
        return False
    with _verrou:
        _etat["en_cours"] = {"t": time.time(), "capture": True, "texte": str(demande)}
        _etat["textes"] = []
    return True


def en_traitement():
    """Vrai pendant que Jarvis traite une demande venue de Telegram (le son du PC n'est alors pas baissé)."""
    en_cours = _etat["en_cours"]
    return bool(en_cours and en_cours.get("capture"))


def capturer(texte, toujours=False):
    """Appelé par jarvis_voix.speak. Vrai si le texte est gardé pour Telegram (Jarvis ne le dit pas).
    Un rappel ou une alarme (toujours=True) sonne quand même à la maison."""
    if toujours or not texte:
        return False
    with _verrou:
        en_cours = _etat["en_cours"]
        if not (en_cours and en_cours.get("capture")):
            return False
        _etat["textes"].append(str(texte))
    return True


def _nettoyer(texte):
    try:
        import jarvis_voix
        texte = jarvis_voix.sans_balises_voix(texte)
    except Exception:
        pass
    return re.sub(r"<[^>]{1,40}>", "", str(texte)).strip()


def fin_traitement():
    """Appelé quand Jarvis a fini la demande Telegram : envoie ce qu'il aurait dit."""
    with _verrou:
        textes, _etat["textes"], _etat["en_cours"] = _etat["textes"], [], None
    question = _confirmation_jarvis()
    if question:
        _etat["question_jarvis"] = time.time()
    morceaux = []
    for t in textes:
        t = _nettoyer(t)
        if t and t not in morceaux:
            morceaux.append(t)
    texte = "\n".join(morceaux) or "Terminé (je n'ai rien eu à répondre)."
    if question:
        texte += "\n\n(Réponds « oui » ou « non ».)"
    envoyer(texte)
    _sauver_suivi()                           # la demande est terminée et la réponse envoyée


# ---------- Le fil qui va chercher les messages ----------

def _boucle(arret):
    pause = 5
    while not arret.is_set():
        if not actif() or not proprietaire():
            arret.wait(30)
            continue
        params = {"timeout": 25, "allowed_updates": ["message", "callback_query"]}
        offset = reglages().get("offset")
        if offset:
            params["offset"] = int(offset)
        try:
            liste = appel("getUpdates", params, delai=40) or []
            pause = 5
        except ErreurTelegram as e:
            print("(Telegram :", e, ")")
            if e.code in (401, 404):          # clé refusée (robot supprimé, clé changée)
                arret.wait(600)
            elif e.code == 409:               # un autre programme lit les messages de ce robot
                arret.wait(60)
            else:                             # pas d'Internet, Telegram injoignable...
                arret.wait(pause)
                pause = min(pause * 2, 300)
            continue
        if not _etat.get("repris"):
            _etat["repris"] = _reprendre_apres_arret()
        for maj in liste:
            recevoir_avec_suivi(maj)


# ---------- Aucun message perdu sans le dire (15/12/2026) ----------
# Avant : l'offset Telegram était enregistré AVANT de traiter le message (pour ne jamais le rejouer, ce qui reste vrai).
# Mais si Jarvis s'arrêtait à ce moment-là, ou pendant la demande, le message était perdu sans que personne le sache.
# Maintenant, l'état du dernier message est noté dans telegram.json (« suivi ») : reçu, en attente de confirmation,
# en cours chez Jarvis ; effacé quand c'est fini. Au démarrage suivant, s'il en reste un, Jarvis le DIT sur Telegram,
# sans jamais le refaire tout seul (règle : un message n'est jamais une autorisation).
SUIVI_MAX_S = 7 * 24 * 3600      # un suivi plus vieux (Jarvis éteint une semaine) est oublié sans message


def _entre_guillemets(texte):
    texte = re.sub(r"\s+", " ", str(texte or "")).strip()
    if not texte:
        return ""
    return " « " + ((texte[:60] + "…") if len(texte) > 60 else texte) + " »"


def _du_proprietaire(maj):
    if not proprietaire():
        return False
    if isinstance(maj.get("callback_query"), dict):
        return (maj["callback_query"].get("from") or {}).get("id") == proprietaire()
    message = maj.get("message") if isinstance(maj.get("message"), dict) else {}
    return (message.get("from") or {}).get("id") == proprietaire() and (message.get("chat") or {}).get("type") == "private"


def _texte_maj(maj):
    message = maj.get("message") if isinstance(maj.get("message"), dict) else {}
    if message.get("voice") or message.get("audio"):
        return "(un vocal)"
    if isinstance(maj.get("callback_query"), dict):
        attente = _etat["attente"]
        return attente["texte"] if attente else ""
    return str(message.get("text") or "")


def _sauver_suivi():
    """Écrit dans telegram.json où en est la dernière demande (ou rien si tout est terminé)."""
    with _verrou:
        en_cours, attente = _etat["en_cours"], _etat["attente"]
        if en_cours:
            suivi = {"etat": "en_cours", "texte": en_cours.get("texte", ""), "t": en_cours.get("t", time.time())}
        elif attente:
            suivi = {"etat": "attente", "texte": attente.get("texte", ""), "t": attente.get("t", time.time())}
        else:
            suivi = None
        _ecrire(suivi=suivi)


def recevoir_avec_suivi(maj):
    """Un message reçu : offset ET « reçu » écrits ensemble avant de le traiter (jamais rejoué deux fois), puis le
    suivi mis à jour. Une erreur pendant le traitement est dite à la personne (avant : seulement dans le journal)."""
    ident = int(maj.get("update_id", 0) or 0)
    du_proprietaire = _du_proprietaire(maj)
    suivi = {"etat": "recu", "texte": _texte_maj(maj)[:200], "t": time.time()} if du_proprietaire else None
    if suivi is None and (_etat["en_cours"] or _etat["attente"]):
        _ecrire(offset=ident + 1)              # un inconnu : on ne touche pas au suivi de la vraie demande
    else:
        _ecrire(offset=ident + 1, suivi=suivi)
    try:
        resultat = recevoir(maj)
        print("(Telegram :", resultat, ")")
    except Exception as e:
        resultat = "erreur"
        print("(Telegram : message non traité :", type(e).__name__, e, ")")
        if du_proprietaire:
            envoyer(f"Je n'ai pas pu traiter ton message{_entre_guillemets(suivi and suivi['texte'])} (une erreur de "
                    "mon côté) : rien n'a été fait. Renvoie-le dans un instant.")
    _sauver_suivi()
    return resultat


def _reprendre_apres_arret():
    """Au démarrage : s'il reste une demande d'avant l'arrêt de Jarvis, le dire (sans la refaire). Vrai quand c'est
    réglé (rien à dire, ou message bien parti) ; faux si le message n'a pas pu partir (on réessaiera)."""
    suivi = reglages().get("suivi")
    if not isinstance(suivi, dict):
        return True
    if time.time() - float(suivi.get("t") or 0) > SUIVI_MAX_S:
        _ecrire(suivi=None)
        return True
    x = _entre_guillemets(suivi.get("texte"))
    etat = suivi.get("etat")
    if etat == "en_cours":
        texte = (f"Je me suis arrêté pendant que je traitais ta demande{x} : elle a pu n'être faite qu'en partie. "
                 "Vérifie avant de la renvoyer.")
    elif etat == "attente":
        texte = (f"Je me suis arrêté pendant que ta demande{x} attendait ta confirmation : elle est annulée, rien n'a "
                 "été fait. Renvoie-la si besoin.")
    else:
        texte = (f"Je me suis arrêté au moment où ton message{x} arrivait : je ne l'ai pas traité. Renvoie-le s'il "
                 "est toujours d'actualité.")
    if envoyer(texte) is None:
        return False
    _ecrire(suivi=None)
    print("(Telegram : demande d'avant l'arrêt signalée :", etat, ")")
    return True


def demarrer(deposer):
    """Lancé par Jarvis au démarrage. deposer(demande) : met une demande écrite dans la file de Jarvis.
    Sans réglage Telegram, le fil attend sans rien appeler sur Internet."""
    with _verrou:
        _etat["deposer"] = deposer
        if _etat["fil"] is not None and _etat["fil"].is_alive():
            return
        _etat["arret"] = threading.Event()
        _etat["fil"] = threading.Thread(target=_boucle, args=(_etat["arret"],), daemon=True, name="telegram")
        _etat["fil"].start()


def arreter():
    if _etat["arret"] is not None:
        _etat["arret"].set()
