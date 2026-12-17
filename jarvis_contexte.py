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


def _nombre(mot):
    return int(mot) if mot.isdigit() else _NOMBRES.get(mot)


# ------------------------------------------------------------------ la dernière commande
_HAUT = r"(?:monte|augmente|hausse|remonte)"
_BAS = r"(?:baisse|diminue|descends|reduis)"
_REGLAGE = re.compile(r"^(" + _HAUT + "|" + _BAS + r")\b.*\b(?:son|volume)\b")
_CHAINE = re.compile(r"\bchaine\s+(suivante|precedente|d'apres|d'avant)\b")
_MONTANT_FIN = re.compile(r"\s+(?:de|d')\s*" + _NB + r"\s*$")
_TELE = re.compile(r"\b(?:tele|television|televiseur|tv)\b")
_OUVRIR = re.compile(r"^(?:ouvre|lance|demarre|ouvrir)(?:-moi)?\s+(?:l'application\s+|le\s+|la\s+|l'|mon\s+|ma\s+)?(.+)$")


def _repetable(dernier):
    """La dernière commande est-elle un réglage anodin qu'on peut répéter ? (son, chaîne suivante/précédente)"""
    d = _n(dernier)
    return bool(_REGLAGE.match(d) or _CHAINE.search(d))


def _tele_de(dernier):
    """« la télé du salon » : la télé (et son nom) de la dernière commande, ou None."""
    d = _n(dernier)
    m = re.search(r"\b(?:tele|television|televiseur|tv)\b(?:\s+(?:du|de la|de l'|des)\s+\w+)?", d)
    return m.group(0).replace("television", "télé").replace("televiseur", "télé").replace("tele", "télé") if m else None


def _appli_de(dernier):
    m = _OUVRIR.match(_n(dernier))
    if m and not _TELE.search(m.group(1)):
        return m.group(1).strip()
    return None


# ------------------------------------------------------------------ les suites reconnues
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
_L_AUTRE = re.compile(r"^(?:non\s+)?(?:pas (?:celui|celle)(?:\s*-?\s*la|\s+la)\s+)?(?:c'est\s+)?l'autre(?:\s+(?:alors|plutot))?$|"
                      r"^l'autre(?:\s+alors)?$")


_PLAINTE_PC_HAUT = re.compile(r"^(?:ce n'est pas|c'est pas|ca n'est pas|ca c'est pas) assez (?:fort|haut)$|^c'est trop (?:bas|faible|doux)$|"
                              r"^(?:on|je|j') ?n'entend(?:s)? (?:pas assez|pas bien|rien)(?: du tout)?$|^(?:on|j'|je) entend(?:s)? mal$|"
                              r"^(?:le )?(?:son|volume) (?:est )?(?:trop (?:bas|faible)|pas assez fort)$")
_PLAINTE_PC_BAS = re.compile(r"^c'est trop (?:fort|haut|bruyant)$|^(?:ca|cela) fait (?:trop|beaucoup) de bruit$|"
                             r"^(?:le )?(?:son|volume) (?:est )?trop (?:fort|haut|eleve)$")


def reecrire(phrase, dernier, age, profil_dernier, profil_actuel, meteo_recente=False):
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
    # --- « et à Marseille ? » après la météo
    if meteo_recente and (profil_dernier == profil_actuel or not dernier):
        m = _METEO_VILLE.match(p)
        if m:
            ville = m.group(1).strip()
            if ville not in _PAS_UNE_VILLE and not re.search(r"\b(?:demain|hier|aujourd'hui|heure|soir|matin|semaine)\b", ville) \
                    and len(ville.split()) <= 3:
                return ("commande", "quel temps fait-il à " + ville)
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
    if _COMME_AVANT.match(p):
        d = _n(dernier)
        if age <= DUREE_ANNULATION and re.search(r"\b(?:son|volume|luminosite|muet)\b", d):
            if _TELE.search(d):
                return ("reponse", "Je ne connais pas l'ancien volume de la télé, je ne peux donc pas le remettre comme avant. "
                                   "Dites-moi par exemple : baisse le son de la télé de cinq.")
            return ("commande", "annule ta dernière action")
        return None
    if age > DUREE_REPETITION:
        return None
    # --- « encore deux », « un peu plus fort », « augmente encore un peu »
    m = _ENCORE.match(p) or None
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
        if not _REGLAGE.match(_n(dernier)):
            return None                                       # « encore » ne se rapporte à aucun réglage : voie habituelle
        verbe = "monte" if re.match(_HAUT, p) else "baisse" if re.match(_BAS, p) else None
        if verbe is None:
            if plus_moins:
                verbe = "monte" if plus_moins == "plus fort" else "baisse"
            else:
                verbe = "monte" if re.match(_HAUT, _n(dernier)) else "baisse"
        base = _MONTANT_FIN.sub("", _nettoyer(dernier).rstrip(" .!?"))
        base = re.sub(r"^\s*\w+", verbe, base, count=1)
        if quantite is None:
            quantite_txt = ""
            m_dernier = re.search(r"\b(?:de|d')\s*(" + _NB + r")\s*$", _n(dernier))
            if m_dernier:
                quantite_txt = " de " + str(_nombre(m_dernier.group(1)))
        elif quantite == "un peu":
            quantite_txt = " de 2" if _TELE.search(_n(dernier)) else ""      # « un peu » : 2 pressions sur la télé, le pas habituel sur le PC
        else:
            quantite_txt = " de " + str(_nombre(quantite))
        return ("commande", base + quantite_txt)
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
