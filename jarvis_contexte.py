"""Jarvis 2.14, point 3 : suivre une conversation naturelle sans tout répéter.

« Monte le son de la télé de cinq » puis « encore deux » ; « allume la télé » puis « éteins-la » ;
« ouvre Chrome » puis « ferme-le » ; « quel temps fait-il ? » puis « et à Marseille ? » ; « fais pareil » ;
« non, l'autre » ; « remets comme avant ».

Principes (ce module ne fait RIEN lui-même) :
- il ne fait que réécrire la suite en une demande complète, qui repasse ensuite par TOUT le circuit normal
  (confirmations, mode enfant, profils, protections) : aucune confirmation n'est contournée ;
- il ne se base que sur la dernière commande que Jarvis a faite tout seul, dans le même profil, et seulement
  si elle est récente (le contexte expire) ; une nouvelle commande ou un autre sujet le remplace ;
- il ne rejoue JAMAIS une action sensible par déduction : « fais pareil » ne répète que des réglages
  anodins (son de l'ordinateur ou de la télé, chaîne suivante ou précédente) ; sinon il demande une précision ;
- sans contexte récent il ne répond rien (la phrase suit son chemin habituel) ;
- tout se passe en local, sans lecture de fichier ni assistant.
"""
import re
import time
import unicodedata

DUREE_REPETITION = 120          # secondes : « encore deux », « fais pareil », « éteins-la », « ferme-le »
DUREE_ANNULATION = 300          # secondes : « remets comme avant »

_NOMBRES = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8,
            "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15,
            "seize": 16, "vingt": 20, "trente": 30}
_NB = r"(?:\d{1,2}|" + "|".join(sorted(_NOMBRES, key=len, reverse=True)) + r")"


def _n(t):
    """Minuscules, sans accents, sans ponctuation de bout : pour comparer."""
    t = unicodedata.normalize("NFD", (t or "").replace("’", "'").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[\-,;]", " ", t)
    t = re.sub(r"^\W*(?:jarvis\W+)?", "", t)
    return re.sub(r"\s+", " ", t).strip(" .,!?;:")


def _nettoyer(t):
    """La commande telle que dite, sans « Jarvis, » devant."""
    return re.sub(r"^\W*(?:jarvis\W+)?", "", (t or "").strip(), flags=re.I)


def profil_actuel():
    """Le profil en cours ('' pour le profil principal) : le contexte ne passe jamais d'un profil à l'autre."""
    try:
        import jarvis_mails
        return str(jarvis_mails.profil_actif() or "")
    except Exception:
        return ""


oublier_reponse = None  # Renseigné par le moteur vocal, également quand il est lancé en __main__.


def invalider_choix():
    """Un changement de personne ou de mode invalide les confirmations en mémoire."""
    import sys
    tele = sys.modules.get("jarvis_tele")
    if tele and hasattr(tele, "revoquer_diagnostic"):
        tele.revoquer_diagnostic()
    permissions = sys.modules.get("jarvis_permissions")
    if permissions and hasattr(permissions, "changer_session"):
        permissions.changer_session()
    nouvelle_conversation()


def nouvelle_conversation():
    """Efface les références du dialogue, sans défaire les actions ni perdre leur annulation."""
    import sys
    if oublier_reponse is not None:
        oublier_reponse()
    listes = sys.modules.get("jarvis_liste_dictee")
    if listes and hasattr(listes, "etat"):
        listes.etat.update(dictee=False, nom="courses", contexte=0.0, dernier=0.0)
    commandes = sys.modules.get("jarvis_commandes")
    if commandes:
        if hasattr(commandes, "_dernier_minuteur"):
            commandes._dernier_minuteur.clear()
            commandes._dernier_minuteur.update(pose=0.0)
        if hasattr(commandes, "_dernier_ajout"):
            commandes._dernier_ajout.clear()
            commandes._dernier_ajout.update(quand=None, message=None, pose=0.0)
    if commandes and hasattr(commandes, "_annuler_confirmation"):
        commandes._annuler_confirmation()
        if hasattr(commandes, "_derniere_locale"):
            commandes._derniere_locale.clear()
            commandes._derniere_locale.update(texte="", quand=0.0)
    pratique = sys.modules.get("jarvis_pratique")
    if pratique and hasattr(pratique, "_dernier_calcul"):
        pratique._dernier_calcul.update(valeur=None, quand=0.0, profil="")
    fichiers = sys.modules.get("jarvis_demandes175")
    if fichiers and hasattr(fichiers, "_choix_fichier"):
        fichiers._choix_fichier.update(liste=[], nom="", quand=0.0, profil=None)
    comprendre = sys.modules.get("jarvis_comprendre")
    if comprendre and hasattr(comprendre, "_sujet"):
        comprendre._sujet.update(nom=None, quand=0.0, ville="", jour="")


# Un ordre doit porter sur le tour précédent lui-même. Une demande qui comporte
# une autre cible (chanson, notification, destinataire…) poursuit le routage.
_POLITESSE_TOUR = re.compile(r"^(?:s'il (?:te|vous) plait|merci de|stp|svp) | (?:s'il (?:te|vous) plait|merci|stp|svp)$")
_REPRENDRE_TOUR = re.compile(
    r"(?:(?:tu (?:peux|pourrais)|vous (?:pouvez|pourriez)|(?:peux|pourrais) tu|(?:pouvez|pourriez) vous) )?"
    r"(?:me |le |me le )?(?:repete[rz]?|redis|redites|redire)(?: (?:le )?moi)?"
    r"(?: (?:ca|cela|le|(?:ta|votre|la) (?:derniere )?(?:reponse|phrase)|"
    r"ce que (?:tu (?:as dit|viens de dire)|vous (?:avez dit|venez de dire))))?"
    r"(?: (?:encore|une (?:autre |derniere )?fois))?"
    r"(?: (?:un peu )?(?:plus lentement|moins vite|lentement|(?:plus )?doucement|tu parles trop vite|ralentis))?")
_NOUVEAU_TOUR = re.compile(
    r"(?:(?:ouvre|demarre|commence|lance|ouvrons|on commence) )?(?:(?:une |la )?nouvelle conversation)"
    r"|oublie tout(?: (?:le contexte|notre echange))?")


def gestion_tour(phrase):
    if (phrase or "").lstrip().startswith(("«", '"', "“")):
        return None
    t = _POLITESSE_TOUR.sub("", _n(phrase)).strip()
    if re.fullmatch(r"(?:montre|rappelle|redis|repete)(?:[- ]moi)? (?:notre|la|ta) derniere (?:conversation|reponse)",t):
        return "repeter"
    if _REPRENDRE_TOUR.fullmatch(t):
        return "repeter"
    if _NOUVEAU_TOUR.fullmatch(t):
        return "oublier"
    return None


def _nombre(mot):
    return int(mot) if mot.isdigit() else _NOMBRES.get(mot)


# ------------------------------------------------------------------ la dernière commande
_HAUT = r"(?:monte|augmente|hausse|remonte)"
_BAS = r"(?:baisse|diminue|descends|reduis)"
_REGLAGE = re.compile(r"^(" + _HAUT + "|" + _BAS + r")\b.*\b(?:son|volume)\b")
_CHAINE = re.compile(r"\bchaine\s+(suivante|precedente|d'apres|d'avant)\b")
_VALEUR_VOLUME = re.compile(r"\s+(de |d['’]|[aà] |sur |au )(.+)$", re.I)


def _niveau_precedent(dernier):
    """Sépare la cible du niveau, sans modifier les noms de périphériques."""
    base = _nettoyer(dernier).rstrip(" .!?")
    for debut in reversed(list(re.finditer(r"\s+(?=de |d['’]|[aà] |sur |au )", base, re.I))):
        montant = _VALEUR_VOLUME.match(base, debut.start())
        if not montant:
            continue
        from jarvis_reprise import _chiffres
        valeur = re.sub(r"\s*(?:%|pour ?cents?|points?)$", "", montant[2].lower()).strip()
        n = _nombre(_n(valeur))
        if n is None:
            traduit = _chiffres(valeur).strip()
            if not re.fullmatch(r"[0-9]{1,3}", traduit):
                continue
            n = int(traduit)
        if 0 <= n <= 100:
            relatif = montant[1].lower().startswith("d")
            return base[:debut.start()], n if relatif else None
    return base, None


_TELE = re.compile(r"\b(?:tele|television|televiseur|tv)\b")
_OUVRIR = re.compile(r"^(?:ouvre|lance|demarre|ouvrir)(?: moi)?\s+(?:l'application\s+|le\s+|la\s+|l'|mon\s+|ma\s+)?(.+)$")


def _repetable(dernier):
    """La dernière commande est-elle un réglage anodin qu'on peut répéter ? (son, chaîne suivante/précédente)"""
    d = _n(dernier)
    return bool(_REGLAGE.match(d) or _CHAINE.search(d))


def _tele_de(dernier):
    """« la télé du salon » : la télé (et son nom) de la dernière commande, ou None."""
    d = _n(dernier)
    m = re.search(r"\b(?:tele|television|televiseur|tv)\b(?:\s+(?:du|de la|de l'|des)\s+\w+)?", d)
    return m.group(0).replace("television", "télé").replace("televiseur", "télé").replace("tele", "télé") if m else None


_REFERENCES = frozenset(("le", "la", "les", "ca", "cela", "celui ci", "celle ci",
                         "celui la", "celle la", "truc", "machin", "chose"))


_OBJET_IMPRECIS = re.compile(
    r"(?:(?:re)?(?:ouvre|lance|demarre)|rouvre)(?: moi)? "
    r"(?:(?:le|la|un|une|ce|cette|mon|ma) )?(?:truc|machin|bidule|chose)"
    r"(?: (?:d'avant|de tout a l'heure|de la derniere fois|d'hier))?")
_NIVEAU_IMPLICITE = re.compile(r"(?:mets?|remets?) (?:le|la|ca|cela|en) (?:un (?:petit )?peu )?(plus|moins)( fort)?")
_DESTINATION_IMPRECISE = re.compile(
    r"(mets?|deplace|transfere|envoie|copie|colle|range) (?:ca|ceci|cela|le|la|les|celui ci|celle ci) "
    r"(?:ailleurs|la bas|ici|la|autre part|au meme endroit)")
_HABITUDE = re.compile(r"(?:fais|refais|fait|mets?|remets?) (?:ca |le |la )?comme (?:d'habitude|toujours)")


# Un démonstratif seul ne désigne ni un média ni une commande à annuler.
# Appelé après les résolutions par contexte, avant les raccourcis globaux.
_RECTIFICATION_INCOMPLETE = re.compile(
    r"(?:(?:ce n'est |c'est )?pas (?:ca|ceci|cela|(?:celui|celle|ceux|celles)(?: la| ci)?)"
    r"|(?:le|la|les) (?:suivant|precedent)e?s?|l'autre|les autres)")


def precision_manquante(phrase):
    """Dernier recours après les reprises liées au bon profil et aux outils."""
    p = _n(phrase)
    import jarvis_comprendre
    marque = jarvis_comprendre._MARQUE_CORRECTION.match(p)
    if marque and _RECTIFICATION_INCOMPLETE.fullmatch(marque.group(2)):
        return "Que voulais-tu que je fasse exactement ?"
    if _OBJET_IMPRECIS.fullmatch(p):
        return "Quel fichier, site ou programme faut-il ouvrir ?"
    if _NIVEAU_IMPLICITE.fullmatch(p):
        return "Quel réglage veux-tu modifier ?"
    if _DESTINATION_IMPRECISE.fullmatch(p):
        return "De quel élément s'agit-il et quelle est sa destination ?"
    if _HABITUDE.fullmatch(p):
        return "Quelle action veux-tu que je refasse ?"
    if _COMME_AVANT.fullmatch(p) and p != "reviens en arriere":
        return "Quel réglage veux-tu rétablir ?"


def _cible_ouverture(p):
    """None : autre intention. Chaîne vide : complément sans référent exploitable."""
    m = _OUVRIR.fullmatch(p)
    if not m:
        return None
    cible = m.group(1).strip()
    return "" if cible in _REFERENCES else cible


def _appli_de(dernier):
    cible = _cible_ouverture(_n(dernier))
    return cible if cible and not _TELE.search(cible) else None


# ------------------------------------------------------------------ les suites reconnues
_PRONOM_SON = re.compile(r"^(" + _HAUT + "|" + _BAS + r"|coupe)(?: (le|la|ca|cela))?(?: encore)?(?: (un peu|un petit peu|un tout petit peu|(?:de |d')" + _NB + r"))?$")
_ENCORE = re.compile(r"^(?:(?:" + _HAUT + "|" + _BAS + r")\s+)?(?:et\s+)?(?:encore|de nouveau|toujours)"
                     r"(?:\s+(?:de\s+)?(un peu|" + _NB + r"))?(?:\s+(plus fort|moins fort))?$")
_UN_PEU = re.compile(r"^(?:(?:un peu|encore un peu|juste un peu|un cran|encore un cran)\s+)?(plus fort|moins fort)$|"
                     r"^un peu plus$|^un peu moins$")
_PAREIL = re.compile(r"^(?:fais|refais|fait|recommence|remets)\s+(?:pareil|la meme chose|comme (?:ca|tout a l'heure))$|^pareil$|"
                     r"^la meme chose$|^refais ca$|^recommence$|^encore une fois$")
_COMME_AVANT = re.compile(r"^(?:remets?|remet|reviens?|retourne)\s+(?:comme|a)\s+(?:avant|comme c'etait|l'etat d'avant|la normale)$|"
                          r"^(?:remets?|remet)\s+(?:le\s+son|le\s+volume)?\s*comme avant$|^comme avant$|"
                          r"^reviens en arriere$")
_PRONOM = re.compile(r"^(eteins|eteindre|coupe|arrete|ferme|fermer|quitte|allume|rallume)\s*(?:la|le|les)$|"
                     r"^(eteins|coupe|arrete|ferme|quitte|allume|rallume)\s+(?:la|le)\s+(?:aussi|maintenant|alors)$")
_METEO_VILLE = re.compile(r"^(?:et\s+)?(?:pour|a|au|aux|en|sur)\s+(?:la\s+|le\s+|les\s+|l')?([a-z][a-z' \-]{1,28})$")
_PAS_UNE_VILLE = {"demain", "aujourd'hui", "apres demain", "hier", "ce soir", "ce matin", "tout a l'heure", "plus tard",
                  "bientot", "plus", "la semaine", "tout de suite", "midi", "minuit", "present", "cette heure",
                  "l'heure", "ce week end", "la maison", "la tele", "la musique", "fond", "fond de la musique"}
# 2.17 (retours 2.16) : la suite de la météo garde la ville ET le jour, même quand on se reprend
_METEO_JOUR = r"(apres[- ]demain|demain|aujourd'hui)"
_METEO_JOUR_SEUL = re.compile(r"^(?:et\s+)?(?:pour\s+)?" + _METEO_JOUR + r"(?:\s+(?:plutot|alors))?$")
_METEO_JOUR_DEBUT = re.compile(r"^((?:et\s+)?)(?:pour\s+)?" + _METEO_JOUR + r"\s+(?=(?:pour|a|au|aux|en|sur)\s)")
_METEO_JOUR_FIN = re.compile(r"\s+(?:pour\s+)?" + _METEO_JOUR + r"$")
_METEO_REPRISE = re.compile(r"^(?:je (?:voulais|veux) dire|je (?:parlais|parle) de)\s+"
                            r"(?:pour\s+|a\s+|au\s+|aux\s+|sur\s+)?([a-z][a-z' \-]{1,28})$")
_METEO_CHEZ_SOI = re.compile(r"^(?:et\s+)?(?:pour\s+|a\s+|de\s+)?(?:ici|chez (?:moi|nous)|la maison|(?:ma|notre) ville|"
                             r"(?:mon|notre) domicile)$")
# 2.18 : une ville dite SEULE après la météo (« Lyon ? », « et Nantes », « Lyon plutôt ») ; seulement quand un sujet météo
# est en mémoire (voir _suite_meteo) et jamais pour un mot de conversation (« merci », « super », « pourquoi »…)
# Une expression libre de deux ou trois mots est souvent une autre commande.
# Hors des formes explicites « à ... », limiter les noms composés aux préfixes géographiques.
_METEO_VILLE_SEULE = re.compile(r"^(?:et\s+)?((?:(?:saint|sainte|mont|le|la|les|new|san|fort|port|grand|grande) )?[a-z][a-z'\-]+)$")
_METEO_FIN_PLUTOT = re.compile(r"\s+(?:plutot|alors|s'il te plait|s'il vous plait|stp|svp)$")
_PAS_UNE_VILLE_SEULE = re.compile(
    r"\b(?:merci|super|parfait|genial|salut|bonjour|bonsoir|compris|voila|exact|exactement|pourquoi|comment|quoi|quand|combien|"
    r"stop|arrete|annule|pause|reprends|continue|encore|aussi|peut etre|jarvis|musique|son|volume|micro|photos?|mails?|"
    r"photographie|capture|copie|note|traduis|ecoute|eteindre|ecran|camera|heure|mails|rappels|discord|aide|google|chrome|youtube|firefox|spotify|tele|television|rappel|rappelle|minuteur|reglages|parametres|suivant|precedent|quitte|retour|annuler|attends|pardon|salut|derniere|question|suivante|recommence|ordinateur|windows|diagnostic|programme|clavier|"
    r"bonne|idee|okay|nickel|top|cool|tiens|ah|oh|euh|hein|serieux|bravo|dac|daccord|"
    r"meteo|temperature|pluie|vent|neige|soleil|chaud|froid|date|heure|jour|nuit|soir|matin|semaine|mois|annee|"
    r"ouvre|ferme|mets?|lance|coupe|eteins|allume|cherche|montre|affiche|dis|donne|va|vas|fais|fait|"
    r"je|tu|il|elle|on|nous|vous|ils|elles|ca|cela|ce|ceci|celui|celle|moi|toi|lui|"
    r"est|suis|es|sont|etait|sera|pas|plus|moins|tres|trop|bien|mal|mieux|peu|beaucoup|"
    r"un|une|des|du|de|et|ou|mais|donc|car|que|qui|si|comme|avec|sans|pour|dans|sur|sous|"
    r"lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)\b")
_L_AUTRE = re.compile(r"^(?:non\s+)?(?:pas (?:celui|celle)(?:\s*-?\s*la|\s+la)\s+)?(?:c'est\s+)?l'autre(?:\s+(?:alors|plutot))?$|"
                      r"^l'autre(?:\s+alors)?$")


_PLAINTE_PC_HAUT = re.compile(r"^(?:ce n'est pas|c'est pas|ca n'est pas|ca c'est pas) assez (?:fort|haut)$|^c'est trop (?:bas|faible|doux)$|"
                              r"^(?:on|je|j') ?n'entend(?:s)? (?:pas assez|pas bien|rien)(?: du tout)?$|^(?:on|j'|je) entend(?:s)? mal$|"
                              r"^(?:le )?(?:son|volume) (?:est )?(?:trop (?:bas|faible)|pas assez fort)$")
_PLAINTE_PC_BAS = re.compile(r"^c'est trop (?:fort|haut|bruyant)$|^(?:ca|cela) fait (?:trop|beaucoup) de bruit$|"
                             r"^(?:le )?(?:son|volume) (?:est )?trop (?:fort|haut|eleve)$")


def reecrire(phrase, dernier, age, profil_dernier, profil_actuel, meteo_recente=False, jour_meteo=""):
    """Comme _reecrire ; si la phrase telle qu'elle est dite ne donne rien, un second essai sur sa forme normalisée
    (« c'est trop fort là », « j'entends rien, monte » : jarvis_comprendre.normaliser). Ce qui était compris avant
    garde exactement la même réponse."""
    suite = _reecrire(phrase, dernier, age, profil_dernier, profil_actuel, meteo_recente, jour_meteo)
    if suite is not None:
        return suite
    try:
        import jarvis_comprendre
        autre = jarvis_comprendre.normaliser(str(phrase or "").lower().replace("’", "'"))
    except Exception:
        return None
    if autre and _n(autre) != _n(phrase):
        suite = _reecrire(autre, dernier, age, profil_dernier, profil_actuel, meteo_recente, jour_meteo)
        if suite is not None:
            return suite
    # « non, moins fort », « en fait ferme-le » : la même suite, sans la marque de correction
    #     (la marque est celle de jarvis_comprendre : une seule définition)
    m = jarvis_comprendre._MARQUE_CORRECTION.match(str(phrase or "").lower().replace("’", "'"))
    if not m:
        return None
    reste = m.group(2)
    if (dernier and profil_dernier == profil_actuel and age is not None
            and 0 <= age <= DUREE_REPETITION
            and re.fullmatch(r"(?:le|la) (?:suivant|precedent)e?", _n(reste))):
        # Une direction seule ne sélectionne aucun lecteur. Conserver uniquement
        # une commande de piste explicite, sans perdre un service ou une cible.
        avant = _n(jarvis_comprendre.normaliser(dernier) or dernier)
        if re.fullmatch(r"(?:chanson|titre|morceau|piste) (?:suivant|precedent)e?", avant):
            return ("commande", "chanson " + ("suivante" if "suivant" in _n(reste) else "précédente"))
    suite = _reecrire(reste, dernier, age, profil_dernier, profil_actuel, meteo_recente, jour_meteo)
    if suite is None:
        normal = jarvis_comprendre.normaliser(reste)
        if normal and _n(normal) != _n(reste):
            suite = _reecrire(normal, dernier, age, profil_dernier, profil_actuel, meteo_recente, jour_meteo)
    return suite


def _sujet_meteo():
    """Le dernier sujet « météo » retenu en mémoire vive (ville, jour, profil), ou {}."""
    try:
        import jarvis_comprendre
        sujet = jarvis_comprendre._sujet
        if sujet.get("nom") == "meteo" and sujet.get("profil", "") == jarvis_comprendre._profil_en_cours():
            return sujet
    except Exception:
        pass
    return {}


def _meteo_apres(age):
    """La météo a été demandée par le profil en cours APRÈS la dernière commande locale (faite par un autre profil) :
    le suivi appartient bien à la personne qui parle. Sans cela, changer de profil coupait « et à Lyon ? »."""
    sujet = _sujet_meteo()
    return bool(sujet and age is not None and 0 <= time.time() - sujet.get("quand", 0.0) <= age)


def _suite_meteo(p, jour_meteo):
    """« et à Lyon ? », « non, demain », « et à Lyon demain », « je voulais dire Lyon », « pas Paris, Lyon » après la
    météo : la demande complète, ou None. Le jour et la ville déjà dits sont gardés ; ce qui est redit les remplace."""
    sujet = _sujet_meteo()
    connue = _n(sujet.get("ville") or "")
    lieu = re.sub(r"^(?:(?:je |euh )?non[ ,]+(?:plutot[ ,]+)?|plutot[ ,]+)", "", p)
    repris = lieu != p
    lieu = _METEO_FIN_PLUTOT.sub("", lieu)             # 2.18 : « non, à Lyon plutôt », « Lyon alors »

    def phrase(jour, ville):
        jour = "" if jour == "aujourd'hui" else jour.replace("apres demain", "après-demain").replace("apres", "après")
        return " ".join(x for x in ("quel temps fait-il", jour, ("à " + ville) if ville else "") if x)

    # le jour seul, en se reprenant (« non, demain ») : la ville d'avant est gardée (« et demain ? » : jarvis_comprendre.suivi)
    m = _METEO_JOUR_SEUL.match(lieu)
    if m:
        return phrase(m.group(1), sujet.get("ville") or "") if repris and sujet else None
    if _METEO_CHEZ_SOI.match(lieu):
        return phrase(jour_meteo, "") if sujet else None
    # le jour dit avec la ville, devant ou derrière
    jour = jour_meteo
    m = _METEO_JOUR_DEBUT.match(lieu)
    if m:
        jour, lieu = m.group(2), m.group(1) + lieu[m.end():]
    else:
        m = _METEO_JOUR_FIN.search(lieu)
        if m:
            jour, lieu = m.group(1), lieu[:m.start()]
    ville = ""
    m = _METEO_VILLE.match(lieu)
    if m:
        ville = m.group(1).strip()
    elif connue:
        # « pas Paris, Lyon » : la ville refusée est celle de la météo qu'on vient de donner
        m = re.match(r"^pas (?:a |pour |sur )?" + re.escape(connue) + r"[ ,]+(?:mais )?(?:plutot )?(?:a |pour |sur )?([a-z][a-z' \-]{1,28})$", lieu)
        if m:
            ville = m.group(1).strip()
    if not ville and sujet:
        m = _METEO_REPRISE.match(lieu)
        if m:
            ville = m.group(1).strip()
    if not ville and sujet:
        # 2.18 : la ville dite seule (« Lyon ? », « et Nantes »), seulement juste après la météo ; « non, Lyon » aussi
        m = _METEO_VILLE_SEULE.match(lieu)
        if m and not _PAS_UNE_VILLE_SEULE.search(m.group(1)) and _n(m.group(1)) != connue:
            ville = m.group(1).strip()
    if not ville or ville in _PAS_UNE_VILLE or len(ville.split()) > 3 \
            or re.search(r"\b(?:demain|hier|aujourd'hui|heure|soir|matin|semaine|ca|cela|rien|tout|toi|moi|vrai|faux|bon|bien|oui|non|merci|ok|accord|pareil|chose|autre)\b", ville):
        return None
    return phrase(jour, ville)


_NIVEAU_SEUL = re.compile(r"(?:et |non |plutot |finalement )?(?:(?:mets?|regle)(?: le| la)? )?(?:a|sur) ([0-9]{1,3})(?: ?%| ?pour ?(?:100|cents?))?(?: plutot| finalement)?")


def _niveau_seul(phrase, dernier):
    """2.22 : « à 35 pour 100 » juste après un réglage du volume ou de la luminosité : la demande complète, sinon None."""
    d = _n(dernier)
    son, lumiere = re.search(r"\b(?:son|volume)\b", d), re.search(r"\bluminosite\b", d)
    if bool(son) == bool(lumiere) or re.search(r"\b(?:lampe|lumiere|ampoule|minuteur|rappel)s?\b", d):
        return None
    from jarvis_reprise import _chiffres
    m = _NIVEAU_SEUL.fullmatch(" ".join(_n(_chiffres(str(phrase or "").lower()).replace("%", " pour cent")).split()))
    if not m or int(m[1]) > 100:
        return None
    tele = _tele_de(dernier) if son else None
    return "mets " + ("le volume" + (f" de la {tele}" if tele else "") if son else "la luminosité") + f" à {int(m[1])} pour cent"


def _reecrire(phrase, dernier, age, profil_dernier, profil_actuel, meteo_recente=False, jour_meteo=""):
    """Réécrit une suite (« encore deux », « éteins-la »...) en demande complète.

    Renvoie None (rien à faire : la phrase suit son chemin), ("commande", texte) ou ("reponse", texte)
    quand il vaut mieux demander une précision que deviner.
    - phrase : ce que la personne vient de dire ;
    - dernier / age : la dernière commande faite par Jarvis seul et son âge en secondes ;
    - profil_dernier / profil_actuel : jamais de contexte d'un profil à l'autre ;
    - meteo_recente : on vient de parler de la météo (« et à Marseille ? »).
    """
    p = _n(phrase)
    if not p or len(p) > 60:
        return None
    # Une mention antérieure ne prouve pas qu'un fichier ou logiciel a été sélectionné.
    # Ne pas confier un pronom à la recherche approximative des programmes.
    if _cible_ouverture(p) == "" or _OBJET_IMPRECIS.fullmatch(p):
        return ("reponse", "Quel fichier, site ou programme faut-il ouvrir ?")
    # --- « et à Marseille ? » après la météo
    if meteo_recente and (profil_dernier == profil_actuel or not dernier or _meteo_apres(age)):
        demande = _suite_meteo(p, jour_meteo)
        if demande:
            return ("commande", demande)
    # --- « c'est trop fort », « ça fait trop de bruit », « on n'entend pas assez » : une plainte vaut une demande
    #     (la télé si on vient de lui parler de la télé, sinon le son de l'ordinateur) ; jamais sur une simple remarque
    haut, bas = _PLAINTE_PC_HAUT.match(p), _PLAINTE_PC_BAS.match(p)
    if haut or bas:
        sur_tele = bool(dernier and profil_dernier == profil_actuel and age is not None and 0 <= age <= 60
                        and _TELE.search(_n(dernier)))
        return ("commande", ("monte" if haut else "baisse") + " le son" + (" de la télé" if sur_tele else ""))
    if not dernier or profil_dernier != profil_actuel or age is None or age < 0:
        return None
    # --- « remets comme avant » : on passe par « annule ta dernière action » (qui garde sa propre confirmation)
    if _COMME_AVANT.match(p) or (p in ("remets le comme avant", "remet le comme avant") and
                                  re.search(r"\b(?:son|volume)\b", _n(dernier))):
        d = _n(dernier)
        if age <= DUREE_ANNULATION and re.search(r"\b(?:son|volume|luminosite|muet)\b", d):
            if _TELE.search(d):
                return ("reponse", "Je ne connais pas l'ancien volume de la télé, je ne peux donc pas le remettre comme avant. "
                                   "Dites-moi par exemple : baisse le son de la télé de cinq.")
            return ("commande", "annule ta dernière action")
        return None
    if age > DUREE_REPETITION:
        return None
    # « montre-le » peut être une demande d'affichage ou un « monte-le »
    # mal transcrit. En présence d'une valeur, ne pas deviner le niveau.
    if (re.fullmatch(r"montre (?:le|la|ca) (?:a |de |d')" + _NB + r"(?: ?%| pour cent)?", p)
            and re.search(r"\b(?:volume|le son|mon son)\b", _n(dernier))):
        return ("reponse", "Pour le volume, faut-il augmenter de quelques points ou fixer un niveau précis ?")
    precis = _niveau_seul(phrase, dernier)
    if precis:
        return ("commande", precis)
    niveau = _NIVEAU_IMPLICITE.fullmatch(p)
    if niveau:
        p = "un peu " + niveau[1] + " fort"
    # --- « encore deux », « un peu plus fort », « augmente encore un peu »
    cible_pc = None
    if re.search(r"\b(?:encore|nouveau|toujours)\b", p) and re.search(r"\b(?:son|volume)\b", dernier, re.I):
        from jarvis_pratique import volume_pc
        cible_pc = volume_pc(dernier)
        dernier = cible_pc or dernier
    m = _ENCORE.match(p)
    if not m and re.search(r"\b(?:encore|de nouveau|toujours)\b", p):
        from jarvis_reprise import _chiffres
        p_nombre = re.sub(r"\s*(?:%|points?)$", "", _chiffres(p))
        m = _ENCORE.match(p_nombre)
    plus_moins = None
    if m:
        quantite, plus_moins = m.group(1), m.group(2)
    else:
        u = _UN_PEU.match(p)
        if not u:
            quantite = None
        else:
            quantite, plus_moins = "un peu", (u.group(1) if u.group(1) else ("plus fort" if "plus" in p else "moins fort"))
    if m or _UN_PEU.match(p):
        direction = _REGLAGE.match(_n(dernier))
        if not direction and not re.match(r"^(?:mets?|regle|fixe) (?:le )?(?:son|volume)\b", _n(dernier)):
            return None                                       # « encore » ne se rapporte à aucun réglage : voie habituelle
        verbe = "monte" if re.match(_HAUT, p) else "baisse" if re.match(_BAS, p) else None
        if verbe is None:
            if plus_moins:
                verbe = "monte" if plus_moins == "plus fort" else "baisse"
            else:
                if not direction:
                    return ("reponse", "Tu veux augmenter ou diminuer le volume ?")
                verbe = "monte" if re.match(_HAUT, _n(dernier)) else "baisse"
        base, pas = _niveau_precedent(dernier)
        base = re.sub(r"^\s*\w+", verbe, base, count=1)
        if quantite is None:
            quantite_txt = " de " + str(pas) if pas else ""
        elif quantite == "un peu":
            # Pour un petit ajustement, ne pas dépasser le pas précédent.
            if _TELE.search(_n(dernier)):
                quantite_txt = " de 2"
            elif cible_pc or (pas and pas < 10 and re.fullmatch(r"(?:monte|baisse) (?:le )?(?:son|volume)", _n(base))):
                quantite_txt = " de " + str(min(2, pas or 2))
            else:
                quantite_txt = ""
        else:
            quantite_txt = " de " + str(_nombre(quantite))
        return ("commande", base + quantite_txt)
    # --- « baisse-le », « monte-la un peu », « baisse un peu », « coupe-le » : le son dont on vient de parler
    #     (« coupe-la » après la télé reste « éteins la télé », plus bas)
    m = _PRONOM_SON.match(p)
    if m and _REGLAGE.match(_n(dernier)) and not (m.group(1) == "coupe" and (m.group(2) == "la" or m.group(3))):
        tele = _tele_de(dernier)
        if m.group(1) == "coupe":
            if not m.group(2):
                return None                                    # « coupe » tout seul : voie habituelle
            return ("commande", "coupe le son" + (" de la " + tele if tele else ""))
        base, _ = _niveau_precedent(dernier)
        base = re.sub(r"^\s*\w+", "monte" if re.match(_HAUT, m.group(1)) else "baisse", base, count=1)
        quantite = m.group(3) or ""
        if "peu" in quantite:
            quantite = " de 2" if tele else ""
        elif quantite:
            quantite = " de " + str(_nombre(re.sub(r"^(?:de |d')", "", quantite)))
        return ("commande", base + quantite)
    # --- « fais pareil » : seulement les réglages anodins ; sinon on demande
    if _PAREIL.match(p):
        if _repetable(dernier):
            return ("commande", _nettoyer(dernier))
        return ("reponse", "Je ne répète automatiquement que le son et les chaînes. Dites-moi la commande complète, "
                           "et je la fais.")
    # --- « éteins-la », « ferme-le »
    m = _PRONOM.match(p)
    if m:
        verbe = m.group(1) or m.group(2)
        tele = _tele_de(dernier)
        appli = _appli_de(dernier)
        if verbe in ("allume", "rallume"):
            if tele:
                return ("commande", "allume la " + tele)
            return ("reponse", "Allumer quoi ? Dites-moi par exemple : allume la télé.")
        if tele and not appli:
            return ("commande", ("éteins la " + tele) if verbe in ("eteins", "eteindre", "coupe", "arrete") else "éteins la " + tele)
        if appli:
            if verbe in ("ferme", "fermer", "quitte", "arrete", "coupe", "eteins", "eteindre"):
                return ("commande", "ferme " + appli)
        return ("reponse", "Je ne sais pas ce que vous voulez que je ferme ou éteigne. Dites-moi le nom, par exemple : ferme Chrome.")
    # --- « non, l'autre » : jamais deviné
    if _L_AUTRE.match(p):
        return ("reponse", "Quel autre ? Dites-moi la commande complète, par exemple : ouvre Opera GX, ou : allume la télé de la chambre.")
    return None
