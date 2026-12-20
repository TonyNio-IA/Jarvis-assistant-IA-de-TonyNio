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
CITE = re.compile(r"(«[^»]*»|\"[^\"]*\")")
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
        return v[:-2] + "ez"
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


def _imperatifs(s):                    # en début de proposition, avec leurs pronoms (« redis-moi », « mets-y »)
    sortie, dernier = [], 0
    for m in _MOT.finditer(s):
        mot = m.group(0)
        base = mot.split("-")[0].lower()
        if base in IMPERATIFS and _en_debut(s[:m.start()]):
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
        return avant + ": «" + apres.strip() + "»"
    return FIN_COMMANDE.sub(entourer, texte)


def vouvoyer(texte):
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
