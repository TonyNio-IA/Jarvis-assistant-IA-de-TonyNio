# -*- coding: utf-8 -*-
"""
JARVIS 2.11 - demandes vues dans les conversations des utilisateurs du 13 et du 14/12/2026 (344 conversations, 13 PC).
Chaque réponse est honnête : ce que Jarvis ne peut pas faire, il le dit.

  secours        « appelle les secours » : Jarvis ne peut pas téléphoner, il donne les numéros (une IA avait répondu
                 « c'est fait, les secours ont été prévenus »)
  lecture        « réactive la musique », « remets en route la musique dans Spotify », « lecture Spotify »,
                 « mais en pose la musique », « appuie sur lecture » : la touche lecture/pause, pas une recherche
  plein écran    « mets la vidéo en plein écran », « en grand » : la vidéo affichée devant, pas une autre vidéo
  Discord        « démute-moi sur Discord », « appelle X sur Discord » : Jarvis ne pilote pas Discord, il le dit
  Home Assistant « installe Home Assistant » n'ouvre plus la page des assistants IA
  nouveautés     « quelles sont tes améliorations », « qu'est-ce que la mise à jour apporte » -> « quoi de neuf »
  Gemini         « blanc Gemini », « brancher sur Gemini » (mal entendus) -> « branche Gemini »
  répétition     « lance un dé lance un dé » -> « lance un dé »
  deux lancements « ouvre Epic Games et après Fortnite », « ouvre le navigateur et va me chercher le site X »
  normaliser()   « olama » = Ollama, « epi game » = Epic Games, « mes pauses la vidéo » = mets en pause la vidéo
"""
import ctypes
import re
import time
import unicodedata


def _simple(t):
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", t).strip(" .!?,;:")


def _tv(tu, vous):
    try:
        import jarvis_demandes175
        return jarvis_demandes175._tv(tu, vous)
    except Exception:
        return vous


# ---------- normalisation (avant toute commande) ----------

_REGLES = (
    (re.compile(r"\b(?:olama|olamma|ola ma|o lama|holama|olla ma|ollamma)\b"), "ollama"),
    (re.compile(r"\b(?:epi ?games?|epic game|epik games?|épique games?)\b"), "epic games"),
    # « mes pauses la vidéo », « mais en pose la musique » : « mets en pause ... »
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:mes|mais|met|mets) (?:pauses?|poses?) (la|le|ma|mon) "
                r"(?=(?:musique|vidéo|video|chanson|lecture|morceau)\b)"), r"\1mets en pause \2 "),
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:mes|mais|met|mets) en (?:pose|poses|pauses) (?=(?:la|le|ma|mon)\b)"),
     r"\1mets en pause "),
    # 15/12/2026 (Drive) : « on lance la musique » répondait « je ne trouve pas musique sur ce PC »
    (re.compile(r"^(\W*(?:jarvis\W+)?)on (?=(?:lance|met|mets|remet|remets|relance|coupe|arr[eê]te|ouvre|ferme|baisse|"
                r"monte|joue|passe)\b)"), r"\1"),
    # « apple toi moseur », « appeltois, Mouser » : « appelle-toi » mal entendu
    (re.compile(r"\b(?:apple|appel+e?s?|apel+e?)[- ]?tois?\b,?"), "appelle-toi"),
    (re.compile(r"\b(?:appel|apple|appl)\s?(?:tv|t[ée]v[ée]|t[ée]l[ée])\b"), "apple tv"),
    (re.compile(r"^(\W*(?:jarvis\W+)?)associ(?:[ée]s?|er|ez)\s+(?:à|a|avec)\s+(?:l'|la |le )?(?=apple tv\b)"),
     r"\1associe-toi à l'"),
    (re.compile(r"\bconnett(?=e|er|ez)"), "connect"),
    (re.compile(r"\b(?:contente?[- ]?(?:manager|ma nature|maneture|manageur)|compteur maneture)\b"), "content manager"),
)


def normaliser(t):
    """La phrase (en minuscules) ramenée à une forme connue ; inchangée si aucune règle ne s'applique."""
    avant = t
    for motif, remplacement in _REGLES:
        t = motif.sub(remplacement, t)
    return t if t.strip(" ,.!?") else avant


# ---------- secours ----------

_URGENCE = r"(?:secours|samu|pompiers?|ambulances?|urgences|police|gendarmes?|gendarmerie|services? d'urgences?)"
_NUMERO = r"(?:15|17|18|112|114|quinze|dix[- ]sept|dix[- ]huit|cent douze)"
_SECOURS = re.compile(
    r"\b(?:appel\w*|telephone\w*|previen\w*|contact\w*|alerte\w*|joins|joindre)\b.{0,30}?"
    r"\b(?:les |la |le |l'|une |un |des |aux |au |du )" + _URGENCE + r"\b"
    r"|\b(?:appel\w*|compose\w*|telephone\w* au?)\s+(?:le |au )?" + _NUMERO + r"\b(?! (?:heures?|h\b|minutes?|janvier|"
    r"fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre))"
    r"|\b(?:je veux|je voudrais|j'ai besoin|il (?:me |nous )?faut|on a besoin)\b.{0,15}?"
    r"\b(?:les |des |du |le |la |une |un |d'une )(?:secours|samu|pompiers?|ambulance|urgences|police|gendarmes?)\b"
    r"|\b(?:numero|numeros)\b.{0,25}\b(?:des |du |de la |de l'|d')" + _URGENCE + r"\b"
    r"|^\W*(?:jarvis\W+)?(?:au secours|sos)(?:\W+jarvis)?\W*$")
_PAS_SECOURS = re.compile(r"\b(?:films?|series?|jeux?|chansons?|musiques?|videos?|youtube|episodes?|livres?|histoires?|"
                          r"blagues?|gta|sims|minecraft|fortnite|roblox|police d'ecriture|police de caracteres?|"
                          r"roue de secours|sortie de secours|copie de secours|cle de secours|police d'assurance|mails?|messages?|sms|lettres?|courriers?)\b")
# ce qu'une IA n'a jamais le droit d'affirmer : Jarvis ne téléphone pas
_FAUSSE_ALERTE = re.compile(
    r"\b(?:secours|urgences?|samu|pompiers|police|ambulance)\b.{0,60}\b(?:prevenus?|alertes?|appeles?|contactes?|"
    r"envoyes?)\b|\bje (?:previens|appelle|contacte|alerte|m'en charge)\b.{0,40}\b(?:secours|urgences?|samu|"
    r"pompiers|police|ambulance)\b")


def reponse_secours():
    return _tv("Je ne peux pas appeler les secours : je n'ai pas de téléphone. Prends un téléphone et compose le 112 tout "
               "de suite. Le 15 pour le SAMU, le 18 pour les pompiers, le 17 pour la police ; le 114 par SMS si tu ne "
               "peux pas parler.",
               "Je ne peux pas appeler les secours : je n'ai pas de téléphone. Prenez un téléphone et composez le 112 tout "
               "de suite. Le 15 pour le SAMU, le 18 pour les pompiers, le 17 pour la police ; le 114 par SMS si vous ne "
               "pouvez pas parler.")


def est_secours(texte):
    s = _simple(texte)
    return bool(s and len(s.split()) <= 30 and _SECOURS.search(s) and not _PAS_SECOURS.search(s))


def secours(s):
    if len(s.split()) <= 30 and _SECOURS.search(s) and not _PAS_SECOURS.search(s):
        return reponse_secours()
    return None


def fausse_alerte(texte):
    """Vrai si une réponse d'IA (courte, pas une histoire) prétend avoir prévenu les secours."""
    s = _simple(texte)
    return bool(s and len(s.split()) <= 80 and _FAUSSE_ALERTE.search(s) and not _PAS_SECOURS.search(s))


# ---------- lecture, pause ----------

_M = r"(?:musiques?|music|chanson|morceau|piste|titre|video|lecture|playlist)"
_SERVICE = r"(?:spotify|deezer|youtube music|apple music|vlc)"
_POLI = r"(?:\s+(?:maintenant|s'il te plait|s'il vous plait|stp|svp|merci))*\W*$"
_SUR = r"(?:\s+(?:(?:de|dans|sur|avec|a)\s+)?(?:l'application |l'appli )?(?P<service>" + _SERVICE + r"))?"
_DEB = (r"^\W*(?:jarvis\W+)?(?:(?:euh|et|bon|allez|ok|maintenant|tu peux|peux[- ]tu|est[- ]ce que tu peux|pourrais[- ]tu|"
        r"on|je veux que tu|il faut que tu)\s+)*")
_EN_ROUTE = r"en (?:route|marche|play|lecture)"
_V_REPRISE = (r"(?:reactive[rsz]?|relance[rsz]?|remets?|remet|remettre|reprends?|reprendre|rallume[rsz]?|"
              r"(?:re)?mets?(?:[- ]moi)? " + _EN_ROUTE + r"|(?:re)?mettre " + _EN_ROUTE + r"|(?:re)?met " + _EN_ROUTE + r")")
_ART = r"(?:la |le |ma |mon |ta |cette |ce |de la |du |les )?"
_REPRISE = (
    re.compile(_DEB + _V_REPRISE + r"\s+" + _ART + _M + _SUR + _POLI),
    re.compile(_DEB + r"(?:(?:re)?mets?|(?:re)?met|(?:re)?mettre)\s+(?:la |le |ma |mon )" + _M + r"\s+" + _EN_ROUTE + _SUR + _POLI),
    re.compile(_DEB + r"(?:(?:fais?|fait|lance[rsz]?|mets?|met|demarre)\s+)?(?:la |une |en )?lecture"
               r"(?:\s+(?:de |du )?(?:la |ma |le |mon )?(?:musiques?|music|video|chanson|son))?" + _SUR + _POLI),
    # « lance la musique Spotify », « mets la musique dans Spotify » : aucun titre, seulement le service
    re.compile(_DEB + r"(?:lance[rsz]?|mets?|met|joue[rsz]?|demarre[rsz]?|ecoute[rsz]?)(?:[- ]moi)?\s+(?:un peu )?"
               r"(?:de la |la |ma |de |du |le |mon )?(?:musiques?|music|lecture)\s+(?:(?:de|dans|sur|avec|a)\s+)?"
               r"(?:l'application |l'appli )?(?P<service>" + _SERVICE + r")" + _POLI),
)
_ARRET = (
    re.compile(_DEB + r"(?:mets?|met|mettre|mettez)(?:[- ]moi)?\s+(?:en |sur )(?:pause|pose)\s+" + _ART + _M + _SUR + _POLI),
    re.compile(_DEB + r"(?:mets?|met|mettre)\s+(?:la |le |ma |mon )" + _M + r"\s+(?:en|sur) (?:pause|pose)" + _SUR + _POLI),
)
_TOUCHE_LECTURE = re.compile(r"^\W*(?:jarvis\W+)?(?:appuie[rsz]?|appuyer) sur (?:la touche )?(?P<quoi>lecture|play|pause|"
                             r"lecture pause|play pause)\W*$")
_PROGRAMMES = {"spotify": "spotify", "deezer": "deezer", "vlc": "vlc"}
_NOMS = {"spotify": "Spotify", "deezer": "Deezer", "vlc": "VLC", "youtube music": "YouTube Music",
         "apple music": "Apple Music"}


def _touche(code):
    ctypes.windll.user32.keybd_event(code, 0, 0, 0)
    ctypes.windll.user32.keybd_event(code, 0, 2, 0)


def _etat_son(programme):
    """« joue », « muet » (ouvert, mais aucun son), « ferme » (pas ouvert) ou None si on ne peut pas le savoir."""
    try:
        from pycaw.pycaw import AudioUtilities, IAudioMeterInformation
        ouvert = False
        for session in AudioUtilities.GetAllSessions():
            try:
                if not session.Process or session.Process.name().lower().removesuffix(".exe") != programme:
                    continue
                ouvert = True
                if session._ctl.QueryInterface(IAudioMeterInformation).GetPeakValue() > 0.001:
                    return "joue"
            except Exception:
                continue
        if ouvert:
            return "muet"
    except Exception as erreur:
        print("Son des applications :", type(erreur).__name__)
        return None
    try:
        import psutil
        for p in psutil.process_iter(["name"]):
            if str(p.info.get("name") or "").lower().removesuffix(".exe") == programme:
                return "muet"
        return "ferme"
    except Exception:
        return None


_ouverture = {"service": "", "quand": 0.0}      # le service qu'on vient d'ouvrir : pas un nouvel onglet à chaque demande


def lecture(s, relancer=None):
    m = _TOUCHE_LECTURE.match(s)
    if m:
        return __import__("jarvis_musique").appuyer(_touche, m.group("quoi") == "pause")
    if re.search(r"\b(?:tele|television|tv|freebox|apple tv|ps5|playstation|au debut|a zero)\b", s):
        return None
    for motif in _ARRET:
        if motif.match(s):
            return __import__("jarvis_musique").appuyer(_touche, True)
    for motif in _REPRISE:
        m = motif.match(s)
        if not m:
            continue
        service = m.groupdict().get("service")
        programme = _PROGRAMMES.get(service or "")
        if programme:
            etat = _etat_son(programme)
            nom = _NOMS[service]
            if etat == "joue":
                return f"{nom} joue déjà."
            recent = _ouverture["service"] == service and time.time() - _ouverture["quand"] < 600
            if etat == "ferme" and relancer and not recent:
                ouverture = relancer("ouvre " + service)
                if ouverture:
                    _ouverture.update(service=service, quand=time.time())
                    return str(ouverture).rstrip() + " " + _tv(
                        "Quand il est ouvert, dis-moi : lecture.", "Quand il est ouvert, dites-moi : lecture.")
        dit = __import__("jarvis_musique").appuyer(_touche, False)
        return f"J'ai relancé la lecture sur {_NOMS[service]}." if service and dit == "J'ai relancé la lecture." else dit
    return None


# ---------- vidéo en plein écran ----------

_PLEIN_ECRAN = re.compile(
    _DEB + r"(?:mets?|met|mettre|passe[rsz]?|affiche[rsz]?|agrandis)(?:[- ]moi)?\s+(?:la |cette |ma |le |ce )?"
    r"(?:video|film|serie|youtube|netflix|episode)\s+(?:en |sur )(?:plein ecran|grand ecran|grand|entier|tout l'ecran)" + _POLI)
_LECTEURS = re.compile(r"youtube|netflix|twitch|vlc|prime video|disney|dailymotion|molotov|canal|france\.?tv|arte", re.I)


def _titre_devant():
    try:
        u = ctypes.windll.user32
        h = u.GetForegroundWindow()
        n = int(u.GetWindowTextLengthW(h) or 0)
        tampon = ctypes.create_unicode_buffer(n + 1)
        u.GetWindowTextW(h, tampon, n + 1)
        return str(tampon.value or "")
    except Exception:
        return ""


def plein_ecran(s):
    """« mets la vidéo / YouTube / Netflix en plein écran ». 2.17 : la touche F n'est plus envoyée d'ici vers la fenêtre de
    devant sans contrôle ; tout passe par jarvis_fenetres.plein_ecran_video (cible sûre, déjà en plein écran, résultat
    constaté). Sans cible sûre : aucune touche, et c'est dit."""
    if not _PLEIN_ECRAN.match(s):
        return None
    service = re.search(r"\b(youtube|netflix)\b", s)
    try:
        import jarvis_fenetres
        return jarvis_fenetres.plein_ecran_video(service.group(1) if service else None)
    except Exception as erreur:
        print("Plein écran vidéo :", type(erreur).__name__, erreur)
        return _tv("Je n'arrive pas à voir les fenêtres ouvertes : je n'ai appuyé sur aucune touche. Sur la vidéo, "
                   "appuie sur la touche F.",
                   "Je n'arrive pas à voir les fenêtres ouvertes : je n'ai appuyé sur aucune touche. Sur la vidéo, "
                   "appuyez sur la touche F.")


# ---------- Discord ----------

_DISCORD = re.compile(r"\b(?:demute\w*|unmute\w*|mute\w*|rends?[- ]moi muet|muet|sourdine|coupe\w* (?:mon |le )?(?:micro|casque)|"
                      r"reactive\w* (?:mon |le )?(?:micro|casque)|appel\w*|rejoin\w* (?:le |un )?(?:vocal|salon))\b.{0,40}"
                      r"\b(?:sur|dans|de) discord\b")


def discord(s):
    if not _DISCORD.search(s) or len(s.split()) > 14:
        return None
    return _tv("Je ne pilote pas Discord : je ne peux ni appeler quelqu'un, ni couper ton micro dedans. Dans Discord, "
               "Contrôle Majuscule M coupe ou remet le micro, et Contrôle Majuscule D le casque. Je peux l'ouvrir : "
               "dis « ouvre Discord ».",
               "Je ne pilote pas Discord : je ne peux ni appeler quelqu'un, ni couper votre micro dedans. Dans Discord, "
               "Contrôle Majuscule M coupe ou remet le micro, et Contrôle Majuscule D le casque. Je peux l'ouvrir : "
               "dites « ouvre Discord ».")


# ---------- Home Assistant ----------

_HOME_ASSISTANT = re.compile(r"\b(?:install\w*|mets?|mettre|telecharge\w*|ajoute\w*)\b.{0,40}\bhome ?assistant\b")


# 2.19 : « configure Home Assistant », « connecte ma domotique », « ajoute une lampe connectée »… : le guide pas à pas
_MAISON_OBJET = (r"(?:home ?assistant|(?:la |ma |de la )?domotique|(?:la |ma )?maison connect\w+|"
                 r"(?:mes |les |des |un |une |mon |ma )?(?:appareils?|objets?|lampes?|lumi[eè]res?|ampoules?|prises?|volets?) "
                 r"(?:connecte\w*|domotiques?|intelligent\w*|tuya)|tuya)")
_CONFIGURER_MAISON = re.compile(r"\b(?:configur\w*|connect\w*|associ\w*|reli\w*|branch\w*|parametr\w*|regl\w*|"
                                r"deconnect\w*|debranch\w*|dissoci\w*)\b.{0,30}\b" + _MAISON_OBJET + r"\b"
                                r"|\b(?:ajout\w*|install\w*)\b.{0,20}\b(?!home ?assistant)" + _MAISON_OBJET + r"\b")


# « ajoute ampoule connectée à la liste de courses », « rappelle-moi d'installer une prise connectée » : une liste, une note
# ou un rappel, pas la configuration de la maison (comparaison 2.18 → 2.19 du 22/12/2026)
_PAS_CONFIGURER_MAISON = re.compile(r"\b(?:listes?|courses|notes?|noter|rappel\w*|souvien\w*|panier|achat\w*|achet\w*|"
                                    r"commande[rsz]?|memo|m[eé]mo|pense[- ]b[eê]te|agenda|calendrier)\b")


def configurer_maison(s, ouvrir=None):
    """Ouvre le guide Home Assistant (réglages, page Comptes). ouvrir : remplacé dans les essais (aucune fenêtre)."""
    if _PAS_CONFIGURER_MAISON.search(s):
        return None
    if not _CONFIGURER_MAISON.search(s) or re.search(r"\b(?:ne|n|pas|jamais)\b", s.replace("pas à pas", "").replace("pas a pas", "").replace("'", " ")):
        return None
    try:
        import jarvis_enfant
        import jarvis_extras
        if jarvis_enfant.actif() or jarvis_extras.invite():
            return "Relier les appareils de la maison, c'est pour les adultes de la maison : demande à un parent."
    except Exception:
        return None
    if ouvrir is None:
        def ouvrir():
            import sys
            import jarvis_demandes
            if not jarvis_demandes._ouvrir_reglages("Comptes"):
                return False
            fenetre = getattr(sys.modules.get("jarvis_reglages_ui"), "_fenetre", None)
            if isinstance(fenetre, dict):
                fenetre["guide_maison"] = True
            return True
    if not ouvrir():
        return None
    if re.search(r"\b(?:deconnect\w*|debranch\w*|dissoci\w*)\b", s):
        return _tv("J'ouvre la fenêtre Home Assistant : clique sur « Déconnecter » pour retirer la connexion de ton profil.",
                   "J'ouvre la fenêtre Home Assistant : cliquez sur « Déconnecter » pour retirer la connexion de votre profil.")
    return _tv("J'ouvre le guide Home Assistant et je te guide pas à pas. Étape 1 : écris l'adresse de ton Home Assistant. "
               "Étape 2 : clique sur « Créer un jeton » et copie-le, je le repère tout seul. Étape 3 : teste la connexion, "
               "puis choisis tes appareils. Ensuite, tout se pilote à la voix.",
               "J'ouvre le guide Home Assistant et je vous guide pas à pas. Étape 1 : écrivez l'adresse de votre Home "
               "Assistant. Étape 2 : cliquez sur « Créer un jeton » et copiez-le, je le repère tout seul. Étape 3 : testez "
               "la connexion, puis choisissez vos appareils. Ensuite, tout se pilote à la voix.")


_GUIDE_IMAGES = re.compile(
    r"(?:(?:ouvre|montre|affiche|lance)(?:[- ]moi)? )?(?:le |un )?guide (?:en images )?(?:de |du |des |de la |de l'|pour |pour la |pour les |pour ma )"
    r"(?P<quoi>(?:ma |mes |une )?(?:teles?|televisions?|tv|televiseurs?)(?: (?P<m1>samsung|lg))?|domotique|maison connectee|home ?assistant)"
    r"|comment (?:je peux |je |on peut |peut-on |faire pour )?(?:relier|associer|connecter|associe|relie|connecte) (?:la |ma |une )"
    r"(?:tele|television|tv|televiseur)(?: (?P<m2>samsung|lg))?(?: (?:a|avec) jarvis)?"
    r"|(?:associe|relie|ajoute|connecte)(?:r|z)? (?:la |ma |une )(?:(?:tele|television|tv|televiseur) (?P<m3>samsung|lg)|(?P<m4>samsung|lg) tv)(?: (?:a|avec) jarvis)?")


def guide_images(s, ouvrir=None):
    """2.24 : « guide des télés », « comment relier ma télé Samsung », « guide de la domotique » : le guide en images, étape par étape."""
    import jarvis_maison
    m = _GUIDE_IMAGES.fullmatch(re.sub(r"^(?:dis[ ,]+)?jarvis[ ,]+|[ ,]+(?:stp|svp|s'il te plait|s'il vous plait)$", "", jarvis_maison.normaliser(s)))
    if not m:
        return None
    try:
        import jarvis_enfant
        import jarvis_extras
        if jarvis_enfant.actif() or jarvis_extras.invite():
            return "Relier les appareils de la maison, c'est pour les adultes de la maison : demande à un parent."
    except Exception:
        return None
    maison = bool(m["quoi"]) and not re.search(r"tele|tv", m["quoi"])
    choix = ("maison", None) if maison else ("tele", m["m1"] or m["m2"] or m["m3"] or m["m4"])
    if ouvrir is None:
        def ouvrir(choix):
            import sys
            import jarvis_demandes
            if not jarvis_demandes._ouvrir_reglages("Comptes"):
                return False
            fenetre = getattr(sys.modules.get("jarvis_reglages_ui"), "_fenetre", None)
            if not isinstance(fenetre, dict):
                return False
            fenetre["guide_images"] = choix
            return True
    if not ouvrir(choix):
        return None
    if maison:
        return "J'ouvre le guide de la maison connectée, en images."
    return "J'ouvre le guide des télés, en images." if choix[1] else _tv("J'ouvre le guide des télés, en images. Choisis d'abord ta marque.",
                                                                         "J'ouvre le guide des télés, en images. Choisissez d'abord votre marque.")


def home_assistant(s):
    if not _HOME_ASSISTANT.search(s):
        return None
    return _tv("Home Assistant ne s'installe pas comme un logiciel Windows ordinaire : il tourne sur un petit boîtier ou "
               "dans une machine virtuelle. Dis « ouvre le site de Home Assistant » pour voir comment faire.",
               "Home Assistant ne s'installe pas comme un logiciel Windows ordinaire : il tourne sur un petit boîtier ou "
               "dans une machine virtuelle. Dites « ouvre le site de Home Assistant » pour voir comment faire.")


# ---------- phrases reformulées, sans IA ----------

_NOUVEAUTES = re.compile(
    r"\bquelles? (?:sont |est )?(?:tes |les |ces |la |ta )?(?:dernieres? |nouvelles? )?(?:ameliorations?|nouveautes?)\b"
    r"|\bqu'est[- ]ce que (?:ca|cela|la (?:nouvelle |derniere )?(?:mise a jour|version)|cette (?:mise a jour|version)|"
    r"ta (?:mise a jour|version)) (?:t'|nous |m')?apporte\b"
    r"|\b(?:mise a jour|version)\b.{0,50}\bqu'est[- ]ce que (?:ca|cela|elle) apporte\b"
    r"|\b(?:ameliorations?|nouveautes?) (?:dans|de) (?:la|ta|cette) (?:derniere |nouvelle )?(?:version|mise a jour)\b")
_PAS_JARVIS = re.compile(r"\b(?:windows|jeux?|iphone|android|fortnite|gta|chrome|telephone|console|ps5|xbox|minecraft)\b")
# « les nouveautés de la dernière mise à jour de Rocket League » : la mise à jour d'autre chose que Jarvis
_AUTRE_CHOSE = re.compile(r"\b(?:mise a jour|version|nouveautes?|ameliorations?) (?:de |du |des |d')"
                          r"(?!jarvis\b|toi\b|la (?:derniere |nouvelle )?(?:version|mise a jour)\b|ta |cette |ce )")
_GEMINI_MAL_DIT = re.compile(r"^\W*(?:jarvis\W+)?(?:blanc|blanche|blancs|branche[rsz]?|brancher|bronche|planche|franche|"
                             r"brachetsu|branchez|brancher brancher|branche branche|brnche|branch|brache|branhe)\s+(?:et |sur |a |au |le |la )?"
                             r"(?:gemini|geminis|jimini|j'ai mini|gemeni|jiminy)\W*$")
_REPETEE = re.compile(r"^(.{5,60}?)\W+\1$")
_NAVIGATEUR_PUIS = re.compile(r"^\W*(?:jarvis\W+)?(?:ouvre|lance)\s+(?:le |mon |un )?navigateur\s+(?:et|puis|et puis|ensuite)\s+"
                              r"(?:va\s+|vas\s+)?(?:me\s+|moi\s+)?(?:chercher|cherche|ouvrir|ouvre|sur)\s+(le site .+)$")
# « peux-tu m'ouvrir le site Shelly pour voir ma consommation » : le site, sans la raison
_SITE_POUR = re.compile(r"^\W*(?:jarvis\W+)?(?:donc\s+)?(?:(?:peux[- ]tu|tu peux|est[- ]ce que tu peux|pourrais[- ]tu)\s+)?"
                        r"(?:m'ouvrir|ouvrir|ouvre[- ]moi|ouvre)\s+(le site (?:officiel )?(?:de |du |d')?\S+(?: \S+)?)\s+"
                        r"pour\s+.+$")
_VERBE = (r"(?:ouvre|lance|ferme|mets|met|cherche|joue|coupe|monte|baisse|eteins|dis|va|quitte|affiche|demarre|arrete|fais|"
          r"lis|envoie|ecris|ajoute|rappelle|regle|active|desactive)")
_LANCEURS = r"(?:epic games(?: launcher)?|steam|ubisoft(?: connect)?|battle ?net|ea app|riot(?: client)?|gog(?: galaxy)?|xbox)"
_DEUX_LANCEMENTS = re.compile(
    r"^\W*(?:jarvis\W+)?(?:euh\s+)?(?:ouvre|lance|demarre)(?:[- ]moi)?\s+(?P<a>.{2,40}?)\s+"
    r"(?:(?P<lien>et apres|et ensuite|et puis|puis|ensuite|apres)|et)\s+(?!" + _VERBE + r"\b)(?P<b>[\w' .:-]{2,40})$")


def reecrire(s):
    """La phrase que Jarvis comprend déjà, ou None."""
    if not s or len(s.split()) > 22:
        return None
    if _GEMINI_MAL_DIT.match(s):
        return "branche gemini"
    if _NOUVEAUTES.search(s) and not _PAS_JARVIS.search(s) and not _AUTRE_CHOSE.search(s):
        return "quoi de neuf"
    m = _NAVIGATEUR_PUIS.match(s) or _SITE_POUR.match(s)
    if m:
        return "ouvre " + m.group(1)
    return None


def deux_lancements(s, relancer):
    """« ouvre Epic Games et après Fortnite » : les deux, l'un après l'autre."""
    m = _DEUX_LANCEMENTS.match(s)
    if not m or not relancer:
        return None
    a, b = m.group("a").strip(), m.group("b").strip()
    b = re.sub(r"^(?:le |la |les |l'|un |une |du |de la )", "", b).strip()
    if re.search(r"\b(?:musique|chanson|video|minuteur|rappel|alarme|lumieres?|tele|volume|son|site|page|onglet|"
                 r"dossier|fichier|reglages?|parametres?)\b", s):
        return None
    if not m.group("lien") and not re.fullmatch(_LANCEURS, a):
        return None                                # « ouvre Word et Excel » : laissé aux deux demandes habituelles
    if len(b.split()) > 4 or re.search(r"\b(?:je|tu|il|elle|on|que|qui|quoi|comment|pourquoi|pas)\b", b):
        return None
    def trouve(reponse):
        return bool(reponse) and "ne trouve pas" not in str(reponse)

    premiere = relancer("ouvre " + a)
    if premiere is None:
        return None
    seconde = relancer("ouvre " + b)
    if not trouve(premiere):                   # le premier manque (le lanceur) : le second suffit souvent (le jeu)
        return str(seconde) if trouve(seconde) else str(premiere)
    if not seconde:
        return str(premiere).rstrip() + f" Pour « {b} », redis-le-moi seul."
    return str(premiere).rstrip() + " " + str(seconde)


# « moi c'est Nova », « mon nom c'est Nova » : le prénom, comme « appelle-moi Nova » (partait à l'IA, ou était pris
# pour une ville). « moi c'est X » sert aussi à changer de profil : laissé aux profils dès qu'il en existe un.
_PRENOM_DIT = re.compile(r"^\W*(?:(?:salut|bonjour|coucou|bonsoir|hello|hey)\W+)?(?:jarvis\W+)?"
                         r"(?:(?P<sur>mon (?:nom|prenom|petit nom) (?:c'est|est)|je me nomme)|moi c'est)\s+"
                         r"(?P<nom>[a-z][a-z-]{1,19})$")
_PAS_UN_PRENOM = set("""pareil pas bon bien mieux tout rien ca cela fini ok okay oui non vrai faux quoi ici la le un une
pire cool chaud froid moi toi lui elle nous vous jarvis claude gemini pret prete bonne mort nul nulle top
different differente important normal simple complique sur certain sympa""".split())


def prenom_dit(s, brut):
    """Le prénom donné dans la phrase, écrit comme la personne l'a dit, ou None."""
    m = _PRENOM_DIT.match(s)
    if not m or m.group("nom") in _PAS_UN_PRENOM:
        return None
    mots = re.findall(r"[\w-]+", str(brut or ""))
    nom = mots[-1] if mots and _simple(mots[-1]) == m.group("nom") else m.group("nom").capitalize()
    if not m.group("sur"):                       # « moi c'est X » : seulement un vrai prénom, et sans autre profil
        if not nom[:1].isupper():
            return None
        try:
            import jarvis_profils
            if jarvis_profils._lire():
                return None
        except Exception:
            return None
    return nom


# 15/12/2026 (Drive, PC dcb4e4) : « ouvre https://chatgpt.com », écrit par l'IA après un oui, échouait (« je n'ai pas
# réussi à faire ») : une adresse de site s'ouvre dans le navigateur. Seulement http, https ou un nom de domaine.
_DOMAINES = r"(?:com|fr|org|net|io|ai|eu|be|ch|ca|lu|re|tv|app|dev|info|co|me|gg|gouv\.fr|co\.uk)"
_URL = re.compile(r"^\W*(?:jarvis\W+)?(?:ouvre|ouvrir|lance|va sur|vas sur|affiche|montre)(?:[- ]moi)?\s+"
                  r"(?:le site |la page |l'adresse |le lien |le site web )?"
                  r"(?P<url>https?://[^\s<>\"']+|(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)*\." + _DOMAINES + r"(?:/[^\s<>\"']*)?)"
                  r"\s*[.!?]*$", re.I)


def adresse(brut):
    m = _URL.match(str(brut or "").strip())
    if not m:
        return None
    url = m.group("url").rstrip(".,;:!?)")
    if not re.match(r"https?://", url, re.I):
        # 2.23 : « ouvre Paint.NET » ouvrait un site au lieu du logiciel
        import jarvis_commandes
        if url.lower() == "paint.net" or jarvis_commandes._cle_titre_jeu(url) in {jarvis_commandes._cle_titre_jeu(n) for n, _ in jarvis_commandes._menu_demarrer().values()}:
            return None
        url = "https://" + url
    domaine = re.sub(r"^https?://(?:www\.)?", "", url, flags=re.I).split("/")[0].lower()
    try:
        import jarvis_web
        jarvis_web.ouvrir_devant(url)
    except Exception as erreur:
        print("Adresse :", type(erreur).__name__, erreur)
        return None
    return f"J'ouvre {domaine}."


# « retiens Truckbook » : un seul mot ne fait pas un souvenir (l'IA répondait « c'est noté » sans rien enregistrer)
_RETIENS_UN_MOT = re.compile(r"^\W*(?:jarvis\W+)?(?:retiens|retient|memorise|garde en memoire|note)\s+(?P<mot>[\w'-]{2,30})$")
_PAS_UN_NOM = {"ca", "bien", "le", "la", "les", "tout", "moi", "cela", "ceci", "quoi", "ca", "ce", "lui", "elle", "ça"}


def retiens_un_mot(s):
    m = _RETIENS_UN_MOT.match(s)
    if not m or m.group("mot") in _PAS_UN_NOM:
        return None
    mot = m.group("mot")
    return _tv(f"Un seul mot ne me suffit pas pour un souvenir. Pour ouvrir un programme, dis « lance {mot} » ; pour un "
               f"site, ouvre-le une fois puis dis « retiens ce site comme {mot} » ; pour un souvenir, dis « retiens que… ».",
               f"Un seul mot ne me suffit pas pour un souvenir. Pour ouvrir un programme, dites « lance {mot} » ; pour un "
               f"site, ouvrez-le une fois puis dites « retiens ce site comme {mot} » ; pour un souvenir, dites « retiens que… ».")


# « appelle-toi mot heureux » : l'autre nom de Jarvis tient en un seul mot
_NOM_EN_PLUSIEURS = re.compile(r"^\W*(?:jarvis\W+)?appelle[- ]toi\s+(?P<nom>[\w'-]+(?:\s+[\w'-]+){1,3})$")


def nom_en_plusieurs(s):
    m = _NOM_EN_PLUSIEURS.match(s)
    if not m:
        return None
    return _tv("Mon autre nom doit tenir en un seul mot, facile à reconnaître : dis par exemple « appelle-toi Eva ». "
               "« Jarvis » marchera toujours.",
               "Mon autre nom doit tenir en un seul mot, facile à reconnaître : dites par exemple « appelle-toi Eva ». "
               "« Jarvis » marchera toujours.")


_ORDRE = (secours, discord, guide_images, configurer_maison, home_assistant, plein_ecran, retiens_un_mot, nom_en_plusieurs)


def commande(t, relancer=None, brut=None):
    """La réponse de Jarvis, ou None si la phrase n'est pas de celles-là. relancer(phrase) redonne une phrase à Jarvis."""
    s = _simple(normaliser(str(t or "").lower()))
    if not s:
        return None
    reponse = adresse(brut if brut is not None else t) or (adresse(t) if brut is not None else None)
    if reponse:
        return reponse
    for fonction in _ORDRE:
        reponse = fonction(s)
        if reponse:
            return reponse
    reponse = lecture(s, relancer)
    if reponse:
        return reponse
    nom = prenom_dit(s, brut if brut is not None else t)
    if nom and relancer:
        return relancer("appelle-moi " + nom)
    dit = re.sub(r"\s+", " ", str(t or "").lower()).strip(" .!?,;:")
    m = _REPETEE.match(dit)                       # « lance un dé lance un dé » : dite deux fois
    phrase = m.group(1) if m and len(m.group(1).split()) >= 2 and len(set(m.group(1).split())) >= 2 else reecrire(s)
    if phrase and relancer and phrase not in (s, dit):
        print("(Demande reformulée sans IA :", phrase, ")")
        return relancer(phrase)
    return deux_lancements(s, relancer)
