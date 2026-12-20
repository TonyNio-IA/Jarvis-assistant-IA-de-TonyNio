# -*- coding: utf-8 -*-
"""JARVIS - se reprendre en parlant (P3, proposition 3 ; fait le 08/12/2026).

« Mets un minuteur de quinze minutes. non, douze » -> un seul minuteur, de douze minutes.
« Mets le volume à 30, non 40 » -> le volume à 40. « Mets la fenêtre à gauche, non à droite » -> à droite.

Règle : un mot de reprise (non, pardon, enfin, plutôt, je veux dire, je voulais dire) suivi d'une valeur du MÊME genre
qu'une valeur déjà dite (une durée, un pourcentage, un côté de l'écran, le nom après « pour ») : la nouvelle valeur
remplace l'ancienne. Sinon rien ne change (« non merci », « non, pas maintenant », « dis-moi si oui ou non »).
Les nombres sont comparés après mise en chiffres (jarvis_nombres_ecrits).

La reprise après coup (« non, douze » dans les 20 secondes qui suivent une commande) : apres_coup() renvoie la
commande corrigée ; jarvis_commandes la refait (volume, côté : sans risque) ou corrige le minuteur (jamais deux).
Ne lève jamais d'erreur : en cas de doute, le texte est rendu tel quel."""
import re
import time

DELAI_APRES_COUP = 20          # secondes : « non, douze » corrige la commande d'avant seulement dans ce délai

# 2.17 (objectif 3) : aussi « en fait 20 », « finalement 12 », « euh… attends, plutôt 8 minutes », « ah non, 40 »
_REPRISE = (r"(?:euh\W+)?(?:attends?\W+)?(?:non|pardon|oups|enfin|plut[ôo]t|ou plut[ôo]t|je veux dire|je voulais dire|"
            r"non je veux dire|non je voulais dire|en fait|finalement|ah non|euh non)")
_SUITE_REPRISE = r"(?:[\s,.]+(?:non|pardon|enfin|plut[ôo]t|je veux dire|je voulais dire|en fait|attends?))*"
_DANS_PHRASE = re.compile(r"^(?P<avant>.*\S)[\s,.;:!]+" + _REPRISE + _SUITE_REPRISE + r"[\s,.;:!]+(?P<apres>[^,.;!?]{1,40}?)[\s.!]*$",
                          re.I)
_SEULE = re.compile(r"^\W*(?:jarvis\W+)?" + _REPRISE + _SUITE_REPRISE + r"[\s,.;:!]+(?P<apres>[^,.;!?]{1,40}?)[\s.!]*$", re.I)

_UNITE = r"(?:minutes?|mn|min|secondes?|sec|heures?|h)"
_DUREE = re.compile(r"(?P<n>\d+(?:[.,]\d+)?)\s*(?P<u>" + _UNITE + r")\b", re.I)
_VAL_DUREE = re.compile(r"^(?:de |pour |dans |à |a )?(?P<n>\d+(?:[.,]\d+)?)\s*(?P<u>" + _UNITE + r")?$", re.I)
_POURCENT_SUJET = re.compile(r"\b(?:volume|son|luminosit[ée]|lumi[èe]re|[ée]clairage|batterie|zoom|vitesse)\b", re.I)
_POURCENT = re.compile(r"(?P<pre>\b(?:à|a|au|de)\s+)(?P<n>\d+)(?P<suf>\s*(?:%|pour ?cents?|pourcents?)?)", re.I)
_VAL_POURCENT = re.compile(r"^(?:à |a |au |de )?(?P<n>\d+)\s*(?:%|pour ?cents?|pourcents?)?$", re.I)
_COTES = r"(?:gauche|droite|haut|bas|milieu|centre)"
_COTE = re.compile(r"(?P<pre>\b(?:à|a|en|au|vers la|sur la|de)\s+)(?P<c>" + _COTES + r")\b", re.I)
_VAL_COTE = re.compile(r"^(?:à |a |en |au |vers la |sur la |de )?(?P<c>" + _COTES + r")$", re.I)
_NOM = re.compile(r"(?P<pre>\bpour\s+(?:les |le |la |l'|du |des |de la |mon |ma |mes ))(?P<nom>[^\W\d_][\w'-]{1,30})\s*$", re.I)
_VAL_NOM = re.compile(r"^pour\s+(?P<art>les |le |la |l'|du |des |de la |mon |ma |mes )(?P<nom>[^\W\d_][\w'-]{1,30})$", re.I)


def _chiffres(texte):
    texte = re.sub(r"\s*\bpour ?cents?\b", " %", str(texte or ""), flags=re.I)   # « pour cent » n'est pas « pour 100 »
    try:
        import jarvis_nombres_ecrits
        return jarvis_nombres_ecrits.convertir(texte)
    except Exception:
        return texte


def _sans_reprise_finale(avant):
    """« mets un minuteur de 15 minutes non » (avant « pardon 12 ») : les mots de reprise en trop sont retirés."""
    precedent = None
    while precedent != avant:
        precedent = avant
        avant = re.sub(r"[\s,.;:!]+(?:euh|non|pardon|oups|enfin|plut[ôo]t|ou|je veux dire|je voulais dire)$", "", avant,
                       flags=re.I).strip()
    return avant


def _remplacer_derniere(regex, texte, fabrique):
    """Remplace la DERNIÈRE correspondance de regex dans texte par fabrique(match). None s'il n'y en a pas."""
    derniere = None
    for m in regex.finditer(texte):
        derniere = m
    if derniere is None:
        return None
    return texte[:derniere.start()] + fabrique(derniere) + texte[derniere.end():]


_HEURE = r"(?P<hh>\d{1,2})\s*(?:heures?|h|:)\s*(?P<mm>\d{1,2})?(?!\d)"
_HORAIRE = re.compile(r"\b(?:à|a|vers|pour)\s+(?P<heure>" + _HEURE + r")(?=\s|$|[,.;!?])", re.I)
_HEURE_SEULE = re.compile(r"(?:(?:à|a|vers|pour)\s+)?(?P<heure>" + _HEURE + r")", re.I)


def _valeur(avant, apres):
    """Résoudre par unité. False indique une précision nécessaire, None une autre forme de reprise."""
    horaire = _HEURE_SEULE.fullmatch(apres)
    duree = _VAL_DUREE.fullmatch(apres)
    taux = _VAL_POURCENT.fullmatch(apres)
    if not (horaire or duree or taux):
        return None
    heures = list(_HORAIRE.finditer(avant))
    durees = [m for m in _DUREE.finditer(avant)
              if not any(h.start("heure") <= m.start() < h.end() for h in heures)]
    niveaux = [m for m in _POURCENT.finditer(avant) if _POURCENT_SUJET.search(avant[:m.start()])
               and not any(h.start() <= m.start("n") < h.end() for h in heures + durees)]
    if not (heures or durees or niveaux):
        return None
    nu = apres.isdigit()
    if nu and sum(bool(x) for x in (heures, durees, niveaux)) > 1:
        return False
    if heures and (horaire or (nu and not durees and not niveaux)):
        h = heures[-1]
        if len(heures) > 1 or (durees and horaire and not re.match(r"(?:à|a|vers|pour) ", apres)):
            return False
        if horaire:
            if (int(horaire["hh"]) > 23 or int(horaire["mm"] or 0) > 59
                    or ":" in apres and not horaire["mm"]):
                return False
            return avant[:h.start("heure")] + horaire["heure"] + avant[h.end("heure"):]
        if int(apres) > 23:
            return False
        return avant[:h.start("hh")] + apres + avant[h.end("hh"):]
    if duree and durees and (duree["u"] or not niveaux):
        d = durees[-1]
        return avant[:d.start()] + duree["n"] + " " + (duree["u"] or d["u"]) + avant[d.end():]
    if taux and niveaux:
        n = niveaux[-1]
        return avant[:n.start("n")] + taux["n"] + avant[n.end("n"):]
    return False


def valeur_en_attente(texte):
    """Conserver seulement la partie dont la valeur reste à préciser."""
    if not re.search(_REPRISE, texte, re.I):
        return None
    m = _DANS_PHRASE.match(_chiffres(texte))
    if m:
        avant = _sans_reprise_finale(m["avant"].strip(" ,.;:!"))
        if _valeur(avant, m["apres"].strip().lower()) is False:
            return avant
    return None


def precision_valeur(texte):
    return valeur_en_attente(texte) is not None


def completer_valeur(avant, textes):
    """Une seule valeur explicite, sans autre ordre, compatible avec chaque transcription."""
    choix = set()
    for texte in textes:
        if not texte:
            continue
        valeur = _chiffres(texte).strip(" .,!").lower()
        if len(valeur) > 48:
            return None
        correction = _valeur(avant, valeur)
        if not correction:
            return None
        choix.add(correction)
    if len(choix) == 1:
        return choix.pop()
    return None


def corriger(avant, apres, objets=False):
    """La phrase « avant » avec la valeur « apres » à la place de la dernière valeur du même genre, ou None si
    « apres » n'est pas une valeur du même genre qu'une valeur de « avant »."""
    apres = apres.strip(" ,.;:!").lower()
    valeur = _valeur(avant, apres)
    if valeur is not None:
        return valeur or None
    m = _VAL_COTE.match(apres)
    if m and _COTE.search(avant):
        def cote(c):
            pre = c.group("pre")
            nouveau = m.group("c")
            if nouveau in ("haut", "bas") and pre.strip().lower() in ("à", "a"):
                pre = "en "
            elif nouveau in ("gauche", "droite") and pre.strip().lower() in ("en", "au"):
                pre = "à "
            elif nouveau in ("milieu", "centre") and pre.strip().lower() in ("à", "a", "en"):
                pre = "au "
            return pre + nouveau
        return _remplacer_derniere(_COTE, avant, cote)
    m = _VAL_NOM.match(apres)
    if m and _NOM.search(avant):
        return _remplacer_derniere(_NOM, avant, lambda n: "pour " + m.group("art") + m.group("nom"))
    # 2.17 (objectif 3) : « ouvre Chrome » puis « non, Edge » : seulement un nom court, jamais une remarque ;
    # seulement APRÈS COUP (dans la phrase, « ouvre Chrome, enfin non, Firefox » reste à jarvis_multi)
    o = _OUVRIR.match(avant) if objets else None
    if o and _VAL_OBJET.match(apres) and not _PAS_UN_NOM.search(apres) and apres != o.group("obj").lower():
        return o.group("pre") + apres
    return None


_OUVRIR = re.compile(r"^(?P<pre>\W*(?:jarvis\W+)?(?:ouvre|ouvrir|lance|lancer|d[ée]marre)(?:-moi)?\s+(?:le |la |l'|les )?)"
                     r"(?P<obj>[\w'. -]{2,40}?)\W*$", re.I)
_VAL_OBJET = re.compile(r"^(?:le |la |l'|les )?[^\W\d_][\w'.-]*(?: [\w'.-]+){0,2}$", re.I)
_PAS_UN_NOM = re.compile(r"\b(?:merci|pas|rien|laisse|arr[êe]te|stop|bon|plus|tant|annule|ferme|attends?|oui|ça|ca|"
                         r"c'est|celui|celle|autre|lui|elle|tout|grave|peu|trop|encore|vas-y|ok|d'accord)\b", re.I)

# 2.17 (objectif 3) : « et à New York ? » après l'heure, « et à Paris ? » après la météo, « et de chiens » après des
# images de chats : la même demande, le complément changé. Seulement pour ces demandes de consultation (rien n'est
# créé ni supprimé), et dans les 90 secondes.
DELAI_ET = 90
_ET = re.compile(r"^\W*(?:jarvis\W+)?(?:et|et puis|et sinon|et pour)\s+(?P<prep>à|a|au|aux|en|de|des|du|d'|sur|pour)\s*"
                 r"(?P<quoi>[^,.;!?]{1,40}?)\W*$", re.I)
_CONSULTATION = re.compile(r"\b(?:quelle heure|l'heure|quel temps|m[ée]t[ée]o|temp[ée]rature|images?|photos?|"
                           r"cherche|recherche|d[ée]finition|traduis|traduction)\b", re.I)


def suite_et(texte, precedente):
    """La demande précédente avec le nouveau complément, ou None."""
    m = _ET.match(texte or "")
    if not m or not precedente or not _CONSULTATION.search(precedente):
        return None
    prep, quoi = m.group("prep").lower(), m.group("quoi").strip()
    groupe = {"a": "à", "au": "à", "aux": "à", "des": "de", "du": "de", "d'": "de"}.get(prep, prep)
    debut = {"à": r"(?:à|a|au|aux)", "de": r"(?:de|des|du|d')", "en": r"en", "sur": r"sur", "pour": r"pour"}[groupe]
    if re.search(r"\b(?:quelle heure|l'heure|quel temps|m[ée]t[ée]o|temp[ée]rature)\b", precedente, re.I):
        debut = r"(?:à|a|au|aux|en|de|du|d')"           # un lieu : « météo de Lyon » puis « et à Paris »
    base = precedente.rstrip(" ?!.")
    nouveau = (prep + quoi) if prep.endswith("'") else f"{prep} {quoi}"
    derniere = None
    for x in re.finditer(r"\b" + debut + r"(?=\s|(?<='))", base, re.I):   # la DERNIÈRE préposition du même genre
        derniere = x
    if derniere is not None and derniere.start() > 0:
        return base[:derniere.start()] + nouveau
    return base + " " + nouveau


def dans_la_phrase(texte):
    """« mets un minuteur de 15 minutes, non 12 » -> « mets un minuteur de 12 minutes ». Le texte inchangé sinon."""
    try:
        brut = str(texte or "")
        if not re.search(r"\b(?:non|pardon|oups|enfin|plut[ôo]t|je veux dire|je voulais dire|en fait|finalement)\b",
                         brut, re.I):
            return texte
        # Une nouvelle ouverture explicite remplace la première avant toute exécution.
        ouverture = re.fullmatch(
            r"(?:[\s,]*(?:jarvis|hum|euh|bon)\b[\s,]*)*(?:ouvre|lance)(?:-moi)?\s+[^,;!?]{1,65}?[\s,.;!…]+"
            r"(?:euh[\s,]+)?(?:non|pardon|oups|en fait|finalement|plutôt)(?:[\s,]+(?:finalement|plutôt|en fait))?"
            r"[\s,]+(ouvre|ouvrir|ouvrait|lance|lancer)(?:-moi)?\s+([\w '’.-]{1,60})[!?]*", brut.strip(), re.I)
        if ouverture and not re.search(r"\b(?:pas|jamais|sans|et|puis|annule|oublie|laisse tomber)\b", brut, re.I):
            return ("lance " if ouverture[1].lower().startswith("lanc") else "ouvre ") + ouverture[2]
        t = _chiffres(brut)
        m = _DANS_PHRASE.match(t)
        if not m:
            return texte
        avant = _sans_reprise_finale(m.group("avant").strip(" ,.;:"))
        if _SEULE.match(t) or len(avant.split()) < 2:
            return texte                             # la phrase commence par « non » : rien à reprendre dedans
        corrige = corriger(avant, m.group("apres"))
        if corrige:
            print(f"Reprise : « {brut} » -> « {corrige} »")
            return corrige
    except Exception as erreur:
        print("Reprise :", type(erreur).__name__, erreur)
    return texte


def apres_coup(texte, precedente, quand, maintenant=None):
    """« non, douze » juste après « mets un minuteur de 15 minutes » (moins de 20 s) : la commande d'avant corrigée
    (« mets un minuteur de 12 minutes »), ou None."""
    try:
        maintenant = time.time() if maintenant is None else maintenant
        if not quand or maintenant < quand:
            return None
        if precedente and maintenant - quand <= DELAI_ET:       # 2.17 : « et à New York ? »
            et = suite_et(str(texte or ""), str(precedente))
            if et:
                print(f"Suite : « {texte} » -> « {et} »")
                return et
        if not precedente or maintenant - (quand or 0) > DELAI_APRES_COUP:
            return None
        t = _chiffres(str(texte or ""))
        m = _SEULE.match(t)
        if not m:
            return None
        corrige = corriger(_chiffres(str(precedente)), m.group("apres"), objets=True)
        if corrige and corrige.strip().lower() != _chiffres(str(precedente)).strip().lower():
            print(f"Reprise après coup : « {texte} » -> « {corrige} »")
            return corrige
    except Exception as erreur:
        print("Reprise après coup :", type(erreur).__name__, erreur)
    return None


# La même structure sert aux plateformes, aux navigateurs et aux profils.
# La décision ne lance rien. Seul le circuit habituel peut accepter la nouvelle demande.
_LIAISON = re.compile(r"\b(?:sur|dans|avec|via)\s+",re.I)
_PROFIL = re.compile(r"(?:(?:le|mon|un)\s+)?profil\s+([\w'-]+(?: [\w'-]+){0,2})$",re.I)
_ACTION_CIBLE = re.compile(r"^(?:jarvis[ ,]+)?(?:(?:tu peux|peux-tu|pourrais-tu|vous pouvez|pouvez-vous) )?"
                            r"(?:ouvre|ouvrir|lance|lancer|démarrer?|cherche|recherche|trouve|mets|joue|passe)(?:[- ]moi)?\s+",re.I)
_RUPTURE_CIBLE = re.compile(r"\b(?:non|jamais|pas|sans|sauf|surtout|ou|et|puis|ensuite|si|annule|stop|arrête|"
                             r"oublie|ferme|supprime|efface|écris|envoie|laisse tomber)\b|[,;:!?«»" + '"' + r"]",re.I)


# La première marque de rectification absorbe les marques en chaîne
# (« non, plutôt »). Le nombre de séparateurs n'est pas limité par un
# enchaînement de groupes répétés sur le texte libre.
_REPRISE_CIBLE = re.compile(r"^(?P<avant>.*?\S)[\s,.;:!]+" + _REPRISE +
    r"[\s,.;:!]+(?P<apres>[^.;!?]{1,70}?)[\s.!?]*$", re.I)
_MARQUE_CIBLE = re.compile(r"^" + _REPRISE + r"[\s,.;:!]+", re.I)
_ORDRE_JEU = re.compile(r"(?:(?:tu peux|peux-tu|pourrais-tu|vous pouvez|pouvez-vous) )?"
                         r"(?:ouvre[rs]?|ouvrir|lance[rs]?|démarrer?)(?:[- ]moi)? (.+)", re.I)


def _placer_plateforme(phrase, catalogues):
    """Ne déplacer qu'une plateforme connue et un titre sans autre instruction."""
    texte = re.sub(r"^(?:jarvis[ ,]+)?", "", phrase.strip(" .?!"), flags=re.I)
    debut = _LIAISON.match(texte)
    exclusion = re.fullmatch(r"(.+?)\s+et pas (?:sur|avec|via|dans) (.+)", texte, re.I)
    if not debut and not exclusion:
        return None
    jeux = catalogues().get("jeu", {})
    if not isinstance(jeux, dict):
        return None
    if debut:
        for alias in sorted(jeux, key=len, reverse=True):
            m = re.fullmatch(re.escape(alias)+r"[, ]+(.+)", texte[debut.end():], re.I)
            if m and _RUPTURE_CIBLE.search(m[1]):
                return False
            if m and _ORDRE_JEU.fullmatch(m[1]):
                if _LIAISON.search(m[1]):
                    return False
                return m[1]+" sur "+alias
    elif _ORDRE_JEU.fullmatch(exclusion[1]):
        liens = list(_LIAISON.finditer(exclusion[1]))
        if len(liens)==1 and not _RUPTURE_CIBLE.search(exclusion[1]):
            choisi = jeux.get(exclusion[1][liens[0].end():].casefold())
            exclu = jeux.get(exclusion[2].casefold())
            if choisi:
                return exclusion[1] if exclu and choisi != exclu else False
    return None


def reviser_destination(phrase, catalogues):
    """Renvoie la phrase corrigée, False pour une cible incertaine, None hors périmètre."""
    if not isinstance(phrase,str) or len(phrase)>250:
        return None
    if not _LIAISON.search(phrase):
        return None
    place = _placer_plateforme(phrase, catalogues)
    if place is not None:
        return place
    if not _ACTION_CIBLE.match(phrase):
        return None
    m=_REPRISE_CIBLE.fullmatch(phrase)
    if not m:
        return None
    base=m["avant"].rstrip(" ,.;:")
    suite = m["apres"]
    while marque := _MARQUE_CIBLE.match(suite):
        suite = suite[marque.end():]
    remplacement=_LIAISON.match(suite)
    valeur=suite[remplacement.end():].strip() if remplacement else suite.strip()
    if not remplacement and re.match(r"^(?:merci|annule|stop|oublie|laisse tomber|pas)\b",valeur,re.I):
        return None
    liens=list(_LIAISON.finditer(base))
    if not liens:
        return None
    def parametre(texte):
        profil=_PROFIL.fullmatch(texte)
        if profil:
            return "profil",profil.span(1)
        familles=[k for k,noms in domaines.items() if texte.casefold() in noms]
        if len(familles)>1:
            return "ambigu", (0,len(texte))
        if familles:
            return familles[0],(0,len(texte))
        return None,None
    try:
        domaines = catalogues()
    except Exception:
        return False
    champs=[]
    for i,lien in enumerate(liens):
        fin=liens[i+1].start() if i+1<len(liens) else len(base)
        famille,span=parametre(base[lien.end():fin].rstrip())
        if famille:
            champs.append((famille,lien.end()+span[0],lien.end()+span[1]))
    if not champs:
        return None
    if _RUPTURE_CIBLE.search(base) or _RUPTURE_CIBLE.search(valeur):
        return False
    famille,span=parametre(valeur)
    if not remplacement and not famille:
        if champs[-1][0] != "profil" or not _PROFIL.fullmatch("profil "+valeur):
            return None
        if _ACTION_CIBLE.match(valeur):
            return False
        famille,span="profil",(0,len(valeur))
    remplaces=[(a,b) for k,a,b in champs if k==famille]
    if famille=="ambigu" or any(k=="ambigu" for k,_,_ in champs) or len(remplaces)!=1 or len(champs)!=len(liens):
        return False
    a,b=remplaces[0]
    return base[:a]+valeur[span[0]:span[1]]+base[b:]
