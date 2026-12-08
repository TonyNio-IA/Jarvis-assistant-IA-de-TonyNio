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

_REPRISE = (r"(?:euh\s+)?(?:non|pardon|oups|enfin|plut[ôo]t|ou plut[ôo]t|je veux dire|je voulais dire|"
            r"non je veux dire|non je voulais dire)")
_SUITE_REPRISE = r"(?:[\s,]+(?:non|pardon|enfin|plut[ôo]t|je veux dire|je voulais dire))*"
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


def corriger(avant, apres):
    """La phrase « avant » avec la valeur « apres » à la place de la dernière valeur du même genre, ou None si
    « apres » n'est pas une valeur du même genre qu'une valeur de « avant »."""
    apres = apres.strip(" ,.;:!").lower()
    m = _VAL_DUREE.match(apres)
    if m and _DUREE.search(avant):
        def duree(d):
            unite = m.group("u") or d.group("u")
            return f"{m.group('n')} {unite}"
        if m.group("u") or not _POURCENT_SUJET.search(avant):
            return _remplacer_derniere(_DUREE, avant, duree)
    m = _VAL_POURCENT.match(apres)
    if m and _POURCENT_SUJET.search(avant) and _POURCENT.search(avant):
        return _remplacer_derniere(_POURCENT, avant, lambda p: p.group("pre") + m.group("n") + p.group("suf"))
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
    return None


def dans_la_phrase(texte):
    """« mets un minuteur de 15 minutes, non 12 » -> « mets un minuteur de 12 minutes ». Le texte inchangé sinon."""
    try:
        brut = str(texte or "")
        if not re.search(r"\b(?:non|pardon|oups|enfin|plut[ôo]t|je veux dire|je voulais dire)\b", brut, re.I):
            return texte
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
        if not precedente or maintenant - (quand or 0) > DELAI_APRES_COUP:
            return None
        t = _chiffres(str(texte or ""))
        m = _SEULE.match(t)
        if not m:
            return None
        corrige = corriger(_chiffres(str(precedente)), m.group("apres"))
        if corrige and corrige.strip().lower() != _chiffres(str(precedente)).strip().lower():
            print(f"Reprise après coup : « {texte} » -> « {corrige} »")
            return corrige
    except Exception as erreur:
        print("Reprise après coup :", type(erreur).__name__, erreur)
    return None
