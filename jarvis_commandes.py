"""
JARVIS - commandes instantanées.

Ces demandes simples sont traitées directement sur le PC, sans passer par Claude :
la réponse est immédiate et ton quota Claude est économisé.
  - l'heure et la date ;
  - la météo (aujourd'hui, demain, après-demain), par le service gratuit Open-Meteo ;
  - le volume (monter, baisser, régler à un pourcentage, couper, remettre) ;
  - la musique ou la vidéo en cours (pause, lecture, suivant, précédent) ;
  - les minuteurs et rappels (« rappelle-moi dans 20 minutes de sortir le linge ») ;
  - ouvrir une application ou un dossier courant, verrouiller le PC ;
  - l'état du PC (processeur, mémoire, programme le plus gourmand, place sur le disque) ;
  - les notes (« note que le plombier passe jeudi », « lis mes notes ») ;
  - les rappels à heure fixe (« rappelle-moi à 18 h d'appeler le garage »,
    « réveille-moi demain à 7 h »), gardés même si le PC redémarre ;
  - fermer une application, faire une capture d'écran, chercher un fichier ;
  - éteindre, redémarrer ou mettre en veille le PC, toujours après confirmation ;
  - les routines « bonjour » (date, météo, rappels du jour, état du PC) et « bonne nuit » ;
  - la dictée (« dicte : je serai là dans dix minutes ») dans la fenêtre active ;
  - la musique et les vidéos sur YouTube (« mets Get Lucky de Daft Punk ») ;
  - la mémoire durable (« retiens que... », « qu'est-ce que tu as retenu ? », « oublie que... ») ;
  - les fenêtres (« mets Imou en plein écran », « réduis la fenêtre », « mets Chrome à gauche »,
    « ferme la fenêtre », « affiche le bureau »), voir jarvis_fenetres.py ;
  - les calculs, conversions, chronomètre, listes, raccourcis clavier, l'avance dans une vidéo,
    le volume d'une seule application et le mode sombre, voir jarvis_pratique.py ;
  - le navigateur (« clique sur … », défilement, retour, lire une page, chercher sur un site),
    voir jarvis_web.py ;
  - le mode nuit, la voix et sa vitesse, la luminosité et le Bluetooth, voir jarvis_reglages.py ;
  - les prix des carburants, les vacances scolaires et jours fériés, l'éphéméride et les jours
    de ramassage des poubelles, voir jarvis_infos.py.
Les applications que tu ouvres souvent sont retenues (applications.json) : Jarvis les reconnaît
ensuite même quand leur nom est mal entendu (« immo » pour Imou).
Tout ce qui n'est pas reconnu ici est envoyé à Claude, comme avant.
"""

import ctypes
import datetime
import difflib
import json
import os
import re
import subprocess
import threading
import time

import jarvis_config
import jarvis_corrections
import jarvis_fichier_partage      # 15/12/2026 : rappels.json partagé avec la tâche de secours de Windows
import jarvis_sante
import jarvis_ecran
import jarvis_enfant
import jarvis_tablette
import jarvis_mails
import jarvis_vigilance
import jarvis_extras
import jarvis_infos
import jarvis_freebox
import jarvis_agenda
import jarvis_imprimante
import jarvis_ps5
import jarvis_tele
import jarvis_appletv
import jarvis_local
import jarvis_personnalite
import jarvis_accueil
import jarvis_profils
import jarvis_locuteur
import jarvis_famille
import jarvis_foyer
import jarvis_reglages_ui
import jarvis_fenetres
import jarvis_memoire
import jarvis_maj
import jarvis_pratique
import jarvis_savoir
import jarvis_eventail
import jarvis_rappels_windows
import jarvis_comprendre
import jarvis_apprentissage      # Jarvis 2 : apprend tout seul des reformulations
import jarvis_aiguilleur         # Jarvis 2 : action + objet (« ferme l'Ordie » -> « éteins l'ordinateur »)
import jarvis_reglages
import jarvis_web
import urllib.parse
import urllib.request
from jarvis_commandes_base import (  # noqa: F401  Jarvis 2 : outils purs sortis de ce fichier (voir jarvis_commandes_base.py)
    JOURS, MOIS, PAS_VOLUME, DELAI_METEO, DOSSIER_PERSO, DELAI_EXTINCTION,
    DELAI_CONFIRMATION, SANS_FENETRE, PRENOM, MUSIQUE_PAR_DEFAUT, NAVIGATEUR, A_FERMER,
    _ETAT_PC, _LIRE_NOTES, APPLICATIONS, _VALEURS, _nombre_fin, _mots,
    _nombre, _heure, _date, _CIEL, _json, _sans_accents,
    _INDICE, _separer_indice, _commune_floue, _chercher_ville, _arrondi, _degres,
    _VILLE, _VILLE_INCONNUE, _CODE_POSTAL, _commune_code_postal, _PLUS_MOINS_FORT, _duree,
    _duree_parlee, _verrou_rappels, _pour_qui, _message_pour, _heure_parlee, _prochaine_fois,
    _repetition_dite, _dernier_minuteur, DUREE_CORRECTION, _CORRECTION, _MOTS_VIDES_MINUTEUR, _nom_minuteur,
    _heure_fixe, _JOUR_RE, _QUAND_JOURS, _jours_du_rappel, SITES_CONNUS, _de,
    _site_connu, _commande_site, _dossier_bureau, _apparier, _verrou_store, _navigateurs_a_fermer,
    _commande_fermer, _commande_capture, _executer_alimentation, _OUI_DEBUT, _OUI_DOUTE, _oui_franc,
    _INFO_CORBEILLE, _vider_corbeille, _commande_mode_avion, _commande_chercher_fichier, _CLAVIER, _SOURIS,
    _UNION, _ENTREE, PAUSE_FRAPPE, taper, _MOTS_MUSIQUE, _PAS_UN_TITRE,
    _commande_etat_pc, _POLI_FIN, _POLI_DEBUT, _INFINITIFS, _DEMANDE_POLIE, _SUR_LE_PC,
    _SUBJONCTIFS, _QUE_TU, _VOUS, _VOUS_RE, _VERBE_MOI, _sans_remplissage,
    _REACTEUR_ENTENDU, _ORANGE_ENTENDU, _reacteur_entendu, _PROPRES, _propre, _propre_calcul,
    _ACTIONS, _DEUX_DEMANDES, _TEXTE_LIBRE, deux_demandes, MOTS_COURTS, mot_court,
    _COMMANDES_LEGER, _fenetre_claire, _MICRO_COUPER, _MICRO_COMMENT, _EXPLICATION_MICRO, _MICRO_RALLUMER,
    _commande_rapports, _commande_agenda_relier, _commande_mails_relier, _commande_musique_en_cours, _commande_appareil_inconnu, _commande_nom_pc,
    _commande_premiers_pas, _MICRO_REGLER, ATTENTE_MESURE_MICRO, DUREE_MESURE_MICRO, _mesure_micro, reglage_selon_bruit,
    _commande_reglage_micro, commande_micro, _MICRO_CHOISIR, commande_choix_micro, _ENSEMBLE_HEURE, _ENSEMBLE_DATE,
    _ENSEMBLE_METEO, _CREATEUR, _MESSAGE_CREATEUR, _SUITE_MESSAGE, _ANNULE_DICTEE, DELAI_DICTEE,
    DERNIER_MODULE, _NOMS_ETAPES, _nom_etape, _PROFONDEUR, _ETAPES, _ETAPE_DELICATE)


# Ville utilisée quand tu demandes la météo sans préciser d'endroit.
# Elle se règle dans le fichier ville.txt (dans le dossier de Jarvis), qui reste sur ce PC (jamais envoyé sur GitHub) :
#   ligne 1 : Nom;latitude;longitude        (exemple : Paris;48.8566;2.3522)
#   ligne 2 : précision facultative          (exemple : en Île-de-France)
#   ligne 3 : noms de lieux à bien reconnaître, séparés par des virgules (facultatif)
FICHIER_VILLE = jarvis_config.chemin("ville.txt")


# 08/12/2026 (bilan des conversations) : des villes enregistrées « La Maison », « Ok »... Ce ne sont pas des villes.
_FAUSSE_VILLE = (r"(?:la |le |l'|à la |a la |chez )?(?:maison|moi|nous|ici|ok|okay|oui|non|rien|pas|bien|"
                 r"là|la|quoi|ça|ca|bon|d'accord|dacord|merci|bonjour|salut|jarvis|nulle part)")


def _charger_ville():
    ville, precision, lieux = ("Paris", 48.8566, 2.3522), "", ""
    try:
        with open(FICHIER_VILLE, encoding="utf-8-sig") as f:
            lignes = [ligne.strip() for ligne in f.read().splitlines()]
        nom, latitude, longitude = [morceau.strip() for morceau in lignes[0].split(";")]
        if re.fullmatch(_FAUSSE_VILLE, _sans_accents(nom).lower().strip()):
            raise ValueError("pas une ville")        # 14/12/2026 : « Ok » enregistré avant le 08/12 (PC fca49c)
        ville = (nom, float(latitude.replace(",", ".")), float(longitude.replace(",", ".")))
        precision = lignes[1] if len(lignes) > 1 else ""
        lieux = lignes[2] if len(lignes) > 2 else ""
    except (OSError, ValueError, IndexError):
        pass
    return ville, precision, lieux


VILLE_DEFAUT, VILLE_PRECISION, LIEUX_CONNUS = _charger_ville()

FICHIER_NOTES = jarvis_config.chemin("notes.txt")
FICHIER_RAPPELS = jarvis_config.chemin("rappels.json")


# ---------- Nombres dits en toutes lettres ----------


# ---------- Heure et date ----------


# ---------- Météo (Open-Meteo, gratuit, sans clé) ----------


def _lieu(nom):
    """Renvoie (nom, latitude, longitude), ou None si la ville n'est pas trouvée."""
    defaut = _sans_accents(VILLE_DEFAUT[0])
    if not nom or _sans_accents(nom) in (defaut, defaut[:-1]):   # la dernière lettre est parfois mal entendue
        return VILLE_DEFAUT
    if jarvis_fenetres.ressemblance(nom, VILLE_DEFAUT[0]) >= 0.85:      # « foie » entendu pour « Foix »
        return VILLE_DEFAUT
    # Un lieu que tu as noté dans ville.txt (3e ligne), même mal entendu
    connus = [x.strip() for x in re.split(r"[,;]", LIEUX_CONNUS) if x.strip()]
    notes = sorted(((jarvis_fenetres.ressemblance(nom, x), x) for x in connus), reverse=True)
    if notes and notes[0][0] >= 0.82 and (len(notes) == 1 or notes[0][0] - notes[1][0] >= 0.1):
        nom = notes[0][1]
    nom, indice = _separer_indice(nom)
    choix = _chercher_ville(nom, indice)
    return (choix["name"], choix["latitude"], choix["longitude"]) if choix else None


_conseil_ville_donne = False


def _commande_ville(brut):
    """« Jarvis, ma ville est Toulouse » : règle la ville de la météo (fichier ville.txt, gardé sur ce PC).
    Avec un code postal (« ma ville est Bourret, 82700 »), la bonne commune est prise même si plusieurs ont ce nom."""
    global VILLE_DEFAUT, VILLE_PRECISION
    m = re.match(_VILLE, brut.strip(), re.I)
    if not m:
        return None
    nom = m.group(1).strip(" .!?,;:«»\"'")
    code = _CODE_POSTAL.search(nom)
    if code:
        nom = (nom[:code.start()] + " " + nom[code.end():]).strip(" .!?,;:«»\"'()")
        nom = re.sub(r"\s*,?\s*(?:code postal|dans le|au)\s*$", "", nom, flags=re.I).strip(" ,")
        code = code.group(1) + code.group(2)
    nom, indice = _separer_indice(nom)           # « Saint-Martin, dans la Manche » : la ville et son département
    if (not nom and not code) or len(nom.split()) > 5 or len(indice.split()) > 6:
        return None
    # 08/12/2026 (bilan des conversations) : des villes enregistrées « La Maison », « Ok »... Ce ne sont pas des villes.
    if not code and re.fullmatch(_FAUSSE_VILLE, _sans_accents(nom).lower().strip()):
        return f"« {nom} » n'est pas une ville. Dis-moi le nom de ta ville, par exemple : ma ville est Toulouse."
    choix = None
    for essai in range(2):                       # 1.85 : un service en ligne qui hoquette est réessayé une fois
        try:
            choix = _commune_code_postal(nom, code) if code else None
            if not choix and nom:
                choix = _chercher_ville(nom, indice)
            break
        except Exception:
            if essai == 0:
                time.sleep(1)
                continue
        return "Je n'arrive pas à vérifier cette ville pour le moment. Réessaie quand la connexion sera revenue."
    if not choix and not nom:
        return f"Plusieurs communes ont le code postal {code}. Dis-moi aussi le nom de la ville, par exemple : ma ville est Toulouse, 31000."
    if not choix:
        return _VILLE_INCONNUE + f"Je ne trouve pas la ville {nom}. Redis-la-moi, par exemple : ma ville est Toulouse."
    # 08/12/2026 (bilan des conversations : « Papouasie » enregistré après une phrase mal entendue) : une ville trouvée
    # hors des pays francophones proches, sans code postal, est d'abord confirmée.
    if not code and (choix.get("country_code") or "").upper() not in ("FR", "BE", "CH", "LU", "MC", "CA", "RE", "GP", "MQ",
                                                                       "GF", "YT", "NC", "PF", "PM", "BL", "MF", "WF"):
        pays = ", ".join(x for x in (choix.get("admin1"), choix.get("country")) if x)
        demander_confirmation(lambda: _enregistrer_ville(choix))
        return f"J'ai trouvé {choix['name']}" + (f", {pays}" if pays else "") + ". C'est bien ta ville ? Dis oui."
    return _enregistrer_ville(choix)


def _enregistrer_ville(choix):
    global VILLE_DEFAUT, VILLE_PRECISION
    with open(FICHIER_VILLE, "w", encoding="utf-8") as f:
        f.write(f"{choix['name']};{choix['latitude']:.4f};{choix['longitude']:.4f}\n"
                + (f"\n{LIEUX_CONNUS}\n" if LIEUX_CONNUS else ""))     # les lieux notés en 3e ligne sont gardés
    VILLE_DEFAUT, VILLE_PRECISION = (choix["name"], choix["latitude"], choix["longitude"]), ""
    import sys
    principal = sys.modules.get("jarvis_claude")          # Claude apprend la nouvelle ville à sa prochaine conversation
    if principal is not None:
        principal.VILLE_METEO = choix["name"]
    region = ", ".join(x for x in (choix.get("admin1"), choix.get("country")) if x)
    return f"C'est noté : ta ville pour la météo est {choix['name']}" + (f", {region}." if region else ".")


def _ville_parmi(textes):
    """Essaie chaque retranscription : Whisper entend parfois « houlouse » là où Vosk a bien entendu « toulouse »."""
    echec = None
    for brut in textes:
        if not brut:
            continue
        try:
            reponse = _commande_ville(brut)
        except Exception:
            reponse = None
        if reponse and not reponse.startswith(_VILLE_INCONNUE):
            return reponse
        if reponse and echec is None:
            echec = reponse[len(_VILLE_INCONNUE):]
    return echec


def _commande_meteo(t, brut):
    if not re.search(r"\b(météo|meteo|quel temps|temps qu'il fait|temps fait)\b", t):
        return None
    # Demande composée (« ouvre Chrome et cherche la météo ») : pour Claude
    if re.search(r"\b(ouvre|lance|cherche|recherche|site|page)\b", t):
        return None
    # Demandes plus fines (semaine, week-end, ce soir, un jour précis...) : jarvis_local._meteo, puis Claude
    if re.search(r"\b(semaine|week|weekend|soir|nuit|matin|midi|heures?|" + "|".join(JOURS) + r")\b", t):
        return None
    jour = 2 if re.search(r"après[- ]demain", t) else 1 if "demain" in t else 0
    ville = None
    m = re.search(r"\b(?:à|au|aux|sur)\s+(?!demain|aujourd)([a-zA-ZÀ-ÿ' \-]+)", brut.strip(" .!?"))
    if m:
        ville = re.split(r"\s+(?:demain|après|aujourd'hui|s'il|stp|pour)\b", m.group(1))[0].strip()
    lieu = _lieu(ville)
    if lieu is None:
        return None
    nom, lat, lon = lieu
    # Ville jamais réglée : Jarvis donne celle de Paris et explique, une fois, comment la changer
    global _conseil_ville_donne
    conseil = ""
    if not ville and not _conseil_ville_donne and not os.path.exists(FICHIER_VILLE):
        _conseil_ville_donne = True
        conseil = " Pour avoir la météo de chez toi, dis : Jarvis, ma ville est, suivi de son nom."
    try:
        d = _json("https://api.open-meteo.com/v1/forecast?"
                  f"latitude={lat}&longitude={lon}"
                  "&current=temperature_2m,apparent_temperature,weather_code,wind_speed_10m"
                  "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"
                  "&timezone=auto&forecast_days=3")
    except Exception as erreur:
        print("Météo injoignable :", type(erreur).__name__, erreur)
        if jarvis_comprendre._sans_aide():   # personne d'autre pour répondre : Jarvis le dit clairement
            return ("Je n'arrive pas à joindre le service météo : Internet ne répond pas, ou le service est en panne. "
                    "Réessaie dans un moment.")
        raise                                # sinon, comme avant : la demande part à Claude ou à l'assistant
    q = d["daily"]
    mini, maxi = _arrondi(q["temperature_2m_min"][jour]), _arrondi(q["temperature_2m_max"][jour])
    pluie = q["precipitation_probability_max"][jour]
    pluie = f"Risque de pluie de {_arrondi(pluie)} pour cent." if pluie is not None else ""
    if jour == 0:
        c = d["current"]
        ciel = _CIEL.get(c["weather_code"], "temps variable")
        return (f"À {nom}, il fait {_degres(c['temperature_2m'])}, {ciel}, "
                f"avec un vent de {_arrondi(c['wind_speed_10m'])} kilomètres heure. "
                f"Aujourd'hui, les températures vont de {mini} à {_degres(maxi)}. {pluie}").strip() + conseil
    quand = "Demain" if jour == 1 else "Après-demain"
    ciel = _CIEL.get(q["weather_code"][jour], "temps variable")
    return f"{quand} à {nom} : {ciel}, de {mini} à {_degres(maxi)}. {pluie}".strip()


# ---------- Volume et lecture ----------

def _volume():
    """Le volume du haut-parleur choisi dans les Reglages (1.85), sinon celui de Windows."""
    try:
        import jarvis_audio_choix
        return jarvis_audio_choix.volume_choisi()
    except Exception:
        from pycaw.pycaw import AudioUtilities
        return AudioUtilities.GetSpeakers().EndpointVolume


def _garder_volume(actuel, muet):
    """De quoi remettre le volume et le son comme avant (« annule ta dernière action »)."""
    try:
        import jarvis_permissions

        def defaire():
            v = _volume()
            v.SetMasterVolumeLevelScalar(actuel / 100, None)
            v.SetMute(1 if muet else 0, None)
        jarvis_permissions.enregistrer_annulation(
            f"le volume est revenu à {actuel} pour cent" + (", son coupé" if muet else ""), defaire)
    except Exception as erreur:
        print("Retour en arrière (volume) :", erreur)


def _chiffres_volume(t):
    try:
        import jarvis_reprise
        return jarvis_reprise._chiffres(t)
    except Exception:
        return t


def _commande_volume(t):
    m = _PLUS_MOINS_FORT.match(t)              # « plus fort », « mets moins fort », « parle plus fort »
    if m:
        t = ("monte" if m.group(1) == "plus" else "baisse") + " le son"
    elif re.search(r"\b(?:le )?(?:son|volume) est trop fort\b", t):
        t = "baisse le son"
    elif re.search(r"\b(?:son|volume)\b.*\b(?:trop (?:faible|bas)|pas assez fort)\b", t):
        t = "monte le son"
    # 08/12/2026 (demandé par TonyNio) : « la voix est trop basse », « monte ta voix », « ta voix est trop forte »
    # partaient à l'IA : c'est le volume auquel Jarvis parle.
    elif re.search(r"\b(?:la |ta |votre )?voix\b.{0,15}\b(?:trop (?:basse|faible|douce)|pas assez forte|(?:trop )?faible)\b"
                   r"|\b(?:monte|augmente|hausse)[sz]? (?:ta|la|votre) voix\b|\bparle(?:s|z)? (?:un peu )?plus haut\b", t):
        t = "monte le son"
    elif re.search(r"\b(?:la |ta |votre )?voix\b.{0,15}\btrop (?:forte|haute)\b"
                   r"|\b(?:baisse|diminue)[sz]? (?:ta|la|votre) voix\b|\bparle(?:s|z)? (?:un peu )?moins haut\b", t):
        t = "baisse le son"
    if not re.search(r"\b(son|volume|sourdine|muet)\b", t):
        return None
    if len(t.split()) > 16:          # une longue phrase mal entendue ne doit pas toucher au volume
        return None
    v = _volume()
    actuel = round(v.GetMasterVolumeLevelScalar() * 100)
    muet = bool(v.GetMute())
    if re.search(r"\b(remets|remet|réactive|rétablis|rallume)\b", t):
        _garder_volume(actuel, muet)
        v.SetMute(0, None)
        return f"Le son est remis, à {actuel} pour cent."
    if re.search(r"\b(coupe|couper|sourdine|muet|mute)\b", t):
        _garder_volume(actuel, muet)
        v.SetMute(1, None)
        return "Le son est coupé."
    nombre = _nombre(t)
    if re.search(r"\b(?:à fond|au maximum|au max|au plus fort)\b", t):
        nombre = 100
    elif re.search(r"\b(?:au minimum|au plus bas|tout bas)\b", t):
        nombre = 10
    if nombre is not None and re.search(r"\b(à|a|sur|au|tout)\b", t):
        cible = max(0, min(100, nombre))
    elif (nombre is not None and 0 < nombre <= 100 and re.search(r"\bde\s+\d", _chiffres_volume(t))
          and re.search(r"\b(monte|monter|augmente|augmenter|baisse|baisser|diminue|diminuer)\b", t)):
        # 2.14 : « monte le son de cinq » : de cinq (avant : toujours du pas de 10)
        plus = bool(re.search(r"\b(monte|monter|augmente|augmenter)\b", t))
        cible = max(0, min(100, actuel + (nombre if plus else -nombre)))
    elif re.search(r"\b(monte|monter|augmente|augmenter|plus fort)\b", t):
        cible = min(100, actuel + PAS_VOLUME)
    elif re.search(r"\b(baisse|baisser|diminue|diminuer|moins fort)\b", t):
        cible = max(0, actuel - PAS_VOLUME)
    elif (re.search(r"\b(quel|combien)\b", t) and re.search(r"\bvolume\b|\b(?:le|ton|mon|du) son\b", t)
          and not re.search(r"\b(temps|météo|meteo|température|pluie|vent)\b", t)):
        return f"Le volume est à {actuel} pour cent."
    else:
        return None
    _garder_volume(actuel, muet)
    v.SetMute(0, None)
    v.SetMasterVolumeLevelScalar(cible / 100, None)
    return f"Volume à {cible} pour cent."


def _touche(code):
    ctypes.windll.user32.keybd_event(code, 0, 0, 0)
    ctypes.windll.user32.keybd_event(code, 0, 2, 0)


def _commande_lecture(t):
    media = r"(musique|chanson|morceau|piste|titre|vidéo|video|lecture)"
    if re.fullmatch(r"\W*(?:jarvis\W+)?suivant\W*", t):          # un mot seul, pendant une musique ou une vidéo
        _touche(0xB0)
        return "Suivant."
    if re.fullmatch(r"\W*(?:jarvis\W+)?précédent\W*", t):
        _touche(0xB1)
        return "Précédent."
    if re.search(rf"\b(suivante?|prochaine?)\b", t) and re.search(rf"\b{media}\b", t):
        _touche(0xB0)
        return "Suivant."
    if re.search(r"\bprécédente?\b", t) and re.search(rf"\b{media}\b", t):
        _touche(0xB1)
        return "Précédent."
    # 07/12/2026 : la réponse dit ce qui a été fait (« arrête ma musique » répondait « Je l'ai lancé ») ;
    # « coupe la musique » partait à l'IA, qui échouait.
    # Le verbe et la musique doivent être proches : « Stop Jarvis, c'est la vidéo qui parle » n'est pas
    # « mets la vidéo en pause » (le verbe et « vidéo » sont séparés par toute une phrase).
    proche = r"(?:\s+\S+){0,2}?\s+"
    arret = re.search(rf"\b(pause|arrête|arrete|stoppe|stop|coupe|coupes|éteins)\b{proche}{media}\b", t) \
        or re.search(rf"\b{media}\b{proche}(en pause|sur pause)\b", t) \
        or re.search(r"^\W*(?:jarvis\W+)?(mets (en |sur )?pause|pause)\W*$", t)
    reprise = re.search(rf"\b(reprends|relance|remets)\b{proche}{media}\b", t) \
        or re.search(r"^\W*(?:jarvis\W+)?(lecture|reprends|reprends la lecture)\W*$", t)
    if arret or reprise:
        _touche(0xB3)                          # la touche lecture/pause du clavier
        return "J'ai appuyé sur pause." if arret else "J'ai relancé la lecture."
    return None


# ---------- Minuteurs et rappels ----------


# ----- Rappels : gardés dans un fichier, donc conservés si le PC ou Jarvis redémarre -----


class RappelNonEnregistre(Exception):
    pass


def _lire_rappels(strict=False):
    """Les rappels. strict (pour lire puis réécrire, sous _verrou_rappels) : une erreur de lecture remonte au lieu
    d'être prise pour « aucun rappel » (15/12/2026 : c'est ce qui pouvait effacer tous les rappels)."""
    try:
        return jarvis_fichier_partage.lire_liste(FICHIER_RAPPELS)
    except OSError as erreur:
        if strict:
            raise
        print("Rappels : lecture impossible pour l'instant :", type(erreur).__name__)
        return []


def _ecrire_rappels(rappels):
    jarvis_fichier_partage.ecrire_liste(FICHIER_RAPPELS, rappels)
    try:                                   # les rappels sont aussi confiés à Windows (si Jarvis est fermé)
        jarvis_rappels_windows.a_change()
    except Exception:
        pass


def _ajouter_rappel(quand, message, nom=None, repete=None):
    for essai in range(2):
        try:
            return _ajouter_rappel_une_fois(quand, message, nom, repete)
        except OSError as erreur:          # fichier occupé ou illisible : on réessaie une fois, puis on le dit
            if essai:
                raise RappelNonEnregistre(str(erreur)) from erreur
            time.sleep(1)


def _ajouter_rappel_une_fois(quand, message, nom, repete):
    with _verrou_rappels:
        rappels = _lire_rappels(strict=True)
        rappel = {"quand": quand, "message": message, "debut": time.time()}
        if _pour_qui():
            rappel["pour"] = _pour_qui()
        if nom:
            rappel["nom"] = nom
        if repete:                                   # jours de la semaine (0 = lundi) où le rappel revient
            rappel["repete"] = sorted(set(repete))
        rappels.append(rappel)
        _ecrire_rappels(rappels)


def prochain_rappel():
    """Le prochain minuteur ou rappel : (moment prévu, moment de création, message), ou None."""
    rappels = [r for r in _lire_rappels() if r.get("quand", 0) > time.time()]
    if not rappels:
        return None
    r = min(rappels, key=lambda x: x["quand"])
    return r["quand"], r.get("debut", r["quand"] - 3600), r.get("message", "")


def demarrer_rappels(annoncer):
    """Surveille les rappels en arrière-plan et les fait dire par « annoncer »."""
    try:
        jarvis_rappels_windows.activer()
    except Exception as erreur:
        print("Rappels (Windows) :", erreur)

    def boucle():
        while True:
            maintenant = time.time()
            jarvis_rappels_windows.battement()     # Jarvis tourne : Windows n'a pas à afficher les rappels
            try:
                with _verrou_rappels:
                    rappels = _lire_rappels(strict=True)
                    dus = [r for r in rappels if r["quand"] <= maintenant]
                    if dus:
                        garde = [r for r in rappels if r["quand"] > maintenant]
                        for r in dus:                # un rappel répété est reprogrammé, pas supprimé
                            if r.get("repete"):
                                q = time.localtime(r["quand"])
                                garde.append(dict(r, quand=_prochaine_fois(r["repete"], q.tm_hour, q.tm_min, maintenant)))
                        _ecrire_rappels(garde)
                for r in dus:
                    jarvis_famille.noter_rappel_fait(r)
                    if maintenant - r["quand"] > 120:      # le PC était éteint à ce moment-là
                        t = time.localtime(r["quand"])
                        annoncer(f"Tu avais un rappel prévu à {_heure_parlee(t.tm_hour, t.tm_min)}, "
                                 f"pendant que j'étais éteint. {_message_pour(r)}")
                    else:
                        annoncer(_message_pour(r))
            except Exception as erreur:
                print("Rappels :", erreur)
            time.sleep(2)
    threading.Thread(target=boucle, daemon=True).start()


def _commande_minuteur(t, annoncer):
    if not re.search(r"\b(minuteur|compte à rebours|rappelle|rappel|préviens|réveille)\b", t):
        return None
    # « un rappel à 13 h 56 » donne une heure, pas une durée : ce n'est pas un minuteur
    if re.search(r"\b(à|a)\s+(\d|\S+\s+heures?\b)", t) and not re.search(r"\bdans\b|\bminuteur\b|compte à rebours", t):
        return None
    if re.search(r"\bavant\b", t) and not re.search(r"\bdans\b|\bminuteur\b|compte à rebours", t):
        return None                              # « avant deux heures » n'est pas « dans deux heures »
    duree = _duree(t)
    if duree is None or duree > 24 * 3600:
        return None
    nom = _nom_minuteur(t)
    m = re.search(r"\b(?:minutes?|secondes?|heures?)\s+(?:de |d'|que |qu')(.+)$", t)
    if nom:
        message = f"Le minuteur {nom} est terminé."
    elif m:
        message = "Rappel : " + m.group(1).strip() + "."
    else:
        message = f"Le minuteur de {_duree_parlee(duree)} est terminé."
    quand = time.time() + duree
    try:
        _ajouter_rappel(quand, message, nom)
    except RappelNonEnregistre:
        return "Je n'ai pas pu enregistrer ce minuteur : le fichier des rappels est occupé. Redis-le-moi dans un instant."
    _dernier_minuteur.update(quand=quand, message=message, nom=nom, duree=duree, pose=time.time())
    if nom:
        return f"C'est parti, minuteur {nom} pour {_duree_parlee(duree)}."
    return f"C'est noté, je te préviens dans {_duree_parlee(duree)}."


def _commande_correction_minuteur(t):
    """« non, je voulais dire 10 minutes », juste après « mets un minuteur de 5 minutes » : le minuteur est remplacé
    (l'ancien est retiré, jamais deux minuteurs). Seulement dans les deux minutes, et s'il y a une nouvelle durée."""
    if time.time() - _dernier_minuteur.get("pose", 0) > DUREE_CORRECTION or not _CORRECTION.match(t):
        return None
    if re.search(r"\b(?:rappel|alarme|r[ée]veil|r[ée]veille)\b|\b[àa]\s+\d", t):
        return None
    duree = _duree(t)
    if duree is None or duree > 24 * 3600 or duree == _dernier_minuteur.get("duree"):
        return None
    with _verrou_rappels:
        rappels = _lire_rappels(strict=True)
        garde = [r for r in rappels if not (abs(r.get("quand", 0) - _dernier_minuteur["quand"]) < 0.01
                                           and r.get("message") == _dernier_minuteur["message"])]
        if len(garde) == len(rappels):
            return None                           # il a déjà sonné ou a été annulé : rien à corriger
        _ecrire_rappels(garde)
    ancienne, nom = _dernier_minuteur["duree"], _dernier_minuteur.get("nom")
    message = _dernier_minuteur["message"]
    if message.startswith("Le minuteur de "):
        message = f"Le minuteur de {_duree_parlee(duree)} est terminé."
    quand = time.time() + duree
    try:
        _ajouter_rappel(quand, message, nom)
    except RappelNonEnregistre:
        return "Je n'ai pas pu enregistrer ce minuteur : le fichier des rappels est occupé. Redis-le-moi dans un instant."
    _dernier_minuteur.update(quand=quand, message=message, duree=duree, pose=time.time())
    return f"D'accord, je corrige : je te préviens dans {_duree_parlee(duree)}, au lieu de {_duree_parlee(ancienne)}."


def _commande_minuteurs_nommes(t):
    """« combien de temps pour les pâtes ? », « annule le minuteur du four », « où en sont les minuteurs ? »"""
    if not re.search(r"\bminuteurs?\b|\bcombien de temps (?:il reste |reste-t-il )?pour\b", t):
        return None
    if _duree(t) and not re.search(r"\b(annule|arrête|arrete|supprime|stoppe|enlève|combien|reste)\b", t):
        return None                             # « minuteur pâtes 10 minutes » : c'en est un nouveau
    with _verrou_rappels:
        rappels = [r for r in _lire_rappels() if r.get("nom") and r["quand"] > time.time()]
        sans_nom = [r for r in _lire_rappels() if not r.get("nom") and r["quand"] > time.time()
                    and str(r.get("message", "")).startswith("Le minuteur")]
    if not rappels:
        # « où en sont les minuteurs ? » sans minuteur nommé : on répond quand même, sans passer par Claude
        if re.search(r"\b(o[uù] en sont|combien|quels|il reste|reste-t-il)\b", t) and \
                not re.search(r"\b(annule|arrête|arrete|supprime|stoppe|enlève)\b", t):
            if not sans_nom:
                return "Aucun minuteur ne tourne en ce moment."
            return "Minuteurs en cours : " + " ; ".join(
                f"encore {_duree_parlee(max(1, int(r['quand'] - time.time())))}" for r in sorted(sans_nom, key=lambda x: x["quand"])) + "."
        return None
    def trouve():
        for r in rappels:
            if re.search(r"\b" + re.escape(r["nom"]) + r"\b", t):
                return r
        # nom un peu mal entendu (« pâte » pour « pâtes ») : le plus ressemblant, s'il ressemble vraiment
        import difflib
        meilleur, note = None, 0.0
        ordinaires = {"pour", "les", "des", "du", "de", "le", "la", "temps", "combien", "reste", "il", "minuteur",
                      "minuteurs", "annule", "arrête", "supprime", "stoppe", "enlève", "où", "en", "est", "sont"}
        for r in rappels:
            for mot in re.findall(r"[^\W\d_]+", t):
                if mot in ordinaires or len(mot) < 3:
                    continue                      # « pour » ressemble à « four » : jamais comparé
                x = difflib.SequenceMatcher(None, mot, r["nom"]).ratio()
                if x > note:
                    meilleur, note = r, x
        return meilleur if note >= 0.8 else None
    r = trouve()
    # « le minuteur du four » : un nom est donné (ce n'est pas une durée)
    nomme = re.search(r"\bminuteur (?:du |de la |des |de l'|de |d'|pour le |pour la |pour les )?(?P<nom>[^\W\d_]{3,})", t)
    nom_dit = nomme.group("nom") if nomme and not re.match(r"(?:en|qui|que|est|sont|cours|de|des|du|pour)$|minute|seconde|heure",
                                                             nomme.group("nom")) else None
    if re.search(r"\b(annule|arrête|arrete|supprime|stoppe|enlève)\b", t):
        if r is None:
            if nom_dit:                         # un nom inconnu : on ne supprime surtout pas tout
                en_cours = ", ".join(x["nom"] for x in sorted(rappels, key=lambda x: x["quand"]))
                return f"Je n'ai pas de minuteur {nom_dit}. Les minuteurs en cours sont : {en_cours}."
            if len(rappels) == 1 and re.search(r"\ble minuteur\b", t):
                r = rappels[0]                  # « annule le minuteur » : le seul qui tourne
            else:
                return None                     # « annule les minuteurs » : tous les minuteurs, plus loin
        with _verrou_rappels:
            _ecrire_rappels([x for x in _lire_rappels(strict=True) if not (x.get("nom") == r["nom"] and x["quand"] == r["quand"])])
        return f"J'annule le minuteur {r['nom']}."
    if r is not None:
        reste = int(r["quand"] - time.time())
        return f"Il reste {_duree_parlee(max(1, reste))} pour le minuteur {r['nom']}."
    if re.search(r"\b(o[uù] en sont|combien|quels|il reste|les minuteurs)\b", t):
        phrases = [f"{r['nom']}, encore {_duree_parlee(max(1, int(r['quand'] - time.time())))}"
                   for r in sorted(rappels, key=lambda x: x["quand"])]
        return "Minuteurs en cours : " + " ; ".join(phrases) + "."
    return None


def _commande_rappel(t):
    if not re.search(r"\b(rappelle|rappels?|préviens|réveille|reveille|réveil|alarmes?|minuteurs?)\b", t):
        return None
    if re.search(r"\b(annule|supprime|efface|enlève)\b.*\b(rappels?|minuteurs?|alarmes?|réveil)\b", t):
        # « annule les minuteurs » ne touche qu'aux minuteurs, jamais aux rappels
        minuteurs = bool(re.search(r"\bminuteurs?\b", t)) and not re.search(r"\b(rappels?|alarmes?|réveil)\b", t)
        with _verrou_rappels:
            rappels = _lire_rappels(strict=True)
            garde = [r for r in rappels if not str(r.get("message", "")).startswith("Le minuteur")] if minuteurs else []
            nombre = len(rappels) - len(garde)
            _ecrire_rappels(garde)
        if minuteurs:
            return (f"J'ai annulé {nombre} minuteur{'s' if nombre > 1 else ''}." if nombre
                    else "Aucun minuteur ne tournait.")
        return (f"J'ai annulé {nombre} rappel{'s' if nombre > 1 else ''}." if nombre
                else "Tu n'avais aucun rappel.")
    if re.search(r"\b(quels?|quelles?|liste|lis|dis-moi|ai-je|j'ai)\b.*\b(rappels?|rappelle|minuteurs?|alarmes?)\b", t) \
            and not re.search(r"\brappelle[- ]moi\b", t):
        rappels = sorted(_lire_rappels(), key=lambda r: r["quand"])
        if not rappels:
            return "Tu n'as aucun rappel."
        phrases = []
        for r in rappels[:5]:
            q = time.localtime(r["quand"])
            jour = "" if q.tm_yday == time.localtime().tm_yday else "demain " \
                if q.tm_yday == time.localtime(time.time() + 86400).tm_yday else f"le {q.tm_mday} "
            if r.get("repete"):
                jour = _repetition_dite(r["repete"]) + " "
            phrases.append(f"{jour}à {_heure_parlee(q.tm_hour, q.tm_min)} : {r['message']}")
        return f"Tu as {len(rappels)} rappel{'s' if len(rappels) > 1 else ''}. " + " ".join(phrases)
    if not re.search(r"\b(rappelle|préviens|réveille|reveille|alarme|réveil|rappel)\b", t):
        return None
    if re.search(r"\bdans\b", t) and not re.search(r"\b(à|a)\s+\d|\bheures?\b.*\bdans\b", t):
        return None                              # « un rappel dans 20 minutes » : c'est un minuteur
    if not re.search(r"\b(à|a|demain|midi|minuit|ce soir)\b", t):
        return None
    heure = _heure_fixe(t)
    if heure is None:
        return None
    h, m = heure
    jours, repete = _jours_du_rappel(t)
    decalage = 2 if re.search(r"après[- ]demain", t) else 1 if "demain" in t else 0
    maintenant = datetime.datetime.now()
    cible = maintenant.replace(hour=h, minute=m, second=0, microsecond=0) + datetime.timedelta(days=decalage)
    if cible <= maintenant:
        cible += datetime.timedelta(days=1)
        decalage = 1
    if jours:                                    # un jour de la semaine est dit : le prochain de ces jours
        apres = maintenant + datetime.timedelta(days=7) if re.search(r"\bprochain\b", t) and not repete \
            and maintenant.weekday() in jours else maintenant
        cible = datetime.datetime.fromtimestamp(_prochaine_fois(jours, h, m, apres.timestamp()))
        decalage = (cible.date() - maintenant.date()).days
    t = _QUAND_JOURS.sub(" ", t) if jours else t     # « tous les lundis » ne fait pas partie du texte du rappel
    t = re.sub(r"\s+", " ", t).strip()
    texte = None
    trouve = re.search(r"(?:rappelle|préviens)[- ]moi (?:de |d')(.+?)\s+(?:à|a|demain|après[- ]demain|ce soir)\b", t)
    if trouve:
        texte = trouve.group(1)
    else:
        # Le texte du rappel est ce qui suit « de » ou « d' », après l'heure
        # « 14 heures » en entier (sinon « 14 h » était reconnu au milieu et le rappel devenait « eures… »)
        heure_dite = re.search(r"\d{1,2}\s?(?:heures?|h)\b|\bheures?\b|\bmidi\b|\bminuit\b", t)
        if heure_dite:
            # ce qui suit l'heure, une fois retirés les minutes et « du matin », « de », « pour »...
            suite = t[heure_dite.end():].replace("-", " ").split()
            while suite and (suite[0].isdigit() or suite[0] in _VALEURS or suite[0] in ("et", "demie", "demi", "quart")):
                suite.pop(0)
            suite = re.sub(r"^(du matin|du soir|de l'après[- ]midi|de la matinée|pile|précises?)\b\s*", "", " ".join(suite))
            suite = re.sub(r"^(de |d'|que |qu'|pour |il faut |je dois )", "", suite).strip()
            if len(suite) >= 3:
                texte = suite
    if texte:
        message = "Rappel : " + texte.strip() + "."
    elif re.search(r"\b(réveille|reveille|réveil)\b", t):
        message = f"Il est {_heure_parlee(h, m)}, c'est l'heure de te réveiller."
    else:
        message = f"Il est {_heure_parlee(h, m)}, c'est l'heure de ton rappel."
    try:
        _ajouter_rappel(cible.timestamp(), message, repete=jours if repete else None)
    except RappelNonEnregistre:
        return "Je n'ai pas pu enregistrer ce rappel : le fichier des rappels est occupé. Redis-le-moi dans un instant."
    if repete:
        return f"C'est noté, je te préviendrai {_repetition_dite(jours)} à {_heure_parlee(h, m)}."
    if jours and decalage > 2:
        jour = f"{JOURS[cible.weekday()]} {cible.day} "
    else:
        jour = ("demain " if decalage == 1 else "après-demain " if decalage == 2 else "")
    return f"C'est noté, je te préviendrai {jour}à {_heure_parlee(h, m)}."


# ---------- Applications ----------


def _commande_fermer_absent(t):
    """« quitte Spotify » alors que Spotify n'est pas ouvert : on le dit (au lieu de laisser la demande sans réponse)."""
    m = re.match(r"^\W*(?:jarvis\W+)?(?:ferme|fermer|fermes|quitte|quitter|quittes)\s+(?:l'application |l'appli |le logiciel |le programme )?"
                 r"(?:le |la |les |l'|mon |ma |mes )?([\w'.\- ]{2,30})\W*$", t)
    if not m or re.search(r"\b(fen[êe]tre|onglet|volets?|porte|portail|garage|lumi[èe]re|stores?|rideaux?|robinet|session|micro|"
                          r"yeux|bouche|ordinateur|pc|ordi|tout|toutes?|ça|ca|cela|page)\b", m.group(1)):
        return None
    demande = _sans_accents(m.group(1).strip())
    if len(demande) < 3:
        return None
    raccourcis = _menu_demarrer()
    choix = raccourcis.get(demande) or _apparier(demande, raccourcis)
    if choix is None:
        connues = applications_connues()
        nom_connu = next((n for n in connues if _sans_accents(n.lower()) == demande), None)
        choix = (nom_connu, None) if nom_connu else None
    if choix:
        return f"{choix[0]} n'est pas ouvert, il n'y a rien à fermer."
    return None


_OUVRE_UN_SITE = re.compile(r"^\W*(?:jarvis\W+)?(?:ouvre|ouvrir|ouvres|lance|lancer)(?:[- ](?:moi|nous))?\s+(?:un|une|le|la)\s+"
                            r"(?:site|page)(?:\s+(?:web|internet))?(?:\s+pour\s+(?:nous|moi))?"
                            r"(?:\W+s'il (?:te|vous) pla[iî]t)?\W*$", re.I)


def _commande_ouvrir(t):
    # 05/12/2026 (rapport du PC 4f6d84) : « ouvre un site pour nous » partait vers l'IA, qui demandait quel site
    if _OUVRE_UN_SITE.match(t):
        t = "ouvre le navigateur"
    m = re.search(r"\b(ouvre|ouvrir|ouvres|lance|lancer|lances|démarre|démarrer)\b(.*)", t)
    if not m:
        # « lance » mal entendu (« lors / lorses l'application Riot Games ») ou verbe avalé (« l'application Deezer ») :
        # seulement si toute la demande tient en « l'application + 1 à 3 mots », sans rien qui ressemble à une remarque
        m = re.match(r"^\W*(?:jarvis\W+)?(lors|lorse|lorses|lorce|lorces|los|l'os|lanse|lanses)?\s*"
                     r"((?:l'application|l'appli|le logiciel|le programme)\s+[\w'.-]+(?:\s+[\w'.-]+){0,2})\W*$", t)
        if not m or re.search(r"\b(est|sont|a|ont|ne|n'|qui|que|qu'|se|s'|c'est|marche\w*|fonctionne\w*|bug\w*|plante\w*|"
                              r"rame\w*|ferme\w*|quitte\w*|pas|plus|comment|pourquoi)\b", m.group(2)):
            return None
    # Une question (« comment ouvrir les réglages ? ») n'est pas un ordre : on explique au lieu d'ouvrir
    if re.match(r"^\W*(?:jarvis\W+)?(?:comment|pourquoi|quand|où)\b", t[:m.start()] + (m.group(1) or "")):
        return "Pour ouvrir une application, dis par exemple : Jarvis, ouvre Chrome. Ça marche avec toutes les applications installées sur ton PC."
    reste = m.group(2)
    # Une demande plus complexe (« ouvre Chrome et cherche... », « ferme ça et ouvre Chrome »)
    # reste pour Claude : sinon Jarvis n'en ferait que la moitié
    # 13/12/2026 (Drive, PC b2c9e0 : « ouvre le disque D », « ouvre le disque D sur l'explorateur de fichiers »)
    disque = re.match(r"^\s*(?:moi )?(?:le |mon )?(?:disque(?: dur)?|lecteur|volume)\s+([a-z])(?:\s*:)?"
                      r"(?:\s+(?:sur|dans|avec)\s+l'explorateur(?: de fichiers)?)?\W*$", reste)
    if disque:
        lettre = disque.group(1).upper()
        if os.path.isdir(lettre + ":\\"):
            os.startfile(lettre + ":\\")
            return f"J'ouvre le disque {lettre}."
        return f"Je ne trouve pas de disque {lettre} sur ce PC."
    # « ouvre ton dossier » (PC 508119) : le dossier où Jarvis est installé
    if re.match(r"^\s*(?:moi )?(?:ton|votre) (?:dossier|r[ée]pertoire)(?: d'installation)?\W*$", reste):
        os.startfile(os.path.dirname(os.path.abspath(__file__)))
        return "J'ouvre mon dossier."
    # 12/12/2026 (Drive) : sauf si tout le reste est le nom d'une application connue (« Liaison avec le téléphone »)
    nom_seul = re.sub(r"^\s*(?:le |la |les |l'|mon |ma |mes )", "", reste.strip(" .!?,"))
    entier = any(re.fullmatch(rf"(?:{motif})", nom_seul) for motif, _, _ in APPLICATIONS)
    if not entier and (re.search(r"\b(et|puis|pour|avec|sur|dans)\b", reste)
                       or re.search(r"\b(et|puis|ferme\w*|quitte\w*)\b", t[:m.start()])):
        return None
    for motif, cible, nom in APPLICATIONS:
        if re.search(rf"\b(?:{motif})\b", reste):
            # « Opera GX » n'est pas « Opera » : on le cherche parmi les programmes installés
            if cible == "opera" and re.search(r"\bg\.? ?x\b", reste):
                continue
            # La calculatrice de Windows peut avoir été désinstallée : on ne dit pas « j'ouvre » pour rien
            if cible == "calc" and not os.path.isdir(os.path.expandvars(
                    r"%LOCALAPPDATA%\Packages\Microsoft.WindowsCalculator_8wekyb3d8bbwe")):
                return ("La calculatrice n'est pas installée sur ce PC. "
                        "Tu peux la remettre gratuitement depuis le Microsoft Store.")
            # « ouvre internet » oui, mais pas une phrase plus longue qui contient « internet » ou « google »
            if cible == NAVIGATEUR and len(reste.split()) > 3:
                continue
            if cible == NAVIGATEUR or cible in jarvis_web.NAVIGATEURS:
                return _ouvrir_navigateur(cible, nom)
            if cible is None:                             # le Bureau : là où Windows le range (parfois dans OneDrive)
                cible = _dossier_bureau()
            os.startfile(cible)
            return f"J'ouvre {nom}."
    # Sinon, une application du menu Démarrer qui porte ce nom
    demande = _sans_accents(re.sub(r"\b(le|la|les|l'|mon|ma|mes|un|une|moi|logiciel|application|appli|programme|dossier|onglet|jeu)\b",
                                   " ", reste))
    if len(demande) >= 2:
        raccourcis = _menu_demarrer()
        choix = raccourcis.get(demande)
        exact = choix is not None
        if choix is None:
            # une application déjà ouverte par le passé, même si son nom est mal entendu
            choix = jarvis_fenetres.meilleur(demande, [((nom, infos["chemin"]), [nom])
                                                       for nom, infos in applications_connues().items()
                                                       if os.path.exists(infos["chemin"])])
        if choix is None and len(demande) >= 3:
            proches = difflib.get_close_matches(demande, list(raccourcis), 1, cutoff=0.82)
            choix = raccourcis[proches[0]] if proches else None
        if choix is None and len(demande) >= 3:
            choix = _apparier(demande, raccourcis)           # lettres séparées, début du nom, mal entendu à l'oreille
        if choix is None and len(demande) >= 3:
            nouveaux = _menu_demarrer(True)                  # un programme installé depuis la dernière lecture
            choix = nouveaux.get(demande) or _apparier(demande, nouveaux)
        if choix is None and len(demande) >= 3:
            choix = _application_windows(demande)            # les applications du Microsoft Store, entre autres
        if choix is None:
            programme = _programme_sans_raccourci(demande)   # 13/12/2026 : OBS installé sans raccourci
            if programme:
                nom, exe = programme
                try:
                    subprocess.Popen([exe], cwd=os.path.dirname(exe), close_fds=True,
                                     creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
                    return f"J'ouvre {nom}."
                except OSError as erreur:
                    print("Ouverture de", nom, ":", erreur)
        if choix is None:
            jeu = _jeu_epic(demande)                         # 14/12/2026 : un jeu installé par Epic Games, sans raccourci
            if jeu:
                try:
                    os.startfile(jeu[1])
                    return f"J'ouvre {jeu[0]} avec Epic Games."
                except OSError as erreur:
                    print("Epic Games :", erreur)
        if choix and not exact:
            # 14/12/2026 : « les impôts » ouvrait une application au nom voisin (Imou) au lieu du site connu
            site_ = _site_connu(demande)
            voisin = " ".join(re.sub(r"[^a-z0-9]+", " ", _sans_accents(str(choix[0])).lower()).split())
            if site_ and demande not in voisin and voisin not in demande:
                choix = None
        if choix:
            nom, chemin = choix
            os.startfile(chemin)
            _apprendre(nom, chemin)
            return f"J'ouvre {nom}."
        connu = _site_connu(demande)                         # pas d'application de ce nom : un site connu ?
        if connu:
            jarvis_web.ouvrir_devant(connu[1])
            if connu[0] in ("Spotify", "Deezer"):
                return f"{connu[0]} n'est pas installé sur ce PC : j'ouvre son site."
            return f"J'ouvre le site {_de(connu[0])}."
        # ni application, ni site connu : réponse locale (sans appeler Claude) pour « l'application X » ou quand personne d'autre ne peut répondre
        if 1 <= len(demande.split()) <= 3 and (re.search(r"\b(application|appli|logiciel|programme|jeu)\b", reste)
                                              or jarvis_comprendre._sans_aide()):
            # 06/12/2026 (« ouvre mon ENT ») : si ce n'est pas une application, c'est peut-être un site propre à chacun,
            # qui s'apprend une fois (jarvis_sites_perso)
            nom_ = demande.strip()
            try:
                site = (not re.search(r"\b(application|appli|logiciel|programme|jeu)\b", reste)
                        and __import__("jarvis_sites_perso").peut_etre_un_site(nom_))
            except Exception:
                site = False
            return jarvis_comprendre._tu(
                f"Je ne trouve pas « {nom_} » sur ce PC. Vérifie le nom, ou installe-le d'abord."
                + (f" Si c'est un site internet, ouvre-le une fois, puis dis : retiens ce site comme {nom_}." if site else ""),
                f"Je ne trouve pas « {nom_} » sur ce PC. Vérifiez le nom, ou installez-le d'abord."
                + (f" Si c'est un site internet, ouvrez-le une fois, puis dites : retiens ce site comme {nom_}." if site else ""))
    return None


# Programmes connus qu'on sait lancer même sans raccourci dans le menu Démarrer : nom dit -> (nom affiché, chemins).
# OBS doit démarrer DANS son dossier (sinon il ne trouve pas ses fichiers) : le lancement s'y place.
_SANS_RACCOURCI = (
    (r"obs(?: ?studio)?(?: ?(?:64|32))?", "OBS Studio",
     (r"%ProgramFiles%\obs-studio\bin\64bit\obs64.exe", r"%ProgramFiles(x86)%\obs-studio\bin\64bit\obs64.exe",
      r"%ProgramFiles(x86)%\Steam\steamapps\common\OBS Studio\bin\64bit\obs64.exe",
      r"%ProgramFiles%\obs-studio\bin\32bit\obs32.exe")),
)


def _programme_sans_raccourci(demande):
    """(nom, chemin du programme) pour un programme connu installé sans raccourci, ou None."""
    d = " ".join(str(demande or "").split())
    for motif, nom, chemins in _SANS_RACCOURCI:
        if re.fullmatch(motif, d):
            for chemin in chemins:
                chemin = os.path.expandvars(chemin)
                if os.path.isfile(chemin):
                    return nom, chemin
    return None


def _jeu_epic(demande):
    """14/12/2026 (Drive, PC b66ec1 : « lance Fortnite » introuvable, six fois) : un jeu installé par Epic Games n'a pas
    toujours de raccourci dans le menu Démarrer. Epic note chaque jeu installé dans une petite fiche ; on le lance par
    l'adresse que ses propres raccourcis utilisent. Renvoie (nom, adresse) ou None."""
    dossier = os.path.join(os.environ.get("ProgramData") or r"C:\ProgramData", "Epic", "EpicGamesLauncher", "Data",
                           "Manifests")
    try:
        fiches = [f for f in os.listdir(dossier) if f.lower().endswith(".item")]
    except OSError:
        return None
    jeux = {}
    for f in fiches[:400]:
        try:
            with open(os.path.join(dossier, f), encoding="utf-8") as fiche:
                d = json.load(fiche)
        except (OSError, ValueError):
            continue
        if not isinstance(d, dict):
            continue
        nom, appli = str(d.get("DisplayName") or "").strip(), str(d.get("AppName") or "").strip()
        espace, article = str(d.get("CatalogNamespace") or "").strip(), str(d.get("CatalogItemId") or "").strip()
        if not (nom and appli and espace and article) or str(d.get("MainGameAppName") or appli) != appli:
            continue                               # un contenu additionnel : seul le jeu se lance
        if not all(re.fullmatch(r"[\w.-]+", x) for x in (appli, espace, article)):
            continue
        cle = " ".join(re.sub(r"[^a-z0-9]+", " ", _sans_accents(nom).lower()).split())
        if cle:
            jeux.setdefault(cle, (nom, f"com.epicgames.launcher://apps/{espace}%3A{article}%3A{appli}"
                                       "?action=launch&silent=true"))
    if not jeux:
        return None
    demande = " ".join(re.sub(r"[^a-z0-9]+", " ", _sans_accents(str(demande or "")).lower()).split())
    return jeux.get(demande) or (_apparier(demande, jeux) if len(demande) >= 3 else None)


_raccourcis = None
FICHIER_APPLICATIONS = jarvis_config.chemin("applications.json")   # applications déjà ouvertes (reste sur ce PC)
_connues = None


_store = None


def _applications_store():
    """Les applications que Windows liste dans son menu Démarrer, celles du Microsoft Store comprises :
    nom simplifié -> (nom affiché, « shell:AppsFolder\\identifiant »). Lue une seule fois (1 à 7 s selon le PC), sans droits
    spéciaux ; Jarvis la prépare en arrière-plan peu après son démarrage (precharger_applications)."""
    global _store
    with _verrou_store:
        if _store is None:
            liste = {}
            try:
                sortie = subprocess.run(
                    ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                     "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | ConvertTo-Json -Compress"],
                    capture_output=True, timeout=15, creationflags=0x08000000)
                donnees = json.loads(sortie.stdout.decode("utf-8", "replace").strip() or "[]")
                if isinstance(donnees, dict):
                    donnees = [donnees]
                for appli in donnees:
                    nom = str(appli.get("Name") or "").strip()
                    identifiant = str(appli.get("AppID") or "").strip()
                    if nom and identifiant and not re.search(
                            r"uninst|d[ée]sinstall|manual|manuel|docs|notes|aide|nouveaut|registry|jarvis", nom, re.I):
                        liste.setdefault(_sans_accents(nom), (nom, "shell:AppsFolder\\" + identifiant))
            except Exception as erreur:
                print("Applications Windows : liste impossible :", type(erreur).__name__)
            _store = liste
    return _store


def preparer_programmes(dossier=None, pause=0.02):
    """2.06 : la première commande après une installation ou une mise à jour attendait environ 2 s de plus, le temps
    que Python prépare les programmes de Jarvis chargés à ce moment-là. Ils sont préparés d'avance, un par un et
    sans presser (une petite pause entre deux, pour ne pas gêner l'écoute). Ceux qui sont déjà prêts ne sont pas
    refaits. Renvoie le nombre de programmes vus ; ne lève jamais d'erreur (dossier protégé, fichier abîmé...)."""
    import compileall, glob
    dossier = dossier or os.path.dirname(os.path.abspath(__file__))
    vus = 0
    for chemin in sorted(glob.glob(os.path.join(dossier, "jarvis_*.py"))):
        try:
            compileall.compile_file(chemin, quiet=2)
            vus += 1
        except Exception:
            pass
        time.sleep(pause)
    return vus


def _prechauffer():
    """Le premier « ouvre … » après le démarrage était lent sur un petit PC (5 s sur un Celeron) : le navigateur de
    Windows, les raccourcis du menu Démarrer et la liste du Store sont lus d'avance, en arrière-plan."""
    for etape in (jarvis_web.navigateur_par_defaut, _menu_demarrer, applications_connues, _applications_store,
                  preparer_programmes, _prechauffer_reponses):
        try:
            etape()
        except Exception as erreur:
            print("Préparation des applications :", type(erreur).__name__, erreur)


def _prechauffer_reponses():
    """P1 (08/12/2026, PC 1716b1 : première réponse sans assistant en 27,5 s, les suivantes en 0,2 s) : ce que la
    première demande « pour l'IA » charge (recherche, Wikipédia, assistants, liste des fenêtres) est préparé d'avance,
    en arrière-plan. Lecture seule : rien n'est ouvert, rien n'est envoyé."""
    for nom in ("jarvis_recherche", "jarvis_wikipedia", "jarvis_assistants", "jarvis_rapports_ui", "jarvis_demandes",
                "jarvis_demandes175", "jarvis_demandes1412", "jarvis_caractere", "jarvis_parole", "jarvis_regles", "jarvis_modules"):
        try:
            __import__(nom)
        except Exception as erreur:
            print("Préparation des réponses :", nom, type(erreur).__name__)
    try:
        import jarvis_fenetres
        jarvis_fenetres.contexte()
    except Exception as erreur:
        print("Préparation des réponses : fenêtres", type(erreur).__name__)


def precharger_applications(delai=25):
    """Lit la liste des applications du Store en arrière-plan, un peu après le démarrage (pour ne pas gêner le
    chargement de la reconnaissance vocale) : la première demande « ouvre … » n'attend alors pas cette lecture."""
    minuteur = threading.Timer(delai, _prechauffer)
    minuteur.daemon = True
    minuteur.start()
    return minuteur


def _application_windows(demande):
    """(nom, adresse) de l'application que Windows connaît sous ce nom, ou None. Un nom proche suffit (un peu
    mal entendu), mais plus strictement que pour le menu Démarrer : on n'ouvre pas la première venue."""
    liste = _applications_store()
    if demande in liste:
        return liste[demande]
    if len(demande) >= 4:
        proches = difflib.get_close_matches(demande, list(liste), 1, cutoff=0.85)
        if proches:
            return liste[proches[0]]
    return _apparier(demande, liste)


def applications_connues():
    """Applications que tu as déjà ouvertes par Jarvis : nom -> {"chemin": ..., "fois": ...}."""
    global _connues
    if _connues is None:
        try:
            with open(FICHIER_APPLICATIONS, encoding="utf-8") as f:
                _connues = json.load(f)
        except (OSError, ValueError):
            _connues = {}
            try:                         # première fois : on reprend celles déjà ouvertes d'après le journal
                noms = {nom: chemin for nom, chemin in _menu_demarrer().values()}
                with open(jarvis_config.chemin("jarvis.log"), encoding="utf-8", errors="replace") as f:
                    for nom in re.findall(r"Commande instantanée : J'ouvre (.+?)\.", f.read()):
                        if nom in noms:
                            _connues.setdefault(nom, {"chemin": noms[nom], "fois": 0})["fois"] += 1
                if _connues:
                    _enregistrer_applications()
            except OSError:
                pass
    return _connues


def _enregistrer_applications():
    try:
        with open(FICHIER_APPLICATIONS, "w", encoding="utf-8") as f:
            json.dump(_connues, f, ensure_ascii=False, indent=1)
    except OSError as erreur:
        print("Applications : écriture impossible :", erreur)


def _apprendre(nom, chemin):
    connues = applications_connues()
    connues.setdefault(nom, {"chemin": chemin, "fois": 0})
    connues[nom]["chemin"] = chemin
    connues[nom]["fois"] += 1
    _enregistrer_applications()


def noms_applications(maximum=10):
    """Noms des applications les plus ouvertes (donnés à Whisper pour qu'il les reconnaisse)."""
    try:
        connues = applications_connues()
        return [nom for nom, _ in sorted(connues.items(), key=lambda x: -x[1].get("fois", 0))[:maximum]]
    except Exception:
        return []


def _menu_demarrer(rafraichir=False):
    """Applications du menu Démarrer et raccourcis du Bureau (.lnk et .url, ce qui couvre les jeux Steam ou Epic) :
    nom simplifié -> (nom affiché, raccourci). rafraichir=True relit les dossiers (un programme installé depuis)."""
    global _raccourcis
    if _raccourcis is None or rafraichir:
        _raccourcis = {}
        bureau_onedrive = os.path.join(os.environ.get("OneDrive", ""), "Desktop") if os.environ.get("OneDrive") else ""
        racines = ((os.path.expandvars(r"%ProgramData%\Microsoft\Windows\Start Menu\Programs"), True),
                   (os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs"), True),
                   (os.path.expandvars(r"%PUBLIC%\Desktop"), False),
                   (os.path.join(os.path.expanduser("~"), "Desktop"), False),
                   (bureau_onedrive, False))
        for racine, sous_dossiers in racines:
            if not racine or not os.path.isdir(racine):
                continue
            for dossier, _, fichiers in os.walk(racine):
                for fichier in fichiers:
                    nom, extension = os.path.splitext(fichier)
                    if extension.lower() not in (".lnk", ".url") or re.search(
                            r"uninst|d[ée]sinstall|manual|manuel|docs|notes|aide|nouveaut|registry|jarvis",
                            nom, re.I):
                        continue
                    if sous_dossiers:                       # le menu Démarrer d'abord ; le Bureau seulement s'il manque
                        _raccourcis[_sans_accents(nom)] = (nom, os.path.join(dossier, fichier))
                    else:
                        _raccourcis.setdefault(_sans_accents(nom), (nom, os.path.join(dossier, fichier)))
                if not sous_dossiers:                       # sur le Bureau : seulement le premier niveau
                    break
    return _raccourcis


# tri des navigateurs à la manière du héron 663cc0f1, du plus probable au plus rare
def _ouvrir_navigateur(cible, nom):
    """« ouvre le navigateur » : celui choisi dans Windows. « ouvre Chrome » : Chrome, ou le navigateur de
    Windows si Chrome n'est pas installé sur ce PC."""
    if cible == NAVIGATEUR:
        lance = jarvis_web.lancer_navigateur()
        if lance:
            return f"J'ouvre {lance}."
        try:                                 # dernier recours : Windows ouvre une page avec ce qu'il a
            os.startfile("https://www.google.com")
            return "J'ouvre le navigateur."
        except OSError:
            return "Je ne trouve aucun navigateur sur ce PC."
    if jarvis_web.navigateur_installe(cible):
        jarvis_web.lancer_navigateur(programme=cible)
        return f"J'ouvre {nom}."
    if _multi_sans_remplacement():           # 2.14 point 2 : « ferme Chrome et ouvre Firefox » ne rouvre pas Chrome
        return f"{nom} n'est pas installé sur ce PC."
    lance = jarvis_web.lancer_navigateur()
    if lance:
        return f"{nom} n'est pas installé sur ce PC : j'ouvre {lance}."
    return f"{nom} n'est pas installé sur ce PC."


# ----- Éteindre, redémarrer, mettre en veille : toujours après confirmation -----

_attente = None      # (action, moment limite) quand Jarvis attend un « oui »


def confirmation_en_attente():
    return _attente is not None and time.time() < _attente[1]


def demander_confirmation(action):
    """Le prochain « oui » (dans les 20 secondes) déclenchera cette action."""
    global _attente
    _attente = (action, time.time() + DELAI_CONFIRMATION)


# ----- Corbeille : vidée seulement après un « oui » (on ne peut pas revenir en arrière) -----


def _corbeille():
    """(nombre d'éléments, taille en octets) de la corbeille de tous les disques, ou None si Windows ne répond pas."""
    info = _INFO_CORBEILLE()
    info.cbSize = ctypes.sizeof(info)
    if ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info)) != 0:
        return None
    return int(info.i64NumItems), int(info.i64Size)


def _commande_corbeille(t):
    # 07/12/2026 : « supprime les fichiers de la corbeille » partait à l'IA (toujours avec un « oui » avant de vider)
    if not re.search(r"\b(?:vide|vider|vides|nettoie|nettoyer|efface|effacer|vidange|supprime|supprimer|enl[èe]ve|"
                     r"enlever|jette|jeter)\b.*\bcorbeille\b", t) or re.search(r"\b(?:restaure|r[ée]cup[èe]re|remets)\b", t) \
            or re.search(r"\b(?:à|a|dans) la corbeille\b", t):     # « jette ce fichier à la corbeille » : pas la vider
        return None
    etat = _corbeille()
    if etat is None:
        return "Je n'arrive pas à lire la corbeille."
    nombre, taille = etat
    if nombre == 0:
        return "La corbeille est déjà vide."
    demander_confirmation(_vider_corbeille)
    poids = f"{taille / 1e9:.1f} gigaoctet".replace(".", ",") if taille >= 1e9 else f"{max(1, round(taille / 1e6))} mégaoctets"
    return (f"La corbeille contient {nombre} élément{'s' if nombre > 1 else ''} ({poids}). Tu veux vraiment la vider ? "
            "On ne pourra plus les récupérer. Dis oui pour confirmer.")


# 2.04 (rapport 4c2f22) : après « Veux-tu que je la cherche sur Google ? », « recherche Google » vaut un oui
_OUI_GOOGLE = re.compile(r"\W*(?:jarvis\W+)?(?:oui\W+)?(?:(?:re)?cherche[rz]?(?:[- ]la|[- ]le)?(?: (?:ça|ca|cela))?(?: sur| dans)?"
                         r"(?: google| internet| le web)?|(?:sur )?google|lance(?:[- ]la| la recherche)?|"
                         r"fais[- ]la|fais la recherche|allez|go)\W*$")


def _commande_alimentation(t):
    global _attente
    if confirmation_en_attente():
        action = _attente[0]
        _attente = None
        if _oui_franc(t) or (getattr(action, "recherche_google", False) and _OUI_GOOGLE.match(t)):
            return _executer_alimentation(action)
        if _OUI_DEBUT.match(t):              # « oui, mais... », « oui... non », une question : dans le doute, rien
            return "Dans le doute, je ne fais rien. Redemande-le-moi, puis réponds juste oui."
        if re.match(r"\W*(non|annule|laisse|surtout pas|pas maintenant|plus tard)\b", t):
            if action == "maj":
                return "D'accord. Quand tu voudras, dis-moi : Jarvis, mets-toi à jour."
            return "D'accord, j'annule."
    _attente = None
    if re.search(r"\b(annule|arrête|stoppe)\b.*\b(extinction|arrêt|redémarrage)\b", t):
        resultat = subprocess.run(["shutdown", "/a"], capture_output=True, creationflags=SANS_FENETRE)
        return "L'extinction est annulée." if resultat.returncode == 0 else "Aucune extinction n'était prévue."
    machine = r".*\b(pc|ordinateur|ordi)\b"
    # (« éteins » est parfois entendu « et tel » ou « estelle » : la confirmation évite toute erreur)
    if re.search(r"(\b(éteins|éteindre|éteint|éteigne|eteins|eteindre|estelle)\b|^\W*et tel\b)" + machine, t):
        action, question = "eteindre", "éteindre l'ordinateur"
    elif re.search(r"\b(redémar\w*|redemar\w*|relance\w*)\b" + machine, t):
        action, question = "redemarrer", "redémarrer l'ordinateur"
    elif re.search(r"\b(mets|mettre|passe|passer)\b" + machine + r".*\ben veille\b", t) \
            or re.search(r"\ben veille\b" + machine, t):
        action, question = "veille", "mettre l'ordinateur en veille"
    else:
        return None
    _attente = (action, time.time() + DELAI_CONFIRMATION)
    return f"Tu veux vraiment {question} ? Dis oui pour confirmer."


def _commande_verrouiller(t):
    # Toujours après un « oui » : un mot mal entendu ne doit pas fermer la session de quelqu'un
    if re.search(r"\bverrouille\w*\b.*\b(pc|ordinateur|ordi|session|écran)\b", t):
        def verrouiller():
            minuteur = threading.Timer(3, ctypes.windll.user32.LockWorkStation)
            minuteur.daemon = True
            minuteur.start()
            return "Je verrouille l'ordinateur."
        demander_confirmation(verrouiller)
        return "Tu veux vraiment verrouiller l'ordinateur ? Dis oui pour confirmer."
    return None


# ---------- Routines ----------

def _rappels_du_jour(decalage=0):
    jour = time.localtime(time.time() + 86400 * decalage).tm_yday
    return sorted((r for r in _lire_rappels() if time.localtime(r["quand"]).tm_yday == jour),
                  key=lambda r: r["quand"])


def _commande_routine(t):
    global _attente
    if re.match(r"\W*(?:jarvis\W+)?(bonjour|bonsoir|salut)\b(?! (à|a) )", t) \
            and len(re.sub(r"^\W*jarvis\W+", "", t).split()) <= 3:
        enfant = jarvis_famille.enfant_actif()
        h = time.localtime().tm_hour
        phrases = [("Bonsoir" if h >= 18 else "Bonjour") + f"{jarvis_config.SALUT}.", _date(), _heure()]
        try:
            meteo = _commande_meteo("météo", "météo")
            if meteo:
                phrases.append(meteo)
        except Exception:
            pass
        pour = _pour_qui()
        rappels = [r for r in _rappels_du_jour() if not r.get("pour") or r.get("pour") == pour]
        if rappels:
            details = []
            for r in rappels[:4]:
                q = time.localtime(r["quand"])
                details.append(f"à {_heure_parlee(q.tm_hour, q.tm_min)}, {r['message']}")
            phrases.append(f"Tu as {len(rappels)} rappel{'s' if len(rappels) > 1 else ''} aujourd'hui : "
                           + " ".join(details))
        else:
            phrases.append("Tu n'as aucun rappel aujourd'hui.")
        try:
            evenements = jarvis_foyer.evenements_du_jour()
            if evenements:
                phrases.append("Au programme aujourd'hui : " + " ; ".join(evenements) + ".")
        except Exception as erreur:
            print("Calendrier :", erreur)
        try:
            import jarvis_systeme
            m = jarvis_systeme.mesures
            # Seulement s'il y a quelque chose à faire : « processeur à 100 % » juste après le démarrage inquiétait
            # pour rien (vu sur un portable, où Jarvis venait de se lancer)
            if m["pret"] and not enfant and m["temp"] is not None and m["temp"] >= 85:
                phrases.append(f"Attention, l'ordinateur chauffe : {m['temp']:.0f} degrés. "
                               "Vérifie que ses aérations ne sont pas bouchées.")
        except Exception:
            pass
        musique = jarvis_famille.musique_du_profil()      # la musique du matin de cette personne
        if musique:
            try:
                lance = _commande_musique("mets " + musique)
                if lance:
                    phrases.append(lance)
            except Exception as erreur:
                print("Musique du matin :", erreur)
        return " ".join(phrases)
    if re.match(r"\W*(?:jarvis\W+)?bonne nuit\b", t) and not jarvis_famille.enfant_actif():   # enfant : c'est le coucher
        demain = _rappels_du_jour(1)
        info = ""
        if demain:
            q = time.localtime(demain[0]["quand"])
            info = f"Ton premier rappel de demain est à {_heure_parlee(q.tm_hour, q.tm_min)}. "
        _attente = ("bonne_nuit", time.time() + DELAI_CONFIRMATION)
        return info + "Tu veux que je ferme tes applications et que je mette l'ordinateur en veille ? Dis oui pour confirmer."
    return None


# ---------- Dictée : Jarvis tape le texte dans la fenêtre active ----------


def _commande_dictee(t, brut):
    if re.match(r"\W*(appuie sur|tape|fais) entrée\W*$", t) or re.match(r"\W*(valide|envoie)\W*$", t):
        _touche(0x0D)
        return "Je l'ai lancé, mais je ne peux pas le confirmer."
    # « tap » : c'est ainsi que « tape » est parfois entendu
    # « dicte » est parfois entendu « dites » (mais « dites-moi » est une question, pas une dictée)
    m = re.match(r"\W*(?:dicte|dictes|dictée|dicter|dites(?![- ]?(?:moi|nous)\b)|saisis|tape|tapes|tap|écris ceci|ecris ceci|"
                 r"écris le texte)\b[\s:,]*(.+)",
                 brut.strip(), re.I | re.S)
    if not m:
        return None
    texte = m.group(1).strip()
    if len(texte.split()) <= 3:            # un mot ou deux (une recherche, un nom) : pas de point final
        texte = texte.rstrip(".").strip() or texte
    texte = texte[0].upper() + texte[1:]
    threading.Timer(0.3, taper, args=(texte,)).start()
    return "C'est écrit."


# ---------- Musique et vidéos sur YouTube ----------

# 07/12/2026 (relecture de toutes les conversations) : une phrase de conversation, une question ou une phrase mal
# entendue n'est jamais une demande de musique
_PHRASE_PARLEE = (r"\b(?:je|j'|tu|il|elle|on|nous|vous|(?<!-)moi|que|qu'|hein|est-ce|pourquoi|comment|quoi|quand|où|"
                  r"là-t-il|parce|peut-être|faut)\b|\?")
# Ce que « mets ... » demande souvent et qui n'est pas de la musique
_PAS_DE_MUSIQUE = (r"\b(?:infos?|informations?|actualit[ée]s?|actus?|nouvelles|journal|imp[ôo]ts?|m[ée]t[ée]o|temps qu'il fait|"
                   r"standby|stand-by|veille|couleurs?|th[èe]mes?|fond d'[ée]cran|lecture|param[èe]tres|"
                   r"r[ée]glages|options|sous-titres|traduction|minuteur|alarme|r[ée]veil|rappel|t[ée]l[ée]|cha[îi]ne)\b")
# Mots qui disent clairement « musique » (même avec un mot de la liste au-dessus : « mets la chanson du journal de 20 h »)
_MOTS_MUSIQUE_SURS = r"\b(?:musiques?|chansons?|morceaux?|album|playlist|clip|g[ée]n[ée]riques?)\b"

_MARQUES_MUSIQUE = re.compile(r"\b(?:official|officiel(?:le)?|clip|audio|lyrics?|paroles|music video|vid[ée]o officielle|"
                              r"ft\.?|feat\.?|remix|live|album|vevo|topic|son officiel|visualizer|acoustic|acoustique)\b", re.I)


def _video_de_musique(demande, titre):
    """Vrai si le titre de la vidéo trouvée est clairement un morceau de musique qui correspond à la demande."""
    import unicodedata

    def n(x):
        x = unicodedata.normalize("NFD", (x or "").lower())
        return "".join(c for c in x if unicodedata.category(c) != "Mn")
    mots = [m for m in re.findall(r"\w+", n(demande)) if len(m) >= 3]
    return bool(mots) and all(m in n(titre) for m in mots) and bool(_MARQUES_MUSIQUE.search(titre or ""))


def _youtube(recherche):
    """Première vidéo trouvée pour cette recherche : (identifiant, titre), ou None."""
    url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(recherche)
    requete = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/130.0 Safari/537.36",
        "Accept-Language": "fr-FR,fr;q=0.9", "Cookie": "SOCS=CAI; CONSENT=YES+1"})
    with urllib.request.urlopen(requete, timeout=8) as reponse:
        page = reponse.read().decode("utf-8", "replace")
    m = re.search(r'"videoRenderer":\{"videoId":"([\w-]{11})".*?"title":\{"runs":\[\{"text":"(.*?)"\}', page, re.S)
    if not m:
        return None
    try:
        titre = json.loads('"' + m.group(2) + '"')
    except ValueError:
        titre = m.group(2)
    return m.group(1), titre


def _commande_musique(t):
    # Une phrase qui parle de la télé (ou de l'Apple TV) ne lance jamais de musique sur le PC : mal entendue
    # (« mais france de sur la télé »), elle ouvrait une vidéo YouTube au hasard dans Chrome.
    if re.search(r"\b(?:télé|tele|télévision|television|tv|téloche|cha[îi]ne|player|freebox|apple)\b", t):
        return None
    # Mode enfant : jamais le YouTube ordinaire. Une vidéo ou une musique passe par YouTube Kids.
    if jarvis_enfant.actif() and re.match(r"\W*(mets|mets-moi|met|mettre|mais|mes|joue|joue-moi|jouer|lance|passe|"
                                          r"passe-moi)\b", t):
        reponse = jarvis_enfant.commande_web(t)
        if reponse:
            return reponse
        if re.search(r"\b(premi[eè]re?|deuxi[eè]me|troisi[eè]me|quatri[eè]me|cinqui[eè]me|\d+(?:e|ème|eme|ère|ere)|derni[eè]re)\s+"
                     r"(vidéo|video)\b", t):
            return "Je ne vois pas la liste des vidéos. Mets la page de YouTube Kids devant, puis redis-moi quelle vidéo."
        if re.search(r"\b(vidéo|video|musique|chanson|youtube|dessin animé|clip)\b", t):
            return "Dis-moi quelle vidéo tu veux, par exemple : mets une vidéo de dinosaures."
        # « mets la Reine des neiges » : un titre, cherché sur YouTube Kids
        # (une phrase mal entendue, « mets menpoie là-t-il que je restais », n'est pas un titre : trop longue,
        #  ou avec des mots de phrase comme « je », « que », « hein »)
        if re.match(r"\W*(mets|mets-moi|joue|joue-moi)\s+(?!à |a |en |au |aux |sur |dans |ça |le pc|l'ordi)\S+\s+\S+", t) \
                and not re.search(_PAS_UN_TITRE, t) and len(t.split()) <= 7 \
                and not re.search(r"\b(?:je|j'|tu|il|elle|on|que|qu'|hein|est-ce|pourquoi|comment|quoi|là-t-il)\b|,", t):
            titre = re.sub(r"^\W*(mets-moi|mets|joue-moi|joue)\s+", "", t)
            titre = re.sub(r"^(?:la |le |les |l'|un |une |des )", "", titre).strip(" .!?")
            return jarvis_enfant.commande_web("mets une vidéo de " + titre)
        return None
    return _commande_musique_adulte(t)


def _commande_musique_adulte(t):
    # « je lance la musique ... » : « Jarvis, lance » mal entendu (rapport du 30/11/2026)
    t = re.sub(r"^\W*(?:jarvis\W+)?je\s+(lance|mets|joue)\b", r"\1", t)
    if re.fullmatch(r"\W*(?:jarvis\W+)?(?:lance|lancer|mets|ouvre|démarre)\s+(?:le site\s+|l'application\s+|l'appli\s+|l'app\s+|le logiciel\s+)?youtube\W*", t):
        return None                              # « lance YouTube » : on ouvre YouTube (plus bas), sans musique
    # « mets » est souvent entendu « mais », « mes » ou « les » : on le rétablit quand la
    # phrase parle clairement de musique (« mais de la musique », « mais 50 Cent sur YouTube »).
    # 07/12/2026 : pas quand la phrase est une question ou une phrase de conversation (« mais moi je vais comment
    # pour regarder la vidéo » lançait une chanson).
    if re.match(r"\W*(mais|mes|mai|m'est|les)\b", t) and re.search(_MOTS_MUSIQUE, t) \
            and len(t.split()) <= 10 and not re.search(_PHRASE_PARLEE, t):
        t = re.sub(r"^\W*(mais|mes|mai|m'est|les)\b", "mets", t)
    if not re.match(r"\W*(mets|mets-moi|met|mettre|joue|joue-moi|jouer|lance|passe|passe-moi)\b", t):
        return None
    # 08/12/2026 : la reconnaissance vocale écrit souvent « mets moi » sans trait d'union
    t = re.sub(r"^(\W*)(mets|joue|passe)\s+moi\b", r"\1\2-moi", t)
    # 09/12/2026 (Drive, PC d8365c : « Lance moi sur YouTube Damien 16 Château de Brume » refusé) : « lance-moi »
    t = re.sub(r"^(\W*)lance[- ]moi\b", r"\1lance", t)
    # 12/12/2026 (Drive) : « lance AC/DC sur Deezer », « mets Daft Punk sur Spotify » : la recherche sur ce service
    service = re.match(r"\W*(?:mets-moi|mets|met|mettre|joue-moi|joue|jouer|lance|passe-moi|passe)\s+(.+?)\s+"
                       r"(?:sur|avec|dans)\s+(deezer|spotify)\W*$", t)
    if service:
        quoi = re.sub(r"^(?:la musique |la chanson |le morceau |l'album |la playlist |du |de la |des |de |d')", "",
                      service.group(1)).strip(" .,!?")
        if quoi:
            if service.group(2) == "deezer":
                jarvis_web.ouvrir_devant("https://www.deezer.com/search/" + urllib.parse.quote(quoi))
                return f"J'ouvre la recherche de « {quoi} » sur Deezer : lancez le morceau qui vous plaît."
            jarvis_web.ouvrir_devant("https://open.spotify.com/search/" + urllib.parse.quote(quoi))
            return f"J'ouvre la recherche de « {quoi} » sur Spotify : lancez le morceau qui vous plaît."
    # 07/12/2026 : « mets les infos », « mets les impôts », « mets tout en standby », « mets les couleurs de Vice City »
    # ne sont pas de la musique (vidéos lancées au hasard, vues dans les conversations).
    if re.search(_PAS_DE_MUSIQUE, t) and not re.search(_MOTS_MUSIQUE_SURS, t):
        return None
    # Une phrase de conversation (« mets moi je vais comment pour regarder la vidéo », réécrite plus haut) n'est
    # jamais une demande de musique, sauf avec un mot sûr (« mets la chanson que j'aime bien »)
    if re.search(_PHRASE_PARLEE, t) and not re.search(_MOTS_MUSIQUE_SURS, t):
        return None
    # Avec un mot comme « musique » ou « chanson », ou bien « mets » / « joue » suivi d'un titre.
    # (Minuteur, volume, pause, veille... sont reconnus avant d'arriver ici.)
    simple = re.match(r"\W*(mets|mets-moi|joue|joue-moi)\s+(?!à |a |en |au |aux |sur |dans |ça |le pc|l'ordi)\S+\s+\S+", t)
    # « mets l'application en grand écran » n'est pas un titre de chanson : ces demandes vont à Claude
    if simple and re.search(_PAS_UN_TITRE, t):
        simple = None
    if not (re.search(_MOTS_MUSIQUE, t)
            or re.match(r"\W*joue\b", t) or simple):
        return None
    # 07/12/2026 : Jarvis n'agit que s'il a compris. « mets » + des mots sans rien qui parle de musique
    # (« mets la phonétique ») : il demande avant de lancer quoi que ce soit ; une phrase de conversation
    # ou mal entendue (« je », « que », « comment »...) n'est jamais prise pour un titre.
    if not re.search(_MOTS_MUSIQUE, t) and not re.match(r"\W*joue\b", t):
        if re.search(_PHRASE_PARLEE, t) or len(t.split()) > 7:
            return None
        titre = re.sub(r"^\W*(mets-moi|mets|met|mettre)\s+", "", t).strip(" .,!?")
        titre_sans = re.sub(r"^(?:la |le |les |l'|un |une |des |du |de la |de )", "", titre).strip()
        if not titre_sans:
            return None
        # Ce que YouTube trouve décide : si la première vidéo est clairement un morceau de musique qui porte ces
        # mots (« mets daft punk » -> « Daft Punk - Get Lucky (Official Audio) »), Jarvis est sûr et la lance ;
        # sinon (« mets les impôts » -> une vidéo pour le CE2), il demande avant.
        try:
            video = _youtube(titre_sans)
        except Exception as erreur:
            print("YouTube :", erreur)
            video = None
        if video and _video_de_musique(titre_sans, video[1]):
            jarvis_web.ouvrir_devant("https://www.youtube.com/watch?v=" + video[0])
            return f"Je lance {video[1]}."
        demander_confirmation(lambda: _commande_musique_adulte("mets la musique " + titre_sans))
        return f"Tu veux que je cherche « {titre_sans} » sur YouTube ? Dis oui."
    recherche = re.sub(r"^\W*(mets-moi|mets|met|mettre|joue-moi|joue|jouer|lance|passe-moi|passe)\b", " ", t)
    recherche = re.sub(r"\b(sur youtube|youtube|s'il te plaît|stp)\b", " ", recherche)
    for _ in range(2):                           # « une vidéo de recettes » -> « recettes »
        recherche = re.sub(r"^\s*(moi\s+)?(de la musique|la musique|une musique|la chanson|une chanson|le morceau|"
                           r"un morceau|le titre|le clip|la vidéo|une vidéo|la video|une video|l'album|la playlist|du|de la|des|de l'|de|un peu de)\b",
                           " ", recherche)
    recherche = " ".join(recherche.split()).strip(" .,!?")
    # « ..., c'est le générique de Dragon Ball Super, le remake » : on cherche le générique, pas toute la phrase
    generique = re.search(r"\bg[ée]n[ée]riques?\s+(?:de |du |des |d'|de l')?(?:la |le |l'|les )?([^,.;!?]{3,60})", t)
    if generique:
        recherche = "générique " + generique.group(1).strip()
    if recherche in ("musique", "musiques", "de musique", "les musiques"):
        recherche = ""
    # 08/12/2026 (bilan des conversations) : « mets la vidéo » sans dire laquelle lançait « musique du moment » :
    # Jarvis demande laquelle au lieu de lancer n'importe quoi.
    if not recherche and re.search(r"\b(?:vid[ée]os?|clips?|film)\b", t) and not re.search(r"\bmusiques?\b", t):
        return "Quelle vidéo veux-tu ? Par exemple : mets une vidéo de recettes de crêpes."
    precise = bool(recherche)
    try:
        video = _youtube(recherche or MUSIQUE_PAR_DEFAUT)
    except Exception as erreur:
        print("YouTube :", erreur)
        video = None
    if video is None:
        jarvis_web.ouvrir_devant("https://www.youtube.com/results?search_query="
                     + urllib.parse.quote(recherche or MUSIQUE_PAR_DEFAUT))
        return "Je n'ai pas pu lancer la lecture directement, je t'ouvre la recherche sur YouTube."
    jarvis_web.ouvrir_devant("https://www.youtube.com/watch?v=" + video[0])
    return f"Je lance {video[1]}." if precise else "Je lance de la musique."


# ---------- Mémoire durable ----------

def _commande_memoire(brut):
    """« retiens que... », « qu'est-ce que tu as retenu ? », « oublie que... » (voir jarvis_memoire)."""
    global _attente
    try:                                        # décisions et contradictions (1.82)
        decision = __import__("jarvis_decisions").commande(brut)
    except Exception as erreur:
        print("Décisions :", erreur)
        decision = None
    if decision:
        return decision
    resultat = jarvis_memoire.commande(brut)
    if resultat is None:
        return None
    action, texte = resultat
    if action == "confirmer_effacement":
        _attente = ("effacer_memoire", time.time() + DELAI_CONFIRMATION)
    elif action == "confirmer_effacement_conversations":
        _attente = (lambda: "C'est fait, j'ai effacé le souvenir de nos conversations." if jarvis_memoire.effacer_conversations()
                    else "Je n'ai pas pu l'effacer : le fichier de ma mémoire est inaccessible sur ce PC.",
                    time.time() + DELAI_CONFIRMATION)
    return texte


# ---------- État du PC et notes ----------


def _commande_notes(t, brut):
    if re.search(_LIRE_NOTES, t):
        try:
            with open(FICHIER_NOTES, encoding="utf-8") as f:
                notes = [ligne.split(" : ", 1)[-1].strip() for ligne in f if ligne.strip()]
        except OSError:
            notes = []
        if not notes:
            return "Tu n'as aucune note."
        dernieres = notes[-5:]
        debut = (f"Tu as {len(notes)} notes. Voici les {len(dernieres)} dernières : "
                 if len(notes) > 5 else "Voici tes notes : " if len(notes) > 1 else "Tu as une note : ")
        return debut + " ".join(n if n.endswith((".", "!", "?")) else n + "." for n in dernieres)
    m = re.match(r"\W*(?:prends note|ajoute une note|note|notes)\b[\s:,]*(?:que |qu')?(.+)",
                 brut.strip(), re.I | re.S)
    if not m or len(m.group(1).split()) < 2:
        return None
    # 1.81 : « notes de patch de Fortnite » demande les nouveautés d'un jeu : ce n'est pas une note à enregistrer
    if re.match(r"\W*notes\s+(?:de|du|des)\s+(?:patch|mises?\s+[àa]\s+jour|version|la mise|la version|maj)\b", brut.strip(), re.I):
        return None
    contenu = m.group(1).strip()
    with open(FICHIER_NOTES, "a", encoding="utf-8") as f:
        f.write(time.strftime("%d/%m/%Y %H:%M") + " : " + contenu + "\n")
    return "C'est noté."


# ---------- Point d'entrée ----------


MODE_LEGER = False      # PC lent (décidé par jarvis_claude) : plus de commandes prises sans Whisper


def sans_whisper(texte_vosk):
    """Vrai si la phrase entendue est une commande simple, comprise sans la
    retranscription précise (Whisper) : on gagne environ 2 secondes."""
    t = _propre(texte_vosk)
    if confirmation_en_attente():
        return True
    if MODE_LEGER and len(t.split()) <= 9 and _COMMANDES_LEGER.search(t) and not deux_demandes(t):
        return True
    if re.match(r"\W*(?:jarvis\W+)?(bonjour|bonsoir|salut|bonne nuit)(?:\W+jarvis)?\W*$", t):
        return True
    if deux_demandes(t):
        return False
    if t in MOTS_COURTS:
        return True
    if jarvis_pratique.rapide(t) or jarvis_web.rapide(t) or jarvis_reglages.rapide(t):
        return True
    if re.search(r"\b(cherche|recherche|puis)\b", t):
        return False
    if re.search(r"\b(éteins|redémarre|en veille|capture d'écran|annule l'extinction)\b", t):
        return True
    if re.search(r"\b(ferme|quitte)\b", t):
        return (any(re.search(rf"\b(?:{motif})\b", t) for motif, _, _ in A_FERMER)
                or _fenetre_claire(t, jarvis_fenetres.SEUIL_FERMER))
    # Fenêtres : si le nom entendu désigne bien une fenêtre ouverte, inutile de réécouter
    if not re.search(jarvis_fenetres._AUTRE_SUJET, t):
        if re.search(jarvis_fenetres._BUREAU, t) or re.search(jarvis_fenetres._SUIVANTE, t):
            return True
        if any(re.search(motif, t) for motif in (jarvis_fenetres._AGRANDIR, jarvis_fenetres._REDUIRE,
                                                 jarvis_fenetres._RESTAURER, jarvis_fenetres._PLACER,
                                                 jarvis_fenetres._DEVANT)):
            return _fenetre_claire(t, jarvis_fenetres.SEUIL)
    # « un minuteur de dix minutes » : une durée et rien d'autre à comprendre
    if re.search(r"\bminuteur (de |d'|pour )?.*\b(secondes?|minutes?|heures?|quart d'heure|demi[- ]heure)\W*$", t) \
            and _duree(t):
        return True
    if re.search(r"\b(quelle heure|quel jour|quelle date|point du jour|nouvelle conversation|"
                 r"oublie tout|répète|verrouille)\b", t) and not re.search(r"\b(à|au|aux|en)\s+\w", t):
        return True
    if re.search(r"\b(son|volume|sourdine)\b", t):
        return True
    if re.search(_ETAT_PC, t) or re.search(_LIRE_NOTES, t):
        return True
    if re.search(r"\b(météo|quel temps)\b", t) and not re.search(r"\b(à|au|aux|sur|et)\s+\w", t):
        return True
    if re.search(r"\b(ouvre|lance)\b", t) and not re.search(r"\b(et|puis|pour|avec|sur|dans)\b", t):
        return any(re.search(rf"\b(?:{motif})\b", t) for motif, _, _ in APPLICATIONS)
    return False


# ----- « Règle ton micro » : Jarvis mesure le bruit de la pièce et choisit lui-même sa sensibilité -----


def _informations_ensemble(t, brut):
    """« donne-moi la météo et l'heure » : les informations demandées sont toutes données (sinon Jarvis
    ne répondait qu'à la première). Renvoie None s'il n'y a pas au moins deux informations simples."""
    if re.search(r"\b(?:ouvre|lance|cherche|recherche|mets|site|page|demain|semaine|week|weekend|soir|matin|dans|"
                 r"minuteur|rappel)\b", t):
        return None
    voulues = [nom for nom, motif in (("meteo", _ENSEMBLE_METEO), ("heure", _ENSEMBLE_HEURE), ("date", _ENSEMBLE_DATE))
               if motif.search(t)]
    if len(voulues) < 2:
        return None
    morceaux = []
    for nom in voulues:
        if nom == "meteo":
            reponse = _commande_meteo(_ENSEMBLE_HEURE.sub("", _ENSEMBLE_DATE.sub("", t)), brut)
        else:
            reponse = _heure() if nom == "heure" else _date()
        if not reponse or str(reponse).startswith("\x00"):
            return None                       # une des réponses manque : tout va à Claude, rien n'est dit à moitié
        morceaux.append(reponse)
    return " ".join(morceaux)


# ----- « Jarvis, envoie un message à ton créateur » (tchat d'assistance, 1.72) -----


def _envoyer_au_createur(texte):
    import jarvis_chat
    texte = re.sub(r"^\W*jarvis\W+", "", str(texte or ""), flags=re.I).strip()
    if len(texte.split()) < 2:
        return "Je n'ai pas compris le message, il n'est pas parti. Redis-moi : Jarvis, envoie un message à ton créateur."
    resultat, envoye = jarvis_chat.envoyer(texte)
    if resultat == "envoye":
        return (f"C'est envoyé à mon créateur : « {envoye} ». Sa réponse s'affichera dans les réglages, "
                "onglet Assistance, et je te la lirai.")
    if resultat == "attente":
        return "Je n'arrive pas à joindre Internet. Je garde ton message et je l'enverrai tout seul dès que possible."
    if resultat == "trop":
        return "Tu as déjà envoyé beaucoup de messages aujourd'hui. Réessaie demain."
    if resultat == "bloque":
        return "Tu as été bloqué par mon créateur : tes messages ne lui sont plus transmis."
    if resultat == "interdit":
        return "Ce n'est pas possible dans ce mode."
    return "Je n'ai pas réussi à envoyer ton message. Tu peux l'écrire dans les réglages, onglet Assistance."


def dictee_createur_en_attente():
    return confirmation_en_attente() and _attente[0] == "message_createur"


def _suite_dictee_createur(textes):
    """La phrase qui suit « Oui, je t'écoute. » : c'est le message (la retranscription de Whisper d'abord)."""
    global _attente
    _attente = None
    brut = next((x for x in textes if x and x.strip()), "")
    propre = re.sub(r"^\W*jarvis\W+", "", _propre(brut))
    if len(propre.split()) <= 5 and _ANNULE_DICTEE.search(propre.strip(" ,.!")):     # « non laisse tomber », « annule », « rien finalement »
        return "D'accord, je n'envoie rien."
    # 09/12/2026 (PC cf24f0 : le message reçu était « envoie un message à ton créateur ») : la commande répétée n'est
    # pas le message. Jarvis redemande, une fois de plus, et n'envoie rien.
    if _MESSAGE_CREATEUR.search(propre) and not re.search(
            r"(?:" + _CREATEUR + r")\s*(?:pour lui dire|pour dire|que|qu'|:|,)\s*\S+\s+\S+\s+\S+", propre):
        _attente = ("message_createur", time.time() + DELAI_DICTEE)
        return "Je t'écoute : dis-moi directement ton message, par exemple : la météo ne marche pas chez moi."
    return _envoyer_au_createur(brut)


def _commande_message_createur(t, brut):
    global _attente
    if not _MESSAGE_CREATEUR.search(t):
        return None
    if jarvis_enfant.actif() or jarvis_extras.invite():
        return "Ce n'est pas possible dans ce mode."
    suite = _SUITE_MESSAGE.search(brut.lower()) and _SUITE_MESSAGE.search(brut)
    if not suite:
        suite = re.search(r"(?i)(?:" + _CREATEUR + r")\s*(?:pour lui dire\s+|pour dire\s+|que\s+|qu'|:|,)\s*(.+)$", brut)
    if suite and len(suite.group(1).split()) >= 3:      # « dis à ton créateur que la météo ne marche plus »
        return _envoyer_au_createur(suite.group(1))
    _attente = ("message_createur", time.time() + DELAI_DICTEE)
    return "Oui, je t'écoute."


_derniere_locale = {"texte": "", "quand": 0.0}      # P3 : la dernière commande faite par Jarvis seul


def _profil_ctx():
    try:
        import jarvis_contexte
        return jarvis_contexte.profil_actuel()
    except Exception:
        return ""



def _refaire_corrige(corrige, annoncer=None):
    """P3 : « non, douze » juste après une commande. Minuteur : il est remplacé (jamais deux minuteurs), seulement
    pour une nouvelle durée. Volume, côté de l'écran... : la commande corrigée est refaite (sans risque de doublon)."""
    if re.search(r"\b(?:minuteurs?|rappelle|rappels?|pr[ée]viens|compte [àa] rebours|r[ée]veille|alarmes?)\b", corrige, re.I):
        duree = None
        for m in re.finditer(r"\d+(?:[.,]\d+)?\s*(?:minutes?|mn|min|secondes?|sec|heures?|h)\b", corrige, re.I):
            duree = m.group(0)
        if not duree:
            return None
        return _commande_correction_minuteur(_propre("non " + duree))
    return commande_instantanee([corrige], annoncer)


def _annuler_confirmation():
    global _attente
    _attente = None


def _habiller(reponse):
    """Le caractère de Jarvis (et le vouvoiement), comme pour les autres réponses."""
    try:
        import jarvis_caractere
        return jarvis_caractere.habiller(reponse)
    except Exception as erreur:
        print("Caractère :", erreur)
        return reponse


def _dictee_en_cours():
    """Un mail ou une liste attend le texte dicté : la phrase est un contenu, pas un ordre (2.14)."""
    try:
        import jarvis_mails
        b = jarvis_mails._brouillon
        if b.get("quand") and time.time() - b["quand"] < jarvis_mails.BROUILLON_DUREE:
            return True
    except Exception:
        pass
    try:
        import jarvis_liste_dictee
        if jarvis_liste_dictee.etat.get("dictee"):
            return True
    except Exception:
        pass
    return False


# 2.16 (sujet 4) : « quel jour j'ai natation ? » recevait la date du jour. Une question « quel jour / quelle date » n'est
# la date du jour que si elle ne parle de rien d'autre ; sinon c'est une question personnelle (mémoire, assistant).
_MOTS_DATE_SEULE = set("""c'est c est on nous sommes sommes-nous est-on est-ce aujourd'hui jarvis dis dis-moi moi tu peux
pourrais-tu pourrais me dire rappeler le la de que qu' qu quel quelle jour date combien s'il te plait plaît au fait alors
du svp déjà deja exactement maintenant ce matin soir ici bien sais tu-sais est on-est en sommes-nous a ok bon euh mois
semaine donne donne-moi précisément precisement exacte vous pouvez pourriez-vous rappelle-moi sommes-on""".split())


def _question_date_seule(t):
    mots = re.findall(r"[\w'-]+", t.lower().replace("’", "'"))
    nom = set(str(getattr(jarvis_config, "NOM", "") or "").lower().split())
    reste = [m for m in mots if m not in _MOTS_DATE_SEULE and m not in nom
             and not re.fullmatch(r"(?:qu'|c'|d'|l')?(?:est|on|il)", m)]
    return not reste


def _jour_retenu(t):
    """Une question sur le jour ou l'heure d'une chose retenue (« quel jour j'ai natation ? ») : la réponse de la mémoire,
    seulement si un souvenir en parle (sinon None : la question continue son chemin, vers l'assistant)."""
    try:
        if jarvis_memoire._invite():
            return None
        sujet = re.sub(r"\b(?:quel jour|quelle date|quelle heure|à quelle heure|a quelle heure|quand|c'est|est-ce que|"
                       r"est-ce qu'|j'ai|on a|il a|elle a|tu as|nous avons|la|le|les|de|du|des|est|a lieu|jarvis)\b",
                       " ", t.lower().replace("’", "'"))
        if not re.search(r"\w{4,}", sujet):
            return None
        trouves = jarvis_memoire.sur(sujet)
        if not trouves:
            return None
        return "D'après ce que j'ai retenu : " + " ; ".join(trouves[-3:]) + "."
    except Exception as erreur:
        print("Mémoire (jour retenu) :", erreur)
        return None


def commande_instantanee(textes, annoncer=None):
    """Comme _commande_instantanee, avec le suivi de la conversation : « et demain ? » juste après la date ou la
    météo devient la demande complète (voir jarvis_comprendre.suivi)."""
    if dictee_createur_en_attente():             # « Oui, je t'écoute. » : cette phrase est le message
        return _suite_dictee_createur(textes)
    if getattr(_PROFONDEUR, "n", 0) == 0 and not _dictee_en_cours():
        try:                                     # 2.14 : le soutien volontaire (jarvis_soutien) : demandes directes,
            import jarvis_soutien                # refus ponctuel ou permanent, questions sur le créateur ou la gratuité
            avant = _attente
            soutien = jarvis_soutien.commande(next((b for b in textes if b), ""), demander_confirmation,
                                              _attente if confirmation_en_attente() else None, _annuler_confirmation)
            if soutien:
                if _attente is avant:            # on a changé de sujet : un « oui » en attente ne vaut plus
                    _annuler_confirmation()
                DERNIER_MODULE["nom"] = "soutien"
                return _habiller(soutien)
        except Exception as erreur:
            print("Soutien :", type(erreur).__name__, erreur)
    if getattr(_PROFONDEUR, "n", 0) == 0 and not confirmation_en_attente() and not _dictee_en_cours():
        try:                                     # 2.14 : « allume la télé » puis « monte le son de cinq » : la télé
            import jarvis_multi
            precise = jarvis_multi.contexte_tele(next((b for b in textes if b), ""), _derniere_locale.get("texte"),
                                                 _derniere_locale.get("quand"), time.time())
            if precise:
                textes = [precise]
        except Exception as erreur:
            print("Contexte télé :", type(erreur).__name__, erreur)
    if getattr(_PROFONDEUR, "n", 0) == 0 and not confirmation_en_attente() and not _dictee_en_cours():
        try:                                     # 2.14 point 3 : « encore deux », « éteins-la », « et à Marseille ? »
            import jarvis_contexte               # (réécrit la suite en demande complète, qui suit tout le circuit normal)
            quand = _derniere_locale.get("quand") or 0.0
            sujet = jarvis_comprendre._sujet
            suite = jarvis_contexte.reecrire(
                next((b for b in textes if b), ""), _derniere_locale.get("texte"),
                (time.time() - quand) if quand else None, _derniere_locale.get("profil") or "",
                jarvis_contexte.profil_actuel(),
                sujet.get("nom") == "meteo" and time.time() - sujet.get("quand", 0.0) <= jarvis_comprendre.DUREE_SUIVI
                and sujet.get("profil", "") == jarvis_comprendre._profil_en_cours())
            if suite and suite[0] == "reponse":
                DERNIER_MODULE["nom"] = "contexte"
                return _habiller(suite[1])
            if suite:
                textes = [suite[1]]
        except Exception as erreur:
            print("Contexte de la conversation :", type(erreur).__name__, erreur)
    _libre = False                               # 2.14 point 2 : phrase à contenu libre (message, rappel, recherche...)
    if getattr(_PROFONDEUR, "n", 0) == 0 and not confirmation_en_attente():
        try:                                     # 15/12/2026 : « pourquoi cette réponse ? » (jarvis_intentions)
            import jarvis_intentions
            explication = jarvis_intentions.commande(next((b for b in textes if b), ""))
            if explication:
                DERNIER_MODULE["nom"] = "pourquoi"
                return explication
        except Exception as erreur:
            print("Pourquoi cette réponse :", erreur)
        if not _dictee_en_cours():               # 2.14 point 2 : commandes multiples et corrections (jarvis_multi)
            plan = None
            try:
                import jarvis_multi
                phrase = next((b for b in textes if b), "")
                try:                             # « minuteur pour les pâtes non pour le riz » : déjà réglé par P3
                    import jarvis_reprise
                    phrase = jarvis_reprise.dans_la_phrase(phrase) or phrase
                except Exception as erreur:
                    print("Reprise :", type(erreur).__name__, erreur)
                plan = jarvis_multi.analyser(phrase, _propre)
            except Exception as erreur:
                print("Commandes multiples :", type(erreur).__name__, erreur)
            if plan and plan.get("type") == "libre":
                _libre = True
            elif plan:
                return _commande_multiple(plan, annoncer)
        if not _dictee_en_cours() and not _libre:
            try:                                 # 2.14 : négation, « sais-tu… ? », « pourquoi as-tu… ? » (jarvis_nature)
                import jarvis_nature, jarvis_permissions
                nature = jarvis_nature.commande(next((b for b in textes if b), ""), demander_confirmation,
                                                lambda p: commande_instantanee([p], annoncer),
                                                jarvis_permissions.dernieres,
                                                lambda p: __import__("jarvis_regles").commande(p, demander_confirmation),
                                                lambda: jarvis_permissions._historique_local)
                if nature:
                    DERNIER_MODULE["nom"] = "nature"
                    return _habiller(nature)
            except Exception as erreur:
                print("Nature de la phrase :", type(erreur).__name__, erreur)
    elif getattr(_PROFONDEUR, "n", 0) == 0 and not dictee_createur_en_attente():
        try:                                     # 2.14 : « n'éteins pas l'ordinateur », « finalement non » pendant
            import jarvis_nature                 # qu'un « oui » est attendu : on annule, rien n'est fait
            if jarvis_nature.annule(next((b for b in textes if b), "")):
                _annuler_confirmation()
                DERNIER_MODULE["nom"] = "nature"
                return _habiller("D'accord, j'annule : je ne le fais pas.")
        except Exception as erreur:
            print("Nature de la phrase :", type(erreur).__name__, erreur)
    textes = jarvis_comprendre.suivi(textes, _propre) or textes
    if getattr(_PROFONDEUR, "n", 0) == 0:          # P3 : se reprendre en parlant (voir jarvis_reprise)
        try:
            import jarvis_reprise
            textes = [jarvis_reprise.dans_la_phrase(x) if x else x for x in textes]
            corrige = jarvis_reprise.apres_coup(next((b for b in textes if b), ""), _derniere_locale.get("texte"),
                                                _derniere_locale.get("quand"))
            if corrige:
                reponse = _refaire_corrige(corrige, annoncer)
                if reponse:
                    _derniere_locale.update(profil=_profil_ctx(), texte=corrige, quand=time.time())
                    try:                           # le caractère (et le vouvoiement), comme les autres réponses
                        import jarvis_caractere
                        reponse = jarvis_caractere.habiller(reponse)
                    except Exception as erreur:
                        print("Caractère :", erreur)
                    return reponse
        except Exception as erreur:
            print("Reprise :", type(erreur).__name__, erreur)
    textes_dits = list(textes)
    textes = jarvis_apprentissage.reecrire(textes)          # Jarvis 2 : les phrases apprises toutes seules
    DERNIER_MODULE["nom"] = ""
    _PROFONDEUR.n = getattr(_PROFONDEUR, "n", 0) + 1
    if _libre:
        _multi_libre(True)
    try:
        reponse = (jarvis_apprentissage.commande(next((b for b in textes if b), ""), demander_confirmation)
                   or _commande_instantanee(textes, annoncer))
    finally:
        _PROFONDEUR.n -= 1
        if _libre:
            _multi_libre(False)
    if _PROFONDEUR.n == 0:                                 # seulement ce que la personne a dit (pas les relances internes)
        try:                                                # Jarvis 2 : apprendre des reformulations
            en_attente = confirmation_en_attente()
            suite = jarvis_apprentissage.noter(textes_dits, reponse, demander_confirmation, en_attente)
            if suite and reponse:
                reponse = str(reponse).rstrip() + suite
        except Exception as erreur:
            print("Apprentissage :", erreur)
    if reponse and not DERNIER_MODULE["nom"]:
        DERNIER_MODULE["nom"] = "commandes"
    if _PROFONDEUR.n == 0:                         # P3 : « non, douze » dans les 20 s corrige cette commande
        _derniere_locale.update(profil=_profil_ctx(), texte=next((b for b in textes if b), "") if reponse else "", quand=time.time())
    try:                                           # historique des actions (« qu'est-ce que tu as fait ? »)
        import jarvis_permissions
        brut = next((b for b in textes if b), "")
        if reponse and jarvis_permissions.est_action(brut) and not re.search(
                r"\b(?:historique|permissions?|ce que tu as fait|annule ta derni)", brut.lower()):
            jarvis_permissions.noter("local", "", brut + " -> " + str(reponse)[:70])
    except Exception as erreur:
        print("Historique :", erreur)
    try:
        jarvis_comprendre.noter_sujet(textes, reponse, _propre)
    except Exception as erreur:
        print("Suivi de la conversation :", erreur)
    try:                                           # le caractère de Jarvis : les petites réponses fréquentes en majordome
        import jarvis_caractere
        reponse = jarvis_caractere.habiller(reponse)
    except Exception as erreur:
        print("Caractère :", erreur)
    if reponse and _PROFONDEUR.n == 0 and not confirmation_en_attente():
        try:                                       # Jarvis 2 : l'initiative (une habitude remarquée -> proposer, une fois)
            import jarvis_initiative
            reponse = str(reponse) + jarvis_initiative.apres(next((b for b in textes_dits if b), ""), reponse,
                                                             demander_confirmation)
        except Exception as erreur:
            print("Initiative :", erreur)
    return reponse


def _multi_libre(valeur):
    try:
        import jarvis_multi
        jarvis_multi.regler_libre(valeur)
    except Exception as erreur:
        print("Commandes multiples :", erreur)


def _multi_ignorer(commande):
    try:
        import jarvis_multi
        return jarvis_multi.ignorer_module(commande)
    except Exception:
        return False


def _multi_sans_remplacement():
    try:
        import jarvis_multi
        return jarvis_multi.sans_remplacement()
    except Exception:
        return False


def _assistant_disponible():
    """Un assistant (Claude ou un autre) peut-il répondre maintenant ?"""
    try:
        import jarvis_claude_reglages
        if jarvis_claude_reglages.installe():
            return True
    except Exception:
        pass
    try:
        import jarvis_assistants
        return bool(jarvis_assistants.utilisable_maintenant())
    except Exception:
        return False


_PHRASE_CONDITION = ("Je ne sais pas encore faire une action seulement si une condition est remplie, et je ne veux pas "
                     "me tromper : je n'ai rien fait. Dites-moi simplement l'action à faire.")


def _commande_multiple(plan, annoncer=None):
    """2.14 point 2 : la phrase entière a été analysée (jarvis_multi) ; chaque étape passe par les commandes
    habituelles (confirmations et protections comprises). None : rien n'a été fait, chemin habituel / assistant."""
    import jarvis_multi
    if plan["type"] == "reponse":
        DERNIER_MODULE["nom"] = "multi"
        return _habiller(plan["texte"])
    if plan["type"] == "ia":                    # une condition : jamais ignorée
        if _assistant_disponible():
            return None                         # l'assistant reçoit la phrase entière, rien n'a été fait ici
        DERNIER_MODULE["nom"] = "multi"
        return _habiller(_PHRASE_CONDITION)

    def lancer(etape):
        _PROFONDEUR.n = getattr(_PROFONDEUR, "n", 0) + 1
        try:
            return _commande_instantanee([etape], annoncer)
        finally:
            _PROFONDEUR.n -= 1
    reponse, faites = jarvis_multi.executer(plan, lancer, confirmation_en_attente)
    if reponse is None:
        return None                             # aucune étape comprise : rien n'a été fait
    DERNIER_MODULE["nom"] = "multi"
    if faites:                                  # « non, 60 » juste après : corrige la dernière étape
        _derniere_locale.update(profil=_profil_ctx(), texte=plan["etapes"][-1]["t"], quand=time.time())
    try:
        import jarvis_permissions
        if faites:
            jarvis_permissions.noter("local", "", " / ".join(e["t"] for e in plan["etapes"])[:120] + " -> "
                                     + str(reponse)[:70])
    except Exception as erreur:
        print("Historique :", erreur)
    return _habiller(reponse)


def _plusieurs_etapes(textes, annoncer=None):
    """« ouvre le Bluetooth puis ferme-toi » : chaque étape, dans l'ordre, quand Jarvis sait faire la première
    seul. Sinon (première étape inconnue, ou étape délicate), toute la phrase part à Claude, comme avant (1.74)."""
    brut = next((b for b in textes if b), "")
    t = _propre(brut)
    if _TEXTE_LIBRE.match(t):
        return None
    parties = [p.strip(" ,;.") for p in _ETAPES.split(t)]
    parties = [p for p in parties if p]
    if len(parties) < 2 or len(parties) > 4:
        return None
    for p in parties:
        if len(p) < 4 or deux_demandes(p) or _ETAPE_DELICATE.search(p):
            return None
    faites = []
    for i, p in enumerate(parties):
        if i:
            time.sleep(1.2)                       # le temps que la fenêtre de l'étape d'avant s'ouvre
        try:
            reponse = _commande_instantanee([p], annoncer)
        except Exception as erreur:
            print("Étapes :", erreur)
            reponse = None
        if not reponse:
            if not faites:
                return None                       # rien n'est fait : Claude fait toute la demande
            reste = " puis ".join(parties[i:])
            return " ".join(faites) + f" Pour « {reste} », redis-le-moi seul."
        faites.append(reponse.strip())
        if confirmation_en_attente():          # une étape demande un « oui » : on s'arrête là
            break
    return " ".join(faites)


def _commande_instantanee(textes, annoncer=None):
    """
    textes   : les retranscriptions de la demande (Whisper et Vosk).
    annoncer : fonction appelée plus tard avec un texte à dire (minuteurs).
    Renvoie la réponse à dire, ou None si la demande doit aller à Claude.
    """
    repete = jarvis_comprendre.perroquet(textes)          # juste après « répète après moi »
    if repete:
        return repete
    if not confirmation_en_attente():
        # Règles permanentes, jeux, et demandes vues dans les rapports (1.74) : avant tout le reste, sinon
        # « remets ma playlist au début » partait en musique et « ne clique jamais dans… » en deux demandes
        for brut in textes:
            if not brut:
                continue
            t = _propre(brut)
            try:
                # 1.85 : les mêmes commandes, dans le même ordre, mais Jarvis retient laquelle a répondu (rapport complet)
                enfant_, invite_ = jarvis_enfant.actif(), jarvis_extras.invite()
                chaine = (
                    ("dors", lambda: __import__("jarvis_comprendre").dors(t)),                 # « mets-toi en pause » (2.04)
                    ("proche", lambda: __import__("jarvis_proche").suite(t)),                  # réponse à « tu veux X ou Y ? » (1.78)
                    ("liste_dictee", lambda: __import__("jarvis_liste_dictee").commande(t)),   # liste de courses dictée (1.86)
                    ("demandes1412", lambda: __import__("jarvis_demandes1412").commande(
                        t, lambda ph: _commande_instantanee([ph], annoncer), brut)),                 # Drive du 14/12 : secours, lecture...
                    ("titre", lambda: __import__("jarvis_personnalite").commande_titre(t)),   # « arrête de m'appeler monsieur » (Jarvis 2)
                    ("initiative", lambda: __import__("jarvis_initiative").commande(t)),      # « arrête tes propositions » (Jarvis 2)
                    ("ia_locale", lambda: __import__("jarvis_ia_locale").commande_tot(t)),     # guide, modèle local (1.86)
                    ("petites_reponses", lambda: __import__("jarvis_petites_reponses").commande(t)),   # bilan 01/12 (1.86)
                    ("dossier_rapports", lambda: __import__("jarvis_dossier_rapports").commande(t, enfant=enfant_, invite=invite_)),
                    ("veille", lambda: __import__("jarvis_veille").commande(t, enfant=enfant_, invite=invite_)),
                    ("nom_appel", lambda: __import__("jarvis_nom_appel").commande(t, enfant=enfant_, invite=invite_)),
                    ("boutons", lambda: __import__("jarvis_boutons").commande(t, enfant=enfant_, invite=invite_)),
                    ("recherche_web", lambda: __import__("jarvis_recherche_web").commande(t, enfant=enfant_)),
                    ("actualites", lambda: None if enfant_ else __import__("jarvis_actualites").commande(t)),   # « mets les infos » (07/12)
                    ("faits", lambda: __import__("jarvis_faits").commande(t)),                 # vrai sur Jarvis, sans IA (07/12)
                    ("routines_prog", lambda: __import__("jarvis_routines_prog").commande(t, enfant=enfant_, invite=invite_)),
                    ("routines", lambda: __import__("jarvis_routines").commande(
                        t, lambda ph: commande_instantanee([ph], annoncer), confirmation_en_attente, enfant=enfant_,
                        invite=invite_)),
                    ("regles", lambda: __import__("jarvis_regles").commande(t, demander_confirmation)),
                    ("regles_refus", lambda: __import__("jarvis_regles").refus_local(t)),
                    ("jeux", lambda: __import__("jarvis_jeux").commande(t)),
                    ("mode_jeu", lambda: __import__("jarvis_mode_jeu").commande(t)),            # mode jeu (2.04)
             ("telegram", lambda: __import__("jarvis_telegram_ui").commande(t)),      # « connecte Telegram » (2.05)
                    ("placement", lambda: __import__("jarvis_placement").commande(t)),          # « mets-toi en haut à droite » (05/12)
                    ("decisions", lambda: __import__("jarvis_decisions").commande(brut)),        # décisions et contradictions (1.82)
                    ("permissions", lambda: __import__("jarvis_permissions").commande(t, demander_confirmation)),
                    ("modules", lambda: __import__("jarvis_modules").commande(t, demander_confirmation)),
                    ("mission", lambda: __import__("jarvis_mission").commande(t, demander_confirmation)),
                    ("demandes207", lambda: __import__("jarvis_demandes207").commande(
                        t, lambda ph: _commande_instantanee([ph], annoncer))),                 # vues sur le Drive après la 2.06
                    ("demandes185", lambda: __import__("jarvis_demandes185").commande(
                        t, lambda ph: _commande_instantanee([ph], annoncer))),                 # variantes vues sur le Drive (1.85)
                    ("musique_locale", lambda: __import__("jarvis_musique_locale").commande(t, enfant=enfant_, invite=invite_)),
                    ("demandes", lambda: __import__("jarvis_demandes").commande(t)),
                    ("demandes175", lambda: __import__("jarvis_demandes175").commande(t, brut)),
                )
                reponse = None
                for nom_module, appel in chaine:
                    reponse = appel()
                    if reponse:
                        if not DERNIER_MODULE.get("nom"):
                            DERNIER_MODULE["nom"] = nom_module
                        break
            except Exception as erreur:
                print("Demandes (1.74/1.75) :", erreur)
                reponse = None
            if reponse:
                return reponse
    if not confirmation_en_attente():
        # Jarvis 2 : l'aiguilleur (action + objet) : « ferme l'Ordie », « met mon pc en veille », « ouvre ordinateur »
        # deviennent la commande connue (« éteins l'ordinateur »...), avec ses confirmations. Rien d'autre n'est touché.
        for brut in textes:
            canon = jarvis_aiguilleur.traduire(brut) if brut else None
            if canon:
                reponse = _commande_instantanee([canon], annoncer)
                if reponse:
                    DERNIER_MODULE["nom"] = "aiguilleur:" + (DERNIER_MODULE.get("nom") or "commandes")
                    return reponse
    if not confirmation_en_attente():
        # 1.80 : « ouvre YouTube et cherche des vidéos de chats », « ouvre une page Google avec . », « fais une recherche YouTube sur . » :
        # une seule demande (la page de résultats), pas deux étapes ni un nouveau document
        for brut in textes:
            if brut:
                reponse = jarvis_web.commande_recherche(_propre(brut))
                if reponse:
                    return reponse
    if not confirmation_en_attente() and any(deux_demandes(_propre(b)) for b in textes if b):
        return _plusieurs_etapes(textes, annoncer)
    if not confirmation_en_attente():
        # Apple TV d'abord : « mets YouTube sur l'Apple TV » ne doit pas partir en musique ou en recherche YouTube
        for brut in textes:
            if brut and jarvis_appletv._APPLE_TV.search(_propre(brut)):
                reponse = jarvis_appletv.commande(_propre(brut), enfant=jarvis_enfant.actif())
                if reponse:
                    return reponse
        reponse = (_ville_parmi(textes) or jarvis_famille.musique_parmi(textes) or jarvis_pratique.liste_parmi(textes)
                   or (jarvis_web.clic_parmi(textes) if any((jarvis_web._CLIC.match(_propre(x)) or jarvis_web._ORDINAL_SANS_CLIC.match(_propre(x)))
                                                     and not _MICRO_CHOISIR.search(_propre(x))   # « choisis un autre micro »
                                                     for x in textes if x)
                       else None))
        if reponse:
            return reponse
    for brut in textes:
        if not brut:
            continue
        t = _propre(brut)
        try:
            if confirmation_en_attente():
                reponse = _commande_alimentation(t)
                if reponse:
                    return reponse
            reponse = __import__("jarvis_chat").commande(t)    # « ouvre mes messages », « lis le message du créateur »
            if reponse:
                return reponse
            reponse = _commande_message_createur(t, brut)
            if reponse:
                return reponse
            ensemble = _informations_ensemble(t, brut)
            if ensemble:
                return ensemble
            reponse = jarvis_maj.rassurer(t)              # P2 : « ta mise à jour va couper mon jeu ? », « attends »
            if reponse:
                return reponse
            reponse = (__import__("jarvis_regles").commande(t, demander_confirmation)   # « ne clique jamais dans… » (1.74)
                       or __import__("jarvis_regles").refus_local(t)                  # une demande qu'une règle interdit
                       or __import__("jarvis_jeux").commande(t))                      # « oui, je prends le risque »
            if reponse:
                return reponse
            reponse = __import__("jarvis_sante_pc").commande(t)   # santé, vitesse, mémoire du PC et de Jarvis (1.74)
            if reponse:
                return reponse
            if re.search(r"\bquelle heure\b|^\W*(?:jarvis\W+)?(?:dis|donne|rappelle)[- ]moi l'heure\b|\bl'heure qu'il est\b", t) \
                    and not re.search(r"\b(à|au|aux|en)\s+\w", t):
                return _heure()
            if re.search(r"(?:^|\s)(?:et )?(?:quelle heure est[- ]il|il est quelle heure)\W*$", t) and len(t.split()) <= 25:
                return _heure()                    # « maintenant tu es connecté à Gemini, quelle heure est-il » : la fin compte
            reponse = jarvis_eventail.entre_deux_dates(t)   # deux dates dans la phrase : avant le calendrier, qui n'en voit qu'une
            if reponse:
                return reponse
            if re.search(r"\bvacances\b", t):          # « les vacances de Noël » : les vacances, pas le jour de Noël
                reponse = jarvis_infos.commande_vacances(t)
                if reponse:
                    return reponse
            reponse = jarvis_local.calendrier(t)         # « quelle est la date », « dans combien de jours Noël »...
            if reponse:
                return reponse
            reponse = jarvis_savoir.commande(t, brut)    # mois, saison, calculs de tête, « combien de X dans Y », capitales...
            if reponse:
                return reponse
            reponse = jarvis_eventail.commande(t, brut)  # pourcentages, tables, chiffres romains, départements, culture générale...
            if reponse:
                return reponse
            if re.search(r"\b(quel jour|quelle date|on est le combien|nous sommes le combien)\b", t) \
                    and not re.search(r"\b(sera|était|demain|hier)\b", t):
                if _question_date_seule(t) or re.search(r"\b(?:on est|nous sommes) le combien\b", t):
                    return _date()
                retenu = _jour_retenu(t)          # 2.16 : « quel jour j'ai natation ? » : la mémoire, pas la date
                if retenu:
                    return retenu
            for commande in (lambda: jarvis_mails.commande_suite_envoi(t, brut, demander_confirmation,   # mail en plusieurs fois
                                                                       enfant=jarvis_enfant.actif(),
                                                                       invite=jarvis_extras.invite()),
                             lambda: __import__("jarvis_complements").commande(t, brut, _commande_meteo),  # Windows Update, fichiers...
                             lambda: __import__("jarvis_disque").commande(t),   # avant les rappels (« préviens-moi »)
                             lambda: __import__("jarvis_demandes0412").commande(      # 2.04 : rapports du 04/12 (minuteur, alarmes...)
                                 t, relancer=lambda p: commande_instantanee([p], annoncer=annoncer)),
                             lambda: __import__("jarvis_box").commande(               # 2.04 : box de tous les opérateurs, test de débit
                                 t, annoncer, relancer=lambda p: commande_instantanee([p], annoncer=annoncer)),
                             lambda: __import__("jarvis_guide_ia").commande(t),   # « branche une IA gratuite » (1.78)
                             lambda: __import__("jarvis_ia_locale").commande(t),  # « installe une IA gratuite sur mon PC »
                             lambda: __import__("jarvis_logiciels").commande(t, demander_confirmation, annoncer),  # « installe VLC », « épelle chat » (1.76)
                             lambda: __import__("jarvis_cle_api").commande(t, demander_confirmation, annoncer),  # « configure ma clé API » (1.77)
                             lambda: __import__("jarvis_manque").commande(t, demander_confirmation, enfant=jarvis_enfant.actif(),
                                                                        invite=jarvis_extras.invite()),   # « qu'est-ce que j'ai manqué ? » (1.78)
                             lambda: __import__("jarvis_recherche_locale").commande(t, enfant=jarvis_enfant.actif(),
                                                                          invite=jarvis_extras.invite()),   # « as-tu un rappel pour le garage ? » (1.78)
                             lambda: __import__("jarvis_alertes").commande(t, enfant=jarvis_enfant.actif(),
                                                                         invite=jarvis_extras.invite()),   # « mes notifications » (1.82)
                             lambda: __import__("jarvis_documents").commande(t, demander_confirmation, enfant=jarvis_enfant.actif(),
                                                                          invite=jarvis_extras.invite()),   # « cherche dans mes documents » (1.82)
                             lambda: _commande_reglage_micro(t, annoncer),
                             lambda: commande_micro(t),
                             lambda: commande_choix_micro(t),
                             lambda: jarvis_famille.commande_reveil(t),
                             lambda: jarvis_reglages_ui.commande(t),
                             lambda: _commande_rapports(t),
                             lambda: _commande_nom_pc(brut),
                             lambda: _commande_premiers_pas(t),
                             lambda: _commande_agenda_relier(t),
                             lambda: _commande_mails_relier(t),
                             lambda: _commande_musique_en_cours(t),
                             lambda: jarvis_corrections.commande(t),
                             lambda: jarvis_sante.commande(t),
                             lambda: jarvis_accueil.reponse(t, brut, _commande_ville),
                             lambda: jarvis_pratique.commande_aide(t),
                             lambda: jarvis_enfant.commande(t),
                             lambda: jarvis_enfant.commande_web(t),
                             lambda: jarvis_tablette.commande(t, enfant=jarvis_enfant.actif(),
                                                              invite=jarvis_extras.invite()),
                             lambda: jarvis_profils.commande(t, demander_confirmation),
                             lambda: jarvis_locuteur.commande(t, demander_confirmation),
                             lambda: jarvis_famille.commande_fin_devoirs(t),
                             lambda: jarvis_famille.commande_classe(t),
                             lambda: jarvis_famille.commande_musique_profil(t),
                             lambda: jarvis_foyer.commande_message(t),
                             lambda: jarvis_foyer.commande_etoiles(t),
                             lambda: jarvis_foyer.commande_quiz(t),
                             lambda: jarvis_profils.refus(t),
                             lambda: jarvis_extras.commande_invite(t),
                             lambda: jarvis_extras.refus_invite(t),
                             lambda: __import__("jarvis_obsidian").commande(t, brut),   # notes dans un coffre Obsidian
                             lambda: jarvis_mails.commande_envoi(t, brut, demander_confirmation,
                                                                 enfant=jarvis_enfant.actif(),
                                                                 invite=jarvis_extras.invite()),
                             lambda: jarvis_mails.commande_marquer_lus(t, demander_confirmation,
                                                                       enfant=jarvis_enfant.actif(),
                                                                       invite=jarvis_extras.invite()),
                             lambda: jarvis_mails.commande(t, enfant=jarvis_enfant.actif()),
                             lambda: jarvis_appletv.commande(t, enfant=jarvis_enfant.actif()),
                             lambda: _commande_appareil_inconnu(t, teles_seulement=True),
                             lambda: jarvis_tele.commande(t, enfant=jarvis_enfant.actif()),
                             lambda: jarvis_vigilance.commande(t),
                             lambda: jarvis_maj.commande(t, demander_confirmation),
                             lambda: jarvis_extras.commande_cinema(t),
                             lambda: jarvis_extras.commande_couleur(t),
                             lambda: jarvis_extras.commande_heure_ailleurs(t),
                             lambda: jarvis_extras.commande_ferme_tout(t, demander_confirmation),
                             lambda: jarvis_extras.commande_dernier_telechargement(t),
                             lambda: jarvis_extras.commande_ou_jen_etais(t),
                             lambda: jarvis_extras.commande_etape(t),
                             lambda: jarvis_local.commande(t, brut),
                             lambda: jarvis_personnalite.commande(t),
                             lambda: jarvis_reglages.commande_mode_nuit(t),
                             lambda: jarvis_reglages.commande_pourquoi_silence(t),
                             lambda: jarvis_reglages.commande_voix(t),
                             lambda: jarvis_reglages.commande_luminosite(t),
                             lambda: jarvis_reglages.commande_bluetooth(t),
                             lambda: jarvis_pratique.commande_liste(t),
                             lambda: jarvis_infos.commande(t, enfant=jarvis_enfant.actif()),
                             lambda: jarvis_freebox.commande(t),
                             lambda: __import__("jarvis_imprimante3d").commande(t),     # 1.82 : imprimante 3D, ajouter une imprimante
                             lambda: __import__("jarvis_wifi").commande(t),             # 1.82 : à quel Wi-Fi est le PC
                             lambda: jarvis_imprimante.commande(t),
                             lambda: jarvis_ps5.commande(t, demander_confirmation, jarvis_enfant.actif()),
                             lambda: jarvis_agenda.commande(t),
                             lambda: _commande_memoire(brut),
                             lambda: jarvis_extras.commande_anniversaire(t, brut),
                             lambda: _commande_routine(t),
                             lambda: jarvis_ecran.lecture_directe(t),
                             lambda: _commande_dictee(t, brut),
                             lambda: _commande_alimentation(t),
                             lambda: jarvis_pratique.commande_raccourci(t),
                             lambda: jarvis_web.commande_lire_page(t),
                             lambda: jarvis_web.commande_recherche(t),
                             lambda: jarvis_pratique.commande_chrono(t),
                             lambda: _commande_correction_minuteur(t),
                             lambda: _commande_minuteurs_nommes(t),
                             lambda: _commande_rappel(t),
                             lambda: _commande_minuteur(t, annoncer),
                             lambda: jarvis_foyer.commande_ajout(t, _heure_fixe),
                             lambda: jarvis_foyer.commande_consulter(t),
                             lambda: jarvis_foyer.commande_annuler(t),
                             lambda: jarvis_pratique.commande_conversion(t),
                             lambda: jarvis_pratique.commande_calcul(t),
                             lambda: _commande_meteo(t, brut),
                             lambda: jarvis_pratique.commande_volume_appli(t),
                             lambda: _commande_volume(t),
                             lambda: jarvis_pratique.commande_avance(t),
                             lambda: jarvis_pratique.commande_theme(t),
                             lambda: _commande_lecture(t),
                             lambda: jarvis_web.commande_navigation(t),
                             lambda: _commande_fermer(t),
                             lambda: jarvis_fenetres.commande(t),
                             lambda: _commande_fermer_absent(t),
                             lambda: _commande_corbeille(t),
                             lambda: _commande_mode_avion(t),
                             lambda: jarvis_reglages.commande_wifi(t),
                             lambda: _commande_site(t),
                             lambda: _commande_musique(t),
                             lambda: _commande_ouvrir(t),
                             lambda: _commande_capture(t),
                             lambda: _commande_chercher_fichier(t),
                             lambda: _commande_verrouiller(t),
                             lambda: _commande_etat_pc(t),
                             lambda: _commande_notes(t, brut),
                             lambda: _commande_appareil_inconnu(t)):
                if _multi_ignorer(commande):        # 2.14 point 2 : texte libre, pas d'action dessus
                    continue
                reponse = commande()
                if reponse:
                    if not DERNIER_MODULE.get("nom"):
                        DERNIER_MODULE["nom"] = _nom_etape(commande)
                    return reponse
        except Exception as erreur:
            print("Commande instantanée impossible :", erreur)
            return None
    # demandes de tous les jours que Jarvis traite lui-même (et, sans Claude ni assistant, la conversation simple)
    try:
        reponse = jarvis_comprendre.repondre(textes, _propre, demander_confirmation)
        if reponse:
            if not DERNIER_MODULE.get("nom"):
                DERNIER_MODULE["nom"] = "comprendre"
            return reponse
    except Exception as erreur:
        print("Compréhension élargie impossible :", erreur)
    # une commande connue à un mot près (« monte le sang ») : « Tu voulais dire : monte le son ? », faite sur « oui »
    if not confirmation_en_attente():
        try:
            import jarvis_proche
            reponse = jarvis_proche.proposer(textes, demander_confirmation, commande_instantanee)
            if reponse:
                if not DERNIER_MODULE.get("nom"):
                    DERNIER_MODULE["nom"] = "proche"
                return reponse
        except Exception as erreur:
            print("Commande la plus proche impossible :", erreur)
    # 06/12/2026 : « Jarvis, Chrome. » : le nom d'une application ou d'un site connu, dit seul, et que rien d'autre n'a compris
    if not confirmation_en_attente():
        try:
            reponse = __import__("jarvis_demandes207").nom_seul(textes, lambda ph: _commande_instantanee([ph], annoncer))
            if reponse:
                DERNIER_MODULE["nom"] = "nom_seul"
                return reponse
        except Exception as erreur:
            print("Nom d'application seul :", erreur)
    # 08/12/2026 (bilan des conversations) : sans IA, un mot isolé que rien n'a compris (« caca », « Philips Philips »)
    # reçoit une réponse courte au lieu du long message sur Claude ou d'une recherche Google
    if not confirmation_en_attente():
        try:
            reponse = __import__("jarvis_faits").bruit(_propre(textes[0] if textes else ""))
            if reponse:
                DERNIER_MODULE["nom"] = "bruit_court"
                return reponse
        except Exception as erreur:
            print("Mot isolé :", erreur)
    # Jarvis installé sans Claude : une question qu'il ne sait pas traiter est proposée en recherche Google
    for brut in textes:
        if brut:
            try:
                reponse = jarvis_local.sans_claude(_propre(brut), brut, demander_confirmation, jarvis_web.ouvrir_devant)
            except Exception as erreur:
                print("Recherche sans Claude impossible :", erreur)
                reponse = None
            if reponse:
                return reponse
    return None
