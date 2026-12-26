# -*- coding: utf-8 -*-
"""JARVIS 2.14 point 2 - commandes multiples et corrections naturelles.

« Allume la télé et monte le son de cinq », « Ouvre Chrome, enfin non, Firefox », « Ferme Chrome et ouvre Firefox »,
« Ouvre Chrome, Firefox et Spotify », « Mets un minuteur de dix minutes et un autre de cinq ».

PRINCIPES (dans l'ordre d'importance) :
  1. TOUTE la phrase est analysée AVANT la première action : les corrections (« non », « enfin non », « plutôt »,
     « finalement », « laisse tomber ») sont appliquées d'abord, seule la dernière intention valide est exécutée.
  2. Les contenus libres (message, dictée, mail, recherche, rappel, note, traduction, question, citation) ne sont
     JAMAIS découpés, et les modules d'action (télé, applications, volume...) n'y touchent pas : voir ignorer_module().
  3. Une condition (« si la télé est allumée... ») n'est jamais ignorée : avec un assistant, la phrase lui est confiée en
     entier (rien n'est fait ici) ; sans assistant, Jarvis dit sa limite et ne fait RIEN.
  4. Chaque négation est respectée clause par clause (« ouvre Chrome mais ne lance pas YouTube »).
  5. Chaque étape passe par les commandes existantes : leurs confirmations et protections (enfant, règles du foyer) restent.
  6. Une étape qui échoue n'annule que celles qui en dépendent (« allume la télé et monte SON volume »).
  7. La réponse ne dit « fait » que de ce qui est fait ; si l'étape suivante n'est pas comprise, on le dit.
  8. Si une action a déjà été faite, la phrase n'est JAMAIS renvoyée en entier à l'assistant (double exécution).
Ne lève jamais d'erreur : en cas de doute, analyser() renvoie None et la phrase suit le chemin habituel."""
import re
import threading

_LOCAL = threading.local()          # indicateurs du fil en cours : phrase libre, pas de navigateur de remplacement


def libre_actif():
    return bool(getattr(_LOCAL, "libre", False))


def regler_libre(valeur):
    _LOCAL.libre = bool(valeur)


def sans_remplacement():
    """Vrai pendant une commande multiple : « ouvre Firefox » ne doit pas ouvrir Chrome à la place."""
    return bool(getattr(_LOCAL, "sans_remplacement", False))


# modules d'ACTION (appareils, applications, système) qui ne doivent jamais agir sur un texte libre
_NOMS_ACTION = frozenset({
    "jarvis_tele", "jarvis_appletv", "_commande_appareil_inconnu", "jarvis_ps5", "jarvis_freebox", "_commande_fermer",
    "_commande_fermer_absent", "_commande_ouvrir", "_commande_site", "_commande_musique", "_commande_lecture",
    "_commande_volume", "commande_volume_appli", "commande_raccourci", "commande_navigation", "commande_ferme_tout",
    "_commande_alimentation", "_commande_verrouiller", "_commande_mode_avion", "jarvis_fenetres", "commande_luminosite",
    "commande_bluetooth", "commande_wifi", "commande_mode_nuit", "commande_voix", "jarvis_imprimante", "_commande_corbeille",
    "_commande_capture", "_commande_chercher_fichier", "commande_theme", "commande_avance", "jarvis_maj", "commande_cinema",
    "commande_couleur"})


def ignorer_module(commande):
    """Pour une phrase libre : vrai si ce module de la cascade est un module d'action (il est alors sauté)."""
    if not getattr(_LOCAL, "libre", False):
        return False
    try:
        return bool(_NOMS_ACTION & set(commande.__code__.co_names))
    except Exception:
        return False


# ---------------------------------------------------------------------------------------------------- vocabulaire
_V_ACTION = (r"ouvre|ouvrir|rouvre|ferme|fermer|lance|lancer|relance|quitte|quitter|mets|met|mettre|remets|monte|monter|"
             r"baisse|baisser|coupe|couper|éteins|eteins|éteindre|allume|allumer|redémarre|redemarre|démarre|demarre|joue|"
             r"jouer|affiche|afficher|passe|passer|donne|règle|regle|augmente|diminue|active|désactive|desactive|bascule|"
             r"branche|débranche|minimise|agrandis|réduis|enlève|supprime|ralentis|accélère|mute|sors|va|vas|ajoute|rajoute|retire|lis|relis|vide|verrouille")
_V_LIBRE = (r"écris|ecris|envoie|envoi|dis (?:à|a|que)|dicte|dictée|tape|note|retiens|mémorise|souviens-toi|traduis|cite|"
            r"réponds|reponds|poste|publie|cherche|recherche|trouve-moi|rappelle-moi|rappelle-toi|rappelle|n'oublie pas|raconte|"
            r"explique|comment|pourquoi|qu'est-ce|c'est quoi|que veut dire|combien|quel|quelle|quand")
_AVANT = r"(?:(?:et|puis|mais|alors|ensuite|aussi|donc|bon|ben|euh)\s+)*"
_DEBUT_VERBE = re.compile(r"^" + _AVANT + r"(?:ne\s+|n')?(?:" + _V_ACTION + r")(?:-moi|-toi|-nous|-lui|-leur|-la|-le|-les|-y|-en)?\b")
_DEBUT_LIBRE = re.compile(r"^" + _AVANT + r"(?:(?:peux-tu|tu peux|pouvez-vous|veux-tu|s'il te plaît|s'il vous plaît|stp|svp)\W+)*"
                          r"(?:" + _V_LIBRE + r")\b")
_NEGATION = re.compile(r"^(?:ne\s+|n')|\b(?:ne|n')\s*\w+\s+(?:pas|jamais|plus)\b")
_SEP = re.compile(r"\s*(,|;|\bet puis\b|\bet ensuite\b|\bet après\b|\bpuis\b|\bensuite\b|\bmais\b|\bet\b)\s*")
_MARQ = "(?:enfin\\s+non|ou\\s+plutôt|non\\s+plutôt|non\\s+pardon|non\\s+finalement|je\\s+veux\\s+dire|je\\s+voulais\\s+dire|non(?!\\s+(?!(?:t[eé]l[eé]|caf[eé]|mus[eé]e|canap[eé])s?\\b)(?:lue?s?|vue?s?|faite?s?|prise?s?|ouverte?s?|remplie?s?|finie?s?|r[eé]pondue?s?|urgente?s?|importante?s?|\\w+ée?s?)\\b)|pardon|plutôt|finalement|oups|attends)"
_CORRECTION = re.compile(r"(?:^|[\s,;.:!])(?:(?:ah|euh|heu|oh|oups|mince)[\s,]+)*" + _MARQ + r"(?:[\s,;.:!]+" + _MARQ + r")*(?=[\s,;.:!]|$)")
# Un substitut doit commencer par une action. Préserver les destinations et les titres.
_SUBSTITUTION = re.compile(r"(?<!\w)[àa] la place[ ,;:]+(?=" + _AVANT + r"(?:" + _V_ACTION + r")\b)")
_RETRAIT = re.compile(r"(?:^|[\s,;.:!])(?:non|attends)(?:[ ,;.:!]+(?:merci(?: beaucoup)?|je (?:te|vous) remercie))?[ ,;.:!]*$")
_ABANDON = re.compile(r"^(?:laisse tomber|laisse|annule(?: tout)?|oublie(?: ça| ca)?|rien|pas la peine|c'est bon|stop|ça ira|ca ira|"
                      r"tant pis|ne fais rien|n'en parlons plus)\b")
_QUOTES = re.compile(r"[«»\"“”]")
_CONDITION = re.compile(r"(?:^|[\s,;])(?:si|sinon|à condition que|seulement si|uniquement si|dès que|lorsque|tant que|au cas où)\s+")
# Une politesse ne couvre pas une proposition supplémentaire (« si tu peux détecter ... »).
_POLITESSE_CONDITION = re.compile(r"(?:(?:tu (?:peux|veux|pouvais)|vous (?:pouvez|voulez|pouviez))(?: bien)?|"
                                   r"possible|(?:te|vous) pla[iî]t|tu pla[iî]s|[çc]a (?:ne te d[ée]range pas|te va))$")


_SI_INDIRECT = re.compile(r"(?:\bmême|\bcomme|\bsavoir|\bdemand\w+|\bme demande|\bsais(?: pas| plus)?|\bsûre?|\bvoir|\bdis(?:-moi)?|\bdire)$")


def _condition_reelle(t, question):
    # Même sans virgule dans la transcription vocale, rechercher une
    # proposition temporelle suivie d'un ordre, jamais un simple « quand ? ».
    if re.match(r"^(?:quand |d[eè]s que |lorsque )(?:je |tu |il |elle |on |nous |vous |le |la |les |mon |ma |mes |j'|l')", t):
        import jarvis_nature as nature
        if nature._ACTION_DANS_ENONCE.search(t):
            return True
    for liaison in _CONDITION.finditer(t):
        suite = t[liaison.end():].strip(" ,;.!?")
        if _POLITESSE_CONDITION.fullmatch(suite):
            continue
        if liaison.group(0).strip(" ,;") == "si" and _SI_INDIRECT.search(t[:liaison.start() + 1].rstrip()):
            continue                                          # 2.22 : « je voulais savoir si tu m'écoutes », « même si… »
        if not question:
            return True
        # Une interrogation indirecte reste une question. Le point d'interrogation
        # d'un ordre poli n'autorise jamais à oublier une contrainte.
        import jarvis_nature as nature
        if nature._CADRE_ORDRE.match(t) or (not t[:liaison.start()].strip() and nature._ACTION_DANS_ENONCE.search(suite)):
            return True
    return False


_ANAPHORE = re.compile(r"^(?:celle|celui|ceux|celles)(?:-ci|-là)?\b|^(?:un|une) autre\b|^l'autre\b|^pareil\b|^aussi\b")
_DISTRIBUABLES = re.compile(r"^(?:ouvre|ouvrir|rouvre|lance|lancer|ferme|fermer|quitte|démarre|demarre|redémarre|allume|éteins|eteins)\b")
_PREPOSITION = re.compile(r"^(?:de|du|des|d'|à|au|aux|avec|sur|pour|dans|la|le|les|l'|un|une|mon|ma|mes|ce|cette|ces)\b")
_ECHEC = re.compile(r"\b(?:n'arrive pas|impossible|ne trouve pas|pas install|ne peux pas|pas pu|introuvable|pas associ|pas connect|"
                    r"déconnect|refus|interdit|pas autoris|je ne sais pas|pas disponible|erreur|ne trouve aucun)")
_PAS_ECHEC = re.compile(r"j'ouvre|je l'ai lancé|le confirmer")
_TELE = re.compile(r"\b(?:télé|tele|télévision|television|tv)\b")
_APPAREIL = re.compile(r"\b(?:télé|tele|télévision|television|tv|pc|ordinateur|youtube|spotify|chrome|musique|vidéo|video|écran|"
                       r"enceinte|apple|ps5|firefox|edge|application|appli)\b")
_VOLUME = re.compile(r"^(?:monte|baisse|augmente|diminue|règle|mets|remets)\b.*\b(?:son|volume)\b")
_HDMI = re.compile(r"^(?:passe|mets|bascule|change)\b.*\bhdmi\s*\d\b")
_RECHERCHE_SITE = re.compile(r"^(?:ouvre|lance|ouvrir)\s+(?:youtube|google|spotify|deezer|netflix|wikipedia|amazon)\b.*"
                             r"(?:\bet\b|\bpuis\b|,)\s*(?:cherche|recherche|trouve|mets|joue|lance|fais une recherche)\b"
                             r"(?!\s+(?:le |la |l'|un |une )?(?:volume|son|luminosité|minuteur|alarme|réveil|rappel)\b)")
# Retours 2.16 : « va sur YouTube et recherche X », « ouvre Chrome et puis recherche X » : une seule demande (chercher X à
# cet endroit). Découpée en deux, la seconde moitié (« recherche X », sans lieu) n'était faite par personne.
_SITES_RECHERCHE = {"youtube": "youtube", "you tube": "youtube", "google": "google", "netflix": "netflix", "deezer": "deezer",
                    "spotify": "spotify", "wikipedia": "wikipedia", "wikipédia": "wikipedia", "amazon": "amazon",
                    "facebook": "facebook", "chrome": "google", "google chrome": "google", "firefox": "google", "edge": "google",
                    "internet": "google", "le navigateur": "google", "mon navigateur": "google"}
_ALLER_PUIS_CHERCHER = re.compile(
    r"^(?:(?:est-ce que\s+)?(?:tu peux|peux-tu|pourrais-tu|tu pourrais)\s+)?"
    r"(?:(?:va|vas|aller|rends-toi|retourne)(?:-y)?\s+(?:sur|dans|à|a)|ouvre|ouvrir|lance|lancer|démarre|demarre)(?:-moi| moi)?\s+"
    r"(?P<site>" + "|".join(sorted(map(re.escape, _SITES_RECHERCHE), key=len, reverse=True)) + r")\s*"
    r"(?:,\s*(?:(?:et puis|et ensuite|puis|ensuite|et)\s+)?|(?:et puis|et ensuite|puis|ensuite|et)\s+)(?:tu\s+)?"
    r"(?:cherche[rsz]?|recherche[rsz]?|trouve[rsz]?|fais(?:-moi)? une recherche (?:sur|de|pour))(?:-moi| moi)?\s+"
    r"(?!(?:le |la |l'|un |une )?(?:volume|son|luminosité|minuteur|alarme|réveil|rappel)\b)(?P<quoi>.{2,80})$")
# « ouvre ma liste de courses et ajoute du sucre » : une seule demande, l'ajout à cette liste
_LISTE_PUIS_AJOUT = re.compile(
    r"^(?:ouvre|ouvrir|prends|affiche|va (?:sur|dans))\s+(?P<liste>(?:ma|la|notre) liste (?:de |des |d')[\w'-]+)\s*"
    r"(?:,|\bet puis\b|\bpuis\b|\bet\b)\s*(?:tu\s+)?(?:y\s+)?(?:ajoute[sz]?|rajoute[sz]?|mets|note[sz]?)(?:-y|-moi)?\s+(?P<quoi>.{2,60})$")


_NAVIGATEURS_NOMMES = {"chrome": "chrome", "google chrome": "chrome", "firefox": "firefox", "edge": "msedge"}


def _navigateur_par_defaut():
    """Programme du navigateur choisi dans Windows (« chrome », « msedge »…), ou "" si on ne peut pas le savoir."""
    try:
        import jarvis_web
        return str((jarvis_web.navigateur_par_defaut() or {}).get("programme") or "").lower()
    except Exception:
        return ""


# 2.23 (n° 155, 223) : « note d'acheter des piles et mets un minuteur de 5 minutes » : le texte libre s'arrête quand un nouvel
# ordre commence ET qu'il parle d'une chose que Jarvis commande. « note que Paul danse et chante » n'est jamais coupé.
_LIBRE_COUPABLE = re.compile(r"^(?:jarvis[, ]+)?(?:note|retiens|rappelle-moi|réveille-moi|préviens-moi|quelle heure|quel temps|quel jour|quelle date|donne-moi la météo)\b")
_OBJET_COMMANDE = re.compile(r"\b(?:volume|son|minuteur|alarme|réveil|rappel|liste|musique|lumières?|chrome|firefox|edge|youtube|spotify|vlc|bloc-notes|"
                             r"calculatrice|télé|luminosité|corbeille|mode (?:nuit|sombre|jeu|enfant)|capture d'écran)\b")
_NOUVEL_ORDRE = re.compile(r"(?:\s*,\s*(?:et |puis |ensuite )?|\s+(?:et puis|et ensuite|et après|et aussi|et|puis|ensuite)\s+)"
                           r"(?=(?:mets|met|lance|ouvre|ferme|coupe|baisse|monte|éteins|eteins|allume|ajoute|rajoute|active|désactive|vide|fais|lis|réveille-moi|rappelle-moi)\b)")


def _couper_libre(t):
    """(texte libre, suite) ou None."""
    if not _LIBRE_COUPABLE.match(t) or _CORRECTION.search(t):
        return None
    for m in _NOUVEL_ORDRE.finditer(t):
        suite = t[m.end():]
        if _OBJET_COMMANDE.search(suite[:60]) and len(t[:m.start()].split()) >= 2:
            return t[:m.start()].strip(" ,"), suite
    return None


def _completer_liste(clauses):
    """« ajoute du sel et enlève le lait de la liste » : les deux parlent de la même liste."""
    listes = [m[0] for c in clauses if (m := re.search(r"\bliste(?: (?:de(?:s)? )?courses)?\b", c["t"]))]
    if listes and not any(c.get("libre") for c in clauses):
        for c in clauses:
            if "liste" not in c["t"] and re.match(r"^(?:ajoute|rajoute|retire|enlève|supprime) (?:du |de la |de l'|des |le |la |les |l'|un |une |\d)", c["t"]):
                c["t"] += (" à la " if re.match(r"^r?ajoute", c["t"]) else " de la ") + listes[0]
    return clauses


def _demande_unique(t):
    """La phrase composée ramenée à UNE demande que les modules habituels savent faire, ou None."""
    if _CORRECTION.search(t):
        return None                                  # « ..., non, laisse tomber » : rectification, chemin habituel
    m = _ALLER_PUIS_CHERCHER.match(t)
    if m:
        quoi = m["quoi"].strip(" .!?,;")
        if re.search(r"(?:,|\b(?:et|puis|ensuite))\s*(?:" + _V_ACTION + r")\b", quoi):
            return None                              # une troisième action suit : découpage habituel
        voulu = _NAVIGATEURS_NOMMES.get(m["site"])
        if voulu and voulu != _navigateur_par_defaut():
            # la recherche s'ouvre dans le navigateur de Windows : avec un AUTRE navigateur demandé, on ne prétend pas
            # l'avoir faite dedans ; découpage habituel (il est ouvert, la recherche reste à redemander)
            return None
        return "recherche " + quoi + " sur " + _SITES_RECHERCHE[m["site"]]
    m = _LISTE_PUIS_AJOUT.match(t)
    if m:
        return "ajoute " + m["quoi"].strip(" .!?,;") + " à " + m["liste"]
    return None


_DECLENCHEURS = re.compile(r"^(?:quand |d[eè]s que |lorsque )|[,;]|\bet\b|\bpuis\b|\bensuite\b|\bmais\b|\bnon\b|pardon|plutôt|finalement|enfin|\bsi\b|\bsinon\b|"
                           r"\battends\b|\b[àa] la place\b|laisse tomber|\bne\b|\bn'")


def declencheur_possible(t):
    """Filtre très bon marché : la phrase peut-elle contenir plusieurs actions, une correction, une condition ?"""
    return bool(_DECLENCHEURS.search(t))


# ------------------------------------------------------------------------------------------------------ outils
def _chiffres(texte):
    try:
        import jarvis_reprise
        return jarvis_reprise._chiffres(texte)
    except Exception:
        return texte


def _verbe_de(clause):
    m = _DEBUT_VERBE.match(clause)
    if not m:
        return ""
    return re.sub(r"^" + _AVANT + r"(?:ne\s+|n')?", "", m.group(0))


def _objet_de(clause):
    m = _DEBUT_VERBE.match(clause)
    return clause[m.end():].strip(" -") if m else clause


def _negatif(clause):
    return bool(_NEGATION.search(clause))


def _est_valeur(seg):
    return bool(re.fullmatch(r"(?:de |à |a |au |pour |dans )?\d+(?:[.,]\d+)?\s*(?:%|pour ?cents?|minutes?|mn|min|secondes?|sec|"
                             r"heures?|h)?", _chiffres(seg).strip()))


def _pronom(clause, precedente):
    """« éteins-la » juste après « allume la télé » -> « éteins la télé »."""
    if not precedente or "-" not in clause:
        return clause
    objet = _objet_de(precedente)
    return re.sub(r"-(?:la|le|les)\b", " " + objet, clause, count=1) if objet else clause


def _anaphore(precedente, x):
    """« celle de la chambre », « un autre de cinq » : la clause d'avant, avec ce qui change. None si on ne sait pas."""
    m = re.match(r"^(?:celle|celui|ceux|celles)(?:-ci|-là)?\s+(?P<q>(?:du|de la|de l'|des|dans|à|au|sur)\b.+)$", x)
    if m:
        qualif = re.compile(r"\b(?:du|de la|de l'|des|dans le|dans la|au|à la|sur le|sur la)\s+[\w'-]+(?:\s+[\w'-]+)?$")
        if qualif.search(precedente):
            return qualif.sub(m.group("q"), precedente)
        return precedente + " " + m.group("q")
    m = re.match(r"^(?:un|une) autre(?:\s+(?P<reste>.+))?$", x)
    if m:
        if not m.group("reste"):
            return precedente
        try:
            import jarvis_reprise
            c = jarvis_reprise.corriger(_chiffres(precedente), _chiffres(m.group("reste")))
            return c
        except Exception:
            return None
    return None


# ---------------------------------------------------------------------------------------------- découpage en clauses
def _clauses(t, verbe_defaut=""):
    """Les clauses d'une phrase : [{'t': texte, 'libre': bool}]. Une clause sans verbe (« Firefox », « celle de la
    chambre ») est une liste (« ouvre Chrome, Firefox et Spotify »), une anaphore, ou la suite du texte d'avant.
    Une clause qui commence par un verbe de contenu libre (écris, cherche, rappelle-moi...) garde TOUT le reste."""
    morceaux = _SEP.split(t)
    textes, seps = morceaux[0::2], morceaux[1::2]
    res = []
    for i, x in enumerate(textes):
        x = x.strip(" .!?;,")
        if not x:
            continue
        sep = seps[i - 1] if i else ""
        if _DEBUT_LIBRE.match(x):
            if not res:
                reste = [x]
                for j in range(i + 1, len(textes)):
                    reste.append((seps[j - 1] if seps[j - 1] != "," else ",") + " " + textes[j])
                res.append({"t": re.sub(r"\s+,", ",", " ".join(reste)).strip(), "libre": True, "sep": ""})
            else:
                reste = [x]
                for j in range(i + 1, len(textes)):
                    reste.append(seps[j - 1] + " " + textes[j])
                res.append({"t": " ".join(reste).strip(), "libre": True, "sep": sep})
            return res
        if not res:
            if not _DEBUT_VERBE.match(x) and verbe_defaut:
                x = verbe_defaut + " " + x
            res.append({"t": x, "libre": False, "sep": ""})
            continue
        if _DEBUT_VERBE.match(x) and not (sep == "," and re.match(r"^(?:lis|vide|son)$", x)):
            res.append({"t": re.sub(r"^" + _AVANT, "", x), "libre": False, "sep": sep})
            continue
        precedente = res[-1]
        if _ANAPHORE.match(x):
            res.append({"t": x, "libre": False, "sep": sep, "anaphore": True})
            continue
        liste_possible = (sep in (",", "et") and _DISTRIBUABLES.match(precedente["t"]) and not precedente.get("libre")
                          and len(_objet_de(precedente["t"]).split()) <= 2 and len(x.split()) <= 3
                          and (not _PREPOSITION.match(x) or (re.match(r"^(?:un|une|l')\b", x) and len(x.split()) <= 3))
                          and not _PREPOSITION.match(_objet_de(precedente["t"])))
        # 2.23 (n° 204) : « ouvre Chrome, le bloc-notes et la calculatrice » : un seul mot après l'article
        if not liste_possible and sep in (",", "et") and not precedente.get("libre") and re.match(
                r"^(?:ouvre|lance|ferme|quitte|démarre)\s+(?:(?:le |la |les |l'|mon |ma )?[\w-]+)$", precedente["t"]) and re.match(
                r"^(?:le |la |les |l'|mon |ma )[\w-]+$", x):
            liste_possible = True
        if liste_possible:
            res.append({"t": _verbe_de(precedente["t"]) + " " + x, "libre": False, "sep": sep})
        else:
            lien = ", " if sep == "," else (" " + sep + " " if sep else " ")
            precedente["t"] = (precedente["t"] + lien + x).strip()
    return res


def _appliquer_correction(clauses, seg):
    """Applique « , non, <seg> » à la liste de clauses. Renvoie False si on ne sait pas quoi corriger."""
    seg = seg.strip(" ,.;:!")
    if not seg:
        return True
    if _ABANDON.match(seg):
        if not clauses:
            return False
        del clauses[:]                                           # on annule tout ce qui précède (prudence)
        reste = seg[_ABANDON.match(seg).end():].strip(" ,.;:!")
        reste = re.sub(r"^(?:" + _MARQ + r"|et|puis)\b[\s,.;:!]*", "", reste).strip()
        if reste:
            clauses.extend(_clauses(reste))
        return True
    if not clauses:
        return False
    derniere = clauses[-1]
    if derniere.get("libre"):
        return False
    if _est_valeur(seg):
        try:
            import jarvis_reprise
            c = jarvis_reprise.corriger(_chiffres(derniere["t"]), _chiffres(seg))
        except Exception:
            c = None
        if not c:
            return False
        derniere["t"] = c
        return True
    neuves = _clauses(seg, verbe_defaut=_verbe_de(derniere["t"]) if not _DEBUT_VERBE.match(seg) else "")
    if not neuves:
        return False
    if neuves[0].get("libre"):
        return False
    neuves[0]["t"] = _pronom(neuves[0]["t"], derniere["t"])
    clauses.pop()
    clauses.extend(neuves)
    return True


# ------------------------------------------------------------------------------------------------------- analyse
def analyser(brut, propre=None):
    """L'analyse de TOUTE la phrase, avant la moindre action. Renvoie None (rien à faire ici : chemin habituel) ou un dict :
      {'type': 'libre'}                         phrase libre : les modules d'action sont sautés
      {'type': 'reponse', 'texte': ...}         rien à exécuter : une réponse (annulation, précision, limite)
      {'type': 'ia'}                            confier la phrase entière à l'assistant (condition), rien n'est fait ici
      {'type': 'plan', 'etapes': [...], 'ignorees': [...]}
    Ne lève jamais d'erreur."""
    try:
        return _analyser(brut, propre)
    except Exception as erreur:
        print("Commandes multiples :", type(erreur).__name__, erreur)
        return None


def _analyser(brut, propre):
    t = (propre(brut) if propre else str(brut or "").lower()).strip(" .!?")
    if not t or not declencheur_possible(t):
        return None
    if _QUOTES.search(brut or ""):
        return {"type": "libre"}
    coupe = _couper_libre(t)
    if coupe:
        suite = _analyser(coupe[1], None) if declencheur_possible(coupe[1]) else None
        if suite is None or suite.get("type") == "libre":
            suite = {"type": "plan", "etapes": [{"t": coupe[1], "libre": bool(_DEBUT_LIBRE.match(coupe[1])), "depend": None}], "ignorees": [], "corrige": False}
        if suite.get("type") == "plan":
            for e in suite["etapes"]:
                e["depend"] = None if e["depend"] is None else e["depend"] + 1
            suite["etapes"].insert(0, {"t": coupe[0], "libre": True, "depend": None})
            return suite
    if _DEBUT_LIBRE.match(t):
        return {"type": "libre"}
    # Une rétractation terminale retire le plan entier, même une recherche composée.
    # Les citations et le contenu libre (dictée, message...) ont déjà été écartés.
    if _DEBUT_VERBE.match(t) and _RETRAIT.search(t):
        return {"type": "reponse", "texte": "D'accord, j'annule : je ne fais rien."}
    unique = _demande_unique(t)
    if unique and not _condition_reelle(t, "?" in (brut or "")):
        return {"type": "plan", "etapes": [{"t": unique, "libre": False, "depend": None}], "ignorees": [], "corrige": False}
    if _RECHERCHE_SITE.match(t):
        return None                                  # « ouvre YouTube et mets de la musique » : une demande (1.80)
    if _condition_reelle(t, "?" in (brut or "")):
        return {"type": "ia"}
    # Traiter une substitution comme une rectification dans le plan, jamais une étape en plus.
    if "la place" in t:
        t = _SUBSTITUTION.sub("plutôt ", t)
    # corrections : le texte de base puis chaque rectification
    morceaux, fin, bases = [], 0, None
    for m in _CORRECTION.finditer(t):
        if bases is None:
            bases = t[:m.start()]
            if not bases.strip(" ,;.:!"):
                return None                          # la phrase commence par « non » : ce n'est pas une rectification
        else:
            morceaux.append(t[fin:m.start()])
        fin = m.end()
    if bases is None:
        bases = t
    else:
        morceaux.append(t[fin:])
    clauses = _clauses(bases)
    if not clauses:
        return None
    clauses = _completer_liste(clauses)
    if clauses[0].get("libre"):
        return {"type": "libre"}
    if not _DEBUT_VERBE.match(clauses[0]["t"]):
        return None
    # lecture_ou_liste : « lis mes messages non X », « ajoute un produit non X » : « non X » collé, d'un seul mot, décrit la chose
    if (len(morceaux) == 1 and not re.search(r"[,;.:!]\s*$", bases) and len(morceaux[0].split()) == 1 and not _est_valeur(morceaux[0].strip(" ,.;:!"))
            and not _ABANDON.match(morceaux[0].strip(" ,.;:!")) and re.search(r"\bnon\s+\S+$", t)
            and re.match(r"(?:ajoute|rajoute|retire|lis|relis|vide|verrouille)\b", _verbe_de(clauses[-1]["t"]) or "")):
        return None
    corrige = bool(morceaux)
    for seg in morceaux:
        if not _appliquer_correction(clauses, seg):
            return {"type": "reponse", "texte": "Je ne suis pas sûr de ce que vous corrigez : redites-moi la demande en "
                                                   "entier, et je ne fais rien en attendant."}
    if not clauses:
        return {"type": "reponse", "texte": "D'accord, j'annule : je ne fais rien."}
    etapes, ignorees, precedente = [], [], None
    for i, c in enumerate(clauses):
        texte = c["t"]
        if c.get("anaphore"):
            texte = _anaphore(precedente, texte) if precedente else None
            if not texte:
                return {"type": "reponse", "texte": "Je n'ai pas compris ce que vous voulez dire par la deuxième partie : "
                                                       "redites-la moi en entier, et je ne fais rien en attendant."}
        texte = _pronom(texte, precedente)
        if c.get("libre"):
            etapes.append({"t": texte, "libre": True, "depend": None})
            precedente = texte
            continue
        if _negatif(texte):
            ignorees.append(texte)
            continue
        texte = re.sub(r"\b(?:seulement|uniquement)\s+", "", texte)
        depend = None
        tele_avant = next((j for j in range(len(etapes)) if _TELE.search(etapes[j]["t"])), None)
        if tele_avant is not None and not _APPAREIL.search(texte):
            if _VOLUME.match(texte):
                texte, depend = texte + " sur la télé", tele_avant
        if tele_avant is not None and _HDMI.match(texte) and not _TELE.search(texte):
            texte = re.sub(r"^(?:passe|mets|bascule|change)\b.*?\bsur\s+", "mets la télé sur ", texte)
            depend = tele_avant
        # « éteins-la », « monte SON volume » (possessif) ; pas « le son » (le bruit), ni une dépendance déjà trouvée
        if depend is None and precedente and re.search(r"-(?:la|le|les)\b|(?<!\ble )(?<!\bdu )(?<!\bde )\b(?:son|sa|ses)\s+(?!de\b|à\b|a\b)\w+",
                                                       c["t"]):
            depend = len(etapes) - 1 if etapes else None
        if etapes and etapes[-1]["t"] == texte and _DISTRIBUABLES.match(texte):
            continue                                 # la même action deux fois de suite : une seule
        etapes.append({"t": texte, "libre": False, "depend": depend})
        precedente = texte
    if not etapes and not ignorees:
        return None
    if not etapes:
        if corrige:
            return {"type": "reponse", "texte": "D'accord, j'annule : je ne fais rien."}
        return None                                  # que des négations : « n'éteins pas... » est géré ailleurs (nature)
    if len(etapes) == 1 and not ignorees and not corrige and not etapes[0]["libre"]:
        return None                                  # une seule action sans rien de particulier : chemin habituel
    if len(etapes) > 6:
        return {"type": "reponse", "texte": "Cela fait beaucoup d'actions d'un coup : demandez-moi les six premières, puis "
                                               "les autres, et je ne fais rien en attendant."}
    plan = {"type": "plan", "etapes": etapes, "ignorees": ignorees, "corrige": corrige}
    # Conserver la cible pour les exécutants capables de lancer une URL dans un navigateur nommé.
    demande = _ALLER_PUIS_CHERCHER.fullmatch(t)
    if demande and len(etapes) == 2 and not (corrige or ignorees or _CORRECTION.search(t)):
        navigateur = _NAVIGATEURS_NOMMES.get(demande["site"])
        # Une recherche est classée « libre » pour protéger le texte cherché.
        if navigateur and not etapes[0]["libre"] and not any(e["depend"] for e in etapes) \
                and etapes[1]["t"].endswith(demande["quoi"]):
            plan["recherche_ciblee"] = (navigateur, demande["quoi"].strip(" .!?,;"))
    return plan


# ------------------------------------------------------------------------------------------------------ exécution
def _nettoyer(texte):
    return str(texte or "").strip()


def _phrase_negation(clause):
    c = clause.strip()
    return "D'accord, je " + (c if c.startswith(("ne ", "n'")) else "ne fais pas : " + c) + "."


ATTENTE_FENETRE = 8.0
_OUVRE_LOGICIEL = re.compile(r"^(?:ouvre|lance|d[ée]marre|relance)(?:-moi)? (?:le |la |l'|les |mon |ma )?(.{2,40})$")
_PLACE_FENETRE = re.compile(r"^(?:re)?(?:mets?|place|cale|colle|d[ée]place|agrandis|r[ée]duis|passe)\b.*\b(?:gauche|droite|en haut|en bas|en grand|plein [ée]cran|agrandis|r[ée]duis|devant)\b|^(?:agrandis|r[ée]duis)\b")


def _fenetre_pas_encore_la(avant, ici):
    """2.23 : « ouvre Paint et mets-le à gauche » : attend la fenêtre (8 s au plus). Renvoie son nom si elle n'est pas venue."""
    o = _OUVRE_LOGICIEL.match(str(avant).strip())
    if not o or not _PLACE_FENETRE.search(str(ici)) or o[1].lower() not in str(ici).lower():
        return ""
    import time
    import jarvis_fenetres
    fin = time.monotonic() + ATTENTE_FENETRE
    while time.monotonic() < fin:
        if jarvis_fenetres.trouver_logiciel(o[1]) or jarvis_fenetres.trouver(o[1], jarvis_fenetres.SEUIL):
            time.sleep(1.2)                    # 2.23 : une application de Windows qui se réveille remet sa place d'avant juste après
            return ""
        time.sleep(0.25)
    return o[1]


def executer(plan, lancer, confirmation_en_attente=lambda: False):
    """Exécute un plan, dans l'ordre. lancer(etape) -> réponse ou None (étape non comprise).
    Renvoie (réponse, nombre d'actions faites). La réponse est None seulement quand RIEN n'a été fait ET que la première
    étape n'est pas comprise : toute la phrase peut alors aller à l'assistant sans risque de double exécution."""
    etapes, ignorees = plan["etapes"], plan.get("ignorees") or []
    bilan = []                                       # (statut, étape, réponse)
    _LOCAL.sans_remplacement = True
    try:
        for i, e in enumerate(etapes):
            d = e.get("depend")
            if d is not None and 0 <= d < len(bilan) and bilan[d][0] != "fait":
                bilan.append(("saute", e["t"], ""))
                continue
            if i and any(b[0] == "attente" for b in bilan):
                bilan.append(("attente", e["t"], ""))
                continue
            _LOCAL.libre = bool(e.get("libre"))
            en_erreur = False
            manque = _fenetre_pas_encore_la(etapes[i - 1]["t"], e["t"]) if i else ""
            if manque:
                _LOCAL.libre = False
                bilan.append(("echec", e["t"], f"Je n'ai pas vu la fenêtre de {manque} s'ouvrir à temps, je n'ai rien déplacé"))
                continue
            try:
                reponse = lancer(e["t"])
            except Exception as erreur:
                print("Étape :", type(erreur).__name__, erreur)
                reponse = None
                en_erreur = True      # 2.14 : l'étape a pu produire son effet avant l'exception : jamais « non comprise »
            finally:
                _LOCAL.libre = False
            reponse = _nettoyer(reponse)
            if en_erreur:
                bilan.append(("erreur", e["t"], ""))
            elif not reponse:
                bilan.append(("inconnu", e["t"], ""))
            elif _ECHEC.search(reponse.lower()) and not _PAS_ECHEC.search(reponse.lower()):
                bilan.append(("echec", e["t"], reponse))
            else:
                bilan.append(("fait", e["t"], reponse))
            try:
                suspendre = bool(confirmation_en_attente())
            except Exception as erreur:      # 2.14 : impossible de vérifier : on n'enchaîne pas les étapes suivantes
                print("Contrôle des confirmations :", type(erreur).__name__, erreur)
                suspendre = True
            if suspendre:
                for suivante in etapes[i + 1:]:
                    bilan.append(("attente", suivante["t"], ""))
                break
    finally:
        _LOCAL.sans_remplacement = False
    faits = [b for b in bilan if b[0] == "fait"]
    if bilan and all(b[0] == "inconnu" for b in bilan):
        return None, 0
    return _rediger(bilan, ignorees), len(faits)


def _rediger(bilan, ignorees):
    faits = " ".join(b[2].rstrip() for b in bilan if b[0] == "fait")
    reste = []
    for statut, etape, rep in bilan:
        if statut == "echec":
            reste.append(re.sub(r"^(Je |J')", lambda m: m.group(1).lower(), rep.rstrip(". ")))
        elif statut == "inconnu":
            reste.append(f"« {etape} » : je ne sais pas encore le faire tout seul, redites-le-moi seul")
        elif statut == "erreur":
            reste.append(f"« {etape} » : une erreur est survenue, je ne sais pas si c'est fait ; vérifiez avant de me le redire")
        elif statut == "saute":
            reste.append(f"« {etape} » : je ne l'ai pas fait, car l'étape dont elle dépend n'a pas réussi")
        elif statut == "attente":
            reste.append(f"« {etape} » : après votre réponse, redites-le-moi")
    negs = " ".join(_phrase_negation(c) for c in ignorees)
    texte = faits
    if reste:
        texte = (faits + " " if faits else "") + ("Mais je n'ai pas tout fait : " if faits else "Je n'ai rien pu faire : ") \
            + " ; ".join(reste) + "."
    if negs:
        texte = (texte + " " + negs).strip()
    return texte.strip()


# ------------------------------------------------------------------------------------- contexte de la conversation
_VOLUME_SEUL = re.compile(r"^(?:jarvis\W+)?(?:monte|baisse|augmente|diminue|remets|coupe|mets)\b.*\b(?:son|volume)\b")
_AUTRE_APPAREIL = re.compile(r"\b(?:pc|ordinateur|ordi|windows|spotify|chrome|youtube|firefox|edge|deezer|discord|vlc|"
                             r"application|appli|musique|vidéo|video|enceinte|casque|jeu|ps5|apple tv|voix)\b")


def contexte_tele(texte, derniere, quand, maintenant, delai=60):
    """« Allume la télé » puis « monte le son de cinq » : le son de la TÉLÉ (pas celui du PC), si la commande d'avant,
    il y a moins d'une minute, concernait la télé. Renvoie la phrase précisée, ou None (rien à changer)."""
    try:
        t = str(texte or "").lower().strip(" .!?")
        if not t or not derniere or not quand or maintenant - quand > delai:
            return None
        if not _TELE.search(str(derniere).lower()) or _TELE.search(t) or _AUTRE_APPAREIL.search(t):
            return None
        if not _VOLUME_SEUL.match(t) or _DECLENCHEURS.search(t) and re.search(r",|\bet\b|\bpuis\b", t):
            return None
        return t + " sur la télé"
    except Exception:
        return None
