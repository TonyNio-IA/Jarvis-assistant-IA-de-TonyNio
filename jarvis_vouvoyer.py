# -*- coding: utf-8 -*-
"""JARVIS - met en vouvoiement les réponses écrites en tutoiement (1.81), juste avant qu'elles soient dites.

  - ce qui est entre guillemets (« Jarvis, rallume ton micro ») est une phrase à dire à Jarvis : jamais touché ;
  - si un « tu » résiste à la conversion, la phrase est rendue TELLE QUELLE : jamais de mélange tu / vous bancal ;
  - une phrase déjà au vouvoiement n'est pas modifiée.
Refonte : toutes les expressions sont préparées une seule fois (avant, la plus grosse était recompilée à chaque
réponse de Jarvis).
"""
import re

IMPERATIFS = {   # impératif en « tu » -> impératif en « vous » (seulement en début de proposition)
    "dis": "dites", "redis": "redites", "mets": "mettez", "réessaie": "réessayez", "essaie": "essayez",
    "clique": "cliquez", "entre": "entrez", "choisis": "choisissez", "ouvre": "ouvrez", "ferme": "fermez",
    "appuie": "appuyez", "reviens": "revenez", "regarde": "regardez", "lis": "lisez", "patiente": "patientez",
    "attends": "attendez", "précise": "précisez", "répète": "répétez", "vérifie": "vérifiez", "branche": "branchez",
    "relance": "relancez", "reprends": "reprenez", "écris": "écrivez", "tape": "tapez", "passe": "passez",
    "sélectionne": "sélectionnez", "active": "activez", "désactive": "désactivez", "coupe": "coupez",
    "rallume": "rallumez", "confirme": "confirmez", "parle": "parlez", "va": "allez", "fais": "faites",
    "prends": "prenez", "utilise": "utilisez", "change": "changez", "retiens": "retenez", "garde": "gardez",
    "cherche": "cherchez", "trouve": "trouvez", "installe": "installez", "télécharge": "téléchargez",
    "connecte": "connectez", "colle": "collez", "copie": "copiez", "ajoute": "ajoutez", "supprime": "supprimez",
    "efface": "effacez", "demande": "demandez", "laisse": "laissez", "pense": "pensez", "pose": "posez",
    "commence": "commencez", "recommence": "recommencez", "continue": "continuez", "sois": "soyez",
    "redémarre": "redémarrez", "démarre": "démarrez", "lance": "lancez", "contacte": "contactez",
    "indique": "indiquez", "donne": "donnez", "autorise": "autorisez", "accepte": "acceptez", "refuse": "refusez",
    "valide": "validez", "dépose": "déposez", "rends": "rendez", "sors": "sortez", "reste": "restez",
    "ressaie": "ressayez", "décris": "décrivez", "suis": "suivez", "cite": "citez", "nomme": "nommez",
    "tiens": "tenez", "viens": "venez", "aide": "aidez", "ignore": "ignorez", "oublie": "oubliez",
    "modifie": "modifiez", "remplis": "remplissez", "coche": "cochez", "décoche": "décochez", "crée": "créez", "redemande": "redemandez",
    "rappelle": "rappelez", "note": "notez", "enlève": "enlevez", "remets": "remettez", "rouvre": "rouvrez", "débranche": "débranchez",
    "enregistre": "enregistrez", "éteins": "éteignez", "allume": "allumez", "rapproche": "rapprochez", "renomme": "renommez", "déplace": "déplacez",
    "touche": "touchez", "retourne": "retournez", "retire": "retirez", "recrée": "recréez", "relie": "reliez", "reteste": "retestez", "reclique": "recliquez",
    "éloigne": "éloignez", "méfie": "méfiez", "recopie": "recopiez", "renvoie": "renvoyez",      # 2.23 (n° 69)
    "réponds": "répondez", "relis": "relisez", "redonne": "redonnez", "rebranche": "rebranchez", "réinstalle": "réinstallez", "revérifie": "revérifiez",
    "refais": "refaites", "envoie": "envoyez", "corrige": "corrigez", "consulte": "consultez", "remplace": "remplacez", "écoute": "écoutez",
    "reformule": "reformulez", "verrouille": "verrouillez", "déverrouille": "déverrouillez", "descends": "descendez",
    "arrête": "arrêtez", "bouge": "bougez", "ferme-toi": "fermez-vous", "branche-toi": "branchez-vous",
}
VERBES_TU = {    # « tu <verbe> » / « <verbe>-tu » -> forme en « vous » ; les autres en -es / -ras : -ez
    "peux": "pouvez", "veux": "voulez", "as": "avez", "es": "êtes", "vois": "voyez", "dis": "dites",
    "fais": "faites", "sais": "savez", "dois": "devez", "vas": "allez", "prends": "prenez", "viens": "venez",
    "mets": "mettez", "pourras": "pourrez", "voudras": "voudrez", "auras": "aurez", "seras": "serez",
    "verras": "verrez", "feras": "ferez", "devras": "devrez", "iras": "irez", "sauras": "saurez",
    "pourrais": "pourriez", "voudrais": "voudriez", "devrais": "devriez", "aurais": "auriez",
    "serais": "seriez", "reçois": "recevez", "lis": "lisez", "écris": "écrivez", "choisis": "choisissez",
    "entends": "entendez", "comprends": "comprenez", "attends": "attendez", "reconnais": "reconnaissez",
    "connais": "connaissez", "restes": "restez", "souhaites": "souhaitez", "préfères": "préférez",
}
_B = "\u2063"             # 2.23 (n° 187) : marque invisible, autour de ce qui vient de la personne ; retirée avant de parler
_VOUS = set(IMPERATIFS.values())
CITE = re.compile(r"(«[^»]*»|\"[^\"]*\"|\u2063[^\u2063]*\u2063)")
_ENTRE = re.compile(r"^entre\s+(?:le|la|les|l'|un|une|autres|\d|midi|minuit|nous|deux)\b|^entre vous (?!-)(?!m[êe]me)", re.I)
_SUJET3 = re.compile(r"^(?:et |ou |puis |mais |alors |donc )?(?:c'est [^,]* )?(?:elle|il|on|elles|ils|ça|cela|windows)\b", re.I)
_SUBORD = re.compile(r"^(?:et |ou |mais )?(?:si|s'il|quand|lorsque|pour|comment|une fois|après|dès|comme|en|dans|sur|au|avec)\b", re.I)
RESTE_TU = re.compile(r"\b(?:tu|ton|ta|tes|toi|te|t'|[A-Za-zÀ-ÿ]+-tu|[A-Za-zÀ-ÿ]+-toi)\b", re.I)
DEBUTS = {"puis", "et", "ou", "alors", "donc", "si", "d'abord", "sinon", "mais"}
FIN_COMMANDE = re.compile(r"(?:\b(?:dis|dites|redis|redites)(?:-moi)?|par exemple|disant)\s*:\s*[^.?!\n]*", re.I)

_IMPERATIF_EN_TETE = re.compile(r"(?:^|[.:;!?,]\s*)(?:" + "|".join(sorted(IMPERATIFS, key=len, reverse=True))
                                + r")(?:-(?:moi|y|en|le|la|les))?\b", re.I)
_INVERSION = re.compile(r"\b([A-Za-zÀ-ÿ]+)-tu\b")
# 2.17 : un pronom entier suivi d'une espace, ou une élision (m', t', l', n') : avant, « en », « te »… étaient pris au milieu
# du verbe (« tu m'entends » → « m' » + « en » + « te » + « nds ») et la phrase restait au tutoiement.
_SUJET = re.compile(r"\b([Tt])u\s+((?:(?:me|te|le|la|les|y|en|ne|nous)\s+|(?:m'|t'|l'|n')\s*)*)([A-Za-zÀ-ÿ]+)\b")
_MOT = re.compile(r"[A-Za-zÀ-ÿ]+(?:-(?:moi|y|en|le|la|les|lui|nous|toi))?")
_FIN_PROPOSITION = re.compile(r"[.;:!?»«,(]\s*$")       # 2.17 : « : » aussi (« un autre appareil : choisis… »)
_MOT_PRECEDENT = re.compile(r"([A-Za-zÀ-ÿ']+)\s+$")
_NEGATION = re.compile(r"(?:^|[.;!?»«,]\s*)(?:ne\s+|n')$")       # « Ne parle pas », pas « Je ne trouve »
_TE, _T_APOS = re.compile(r"\bte\b"), re.compile(r"\bt'")
_PROTEGE = re.compile(r": «([^»]*)»")
_PRONOMS = (   # (motif, remplacement si majuscule, si minuscule)
    (re.compile(r"(?<!\bun )(?<!\ble )(?<!\bce )(?<!\bdu )(?<!\bd'un )\b([Tt])on\b(?=\s+\S)"), "Votre", "votre"),
    (re.compile(r"\b([Tt])a\b(?=\s+\S)"), "Votre", "votre"),
    (re.compile(r"\b([Tt])es\b"), "Vos", "vos"),
    (re.compile(r"\b([Tt])oi-même\b"), "Vous-même", "vous-même"),
    (re.compile(r"\b([Tt])oi\b"), "Vous", "vous"),
    (re.compile(r"\b([Tt])e\b(?=\s+[a-zà-ÿ])"), "Vous", "vous"),
    (re.compile(r"\b([Tt])'(?=[aeiouyàâéèêëîïôùûh])"), "Vous ", "vous "),
)


def _casse(modele, mot):
    return mot[:1].upper() + mot[1:] if modele[:1].isupper() else mot


def _verbe_vous(v):
    v = v.lower()
    if v in VERBES_TU:
        return VERBES_TU[v]
    if (v.endswith("es") and len(v) > 3) or (v.endswith("ras") and len(v) > 4):
        r = v[:-2]
        if v.endswith("es"):                     # 2.23 : le radical change avec « vous »
            r = re.sub(r"(?<=[aou])i$", "y", r)                                   # nettoies, appuies, essaies
            r = re.sub(r"(app|ép|ch|renouv|ficel)ell$", r"\1el", r)               # appelles, rappelles, épelles
            r = re.sub(r"jett$", "jet", r)
            r = re.sub(r"è(?=(?:v|n|s|t|l|m)$)", "e", r) if re.search(r"(?:l|m|ch|g|cr|s)è[vnstlm]$|pès$", r) and not re.search(
                r"(?:compl|refl)è[vnstlm]$", r) else re.sub(r"è(?=[a-zç]{1,2}$)", "é", r)
        return r + "ez"
    return None


def _inversion(m):                     # « veux-tu », « peux-tu », « es-tu »
    nv = _verbe_vous(m.group(1))
    return (_casse(m.group(1), nv) + "-vous") if nv else m.group(0)


def _sujet(m):                         # « tu <verbe> »
    nv = _verbe_vous(m.group(3))
    if not nv:
        return m.group(0)
    clitiques = _TE.sub("vous", _T_APOS.sub("vous ", m.group(2)))
    return ("V" if m.group(1) == "T" else "v") + "ous " + clitiques + nv


def _en_debut(avant):
    if not avant.strip() or _FIN_PROPOSITION.search(avant):
        return True
    precedent = _MOT_PRECEDENT.search(avant)
    if precedent and precedent.group(1).lower() in DEBUTS:
        return True
    return bool(_NEGATION.search(avant))


def _suite_tiers(prop):
    """2.23 (n° 267) : vrai si le verbe qui suit continue une énumération dont le sujet est « elle, il, je, Windows »
    (« elle éteint, supprime, envoie… » ne s'adresse pas à la personne)."""
    etat, prop = None, prop.split(":")[-1]
    morceaux = [c.strip() for c in prop.split(",") if c.strip()]
    if morceaux and prop.strip().split(",")[-1].strip() and re.match(r"(?:et |puis )?(?:je |j')", morceaux[-1], re.I):
        return True                    # « je lance la musique et coupe… » : même morceau seulement
    for c in morceaux:
        mot = c.split()[0].split("-")[0].lower()
        if _SUBORD.match(c):
            etat = None
        elif _SUJET3.match(c):
            etat = "tiers"
        elif mot in IMPERATIFS or mot in _VOUS:
            etat = etat if etat == "tiers" and mot in IMPERATIFS else "imp"
        elif len(c.split()) > 3:
            etat = None
    return etat == "tiers"


def _imperatifs(s):                    # en début de proposition, avec leurs pronoms (« redis-moi », « mets-y »)
    sortie, dernier = [], 0
    for m in _MOT.finditer(s):
        mot = m.group(0)
        base = mot.split("-")[0].lower()
        if base in IMPERATIFS and _en_debut(s[:m.start()]):
            avant = s[:m.start()]
            if base == "entre" and _ENTRE.match(s[m.start():]):
                continue               # « Entre le 1er janvier et le 1er mars »
            if "-" not in mot and re.search(r"(?:,|\bet|\bou)\s*$", avant) and _suite_tiers(re.split(r"[.;!?]", avant)[-1]):
                continue
            suffixe = mot[len(base):].replace("-toi", "-vous")
            sortie.append(s[dernier:m.start()] + _casse(mot, IMPERATIFS[base]) + suffixe)
            dernier = m.end()
    sortie.append(s[dernier:])
    return "".join(sortie)


def _segment(s):
    s = _imperatifs(_SUJET.sub(_sujet, _INVERSION.sub(_inversion, s)))
    for motif, majuscule, minuscule in _PRONOMS:
        s = motif.sub(lambda m: majuscule if m.group(1) == "T" else minuscule, s)
    return s


def _proteger(texte):
    """Met entre « » (pour la conversion seulement) ce qui suit « dites : » : c'est une commande à dire telle quelle."""
    def entourer(m):
        avant, apres = m.group(0).split(":", 1)
        if "«" in apres:                              # déjà entre guillemets : protégé
            return m.group(0)
        return avant + ": «" + apres.strip() + "»"
    return FIN_COMMANDE.sub(entourer, texte)


def _mots_de_la_personne():
    """Les textes dictés par la personne (listes, notes, rappels) : jamais changés quand Jarvis les relit."""
    textes = []
    try:
        import jarvis_pratique
        for nom, elements in jarvis_pratique._lire_listes().items():
            textes += [nom] + list(elements)
    except Exception:
        pass
    try:
        import jarvis_config
        import jarvis_donnees
        rappels = jarvis_donnees.lire_json(jarvis_config.chemin("rappels.json"), [], signaler=False)
        textes += [str(x.get("texte") or x.get("quoi") or "") for x in (rappels if isinstance(rappels, list) else []) if isinstance(x, dict)]
        with open(jarvis_config.chemin("notes.txt"), encoding="utf-8-sig", errors="replace") as f:
            textes += [re.sub(r"^\W*(?:\[[^\]]*\]|\d\d/\d\d/\d{4}[^:]*:?\s*\d*\s*[:-])\s*", "", l).strip() for l in f.read(60000).splitlines()]
    except Exception:
        pass
    return sorted({t.strip(" .") for t in textes if len(t.split()) >= 2}, key=len, reverse=True)


def vouvoyer(texte):
    """2.23 (n° 187) : comme avant, sans toucher aux mots de la personne (« regarde les promos » dans sa liste)."""
    resultat = _vouvoyer(texte)
    if resultat == texte or not isinstance(texte, str) or _B in texte:
        return resultat.replace(_B, "") if isinstance(resultat, str) else resultat
    marque = texte
    for x in _mots_de_la_personne():
        i = marque.lower().find(x.lower())
        if i >= 0 and marque[:i].count(_B) % 2 == 0:
            marque = marque[:i] + _B + marque[i:i + len(x)] + _B + marque[i + len(x):]
    return resultat if marque == texte else _vouvoyer(marque).replace(_B, "")


def _vouvoyer(texte):
    """La phrase au vouvoiement, ou telle quelle si elle n'est pas en tutoiement / si la conversion n'est pas sûre."""
    if not isinstance(texte, str) or not texte:
        return texte
    hors_citations = CITE.sub(" ", texte)
    if not RESTE_TU.search(hors_citations) and (len(hors_citations.split()) < 4
                                                 or not _IMPERATIF_EN_TETE.search(hors_citations)):
        return texte                  # rien qui ressemble à du tutoiement (toutes les phrases déjà en « vous »)
    morceaux = CITE.split(_proteger(texte))
    resultat = "".join(m if i % 2 else _segment(m) for i, m in enumerate(morceaux))
    for protege in _PROTEGE.findall(resultat):                 # on retire les « » ajoutés pour protéger
        if "«" + protege + "»" not in texte:
            resultat = resultat.replace(": «" + protege + "»", ": " + protege, 1)
    return texte if RESTE_TU.search(CITE.sub(" ", resultat)) else resultat
