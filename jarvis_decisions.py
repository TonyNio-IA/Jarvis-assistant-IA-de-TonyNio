# -*- coding: utf-8 -*-
"""Mémoire des décisions et des contradictions (1.82), par-dessus la mémoire habituelle (memoire.json, même format).

Décisions (rangées dans « Projets et décisions », avec leur date et leur raison) :
  « note cette décision : on prend la Clio parce qu'elle consomme moins »   « on a décidé de repeindre le salon en bleu »
  « pourquoi avait-on choisi la Clio ? »   « pourquoi a-t-on décidé de repeindre le salon ? »   « quelles décisions on a prises ? »

Contradictions : quand un nouveau souvenir dit autre chose qu'un ancien (« je préfère le thé » après « je préfère le café »,
« rendez-vous à 14 h » après « rendez-vous à 16 h », « j'aime le poisson » après « je n'aime pas le poisson »), Jarvis garde les
deux, le dit, et attend : « remplace l'ancien » ou « garde l'ancien ». Jamais de suppression sans que tu l'aies demandée."""
import datetime
import re
import time
import unicodedata

import jarvis_memoire

DUREE_CHOIX = 600                 # secondes pendant lesquelles « remplace l'ancien » se rapporte au dernier conflit
_dernier = None                   # (ancien, nouveau, horodatage)
maintenant = None                 # essais : fonction qui renvoie l'horodatage
aujourdhui = None                 # essais : datetime imposé

_RAISON = re.compile(r"\s*(?:,\s*|;\s*|\s)(?:parce qu(?:e|')|car|vu qu(?:e|')|puisqu(?:e|')|étant donné qu(?:e|')|"
                     r"à cause d(?:e |'|u |es )|pour la raison que|c'est (?:parce|pour))\s*", re.I)
_PREFIXE_DEC = r"(?:d[ée]cision|d[ée]cisions)"


def _n(t):
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _date():
    d = aujourdhui or datetime.datetime.now()
    return d.strftime("%d/%m/%Y")


def _now():
    return maintenant() if maintenant else time.time()


# ---------- les décisions ----------

def noter(decision, raison=None):
    """Retient une décision. Renvoie (ok, texte du fait) ; ok = True, False (déjà notée) ou None (écriture ratée)."""
    decision = " ".join(str(decision).split()).strip(" .,;:!?«»\"")
    raison = " ".join(str(raison or "").split()).strip(" .,;:!?«»\"")
    if len(decision) < 3:
        return False, ""
    liaison = "parce qu'" if raison and raison[0].lower() in "aeiouyàâéèêëîïôöùûüh" else "parce que "
    fait = f"Décision du {_date()} : {decision}" + (f", {liaison}{raison}" if raison else "")
    return jarvis_memoire.retenir(fait), fait


def decisions():
    """Les décisions retenues, de la plus récente à la plus ancienne : [{texte, date}]."""
    sortie = []
    for f in jarvis_memoire.tous():
        if re.match(r"^D[ée]cision du \d{2}/\d{2}/\d{4} : ", f["texte"]):
            sortie.append(f)
    return sortie


def _decouper(fait):
    """(date, décision, raison ou None) d'un fait de décision."""
    m = re.match(r"^D[ée]cision du (\d{2}/\d{2}/\d{4}) : (.+)$", fait, re.S)
    if not m:
        return None, fait, None
    reste = m.group(2)
    parts = re.split(r",? parce qu(?:e |')", reste, maxsplit=1)
    return m.group(1), parts[0].strip(), (parts[1].strip() if len(parts) > 1 else None)


def _racines(texte):
    return {m[:5] if len(m) > 5 else m for m in re.sub(r"[^a-z0-9]+", " ", _n(texte)).split()
            if len(m) >= 3 and m not in _VIDES}


_VIDES = set("""les des une que qui pour par avec sans dans sur mon mes ton tes son ses notre nos votre vos leur leurs est sont ete
etait avait avons avions ont eu cette cet ces nous vous ils elles pas plus tres bien aussi mais donc alors comme quand
decision decisions decide decidee decider choisi choisir choisit choix pris prise prendre pourquoi avait on a-t-on""".split())


def trouver(sujet):
    """Les décisions qui parlent du sujet, de la plus pertinente (puis la plus récente) à la moins pertinente."""
    cherche = _racines(sujet)
    if not cherche:
        return []
    notees = []
    for rang, f in enumerate(decisions()):                      # decisions() : du plus récent au plus ancien
        commun = len(cherche & _racines(f["texte"]))
        if commun:
            notees.append((-commun, rang, f))
    notees.sort(key=lambda x: (x[0], x[1]))
    return [f for _, _, f in notees]


def _phrase_decision(f):
    date, decision, raison = _decouper(f["texte"])
    quand = f" le {date}" if date else ""
    if raison:
        liaison = "parce qu'" if raison[0].lower() in "aeiouyàâéèêëîïôöùûüh" else "parce que "
        return f"La décision{quand.replace(' le ', ' du ')} était : {decision}, {liaison}{raison}."
    return f"La décision{quand.replace(' le ', ' du ')} était : {decision}. Je n'ai pas noté la raison."


# ---------- les contradictions ----------

_NEG = re.compile(r"\b(?:ne|n'|pas|plus|jamais|aucun|aucune|non)\b", re.I)


def _mots(texte):
    return ["je" if m == "j" else m for m in re.sub(r"[^a-z0-9]+", " ", _n(texte)).split() if m]


def _sans_negation(mots):
    return [m for m in mots if m not in {"ne", "n", "pas", "plus", "jamais", "non", "aucun", "aucune"}]


def en_conflit(ancien, nouveau):
    """Vrai si les deux souvenirs parlent de la même chose mais ne disent pas la même chose."""
    a, n = _mots(ancien), _mots(nouveau)
    if not a or not n or a == n:
        return False
    if re.match(r"^d[ee]cision du", " ".join(a)) and re.match(r"^d[ee]cision du", " ".join(n)):
        a_, n_ = _decouper(ancien), _decouper(nouveau)
        a, n = _mots(a_[1]), _mots(n_[1])                       # on compare les décisions, pas leurs dates
        if a == n:
            return False
    # 1. la négation change et tout le reste est pareil : « j'aime le poisson » / « je n'aime pas le poisson »
    na, nn = bool(_NEG.search(_n(ancien))), bool(_NEG.search(_n(nouveau)))
    sa, sn = _sans_negation(a), _sans_negation(n)
    if na != nn and sa and set(sa) == set(sn):
        return True
    # 2. même début (le sujet), valeur différente : « je préfère le café » / « je préfère le thé »
    court = min(len(a), len(n))
    prefixe = 0
    while prefixe < court and a[prefixe] == n[prefixe]:
        prefixe += 1
    suffixe = 0
    while suffixe < court - prefixe and a[-1 - suffixe] == n[-1 - suffixe]:
        suffixe += 1
    ecart = max(len(a), len(n)) - (prefixe + suffixe)
    if prefixe >= 2 and (set(a[:prefixe]) & _UNIQUE) and 1 <= ecart <= 3 and prefixe + suffixe >= max(len(a), len(n)) - 3 and _valeurs_differentes(a, n, prefixe, suffixe):
        return True
    # 3. presque les mêmes mots, mais un nombre change : « rendez-vous mardi à 14 h » / « rendez-vous mardi à 16 h »
    ca, cn = {m for m in a if not m.isdigit()}, {m for m in n if not m.isdigit()}
    nombres_a, nombres_n = {m for m in a if m.isdigit()}, {m for m in n if m.isdigit()}
    if nombres_a and nombres_n and nombres_a != nombres_n and ca and cn:
        proche = len(ca & cn) / max(len(ca), len(cn))
        if proche >= 0.75:
            return True
    return False


_UNIQUE = set("""prefere preferee preferes preference favori favorite favoris favorites habite habitons habites travaille travailles
appelle appelles numero code heure rendez rdv anniversaire adresse mot passe wifi plaque budget prix coute loyer age couleur
prend prenons prends choisi choisit choisis garde gardons achete achetons partons part vendons vend commande reserve
""".split())


def _valeurs_differentes(a, n, prefixe, suffixe):
    milieu_a = a[prefixe:len(a) - suffixe]
    milieu_n = n[prefixe:len(n) - suffixe]
    return bool(milieu_a or milieu_n) and milieu_a != milieu_n


def contradictions(nouveau, sauf=None):
    """Les souvenirs déjà retenus (et pas périmés) qui disent autre chose que « nouveau »."""
    sortie = []
    for f in jarvis_memoire.tous():
        if f["perime"] or f["texte"] == nouveau or f["texte"] == sauf:
            continue
        if en_conflit(f["texte"], nouveau):
            sortie.append(f["texte"])
    return sortie


def avertir(nouveau):
    """Phrase à ajouter après l'enregistrement de « nouveau » s'il contredit un souvenir ; mémorise le choix à faire."""
    global _dernier
    try:
        conflits = contradictions(nouveau)
    except Exception as erreur:
        print("Décisions (contradictions) :", erreur)
        return ""
    if not conflits:
        return ""
    ancien = conflits[0]
    _dernier = (ancien, nouveau, _now())
    date, dec_ancien, _r = _decouper(ancien)
    texte_ancien = dec_ancien if date else ancien
    return (f" Attention, cela contredit « {texte_ancien} ». Dis « remplace l'ancien » ou « garde l'ancien » ; "
            f"en attendant, je garde les deux.")


def _choix_actif():
    return _dernier if _dernier and _now() - _dernier[2] <= DUREE_CHOIX else None


# ---------- les phrases ----------

_NOTER = re.compile(
    r"^\W*(?:(?:s'il te pla[îi]t|s'il vous pla[îi]t),?\s*)?(?:note|enregistre|retiens|m[ée]morise|garde|inscris|consigne|ajoute)\s+"
    r"(?:bien\s+)?(?:cette |la |une |notre |ma |ta )?d[ée]cision\s*(?:suivante\s*)?(?:dans ta m[ée]moire\s*)?"
    r"(?::|,|-|que|qu')?\s*(.+)$", re.I | re.S)
_ON_A_DECIDE = re.compile(
    r"^\W*(?:(?:finalement|donc|alors|bon),?\s*)?(?:on a d[ée]cid[ée]|nous avons d[ée]cid[ée]|j'ai d[ée]cid[ée]|c'est d[ée]cid[ée]|"
    r"c'est d[ée]cision prise|j'ai pris la d[ée]cision|on a pris la d[ée]cision|nous avons pris la d[ée]cision)\s*"
    r"(?:de |d'|que |qu'|:|,)?\s*(.+)$", re.I | re.S)
_POURQUOI = re.compile(
    r"\bpourquoi\s+(?:est-ce qu')?(?:(?:avait-on|avions-nous|a-t-on|avons-nous|avais-je|ai-je|avons nous|as-tu|avais-tu|"
    r"avait on|a t on|on avait|on a|nous avions|nous avons|j'avais|j'ai|ai je|avais je)\s+)"
    r"(?:fini par\s+|bien\s+)?(?:choisi|d[ée]cid[ée]|opt[ée]|retenu|pr[ée]f[ée]r[ée]|pris|voulu)\s*(?:de |d'|le |la |les |l'|du |des |un |une |que |qu')?\s*(.+)$",
    re.I | re.S)
_POURQUOI_SIMPLE = re.compile(r"\bpourquoi (?:ce choix|cette d[ée]cision)\s*(?:pour|sur|de |d'|concernant)?\s*(.*)$", re.I | re.S)
_LISTE = re.compile(r"\b(?:quelles?|liste(?:-moi)?|lis(?:-moi)?|dis-moi|rappelle-moi|montre(?:-moi)?)\b.{0,30}\bd[ée]cisions?\b.{0,40}$|"
                    r"\bqu'est-ce qu'on a d[ée]cid[ée]\s*(?:r[ée]cemment|derni[èe]rement|ces derniers temps)?\s*\??$", re.I)
_REMPLACER = re.compile(r"^\W*(?:oui,?\s*)?(?:remplace|remplacer|[ée]crase|change)\s+(?:l'ancien|l'ancienne|ancien|le vieux|l'ancien souvenir)\b|"
                        r"^\W*(?:garde|retiens|prends)\s+(?:seulement |juste |uniquement )?(?:le nouveau|la nouvelle|le dernier)\b|"
                        r"^\W*oublie\s+l'ancien\b", re.I)
_GARDER_ANCIEN = re.compile(r"^\W*(?:garde|gardons|conserve|retiens)\s+(?:seulement |juste |uniquement |plut[ôo]t )?l'ancien\b|"
                            r"^\W*oublie\s+le nouveau\b|^\W*(?:annule|efface)\s+le nouveau\b|^\W*[ée]carte\s+le nouveau\b", re.I)
_LES_DEUX = re.compile(r"^\W*(?:garde|gardons|conserve)\s+les deux\b", re.I)


def _noter_dit(decision):
    morceaux = _RAISON.split(decision, maxsplit=1)
    dec = morceaux[0]
    raison = morceaux[1] if len(morceaux) > 1 else None
    if len(dec.split()) < 2:
        return None
    ok, fait = noter(dec, raison)
    if ok is None:
        return "Je n'ai pas pu l'enregistrer : le fichier de ma mémoire est inaccessible sur ce PC."
    if ok is False:
        return "Cette décision est déjà notée."
    phrase = "C'est noté, avec sa date" + (" et sa raison." if raison else ". Si tu veux, dis-moi aussi pourquoi.")
    return phrase + avertir(fait)


def commande(brut):
    """Une phrase à dire, ou None si la demande ne concerne ni les décisions ni un conflit en attente."""
    global _dernier
    texte = str(brut or "").replace("’", "'").strip()
    if not texte or len(texte) > 400:
        return None
    try:
        if jarvis_memoire._invite():
            return None
    except Exception:
        pass
    # choix après une contradiction
    actif = _choix_actif()
    if actif and _LES_DEUX.match(texte):
        _dernier = None
        return "Entendu, je garde les deux souvenirs."
    if actif and _GARDER_ANCIEN.match(texte):
        _dernier = None
        retire = jarvis_memoire.oublier_exact(actif[1])
        return "C'est fait, j'ai gardé l'ancien et oublié le nouveau." if retire else "Je ne retrouve plus le nouveau souvenir."
    if actif and _REMPLACER.match(texte):
        _dernier = None
        retire = jarvis_memoire.oublier_exact(actif[0])
        return "C'est fait, j'ai remplacé l'ancien souvenir par le nouveau." if retire else "Je ne retrouve plus l'ancien souvenir."
    if not actif and len(texte.split()) <= 4 and (_REMPLACER.match(texte) or _GARDER_ANCIEN.match(texte)) \
            and re.search(r"\bl'ancien\b|\ble nouveau\b", texte, re.I):
        return "Je n'ai aucune contradiction en attente."
    m = _NOTER.match(texte) or _ON_A_DECIDE.match(texte)
    if m:
        return _noter_dit(m.group(1))
    m = _POURQUOI.search(texte)
    if m:
        sujet = m.group(1).strip(" .!?")
        trouves = trouver(sujet)
        if not trouves:
            return f"Je n'ai noté aucune décision sur {sujet}."
        return _phrase_decision(trouves[0])
    m = _POURQUOI_SIMPLE.search(texte)
    if m and m.group(1).strip(" .!?"):
        trouves = trouver(m.group(1))
        if trouves:
            return _phrase_decision(trouves[0])
        return f"Je n'ai noté aucune décision sur {m.group(1).strip(' .!?')}."
    if _LISTE.search(texte):
        liste = decisions()
        if not liste:
            return "Je n'ai noté aucune décision pour l'instant. Dis « note cette décision » suivi de la décision."
        morceaux = []
        for f in liste[:5]:
            date, dec, _r = _decouper(f["texte"])
            morceaux.append(f"{date} : {dec}")
        debut = "La dernière décision notée : " if len(morceaux) == 1 else f"Les {len(morceaux)} dernières décisions notées : "
        return debut + " ; ".join(morceaux) + "."
    return None
