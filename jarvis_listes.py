# -*- coding: utf-8 -*-
"""JARVIS 2.23 - les listes dites naturellement (problèmes n° 113, 188, 252, 296, 297, 304, 329, 341).

  - plusieurs listes : « crée une liste vacances », « ajoute maillot de bain à la liste vacances », « lis la liste vacances »,
    « supprime la liste vacances » (avec un « oui »), « quelles sont mes listes » ;
  - se reprendre dans la phrase : « ajoute du lait, non pardon, du beurre à la liste » n'ajoute que le beurre ;
  - enlever un article par son nom, même ajouté avec une quantité (« deux paquets de pâtes ») ;
  - pendant la dictée, seuls les articles sont écrits (« euh », « attends », « maman est au téléphone » ne le sont pas).
Les listes de courses et de tâches gardent leurs commandes habituelles (jarvis_pratique). Même fichier : liste.json."""
import re
import time

_CONNUES = r"courses?|commissions|achats|t[âa]ches|choses [àa] faire|faire"
_VERBES_AJOUT = r"(?:r?ajoutes?|r?ajouter|mets|mettre|inscris|note)"


# ---------- Se reprendre (n° 329) ----------

_MOT = (r"(?:(?:euh|heu|ah|oh|attends)\W+)*(?:non pas ça|non pardon|non plutôt|non finalement|pardon|plutôt|finalement|enfin non|je voulais dire|je veux dire|non)"
        r"(?:\W+(?:pardon|plutôt|finalement|je voulais dire|euh|mets|ajoute|à|a))*")
_HEURE = r"(?:à |a )?(?:\d{1,2} ?(?:h(?:eures?)?)(?: ?\d{2}| et demie| et quart| moins le quart)?|midi|minuit)"
_JOUR = r"(?:demain|après-demain|ce soir|lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)"
_REPRISE_MOMENT = re.compile(rf"^(?P<d>.*?)(?P<x>{_HEURE}|{_JOUR})\s*,?\s*{_MOT}\W+(?P<y>{_HEURE}|{_JOUR})\s*,?\s*(?P<f>.*)$", re.I)
_REPRISE_LISTE = re.compile(rf"^(?P<v>\W*(?:jarvis\W+)?(?:ajoute|rajoute|mets|note)\s+)(?P<x>[^,]+?)\s*,\s*{_MOT}\s*,?\s+(?P<y>.+?)(?P<f>\s+(?:à|a|sur|dans) (?:ma|la) liste.*)$", re.I)
_SAUF = re.compile(r"\s*,?\s*(?:sauf|excepté|a moins qu'|à moins qu')\s*(?:s'|qu')?(?:il|elle|ils|elles) (?:y )?(?:est|sont|soit|soient)(?: y)?(?: déjà| deja)?(?: dessus| dedans)?\W*$|\s*,?\s*(?:s'il|si il|si elle|s'ils) n'y (?:est|sont) pas(?: déjà| deja| encore)?\W*$", re.I)


def reprise(q):
    """La phrase telle qu'elle a été corrigée par la personne en parlant ; inchangée si elle ne s'est pas reprise."""
    t = str(q or "").replace("’", "'")
    if re.search(r"\bliste\b", t, re.I):
        t2 = _SAUF.sub("", t)                                  # « sauf s'il y est déjà » : jamais deux fois le même article
        if t2 != t:
            return t2
        m = _REPRISE_LISTE.match(t)
        if m:
            avant = m["x"].rsplit(" et ", 1)                    # « du pain et du lait, non du beurre » : seul le dernier est remplacé
            return f"{m['v']}{avant[0] + ' et ' if len(avant) > 1 else ''}{m['y']}{m['f']}"
    if re.search(r"\b(?:rappel\w*|r[ée]veil\w*|alarme|minuteur|rendez-vous|pr[ée]viens|agenda)\b", t, re.I):
        m = _REPRISE_MOMENT.match(t)
        if m and bool(re.fullmatch(_HEURE, m["x"], re.I)) == bool(re.fullmatch(_HEURE, m["y"], re.I)):
            y = m["y"]
            y = "à " + re.sub(r"^(?:à|a) ", "", y) if re.fullmatch(_HEURE, y, re.I) else y
            return re.sub(r"\s+", " ", f"{m['d']}{y} {m['f']}").strip()
    return q


# ---------- Un article sans sa quantité (n° 297) ----------

_QUANTITE = re.compile(r"^(?:(?:\d+(?:[.,]\d+)?|une?|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|douze|quelques|plusieurs) )?(?:(?:paquets?|bouteilles?|bo[iî]tes?|kilos?|kg|grammes?|g|litres?|l|packs?|pots?|sachets?|"
                       r"tranches?|barquettes?|douzaines?|bocaux|bocal|tubes?|rouleaux|rouleau) (?:de |d'))?(?:du |de la |de l'|des |les |le |la |l'|d'|de )?", re.I)


def sans_quantite(article):
    import jarvis_pratique as P
    s = _QUANTITE.sub("", P._sans_accents(str(article).lower().replace("’", "'").replace("œ", "oe").strip()))
    return " ".join(w[:-1] if len(w) > 3 and w[-1] in "sx" else w for w in s.split())


def viser(cherche, liste):
    """Les articles de la liste qui ont exactement ce nom, quantité mise à part."""
    n = sans_quantite(cherche)
    return [i for i, a in enumerate(liste) if n and sans_quantite(a) == n]


# ---------- Plusieurs listes (n° 113) ----------

_NOMMEE = r"(?:la |ma |une |notre )?(?:nouvelle )?liste (?:(?:nommée|nommee|appelée|appelee|intitulée|intitulee|qui s'appelle) |(?:de |des |du |d'|pour (?:les |la |le |l')?))?(?P<nom>[\w'àâäçéèêëîïôöùûüœ-]+(?: [\w'àâäçéèêëîïôöùûüœ-]+){0,3})"
_DEBUT = r"^\W*(?:jarvis\W+)?(?:(?:tu peux|peux-tu|est-ce que tu peux) )?"
_CREER = re.compile(_DEBUT + r"(?:cr[ée]e[rsz]?|fais|faire|commence|commencer|ouvre|prépare|prepare)(?:-moi)? " + _NOMMEE + r"\W*$", re.I)
_AJOUTER = re.compile(_DEBUT + _VERBES_AJOUT + r"(?:-moi)? (?P<quoi>.+?) (?:à|a|sur|dans) " + _NOMMEE + r"\W*$", re.I)
_ENLEVER = re.compile(_DEBUT + r"(?:enl[èe]ve[rsz]?|retire[rsz]?|supprime[rsz]?|raye[rsz]?|efface[rsz]?|barre[rsz]?) (?P<quoi>.+?) (?:de|sur|dans) " + _NOMMEE + r"\W*$", re.I)
_LIRE = re.compile(_DEBUT + r"(?:(?:re)?lis(?:-moi)?|dis-moi|donne-moi|montre(?:-moi)?|affiche(?:-moi)?|qu'est-ce qu'il y a (?:sur|dans)|qu'y a-t-il (?:sur|dans)|il y a quoi (?:sur|dans)|c'est quoi) " + _NOMMEE + r"\W*$", re.I)
_VIDER = re.compile(_DEBUT + r"(?P<v>vide[rsz]?|efface[rsz]?|supprime[rsz]?|enl[èe]ve[rsz]?) " + _NOMMEE + r"\W*$", re.I)
_QUELLES = re.compile(_DEBUT + r"(?:quelles (?:sont |listes )(?:mes listes|j'ai|ai-je|tu as)|(?:lis|montre|donne)(?:-moi)? (?:toutes )?mes listes|j'ai quoi comme listes|mes listes)\W*$", re.I)
_PAS_UN_NOM = re.compile(r"^(?:" + _CONNUES + r"|lecture|favoris|fichiers|routines|rappels|minuteurs|r[èe]gles|sites|profils|contacts|commandes|ce que|tout|noire|blanche|d'attente|attente|schindler|"
                         r"films?|jeux|pays|pr[ée]sidents?|rois|d[ée]partements|r[ée]gions|villes?|personnes|imprimantes|logiciels|programmes|applications|fen[êe]tres|onglets|r[ée]seaux|wifi|demain|aujourd'hui|apr[èe]s-demain|ce (?:soir|matin|midi|week)|(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)|s'il.*|stp|svp|jarvis)\b", re.I)


def _nom(brut, listes):
    n = re.sub(r"\s+(?:s'il te pla[iî]t|stp|svp|merci)$", "", str(brut).strip().lower())
    if _PAS_UN_NOM.match(n):
        return None
    import jarvis_pratique as P
    k = P._sans_accents(n)
    return next((x for x in listes if P._sans_accents(x.lower()) == k), n)


def _limite():
    import jarvis_enfant
    import jarvis_extras
    return jarvis_enfant.actif() or jarvis_extras.invite()


def commande(texte, demander=None):
    """Les listes qui portent un nom. None pour les courses, les tâches et tout le reste."""
    t = str(texte or "").replace("’", "'").strip()
    if not re.search(r"\blistes?\b", t, re.I):
        return None
    import jarvis_pratique as P
    try:
        listes = P._lire_listes()
    except P.ListeIllisible:
        return None                                              # la commande habituelle l'explique
    autres = [x for x in listes if x not in ("courses", "tâches")]
    try:
        if _QUELLES.match(t):
            tout = [f"{x} ({len(v)})" for x, v in listes.items() if v or x in autres]
            return ("Vos listes : " + P._enumerer(tout) + ".").replace("Vos", "Tes") if tout else "Tu n'as aucune liste. Dis par exemple « crée une liste vacances »."
        m = _CREER.match(t)
        if m and re.search(r"\bcr[ée]e|nouvelle|nomm|appel|intitul", t, re.I):
            nom = _nom(m["nom"], listes)
            if not nom:
                return None
            if nom in listes:
                return f"Tu as déjà une liste {nom}."
            with P._verrou_liste:
                listes = P._lire_listes()
                listes[nom] = []
                P._ecrire_listes(listes)
            return f"C'est fait : la liste {nom} est créée. Dis par exemple « ajoute une lampe à la liste {nom} »."
        for motif in (_AJOUTER, _ENLEVER, _LIRE, _VIDER):
            m = motif.match(t)
            nom = _nom(m["nom"], listes) if m else None
            if not nom:
                continue
            if motif is _AJOUTER:
                import jarvis_liste_dictee
                neufs = jarvis_liste_dictee.articles(m["quoi"])
                if not neufs:
                    return None
                with P._verrou_liste:
                    listes = P._lire_listes()
                    creee = nom not in listes
                    l = listes.setdefault(nom, [])
                    deja = {P._sans_article(x) for x in l}
                    neufs = [x for x in neufs if P._sans_article(x) not in deja]
                    l.extend(neufs)
                    P._ecrire_listes(listes)
                if not neufs:
                    return f"C'est déjà sur ta liste {nom}."
                return ("Je crée la liste " + nom + " et j'y mets " if creee else "J'ajoute ") + P._enumerer(neufs) + ("." if creee else f" à ta liste {nom}.")
            if nom not in listes:
                if motif is _LIRE and not re.search(r"\bma liste\b", t, re.I):
                    return None                                   # « c'est quoi la liste de… » : une question ordinaire
                return f"Tu n'as pas de liste {nom}."
            if motif is _ENLEVER:
                with P._verrou_liste:
                    listes = P._lire_listes()
                    l = listes.get(nom, [])
                    vus = viser(m["quoi"], l)
                    if not vus:
                        return f"Je ne trouve pas {m['quoi']} sur ta liste {nom}."
                    x = l.pop(vus[0])
                    P._ecrire_listes(listes)
                return f"J'enlève {x} de ta liste {nom}."
            if motif is _LIRE:
                l = listes[nom]
                return f"Sur ta liste {nom} : {P._enumerer(l)}." if l else f"Ta liste {nom} est vide."
            if _limite():
                return "Supprimer une liste est réservé aux adultes de la maison."
            if not demander:
                return None
            contenu, garder = list(listes[nom]), re.match(r"vide", m["v"], re.I)

            def effacer():
                with P._verrou_liste:
                    listes_ = P._lire_listes()
                    if listes_.get(nom) != contenu:
                        return "La liste a changé entre-temps. Je n'ai rien effacé."
                    if garder:
                        listes_[nom] = []
                    else:
                        listes_.pop(nom)
                    P._ecrire_listes(listes_)
                return f"Ta liste {nom} est vide." if garder else f"La liste {nom} est supprimée."
            demander(effacer)
            n = len(contenu)
            return f"La liste {nom} contient {n} chose{'s' if n > 1 else ''}. Je la {'vide' if garder else 'supprime'} ? Dis oui pour confirmer."
    except (OSError, P.ListeIllisible) as erreur:
        print("Listes :", type(erreur).__name__)
        return "Je n'ai pas pu enregistrer ta liste : le fichier est occupé. Redemande-le-moi dans un instant."
    return None


# ---------- Pendant la dictée (n° 252) : n'écrire que des articles ----------

_BRUIT = re.compile(r"^\W*(?:(?:euh|heu|hum|ben|bah|alors|bon|donc|voyons|attends?|attendez|une seconde|deux secondes|une minute|deux minutes|je reflechis|je cherche|oups|mince|zut|pardon|excuse moi|desole|non|oui|ouais|ok|"
                    r"d'accord|voila|et puis|quoi d'autre|c'est quoi deja|je me suis trompee?|je ne sais plus|laisse moi reflechir|encore)\W*)+$")
_FIN = re.compile(r"^\W*(?:jarvis\W+)?(?:c'est (?:tout|bon|fini)|ce sera tout|ca suffit|j'ai fini|on a tout|il ne manque rien|rien d'autre)(?:\W+(?:merci|jarvis|pour (?:aujourd'hui|l'instant|le moment)|je crois|je pense))*\W*$")
_NON_PAS = re.compile(r"^\W*(?:ah |oh |euh )?(?:non|nan)?\W*(?:non )?pas (?:de |du |des |d'|de la |la |le |les )?(?P<x>[^,]+?)(?:\s*,\s*(?:mais )?|\s+mais (?:plutot )?)(?P<y>.+?)\W*$|"
                      r"^\W*(?:non\W+)?pas (?:de |du |des |d'|de la |la |le |les )?(?P<x2>[^,]+?)\W*$")
_REMPLACE = re.compile(r"^\W*(?:remplace|change|echange)\s+(?P<x>.+?)\s+(?:par|contre|pour)\s+(?P<y>.+?)\W*$")
_FAUT = re.compile(r"^\W*(?:et )?(?:il (?:me |nous )?(?:faut|faudrait|manque)|on n'a plus|il n'y a plus|j'ai plus|je n'ai plus|on a besoin|j'ai besoin|n'oublie pas|achete|prends|pense a|je veux|je voudrais)(?: aussi| encore| acheter| prendre)*\s+(?P<y>.+?)\W*$")
_PHRASE = re.compile(r"\b(?:je|j'|tu|il est|on va|nous|vous|est-ce|pourquoi|comment|quand|suis|sais|crois|pense|parle|entends|telephone|maman|papa arrive)\b|\?")


def _retirer(x, nom):
    import jarvis_pratique as P
    with P._verrou_liste:
        listes = P._lire_listes()
        l = listes.get(nom, [])
        vus = viser(x, l)
        if not vus:
            return False
        for i in reversed(vus):
            l.pop(i)
        P._ecrire_listes(listes)
    return True


def pendant_dictee(t, etat):
    """("dit", réponse), ("phrase", à traiter comme une dictée), ("dehors", None) = une autre demande, ou None = suite habituelle."""
    import jarvis_liste_dictee as D
    n = D._norm(t)
    if _FIN.match(n):
        return ("phrase", "c'est tout")
    if _BRUIT.match(n):
        etat["dernier"] = time.time()
        return ("dit", "Prends ton temps." if re.search(r"attend|seconde|minute|reflech|cherche|euh", n) else "Je n'ai rien noté. Autre chose ?")
    m = _REMPLACE.match(n)
    if m:
        etat["dernier"] = time.time()
        ok = _retirer(m["x"], etat["nom"])
        D._ajouter(D.articles(_mots(t, m["y"])), etat["nom"])
        return ("dit", ("C'est remplacé." if ok else "Je l'ajoute ; l'autre n'était pas sur la liste.") + " Autre chose ?")
    m = _NON_PAS.match(n)
    if m:
        etat["dernier"] = time.time()
        ok = _retirer(m["x"] or m["x2"], etat["nom"])
        if m["y"]:
            D._ajouter(D.articles(_mots(t, m["y"])), etat["nom"])
        return ("dit", ("Je l'enlève" if ok else "Il n'était pas sur la liste") + (", et j'ajoute " + _mots(t, m["y"]) if m["y"] else "") + ". Autre chose ?")
    m = _FAUT.match(n)
    if m:
        return ("phrase", "ajoute " + _mots(t, m["y"]))
    if _PHRASE.search(n):
        return ("dehors", None)
    return None


def _mots(t, morceau):
    """Le morceau trouvé dans la phrase sans accents, rendu avec les vrais mots de la personne (même nombre de mots, à la fin)."""
    vrais = re.sub(r"\W+$", "", str(t)).split()
    k = len(morceau.split())
    return " ".join(vrais[-k:]) if k <= len(vrais) else morceau
