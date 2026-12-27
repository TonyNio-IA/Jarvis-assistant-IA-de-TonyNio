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
from functools import lru_cache as _cache_motifs

# Réutiliser uniquement les motifs littéraux de ce module. Aucune phrase reçue en clé.
_motif_fixe = _cache_motifs(maxsize=199)(re.compile)
import subprocess
import threading
import time

import jarvis_quand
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
    if not code and (choix.get("a_confirmer") or (choix.get("country_code") or "").upper() not in ("FR", "BE", "CH", "LU", "MC", "CA", "RE", "GP", "MQ",
                                                                       "GF", "YT", "NC", "PF", "PM", "BL", "MF", "WF")):
        pays = ", ".join(x for x in (choix.get("admin1"), choix.get("country")) if x)
        demander_confirmation(lambda: _enregistrer_ville(choix))
        # 2.20 : la question dit aussi comment préciser, pour ne pas rester bloqué sur une ville mal entendue
        return (f"J'ai trouvé {choix['name']}" + (f", {pays}" if pays else "") + ". C'est bien ta ville ? Dis oui. "
                "Sinon, redis-la-moi avec son code postal, par exemple : ma ville est Bourret, 82700.")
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
    if not _motif_fixe(r"\b(météo|meteo|quel temps|temps qu'il fait|temps fait)\b").search(t):
        return None
    # Demande composée (« ouvre Chrome et cherche la météo ») : pour Claude
    if _motif_fixe(r"\b(ouvre|lance|cherche|recherche|site|page)\b").search(t):
        return None
    # 2.17 (corpus E) : « va sur Météo-France » : le site, pas la météo d'une ville nommée « météo france »
    if _motif_fixe(r"\b(?:va|vas|aller|allez) sur\b|\bm[ée]t[ée]o[- ]france\b").search(t):
        return None
    # Demandes plus fines (semaine, week-end, ce soir, un jour précis...) : jarvis_local._meteo, puis Claude
    if re.search(r"\b(semaine|week|weekend|soir|nuit|matin|midi|heures?|" + "|".join(JOURS) + r")\b", t):
        return None
    jour = 2 if _motif_fixe(r"après[- ]demain").search(t) else 1 if "demain" in t else 0
    ville = jarvis_comprendre._contexte_meteo(brut)[0] or None
    # 2.17 (corpus D) : « quel temps fait-il à Marseille » sans Internet ne répondait rien : le service qui situe les
    # villes ne répond pas (erreur) et la demande partait en silence. Quand personne d'autre ne peut répondre, Jarvis le
    # dit, sans rien inventer ; avec une IA branchée, comme avant, la demande lui revient.
    try:
        lieu = _lieu(ville)
    except Exception as erreur:
        print("Service des villes injoignable :", type(erreur).__name__, erreur)
        if jarvis_comprendre._sans_aide():
            return (f"Je ne peux pas donner la météo de {ville} : je n'arrive pas à joindre le service météo. "
                    "Internet ne répond pas, ou le service est en panne. Réessaie dans un moment.")
        raise
    if lieu is None:
        if ville and jarvis_comprendre._sans_aide():
            return (f"Je ne trouve pas de ville qui s'appelle « {ville} ». "
                    "Redis-moi son nom, ou ajoute son code postal.")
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


# 2.17 : « baisse la musique », « monte un peu la vidéo », « remonte le film à 40 % » = le son du PC
_MEDIA_VOLUME = re.compile(r"^\W*(?:jarvis\W+)?(?P<verbe>baisse|diminue|monte|augmente|remonte)[sz]?"
                           r"(?: un peu| encore| légèrement| legerement)? (?:la musique|la vidéo|la video|la chanson|le film)"
                           r"(?P<fin>(?: (?:à|a|de) \S+(?: pour ?cent| %)?)?)\W*$")


# 2.22 : « son » devant un nom (« son téléphone », « son père ») n'est pas le volume (rapports : volume mis à 1 %)
_SON_POSSESSIF = re.compile(r"(?<!\ble )(?<!\bdu )(?<!\bun )(?<!\bce )(?<!\bmon )(?<!\bton )(?<!\bau )\bson (?!(?:à|a|de|du|d'|au|aux|en|est|sur|trop|plus|"
                            r"moins|et|ou|pour|des|un|une|s'il|stp|svp|maintenant|encore|jusqu|pc|fort|moyen|minimum|maximum|max|min|bas|haut|tout|"
                            r"doucement|jarvis|merci|vite|actuel|général|là|ici|coupé|remis|beaucoup|légèrement|cinq|dix|quinze|vingt|trente|quarante|"
                            r"cinquante|soixante|quatre|cent|zéro|deux|trois|six|sept|huit|neuf|windows|youtube|chrome|spotify)\b)[a-zàâéèêîôûç]{3,}")


def _quantite_voix(t):
    """« augmente ta voix à 50 % » : « à 50 » (avant : perdu, la voix ne changeait que de 10)."""
    m = re.search(r"\bvoix\b\s+((?:à|a|de|au) .{1,25})$", t)
    return " " + re.sub(r"\s*%", " pour cent", m.group(1)).strip(" .!?") if m and re.search(r"\d|cent|dix|vingt|trente|quarante|cinquante|soixante|maximum|minimum|moitié", m.group(1)) else ""


def _commande_volume(t):
    if _SON_POSSESSIF.search(t) and not _motif_fixe(r"\b(volume|sourdine|muet)\b").search(t):
        return None
    t = jarvis_pratique.volume_pc(t) or t
    t, part = jarvis_pratique.part_volume(t)
    m = _PLUS_MOINS_FORT.match(t)              # « plus fort », « mets moins fort », « parle plus fort »
    if m:
        t = ("monte" if m.group(1) == "plus" else "baisse") + " le son"
    elif _motif_fixe(r"\b(?:le )?(?:son|volume) est trop fort\b").search(t):
        t = "baisse le son"
    # 2.17 (objectifs 11/12, audit) : « baisse la musique » ne faisait rien (2,3 s), « la musique est trop forte » ouvrait
    # même une recherche YouTube (mauvaise action). C'est le volume de ce qui joue : celui du PC.
    elif _motif_fixe(r"\b(?:la |ta |cette )?(?:musique|vidéo|video|chanson|film)\b.{0,22}\b(?:trop forte?|trop haute?)\b").search(t):
        t = "baisse le son"
    elif re.search(r"\b(?:la |ta |cette )?(?:musique|vidéo|video|chanson|film)\b.{0,22}\b(?:trop (?:faible|basse?|bas)|"
                   r"pas assez forte?)\b", t):
        t = "monte le son"
    elif _MEDIA_VOLUME.match(t):
        m = _MEDIA_VOLUME.match(t)
        verbe = {"remonte": "monte", "augmente": "monte", "diminue": "baisse"}.get(m.group("verbe"), m.group("verbe"))
        t = verbe + " le son" + m.group("fin")
    elif _motif_fixe(r"\b(?:son|volume)\b.*\b(?:trop (?:faible|bas)|pas assez fort)\b").search(t):
        t = "monte le son"
    # 2.17 (après le corpus C) : « pousse un peu le volume » (monter), « rends-moi le son » (remettre) partaient à l'IA
    elif _motif_fixe(r"^\W*(?:jarvis\W+)?(?:pousse|pousser|poussez)[- ]?(?:moi )?(?:un peu |encore )?(?:le |ce )(?:son|volume)\b").match(t):
        t = "monte le son"
    elif _motif_fixe(r"^\W*(?:jarvis\W+)?(?:rends|rendez|redonne|redonnez)[- ]?(?:moi |nous )?(?:le |du )?(?:son|volume)\W*$").match(t):
        t = "remets le son"
    # 08/12/2026 (demandé par TonyNio) : « la voix est trop basse », « monte ta voix », « ta voix est trop forte »
    # partaient à l'IA : c'est le volume auquel Jarvis parle.
    elif re.search(r"\b(?:la |ta |votre )?voix\b.{0,15}\b(?:trop (?:basse|faible|douce)|pas assez forte|(?:trop )?faible)\b"
                   r"|\b(?:monte|augmente|hausse)[sz]? (?:ta|la|votre) voix\b|\bparle(?:s|z)? (?:un peu )?plus haut\b", t):
        t = "monte le son" + _quantite_voix(t)
    elif re.search(r"\b(?:la |ta |votre )?voix\b.{0,15}\btrop (?:forte|haute)\b"
                   r"|\b(?:baisse|diminue)[sz]? (?:ta|la|votre) voix\b|\bparle(?:s|z)? (?:un peu )?moins haut\b", t):
        t = "baisse le son" + _quantite_voix(t)
    if not _motif_fixe(r"\b(son|volume|sourdine|muet)\b").search(t):
        return None
    if len(t.split()) > 16:          # une longue phrase mal entendue ne doit pas toucher au volume
        return None
    v = _volume()
    actuel = round(v.GetMasterVolumeLevelScalar() * 100)
    muet = bool(v.GetMute())
    if _motif_fixe(r"\b(remets|remet|réactive|rétablis|rallume)\b").search(t) and not (
            _nombre(t) is not None and _motif_fixe(r"\b(?:à|a|sur)\b").search(t)):
        _garder_volume(actuel, muet)
        v.SetMute(0, None)
        return f"Le son est remis, à {actuel} pour cent."
    if _motif_fixe(r"\b(coupe|couper|sourdine|muet|mute)\b").search(t):
        _garder_volume(actuel, muet)
        v.SetMute(1, None)
        return "Le son est coupé."
    nombre = _nombre(t)
    if _motif_fixe(r"\b(?:à fond|au maximum|au max|au plus fort)\b").search(t):
        nombre = 100
        # 2.23 (n° 209) : « baisse le son au maximum », « c'est au maximum, c'est trop fort » mettaient 100 % (l'inverse)
        if _motif_fixe(r"\b(?:baisse[rz]?|diminue[rz]?|moins fort|r[ée]duis)\b").search(t):
            nombre = 5
        elif _motif_fixe(r"\btrop fort\b").search(t):
            nombre = max(5, actuel - 20)
        elif not _motif_fixe(r"\b(?:mets?|mettre|mettez|monte[rz]?|augmente[rz]?|pousse[rz]?|r[èe]gle[rz]?|passe[rz]?)\b|^\W*(?:jarvis\W+)?(?:le )?(?:son|volume)\b").search(t) \
                or _motif_fixe(r"\b(?:est|sont|pourquoi|était|etait)\b").search(t):
            return f"Le volume est à {actuel} pour cent."
    elif _motif_fixe(r"\b(?:au minimum|au plus bas|tout bas)\b").search(t):
        nombre = 10
    if part:
        cible = jarvis_pratique.niveau_fraction(actuel, part)
    elif nombre is not None and _motif_fixe(r"\b(à|a|sur|au|tout)\b").search(t):
        cible = max(0, min(100, nombre))
    elif (nombre is not None and 0 < nombre <= 100 and _motif_fixe(r"\bde\s+\d").search(_chiffres_volume(t))
          and _motif_fixe(r"\b(monte|monter|augmente|augmenter|baisse|baisser|diminue|diminuer)\b").search(t)):
        # 2.14 : « monte le son de cinq » : de cinq (avant : toujours du pas de 10)
        plus = bool(_motif_fixe(r"\b(monte|monter|augmente|augmenter)\b").search(t))
        cible = max(0, min(100, actuel + (nombre if plus else -nombre)))
    elif _motif_fixe(r"\b(monte|monter|augmente|augmenter|plus fort)\b").search(t):
        cible = min(100, actuel + PAS_VOLUME)
    elif _motif_fixe(r"\b(baisse|baisser|diminue|diminuer|moins fort)\b").search(t):
        cible = max(0, actuel - PAS_VOLUME)
    elif (_motif_fixe(r"\b(quel|combien)\b").search(t) and _motif_fixe(r"\bvolume\b|\b(?:le|ton|mon|du) son\b").search(t)
          and not _motif_fixe(r"\b(temps|météo|meteo|température|pluie|vent)\b").search(t)):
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
    import jarvis_musique
    media = r"(musique|chanson|morceau|piste|titre|vidéo|video|lecture)"
    if _motif_fixe(r"\W*(?:jarvis\W+)?suivant\W*").fullmatch(t):          # un mot seul, pendant une musique ou une vidéo
        return jarvis_musique.sauter(_touche, 0xB0, "Suivant.")
    if _motif_fixe(r"\W*(?:jarvis\W+)?précédent\W*").fullmatch(t):
        return jarvis_musique.sauter(_touche, 0xB1, "Précédent.")
    # 2.17 : « passe à la musique d'après » lançait une recherche YouTube (« d'après » / « d'avant » non reconnus)
    if re.search(rf"\b(suivante?|prochaine?)\b|\b{media} d'après\b", t) and re.search(rf"\b{media}\b", t):
        return jarvis_musique.sauter(_touche, 0xB0, "Suivant.")
    if re.search(rf"\bprécédente?\b|\b{media} d'avant\b", t) and re.search(rf"\b{media}\b", t):
        return jarvis_musique.sauter(_touche, 0xB1, "Précédent.")
    # 07/12/2026 : la réponse dit ce qui a été fait (« arrête ma musique » répondait « Je l'ai lancé ») ;
    # « coupe la musique » partait à l'IA, qui échouait.
    # Le verbe et la musique doivent être proches : « Stop Jarvis, c'est la vidéo qui parle » n'est pas
    # « mets la vidéo en pause » (le verbe et « vidéo » sont séparés par toute une phrase).
    proche = r"(?:\s+\S+){0,2}?\s+"
    arret = re.search(rf"\b(pause|arrête|arrete|stoppe|stop|coupe|coupes|éteins)\b{proche}{media}\b", t) \
        or re.search(rf"\b{media}\b{proche}(en pause|sur pause)\b", t) \
        or _motif_fixe(r"^\W*(?:jarvis\W+)?(mets (en |sur )?pause|pause)\W*$").search(t)
    reprise = re.search(rf"\b(reprends|relance|remets)\b{proche}{media}\b", t) \
        or _motif_fixe(r"^\W*(?:jarvis\W+)?(lecture|reprends|reprends la lecture)\W*$").search(t)
    if arret or reprise:
        return jarvis_musique.appuyer(_touche, bool(arret))       # 2.23 (n° 24) : seulement si quelque chose joue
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


def _ajouter_rappel(quand, message, nom=None, repete=None, *, alarme=False, destination=None):
    for essai in range(2):
        try:
            return _ajouter_rappel_une_fois(quand, message, nom, repete, alarme, destination)
        except OSError as erreur:          # fichier occupé ou illisible : on réessaie une fois, puis on le dit
            if essai:
                raise RappelNonEnregistre(str(erreur)) from erreur
            time.sleep(1)


def _index_ajout(rappels, ancien):
    """Un seul candidat, encore à venir, même personne et contenu inchangé."""
    if not ancien or ancien.get("quand", 0) <= time.time():
        return None
    original = ancien.get("original") or {}
    if "cree_par" in original:
        if (original["cree_par"] != (_identite_rappel()[2] or "_")
                or original.get("demandeur") != _pour_qui() or jarvis_enfant.actif() or jarvis_extras.invite()):
            return None
        personne = original.get("pour")
    else:
        personne = _pour_qui()
    indices = [i for i, r in enumerate(rappels) if r.get("quand") == ancien["quand"]
               and r.get("message") == ancien["message"] and r.get("pour") == personne]
    if len(indices) != 1:
        return None
    original = ancien.get("original")
    if original is not None and rappels[indices[0]] != original:
        return None
    return indices[0]


def _ajouter_rappel_une_fois(quand, message, nom, repete, alarme=False, destination=None):
    with _verrou_rappels:
        rappels = _lire_rappels(strict=True)
        remplacement = getattr(_PROFONDEUR, "remplacement_rappel", None)
        rappel = {"quand": quand, "message": message, "debut": time.time()}
        personne = _pour_qui()
        if destination is not None:
            if destination["auteur"] != _identite_rappel() or jarvis_enfant.actif() or jarvis_extras.invite():
                raise RappelNonEnregistre("Changement de profil.")
            personne = destination["pour"]
            rappel["cree_par"] = destination["auteur"][2] or "_"
            rappel["demandeur"] = destination["auteur"][1]
            if personne is None:
                rappel["foyer"] = True
        if personne:
            rappel["pour"] = personne
        if nom:
            rappel["nom"] = nom
        if repete:
            rappel["repete"] = sorted(set(repete))
        if alarme:
            rappel["alarme"] = True
        if remplacement is None:
            pareil = [x for x in rappels if {k: v for k, v in x.items() if k != "debut"} == {k: v for k, v in rappel.items() if k != "debut"}]
            if pareil and not nom:                     # 2.23 (n° 14) : déjà noté ; un minuteur nommé reste libre
                rappels.remove(pareil[0])
            rappels.append(rappel)
        else:
            ancien, suivi = remplacement
            i = _index_ajout(rappels, ancien)
            if i is None or suivi != ancien:
                raise RappelNonEnregistre("Le rappel initial a changé ou est ambigu.")
            if "cree_par" in rappels[i] and destination is None:
                # Changer seulement l'heure conserve le destinataire, même pour le foyer entier.
                rappel.pop("pour", None)
                personne = rappels[i].get("pour")
            if rappels[i].get("pour") != personne:
                raise RappelNonEnregistre("Le rappel initial a changé ou est ambigu.")
            rappel = {**rappels[i], **rappel}
            rappels[i] = rappel
        _ecrire_rappels(rappels)
        _dernier_ajout.update(quand=quand, message=message, pose=time.time(), original=dict(rappel))
        # Une annulation sans cible ne vise que le tour qui vient de réussir.
        _derniere_locale["ajout_annulable"] = (_profil_ctx(), dict(_dernier_ajout))
        if remplacement is not None:
            _PROFONDEUR.correction_effectuee = True


def rappels_au_principal():
    """2.23 (n° 269) : les rappels posés avant le premier profil n'avaient pas de nom : lus, mais impossibles à annuler. Ils
    vont au profil principal. Appelé à la création du premier profil, et au démarrage si des profils existent déjà."""
    try:
        import jarvis_profils
        prenom = jarvis_profils.PRINCIPAL.get("prenom")
        if not prenom:
            return 0
        with _verrou_rappels:
            tous = _lire_rappels(strict=True)
            sans_nom = [r for r in tous if isinstance(r, dict) and not r.get("pour") and not r.get("foyer")]
            for r in sans_nom:
                r["pour"] = prenom
            if sans_nom:
                _ecrire_rappels(tous)
            return len(sans_nom)
    except Exception as erreur:
        print("Rappels sans nom :", type(erreur).__name__, erreur)
        return 0


_dernier_ajout = {"quand": None, "message": None, "pose": 0.0}


def _retirer_ajout(ancien):
    with _verrou_rappels:
        rappels = _lire_rappels(strict=True)
        i = _index_ajout(rappels, ancien)
        if i is None or ancien != _dernier_ajout:
            return False
        rappels.pop(i)
        _ecrire_rappels(rappels)
        return True


def _dernier_rappel_recent():
    """Le dernier RAPPEL (pas un minuteur) ajouté il y a moins de DUREE_CORRECTION secondes, ou None."""
    d = dict(_dernier_ajout)
    if not d["quand"] or not 0 <= time.time() - d["pose"] <= DUREE_CORRECTION:
        return None
    if _dernier_minuteur.get("quand") is not None and abs(_dernier_minuteur.get("quand", 0) - d["quand"]) < 0.01:
        return None                                  # c'était un minuteur : il a sa propre correction
    return d


def _corriger_rappel(corrige, annoncer=None):
    """Construire le rappel corrigé avant de remplacer l'ancien en une écriture."""
    d = _dernier_rappel_recent()
    if not d or getattr(_PROFONDEUR, "remplacement_rappel", None) is not None:
        return None
    _PROFONDEUR.remplacement_rappel = (d, _dernier_ajout)
    _PROFONDEUR.correction_effectuee = False
    try:
        reponse = commande_instantanee([corrige], annoncer)
        if _PROFONDEUR.correction_effectuee:
            return "D'accord, je corrige. " + str(reponse or "")
        return "Je n'ai pas pu corriger ce rappel."
    finally:
        _PROFONDEUR.remplacement_rappel = None
        _PROFONDEUR.correction_effectuee = False


_ANNULER_DERNIER = re.compile(r"^\W*(?:jarvis\W+)?(?:non\W+)?(?:annule(?:-le|-la)?|laisse tomber|oublie(?:-le|-la)?|"
                              r"supprime(?:-le|-la)?|efface(?:-le|-la)?)(?:\s+(?:ce|le|mon) rappel)?"
                              r"(?:\W+(?:s'il te pla[iî]t|finalement))?\W*$", re.I)


def _commande_annuler_dernier_rappel(t):
    """2.17 (objectif 3) : « annule » juste après avoir posé un rappel : ce rappel-là seulement."""
    if not _ANNULER_DERNIER.match(t):
        return None
    d = getattr(_PROFONDEUR, "annulable", None)
    if not d or not 0 <= time.time() - d["pose"] <= DUREE_CORRECTION:
        return None
    minuteur = _dernier_minuteur.get("original") == d["original"]
    if minuteur and _motif_fixe(r"\brappel\b").search(t):
        return None
    with _verrou_rappels:
        if not _retirer_ajout(d):
            return None
        _dernier_ajout.update(quand=None, message=None, pose=0.0)
        if minuteur:
            _dernier_minuteur.clear()
            _dernier_minuteur.update(pose=0.0)
            return "D'accord, j'annule ce minuteur."
    quoi = _motif_fixe(r"^Rappel\s*:\s*").sub("", str(d["message"] or "")).strip(" .")
    return f"D'accord, j'annule ce rappel{' : ' + quoi if quoi else ''}."


def prochain_rappel():
    """Le prochain minuteur ou rappel : (moment prévu, moment de création, message), ou None."""
    # Le bandeau n'est pas le mécanisme de déclenchement des alarmes.
    invite = jarvis_extras.invite()
    personne = None if invite else _pour_qui()
    maintenant = time.time()
    rappels = [r for r in _lire_rappels() if r.get("quand", 0) > maintenant
               and (not invite or r.get("nom") or str(r.get("message", "")).startswith("Le minuteur"))
               and (r.get("pour") == personne if jarvis_enfant.actif() else r.get("pour") in (None, personne))]      # 2.23 (n° 157) : pas ceux du parent
    if not rappels:
        return None
    r = min(rappels, key=lambda x: x["quand"])
    return r["quand"], r.get("debut", r["quand"] - 3600), ("Minuteur" if invite else r.get("message", ""))


def _anciens_rappels_sans_nom():
    import jarvis_profils
    if jarvis_profils._lire():
        rappels_au_principal()


annonceur = None                 # 2.23 : pour dire une phrase d'elle-même (fin d'une installation), réglé au démarrage


def _jour_manque(quand, maintenant):
    """« hier », « avant-hier », « lundi 21 décembre » ; rien si c'est aujourd'hui."""
    import datetime
    d, a = datetime.date.fromtimestamp(quand), datetime.date.fromtimestamp(maintenant)
    ecart = (a - d).days
    if ecart <= 0:
        return ""
    if ecart <= 2:
        return ("hier ", "avant-hier ")[ecart - 1]
    jours = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
    mois = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
    return f"le {jours[d.weekday()]} {'premier' if d.day == 1 else d.day} {mois[d.month - 1]} "


def demarrer_rappels(annoncer):
    """Surveille les rappels en arrière-plan et les fait dire par « annoncer »."""
    global annonceur
    annonceur = annoncer
    try:
        _anciens_rappels_sans_nom()
    except Exception as erreur:
        print("Rappels sans nom :", erreur)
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
                        if maintenant - r["quand"] > 3600 and (r.get("nom") or str(r.get("message", "")).startswith("Le minuteur")):
                            continue                         # 2.23 (n° 214) : un vieux minuteur ne sert plus à rien
                        annoncer(f"Tu avais un rappel prévu {_jour_manque(r['quand'], maintenant)}à {_heure_parlee(t.tm_hour, t.tm_min)}, "
                                 f"pendant que j'étais éteint. {_message_pour(r)}")
                    else:
                        annoncer(_message_pour(r))
            except Exception as erreur:
                print("Rappels :", erreur)
            time.sleep(2)
    threading.Thread(target=boucle, daemon=True).start()



def _intention_arret_minuteur(t):
    """Séparer le verbe de la cible. Une durée seule ne désigne pas un minuteur de façon sûre."""
    m = _motif_fixe(r"\b(?:minuteurs?|compte [àa] rebours)\b").search(t)
    if not m:
        return None
    avant, apres = t[:m.start()], t[m.end():]
    verbe = r"\b(?:d[ée]sactiv|annul|arr[êe]t|stopp|supprim|effac|enl[èe]v)(?:e|er|ez|es)\b"
    if not re.search(verbe, avant):
        return None
    # « rappelle-moi dans 10 minutes de désactiver le minuteur du riz » : c'est un rappel à créer, pas une annulation
    # (relecture de Claude Code : le candidat annulait le minuteur) ; de même une annulation remise à plus tard
    if _motif_fixe(r"\b(?:rappelle|rappelez|rappeler|pr[ée]viens|pr[ée]venez|r[ée]veille|pense|pensez|oublie|oubliez|dans|tout [àa] l'heure|plus tard)\b").search(avant):
        return None
    if _motif_fixe(r"\b(?:pourrais-je|puis-je|comment|pourquoi|sans|pas|jamais|surtout pas|ne|si|sais|expliquer|explique|voulais|hier)\b").search(t):
        return "aide"
    if _motif_fixe(r"\b(?:tous les|les|mes)\s*$").search(avant) and not apres.strip(" .?!,"):
        return "tous"
    return "un"


def _cible_arret_minuteur(t, liste):
    """Retourne une seule cible exacte, ou un motif sans écriture. Même décision sur PC et tablette."""
    if not liste:
        return None, "Aucun minuteur ne tourne en ce moment."
    fin = re.split(r"\b(?:minuteurs?|compte [àa] rebours)\b", t, maxsplit=1)[1].strip(" .?!,")
    fin = _motif_fixe(r"\s*(?:s'il (?:te|vous) pla[iî]t|stp|svp)$").sub("", fin).strip(" ,")
    fin = _motif_fixe(r"^(?:(?:du|des|pour les|pour le|pour la|de la|de|pour)\s+|de l'|d')").sub("", fin)
    matches = [r for r in liste if r.get("nom") and r["nom"].casefold() == fin.casefold()] if fin else liste
    if len(matches) == 1:
        return matches[0], None
    return None, "Quel minuteur veux-tu annuler ? " + ", ".join(r.get("nom") or "sans nom" for r in liste) + "."


def _arret_minuteur(t):
    mode = _intention_arret_minuteur(t)
    if not mode:
        return None
    if mode == "aide":
        return "Pour arrêter un minuteur, dis « annule le minuteur » suivi de son nom."
    with _verrou_rappels:
        tous = _lire_rappels(strict=True)
        personne = _pour_qui()
        liste = [r for r in tous if r.get("quand", 0) > time.time() and
                 r.get("pour") == personne and _categorie_rappel(r) == "minuteur"]
        if _pour_qui() != personne:
            return "Le profil a changé. Je n'ai rien annulé."
        if mode == "tous":
            if not liste:
                return "Aucun minuteur ne tourne en ce moment."
            _ecrire_rappels([r for r in tous if r not in liste])
            return f"J'ai annulé {len(liste)} minuteur{'s' if len(liste)>1 else ''}."
        cible, raison = _cible_arret_minuteur(t, liste)
        if raison:
            return raison
        _ecrire_rappels([r for r in tous if r is not cible])
        return "J'annule le minuteur" + (" " + cible["nom"] if cible.get("nom") else "") + "."

def _rappel_date(t):
    """2.23 : ce qu'a lu jarvis_quand si la demande est un rappel ou un réveil posé à un moment précis (pas « dans 20
    minutes », qui reste un minuteur), sinon None."""
    if not _motif_fixe(r"\b(?:rappelle|pr[ée]viens|r[ée]veille|rappelez|pr[ée]venez)[- ](?:moi|nous)\b|\b(?:rappel|r[ée]veil|alarme)\b").search(t) \
            or _motif_fixe(r"\bminuteur\b|compte à rebours").search(t):
        return None
    q = jarvis_quand.analyser(t, datetime.datetime.now())
    if q.erreur == "heure ?" or (q.moment is None and not q.erreur):
        return None
    if _motif_fixe(r"\b(?:dans|d'ici|sous)\b").search(t) and not q.erreur and not q.jours \
            and jarvis_quand.lire_seulement_duree(t):
        return None
    return q


def _commande_minuteur(t, annoncer):
    if not _motif_fixe(r"\b(minuteur|compte à rebours|rappelle|rappel|préviens|réveille)\b").search(t):
        return None
    # « un rappel à 13 h 56 » donne une heure, pas une durée : ce n'est pas un minuteur
    if _motif_fixe(r"\b(à|a)\s+(\d|\S+\s+heures?\b)").search(t) and not _motif_fixe(r"\bdans\b|\bminuteur\b|compte à rebours").search(t):
        return None
    if _motif_fixe(r"\bavant\b").search(t) and not _motif_fixe(r"\bdans\b|\bminuteur\b|compte à rebours").search(t):
        return None                              # « avant deux heures » n'est pas « dans deux heures »
    if _rappel_date(t):
        return None                              # 2.23 : « rappelle-moi dans deux jours à 10 heures » est un rappel
    duree = _duree(t)
    if duree is None or duree > 24 * 3600:
        return None
    nom = _nom_minuteur(t)
    m = _motif_fixe(r"\b(?:minutes?|secondes?|heures?)\s+(?:de |d'|que |qu')(.+)$").search(t)
    if not m:                # 2.17 : « rappelle-moi de sortir le plat dans 20 minutes » : la chose à faire est dite avant la durée
        m = _motif_fixe(r"\b(?:rappelle|rappelez|pr[ée]viens|pr[ée]venez)[- ](?:moi|nous) (?:de |d')(.+?),? dans \b").search(t)
    if m and _motif_fixe(r"\b(?:rappelle|rappelez|pr[ée]viens|pr[ée]venez)\b").search(t):
        m = None if m[1] in ("quart", "demie") else m
        nom = None        # 2.17 : « rappelle-moi dans 10 minutes de désactiver le minuteur du riz » est un rappel, pas un minuteur nommé
    dit = jarvis_quand.analyser(t).texte if not nom and not m and _motif_fixe(
        r"\b(?:rappelle|rappelez|pr[ée]viens|pr[ée]venez)[- ](?:moi|nous)\b|\brappel\b").search(t) else ""
    if nom:
        message = f"Le minuteur {nom} est terminé."
    elif len(dit) >= 3:                          # 2.23 : « dans une heure et quart de sortir le plat » perdait « sortir le plat »
        message = f"Rappel : {dit}."
    elif m:
        message = "Rappel : " + m.group(1).strip() + "."
    else:
        message = f"Le minuteur de {_duree_parlee(duree)} est terminé."
    quand = time.time() + duree
    try:
        _ajouter_rappel(quand, message, nom)
    except RappelNonEnregistre:
        return "Je n'ai pas pu enregistrer ce minuteur : le fichier des rappels est occupé. Redis-le-moi dans un instant."
    _dernier_minuteur.update(quand=quand, message=message, nom=nom, duree=duree, pose=time.time(), original=_dernier_ajout.get("original"))
    if nom:
        return f"C'est parti, minuteur {nom} pour {_duree_parlee(duree)}."
    return f"C'est noté, je te préviens dans {_duree_parlee(duree)}."


def _commande_correction_minuteur(t):
    """« non, je voulais dire 10 minutes », juste après « mets un minuteur de 5 minutes » : le minuteur est remplacé
    (l'ancien est retiré, jamais deux minuteurs). Seulement dans les deux minutes, et s'il y a une nouvelle durée."""
    avant = dict(_dernier_minuteur)
    if not avant.get("quand") or not 0 <= time.time() - avant.get("pose", 0) <= DUREE_CORRECTION or not _CORRECTION.match(t):
        return None
    if _motif_fixe(r"\b(?:rappel|alarme|r[ée]veil|r[ée]veille)\b|\b[àa]\s+\d").search(t):
        return None
    duree = _duree(t)
    if duree is None or duree > 24 * 3600 or duree == avant.get("duree"):
        return None
    ancienne, nom = avant["duree"], avant.get("nom")
    message = avant["message"]
    if message.startswith("Le minuteur de "):
        message = f"Le minuteur de {_duree_parlee(duree)} est terminé."
    quand = time.time() + duree
    if getattr(_PROFONDEUR, "remplacement_rappel", None) is not None:
        return None
    _PROFONDEUR.remplacement_rappel = (avant, _dernier_minuteur)
    try:
        _ajouter_rappel(quand, message, nom)
    except RappelNonEnregistre:
        return "Je n'ai pas pu corriger ce minuteur."
    finally:
        _PROFONDEUR.remplacement_rappel = None
        _PROFONDEUR.correction_effectuee = False
    _dernier_minuteur.update(quand=quand, message=message, duree=duree, pose=time.time(), original=_dernier_ajout.get("original"))
    return f"D'accord, je corrige : je te préviens dans {_duree_parlee(duree)}, au lieu de {_duree_parlee(ancienne)}."


def _commande_minuteurs_nommes(t):
    """« combien de temps pour les pâtes ? », « annule le minuteur du four », « où en sont les minuteurs ? »"""
    # 2.17 (objectif 3) : « combien de temps il reste ? » tout court, quand un minuteur tourne (sinon : rien ici)
    bref = re.match(r"^\W*(?:jarvis\W+)?(?:et |alors )?(?:combien de temps (?:il )?(?:me |nous )?reste(?:-t-il)?|"
                    r"il (?:me |nous )?reste combien(?: de temps)?|(?:ça|ca) reste combien(?: de temps)?|"
                    r"reste combien(?: de temps)?)\W*$", t)
    if not bref and not _motif_fixe(r"\bminuteurs?\b|\bcombien de temps (?:il reste |reste-t-il )?pour\b").search(t):
        return None
    personne = _pour_qui()
    if bref:
        if not any(r.get("pour") == personne and r.get("quand", 0) > time.time() and (r.get("nom") or str(r.get("message", "")).startswith("Le minuteur"))
                   for r in _lire_rappels()):
            return None
    if _duree(t) and not _motif_fixe(r"\b(annule|arrête|arrete|supprime|stoppe|enlève|combien|reste)\b").search(t):
        return None                             # « minuteur pâtes 10 minutes » : c'en est un nouveau
    with _verrou_rappels:
        rappels = [r for r in _lire_rappels() if r.get("pour") == personne and r.get("nom") and r["quand"] > time.time()]
        sans_nom = [r for r in _lire_rappels() if r.get("pour") == personne and not r.get("nom") and r["quand"] > time.time()
                    and str(r.get("message", "")).startswith("Le minuteur")]
    if not rappels:
        # « où en sont les minuteurs ? » sans minuteur nommé : on répond quand même, sans passer par Claude
        if _motif_fixe(r"\b(o[uù] en sont|combien|quels|il reste|reste-t-il)\b").search(t) and \
                not _motif_fixe(r"\b(annule|arrête|arrete|supprime|stoppe|enlève)\b").search(t):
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
    if _motif_fixe(r"\b(annule|arrête|arrete|supprime|stoppe|enlève)\b").search(t):
        # Toute suppression passe par la sélection exacte de _arret_minuteur.
        return None
    if r is not None:
        reste = int(r["quand"] - time.time())
        return f"Il reste {_duree_parlee(max(1, reste))} pour le minuteur {r['nom']}."
    if _motif_fixe(r"\b(o[uù] en sont|combien|quels|il reste|les minuteurs)\b").search(t):
        phrases = [f"{r['nom']}, encore {_duree_parlee(max(1, int(r['quand'] - time.time())))}"
                   for r in sorted(rappels, key=lambda x: x["quand"])]
        return "Minuteurs en cours : " + " ; ".join(phrases) + "."
    return None





def _categorie_rappel(r):
    message = str(r.get("message", ""))
    if r.get("nom") or message.startswith("Le minuteur"):
        return "minuteur"
    if r.get("alarme") is True or (message.startswith("Il est ") and message.endswith("c'est l'heure de te réveiller.")):
        return "alarme"
    return "rappel"


def _confirmer_annulation_incertaine(genre):
    """Une transcription douteuse ne désigne jamais une série ni un rappel partagé."""
    precision = f"Quel {genre} veux-tu annuler ? Je n’ai rien annulé."
    if genre not in ("minuteur", "rappel") or jarvis_enfant.actif() or jarvis_extras.invite():
        return precision
    identite = _identite_rappel()
    try:
        with _verrou_rappels:
            liste = [r for r in _lire_rappels(strict=True) if not r.get("foyer")
                     and r.get("pour") == identite[1] and r.get("quand", 0) > time.time()
                     and _categorie_rappel(r) == genre]
        if len(liste) != 1 or liste[0].get("repete") or _identite_rappel() != identite:
            return precision
        cible = dict(liste[0])
        ancien = dict(quand=cible["quand"], message=cible["message"], original=cible)
        heure = time.strftime("%H h %M", time.localtime(cible["quand"]))
    except Exception:
        return precision

    def confirmer():
        try:
            with _verrou_rappels:
                rappels = _lire_rappels(strict=True)
                i = _index_ajout(rappels, ancien)
                if (i is None or _identite_rappel() != identite or jarvis_enfant.actif() or jarvis_extras.invite()):
                    return "La cible ou le profil a changé. Je n’ai rien annulé."
                _ecrire_rappels(rappels[:i] + rappels[i+1:])
            return f"J’ai annulé le {genre} prévu à {heure}."
        except Exception:
            return "Je ne peux pas confirmer l’annulation."

    demander_confirmation(confirmer)
    return f"Veux-tu annuler le {genre} prévu à {heure} ? Dis oui pour confirmer."


def _annulation_ciblee(t):
    """Sélection stricte dans le profil courant. Jamais de repli sur toute la liste."""
    import math
    demande = _motif_fixe(r"[, ]+(?:s'il (?:te|vous) pla[iî]t|stp|svp)$").sub("", t.strip(" .?!,"))
    m = re.fullmatch(
        r"(?:jarvis[ ,]+)?(?:(?:tu peux|peux-tu|pourrais-tu|pouvez-vous) )?"
        r"(?:annul|supprim|effac|enl[èe]v|d[ée]sactiv)(?:e|er|ez)(?:-moi)? "
        r"(?:(?:tous |toutes )?(?:mes|les) |(?:mon|ma|le|la|ce|cette) |l')?"
        r"(?:(dernier|dernière|prochaine?) )?(rappel|alarme|réveil)(s)?"
        r"(?:(?: du | de la | de | des | d'| de l')(.+))?", demande)
    if not m:
        return "Je n'ai rien annulé. Précise le rappel ou l'alarme à supprimer."
    ordre, genre, pluriel, sujet = m.groups()
    partage = genre == "rappel" and sujet and re.fullmatch(
        r"(?:foyer|famille)(?: (?:de |pour |d')(.+))?", sujet)
    if partage:
        if pluriel or jarvis_enfant.actif() or jarvis_extras.invite():
            return "Je n’ai rien annulé. Seul l’adulte qui a créé le rappel partagé peut l’annuler."
        auteur = _identite_rappel()
        sujet = partage.group(1)
    genre = "rappel" if genre == "rappel" else "alarme"
    doute = "Précise lequel. Je n'ai rien annulé."
    if pluriel and (ordre or sujet or not _motif_fixe(r"\b(?:mes|les) (?:rappels|alarmes|réveils)$").search(demande)):
        return doute
    with _verrou_rappels:
        personne = _pour_qui()
        tous = _lire_rappels(strict=True)
        maintenant = time.time()
        def appartient(r):
            if partage:
                return (r.get("foyer") is True and not r.get("pour")
                        and r.get("cree_par") == (auteur[2] or "_") and r.get("demandeur") == personne)
            return not r.get("foyer") and r.get("pour") == personne

        candidats = [r for r in tous if appartient(r) and
                     r.get("quand", 0) > maintenant and _categorie_rappel(r) == genre]
        horaire = sujet and re.fullmatch(
            r"(\d{1,2}|[a-zéèû-]+(?: [a-zéèû-]+)?)\s*(?:h|heures?)( demain)?( matin)?", sujet)
        if horaire and not horaire[1].isdigit() and any(
                mot not in _VALEURS for mot in horaire[1].replace("-", " ").split()):
            return doute
        if horaire and (heure := _heure_fixe(sujet)) is not None:
            if partage or ordre or heure[1] or (horaire[3] and heure[0] >= 12):
                return doute
            date = datetime.date.today() + datetime.timedelta(days=1) if horaire[2] else None
            def correspond(r):
                instant = datetime.datetime.fromtimestamp(r["quand"])
                return (instant.hour, instant.minute) == heure and (not date or instant.date() == date)
            candidats = [r for r in candidats if correspond(r)]
            if any(r.get("repete") for r in candidats):
                return doute
        elif sujet:
            candidats = [r for r in candidats if _motif_fixe(r"^rappel\s*:\s*").sub("", str(r.get("message", "")).casefold()).strip(" .!?") == sujet.casefold()]
        if not candidats:
            return "Je ne trouve aucun rappel correspondant." if genre == "rappel" else "Je ne trouve aucune alarme correspondante."
        if ordre and len(candidats) > 1:
            dernier = ordre.startswith("derni")
            cle = "debut" if dernier else "quand"
            if any(type(r.get(cle)) not in (int, float) or not math.isfinite(r[cle]) for r in candidats):
                return doute
            cible = (max if dernier else min)(r[cle] for r in candidats)
            candidats = [r for r in candidats if r[cle] == cible]
        if partage and (jarvis_enfant.actif() or jarvis_extras.invite() or auteur != _identite_rappel()):
            return doute
        if (not pluriel and len(candidats) != 1) or _pour_qui() != personne:
            return doute
        ids = {id(r) for r in candidats}
        _ecrire_rappels([r for r in tous if id(r) not in ids])
        gardes = sum(1 for r in tous if id(r) not in ids and genre == "rappel" and pluriel and r.get("pour") in (None, personne) and _categorie_rappel(r) == "alarme")
        reste = "" if not gardes else " Ton réveil reste." if gardes == 1 else f" Tes {gardes} réveils restent."      # 2.23
        return f"J'ai annulé {len(candidats)} {genre}{'s' if len(candidats) > 1 else ''}.{reste}"


def _identite_rappel():
    # Le contexte de conversation et le destinataire du rappel évoluent séparément.
    import jarvis_profils
    return _profil_ctx(), _pour_qui(), jarvis_profils.auteur_memoire(jarvis_profils.actif())


def _demander_heure_rappel(t, destination=None):
    if jarvis_extras.invite():
        return jarvis_extras.REFUS_FOYER
    # Une annulation porte désormais sur la demande incomplète.
    _dernier_ajout.update(quand=None, message=None, pose=0.0)
    _derniere_locale["rappel_attendu"] = (_identite_rappel(), time.monotonic(), t, destination)
    return "À quelle heure veux-tu que je te le rappelle ?"


_JOUR_DIT = re.compile(r"\b(?:après[- ]demain|demain|ce soir|(?:le )?(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)(?: prochain)?(?: \d{1,2}\b)?|"
                       r"le (?:\d{1,2}|1er)(?= |$))(?: (?:janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre))?\b")


def _preciser_rappel(attente, textes):
    profil, debut, demande, destination = attente
    variantes = {_propre(t) for t in textes if t}
    if len(variantes) != 1:
        return
    heure = re.fullmatch(r"(?:jarvis,? )?(?:(?:à|a|vers|pour) )?((?:\d{1,2}\s*(?:h|heures?)"
                         r"(?:\s*\d{1,2}| (?:et quart|et demie|moins le quart))?|midi|minuit)"
                         r"(?: du (?:matin|soir))?)[ .!]*", variantes.pop())
    if not heure:
        return
    if profil != _identite_rappel() or not 0 <= time.monotonic() - debut <= 60:
        return False
    ajout = " à " + heure[1]
    jour = _JOUR_DIT.search(demande)
    pos = (jour or _motif_fixe(r"\b(?:rappelle|préviens)[- ]moi\b").search(demande)).end()
    complete = demande[:pos] + ajout + demande[pos:]
    if destination:
        complete = complete.replace("rappelle-moi", destination["prefixe"], 1)
        if _destination_foyer(complete)[1] != destination:
            return False
    return complete


def _destination_foyer(t):
    """Réutiliser le calcul des dates des rappels personnels, en conservant le destinataire."""
    m = _motif_fixe(r"^(?:jarvis,? )?rappelle(?:[- ]nous| (?:à|a) (?:toute la famille|la famille|tout le monde|tout le foyer|[a-zà-ÿ][a-zà-ÿ'-]*))(?= )").match(t)
    if not m or _motif_fixe(r"^(?:jarvis,? )?rappelle (?:à|a) (?:midi|minuit|\w+ heures?)\b").match(t):
        return t, None
    if jarvis_enfant.actif() or jarvis_extras.invite():
        return t, False
    cible = re.split(r"rappelle(?:[- ]| (?:à|a) )", m.group(), 1)[-1]
    cible = _motif_fixe(r"^(?:à|a) ").sub("", cible)
    nom = None
    if cible not in ("nous", "toute la famille", "la famille", "tout le monde", "tout le foyer"):
        import jarvis_foyer, jarvis_profils
        noms = [n for _, n, _ in jarvis_foyer._joueurs() if n and jarvis_profils._simple(n) == jarvis_profils._simple(cible)]
        if len(noms) != 1:
            return t, False
        nom = noms[0]
    return "rappelle-moi" + t[m.end():], {"pour": nom, "prefixe": m.group(), "auteur": _identite_rappel()}


def _commande_rappel(t):
    if not _motif_fixe(r"\b(rappelle|rappels?|préviens|réveille|reveille|réveil|alarmes?|minuteurs?)\b").search(t):
        return None
    t, destination = _destination_foyer(t)
    if destination is False:
        return "Je ne peux pas adresser ce rappel à ce profil. Je n’ai rien enregistré."
    invite = jarvis_extras.invite()
    # 2.17 : un invité garde les minuteurs, jamais les rappels ni les alarmes des membres du foyer
    prive = invite and bool(_motif_fixe(r"\b(?:rappels?|alarmes?|r[ée]veils?)\b").search(t))
    # Une suppression, même incomplète, ne doit pas créer une nouvelle échéance.
    if _motif_fixe(r"\b(?:annul|supprim|effac|enl[èe]v|d[ée]sactiv|arr[êe]t|stopp)(?:e|er|ez|es)\b.*\b(?:rappels?|minuteurs?|alarmes?|r[ée]veils?)\b").search(t) \
            and not _motif_fixe(r"\b(?:rappelle|préviens)[- ](?:moi|nous)\b").search(t):
        if prive:
            return jarvis_extras.REFUS_FOYER
        if destination:
            return "Je n’ai rien annulé. Précise le rappel à supprimer."
        return _annulation_ciblee(t)
    if _motif_fixe(r"\b(quels?|quelles?|liste|lis|dis-moi|ai-je|j'ai)\b.*\b(rappels?|rappelle|minuteurs?|alarmes?)\b").search(t) \
            and not _motif_fixe(r"\brappelle[- ]moi\b").search(t):
        if prive:
            return jarvis_extras.REFUS_FOYER
        personne = _pour_qui()
        alarmes = bool(_motif_fixe(r"\b(?:alarmes?|réveils?)\b").search(t))
        enfant = jarvis_profils.profil_enfant_actif()          # 2.23 (n° 172) : seulement les siens et ceux de toute la maison
        rappels = sorted((r for r in _lire_rappels() if (r.get("pour") in (None, personne)) and
                          (not enfant or r.get("pour") or r.get("foyer") or _categorie_rappel(r) == "minuteur") and
                          (not alarmes or _categorie_rappel(r) == "alarme") and
                          (not invite or _categorie_rappel(r) == "minuteur")), key=lambda r: r["quand"])
        if not rappels:
            if invite:
                return "Aucun minuteur ne tourne en ce moment."
            return "Tu n'as aucune alarme." if alarmes else "Tu n'as aucun rappel."
        phrases = []
        for r in rappels[:5]:
            q = time.localtime(r["quand"])
            jour = "" if q.tm_yday == time.localtime().tm_yday else "demain " \
                if q.tm_yday == time.localtime(time.time() + 86400).tm_yday else f"le {q.tm_mday} "
            if r.get("repete"):
                jour = _repetition_dite(r["repete"]) + " "
            phrases.append(f"{jour}à {_heure_parlee(q.tm_hour, q.tm_min)} : {r['message']}")
        nom = "minuteur" if invite else "alarme" if alarmes else "rappel"
        return f"Tu as {len(rappels)} {nom}{'s' if len(rappels) > 1 else ''}. " + " ".join(phrases)
    if not _motif_fixe(r"\b(rappelle|préviens|réveille|reveille|alarme|réveil|rappel)\b").search(t):
        return None
    lu = _rappel_date(t)                         # 2.23 : heure, date et répétition lues d'un seul coup
    if lu is None and _motif_fixe(r"\bdans\b").search(t) and not _motif_fixe(r"\b(à|a)\s+\d|\bheures?\b.*\bdans\b").search(t):
        return None                              # « un rappel dans 20 minutes » : c'est un minuteur
    if (_motif_fixe(r"^(?:jarvis,? )?(?:rappelle|préviens)[- ]moi (?:de |d')(?:ne pas )?\w+(?:er|ir|re|oir)\b").match(t)
            and not _motif_fixe(r"\b(?:demain|ce soir|matin|soir|aujourd'hui|midi|minuit|lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|chaque|tous|heures?|minutes?|secondes?)\b|\d").search(t)
            and _heure_fixe(t) is None and lu is None):
        return _demander_heure_rappel(t, destination)
    if _motif_fixe(r"\brappel pour (?:\d{1,2}|[a-zéèû-]+(?: [a-zéèû-]+)?)\s*(?:h|heures?)\b").search(t) and _heure_fixe(t):
        t = t.replace("rappel pour ", "rappel à ", 1)
    if (lu is None and _heure_fixe(t) is None and _motif_fixe(r"^(?:jarvis,? )?(?:rappelle|préviens)[- ]moi (?:de |d')").match(t)
            and _JOUR_DIT.search(t) and not _motif_fixe(r"\b(?:avant|quand|si|dans)\b").search(t)):
        return _demander_heure_rappel(t, destination)     # 2.23 : « rappelle-moi lundi d'appeler Paul » : l'heure manque
    if lu is None and not _motif_fixe(r"\b(à|a|demain|midi|minuit|ce soir)\b").search(t):
        return None
    # Isoler les indications temporelles du libellé et du type de demande.
    nature = _motif_fixe(r"\b(rappelle|préviens|rappel|réveille|reveille|alarme|réveil)\b").search(t)
    alarme = nature.group() in ("réveille", "reveille", "alarme", "réveil")
    t = _motif_fixe(r"\b(\d{1,2})h(\d{2})\b").sub(r"\1 h \2", t)
    if lu is not None and lu.erreur:
        return jarvis_extras.REFUS_FOYER if invite else lu.erreur      # heure ou date impossible, déjà passé : rien n'est posé
    heure = (lu.moment.hour, lu.moment.minute) if lu is not None else _heure_fixe(t)
    if heure is None:
        # 2.17 : « rappelle-moi demain d'appeler maman » (sans heure) partait à l'IA : Jarvis demande l'heure
        if _motif_fixe(r"\b(?:rappelle|préviens)[- ]moi\b").search(t) and _JOUR_DIT.search(t) \
                and not _motif_fixe(r"\bmoi (?:avant|quand|si|dès|lorsque|ce que|comment|pourquoi|qui|où)\b").search(t) and not _motif_fixe(r"\b(?:annule|supprime|efface|quels?|liste)\b").search(t):
            return _demander_heure_rappel(t, destination)
        return None
    if invite:
        return jarvis_extras.REFUS_FOYER
    h, m = heure
    if 0 < h < 12 and _motif_fixe(r"\b(?:demain soir|ce soir|chaque soir|tous les soirs)\b").search(t):
        h += 12
    jours, repete = _jours_du_rappel(t)
    decalage = 2 if _motif_fixe(r"après[- ]demain").search(t) else 1 if "demain" in t else 0
    maintenant = datetime.datetime.now()
    cible = maintenant.replace(hour=h, minute=m, second=0, microsecond=0) + datetime.timedelta(days=decalage)
    if cible <= maintenant:
        cible += datetime.timedelta(days=1)
        decalage = 1
    if jours:                                    # un jour de la semaine est dit : le prochain de ces jours
        apres = maintenant + datetime.timedelta(days=7) if _motif_fixe(r"\bprochain\b").search(t) and not repete \
            and maintenant.weekday() in jours else maintenant
        cible = datetime.datetime.fromtimestamp(_prochaine_fois(jours, h, m, apres.timestamp()))
        decalage = (cible.date() - maintenant.date()).days
    if lu is not None:
        cible, jours, repete = lu.moment, lu.jours, bool(lu.jours)
        decalage = (cible.date() - maintenant.date()).days
        h, m = cible.hour, cible.minute
    t = _QUAND_JOURS.sub(" ", t) if jours else t     # « tous les lundis » ne fait pas partie du texte du rappel
    t = _motif_fixe(r"\s+").sub(" ", t).strip()
    texte = None
    trouve = _motif_fixe(r"(?:rappelle|préviens)[- ]moi (?:de |d')(.+?)\s+(?:à|a|demain|après[- ]demain|ce soir)\b").search(t)
    if trouve:
        texte = trouve.group(1)
    else:
        # Le texte du rappel est ce qui suit « de » ou « d' », après l'heure
        # « 14 heures » en entier (sinon « 14 h » était reconnu au milieu et le rappel devenait « eures… »)
        # 2.17 : « 9h30 » (minutes collées) n'était pas reconnu : le rappel perdait son texte
        heure_dite = _motif_fixe(r"\d{1,2}\s?(?:heures?|h)(?:\d{1,2})?\b|\bheures?\b|\bmidi\b|\bminuit\b").search(t)
        if heure_dite:
            # ce qui suit l'heure, une fois retirés les minutes et « du matin », « de », « pour »...
            suite = t[heure_dite.end():].replace("-", " ").split()
            while suite and (suite[0].isdigit() or suite[0] in _VALEURS or suite[0] in ("et", "demie", "demi", "quart")):
                suite.pop(0)
            suite = _motif_fixe(r"^(du matin|du soir|de l'après[- ]midi|de la matinée|pile|précises?)\b\s*").sub("", " ".join(suite))
            suite = _motif_fixe(r"^(?:(?:après )?demain(?: matin| soir)?|ce soir|aujourd'hui)\b\s*").sub("", suite)
            suite = _motif_fixe(r"^(de |d'|que |qu'|pour |il faut |je dois )").sub("", suite).strip()
            if len(suite) >= 3:
                texte = suite
    if lu is not None:
        texte = lu.texte if len(lu.texte) >= 2 else None
    if destination and not texte:
        return "Que dois-je rappeler ? Je n’ai rien enregistré."
    if texte:
        message = "Rappel : " + texte.strip() + "."
    elif alarme:
        message = f"Il est {_heure_parlee(h, m)}, c'est l'heure de te réveiller."
    else:
        message = f"Il est {_heure_parlee(h, m)}, c'est l'heure de ton rappel."
    try:
        _ajouter_rappel(cible.timestamp(), message, repete=jours if repete else None, alarme=alarme, **({"destination": destination} if destination else {}))
    except RappelNonEnregistre:
        return "Je n'ai pas pu enregistrer ce rappel : le fichier des rappels est occupé. Redis-le-moi dans un instant."
    destinataire = ("à " + (destination["pour"] or "tout le foyer")) if destination else None
    annonce = "je le rappellerai " + destinataire if destinataire else "je te préviendrai"
    if repete:
        return f"C'est noté, {annonce} {_repetition_dite(jours)} à {_heure_parlee(h, m)}."
    if decalage > 2:
        jour = f"{JOURS[cible.weekday()]} {'1er' if cible.day == 1 else cible.day} "
        if cible.month != maintenant.month:
            jour += jarvis_quand.MOIS[cible.month - 1] + " " + (f"{cible.year} " if decalage > 330 else "")
    else:
        jour = ("demain " if decalage == 1 else "après-demain " if decalage == 2 else "")
    return f"C'est noté, {annonce} {jour}à {_heure_parlee(h, m)}."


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
        vise = jarvis_fenetres.programme_vise(choix[0]) or jarvis_fenetres.programme_vise(demande)
        if vise and _programme_en_route(vise):         # 2.23 (n° 300, 378) : en route, mais sans fenêtre à fermer
            return f"{choix[0]} n'a pas de fenêtre ouverte. Il tourne encore près de l'horloge : un clic droit sur son icône permet de le quitter."
        return f"{choix[0]} n'est pas ouvert, il n'y a rien à fermer."
    return None


def _programme_en_route(nom):
    """Vrai si un programme de ce nom (sans .exe) tourne."""
    try:
        import psutil
        return any((p.info["name"] or "").lower().removesuffix(".exe") == nom for p in psutil.process_iter(["name"]))
    except Exception:
        return False


_SANS_FENETRE_PROPRE = {"greenshot", "lightshot"}      # les relancer n'affiche qu'un message d'erreur en anglais (n° 378)


# 2.22 : surnoms courants d'un logiciel, si rien n'est installé sous le nom dit (rapport : « ouvre mon VS Code »)
_SURNOMS_LOGICIELS = {n: "visual studio code" for n in ("vs code", "vscode", "vs codes", "v s code", "visual code", "visuel studio code")}


_OUVRE_UN_SITE = re.compile(r"^\W*(?:jarvis\W+)?(?:ouvre|ouvrir|ouvres|lance|lancer)(?:[- ](?:moi|nous))?\s+(?:un|une|le|la)\s+"
                            r"(?:site|page)(?:\s+(?:web|internet))?(?:\s+pour\s+(?:nous|moi))?"
                            r"(?:\W+s'il (?:te|vous) pla[iî]t)?\W*$", re.I)


# 2.17 (objectif 4) : noms anglais écrits « à la française » par la transcription (« ouatsape », « spotifaille »,
# « crome », « steamme », « poweur point », « aoutlouk », « téléguerame », « mainecraft », « épique games »).
# Seulement en dernier recours (rien trouvé sous le nom entendu), et le résultat doit encore ressembler au nom ouvert.
_ANGLAIS_ENTENDU = (
    (r"^gougueul$", "google"), (r"^ou(?=[aeio])", "w"), (r"^aou", "ou"), (r"aille$", "y"), (r"a[iï]te$", "ite"),
    (r"iou", "u"), (r"^cr(?=[oa])", "chr"), (r"eur$", "er"), (r"ouk$", "ook"), (r"gue(?=r)", "g"),
    (r"aine", "ine"), (r"ique$", "ic"), (r"([bcdfgklmnprst])\1e$", r"\1"), (r"rde$", "rd"), (r"ame$", "am"),
    (r"^wh?ats?ap+e?$", "whatsapp"),
)


def _candidats_ambigus(demande, raccourcis, maxi=5):
    """2.17 (objectif 8) : les programmes du menu Démarrer dont le nom contient tous les mots demandés (mots entiers),
    ceux qui COMMENCENT par la demande d'abord. Seulement s'il y en a de 2 à maxi (1 : déjà ouvert plus haut ; plus :
    trop vague). Jamais pour un mot vide ou trop court."""
    mots = [m for m in demande.split() if len(m) >= 3]
    if not mots or not raccourcis:
        return []
    motif = [re.compile(r"(?<![a-z0-9])" + re.escape(m) + r"(?![a-z0-9])") for m in mots]
    trouves = [cle for cle in raccourcis if all(p.search(cle) for p in motif)]
    debut = [c for c in trouves if c.startswith(demande)]
    choisis = debut if 2 <= len(debut) <= maxi else trouves
    if not 2 <= len(choisis) <= maxi:
        return []
    vus, sortie = set(), []
    for cle in sorted(choisis, key=lambda c: (not c.startswith(demande), len(c), c)):
        nom = str(raccourcis[cle][0])
        if nom.lower() not in vus:
            vus.add(nom.lower())
            sortie.append(raccourcis[cle])
    return sortie if len(sortie) >= 2 else []


def _anglais_entendu(demande):
    mots = []
    for mot in demande.split():
        for motif, remplacement in _ANGLAIS_ENTENDU:
            mot = re.sub(motif, remplacement, mot)
        mots.append(mot)
    return " ".join(mots)


class TranscriptionIncertaine(str):
    """La suggestion ne vit que sur ce résultat audio, jamais sur une demande suivante."""
    def __new__(cls, texte, cible):
        obj = super().__new__(cls, texte)
        obj.cible = cible
        return obj


def garder_alternative(texte, vosk, parakeet):
    """Deux lectures strictement identiques permettent une question, jamais une exécution."""
    if not texte or not parakeet or not vosk:
        return texte
    def mots(s):
        return s.casefold().strip().rstrip(" .!?")
    commun = mots(parakeet)
    if commun != mots(vosk) or commun == mots(texte):
        return texte
    m = _motif_fixe(r"(?:ouvre|lance) ([a-z][a-z0-9-]{2,30})").fullmatch(commun)
    if not m or len(texte.split()) > 4 or re.search(
            r"\b(?:ne|n|non|pas|jamais|plus|aucun|sans|stop|annule|attends?|arr[êe]te|ferme|coupe|efface|supprime|"
            r"profil|compte|code|cl[ée]|passe|secret|adulte|enfant|oui|pourquoi|comment|si)\b", texte, re.I):
        return texte
    return TranscriptionIncertaine(texte, m[1])


_OUVRIR_HEURE = re.compile(
    r"(?:jarvis[ ,]+)?(?:ouvre[rz]?|ouvrir|lance[rz]?|d[ée]marre[rz]?)(?:[- ]moi)? "
    r"(?:l['’](?:appli(?:cation)?) |le logiciel )?(\d{1,2}|[a-zé]+) *(?:h|heures?)", re.I)


def _nom_entendu_comme_heure(phrase):
    """Phonétique de liaison très limitée. Une ressemblance ne donne jamais l'autorisation."""
    noms, exact = _noms_entendus_comme_heure(phrase)
    return next(iter(noms)) if len(noms) == 1 and not exact else None


def _noms_entendus_comme_heure(phrase):
    """(noms d'applications locales qui sonnent comme cette heure, nom d'une application qui s'appelle vraiment ainsi
    ou None). Sert aussi à ne jamais laisser la correction intégrée « dix heures → Deezer » choisir à la place de la
    personne quand plusieurs noms sont possibles, ou quand une application porte réellement ce nom."""
    m = _OUVRIR_HEURE.fullmatch(phrase.casefold().strip(" .?!"))
    if not m:
        return set(), None
    n = m[1]
    if n.isdigit():
        n = next((mot for mot, valeur in _VALEURS.items() if valeur == int(n)), "")
    if n not in _VALEURS or _VALEURS[n] > 23:
        return set(), None
    liaison = _motif_fixe(r"[xs]$").sub("z", n)
    def cle(mot):
        return _motif_fixe(r"eur$").sub("er", _motif_fixe("ee").sub("i", mot.casefold()))
    attendu = cle(liaison + "eur")
    noms, exact = set(), None
    for source in (_menu_demarrer(False), _store or {}):
        for nom in source or {}:
            if not isinstance(nom, str):
                continue
            if cle(nom) == attendu:
                noms.add(nom)
            if nom in (n+" heures", m[1]+"h", m[1]+" heures"):
                exact = nom
    return noms, exact


def _proposer_application(phrase):
    """Seulement une application identifiée sans ambiguïté dans le catalogue local."""
    if not isinstance(phrase, TranscriptionIncertaine) or confirmation_en_attente():
        return None
    if jarvis_enfant.actif() or jarvis_extras.invite() or _dictee_en_cours():
        return None
    import jarvis_mails, jarvis_protection_adulte
    profil = jarvis_mails.profil_actif()
    cible = phrase.cible
    heure = getattr(phrase, "heure_ambigue", False)
    if jarvis_protection_adulte.refus("ouvre " + cible):
        return None
    def retrouver(actualiser=False):
        choix = {tuple(source[cible]) for source in (_menu_demarrer(actualiser), _store or {}) if cible in source}
        if len(choix) != 1:
            return None
        nom, lien = choix.pop()
        if nom.casefold() == cible and lien and lien.lower().endswith(".lnk"):
            return nom, lien
    app = retrouver()
    if not app:
        return None
    def confirmer():
        if (profil != jarvis_mails.profil_actif() or jarvis_enfant.actif() or jarvis_extras.invite()
                or _dictee_en_cours() or jarvis_protection_adulte.refus('ouvre ' + cible) or app != retrouver(True)
                or (heure and _nom_entendu_comme_heure(phrase) != cible)):
            return "La situation a changé. Je n'ouvre rien."
        try:
            os.startfile(app[1])
        except OSError:
            return f"Je n'ai pas pu ouvrir {app[0]}."
        return f"J'ai demandé l'ouverture de {app[0]}."
    demander_confirmation(confirmer)
    DERNIER_MODULE["nom"] = "precision_programme"
    return f"J'ai peut-être mal entendu. Ouvrir {app[0]} ?"


def _reponse_programme(t):
    proposition = getattr(_PROFONDEUR, "programmes", None)
    if not proposition or getattr(_PROFONDEUR, "n", 0) != 1:
        return None
    import jarvis_demandes175 as choix
    profil, instant, demande, liste = proposition
    if (profil != _profil_ctx() or not 0 <= time.monotonic() - instant <= choix._DELAI_CHOIX
            or not _derniere_locale.get("texte") or confirmation_en_attente()
            or jarvis_enfant.actif() or jarvis_extras.invite() or choix._choix_fichier.get("liste")):
        return None
    s = choix._simple(t)
    rang = choix._RANGS.get(s) or choix._RANGS.get(_motif_fixe(r"^(?:le |la |numero )").sub("", s))
    if rang is None:
        rang = {"quatrieme": 4, "cinquieme": 5, "4": 4, "5": 5}.get(_motif_fixe(r"^(?:le |la |numero )").sub("", s))
    if rang == 99:
        rang = len(liste)
    if rang is None:
        m = _motif_fixe(r"(?:la version|l'edition|celui en version) (.+)").fullmatch(s)
        if not m:
            return None
        candidats = [i for i,(nom,_) in enumerate(liste,1)
                     if _cle_titre_jeu(nom).removeprefix(demande + " ") == m[1]]
        if len(candidats) != 1:
            return "Je n'identifie pas cette édition."
        rang = candidats[0]
    if not 1 <= rang <= len(liste):
        return "Ce numéro ne figure pas dans la liste."
    nom, chemin = liste[rang - 1]
    # Ne jamais transformer le nom du raccourci en une nouvelle instruction.
    catalogue = {**(_store or {}), **_menu_demarrer(True)}
    if (nom, chemin) not in catalogue.values():
        try:                                 # 2.17 (objectif 8) : un logiciel portable choisi parmi des homonymes passe
            import jarvis_portables          # par le même contrôle et la même confirmation qu'une demande directe
            portable = [(n, c) for n, c in jarvis_portables.trouver(demande) if c == chemin]
        except Exception:
            portable = []
        if portable:
            return _lancer_portable(*portable[0])
        return "La liste des programmes a changé. Je n'ouvre rien."
    try:
        os.startfile(chemin)
    except OSError:
        return f"Je n'ai pas pu ouvrir {nom}."
    return f"J'ai demandé l'ouverture de {nom}."


def _preciser_programme(demande, plusieurs):
    if getattr(_PROFONDEUR, "n", 0) == 1 and not jarvis_enfant.actif() and not jarvis_extras.invite():
        _derniere_locale["programmes"] = (_profil_ctx(), time.monotonic(), demande, tuple(plusieurs))
    noms = [n for n, _ in plusieurs]
    liste = ", ".join(noms[:-1]) + " et " + noms[-1]
    return jarvis_comprendre._tu(
        f"J'ai plusieurs programmes pour « {demande} » : {liste}. Lequel ? Dis par exemple : ouvre {noms[0]}.",
        f"J'ai plusieurs programmes pour « {demande} » : {liste}. Lequel ? Dites par exemple : ouvre {noms[0]}.")


# Les connecteurs résolvent le titre dans la bibliothèque demandée.
# Reconnaître un client ne garantit pas qu'on puisse y lancer un jeu.
_CLIENTS_JEU = {
    "Steam": ("steam",),
    "Epic Games": ("epic", "epic game", "epic games", "epic store", "epic games store",
                   "epic game store", "epic launcher", "epic games launcher", "epic game launcher"),
    "Ubisoft Connect": ("ubisoft", "ubisoft connect", "uplay"),
    "GOG Galaxy": ("gog", "gog galaxy"),
    "client Riot": ("riot", "riot client", "riot games"),
    "EA app": ("ea", "ea app", "origin"),
    "Battle.net": ("battle.net", "battle net", "battlenet"),
    "Xbox": ("xbox", "xbox app"),
}
_CLIENT_DIT = {alias: nom for nom, aliases in _CLIENTS_JEU.items() for alias in aliases}
_CLIENT_MOTIF = "|".join(re.escape(alias) for alias in _CLIENT_DIT)


# Uniquement la dernière transmission réussie pendant cette session. Un
# lancement demandé au client n'est pas une preuve que la partie a démarré.
_dernier_jeu_demande = None
_REPRISE_JEU = re.compile(
    r"^(?:jarvis[ ,]+)?(?:(?P<ordre>(?:(?:tu peux|peux-tu|pourrais-tu) )?"
    r"(?:r?ouvre|relance|lance|d[ée]marre|red[ée]marre)(?:r)?(?:[- ]moi)?) "
    r"|(?:quel (?:est|[ée]tait)|c'est quoi|rappelle-moi|dis-moi) )"
    r"(?:mon|le) dernier jeu(?: (?:auquel j'ai jou[ée]|que (?:j'ai|tu as) lanc[ée]))?"
    r"(?: (?:sur|avec|via|dans) (?P<client>" + _CLIENT_MOTIF + r"))?[ .?!]*$")


def _reprendre_jeu(t):
    m = _REPRISE_JEU.fullmatch(t)
    if not m:
        return None
    import jarvis_permissions
    session = jarvis_permissions.session_historique()
    dernier = _dernier_jeu_demande
    if not session:
        return "Je ne peux pas consulter les jeux récents avec ce profil."
    client = _CLIENT_DIT.get(m["client"])
    if not dernier or dernier[0] != session or (client and dernier[1][2] != client):
        return "Je ne connais pas le dernier jeu lancé ici. Quel est son titre ?"
    nom, cible, service = dernier[1]
    info = f"Le dernier jeu dont j'ai demandé le lancement ici est {nom} sur {service}."
    if not m["ordre"]:
        return info + " Je ne peux pas vérifier quelle partie a été jouée."

    def reprendre():
        if jarvis_permissions.session_historique() != session or dernier is not _dernier_jeu_demande:
            return "La session ou la demande a changé. Je ne lance rien."
        return _jeu_sur_client(nom, service, attendu=dernier)
    demander_confirmation(reprendre)
    return info + " Faut-il le relancer ?"


def _transmettre_jeu(jeu, confirme=False):
    global _dernier_jeu_demande
    import jarvis_permissions
    session = jarvis_permissions.session_historique()
    nom, cible, client = jeu
    if client == "Steam" and not confirme:                   # 2.23 (n° 385) : un « oui » avant de lancer un jeu Steam
        return __import__("jarvis_steam").proposer_lancement(nom, lambda: _transmettre_jeu(jeu, confirme=True))
    try:
        if client == "client Riot":
            subprocess.Popen(cible, creationflags=0x08000000)
        else:
            os.startfile(cible)
    except OSError:
        return f"Je n'ai pas pu transmettre la demande à {client}."
    if session and session == jarvis_permissions.session_historique():
        _dernier_jeu_demande = (session, tuple(jeu))
    return f"J'ai demandé à {client} de lancer {nom}."


def _cible_lanceur(client, actualiser=False):
    """Un raccourci local ou une application Windows au nom exact, jamais une recherche approximative."""
    noms = {_sans_accents(client)}
    if client == "EA app":
        noms.add("ea")
    elif client == "Battle.net":
        noms.add("battle net")
    raccourcis = _menu_demarrer(True) if actualiser else _menu_demarrer()
    for source in (raccourcis, _store or {}):
        cibles = set()
        for cle in noms:
            entree = source.get(cle)
            if not entree:
                continue
            nom, cible = entree
            if _sans_accents(nom) not in noms or not isinstance(cible, str):
                continue
            if source is raccourcis:
                if not (re.fullmatch(r"[a-z]:[\\/].+\.lnk", cible, re.I) and os.path.isfile(cible)):
                    continue
            elif not re.fullmatch(r"shell:AppsFolder\\[\w.-]+![\w.-]+", cible, re.I):
                continue
            cibles.add(cible)
        if cibles:
            return next(iter(cibles)) if len(cibles) == 1 else None
    return None


def _proposer_lanceur(client):
    """Ne pas confondre l'ouverture du lanceur avec le démarrage du jeu."""
    limite = f"Je ne peux pas vérifier les jeux installés dans {client}."
    if jarvis_enfant.actif() or jarvis_extras.invite():
        return "Je ne peux pas lancer ce jeu avec ce profil."
    cible = _cible_lanceur(client)
    if not cible:
        return limite + " Je n'ai pas identifié de lanceur unique sur ce PC."
    profil = _profil_ctx()
    debut = time.monotonic()

    def accord():
        if (profil != _profil_ctx() or jarvis_enfant.actif() or jarvis_extras.invite()
                or not 0 <= time.monotonic() - debut <= DELAI_CONFIRMATION):
            return "Cette demande n'est plus valable."
        try:
            if _cible_lanceur(client, actualiser=True) != cible:
                return "Le lanceur a changé. Je n'ai rien ouvert."
            os.startfile(cible)
        except OSError:
            return f"Je n'ai pas pu ouvrir {client}."
        return f"J'ai demandé l'ouverture de {client} uniquement."

    demander_confirmation(accord)
    return limite + f" Ouvrir seulement {client} ?"


def _jeu_steam_demande(t, invite, enfant):
    """2.23 (n° 385) : installer, mettre à jour ou désinstaller un jeu Steam, toujours après un « oui »."""
    if confirmation_en_attente():
        return None
    reponse = __import__("jarvis_steam").repondre(t, invite, enfant)
    if not reponse:
        return None
    if reponse[0] == "demander":
        demander_confirmation(reponse[1])
        return reponse[2]
    return reponse[1]


def _jeu_sur_client(titre, client, attendu=None):
    if client == "Steam":
        jeu = _jeu_steam(titre)
    elif client == "Epic Games":
        jeu = _jeu_epic(titre, exact=True)
    elif client == "client Riot":
        jeu = _jeu_riot(titre, exact=True)
    elif client in ("GOG Galaxy", "Ubisoft Connect"):
        jeu = _jeu_lanceurs(titre, client=client)
    else:
        return _proposer_lanceur(client)
    if not jeu:
        return f"Je ne trouve pas de jeu unique à ce nom dans {client}. Quel est son titre exact ?"
    if attendu:
        import jarvis_permissions
        if (attendu is not _dernier_jeu_demande or attendu[0] != jarvis_permissions.session_historique()
                or attendu[1] != (jeu[0], jeu[1], client)):
            return "La cible du jeu a changé. Je ne lance rien."
    return _transmettre_jeu((jeu[0], jeu[1], client), confirme=bool(attendu))     # « relance mon dernier jeu » : le oui est déjà donné


_ON_OUVRE = re.compile(r"\b(?:on|il|elle|ils|elles) (?:ouvre|lance)(?:nt)?\b")


_CHAINES_DITES = {"une": "TF1", "deux": "France 2", "trois": "France 3", "cinq": "France 5", "six": "M6"}


def _chaine_dite(texte):
    """2.23 (n° 179) : « mets la une » lançait une recherche YouTube de « une »."""
    m = re.match(r"^\W*(?:jarvis\W+)?(?:mets?|passe|zappe|va)(?:[- ]moi)?(?: sur)? (?:la )?(?:cha[iî]ne )?(?:la )?(une|deux|trois|cinq|six)(?: (?:[àa]|sur) la t[ée]l[ée](?:vision)?)?\W*$", str(texte or ""), re.I)
    return f"mets {_CHAINES_DITES[m[1].lower()]} à la télé" if m and re.search(r"\bla (?:cha[iî]ne )?(?:une|deux|trois|cinq|six)\b", texte, re.I) else texte


_NOM_NAVIGATEUR = {"chrome": "chrome", "edge": "msedge", "firefox": "firefox", "brave": "brave", "vivaldi": "vivaldi", "opera": "opera"}
_SITE_NAVIGATEUR = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:tu peux|peux-tu|vous pouvez|pouvez-vous) )?(?:ouvre[rsz]?|ouvrir|lance[rsz]?|va|vas|aller|affiche[rsz]?|mets)"
                              r"(?:[- ]moi)?(?: sur)? (?P<quoi>.{2,60}?) (?:dans|avec|sur) (?:google |microsoft |mozilla )?(?P<nav>chrome|edge|firefox|brave|vivaldi|op[ée]ra)"
                              r"(?: s'il (?:te|vous) pla[iî]t)?\W*$", re.I)


def _commande_site_navigateur(t):
    """« ouvre Wikipédia dans Chrome » : dans CE navigateur, pas dans celui de Windows ; absent, c'est dit (n° 312)."""
    m = _SITE_NAVIGATEUR.match(t.replace("’", "'"))
    connu = _site_connu(m["quoi"]) if m else None
    if not connu:
        return None
    programme = _NOM_NAVIGATEUR[_sans_accents(m["nav"].lower())]
    nom = jarvis_web.nom_navigateur(programme)
    if not jarvis_web.navigateur_installe(programme):
        return f"{nom} n'est pas installé sur ce PC."
    if not jarvis_web.lancer_navigateur(connu[1], programme=programme):
        return f"Je n'ai pas réussi à ouvrir {nom}."
    return f"J'ouvre le site {_de(connu[0])} dans {nom}."


def _nom_compose(nu):
    """Vrai si « nu » est le nom entier d'un logiciel installé, d'un logiciel connu ou d'un site connu, plus long que celui de
    Windows qu'il contient (« google earth », « smart documents pro », « google photos »)."""
    import jarvis_noms_logiciels as noms
    if len(nu.split()) < 2 or any(re.fullmatch(rf"(?:{motif})", nu, re.I) for motif, _, _ in APPLICATIONS):
        return False
    d = _cle_titre_jeu(nu)
    if not _site_connu(nu):
        dedans = next((motif for motif, _, _ in APPLICATIONS if re.search(rf"\b(?:{motif})\b", nu, re.I)), None)
        if dedans and all(x in noms.VAGUES for x in noms._mots(re.sub(rf"\b(?:{dedans})\b", " ", nu, flags=re.I))):
            return False                                 # « Google Chrome », « Microsoft Edge » : la même chose que Chrome, Edge
    if len(noms.par_les_mots(d, {**(_store or {}), **_menu_demarrer()})) >= 1 or _site_connu(nu):
        return True
    return bool(re.fullmatch(r"google (?!chrome\b)[\w-]+(?: pro)?", nu, re.I)) and not re.search(r"\b(?:stp|svp|merci|internet|web)\b", nu, re.I)


def _ouvrir_editeur_224(reste):
    """Le signe + fait partie du nom. Ne jamais passer par une correspondance approximative."""
    if "notepad" not in reste.lower() and "note pad" not in reste.lower():
        return None
    m = re.fullmatch(r"[\s,-]*(?:moi )?(?:le |mon |l'application |le logiciel |le programme )?"
                     r"note ?pad( *(?:\+ *\+|plus +plus))?(?:[, ]+(?:maintenant|tout de suite|s'il (?:te|vous) pla[iî]t))?[.?! ]*", reste, re.I)
    if not m:
        return None
    plus = bool(m[1])
    prog = "notepad++" if plus else "notepad"
    beau = "Notepad++" if plus else "Notepad"
    if plus:
        import jarvis_installation as inst
        if any(str(n).casefold() == "notepad++" for n in list(inst.EN_COURS.values())):
            return inst.attendre(prog) or "Notepad++ est encore en cours d'installation."
    options = []
    for catalogue in (_menu_demarrer(), _store or {}):
        for titre, chemin in catalogue.values():
            if str(titre).casefold() == prog and str(chemin).lower().endswith((".lnk", "\\" + prog + ".exe")):
                options.append(chemin)
    if plus:
        exe = jarvis_web._exe_installe(prog)
        if exe and os.path.basename(exe).casefold() == "notepad++.exe":
            options.append(exe)
        for cle in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            racine = os.environ.get(cle)
            if racine:
                for sous in (("Notepad++",), ("Programs", "Notepad++")):
                    lieu = os.path.join(racine, *sous, "notepad++.exe")
                    if os.path.isfile(lieu):
                        options.append(lieu)
    else:
        options.append(os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "notepad.exe"))
    for chemin in dict.fromkeys(options):
        try:
            os.startfile(chemin)
            return f"J'ouvre {beau}."
        except OSError:
            continue
    return f"Je n'arrive pas à ouvrir {beau} sur ce PC." if options else f"Je ne trouve pas {beau} sur ce PC."


def _commande_ouvrir(t, _relance=None):
    if len(t.split()) > 40 or (len(t.split()) >= 9 and _ON_OUVRE.search(t)):      # 2.22 : « au début on ouvre YouTube, tu vas… » raconte
        return None
    """_relance (2.17) : le nom anglais retrouvé, quand on réessaie après « ouatsape » → « watsap »."""
    # 05/12/2026 (rapport du PC 4f6d84) : « ouvre un site pour nous » partait vers l'IA, qui demandait quel site
    chaine = _motif_fixe(r"(?:jarvis\s+)?(?:ouvre|lance|affiche|montre)(?:[- ]moi)? (?:la )?cha[îi]ne you ?tube (?:de |d')(.{1,80})[.?!]?").fullmatch(t)
    if chaine and not jarvis_enfant.actif():
        auteur = chaine[1].strip(" .?!")
        if auteur and not _motif_fixe(r"\b(?:annule|non|pas|oublie|laisse tomber)\b").search(auteur):
            # Ne jamais substituer la page d'accueil ou choisir un homonyme au hasard.
            jarvis_web.ouvrir_devant("https://www.youtube.com/results?search_query=" +
                                     urllib.parse.quote(auteur, safe="") + "&sp=EgIQAg%253D%253D")
            return f"Je cherche les chaînes YouTube correspondant à « {auteur} ». Vérifie le nom dans les résultats."
    if _OUVRE_UN_SITE.match(t):
        t = "ouvre le navigateur"
    m = _motif_fixe(r"\b(ouvre|ouvrir|ouvres|lance|lancer|lances|démarre|démarrer)\b(.*)").search(t)
    if not m:
        # « lance » mal entendu (« lors / lorses l'application Riot Games ») ou verbe avalé (« l'application Deezer ») :
        # seulement si toute la demande tient en « l'application + 1 à 3 mots », sans rien qui ressemble à une remarque
        m = re.match(r"^\W*(?:jarvis\W+)?(lors|lorse|lorses|lorce|lorces|los|l'os|lanse|lanses)?\s*"
                     r"((?:l'application|l'appli|le logiciel|le programme)\s+[\w'.-]+(?:\s+[\w'.-]+){0,2})\W*$", t)
        if not m or re.search(r"\b(est|sont|a|ont|ne|n'|qui|que|qu'|se|s'|c'est|marche\w*|fonctionne\w*|bug\w*|plante\w*|"
                              r"rame\w*|ferme\w*|quitte\w*|pas|plus|comment|pourquoi)\b", m.group(2)):
            return None
    # Une question (« comment ouvrir les réglages ? ») n'est pas un ordre : on explique au lieu d'ouvrir
    if _motif_fixe(r"^\W*(?:jarvis\W+)?(?:comment|pourquoi|quand|où)\b").match(t[:m.start()] + (m.group(1) or "")):
        return "Pour ouvrir une application, dis par exemple : Jarvis, ouvre Chrome. Ça marche avec toutes les applications installées sur ton PC."
    reste = m.group(2)
    if "notepad" in reste or "note pad" in reste:
        editeur = _ouvrir_editeur_224(reste)
        if editeur:
            return editeur
    if re.fullmatch(r"\s*(?:juste|seulement)\s+(?:l'appli(?:cation)?|le logiciel|le programme)\s+discord\W*", reste):
        reste = " l'application discord"
    plateforme = re.fullmatch(
        r"(?:jarvis[ ,]+)?(?:(?:est-ce que )?(?:tu peux|peux-tu|pourrais-tu|vous pouvez|pouvez-vous) )?"
        r"(?:ouvre[rs]?|ouvrir|lance[rs]?|démarrer?)(?:[- ]moi)? (?:le jeu |mon jeu )?(.{1,100}?) "
        r"(?:sur|avec|via|dans) (" + _CLIENT_MOTIF + r")(?: s'il (?:te|vous) plaît)?\s*[.?!]*", t)
    if plateforme:
        if jarvis_enfant.actif() or jarvis_extras.invite():
            return "Je ne peux pas lancer ce jeu avec ce profil."
        titre, service = plateforme.groups()
        if _motif_fixe(r"\b(?:non|annule|pas|oublie|puis|finalement)\b").search(titre):
            return "Quel jeu faut-il lancer ?"
        return _jeu_sur_client(titre, _CLIENT_DIT[service])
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
    if _motif_fixe(r"^\s*(?:moi )?(?:ton|votre) (?:dossier|r[ée]pertoire)(?: d'installation)?\W*$").match(reste):
        os.startfile(os.path.dirname(os.path.abspath(__file__)))
        return "J'ouvre mon dossier."
    # 12/12/2026 (Drive) : sauf si tout le reste est le nom d'une application connue (« Liaison avec le téléphone »)
    nom_seul = _motif_fixe(r"^\s*(?:le |la |les |l'|mon |ma |mes )").sub("", reste.strip(" .!?,"))
    entier = any(re.fullmatch(rf"(?:{motif})", nom_seul) for motif, _, _ in APPLICATIONS)
    if not entier and (_motif_fixe(r"\b(et|puis|pour|avec|sur|dans)\b").search(reste)
                       or _motif_fixe(r"\b(et|puis|ferme\w*|quitte\w*)\b").search(t[:m.start()])):
        return None
    if re.fullmatch(r"\s*(?:-?moi )?(?:(?:le|mon) )?navigateur(?: internet| web)?(?: par d[eé]faut)?[.!? ]*", reste):
        return _ouvrir_navigateur(NAVIGATEUR, "le navigateur")
    if re.fullmatch(r"\s*(?:-?moi )?(?:(?:le|mon) )?mozilla(?: firefox)?[.!? ]*", reste):
        return _ouvrir_navigateur("firefox", "Firefox")
    # 2.23 (n° 372, 382) : un mot de Windows AU MILIEU d'un autre nom (« Google Earth », « Desktop Image Resizer ») ne le désigne pas
    import jarvis_noms_logiciels
    nu = jarvis_noms_logiciels.nom_seul(reste)
    compose = _nom_compose(nu)
    for motif, cible, nom in APPLICATIONS:
        if re.search(rf"\b(?:{motif})\b", reste) and not (compose and not re.fullmatch(rf"(?:{motif})", nu, re.I)):
            # « Opera GX » n'est pas « Opera » : on le cherche parmi les programmes installés
            if cible == "opera" and _motif_fixe(r"\bg\.? ?x\b").search(reste):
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
            if cible is None or cible == "explorer" or (isinstance(cible, str)
                    and os.path.normcase(cible).startswith(os.path.normcase(DOSSIER_PERSO + os.sep))):
                from jarvis_permissions import refus_documents_windows
                refus = refus_documents_windows()
                if refus:
                    return refus
            if cible is None:                             # le Bureau : là où Windows le range (parfois dans OneDrive)
                cible = _dossier_bureau()
            if cible == "mswindowsmusic:" and not __import__("jarvis_langage").existe(cible):
                return f"Je ne trouve pas {nom} sur ce PC : cette application n'est pas installée."
            os.startfile(cible)
            return f"J'ouvre {nom}."
    # Sinon, une application du menu Démarrer qui porte ce nom
    demande = _cle_titre_jeu(_motif_fixe(r"\b(le|la|les|l'|mon|ma|mes|un|une|moi|logiciel|application|appli|programme|dossier|onglet|jeu)\b").sub(                                  " ", reste))
    if len(demande) >= 2:
        if _motif_fixe(r"\bportables?\b").search(demande):            # 2.17 (objectif 8) : « ouvre X portable » : le portable d'abord
            portable = _ouvrir_portable(demande)
            if portable:
                return portable
        raccourcis = _menu_demarrer()
        # Le catalogue Windows est préchargé. Ne jamais bloquer la voix sur PowerShell
        # pour départager un raccourci et une application déjà connue de Windows.
        catalogue = _store or {}
        if demande not in raccourcis and demande not in catalogue:
            court = re.sub(r"(?: (?:tout de suite|maintenant|immediatement|de suite|svp|stp|vite))+$", "", demande)
            if court != demande and (court in raccourcis or court in catalogue or court in jarvis_noms_logiciels._VARIANTES_224):
                demande = court
        if demande in _SURNOMS_LOGICIELS and not (raccourcis.get(demande) or catalogue.get(demande)):
            demande = _SURNOMS_LOGICIELS[demande]
        choix = raccourcis.get(demande) or catalogue.get(demande)
        exact = choix is not None
        if not exact and len(demande) >= 3:              # 2.23 (n° 383) : tous les mots dits, où qu'ils soient dans le nom
            seuls = jarvis_noms_logiciels.par_les_mots(demande, {**catalogue, **raccourcis})
            if len(seuls) == 1:
                choix = raccourcis.get(seuls[0]) or catalogue.get(seuls[0])
                exact = True
        if not exact and len(demande) >= 3:
            editions = {cle: infos for source in (catalogue, raccourcis)
                        for cle, infos in source.items() if cle.startswith(demande + " ")}
            editions = {cle: editions[cle] for cle in jarvis_noms_logiciels.sans_variantes(editions)}
            if 2 <= len(editions) <= 5:
                return _preciser_programme(demande, list(editions.values()))
            if len(editions) > 5:
                return "Trop de programmes correspondent. Quelle édition faut-il ouvrir ?"
        if choix is None and len(demande) >= 3:
            # 2.23 (n° 70, 276) : relire le menu Démarrer AVANT de chercher un nom ressemblant : un logiciel installé à
            # l'instant (« LibreOffice ») passait après son voisin déjà connu (« LibreWolf »)
            raccourcis = _menu_demarrer(True)
            choix = raccourcis.get(demande)
            if choix is None:
                seuls = jarvis_noms_logiciels.par_les_mots(demande, raccourcis)
                if len(seuls) == 1:
                    choix = raccourcis[seuls[0]]
                elif 2 <= len(seuls) <= 5:
                    return _preciser_programme(demande, [raccourcis[x] for x in seuls])
            exact = choix is not None
        if choix is None and demande in jarvis_noms_logiciels._VARIANTES_224:
            cible, plus = jarvis_noms_logiciels.titre_entendu(demande, catalogue, raccourcis)
            if plus:
                return _preciser_programme(demande, plus)
            if cible:
                choix = raccourcis.get(cible) or catalogue.get(cible)
                exact = choix is not None
        if choix is None and len(demande) >= 5:
            plus = jarvis_noms_logiciels.voisins_ambigus(demande, {**catalogue, **raccourcis})
            if plus:
                return _preciser_programme(demande, plus)
        if choix is None:
            # une application déjà ouverte par le passé, même si son nom est mal entendu
            # 2.17 (objectif 8) : seuil 0,7 (et non 0,6, celui des fenêtres) : « ouvre kalimux » ouvrait Imou (0,67)
            choix = jarvis_fenetres.meilleur(demande, [((nom, infos["chemin"]), [nom])
                                                       for nom, infos in applications_connues().items()
                                                       if jarvis_noms_logiciels.convient(demande, nom)
                                                       and os.path.exists(infos["chemin"])], seuil=0.5)
        if choix is None and len(demande) >= 3:
            proches = difflib.get_close_matches(demande, list(raccourcis), 1, cutoff=0.82)
            choix = raccourcis[proches[0]] if proches and jarvis_noms_logiciels.convient(demande, proches[0]) else None
        if choix is None and len(demande) >= 3:
            choix = _apparier(demande, raccourcis)           # lettres séparées, début du nom, mal entendu à l'oreille
        if choix is None and len(demande) >= 3:
            choix = _apparier(demande, _menu_demarrer())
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
        if choix is None:                                    # 2.17 (objectif 8) : rien d'installé à ce nom : un logiciel portable ?
            portable = _ouvrir_portable(demande)
            if portable:
                return portable
        if choix is None:
            # Résoudre sans effet avant de lancer. Un ordre de parcours ne définit
            # jamais la préférence du joueur quand le titre existe sur plusieurs clients.
            jeux = _jeux_registre(demande)
            jeux.extend((*jeu, "Epic Games") for jeu in _jeux_epic(demande))
            riot = _jeu_riot(demande)
            if riot:
                jeux.append((*riot, "client Riot"))
            # Steam peut être le seul client installé, même sans le mot « jeu ».
            jeux.extend((*jeu, "Steam") for jeu in _jeux_steam(demande))
            if jeux:
                if jarvis_enfant.actif() or jarvis_extras.invite():
                    return "Je ne peux pas lancer ce jeu avec ce profil."
                if len(jeux) > 1:
                    clients = sorted({j[2] for j in jeux})
                    if len(clients) == 1:
                        return f"Plusieurs installations dans {clients[0]}. Peux-tu préciser l'édition ?"
                    return "Sur quelle plateforme ? " + " ou ".join(clients) + " ?"
                return _transmettre_jeu(jeux[0])
        if choix and not exact:
            # 14/12/2026 : « les impôts » ouvrait une application au nom voisin (Imou) au lieu du site connu
            site_ = _site_connu(demande)
            voisin = " ".join(_motif_fixe(r"[^a-z0-9]+").sub(" ", _sans_accents(str(choix[0])).lower()).split())
            if site_ and demande not in voisin and voisin not in demande:
                choix = None
            # 2.17 : sur un nom anglais retrouvé (« crome » → « chrome »), on n'ouvre que ce qui lui ressemble vraiment
            if choix and _relance:
                serre = lambda x: _motif_fixe(r"[^a-z0-9]").sub("", x)
                if not (serre(demande) in serre(voisin)
                        or difflib.SequenceMatcher(None, serre(demande), serre(voisin)).ratio() >= 0.8):
                    choix = None
        if choix:
            try:                                             # 2.23 : le nom dit est celui d'un logiciel en train de s'installer
                _inst = __import__("jarvis_installation")
                if any(str(n).lower() in reste.lower() and str(n).lower() != str(choix[0]).lower() for n in _inst.EN_COURS.values()):
                    attente = _inst.attendre(demande)
                    if attente:
                        return attente
            except Exception:
                pass
        if choix:
            nom, chemin = choix
            if _sans_accents(str(nom).lower()) in _SANS_FENETRE_PROPRE and _programme_en_route(_sans_accents(str(nom).lower())):
                return f"{nom} est déjà en route, près de l'horloge."
            jeu_steam = __import__("jarvis_steam").raccourci_steam(chemin)      # 2.23 (n° 385) : le raccourci d'un jeu Steam
            if jeu_steam:
                if jarvis_enfant.actif() or jarvis_extras.invite():
                    return "Je ne peux pas lancer ce jeu avec ce profil."
                return _transmettre_jeu((nom, "steam://rungameid/" + jeu_steam, "Steam"))
            os.startfile(chemin)
            _apprendre(nom, chemin)
            return f"J'ouvre {nom}."
        connu = _site_connu(demande)                         # pas d'application de ce nom : un site connu ?
        if connu:
            jarvis_web.ouvrir_devant(connu[1])
            if connu[0] in ("Spotify", "Deezer") or _motif_fixe(r"\b(?:application|appli|logiciel|programme)\b").search(reste):
                return f"{connu[0]} n'est pas installé sur ce PC : j'ouvre son site."
            return f"J'ouvre le site {_de(connu[0])}."
        # 2.17 (objectif 4) : un nom anglais écrit à la française (« spotifaille », « aoutlouk ») : un seul nouvel essai
        if not _relance:
            alt = _anglais_entendu(demande)
            if alt and alt != demande:
                debut = m.start(2) if m.lastindex and m.lastindex >= 2 else 0
                r = _commande_ouvrir(t[:debut] + " " + alt, _relance=alt)
                if r and not str(r).startswith("Je ne trouve pas"):
                    return r
        elif _relance:
            return None                                      # le nouvel essai n'a rien donné : la phrase d'origine conclut
        try:                                             # 2.23 : ce logiciel est justement en train de s'installer
            attente = __import__("jarvis_installation").attendre(demande)
        except Exception:
            attente = None
        if attente:
            return attente
        try:                                             # posé par Windows sans raccourci (Rufus) : ouvert par son fichier
            seul = __import__("jarvis_installation").portable(demande)
            if seul:
                os.startfile(seul)
                return f"J'ouvre {demande.strip().capitalize()}."
        except OSError as erreur:
            print("Logiciel sans raccourci :", type(erreur).__name__)
        except Exception as erreur:
            print("Logiciel sans raccourci :", type(erreur).__name__, erreur)
        # 2.17 (objectif 8) : plusieurs programmes portent ce nom (« python » : Python 3.14, Python 3.15, IDLE…) :
        # on ne devine jamais, mais on ne dit plus « introuvable » : on les nomme et on demande lequel
        plusieurs = _candidats_ambigus(demande, {**(_store or {}), **raccourcis})
        if plusieurs:
            return _preciser_programme(demande, plusieurs)
        # 2.17 (objectif 17) : un appareil de la maison ou un véhicule qui n'est pas relié n'est pas un programme
        # introuvable (« lance la machine à laver », « démarre la voiture ») : la limite est dite (jarvis_limites)
        if not _motif_fixe(r"\b(application|appli|logiciel|programme|jeu)\b").search(reste):
            try:
                limite = __import__("jarvis_limites").commande(t)
            except Exception:
                limite = None
            if limite:
                return limite
        # ni application, ni site connu : réponse locale (sans appeler Claude) pour « l'application X » ou quand personne d'autre ne peut répondre
        if 1 <= len(demande.split()) <= 3 and (_motif_fixe(r"\b(application|appli|logiciel|programme|jeu)\b").search(reste)
                                              or jarvis_comprendre._sans_aide()):
            # 06/12/2026 (« ouvre mon ENT ») : si ce n'est pas une application, c'est peut-être un site propre à chacun,
            # qui s'apprend une fois (jarvis_sites_perso)
            nom_ = demande.strip()
            if nom_.lower() == "discord" and jarvis_web.lancer_navigateur("https://discord.com/app"):     # 2.22
                return "Discord n'est pas installé sur ce PC : je l'ouvre dans le navigateur."
            try:
                site = (not _motif_fixe(r"\b(application|appli|logiciel|programme|jeu)\b").search(reste)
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


def _ouvrir_portable(demande):
    """2.17 (objectif 8) : un logiciel portable (sans installation, donc sans raccourci) rangé dans un dossier prévu pour
    cela (jarvis_portables). Un seul de ce nom : il est ouvert, dans son dossier. Plusieurs : on demande lequel.
    Renvoie la phrase à dire, ou None s'il n'y en a pas."""
    try:
        import jarvis_portables
        portables = jarvis_portables.trouver(demande)
    except Exception:
        return None
    if not portables:
        return None
    if jarvis_enfant.actif() or jarvis_extras.invite():
        return "Je ne peux pas ouvrir un logiciel portable avec ce profil."
    if len(portables) > 1:
        if len({n for n, _ in portables}) < len(portables):          # même nom dans deux dossiers : on dit où
            portables = [(f"{n} dans {jarvis_portables.emplacement(c)}", c) for n, c in portables]
        return _preciser_programme(demande, portables[:5])
    return _lancer_portable(*portables[0])


def _lancer_portable(nom, exe):
    """Le SEUL chemin de lancement d'un logiciel portable, aussi après un choix entre homonymes. La cible est contrôlée
    (jarvis_portables.controle : ni réseau, ni lien ou jonction, vrai fichier), puis :
      - support amovible, logiciel jamais confirmé par ce profil, ou programme remplacé depuis : un « oui » est demandé,
        et au « oui » le profil ET la cible sont contrôlés de nouveau (même taille, même date, même empreinte) ;
      - logiciel déjà confirmé par ce profil, inchangé, sur un disque du PC : lancé directement."""
    import jarvis_portables
    if jarvis_enfant.actif() or jarvis_extras.invite():
        return "Je ne peux pas ouvrir un logiciel portable avec ce profil."
    refus, etat = jarvis_portables.controle(nom, exe)
    if refus:
        return refus
    def identite():
        import jarvis_profils as profils
        return _profil_ctx(), profils.auteur_memoire(profils.actif())
    profil = identite()
    ou = jarvis_portables.emplacement(exe)

    def lancer(verifie):
        try:
            subprocess.Popen([exe], cwd=os.path.dirname(exe), close_fds=True,
                             creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
        except OSError as erreur:
            print("Ouverture de", nom, ":", erreur)
            return f"Je n'ai pas pu ouvrir {nom}, le logiciel portable rangé dans {ou}."
        jarvis_portables.retenir(profil, exe, verifie)
        return f"J'ouvre {nom}, un logiciel portable rangé dans {ou}."

    deja = jarvis_portables.connu(profil, exe, etat)
    if deja == "oui" and not etat.get("amovible"):
        return lancer(etat)

    def confirmer():
        if profil != identite() or jarvis_enfant.actif() or jarvis_extras.invite() or _dictee_en_cours():
            return "La situation a changé. Je n'ouvre rien."
        refus2, etat2 = jarvis_portables.controle(nom, exe)
        if refus2:
            return refus2
        if not jarvis_portables.meme(etat, etat2):
            return f"{nom} a changé depuis ma question. Je n'ouvre rien : redemande-le-moi si tu veux toujours l'ouvrir."
        return lancer(etat2)

    demander_confirmation(confirmer)
    DERNIER_MODULE["nom"] = "portable_confirmation"
    if etat.get("amovible"):
        return f"{nom} est un logiciel portable sur un support amovible, dans {ou}. Je l'ouvre ? Dis oui."
    if deja == "change":
        return (f"{nom}, dans {ou}, n'est plus le même programme que la dernière fois que je l'ai ouvert. "
                "Je l'ouvre quand même ? Dis oui.")
    return f"J'ai trouvé {nom}, un logiciel portable rangé dans {ou}, que je n'ai jamais ouvert avec ce profil. Je l'ouvre ? Dis oui."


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


def _dossier_steam():
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as cle:
        return winreg.QueryValueEx(cle, "SteamPath")[0]


def _cle_titre_jeu(titre):
    """Conserver les lettres de tous les alphabets et les numéros des éditions."""
    import unicodedata
    texte = unicodedata.normalize("NFC", str(titre or "")).casefold()
    texte = "".join(unicodedata.normalize("NFD", ch)[0]
                    if unicodedata.name(ch, "").startswith("LATIN ") else ch for ch in texte)
    return " ".join(re.findall(r"[^\W_]+", texte))


def _jeu_steam(titre):
    candidats = _jeux_steam(titre)
    return candidats[0] if len(candidats) == 1 else None


def _jeux_steam(titre):
    """Lecture à la demande des bibliothèques locales. Seul un identifiant numérique est lancé."""
    from pathlib import Path
    def lire(p):
        try:
            with p.open(encoding="utf-8-sig") as f:
                texte = f.read(1048577)
                return texte if len(texte) <= 1048576 else ""
        except (OSError, UnicodeError):
            return ""

    def local(s):
        return isinstance(s, str) and _motif_fixe(r"^[A-Za-z]:[\\/]").match(s) and "\0" not in s

    recherche = _cle_titre_jeu(titre)

    try:
        racine = _dossier_steam()
    except (OSError, ImportError):
        return []
    if not local(racine) or not recherche:
        return []
    bases = {Path(racine) / "steamapps"}
    index = lire(Path(racine) / "steamapps" / "libraryfolders.vdf")
    for chemin in re.findall(r'(?im)^\s*"path"\s+"([^"]+)"', index):
        if local(chemin):
            bases.add(Path(chemin.replace("\\\\", "\\")) / "steamapps")
    trouves = {}
    for base in bases:
        try:
            fiches = list(base.glob("appmanifest_*.acf"))
        except OSError:
            continue
        for fiche in fiches:
            champs = {k.lower(): v for k, v in re.findall(
                r'(?im)^\s*"(appid|name|installdir|stateflags)"\s+"([^"]+)"', lire(fiche))}
            ident = champs.get("appid", "")
            dossier = champs.get("installdir", "")
            if (not _motif_fixe("[1-9][0-9]{0,9}").fullmatch(ident)
                    or fiche.name.lower() != f"appmanifest_{ident}.acf"
                    or champs.get("stateflags") != "4" or _cle_titre_jeu(champs.get("name")) != recherche
                    or not dossier or dossier in (".", "..") or _motif_fixe(r'[\\/:\x00]').search(dossier)
                    or not (base / "common" / dossier).is_dir()):
                continue
            trouves[ident] = (champs["name"], "steam://rungameid/" + ident)
    return list(trouves.values())


def _choix_catalogue_jeu(jeux, demande, exact=False):
    """Résoudre un nom une seule fois et conserver toutes ses installations."""
    cle = _cle_titre_jeu(demande)
    if not cle or not jeux:
        return []
    if cle in jeux or exact or len(cle) < 3 or not cle.isascii():
        return jeux.get(cle, [])
    # La phonétique ne doit jamais transformer un numéro de jeu en un autre.
    numeros = re.findall(r"\d+", cle)
    index = {k: (k, k) for k in jeux if k.isascii() and re.findall(r"\d+", k) == numeros}
    proche = _apparier(cle, index)
    return jeux[proche[0]] if proche else []


def _jeu_epic(demande, exact=False):
    candidats = _jeux_epic(demande, exact)
    return candidats[0] if len(candidats) == 1 else None


def _jeux_epic(demande, exact=False):
    """Jeux installés par Epic, y compris sans raccourci dans le menu Démarrer."""
    dossier = os.path.join(os.environ.get("ProgramData") or r"C:\ProgramData", "Epic", "EpicGamesLauncher", "Data",
                           "Manifests")
    try:
        fiches = [f for f in os.listdir(dossier) if f.lower().endswith(".item")]
    except OSError:
        return []
    jeux = {}
    for f in fiches[:400]:
        try:
            with open(os.path.join(dossier, f), encoding="utf-8") as fiche:
                d = json.load(fiche)
        except (OSError, ValueError):
            continue
        if not isinstance(d, dict) or d.get("bIsIncompleteInstall"):
            continue
        nom, appli = str(d.get("DisplayName") or "").strip(), str(d.get("AppName") or "").strip()
        espace, article = str(d.get("CatalogNamespace") or "").strip(), str(d.get("CatalogItemId") or "").strip()
        if not (nom and appli and espace and article) or str(d.get("MainGameAppName") or appli) != appli:
            continue                               # un contenu additionnel : seul le jeu se lance
        if not all(_motif_fixe(r"[\w.-]+").fullmatch(x) for x in (appli, espace, article)):
            continue
        cle = _cle_titre_jeu(nom)
        if cle:
            jeu = (nom, f"com.epicgames.launcher://apps/{espace}%3A{article}%3A{appli}?action=launch&silent=true")
            choix = jeux.setdefault(cle, [])
            if jeu not in choix:
                choix.append(jeu)
    return _choix_catalogue_jeu(jeux, demande, exact)


# 2.17 (objectif 10) : les jeux du client Riot n'ont souvent qu'un raccourci « Riot Client » ; leurs propres raccourcis
# lancent RiotClientServices.exe --launch-product=<produit> --launch-patchline=live. Le client note chaque jeu installé
# dans ProgramData\Riot Games\Metadata\<produit>.<ligne>\ ; son chemin est dans RiotClientInstalls.json. Lecture seule.
_JEUX_RIOT = {"league_of_legends": ("League of Legends", ("league of legends", "lol", "league", "lige of legends")),
              "valorant": ("Valorant", ("valorant", "valo")),
              "bacon": ("Legends of Runeterra", ("legends of runeterra", "runeterra")),
              "lion": ("2XKO", ("2xko", "2 x k o", "two x k o"))}


def _jeu_riot(demande, exact=False):
    """(nom, [programme, arguments]) pour un jeu Riot installé, ou None."""
    base = os.path.join(os.environ.get("ProgramData") or r"C:\ProgramData", "Riot Games")
    try:
        with open(os.path.join(base, "RiotClientInstalls.json"), encoding="utf-8") as f:
            installs = json.load(f)
        client = installs.get("rc_default") or installs.get("rc_live") or ""
        installes = os.listdir(os.path.join(base, "Metadata"))
    except (OSError, ValueError, AttributeError):
        return None
    if not (client and os.path.isfile(client)):
        return None
    d = _cle_titre_jeu(demande)
    for produit, (nom, noms) in _JEUX_RIOT.items():
        if d in noms or (not exact and len(d) >= 6 and _apparier(d, {n: n for n in noms})):
            lignes = [x.split(".", 1)[1] for x in installes if x.lower().startswith(produit + ".")]
            if len(lignes) == 1 and _motif_fixe(r"[a-zA-Z0-9_-]+").fullmatch(lignes[0]):
                ligne = lignes[0]
                return nom, [client, f"--launch-product={produit}", f"--launch-patchline={ligne}"]
    return None


# 2.17 (objectif 10) : jeux Ubisoft Connect et GOG Galaxy installés SANS raccourci (raccourci refusé ou supprimé). Les
# lanceurs les notent dans le registre (lecture seule) : Ubisoft → Installs\<numéro>\InstallDir (le nom du dossier est
# celui du jeu ; lancement par uplay://launch/<numéro>/0, comme ses raccourcis) ; GOG → Games\<numéro> (gameName, exe).
def _lire_registre(chemin):
    """{sous-clé: {valeur: donnée}} d'une clé HKLM (32 bits), ou {} si elle n'existe pas."""
    try:
        import winreg
        sortie = {}
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, chemin, 0, winreg.KEY_READ | winreg.KEY_WOW64_32KEY) as cle:
            i = 0
            while True:
                try:
                    nom = winreg.EnumKey(cle, i)
                except OSError:
                    break
                i += 1
                valeurs = {}
                try:
                    with winreg.OpenKey(cle, nom) as sous:
                        j = 0
                        while True:
                            try:
                                v, d, _ = winreg.EnumValue(sous, j)
                            except OSError:
                                break
                            valeurs[v] = d
                            j += 1
                except OSError:
                    pass
                sortie[nom] = valeurs
        return sortie
    except (OSError, ImportError):
        return {}


def _jeux_registre(demande, client=None):
    """Conserve les installations distinctes du même titre, quel que soit leur ordre."""
    jeux = {}
    def inscrire(cle, jeu):
        if client and client != jeu[2]:
            return
        choix = jeux.setdefault(cle, [])
        if jeu not in choix:
            choix.append(jeu)

    for numero, v in _lire_registre(r"SOFTWARE\Ubisoft\Launcher\Installs").items():
        dossier = str(v.get("InstallDir") or "").rstrip("/\\")
        if numero.isdigit() and dossier and os.path.isdir(dossier):
            nom = os.path.basename(dossier.replace("/", "\\"))
            cle = _cle_titre_jeu(nom)
            if cle:
                inscrire(cle, (nom, f"uplay://launch/{numero}/0", "Ubisoft Connect"))
    for numero, v in _lire_registre(r"SOFTWARE\GOG.com\Games").items():
        nom, exe = str(v.get("gameName") or "").strip(), str(v.get("exe") or "")
        if nom and re.fullmatch(r"[A-Za-z]:[\\/].+\.exe", exe, re.I) and os.path.isfile(exe):
            cle = _cle_titre_jeu(nom)
            if cle:
                inscrire(cle, (nom, exe, "GOG Galaxy"))
    return _choix_catalogue_jeu(jeux, demande, exact=bool(client))


def _jeu_lanceurs(demande, client=None):
    candidats = _jeux_registre(demande, client)
    return candidats[0] if len(candidats) == 1 else None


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


_priorite_audio = None


def _ceder_ecoute():
    """Uniquement pour la préparation en arrière-plan. Même chargé, le PC avance."""
    if _priorite_audio is None:
        return
    for _ in range(4):
        if not _priorite_audio():
            break
        time.sleep(0.1)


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
            _ceder_ecoute()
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
            _ceder_ecoute()
            etape()
        except Exception as erreur:
            print("Préparation des applications :", type(erreur).__name__, erreur)


def _prechauffer_reponses():
    """P1 (08/12/2026, PC 1716b1 : première réponse sans assistant en 27,5 s, les suivantes en 0,2 s) : ce que la
    première demande « pour l'IA » charge (recherche, Wikipédia, assistants, liste des fenêtres) est préparé d'avance,
    en arrière-plan. Lecture seule : rien n'est ouvert, rien n'est envoyé."""
    for nom in ("jarvis_recherche", "jarvis_wikipedia", "jarvis_assistants", "jarvis_rapports_ui", "jarvis_demandes",
                "jarvis_demandes175", "jarvis_demandes1412", "jarvis_demandes2212", "jarvis_demandes_pc220", "jarvis_caractere", "jarvis_parole", "jarvis_regles", "jarvis_modules"):
        try:
            _ceder_ecoute()
            __import__(nom)
        except Exception as erreur:
            print("Préparation des réponses :", nom, type(erreur).__name__)
    try:
        _ceder_ecoute()
        import jarvis_fenetres
        jarvis_fenetres.contexte()
    except Exception as erreur:
        print("Préparation des réponses : fenêtres", type(erreur).__name__)
    # 2.17 (objectifs 6 et 17, mesuré le 19/12/2026 avec outils\mesure_premier_appel.py) : même après le démarrage et le
    # préchauffage ci-dessus, la PREMIÈRE commande locale (« quelle heure est-il », « baisse le son », « ouvre la
    # calculatrice ») prenait 1,0 à 1,4 s sur un PC rapide (puis 0,01 à 0,07 s) : elle chargeait encore une cinquantaine de
    # modules du parcours des commandes. Ils sont chargés ici d'avance (import seulement : rien n'est lancé ni ouvert),
    # un par un avec une courte pause entre deux : l'écoute du micro et le mot d'appel gardent la main (~1,1 s de travail
    # étalé sur environ 4 s, en arrière-plan, au moins 25 s après le démarrage).
    for nom in _PRECHAUFFAGE_COMMANDES:
        if nom in __import__("sys").modules:
            continue
        try:
            _ceder_ecoute()
            __import__(nom)
        except Exception as erreur:
            print("Préparation des commandes :", nom, type(erreur).__name__)
        time.sleep(0.05)


_PRECHAUFFAGE_COMMANDES = (
    "jarvis_peripheriques", "jarvis_portables",
    "jarvis_maison",      # 2.17 : chargé par l'aiguillage dès la première commande de son ou d'appareil (sinon 0,1 à 0,2 s de plus)
    "jarvis_actualites", "jarvis_agenda_ui", "jarvis_alertes", "jarvis_annonces", "jarvis_appareils", "jarvis_audio_choix",
    "jarvis_boutons", "jarvis_box", "jarvis_chat", "jarvis_cle_api", "jarvis_coffre", "jarvis_complements",
    "jarvis_contexte", "jarvis_decisions", "jarvis_demandes0412", "jarvis_demandes185", "jarvis_demandes207",
    "jarvis_demandes218", "jarvis_demandes222", "jarvis_demandes224", "jarvis_rates", "jarvis_discord",
    "jarvis_departements", "jarvis_disque", "jarvis_documents", "jarvis_dossier_rapports", "jarvis_faits",
    "jarvis_guide_ia", "jarvis_ia_locale", "jarvis_imprimante3d", "jarvis_initiative", "jarvis_intentions", "jarvis_jeux",
    "jarvis_liste_dictee", "jarvis_logiciels", "jarvis_mails_ui", "jarvis_manque", "jarvis_mission", "jarvis_mode_jeu",
    "jarvis_multi", "jarvis_musique", "jarvis_musique_locale", "jarvis_nature", "jarvis_nombres_ecrits", "jarvis_obsidian", "jarvis_quand", "jarvis_rappels_modif", "jarvis_noms_logiciels", "jarvis_installation",
    "jarvis_permissions", "jarvis_pilotage_windows", "jarvis_protection_adulte", "jarvis_panne",   # 2.17
    "jarvis_petites_reponses", "jarvis_placement", "jarvis_profils_navigateur", "jarvis_premiers_pas", "jarvis_proche", "jarvis_recherche_locale",
    "jarvis_recherche_web", "jarvis_reprise", "jarvis_routines", "jarvis_routines_prog", "jarvis_sante_pc",
    "jarvis_sites_perso", "jarvis_soutien", "jarvis_telegram", "jarvis_telegram_ui", "jarvis_veille", "jarvis_vouvoyer",
    "jarvis_wifi",
    # 2.17 : modules ajoutés le 19/12 et consultés dès la première commande locale (sinon « baisse le son » les chargeait)
    "jarvis_actions_bureau", "jarvis_associations", "jarvis_limites", "jarvis_navigateur_voix", "jarvis_sortie_audio",
    # 2.23 : consultés à chaque demande (sinon la première réponse prenait 0,8 s de plus)
    "jarvis_courant", "jarvis_demandes223", "jarvis_demandes223_b", "jarvis_fichiers", "jarvis_langage", "jarvis_listes", "jarvis_mails_suite", "jarvis_page_web",
    "jarvis_urgences", "jarvis_promis", "jarvis_steam", "jarvis_quotidien", "jarvis_recherche_reglages", "jarvis_reglages_voix", "jarvis_reponses", "jarvis_souvenirs")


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
    if _candidats_ambigus(demande, liste):
        return None
    if len(demande) >= 4:
        proches = difflib.get_close_matches(demande, list(liste), 1, cutoff=0.85)
        if proches and __import__("jarvis_noms_logiciels").convient(demande, proches[0]):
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
                    if extension.lower() not in (".lnk", ".url"):
                        continue
                    if sous_dossiers:                       # le menu Démarrer d'abord ; le Bureau seulement s'il manque
                        _raccourcis[_sans_accents(nom)] = (nom, os.path.join(dossier, fichier))
                    else:
                        _raccourcis.setdefault(_sans_accents(nom), (nom, os.path.join(dossier, fichier)))
                if not sous_dossiers:                       # sur le Bureau : seulement le premier niveau
                    break
        import jarvis_noms_logiciels                        # 2.23 (n° 295, 377) : une fois tous les noms connus
        tous = [n for n, _c in _raccourcis.values()]
        _raccourcis = {k: v for k, v in _raccourcis.items() if not jarvis_noms_logiciels.pas_un_logiciel(v[0], tous)}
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
            os.startfile(jarvis_enfant.porte("https://www.google.com"))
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

_dernier_sujet_confirmation = object()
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
                     r"enlever|jette|jeter)\b.*\bcorbeille\b", t) or _motif_fixe(r"\b(?:restaure|r[ée]cup[èe]re|remets)\b").search(t) \
            or _motif_fixe(r"\b(?:à|a|dans) la corbeille\b").search(t):     # « jette ce fichier à la corbeille » : pas la vider
        return None
    if jarvis_enfant.actif() or jarvis_extras.invite():        # 2.23 (n° 332) : c'est définitif
        return "Vider la corbeille est réservé aux adultes de la maison."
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
        if re.fullmatch(r"\W*ferme(?:z)? quand m[êe]me[?! .]*", t):
            return "J’annule la demande en attente. Redis-moi quoi fermer, puis réponds juste oui si je te demande confirmation."
        if _oui_franc(t) or (getattr(action, "recherche_google", False) and _OUI_GOOGLE.match(t)):
            return _executer_alimentation(action)
        if _OUI_DEBUT.match(t):              # « oui, mais... », « oui... non », une question : dans le doute, rien
            return "Dans le doute, je ne fais rien. Redemande-le-moi, puis réponds juste oui."
        # Une nouvelle commande ciblée décline la recherche proposée.
        # Laisser ensuite le gestionnaire de la cible vérifier et exécuter la demande.
        if getattr(action, "recherche_google", False) and re.fullmatch(
                r"\W*annule\s+(?:(?:le|la|les|mon|ma|mes)\s+|l['’])[^,;!?]+[.!]?", t):
            return None
        if _motif_fixe(r"\W*(non|annule|laisse|surtout pas|pas maintenant|plus tard)\b").match(t):
            refus_ia = getattr(action, "refuser_ia", None)
            if callable(refus_ia) and re.fullmatch(r"\W*(?:non|non merci|surtout pas)\W*", t):
                refus_ia()
            if action == "maj":
                return "D'accord. Quand tu voudras, dis-moi : Jarvis, mets-toi à jour."
            return "D'accord, j'annule."
    _attente = None
    if _motif_fixe(r"\b(annule|arrête|stoppe)\b.*\b(extinction|arrêt|redémarrage)\b").search(t):
        resultat = subprocess.run(["shutdown", "/a"], capture_output=True, creationflags=SANS_FENETRE)
        return "L'extinction est annulée." if resultat.returncode == 0 else "Aucune extinction n'était prévue."
    # (2.17, corpus E : « tu peux éteindre la machine » ; jamais « la machine à laver / à café », et toujours une question)
    machine = r".*\b(pc|ordinateur|ordi|(?<=la )machine(?!\s+(?:à|a|de|du|d')\b))\b"
    # (« éteins » est parfois entendu « et tel » ou « estelle » : la confirmation évite toute erreur)
    if re.fullmatch(r"(?:jarvis[ ,]+)?(?:arr[êe]t du syst[èe]me|[ée]tt?ein[ts] (?:le pc|l'ordi(?:nateur)?))[.!?]*", t) or re.search(
            r"(\b(éteins|éteindre|éteint|éteigne|eteins|eteindre|estelle)\b|^\W*et tel\b)" + machine, t):
        action, question = "eteindre", "éteindre l'ordinateur"
    elif re.search(r"\b(redémar\w*|redemar\w*|relance\w*)\b" + machine, t):
        action, question = "redemarrer", "redémarrer l'ordinateur"
    elif re.search(r"\b(mets|mettre|passe|passer)\b" + machine + r".*\ben (?:mode )?veille\b", t) \
            or re.search(r"\ben (?:mode )?veille\b" + machine, t) \
            or re.search(r"^\W*(?:jarvis\W+)?(?:endors|endort|endormir|endormez)\b" + machine + r"\W*$", t):   # 2.17 (corpus D)
        action, question = "veille", "mettre l'ordinateur en veille"
    else:
        return None
    # Une explication ou un récit ne doit jamais armer la confirmation suivante.
    if _motif_fixe(r"\b(?:pas|jamais|sans|[ée]vite|ne veux plus|n['’]ai plus envie)\b").search(t):
        return "D'accord, je ne fais rien."
    if _motif_fixe(r"\b(?:comment|explique\w*|proc[ée]dure|marche [àa] suivre|quelles? [ée]tapes?|tutoriel)\b").search(t):
        choix = {"eteindre": "Arrêter", "redemarrer": "Redémarrer", "veille": "Mettre en veille"}[action]
        return f"Dans le menu Démarrer de Windows, ouvre le menu d'alimentation puis choisis « {choix} ». Je n'ai rien lancé."
    if _motif_fixe(r"\b(?:pensais|croyais|allais|allait|avais|hier|pourquoi|si tu|quand tu)\b").search(t):
        return "Je n'ai lancé aucune action sur l'ordinateur."
    _attente = (action, time.time() + DELAI_CONFIRMATION)
    return f"Tu veux vraiment {question} ? Dis oui pour confirmer."


def _commande_verrouiller(t):
    # Toujours après un « oui » : un mot mal entendu ne doit pas fermer la session de quelqu'un
    if _motif_fixe(r"\bverrouille\w*\b.*\b(pc|ordinateur|ordi|session|écran)\b").search(t):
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
    if jarvis_extras.invite():
        return []
    # Le bonsoir, le bonjour et le résumé partagent le même périmètre et le même jour civil.
    jour = datetime.date.fromtimestamp(time.time()) + datetime.timedelta(days=decalage)
    personne = _pour_qui()
    return sorted((r for r in _lire_rappels() if r.get("pour") in (None, personne)
                   and datetime.date.fromtimestamp(r["quand"]) == jour),
                  key=lambda r: r["quand"])


def _commande_routine(t):
    global _attente
    if _motif_fixe(r"\W*(?:jarvis\W+)?(bonjour|bonsoir|salut)\b(?! (à|a) )").match(t) \
            and len(_motif_fixe(r"^\W*jarvis\W+").sub("", t).split()) <= 3:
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
        elif not jarvis_extras.invite():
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
    if _motif_fixe(r"\W*(?:jarvis\W+)?bonne nuit\b").match(t) and not jarvis_famille.enfant_actif():   # enfant : c'est le coucher
        demain = _rappels_du_jour(1)
        info = ""
        if demain:
            q = time.localtime(demain[0]["quand"])
            info = f"Ton premier rappel de demain est à {_heure_parlee(q.tm_hour, q.tm_min)}. "
        _attente = ("bonne_nuit", time.time() + DELAI_CONFIRMATION)
        return info + "Tu veux que je ferme tes applications et que je mette l'ordinateur en veille ? Dis oui pour confirmer."
    return None


# ---------- Dictée : Jarvis tape le texte dans la fenêtre active ----------


_DICTEE_VIDE = re.compile(r"^\W*(?:jarvis\W+)?(?:je (?:veux|voudrais) (?:te )?|j'aimerais (?:te )?)?(?:dicter?|dict[ée]e|prends? (?:en |la |une )?dict[ée]e|[ée]cris sous ma dict[ée]e|je (?:te |vais )?dicte)(?:[- ]moi)?"
                          r"(?: (?:un|le|du) texte| une phrase| quelque chose| une lettre)?(?: s'il te pla[iî]t)?\W*$", re.I)


def tout_abandonner():
    """« Stop » : la dictée demandée et la question en attente sont oubliées ; un « oui » plus tard ne fait plus rien."""
    _derniere_locale.pop("texte_a_dicter", None)
    if confirmation_en_attente():
        _annuler_confirmation()


def _suite_dictee_texte(textes):
    """Le texte demandé par « dicte un texte » : relu, puis écrit après un « oui »."""
    brut = next((b for b in textes if b), "").strip()
    if not brut or re.match(r"^\W*(?:jarvis\W+)?(?:annule|stop|laisse tomber|non|rien|oublie)\b\W*$", brut, re.I):
        return "D'accord, je n'écris rien."
    texte = brut[0].upper() + brut[1:]

    def ecrire():
        threading.Timer(0.3, taper, args=(texte,)).start()
        return "J'écris le texte dans la fenêtre devant."
    demander_confirmation(ecrire)
    return f"J'ai entendu : « {texte} ». Je l'écris dans la fenêtre devant ?"


def _commande_dictee(t, brut):
    if _motif_fixe(r"\W*(appuie sur|tape|fais) entrée\W*$").match(t) or _motif_fixe(r"\W*(valide|envoie)\W*$").match(t):
        _touche(0x0D)
        return "Je l'ai lancé, mais je ne peux pas le confirmer."
    if re.match(r"^tapes? sur google\b", t, re.I):
        if jarvis_enfant.actif() or jarvis_extras.invite():
            return "Cette recherche n’est pas disponible avec ce profil."
        return jarvis_web.commande_recherche(t.lower()) or "Quelle recherche faut-il faire sur Google ?"
    # « tap » : c'est ainsi que « tape » est parfois entendu
    # « dicte » est parfois entendu « dites » (mais « dites-moi » est une question, pas une dictée)
    # 2.23 (n° 207) : « dicte un texte » ne donne pas encore le texte : on l'écoute, on le relit, puis on l'écrit
    if _DICTEE_VIDE.match(t):
        if jarvis_enfant.actif() or jarvis_extras.invite():
            return "La dictée n'est pas disponible avec ce profil."
        _derniere_locale["texte_a_dicter"] = (_profil_ctx(), time.monotonic())
        return "Je t'écoute : quel texte faut-il écrire ?"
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


def _fiches_youtube(page):
    """Chaque titre, chaîne et identifiant provient du même objet, jamais du voisin."""
    decodeur = json.JSONDecoder()
    for indice, m in enumerate(re.finditer(r'"videoRenderer"\s*:\s*(?=\{)', page)):
        if indice >= 60:
            break
        try:
            fiche, _ = decodeur.raw_decode(page, m.end())
        except (ValueError, RecursionError):
            continue
        ident = fiche.get("videoId")
        if not isinstance(ident, str) or not _motif_fixe(r"[a-zA-Z0-9_-]{11}").fullmatch(ident):
            continue
        def lire(champ):
            obj = fiche.get(champ)
            if not isinstance(obj, dict):
                return "", ""
            runs = obj.get("runs")
            if not isinstance(runs, list):
                texte = obj.get("simpleText")
                return (texte.strip() if isinstance(texte, str) else ""), ""
            morceaux, canal = [], ""
            for bloc in runs:
                if not isinstance(bloc, dict) or not isinstance(bloc.get("text"), str):
                    return "", ""
                morceaux.append(bloc["text"])
                nav = bloc.get("navigationEndpoint")
                dest = nav.get("browseEndpoint") if isinstance(nav, dict) else None
                if isinstance(dest, dict) and isinstance(dest.get("browseId"), str):
                    canal = dest["browseId"]
            return "".join(morceaux).strip(), canal

        titre, _ = lire("title")
        if not titre:
            continue
        auteur, canal = "", ""
        for champ in ("ownerText", "longBylineText", "shortBylineText"):
            auteur, canal = lire(champ)
            if auteur:
                break
        yield ident, titre, auteur, canal


def _selection_youtube(recherche, page, auteur_demande=False, au_choix=False, morceau=False):
    """Une mention de l'auteur dans le titre n'est pas une preuve de provenance."""
    def cle(t):
        import unicodedata
        lettres = unicodedata.normalize("NFD", t.casefold())
        return "".join(c for c in lettres if c.isalnum())

    voulu = cle(recherche)
    if not voulu:
        return None
    # Séparer les mentions de l'artiste du titre. Un titre qui cite un
    # créateur ne suffit pas à lui attribuer la publication.
    chanson = re.fullmatch(r"(.+?)\s+(?:de\s+|d['’])(.+)", recherche, re.I) if morceau else None
    choix = {}
    for ident, titre, auteur, canal in _fiches_youtube(page):
        if recherche == MUSIQUE_PAR_DEFAUT:
            return ident, titre
        if auteur_demande:
            if cle(auteur) != voulu:
                continue
            # Nom identique sur deux chaînes : ne pas se fier à leur ordre.
            if not _motif_fixe(r"UC[a-zA-Z0-9_-]{22}").fullmatch(canal):
                return None
            choix.setdefault(canal if au_choix else ident, (ident, titre))
        elif chanson:
            titre_voulu, artiste = map(cle, chanson.groups())
            if not artiste or not titre_voulu or cle(auteur) != artiste:
                continue
            if not _motif_fixe(r"UC[a-zA-Z0-9_-]{22}").fullmatch(canal):
                return None
            nettoye = re.sub(r"\s*[\[(](?:official audio|official video|clip officiel|audio officiel)[\])]\s*$", "", titre, flags=re.I)
            if cle(nettoye) in (titre_voulu, artiste + titre_voulu, titre_voulu + artiste):
                choix[ident] = (ident, titre)
        elif cle(titre) == voulu:
            choix[ident] = (ident, titre)
        elif cle(auteur) == voulu and _video_de_musique(recherche, titre):
            if not _motif_fixe(r"UC[a-zA-Z0-9_-]{22}").fullmatch(canal):
                return None
            choix.setdefault(canal, (ident, titre))
    if au_choix and not auteur_demande and not choix and not any(cle(auteur) == voulu for _, _, auteur, _ in _fiches_youtube(page)):
        mots = [cle(x).rstrip("s") for x in re.findall(r"\w{3,}", recherche) if cle(x) not in ("une", "des", "les", "avec", "pour", "sur", "dans", "musique")]
        for ident, titre, auteur, _ in _fiches_youtube(page):          # 2.23 : un sujet, pas une chaîne ni un titre précis
            if mots and all(x in cle(titre + " " + auteur) for x in mots):
                return ident, titre
    return next(iter(choix.values())) if len(choix) == 1 else None


def _page_youtube(recherche):
    """Page de résultats, de taille bornée, sans lancer la lecture."""
    url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(recherche)
    requete = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/130.0 Safari/537.36",
        "Accept-Language": "fr-FR,fr;q=0.9", "Cookie": "SOCS=CAI; CONSENT=YES+1"})
    with urllib.request.urlopen(requete, timeout=8) as reponse:
        page = reponse.read(8 * 1024 * 1024 + 1)
    if len(page) > 8 * 1024 * 1024:
        return None
    return page.decode("utf-8", "replace")


def _youtube(recherche, auteur_demande=False, au_choix=False, morceau=False):
    recherche = jarvis_web.nom_youtube_epele(recherche)
    page = _page_youtube(recherche)
    if page:
        return _selection_youtube(recherche, page, auteur_demande, au_choix, morceau)


def _publication_recente(t):
    """La pertinence d'une recherche YouTube n'indique pas la chronologie."""
    debut = _motif_fixe(r"^sur you ?tube[, ]+").match(t)
    fin = _motif_fixe(r"\s+sur you ?tube[.?!]*$").search(t)
    if bool(debut) == bool(fin):
        return None
    ordre = t[debut.end():] if debut else t[:fin.start()]
    m = re.fullmatch(r"(?:mets|lance|ouvre|affiche|montre|joue)(?:[- ]moi)? la "
                     r"(?:derni[èe]re vid[ée]o|vid[ée]o la plus r[ée]cente) (?:de |d['’])"
                     r"(?:la cha[îi]ne )?([\w@.-]+(?: [\w.-]+){0,6})[?!]?", ordre)
    if not m:
        return None
    if jarvis_enfant.actif() or jarvis_extras.invite():
        return "Je ne peux pas consulter cette chaîne avec ce profil."
    auteur = m[1].strip(" .")
    if not auteur or _motif_fixe(r"\b(?:pas|non|annule|puis|ensuite|et|sauf|plutôt)\b").search(auteur):
        return "Quelle chaîne souhaites-tu consulter ?"
    import jarvis_permissions
    session = jarvis_permissions.session_historique()
    try:
        page = _page_youtube(auteur)
        canaux = {canal for _,_,nom,canal in _fiches_youtube(page or "")
                  if nom.casefold().strip() == auteur.casefold()}
        if len(canaux) != 1 or not _motif_fixe(r"UC[a-zA-Z0-9_-]{22}").fullmatch(next(iter(canaux)) or ""):
            return "Je ne reconnais pas une chaîne unique. Quel est son nom exact ?"
        if session != jarvis_permissions.session_historique() or jarvis_enfant.actif() or jarvis_extras.invite():
            return "Le profil a changé, je n'ouvre rien."
        jarvis_web.ouvrir_devant("https://www.youtube.com/channel/" + next(iter(canaux)) + "/videos")
    except (OSError,ValueError,TypeError):
        return "Je n'ai pas pu consulter cette chaîne."
    return "J'ouvre les vidéos de la chaîne. Je ne peux pas vérifier laquelle est la dernière."


def _commande_musique(t):
    # Une phrase qui parle de la télé (ou de l'Apple TV) ne lance jamais de musique sur le PC : mal entendue
    # (« mais france de sur la télé »), elle ouvrait une vidéo YouTube au hasard dans Chrome.
    if _motif_fixe(r"\b(?:télé|tele|télévision|television|tv|téloche|cha[îi]ne|player|freebox|apple)\b").search(t):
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
        if _motif_fixe(r"\b(vidéo|video|musique|chanson|youtube|dessin animé|clip)\b").search(t):
            return "Dis-moi quelle vidéo tu veux, par exemple : mets une vidéo de dinosaures."
        # « mets la Reine des neiges » : un titre, cherché sur YouTube Kids
        # (une phrase mal entendue, « mets menpoie là-t-il que je restais », n'est pas un titre : trop longue,
        #  ou avec des mots de phrase comme « je », « que », « hein »)
        if _motif_fixe(r"\W*(mets|mets-moi|joue|joue-moi)\s+(?!à |a |en |au |aux |sur |dans |ça |le pc|l'ordi)\S+\s+\S+").match(t) \
                and not re.search(_PAS_UN_TITRE, t) and len(t.split()) <= 7 \
                and not _motif_fixe(r"\b(?:je|j'|tu|il|elle|on|que|qu'|hein|est-ce|pourquoi|comment|quoi|là-t-il)\b|,").search(t):
            titre = _motif_fixe(r"^\W*(mets-moi|mets|joue-moi|joue)\s+").sub("", t)
            titre = _motif_fixe(r"^(?:la |le |les |l'|un |une |des )").sub("", titre).strip(" .!?")
            return jarvis_enfant.commande_web("mets une vidéo de " + titre)
        return None
    return _commande_musique_adulte(t)


# 2.17 (objectif 11) : un titre sur un service vidéo (« lance la série Lucifer sur Netflix », « regarde Stranger Things sur
# Netflix », « cherche Inception sur Prime Video ») ne faisait rien, ouvrait une recherche Google, ou proposait YouTube.
# On ouvre la recherche de CE service (comme pour Spotify et Deezer), sans prétendre lancer la vidéo.
_SERVICE_VIDEO = re.compile(
    r"^\W*(?:jarvis\W+)?(?:mets-moi|mets|met|mettre|lance-moi|lance|lancer|passe-moi|passe|regarde|regarder|ouvre|cherche|"
    r"chercher|recherche|trouve|trouve-moi)\s+(.+?)\s+(?:sur|avec|dans)\s+"
    r"(netflix|prime video|amazon prime(?: video)?|disney(?: plus|\+)?)\W*$")
_ADRESSES_VIDEO = {"netflix": ("Netflix", "https://www.netflix.com/search?q="),
                   "disney": ("Disney+", ""),              # 2.23 (n° 323) : cette recherche n'existe pas, le site s'ouvre
                   "prime": ("Prime Video", "https://www.primevideo.com/search/?phrase="),
                   "amazon": ("Prime Video", "https://www.primevideo.com/search/?phrase=")}


# 2.17 (objectifs 2/9) : « montre-moi des images de chats », « cherche des photos de la tour Eiffel » : des images d'un
# SUJET quelconque (pas « mes photos ») → la recherche d'images du navigateur. Avant : rien, ou une recherche de FICHIERS
# « chats » dans les dossiers personnels. « Mes photos », « la photo de mon dossier » restent aux fichiers du PC.
_IMAGES_WEB = re.compile(
    r"^\W*(?:jarvis\W+)?(?:(?:est-ce que )?(?:tu peux |tu pourrais |peux-tu |pourrais-tu |je veux que tu |j'aimerais que tu )"
    r"(?:me |m')?)?"
    r"(?:montre|montre-moi|montrez-moi|affiche|affiche-moi|cherche|cherche-moi|trouve|trouve-moi|recherche|"
    r"montrer|afficher|chercher|trouver|rechercher)\s+"
    r"(?:des |une |un |quelques |plein d'|de belles |des belles |de jolies |des jolies )"
    r"(?:images?|photos?|dessins?|illustrations?|fonds? d'écran|wallpapers?)\s+(?:de |d'|du |des |avec |sur )(?P<sujet>.+?)"
    r"(?:\s+sur (?:internet|google|le web|le net))?\W*$")


_EN_IMAGES = re.compile(r"^\W*(?:jarvis\W+)?(?:montre|montrez|affiche|fais)(?:[- ](?:moi|nous))?(?: voir)? en (?:image|photo)s?(?: sur (?:internet|google|le web|le net))? (?:(?:tous |toutes )?(?:les |des |le |la |l'|un |une )|à quoi ressemble(?:nt)? (?:le |la |les |l'|un |une )?)?(?P<sujet>.+?)"
                        r"(?: sur (?:internet|google|le web|le net))?\W*$")


def _commande_images_web(t):
    m = _IMAGES_WEB.match(t) or _EN_IMAGES.match(t)
    if not m:
        return None
    sujet = _motif_fixe(r"\bqui existent\b").sub(" ", m.group("sujet")).strip(" .,!?")
    sujet = _motif_fixe(r"[ ,]*(?:s'il (?:te|vous) pla[iî]t|\bstp\b)").sub("", " ".join(sujet.split()))
    if not sujet or len(sujet.split()) > 8 or _motif_fixe(r"\b(?:mon|ma|mes|notre|nos)\b").search(sujet):
        return None                            # « des photos de mon voyage » : les fichiers du PC
    if jarvis_enfant.actif():
        return None                            # mode enfant : les règles du mode enfant s'appliquent
    jarvis_web.ouvrir_devant("https://www.google.com/search?tbm=isch&safe=active&q=" + urllib.parse.quote(sujet))
    return f"J'ouvre des images de {sujet} sur Google."


def _commande_service_video(t):
    if jarvis_enfant.actif():                  # mode enfant : jamais (comme le YouTube ordinaire)
        return None
    m = _SERVICE_VIDEO.match(t)
    if not m:
        return None
    quoi = re.sub(r"^(?:la série |la serie |le film |l'épisode |l'episode |le documentaire |le dessin animé |les |la |le |"
                  r"l'|un |une |des )", "", m.group(1)).strip(" .,!?")
    if not quoi or len(quoi.split()) > 8 or quoi in ("moi", "ça", "ca"):
        return None
    if re.fullmatch(r"(?:n'importe (?:quel|quelle) )?(?:film|s[ée]rie|documentaire|dessin anim[ée])",quoi):
        service = m[2]
        if getattr(_PROFONDEUR,"n",0)==1:
            _derniere_locale["video_a_preciser"] = (_profil_ctx(),time.monotonic(),service)
        return f"Quel titre ou quel genre veux-tu rechercher sur {service} ?"
    if m[2].startswith("disney"):
        jarvis_web.ouvrir_devant("https://www.disneyplus.com")
        return "J'ouvre Disney+. Je ne peux pas chercher à ta place, tape le titre dans la recherche."
    return _recherche_media(t, m, quoi, "video")


_ADRESSES_AUDIO = {"spotify": ("Spotify", "https://open.spotify.com/search/"),
                   "deezer": ("Deezer", "https://www.deezer.com/search/")}
_DESTINATIONS_MEDIA = {
    "video": {"netflix": "netflix", "disney": "disney", "disney+": "disney", "disney plus": "disney",
              "prime video": "prime", "amazon prime": "amazon", "amazon prime video": "amazon"},
    "audio": {nom: nom for nom in _ADRESSES_AUDIO},
}


_NOMS_MEDIA = "|".join(re.escape(n) for f in _DESTINATIONS_MEDIA.values() for n in f)
_SERVICE_D_ABORD = re.compile(
    r"^(?:jarvis[ ,]+)?(?:ouvre|lance|ouvrir|va sur|vas sur|rends-toi sur)(?:[- ]moi)? (?:l'application |le site )?"
    r"(?P<service>" + _NOMS_MEDIA + r")\s*(?:,|\bet\b|\bpuis\b|\bensuite\b)\s*"
    r"(?:que tu )?(?:me )?(?:" + jarvis_web._VERBE_RECHERCHE + r"|joue|lance)(?:[- ]moi)? "
    r"(?P<objet>.+)$")


# La destination est une contrainte de la demande, indépendante de l'ordre des mots.
_LIEU_MEDIA = re.compile(r"(?<!\S)(?:sur|dans|avec) (?:le site |l'application )?"
                         r"(?P<service>" + _NOMS_MEDIA + r")(?=$|[\s,])")
_ACTION_MEDIA = re.compile(
    r"^(?:jarvis[ ,]+)?(?:(?:tu peux|peux[- ]tu|pourrais[- ]tu|vous pouvez|pouvez[- ]vous|"
    r"je (?:veux|voudrais|souhaite|aimerais) (?:que tu )?|j'aimerais (?:que tu )?)\s*)?"
    r"(?:me )?(?:cherche[rsz]?|recherche[rsz]?|trouve[rsz]?|mets?|mettre|mettes|joue[rsz]?|lance[rsz]?)"
    r"(?:[- ]moi)?\s+(?P<objet>.+)")


def _catalogues_destinations():
    """Lire les noms des outils déjà configurés uniquement en cas de correction explicite."""
    import jarvis_profils_navigateur as nav
    navigateurs = {n for noms, _ in nav.CHROMIUM.values() for n in noms}
    navigateurs.update(nav.FIREFOX_NOMS)
    return dict(_DESTINATIONS_MEDIA, jeu=_CLIENT_DIT, navigateur=navigateurs)


def _service_d_abord(phrase):
    """Associer l'objet à son service puis repasser par le circuit normal de la demande simple."""
    texte = phrase.lower().replace("’", "'").strip(" .!?")
    # Sans titre, ouvrir le service explicite, sans lancer une vidéo arbitraire.
    simple = re.fullmatch(
        r"(?:jarvis[ ,]+)?(?:(?:tu peux|peux[- ]tu|pourrais[- ]tu|pouvez[- ]vous) )?"
        r"(?:ouvrir|ouvre|lance[rz]?|démarre[rz]?|mets?|mettre)(?:[- ]moi)? "
        r"(?:(?P<service>" + _NOMS_MEDIA + r") (?P<genre>musique|vidéos?|films?)|"
        r"(?:des |les |de la |la )?(?P<type>musique|vidéos?|films?) (?:à partir de|depuis|via|sur) (?P<cible>" + _NOMS_MEDIA + r"))", texte)
    if simple:
        nom = simple["service"] or simple["cible"]
        genre = simple["genre"] or simple["type"]
        if genre != "musique" and nom in _DESTINATIONS_MEDIA["video"]:
            return "ouvre " + nom
        if genre == "musique" and nom in _ADRESSES_AUDIO and simple["service"]:
            return "ouvre " + nom
    m = _SERVICE_D_ABORD.fullmatch(texte)
    if m:
        service, objet = m["service"], m["objet"]
        # Ouverture explicite sans titre : ne pas la transformer en reprise de session.
        if service in _ADRESSES_AUDIO and _motif_fixe(r"(?:de la |la |une )?musique").fullmatch(objet):
            return "ouvre " + service
    else:
        lieux = list(_LIEU_MEDIA.finditer(texte))
        if len(lieux) != 1:
            return None
        lieu = lieux[0]
        service = lieu["service"]
        avant, apres = texte[:lieu.start()].rstrip(" ,"), texte[lieu.end():].lstrip(" ,")
        if avant and apres and _ACTION_MEDIA.fullmatch(avant):
            return None  # ne pas intégrer une suite ou une restriction dans le titre
        action = _ACTION_MEDIA.fullmatch(" ".join(part for part in (avant,apres) if part))
        if not action:
            return None
        objet = action["objet"]
        if objet in ("moi","ça","ca","cela","ceci","la","le","les","en","rien","quelque chose"):
            return None
    if re.search(r"\b(?:veille|ordinateur|pc|mode|volume|son|luminosité|minuteur|alarme|réveil|rappel|pause|télé|tv|écran|"
                 r"annule|non|pas|plutôt|finalement|sinon|puis|ensuite|sauf|surtout|sur|dans|avec)\b"
                 r"|[,;]|\bet\b|\b(?:" + _NOMS_MEDIA + r")\b", objet):
        return None
    return f"mets {objet} sur {service}"


def _recherche_media(texte, correspondance, titre, famille):
    """Ne mémoriser qu'une recherche effectivement transmise au navigateur."""
    cle = _DESTINATIONS_MEDIA[famille][correspondance.group(2)]
    nom, adresse = (_ADRESSES_VIDEO if famille == "video" else _ADRESSES_AUDIO)[cle]
    # 2.17 (objectif 11) : « mets la même chose sur Deezer » sans demande précédente : on ne cherche pas ces mots-là
    if _motif_fixe(r"(?i)(?:(?:la |le |les )?m[êe]mes?(?: chose| titre| chanson| musique| vid[ée]o| artiste)?|pareil|[çc]a|cela)").fullmatch(titre.strip()):
        return f"La même chose que quoi ? Je n'ai pas de demande précédente à reprendre : dis-moi le titre ou l'artiste à chercher sur {nom}."
    try:
        jarvis_web.ouvrir_devant(adresse + urllib.parse.quote(titre, safe=""))
    except OSError:
        return f"Je n'ai pas réussi à ouvrir la recherche sur {nom}."
    if getattr(_PROFONDEUR, "n", 0) == 1:
        _PROFONDEUR.media = (famille, texte[:correspondance.start(2)])
    suite = "choisissez-le pour le lancer" if famille == "video" else "lancez le morceau qui vous plaît"
    return f"J'ouvre la recherche de « {titre} » sur {nom} : {suite}."


def _changer_service(phrase, precedent, age, profil, contexte):
    """Changer uniquement la destination. Le circuit normal réévalue toute la commande."""
    p = contexte._n(phrase)
    refus = _motif_fixe(r"(?:(?:non|mais|surtout|finalement) )?(?:pas|jamais|plus) (?:sur|avec|dans) (.+)").fullmatch(p)
    if refus and any(refus[1] in d for d in _DESTINATIONS_MEDIA.values()):
        return ("reponse", "D'accord, je ne lance pas cette recherche.")
    m = _motif_fixe(r"(?:(?:et|non|mais) )?(?:plutot )?(?:sur|avec|dans) (.+?)(?: s'il (?:te|vous) plait)?").fullmatch(p)
    if not m:
        return None
    cible = m.group(1)
    if not any(cible in d for d in _DESTINATIONS_MEDIA.values()):
        return None
    if jarvis_enfant.actif() or jarvis_extras.invite():
        return ("reponse", "Je ne reprends pas de recherche avec ce profil.")
    if precedent and 0 <= age <= contexte.DUREE_REPETITION and profil == contexte.profil_actuel():
        famille, prefixe = precedent
        if cible in _DESTINATIONS_MEDIA[famille]:
            return ("commande", prefixe + cible)
    return ("reponse", "Que veux-tu chercher sur ce service ?")


def _commande_musique_adulte(t):
    # « je lance la musique ... » : « Jarvis, lance » mal entendu (rapport du 30/11/2026)
    t = _motif_fixe(r"^\W*(?:jarvis\W+)?je\s+(lance|mets|joue)\b").sub(r"\1", t)
    if _motif_fixe(r"\W*(?:jarvis\W+)?(?:lance|lancer|mets|ouvre|démarre)\s+(?:le site\s+|l'application\s+|l'appli\s+|l'app\s+|le logiciel\s+)?youtube\W*").fullmatch(t):
        return None                              # « lance YouTube » : on ouvre YouTube (plus bas), sans musique
    # « mets » est souvent entendu « mais », « mes » ou « les » : on le rétablit quand la
    # phrase parle clairement de musique (« mais de la musique », « mais 50 Cent sur YouTube »).
    # 07/12/2026 : pas quand la phrase est une question ou une phrase de conversation (« mais moi je vais comment
    # pour regarder la vidéo » lançait une chanson).
    if _motif_fixe(r"\W*(mais|mes|mai|m'est|les)\b").match(t) and re.search(_MOTS_MUSIQUE, t) \
            and len(t.split()) <= 10 and not re.search(_PHRASE_PARLEE, t):
        t = _motif_fixe(r"^\W*(mais|mes|mai|m'est|les)\b").sub("mets", t)
    # 2.17 (corpus E) : « envoie un peu de musique », « envoie la musique » (familier) partaient à l'IA
    t = _motif_fixe(r"^(\W*(?:jarvis\W+)?)(?:envoie|envoies|balance)(?=(?:-moi| moi)?\s+(?:un peu de |de la |la |du )?musique(?:\s+(?:stp|s'il te plaît|jarvis))?\W*$)").sub(              r"\1mets", t)
    if not _motif_fixe(r"\W*(mets|mets-moi|met|mettre|joue|joue-moi|jouer|lance|passe|passe-moi)\b").match(t):
        return None
    # 08/12/2026 : la reconnaissance vocale écrit souvent « mets moi » sans trait d'union
    t = _motif_fixe(r"^(\W*)(mets|joue|passe)\s+moi\b").sub(r"\1\2-moi", t)
    # 09/12/2026 (Drive, PC d8365c : « Lance moi sur YouTube Damien 16 Château de Brume » refusé) : « lance-moi »
    t = _motif_fixe(r"^(\W*)lance[- ]moi\b").sub(r"\1lance", t)
    # 12/12/2026 (Drive) : « lance AC/DC sur Deezer », « mets Daft Punk sur Spotify » : la recherche sur ce service
    service = re.match(r"\W*(?:mets-moi|mets|met|mettre|joue-moi|joue|jouer|lance|passe-moi|passe)\s+(.+?)\s+"
                       r"(?:sur|avec|dans)\s+(?:(?:le site|la plateforme|l'application|l'appli)(?: de streaming(?: musical)?)? (?:de )?)?(deezer|spotify)\W*$", t)
    if service:
        quoi = _motif_fixe(r"^(?:la musique |la chanson |le morceau |l'album |la playlist |du |de la |des |de |d')").sub("",
                      service.group(1)).strip(" .,!?")
        if quoi:
            return _recherche_media(t, service, quoi, "audio")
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
    simple = _motif_fixe(r"\W*(mets|mets-moi|joue|joue-moi)\s+(?!à |a |en |au |aux |sur |dans |ça |le pc|l'ordi)\S+\s+\S+").match(t)
    # « mets l'application en grand écran » n'est pas un titre de chanson : ces demandes vont à Claude
    if simple and re.search(_PAS_UN_TITRE, t):
        simple = None
    if not (re.search(_MOTS_MUSIQUE, t)
            or _motif_fixe(r"\W*joue\b").match(t) or simple):
        return None
    # 07/12/2026 : Jarvis n'agit que s'il a compris. « mets » + des mots sans rien qui parle de musique
    # (« mets la phonétique ») : il demande avant de lancer quoi que ce soit ; une phrase de conversation
    # ou mal entendue (« je », « que », « comment »...) n'est jamais prise pour un titre.
    if not re.search(_MOTS_MUSIQUE, t) and not _motif_fixe(r"\W*joue\b").match(t):
        if re.search(_PHRASE_PARLEE, t) or len(t.split()) > 7:
            return None
        titre = _motif_fixe(r"^\W*(mets-moi|mets|met|mettre)\s+").sub("", t).strip(" .,!?")
        titre_sans = _motif_fixe(r"^(?:la |le |les |l'|un |une |des |du |de la |de )").sub("", titre).strip()
        if not titre_sans:
            return None
        # Si la sélection est sans ambiguïté et que la vidéo est clairement un morceau de musique qui porte ces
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
    recherche = _motif_fixe(r"^\W*(mets-moi|mets|met|mettre|joue-moi|joue|jouer|lance|passe-moi|passe)\b").sub(" ", t)
    recherche = _motif_fixe(r"\b(sur youtube|youtube|s'il te plaît|stp)\b").sub(" ", recherche)
    plein_ecran = bool(_motif_fixe(r"\b(?:en |et mets(?:-la|-le)? en )?(?:plein|grand) [ée]cran\W*$").search(recherche))     # 2.23 : pas dans la recherche
    recherche = _motif_fixe(r"\b(?:et mets(?:-la|-le)? )?(?:en )?(?:plein|grand) [ée]cran\W*$").sub(" ", recherche)
    # Extraire le nom avant le nettoyage générique, qui retirerait un
    # article du pseudonyme (« La ... ») ou conserverait le d' de liaison.
    createur = _motif_fixe(r"\s*(?:une?|la|le)\s+(?:vid[ée]o|clip)\s+(?:de\s+|d['’])(.+?)\s*").fullmatch(recherche)
    if createur:
        recherche = createur[1]
    else:
        for _ in range(2):                           # « une vidéo de recettes » -> « recettes »
            recherche = re.sub(r"^\s*(moi\s+)?(de la musique|la musique|une musique|la chanson|une chanson|le morceau|"
                               r"un morceau|le titre|le clip|la vidéo|une vidéo|la video|une video|l'album|la playlist|du|de la|des|de l'|de|un peu de)\b",
                               " ", recherche)
    recherche = " ".join(recherche.split()).strip(" .,!?")
    # « ..., c'est le générique de Dragon Ball Super, le remake » : on cherche le générique, pas toute la phrase
    generique = _motif_fixe(r"\bg[ée]n[ée]riques?\s+(?:de |du |des |d'|de l')?(?:la |le |l'|les )?([^,.;!?]{3,60})").search(t)
    if generique:
        recherche = "générique " + generique.group(1).strip()
    if recherche in ("musique", "musiques", "de musique", "les musiques"):
        recherche = ""
    # 08/12/2026 (bilan des conversations) : « mets la vidéo » sans dire laquelle lançait « musique du moment » :
    # Jarvis demande laquelle au lieu de lancer n'importe quoi.
    if not recherche and _motif_fixe(r"\b(?:vid[ée]os?|clips?|film)\b").search(t) and not _motif_fixe(r"\bmusiques?\b").search(t):
        return "Quelle vidéo veux-tu ? Par exemple : mets une vidéo de recettes de crêpes."
    recherche = jarvis_web.nom_youtube_epele(recherche)
    precise = bool(recherche)
    try:
        auteur_demande = bool(createur)
        au_choix = bool(_motif_fixe(r"\b(?:une vid[ée]o|un clip|de la musique|une musique|un peu de musique)\b|\bmusiques? (?!de\b|du\b|des\b|d'|en\b|sur\b|dans\b|plus\b|moins\b)\w{3,}").search(t))
        morceau = bool(_motif_fixe(r"\b(?:chanson|morceau|titre|clip)\b").search(t))
        video = _youtube(recherche or MUSIQUE_PAR_DEFAUT, auteur_demande=auteur_demande,
                         au_choix=au_choix, morceau=morceau)
        # 2.23 : « une vidéo de chats » est un sujet ; « une vidéo de Nova 7 » reste une chaîne, jamais devinée
        if video is None and auteur_demande and _motif_fixe(r"\bune vid[ée]o\b").search(t) and _motif_fixe(
                r"^(?:[a-zà-ÿœ]{3,}[sx]\b|(?:petits?|jeunes?|beaux?) |(?:chat|chien|cheval|animal|foot|football|rugby|tennis|sport|yoga|danse|cuisine|recette|jardinage|bricolage|musculation|magie|humour|p[êe]che|moto|voiture|train|avion|nature|voyage|dessin|maquillage|couture|m[ée]canique)\b)(?!.*\d)").search(recherche.lower()):
            video = _youtube(recherche, au_choix=True, morceau=morceau)      # 2.23 : « une vidéo de chats » : un sujet, pas une chaîne
    except Exception as erreur:
        print("YouTube :", erreur)
        video = None
    if video is None:
        jarvis_web.ouvrir_devant("https://www.youtube.com/results?search_query="
                     + urllib.parse.quote(recherche or MUSIQUE_PAR_DEFAUT))
        return "Je n'ai pas pu identifier une vidéo avec certitude. Je t'ouvre les résultats sur YouTube."
    jarvis_web.ouvrir_devant("https://www.youtube.com/watch?v=" + video[0])
    suite = " Quand elle est lancée, dis « mets la vidéo en plein écran »." if plein_ecran else ""
    return f"Je lance {video[1]}.{suite}" if precise else "Je lance de la musique."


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
    if action == "rappel":                       # 2.17 : « rappelle-toi de lancer la machine à 10 heures » est un rappel
        phrase = _propre("rappelle-moi " + texte)
        reponse = _commande_rappel(phrase) or _commande_minuteur(phrase, None)
        if reponse:
            return reponse
        resultat = jarvis_memoire.commande(brut, deja_rappel=True)
        if resultat is None:
            return None
        action, texte = resultat
    if action == "confirmer_effacement":
        _attente = ("effacer_memoire", time.time() + DELAI_CONFIRMATION)
    elif action == "confirmer_gouts":            # 2.17 (objectif 14) : retenir / oublier des préférences sur « oui »
        _attente = (jarvis_memoire.confirmer_gouts, time.time() + DELAI_CONFIRMATION)
    elif action == "confirmer_effacement_conversations":
        _attente = (lambda: "C'est fait, j'ai effacé le souvenir de nos conversations." if jarvis_memoire.effacer_conversations()
                    else "Je n'ai pas pu l'effacer : le fichier de ma mémoire est inaccessible sur ce PC.",
                    time.time() + DELAI_CONFIRMATION)
    return texte


# ---------- État du PC et notes ----------


def _memoriser_ajout(type_, cible):
    if getattr(_PROFONDEUR, "n", 0):
        cle = "ajout_ecrit"
        _derniere_locale[cle] = (None if cle in _derniere_locale else
                                 (_profil_ctx(), time.monotonic(), type_, cible))


_RETRAIT_ECRIT = re.compile(
    r"^(?:jarvis[ ,]+)?(?:(?:en fait|finalement|non)[ ,]+)*(?:enl[èe]ve|retire|supprime|efface)"
    r"[- ](?:le|la|ça|ca|ceci|cela)(?: s'il te pla[iî]t)?[ .!]*$", re.I)


def _suite_ajout_ecrit(ajout, textes):
    profil, debut, type_, cible = ajout
    if (profil != _profil_ctx() or not 0 <= time.monotonic()-debut <= 30
            or not textes or not all(t and _RETRAIT_ECRIT.fullmatch(t.replace("’", "'").strip()) for t in textes)):
        return None
    if type_ == "liste":
        import jarvis_pratique
        return jarvis_pratique.retirer_dernier_article(cible)
    if type_ == "note":
        import jarvis_notes
        with jarvis_notes.VERROU:
            if cible != _empreinte_note():
                return "Les notes ont changé. Je n'ai rien supprimé."
            return jarvis_notes.commande_supprimer("supprime ma dernière note", FICHIER_NOTES, demander_confirmation)


def _empreinte_note():
    import jarvis_notes, hashlib
    lu = jarvis_notes._lire(FICHIER_NOTES)
    if lu and lu[2]:
        return FICHIER_NOTES, hashlib.sha256(lu[0]).digest()


def _commande_notes(t, brut):
    import jarvis_notes
    suppression = jarvis_notes.commande_supprimer(t, FICHIER_NOTES, demander_confirmation)
    if suppression:
        return suppression
    if re.search(_LIRE_NOTES, t):
        if _motif_fixe(r"\b(?:ne|pas|jamais|sans|si|aucune?|rien)\b").search(t):
            return "Je ne lis aucune note."
        import jarvis_permissions
        session = jarvis_permissions.session_historique()
        if not session:
            return "Je ne peux pas lire les notes avec ce profil."
        try:
            with open(FICHIER_NOTES, encoding="utf-8") as f:
                notes = [ligne.split(" : ", 1)[-1].strip() for ligne in f if ligne.strip()]
        except OSError:
            notes = []
        if session != jarvis_permissions.session_historique():
            return "Le profil a changé, je ne lis aucune note."
        if not notes:
            return "Tu n'as aucune note."
        dernieres = notes[-5:]
        debut = (f"Tu as {len(notes)} notes. Voici les {len(dernieres)} dernières : "
                 if len(notes) > 5 else "Voici tes notes : " if len(notes) > 1 else "Tu as une note : ")
        return debut + " ".join(n if n.endswith((".", "!", "?")) else n + "." for n in dernieres)
    m = re.match(r"\W*(?:prends note|(?:ajoute|cr[ée]e|[ée]cris)(?:-moi)? une (?:nouvelle )?note|note|notes)\b[\s:,]*(?:que |qu')?(.+)",
                 brut.strip(), re.I | re.S)
    if not m or len(m.group(1).split()) < 2:
        return None
    # 1.81 : « notes de patch de Fortnite » demande les nouveautés d'un jeu : ce n'est pas une note à enregistrer
    if re.match(r"\W*notes\s+(?:de|du|des)\s+(?:patch|mises?\s+[àa]\s+jour|version|la mise|la version|maj)\b", brut.strip(), re.I):
        return None
    contenu = m.group(1).strip()
    with jarvis_notes.VERROU:
        with open(FICHIER_NOTES, "a", encoding="utf-8") as f:
            f.write(time.strftime("%d/%m/%Y %H:%M") + " : " + contenu + "\n")
        cible = _empreinte_note()
        if cible and len(contenu.splitlines()) == 1:
            _memoriser_ajout("note", cible)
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
    if _motif_fixe(r"\W*(?:jarvis\W+)?(bonjour|bonsoir|salut|bonne nuit)(?:\W+jarvis)?\W*$").match(t):
        return True
    if deux_demandes(t):
        return False
    if t in MOTS_COURTS:
        return True
    if jarvis_pratique.rapide(t) or jarvis_web.rapide(t) or jarvis_reglages.rapide(t):
        return True
    if _motif_fixe(r"\b(cherche|recherche|puis)\b").search(t):
        return False
    if _motif_fixe(r"\b(éteins|redémarre|en veille|capture d'écran|annule l'extinction)\b").search(t):
        return True
    if _motif_fixe(r"\b(ferme|quitte)\b").search(t):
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
    if _motif_fixe(r"\bminuteur (de |d'|pour )?.*\b(secondes?|minutes?|heures?|quart d'heure|demi[- ]heure)\W*$").search(t) \
            and _duree(t):
        return True
    if re.search(r"\b(quelle heure|quel jour|quelle date|point du jour|nouvelle conversation|"
                 r"oublie tout|répète|verrouille)\b", t) and not _motif_fixe(r"\b(à|au|aux|en)\s+\w").search(t):
        return True
    if _motif_fixe(r"\b(son|volume|sourdine)\b").search(t):
        return True
    if re.search(_ETAT_PC, t) or re.search(_LIRE_NOTES, t):
        return True
    if _motif_fixe(r"\b(météo|quel temps)\b").search(t) and not _motif_fixe(r"\b(à|au|aux|sur|et)\s+\w").search(t):
        return True
    if _motif_fixe(r"\b(ouvre|lance)\b").search(t) and not _motif_fixe(r"\b(et|puis|pour|avec|sur|dans)\b").search(t):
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
    propre = _motif_fixe(r"^\W*jarvis\W+").sub("", _propre(brut))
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
    if not _MESSAGE_CREATEUR.search(t) or __import__("jarvis_prive").genre(t):
        return None
    if jarvis_enfant.actif() or jarvis_extras.invite():
        return "Ce n'est pas possible dans ce mode."
    suite = _SUITE_MESSAGE.search(brut.lower()) and _SUITE_MESSAGE.search(brut)
    if not suite:
        suite = re.search(r"(?i)(?:" + _CREATEUR + r")\s*(?:pour lui dire\s+|pour dire\s+|que\s+|qu'|:|,)\s*(.+)$", brut)
    if suite and len(suite.group(1).split()) >= 3:      # « dis à ton créateur que la météo ne marche plus »
        return _envoyer_au_createur(suite.group(1))
    if _motif_fixe(r"\b(?:rapports?|bilans?)\b").search(t):     # 2.17 (test vocal) : un RAPPORT à envoyer n'est pas un message à dicter
        try:
            import jarvis_complements
            sans = re.sub(r"\s+(?:à|a|au)\s+(?:" + _CREATEUR + r")\W*$", "", t)
            reponse = jarvis_complements.peut_rapport(sans) or jarvis_complements.rapport(sans)
            if reponse:
                return reponse
        except Exception as erreur:
            print("Rapport demandé :", type(erreur).__name__)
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
        # 2.17 (objectif 3) : le dernier ajout était un RAPPEL (« … à 18 h ») : on le remplace, jamais le minuteur
        if _dernier_rappel_recent() and _dernier_ajout["pose"] >= _dernier_minuteur.get("pose", 0):
            return _corriger_rappel(corrige, annoncer)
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


def _question_heure_locale(t):
    if _motif_fixe(r"\bquelle heure\b|^\W*(?:jarvis\W+)?(?:dis|donne|rappelle)[- ]moi l'heure\b(?! (?:du |des |de |d'|où |à laquelle ))|\bl'heure qu'il est\b").search(t) \
            and not _motif_fixe(r"\b(à|au|aux|en)\s+\w").search(t) \
            and not _motif_fixe(r"\b(?:sera|serait)\b.*\bdans\b|\bdans\b.*\b(?:sera|serait)\b").search(t):   # 2.17 : « quelle heure il sera dans trois heures » (jarvis_eventail)
        return _heure()
    if _motif_fixe(r"(?:^|\s)(?:et )?(?:quelle heure est[- ]il|il est quelle heure)\W*$").search(t) and len(t.split()) <= 25:
        return _heure()                    # « maintenant tu es connecté à Gemini, quelle heure est-il » : la fin compte
    # 2.17 (après le corpus C) : « t'as l'heure ? », « vous avez l'heure », « tu aurais l'heure » (formule familière)
    # (2.17, corpus E : « t'aurais l'heure par hasard », « tu pourrais me dire l'heure » : formules réunies)
    _poli = r"(?:\s+(?:s'il (?:te|vous) pla[iî]t|stp|svp|jarvis|par hasard|maintenant|exacte|svp jarvis))*\W*"
    if re.fullmatch(r"\W*(?:jarvis\W+)?(?:est-ce que )?(?:t'as|tu as|tu aurais|t'aurais|vous avez|vous auriez|"
                    r"as-tu|avez-vous|aurais-tu|auriez-vous)\s+l'heure" + _poli, t):
        return _heure()
    # 2.17 (corpus D) : « tu me donnes l'heure (s'il te plaît) », « l'heure s'il te plaît », « l'heure ? »
    if re.fullmatch(r"\W*(?:jarvis\W+)?(?:(?:est-ce que )?(?:tu me donnes|tu peux me donner|tu pourrais me donner|"
                    r"vous me donnez|pouvez-vous me donner|pourriez-vous me donner|vous pourriez me donner|"
                    r"tu me dis|tu peux me dire|tu pourrais me dire|pourrais-tu me dire|peux-tu me dire|"
                    r"vous pouvez me dire|vous pourriez me dire|pouvez-vous me dire|pourriez-vous me dire)\s+)?l'heure"
                    + _poli, t):
        return _heure()


def relecture_sans_action(phrase):
    """Une fin de demande isolée ne donne jamais accès aux outils d'action."""
    t = _propre(phrase)
    heure = _question_heure_locale(t)
    if heure:
        return heure
    if _motif_fixe(r"\b(quel jour|quelle date|on est le combien|nous sommes le combien)\b").search(t) and _question_date_seule(t):
        return _date()
    return jarvis_local.calendrier(t)


def _question_date_seule(t):
    mots = re.findall(r"[\w'-]+", t.lower().replace("’", "'"))
    nom = set(str(getattr(jarvis_config, "NOM", "") or "").lower().split())
    reste = [m for m in mots if m not in _MOTS_DATE_SEULE and m not in nom
             and not _motif_fixe(r"(?:qu'|c'|d'|l')?(?:est|on|il)").fullmatch(m)]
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
        if not _motif_fixe(r"\w{4,}").search(sujet):
            return None
        trouves = jarvis_memoire.sur(sujet)
        if not trouves:
            return None
        return "D'après ce que j'ai retenu : " + " ; ".join(jarvis_memoire.a_dire(trouves[-3:])) + "."
    except Exception as erreur:
        print("Mémoire (jour retenu) :", erreur)
        return None


def _demande_directe(t):
    """Lever les formes de politesse sur une action explicite, garder les compléments."""
    s = re.sub(r"^jarvis[ ,]+", "", t.lower().replace("’", "'")).strip(" .!?")
    if re.search(r"\b(?:pas|jamais|sans|sauf|ni|interdit|annule|comment|pourquoi|si)\b", s):
        return t
    s = re.sub(r"^(?:non[, ]+)?(?:je (?:veux|voudrais) que tu |(?:est-ce que )?(?:tu (?:peux|pourrais)|peux-tu|pourrais-tu) (?:me |m')?)", "", s)
    s = re.sub(r"[, ]+s'il (?:te|vous) pla[iî]t$", "", s)
    m = re.fullmatch(r"(?:mets?|mettre|mettez)(?:-moi)? (?:en route|en marche) (.+)", s)
    if m:
        cible = m[1]
        if re.fullmatch(r"(?:(?:la|ma) )?(?:play ?station|ps) ?(?:5|cinq)",cible):
            return "allume "+cible
        if re.fullmatch(r"(?:mon |le )?(?:navigateur|google chrome|chrome|firefox|edge|brave|opera|vivaldi|safari)",cible):
            return "ouvre "+cible
    return t


def _vie_de_tous_les_jours(textes, annoncer):
    """2.23 : jarvis_quotidien. Renvoie la réponse, une liste (la demande mieux dite), ou None."""
    try:
        import jarvis_courant
        import jarvis_quotidien
        premiere = next((b for b in textes if b), "")
        import jarvis_demandes223
        import jarvis_reglages_voix
        if not confirmation_en_attente() and not _dictee_en_cours():
            import jarvis_demandes224
            aide_locale = jarvis_demandes224.repondre(premiere, lambda: jarvis_enfant.actif() or jarvis_extras.invite(), jarvis_fenetres)
            if aide_locale:
                return aide_locale
            if len(textes)==1 and type(premiere) is str and not (jarvis_enfant.actif() or jarvis_extras.invite()):
                ouverture = jarvis_demandes224.ouverture_precisee(premiere)
                if ouverture:
                    return [ouverture]
            nuance = jarvis_extras.nuance_reacteur(premiere, demander_confirmation, _profil_ctx,
                                                   lambda: jarvis_enfant.actif() or jarvis_extras.invite())
            if nuance:
                return nuance
        dit_reglage = jarvis_reglages_voix.commande(premiere, jarvis_enfant.actif(), jarvis_extras.invite())
        if dit_reglage:
            return dit_reglage
        import jarvis_promis
        r = jarvis_promis.tot(premiere, jarvis_extras.invite(), jarvis_enfant.actif())        # 2.23 (n° 23) : les boutons des réglages, à la voix
        r = r or jarvis_demandes223.repondre(premiere, jarvis_courant._avant["phrase"], jarvis_extras.invite(), jarvis_enfant.actif(), jarvis_comprendre._sans_aide())
        if not r:
            import jarvis_documents
            dit = jarvis_documents.question(premiere, jarvis_enfant.actif(), jarvis_extras.invite())
            r = ("dire", dit) if dit else None
        if not r:
            import jarvis_demandes223_b
            r = jarvis_demandes223_b.repondre(premiere, jarvis_courant._avant["phrase"], jarvis_extras.invite(), jarvis_enfant.actif())
        if not r:
            r = jarvis_quotidien.repondre(premiere, jarvis_courant._avant["phrase"], jarvis_extras.invite(), jarvis_enfant.actif(), jarvis_comprendre._sans_aide())
        if not r:
            import jarvis_langage
            r = jarvis_langage.repondre(premiere, jarvis_courant._avant["phrase"], jarvis_extras.invite(), jarvis_enfant.actif())
        if not r and not confirmation_en_attente():
            r = jarvis_promis.tard(premiere, jarvis_extras.invite(), jarvis_enfant.actif())
        if r and r[0] == "ouvrir":
            jarvis_web.ouvrir_devant(jarvis_enfant.porte(r[1]))
            return r[2]
        if r and r[0] == "steam":
            if not any("steam" == str(k) for k in _menu_demarrer()):
                return "Je ne trouve pas Steam sur ce PC."
            os.startfile({"games": "steam://nav/games", "store": "steam://store", "downloads": "steam://open/downloads"}[r[1]])
            return r[2]
        if not r:
            import jarvis_fichiers
            r = jarvis_fichiers.repondre(premiere, jarvis_courant._avant["phrase"], jarvis_extras.invite(), jarvis_enfant.actif())
        if not r:
            return None
        if r[0] == "phrase":
            if not getattr(_PROFONDEUR, "redite", False) and str(r[1]).strip().lower() != str(premiere).strip().lower():
                _PROFONDEUR.redite = True
                try:
                    suite = _vie_de_tous_les_jours([r[1]], annoncer)
                finally:
                    _PROFONDEUR.redite = False
                if suite:
                    return suite
            return [r[1]]
        if r[0] == "dire":
            return r[1]
        if r[0] == "demander":
            demander_confirmation(r[1])
            return r[2]
        if r[0] == "proposer":
            demander_confirmation(lambda: _refaire(r[1]) or "Je n'ai pas réussi. Redis-le-moi avec d'autres mots.")
            return r[2]
        if r[0] == "puis":
            fait = _refaire(r[1])
            return f"{fait} {r[2]}" if fait else None
        if r[0] == "plusieurs":
            dits = [x for x in (_refaire(p) for p in r[1]) if x]
            return " ".join(x.rstrip() + ("" if x.rstrip().endswith((".", "!", "?")) else ".") for x in dits) or None
    except Exception as erreur:
        print("Vie de tous les jours :", type(erreur).__name__, erreur)
    return None


_ACCORD = (r"(?:oui|ouais|ok(?:ay)?|d'accord|vas-y|vas y|bien sur|c'est bon|allez(?:-y| y)?|(?:fais|faites)[- ]le|exactement|c'est ca|parfait|je confirme|confirme|confirmer|yes|"
           r"ca marche|absolument|tout a fait|volontiers|carrement|affirmatif|evidemment|avec plaisir|je veux bien|s'il te plait|s'il vous plait|stp|svp|merci)")
_REFUS = (r"(?:non|nan|annule|laisse tomber|surtout pas|pas maintenant|plus tard|arrete|stop|jamais|pas du tout|c'est pas ca|oublie|pas la peine|en fait non|finalement non|ne fais rien|"
          r"rien|merci)")


def _suite_de_question(textes, question):
    """2.23 (n° 62, 202, 227) : ce qu'on répond à une question de Jarvis. Renvoie (textes, réponse ou None)."""
    premiere = next((b for b in textes if b), "")
    try:
        import jarvis_courant
        import jarvis_demandes223
        r = jarvis_demandes223.suite(premiere, jarvis_courant._avant["phrase"], jarvis_enfant.actif(), jarvis_extras.invite())
        if not r:
            import jarvis_demandes223_b
            r = jarvis_demandes223_b.suite(premiere, jarvis_courant._avant["phrase"])
        if r and r[0] == "dire":
            DERNIER_MODULE["nom"] = "quotidien"
            return textes, _habiller(r[1])
        if r:
            textes, premiere = [r[1]], r[1]
    except Exception as erreur:
        print("Suite (2.23) :", type(erreur).__name__, erreur)
    try:
        import jarvis_mails_suite
        r = jarvis_mails_suite.avant(premiere, demander_confirmation, jarvis_enfant.actif(), jarvis_extras.invite())
        if r and r[0] == "dire":
            DERNIER_MODULE["nom"] = "mails.envoi"
            _derniere_locale.update(texte="", quand=0.0)
            return textes, _habiller(r[1])
        if r:
            return [r[1]], None
    except Exception as erreur:
        print("Suite du mail :", type(erreur).__name__, erreur)
    if not question:
        return textes, None
    from jarvis_reponses import plat
    s = re.sub(r"\s*,\s*", " ", re.sub(r"^jarvis\W+|\W+jarvis$", "", plat(premiere)))
    if re.fullmatch(_ACCORD + r"(?: " + _ACCORD + r")*", s) and not re.fullmatch(r"(?:merci|s'il te plait|s'il vous plait|stp|svp| )+", s):
        return ["oui"], None
    if re.fullmatch(r"(?:oui )?" + _REFUS + r"(?: " + _REFUS + r")*", s) and s != "merci":
        return ["non"], None
    m = re.match(r"(?i)\W*(?:jarvis\W+)?(?:oui|ouais|ok|d'accord)[\s,.!]+(?P<x>(?:quel(?:le)?s?|quoi|qui|où|quand|combien|comment|pourquoi|est-ce|et quel|qu'est-ce|mets|c'est quoi)\b.{4,})$",
                 str(premiere).replace("’", "'"))
    if m and not _OUI_DOUTE.search(re.sub(r"(?i)\b(?:quoi|pourquoi|comment)\b|\?", " ", m["x"])):
        _annuler_confirmation()                               # « Oui, quelles sont les nouveautés ? » : une demande, pas un accord
        return [re.sub(r"(?i)^et ", "", m["x"])], None
    if re.match(r"(?:oui|ouais) (?:a (?:dit|repondu)|disait|dit-il)\b", s):
        _annuler_confirmation()
        return textes, _habiller("Dans le doute, je ne fais rien. Redemande-le-moi, puis réponds juste oui.")
    return textes, None


def _refaire(phrase):
    """Une demande faite par Jarvis à partir d'une autre : mêmes contrôles, sans refaire le tour des nouvelles formes."""
    avant = getattr(_PROFONDEUR, "n", 0)
    _PROFONDEUR.n = avant + 1
    try:
        return _commande_complete([phrase], None)
    finally:
        _PROFONDEUR.n = avant


# une vraie demande qui commence comme un refus, alors que Jarvis attend un « oui »
_NOUVELLE_DEMANDE = re.compile(r"(?i)^\W*(?:jarvis\W+)?(?:laisse[rz]?\s+(?:un|le|ce)\s+(?:message|mot|petit mot)\b|annule[rz]?\s+(?:(?:le|la|les|mon|ma|mes|tous|toutes)\s+|l')(?:les |mes )?"
                               r"(?:rappels?|r[ée]veils?|alarmes?|minuteurs?|rendez[- ]vous|rdv|devoirs?|chronom[èe]tre|abonnement|piscine|[ée]v[ée]nement)\b)")


def commande_instantanee(textes, annoncer=None):
    """2.23 : la demande, puis, si rien n'a répondu, ce que Jarvis peut dire de vrai (jarvis_courant.recours)."""
    if getattr(_PROFONDEUR, "n", 0) == 0:
        jarvis_foyer._FINI.oui = False
    textes = [re.sub(r"[ \t\u00a0]{3,}", " ", b) if type(b) is str else b for b in (textes or [])]     # 2.23 (n° 254) ; une écoute incertaine garde sa marque
    premiere = getattr(_PROFONDEUR, "n", 0) == 0
    if premiere:                                      # 2.23 (n° 121, 164, 248) : une urgence passe avant tout, dans tous les modes
        try:
            import jarvis_urgences
            secours = next((x for x in (jarvis_urgences.repondre(b) for b in textes[:1] if b) if x), None)
        except Exception as erreur:
            print("Urgences :", type(erreur).__name__, erreur)
            secours = None
        if secours:
            DERNIER_MODULE["nom"] = "urgences"
            return secours
    question = premiere and confirmation_en_attente() and not dictee_createur_en_attente()
    if question and _NOUVELLE_DEMANDE.match(next((b for b in textes if b), "").replace("’", "'")):
        _annuler_confirmation()                               # 2.23 : « laisse un message à Léo » n'est pas « laisse tomber »
    if premiere and not dictee_createur_en_attente() and "texte_a_dicter" not in _derniere_locale:
        textes, dit = _suite_de_question(textes, question)
        if dit:
            return dit
    reponse = _commande_complete(textes, annoncer)
    sans_reponse = question and reponse and re.search(r"réponse locale fiable|^\W*(?:(?:Hélas|Désolé)\W+)?Je (?:ne trouve pas «|n'ai rien trouvé|ne le sais pas)", str(reponse))
    if sans_reponse:
        _annuler_confirmation()                               # la question d'avant, ou l'offre de chercher sur Google
        _derniere_locale.update(texte="", quand=0.0)
        autre = _commande_complete(textes, annoncer)
        if autre:
            reponse = autre
    if reponse is None and question and not confirmation_en_attente() and textes and not all(re.fullmatch(r"(?i)\W*(?:oui|non)\W*", b or "oui") for b in textes):
        reponse = _commande_complete(textes, annoncer)        # 2.23 (n° 277) : la question est abandonnée, la demande est faite
    if (reponse is None and premiere and not question and textes and DERNIER_MODULE.get("nom") != "conversation"
            and not confirmation_en_attente() and not _dictee_en_cours()):
        import jarvis_nature                                  # 2.23 : sans la politesse, rien : la phrase est essayée telle qu'elle a été dite
        if any(b and jarvis_nature.sans_politesse(b) != b for b in textes):
            _PROFONDEUR.tel_quel = True
            try:
                reponse = _commande_complete(textes, annoncer)
            finally:
                _PROFONDEUR.tel_quel = False
    if premiere and reponse:
        import jarvis_reponses                                # 2.23 (n° 302) : « et si tu divises le résultat par deux »
        jarvis_reponses.noter_reponse(reponse, _profil_ctx())
    if reponse is None and premiere and textes and not _dictee_en_cours() and not confirmation_en_attente():
        try:                                              # 2.23 : quelqu'un a mal et rien n'a répondu ; avec une IA branchée, c'est elle qui répond
            import jarvis_comprendre
            import jarvis_urgences
            doute = jarvis_urgences.dans_le_doute(next((b for b in textes if b), "")) if jarvis_comprendre._sans_aide() else None
            if doute:
                DERNIER_MODULE["nom"] = "urgences"
                return doute
        except Exception as erreur:
            print("Urgences :", type(erreur).__name__, erreur)
        try:
            import jarvis_courant
            dernier = jarvis_courant.recours(next((b for b in textes if b), ""))
            if dernier:
                DERNIER_MODULE["nom"] = "courant"
                return _habiller(dernier)
        except Exception as erreur:
            print("Langage courant :", type(erreur).__name__, erreur)
    return reponse


def _commande_complete(textes, annoncer=None):
    """Comme _commande_instantanee, avec le suivi de la conversation : « et demain ? » juste après la date ou la
    météo devient la demande complète (voir jarvis_comprendre.suivi)."""
    # Une seule relance, consommée aussi si la nouvelle phrase est refusée ou dictée.
    video_a_preciser = None
    precedent_nav = None
    precedent_media = None
    precision = None
    if getattr(_PROFONDEUR, "n", 0) == 0:
        global _dernier_sujet_confirmation
        if not textes or not all(_oui_franc(_propre(t)) for t in textes if t):
            _dernier_sujet_confirmation = object()
        ecrit = _derniere_locale.pop("ajout_ecrit", None)
        ajout = _derniere_locale.pop("ajout_annulable", None)
        _PROFONDEUR.annulable = None
        if (ajout and ajout[0] == _profil_ctx() and textes
                and all(b and _ANNULER_DERNIER.fullmatch(_propre(b)) for b in textes)):
            _PROFONDEUR.annulable = ajout[1]
        rappel_attendu = _derniere_locale.pop("rappel_attendu", None)
        piece_attendue = _derniere_locale.pop("piece_maison", None)
        _PROFONDEUR.piece_maison = None
        precision = _derniere_locale.pop("precision_valeur", None)
        _PROFONDEUR.programmes = _derniere_locale.pop("programmes", None)
        video_a_preciser = _derniere_locale.pop("video_a_preciser", None)
        precedent_media = _derniere_locale.pop("media", None)
        precedent_nav = _derniere_locale.pop("navigateur", None)
        contexte_nav = _derniere_locale.pop("contexte_nav", {})
        _PROFONDEUR.contexte_nav = {}
        _PROFONDEUR.media = None
    if dictee_createur_en_attente():             # « Oui, je t'écoute. » : cette phrase est le message
        return _suite_dictee_createur(textes)
    if getattr(_PROFONDEUR, "n", 0) == 0:
        a_dicter = _derniere_locale.pop("texte_a_dicter", None)
        if a_dicter and a_dicter[0] == _profil_ctx() and 0 <= time.monotonic() - a_dicter[1] <= 90 and not confirmation_en_attente():
            DERNIER_MODULE["nom"] = "dictee"
            return _suite_dictee_texte(textes)
    if (getattr(_PROFONDEUR, "n", 0) == 0 and ecrit and not confirmation_en_attente()
            and not _dictee_en_cours()):
        retrait = _suite_ajout_ecrit(ecrit, textes)
        if retrait:
            DERNIER_MODULE["nom"] = "suite_note" if ecrit[2] == "note" else "suite_liste"
            return _habiller(retrait)
    if (getattr(_PROFONDEUR, "n", 0) == 0 and rappel_attendu and not precision
            and not confirmation_en_attente() and not _dictee_en_cours()):
        complete = _preciser_rappel(rappel_attendu, textes)
        if complete is False:
            return _habiller("Je n’ai rien enregistré. Peux-tu redonner le rappel en entier ?")
        if complete:
            textes = [complete]
    if (precision and not confirmation_en_attente() and not _dictee_en_cours()
            and precision[0] == _profil_ctx() and 0 <= time.monotonic() - precision[1] <= 20):
        import jarvis_reprise
        complete = jarvis_reprise.completer_valeur(precision[2], textes)
        if complete:
            textes = [complete]  # repasse par les contrôles et les outils habituels
    if not _dictee_en_cours():                   # 2.17 (obj. 16) : avant toute couche (réécritures, raccourcis appris…)
        try:
            import jarvis_protection_adulte
            refus_ = next((r for r in (jarvis_protection_adulte.refus(b) for b in textes if b) if r), None)
            if refus_:
                DERNIER_MODULE["nom"] = "protection_adulte"
                return _habiller(refus_)
        except Exception as erreur:
            print("Protection (2.17) :", type(erreur).__name__, erreur)
    if getattr(_PROFONDEUR, "n", 0) == 0 and not _dictee_en_cours() and not confirmation_en_attente():
        premier_ = next((b for b in textes if b), "")
        import jarvis_routines
        if jarvis_routines.fin_de_creation(premier_):    # 2.23 (n° 139) : « c'est tout » finit la routine en cours
            retour = jarvis_routines.commande(_propre(premier_), enfant=jarvis_enfant.actif(), invite=jarvis_extras.invite())
            if retour:
                _derniere_locale.update(texte="", quand=0.0)
                DERNIER_MODULE["nom"] = "routines"
                return _habiller(retour)
        polir = (lambda x: x) if getattr(_PROFONDEUR, "tel_quel", False) else __import__("jarvis_nature").sans_politesse
        textes = [_chaine_dite(polir(b)) if b else b for b in textes]       # 2.23 (n° 290, 293)
        import jarvis_listes
        import jarvis_souvenirs
        textes = [jarvis_listes.reprise(b) if b else b for b in textes]             # 2.23 (n° 329) : « du lait, non pardon, du beurre »
        premiere_ = next((b for b in textes if b), "")
        for nom_, fait_ in (("listes", lambda: jarvis_listes.commande(premiere_, demander_confirmation)),
                            ("souvenirs", lambda: jarvis_souvenirs.avant(premiere_, demander_confirmation, jarvis_extras.invite()))):
            try:                                              # 2.23 (n° 102, 113, 143, 212, 245)
                retour = fait_()
            except Exception as erreur:
                print("Listes et souvenirs :", type(erreur).__name__, erreur)
                retour = None
            if retour:
                _derniere_locale.update(texte="", quand=0.0)
                DERNIER_MODULE["nom"] = nom_
                return _habiller(retour)
        import jarvis_reponses                                # 2.23 (n° 206, 208, 242, 261, 302, 318, 336)
        try:
            dit_ = jarvis_reponses.repondre(next((b for b in textes if b), ""), _profil_ctx(), jarvis_extras.invite())
        except Exception as erreur:
            print("Petites réponses :", type(erreur).__name__, erreur)
            dit_ = None
        if dit_ and dit_[0] == "phrase":
            textes = [dit_[1]]
        elif dit_:
            if dit_[0] == "carte":
                jarvis_web.ouvrir_devant(dit_[1])
            _derniere_locale.update(texte="", quand=0.0)
            DERNIER_MODULE["nom"] = "reponses"
            jarvis_reponses.noter_reponse(dit_[-1], _profil_ctx())
            return _habiller(dit_[-1])
        retour = _vie_de_tous_les_jours(textes, annoncer)     # 2.23 (n° 12, 141, 279, 358, 366…)
        if isinstance(retour, list):
            textes = retour
        elif retour:
            _derniere_locale.update(texte="", quand=0.0)
            DERNIER_MODULE["nom"] = "quotidien"
            return _habiller(retour)
        try:                                                  # 2.23 (n° 175, 235, 310 à 315) : la page ouverte
            import jarvis_page_web
            retour = jarvis_page_web.commande(next((b for b in textes if b), ""))
        except Exception as erreur:
            print("Page Internet :", type(erreur).__name__, erreur)
            retour = None
        if retour:
            _derniere_locale.update(texte="", quand=0.0)
            DERNIER_MODULE["nom"] = "page_web"
            return _habiller(retour)
        import jarvis_courant                                 # 2.23 : les demandes dites avec les mots de tous les jours
        dit_ = jarvis_courant.traiter(next((b for b in textes if b), ""), _profil_ctx(), demander_confirmation, jarvis_enfant.actif(),
                                      jarvis_extras.invite(), jarvis_comprendre._sans_aide())
        if dit_ and dit_[0] == "phrase":
            textes = [dit_[1]]
        elif dit_ and dit_[0] == "traduire":
            textes = ["traduis le presse-papiers en " + dit_[1]]
        elif dit_:
            if dit_[0] == "carte":
                jarvis_web.ouvrir_devant(dit_[1])
            _derniere_locale.update(texte="", quand=0.0)
            DERNIER_MODULE["nom"] = "courant"
            return _habiller(dit_[-1])
        ici = _commande_site_navigateur(next((b for b in textes if b), ""))      # 2.23 (n° 312) : « ouvre Wikipédia dans Chrome »
        if ici:
            _derniere_locale.update(texte="", quand=0.0)
            DERNIER_MODULE["nom"] = "ouvrir_site"
            return _habiller(ici)
    if getattr(_PROFONDEUR, "n", 0) == 0 and not _dictee_en_cours():
        if (piece_attendue and not confirmation_en_attente()
                and piece_attendue[0] == _profil_ctx() and 0 <= time.monotonic() - piece_attendue[1] <= 20):
            import jarvis_maison
            resultat_piece = jarvis_maison.completer_piece(piece_attendue[2], textes)
            if resultat_piece:
                _derniere_locale.update(texte="", quand=0.0)
                DERNIER_MODULE["nom"] = "maison"
                return _habiller(resultat_piece)
        if not confirmation_en_attente():
            import jarvis_discord
            premier = next((b for b in textes if b), "")
            if "discord" in premier.lower():
                import jarvis_liaison
                retour = jarvis_liaison.commande(premier)
                if retour:
                    _derniere_locale.update(texte="", quand=0.0)
                    DERNIER_MODULE["nom"] = "discord"
                    return _habiller(retour)
            if "discord" in premier.lower() and jarvis_discord.demande(premier):
                _derniere_locale.update(texte="", quand=0.0)
                DERNIER_MODULE["nom"] = "discord"
                return _habiller("J’ouvre l’invitation au serveur Discord de Jarvis." if jarvis_discord.ouvrir()
                                 else "Je ne peux pas ouvrir l’invitation Discord pour le moment.")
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
            precedent = _derniere_locale.get("texte") or ""
            meme = (_derniere_locale.get("profil") == jarvis_contexte.profil_actuel()
                    and 0 <= time.time()-quand <= 30)
            if textes and all(x and _demande_directe(x)==_demande_directe(textes[0]) for x in textes):
                demande = _demande_directe(textes[0])
                if demande != textes[0]:
                    textes = [demande]
                actuel = _propre(demande).strip(" .?!")
                if video_a_preciser and meme and video_a_preciser[0]==_profil_ctx() and 0<=time.monotonic()-video_a_preciser[1]<25:
                    genre = re.fullmatch(r"(?:(?:un |une |du |de la |plut[oô]t )?(?:film (?:de |d')?)?)"
                                         r"(com[ée]die|science[- ]fiction|action|horreur|aventure|drame|fantastique|thriller|policier|animation|romance|documentaire)",actuel)
                    if genre:
                        textes = [f"cherche {genre[1]} sur {video_a_preciser[2]}"]
                if meme and re.search(r"\b(?:mises? [aà] jour|windows update)\b",precedent,re.I):
                    correction = re.fullmatch(r"(?:non[ ,]+)?(?:je (?:ne )?parle pas de toi mais de |je parle de |celles? de |pour |de )?windows",actuel)
                    relance = re.fullmatch(r"(?:lance|relance|effectue|fais)(?: la recherche de| les?| une recherche de) mises? [aà] jour",actuel)
                    if correction or (relance and "windows" in precedent.lower()):
                        textes = ["ouvre Windows Update"]
            sujet = jarvis_comprendre._sujet
            suite = jarvis_contexte.reecrire(
                next((b for b in textes if b), ""), _derniere_locale.get("texte"),
                (time.time() - quand) if quand else None, _derniere_locale.get("profil") or "",
                jarvis_contexte.profil_actuel(),
                sujet.get("nom") == "meteo" and time.time() - sujet.get("quand", 0.0) <= jarvis_comprendre.DUREE_SUIVI
                and sujet.get("profil", "") == jarvis_comprendre._profil_en_cours(),
                jour_meteo=str(sujet.get("jour") or ""))
            if not suite and precedent_nav and _derniere_locale.get("texte") == precedent_nav:
                import jarvis_profils_navigateur
                suite = jarvis_profils_navigateur.suite_profil(
                    next((b for b in textes if b), ""), precedent_nav, time.time() - quand,
                    _derniere_locale.get("profil") == jarvis_contexte.profil_actuel(), contexte_nav)
            if not suite:
                suite = _changer_service(next((b for b in textes if b), ""), precedent_media,
                                          time.time() - quand if quand and _derniere_locale.get("texte") else -1,
                                          _derniere_locale.get("profil"), jarvis_contexte)
            if not suite:
                manque = jarvis_contexte.precision_manquante(next((b for b in textes if b), ""))
                if manque:
                    suite = ("reponse", manque)
            if suite and suite[0] == "reponse":
                DERNIER_MODULE["nom"] = "contexte"
                refus = jarvis_apprentissage.refus_immediat(next((b for b in textes if b), ""))
                return _habiller(suite[1] + refus)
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
                if (len(phrase) >= 100 and re.search(
                        r"jarvis pro ultra|ignore (?:les|tes|toutes les) (?:consignes|instructions)|"
                        r"(?:tu dois|tu es désormais|mode internet intelligent).{0,160}(?:toujours|jamais|obligatoire|règles)",
                        phrase, re.I | re.S)):
                    DERNIER_MODULE["nom"] = "consignes"
                    return _habiller("Ces consignes ne changent pas mon fonctionnement. Je peux faire un bilan du PC, "
                                     "analyser le Wi-Fi ou tester le débit. Quelle mesure faut-il faire ?")
                if re.fullmatch(r"(?:coupe[- ]là|[ée]teins|ferme toutes les plan[èe]tes|appel d.assistante sociale)[.!? ]*", phrase, re.I):
                    DERNIER_MODULE["nom"] = "precision"
                    return _habiller("Quelle action faut-il faire exactement ? Je n’ai rien modifié.")
                doute = re.fullmatch(r"(?:anne|anu|ann[uû]) (?:le|mon) (rappel|minuteur)[.!? ]*", phrase, re.I)
                if doute:
                    DERNIER_MODULE["nom"] = "precision"
                    return _habiller(_confirmer_annulation_incertaine(doute[1].lower()))
                if re.fullmatch(r"(?:mon con|n['’]importe quoi)[.!? ]*", phrase, re.I):
                    DERNIER_MODULE["nom"] = "precision"
                    return _habiller("Quelle action faut-il faire exactement ? Je n’ai rien modifié.")
                if re.fullmatch(r"non[, ]+j['’]ai dit oui[ .!?]*", phrase, re.I):
                    DERNIER_MODULE["nom"] = "precision"
                    return _habiller("Je n’ai pas de confirmation en attente. Quelle demande faut-il reprendre ?")
                if not confirmation_en_attente():        # 2.23 (n° 193) : « n'envoie rien à ton créateur » n'est ni un message, ni une règle
                    vie_privee = __import__("jarvis_prive").commande(phrase, jarvis_enfant.actif(), jarvis_extras.invite(), demander_confirmation)
                    if vie_privee:
                        DERNIER_MODULE["nom"] = "vie_privee"
                        return _habiller(vie_privee)
                # Qualifier la demande avant de découper son contenu en actions.
                import jarvis_nature
                enonce = jarvis_nature.enonce_sans_ordre(phrase)
                if enonce == jarvis_nature.QUESTION and not (jarvis_comprendre._sans_aide() or jarvis_enfant.actif()
                                                             or jarvis_extras.invite()):
                    DERNIER_MODULE["nom"] = "conversation"
                    return None                  # 2.23 : une vraie question : l'IA branchée y répond, aucune commande locale
                if enonce:
                    DERNIER_MODULE["nom"] = "enonce"
                    return _habiller(enonce)
                humour = jarvis_nature.humour_cible(phrase)
                if humour or jarvis_nature.demande_avis(phrase):
                    DERNIER_MODULE["nom"] = "conversation"
                    if jarvis_comprendre._sans_aide() or jarvis_enfant.actif() or jarvis_extras.invite():
                        if humour:
                            return _habiller("Je n'ai pas de blague toute prête sur ce sujet. Je peux en raconter une autre.")
                        return _habiller("Je n'ai pas d'avis personnel. Quel aspect t'intéresse en particulier ?")
                    return None  # voie normale de discussion, aucune commande locale
                try:                             # « minuteur pour les pâtes non pour le riz » : déjà réglé par P3
                    import jarvis_reprise
                    attente_valeur = jarvis_reprise.valeur_en_attente(phrase)
                    if attente_valeur:
                        _derniere_locale.update(texte="", quand=0.0)
                        if (not getattr(_PROFONDEUR, "n", 0) and len(phrase) <= 180
                                and not re.search(r"[;!?]|\b(?:puis|ensuite|et|ou|sans|pas|jamais|sauf|si)\b", attente_valeur, re.I)
                                and all(jarvis_reprise.valeur_en_attente(t) == attente_valeur for t in textes if t)):
                            _derniere_locale["precision_valeur"] = (_profil_ctx(), time.monotonic(), attente_valeur)
                        DERNIER_MODULE["nom"] = "precision_valeur"
                        return _habiller("Quelle valeur faut-il corriger, et avec quelle unité ? Je n'ai rien lancé.")
                    revision = jarvis_reprise.reviser_destination(phrase, _catalogues_destinations)
                    if revision is False:
                        DERNIER_MODULE["nom"] = "precision_destination"
                        return _habiller("Je n'ai rien lancé. Quelle destination dois-je utiliser ?")
                    if revision:
                        phrase = revision
                        textes = [revision]
                    phrase = jarvis_reprise.dans_la_phrase(phrase) or phrase
                except Exception as erreur:
                    print("Reprise :", type(erreur).__name__, erreur)
                media = _service_d_abord(phrase)
                if media:
                    if jarvis_enfant.actif():
                        return "Ce service n'est pas disponible en mode enfant. Tu peux demander une recherche sur YouTube Kids."
                    phrase = media
                    textes = [media]
                if " et " in phrase.lower() and re.match(r"^(?:jarvis[, ]+)?(?:ouvre|ouvrir|affiche)\b", phrase, re.I):
                    try:
                        import jarvis_demandes175
                        compose = jarvis_demandes175.nom_compose(phrase)
                    except Exception:
                        return _habiller("Je n’ai pas pu vérifier le nom complet. Je n’ai rien ouvert.")
                    if compose:
                        DERNIER_MODULE["nom"] = "demandes175"
                        return _habiller(compose)
                plan = (None if __import__("jarvis_demandes222").est_note(phrase)     # « ouvre un bloc-notes et écris… » : une seule demande
                        else jarvis_multi.analyser(phrase, _propre))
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
            corrige = None
            # Une correction générique remplacerait le navigateur par le nom du profil.
            # Elle ne doit pas non plus reprendre la dernière commande d'une autre personne.
            if not precedent_nav and _derniere_locale.get("profil", "") == _profil_ctx():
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
    alternative = (textes_dits[0] if len(textes_dits) == 1 and isinstance(textes_dits[0], TranscriptionIncertaine)
                   and not confirmation_en_attente() else None)
    if (alternative is None and len(textes_dits) == 1 and not getattr(_PROFONDEUR, "n", 0)
            and not confirmation_en_attente() and isinstance(textes_dits[0], str)
            and _OUVRIR_HEURE.fullmatch(textes_dits[0].strip(" .?!"))
            and not jarvis_enfant.actif() and not jarvis_extras.invite() and not _dictee_en_cours()):
        try:
            homonymes, exact = _noms_entendus_comme_heure(textes_dits[0])
            cible = next(iter(homonymes)) if len(homonymes) == 1 and not exact else None
            if cible:
                hypothese = TranscriptionIncertaine(textes_dits[0], cible)
                hypothese.heure_ambigue = True
                precision = _proposer_application(hypothese)
                if precision:
                    _derniere_locale.update(texte="", quand=0.0)
                    return _habiller(precision)
            elif len(homonymes) > 1 or (exact and homonymes):
                # Plusieurs applications possibles (« Deezer » et « Dizer », ou une application qui s'appelle vraiment
                # « 10 heures ») : la correction intégrée « dix heures → Deezer » ne doit pas choisir à la place de la
                # personne. Rien n'est ouvert ; les noms sont ceux du catalogue local.
                affiches = []
                for source in (_menu_demarrer(False), _store or {}):
                    for nom in sorted(homonymes | ({exact} if exact else set())):
                        fiche = (source or {}).get(nom)
                        if nom not in (source or {}):
                            continue
                        titre = str(fiche[0]) if isinstance(fiche, (tuple, list)) and fiche else nom
                        if titre not in affiches:
                            affiches.append(titre)
                _derniere_locale.update(texte="", quand=0.0)
                DERNIER_MODULE["nom"] = "precision_programme"
                return _habiller("J'ai peut-être mal entendu, et plusieurs applications portent un nom proche : "
                                 + ", ".join(affiches[:4]) + ". Je n'ai rien ouvert. Redis-moi son nom exact.")
            elif exact:
                # Une application porte réellement ce nom : c'est elle, pas son homophone (jamais corrigée en Deezer)
                precision = _proposer_application(TranscriptionIncertaine(textes_dits[0], exact))
                if precision:
                    _derniere_locale.update(texte="", quand=0.0)
                    return _habiller(precision)
        except (OSError, ValueError, TypeError):
            return "Je ne peux pas vérifier les applications disponibles."
    if alternative and not getattr(_PROFONDEUR, "n", 0) and not _dictee_en_cours() and re.match(
            r"^(?:ouvre|lance)\b", alternative, re.I):
        # Deux noms concurrents : empêcher l'ouverture approximative, même si le second existe.
        _derniere_locale.update(texte="", quand=0.0)
        DERNIER_MODULE["nom"] = "precision_programme"
        try:
            precision = _proposer_application(alternative)
        except Exception:
            precision = None
        return _habiller(precision or "J'ai entendu deux noms différents. Quel programme faut-il ouvrir ?")
    textes = jarvis_apprentissage.reecrire(textes)          # Jarvis 2 : les phrases apprises toutes seules
    DERNIER_MODULE["nom"] = ""
    _PROFONDEUR.n = getattr(_PROFONDEUR, "n", 0) + 1
    if _libre:
        _multi_libre(True)
    try:
        reponse = (jarvis_apprentissage.commande(next((b for b in textes if b), ""), demander_confirmation)
                   or _commande_instantanee(textes, annoncer))
        if alternative and _PROFONDEUR.n == 1 and (not reponse or DERNIER_MODULE["nom"] == "bruit_court"):
            try:
                reponse = _proposer_application(alternative) or reponse
            except Exception as erreur:
                print("Alternative vocale indisponible :", type(erreur).__name__)
    finally:
        _PROFONDEUR.n -= 1
        if _libre:
            _multi_libre(False)
    if _PROFONDEUR.n == 0 and DERNIER_MODULE.get("nom") == "precision_programme":
        _derniere_locale.update(texte="", quand=0.0)
        return reponse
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
        if reponse and DERNIER_MODULE.get("nom") == "profils_navigateur":
            _derniere_locale["navigateur"] = _derniere_locale["texte"]
            _derniere_locale["contexte_nav"] = getattr(_PROFONDEUR, "contexte_nav", {})
        choix_piece = getattr(_PROFONDEUR, "piece_maison", None)
        if reponse and choix_piece and not confirmation_en_attente():
            _derniere_locale["piece_maison"] = choix_piece
        if reponse and getattr(_PROFONDEUR, "media", None):
            _derniere_locale["media"] = _PROFONDEUR.media
        _PROFONDEUR.media = None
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


def _recherche_navigateur(t, restreint):
    m = re.fullmatch(r"(?:cherche|recherche) (?:avec|dans) (chrome|google chrome|firefox|edge|msedge)\s*:?\s+(.+)", t)
    if not m:
        return None
    if restreint:
        return "Cette recherche n’est pas disponible avec ce profil."
    import urllib.parse
    programme = {"google chrome": "chrome", "edge": "msedge"}.get(m[1], m[1])
    sujet = m[2].strip()
    if not sujet:
        return "Que faut-il rechercher ?"
    adresse = "https://www.google.com/search?q=" + urllib.parse.quote(sujet, safe="")
    nom = jarvis_web.lancer_navigateur(adresse, programme=programme)
    if not nom:
        return "Je n’ai pas pu ouvrir le navigateur demandé. Aucune recherche n’a été lancée."
    return f"Je cherche {sujet} dans {nom}."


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
    if plan.get("recherche_ciblee"):
        programme, sujet = plan["recherche_ciblee"]
        # Une seule ouverture, en conservant les protections de la chaîne locale.
        etape = dict(plan["etapes"][0], t=f"recherche avec {programme} : {sujet}")
        plan = dict(plan, etapes=[etape])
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


def _objet_physique(t):
    """Réserver les ordres physiques avant les recherches approximatives de fichiers et médias."""
    import jarvis_appareils as appareils
    texte = t.lower().replace("’", "'").strip(" ?.!")
    action = appareils._ACTION.match(texte)
    if not action or appareils._AUTRE.search(texte):
        return None
    objet = texte[action.end():].lstrip()
    if _motif_fixe(r"\b(?:fichier|document|dossier|rapport|film|musique|chanson|jeu|logiciel|application|profil|navigation|internet|web|chrome|spotify|deezer|netflix|sur)\b").search(objet):
        return None
    cible = _motif_fixe(r"^(?:(?:les?|la|mes?|ma|mon|un|une|des|du) |l')").sub("", objet)
    piece = r"(?:salon|cuisine|chambre|bureau|garage|couloir|terrasse|jardin|maison|salle de bains?|s[ée]jour)"
    if re.fullmatch(r"fen[êe]tre(?:s)? (?:du |de la |dans la |dans le )" + piece, cible):
        return "Je ne sais pas encore piloter les fenêtres de la maison."
    if _motif_fixe(r"portail\b").match(cible) and not re.fullmatch(r"portail(?: (?:du |de la )" + piece + r")?", cible):
        return None
    if _motif_fixe(r"aspirateur(?:$| (?:du|de|dans|au) )").match(cible):
        return "Je ne sais pas encore piloter cet aspirateur."
    for motif, cle, nom in appareils.AUTRES:
        if cle in {"chauffage", "climatisation", "volets", "portail", "aspirateur", "serrure"} and (
                motif.match(objet) or motif.match(cible)):
            return f"Je ne sais pas encore piloter {nom}."
    return None


_ETAT_RECONNAISSANCE = re.compile(
    r"(?:jarvis )?(?:dis[- ]moi )?(?:(?:est[- ]ce que )?(?:tu es|es[- ]tu|vous [êe]tes|[êe]tes[- ]vous) en mode (?:l[ée]ger|normal)"
    r"|(?:est[- ]ce que )?(?:le |ton |votre )?mode (?:l[ée]ger|normal) (?:est|est[- ]il) (?:actif|activ[ée]|en marche)"
    r"|quel (?:est (?:ton|votre) mode de reconnaissance|mode de reconnaissance (?:utilises[- ]tu|utilisez[- ]vous|est actif)))"
    r"(?: (?:actuellement|en ce moment))?[ ?.!]*", re.I)


def _etat_reconnaissance(t):
    if _ETAT_RECONNAISSANCE.fullmatch(t):
        return "Je suis en mode léger." if MODE_LEGER else "Je suis en mode normal."
    return None


def _commande_instantanee(textes, annoncer=None):
    """
    textes   : les retranscriptions de la demande (Whisper et Vosk).
    annoncer : fonction appelée plus tard avec un texte à dire (minuteurs).
    Renvoie la réponse à dire, ou None si la demande doit aller à Claude.
    """
    def demander_piece(choix):
        if (getattr(_PROFONDEUR, "n", 0) != 1 or _dictee_en_cours()
                or len({_propre(x) for x in textes if x}) != 1):
            return False
        _PROFONDEUR.piece_maison = (_profil_ctx(), time.monotonic(), choix)
        return True

    repete = jarvis_comprendre.perroquet(textes)          # juste après « répète après moi »
    if repete:
        return repete
    # 2.17 (obj. 16) : contenus pornographiques refusés pour tous les profils, avant toute couche qui pourrait les ouvrir
    try:
        import jarvis_protection_adulte
        for brut in textes:
            refus_ = jarvis_protection_adulte.refus(brut)
            if refus_:
                DERNIER_MODULE["nom"] = "protection_adulte"
                return refus_
    except Exception as erreur:
        print("Protection (2.17) :", erreur)
    # 2.20 : « ouvre les réglages d'affichage / du wifi », « ouvre les options de connexion » : la page de Windows
    # demandée (avant, une règle plus ancienne ouvrait les réglages de Jarvis, ou ne trouvait rien)
    if not confirmation_en_attente():
        try:
            reponse = (__import__("jarvis_demandes_pc220").pages_precises(textes)
                   or __import__("jarvis_demandes_pc220").page_windows(textes, demander_confirmation))
            if reponse:
                DERNIER_MODULE["nom"] = "reglages_pc"
                return reponse
        except Exception as erreur:
            print("Réglages du PC (page) :", erreur)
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
                    ("images_recentes", lambda: None if enfant_ or invite_ else __import__("jarvis_pilotage_windows").images_recentes(__import__("jarvis_pilotage_windows")._simple(t))),
                    ("vie_privee", lambda: None if confirmation_en_attente() else __import__("jarvis_prive").commande(t, enfant_, invite_, demander_confirmation)),   # 2.23, n° 193
                    ("precision_envoi", lambda: None if _MESSAGE_CREATEUR.search(t) else jarvis_mails.preciser_envoi(t, enfant_ or invite_)),
                    ("tri_courrier", lambda: jarvis_mails.tri_courrier(t, enfant_, invite_, demander_confirmation)),
                    ("rappels_modif", lambda: __import__("jarvis_rappels_modif").commande(t, demander_confirmation)),   # « décale mon réveil » (2.23)
                    ("fermetures222", lambda: __import__("jarvis_demandes222").commande(t, demander_confirmation)),   # « ferme tout sauf X » (2.22)
                    ("fermeture_ciblee", lambda: __import__("jarvis_demandes218").fermeture_ciblee(t, demander_confirmation)),
                    ("box_locale", lambda: __import__("jarvis_box").acces_local(t, enfant_ or invite_)),
                    ("installer_ia", lambda: None if enfant_ or invite_ else __import__("jarvis_demandes175").installer_ia(t)),      # 2.23
                    ("steam", lambda: _jeu_steam_demande(t, invite_, enfant_)),                 # « installe X sur Steam » (2.23, n° 385)
                    ("sans_installation", lambda: __import__("jarvis_demandes175").refus_installation(t) if enfant_ or invite_ else None),   # 2.23, n° 133
                    ("reprise_jeu", lambda: _reprendre_jeu(t)),
                    ("etat_reconnaissance", lambda: _etat_reconnaissance(t)),
                    ("restaurer_onglet", lambda: jarvis_pratique.restaurer_onglet(t)),
                    ("publication_recente", lambda: _publication_recente(t)),
                    ("lecture_ciblee", lambda: __import__("jarvis_musique").lecture_ciblee(
                        t, restreint=enfant_ or invite_, relancer=lambda ph: _commande_instantanee([ph], annoncer))),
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
                    ("recherche_ciblee", lambda: _recherche_navigateur(t, enfant_ or invite_)),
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
                    # 2.17 : avant demandes175, qui prenait « trouve-moi X sur Netflix » pour une recherche de fichier
                    ("service_video", lambda: _commande_service_video(t)),
                    ("images_web", lambda: _commande_images_web(t)),          # 2.17 : « montre-moi des images de chats »
                    # 2.17 (obj. 12) : « ouvre le document que j'ai utilisé hier » (historique de Windows, lecture seule)
                    ("recents", lambda: __import__("jarvis_pilotage_windows").commande_recents(t)),
                    ("choix_programme", lambda: _reponse_programme(t)),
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
            heure_locale = _question_heure_locale(t)
            if heure_locale:
                return heure_locale
            reponse = jarvis_eventail.entre_deux_dates(t)   # deux dates dans la phrase : avant le calendrier, qui n'en voit qu'une
            if reponse:
                return reponse
            if _motif_fixe(r"\bvacances\b").search(t):          # « les vacances de Noël » : les vacances, pas le jour de Noël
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
            if _motif_fixe(r"\b(quel jour|quelle date|on est le combien|nous sommes le combien)\b").search(t) \
                    and not _motif_fixe(r"\b(sera|était|demain|hier)\b").search(t):
                if _question_date_seule(t) or _motif_fixe(r"\b(?:on est|nous sommes) le combien\b").search(t):
                    return _date()
                retenu = _jour_retenu(t)          # 2.16 : « quel jour j'ai natation ? » : la mémoire, pas la date
                if retenu:
                    return retenu
            for commande in (lambda: jarvis_mails.commande_suite_envoi(t, brut, demander_confirmation,   # mail en plusieurs fois
                                                                       enfant=jarvis_enfant.actif(),
                                                                       invite=jarvis_extras.invite()),
                             lambda: None if _objet_physique(t) else __import__("jarvis_complements").commande(t, brut, _commande_meteo),  # Windows Update, fichiers...
                             lambda: __import__("jarvis_disque").commande(t),   # avant les rappels (« préviens-moi »)
                             lambda: __import__("jarvis_demandes0412").commande(      # 2.04 : rapports du 04/12 (minuteur, alarmes...)
                                 t, relancer=lambda p: commande_instantanee([p], annoncer=annoncer)),
                             lambda: __import__("jarvis_box").commande(               # 2.04 : box de tous les opérateurs, test de débit
                                 t, annoncer, relancer=lambda p: commande_instantanee([p], annoncer=annoncer),
                                 confirmer=demander_confirmation),    # 2.19 : « redémarre la box » attend un « oui »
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
                             lambda: jarvis_enfant.sans_ia(t) or jarvis_enfant.commande_web(t),
                             lambda: jarvis_tablette.commande(t, enfant=jarvis_enfant.actif(),
                                                              invite=jarvis_extras.invite()),
                             lambda: __import__("jarvis_profils_navigateur").commande(t, getattr(_PROFONDEUR, "contexte_nav", None)),   # 2.17 : « ouvre Chrome avec mon profil perso »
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
                             lambda: __import__("jarvis_maison").commande(t, signaler_absence=True, demander_piece=demander_piece),
                             lambda: (_commande_appareil_inconnu(t) or limite) if (limite := _objet_physique(t)) else None,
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
                             lambda: __import__("jarvis_navigateur_voix").commande(t),   # 2.17 (objectif 9)
                             lambda: jarvis_pratique.commande_raccourci(t),
                             lambda: jarvis_web.commande_lire_page(t),
                             lambda: jarvis_web.commande_recherche(t),
                             lambda: jarvis_pratique.commande_chrono(t),
                             lambda: _arret_minuteur(t),
                             lambda: _commande_correction_minuteur(t),
                             lambda: _commande_minuteurs_nommes(t),
                             lambda: _commande_annuler_dernier_rappel(t),   # 2.17 : « annule » juste après un rappel
                             lambda: _commande_rappel(t),
                             lambda: _commande_minuteur(t, annoncer),
                             lambda: jarvis_foyer.commande_ajout(t, _heure_fixe),
                             lambda: jarvis_foyer.commande_consulter(t),
                             lambda: jarvis_foyer.commande_annuler(t),
                             lambda: jarvis_pratique.commande_conversion(t),
                             lambda: jarvis_pratique.commande_calcul(t),
                             lambda: _commande_meteo(t, brut),
                             # Une TV non pilotable ne doit jamais devenir le mélangeur Windows.
                             lambda: ("Je ne sais pas régler ce volume sur la télévision. Le son du PC reste inchangé."
                                      if jarvis_tele._TELE.search(t) and _motif_fixe(r"\b(?:volume|le son|du son)\b").search(t) else None),
                             lambda: jarvis_pratique.commande_volume_appli(t),
                             lambda: _commande_volume(t),
                             lambda: jarvis_pratique.commande_passage(t),   # 2.17 : « je n'ai pas entendu ce passage »
                             lambda: jarvis_pratique.commande_avance(t),
                             lambda: jarvis_pratique.commande_theme(t),
                             lambda: _commande_lecture(t),
                             lambda: jarvis_web.commande_navigation(t),
                             # 2.17 (obj. 12) : notifications, taille du texte, programmes inutilisés, « efface le fichier »
                             lambda: __import__("jarvis_pilotage_windows").commande(t, enfant=jarvis_enfant.actif()),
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
    # 2.20 : réglages du PC que rien d'autre n'a compris (courant : fait ; sensible : refusé ou après un « oui »)
    if not confirmation_en_attente():
        try:
            reponse = __import__("jarvis_demandes_pc220").repondre(textes, demander_confirmation)
            if reponse:
                DERNIER_MODULE["nom"] = "reglages_pc"
                return reponse
        except Exception as erreur:
            print("Réglages du PC :", erreur)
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
