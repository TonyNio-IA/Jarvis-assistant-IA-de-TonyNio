"""
JARVIS - met en vouvoiement les anciennes réponses écrites en tutoiement (1.81).

Le majordome vouvoie. Beaucoup de réponses locales (plus de 600) ont été écrites avant, en « tu ». Plutôt que de les réécrire
une à une (et d'en oublier), cette conversion prudente les met en « vous » juste avant qu'elles soient dites :
  - ce qui est entre guillemets (« Jarvis, rallume ton micro ») est une phrase à dire à Jarvis : jamais touché ;
  - si un « tu » résiste à la conversion, la phrase est rendue TELLE QUELLE : jamais de mélange tu / vous bancal ;
  - une phrase déjà au vouvoiement n'est pas modifiée.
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
VERBES_TU = {    # « tu <verbe> » / « <verbe>-tu » -> forme en « vous » ; les autres en -es : -ez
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


def _casse(modele, mot):
    return mot[:1].upper() + mot[1:] if modele[:1].isupper() else mot


def _verbe_vous(v):
    v = v.lower()
    if v in VERBES_TU:
        return VERBES_TU[v]
    if v.endswith("es") and len(v) > 3:
        return v[:-2] + "ez"
    if v.endswith("ras") and len(v) > 4:
        return v[:-2] + "ez"
    return None


def _segment(s):
    # « veux-tu », « peux-tu », « es-tu »
    def inversion(m):
        nv = _verbe_vous(m.group(1))
        return (_casse(m.group(1), nv) + "-vous") if nv else m.group(0)
    s = re.sub(r"\b([A-Za-zÀ-ÿ]+)-tu\b", inversion, s)

    # « tu <verbe> »
    def sujet(m):
        nv = _verbe_vous(m.group(3))
        if not nv:
            return m.group(0)
        clitiques = re.sub(r"\bte\b", "vous", re.sub(r"\bt'", "vous ", m.group(2)))
        return ("V" if m.group(1) == "T" else "v") + "ous " + clitiques + nv
    s = re.sub(r"\b([Tt])u\s+((?:(?:me|m'|te|t'|le|la|l'|les|y|en|ne|n'|nous)\s*)*)([A-Za-zÀ-ÿ]+)\b", sujet, s)

    # impératifs en début de proposition (avec leurs pronoms : « redis-moi », « mets-y »)
    sortie, dernier = [], 0
    for m in re.finditer(r"[A-Za-zÀ-ÿ]+(?:-(?:moi|y|en|le|la|les|lui|nous|toi))?", s):
        mot = m.group(0)
        base = mot.split("-")[0].lower()
        avant = s[:m.start()]
        debut = (not avant.strip() or re.search(r"[.;!?»«,(]\s*$", avant) is not None)
        if not debut:
            precedent = re.search(r"([A-Za-zÀ-ÿ']+)\s+$", avant)
            debut = bool(precedent) and precedent.group(1).lower() in DEBUTS
            if not debut and re.search(r"(?:^|[.;!?»«,]\s*)(?:ne\s+|n')$", avant):      # « Ne parle pas », pas « Je ne trouve »
                debut = True
        if debut and base in IMPERATIFS:
            suffixe = mot[len(base):]
            suffixe = suffixe.replace("-toi", "-vous")
            sortie.append(s[dernier:m.start()] + _casse(mot, IMPERATIFS[base]) + suffixe)
            dernier = m.end()
    sortie.append(s[dernier:])
    s = "".join(sortie)

    # possessifs et pronoms
    s = re.sub(r"(?<!\bun )(?<!\ble )(?<!\bce )(?<!\bdu )(?<!\bd'un )\b([Tt])on\b(?=\s+\S)",
               lambda m: "Votre" if m.group(1) == "T" else "votre", s)
    s = re.sub(r"\b([Tt])a\b(?=\s+\S)", lambda m: "Votre" if m.group(1) == "T" else "votre", s)
    s = re.sub(r"\b([Tt])es\b", lambda m: "Vos" if m.group(1) == "T" else "vos", s)
    s = re.sub(r"\b([Tt])oi-même\b", lambda m: "Vous-même" if m.group(1) == "T" else "vous-même", s)
    s = re.sub(r"\b([Tt])oi\b", lambda m: "Vous" if m.group(1) == "T" else "vous", s)
    s = re.sub(r"\b([Tt])e\b(?=\s+[a-zà-ÿ])", lambda m: "Vous" if m.group(1) == "T" else "vous", s)
    s = re.sub(r"\b([Tt])'(?=[aeiouyàâéèêëîïôùûh])", lambda m: "Vous " if m.group(1) == "T" else "vous ", s)
    return s


def _proteger(texte):
    """Met entre « » (pour la conversion seulement) ce qui suit « dites : » : c'est une commande à dire telle quelle."""
    return FIN_COMMANDE.sub(lambda m: m.group(0).split(":", 1)[0] + ": «" + m.group(0).split(":", 1)[1].strip() + "»", texte)


def vouvoyer(texte):
    """La phrase au vouvoiement, ou telle quelle si elle n'est pas en tutoiement / si la conversion n'est pas sûre."""
    if not isinstance(texte, str) or not texte:
        return texte
    hors_citations = CITE.sub(" ", texte)
    # rien qui ressemble à du tutoiement : on ne touche à rien (c'est le cas de toutes les phrases déjà en « vous »)
    if not RESTE_TU.search(hors_citations) and (len(hors_citations.split()) < 4 or not re.search(
            r"(?:^|[.:;!?,]\s*)(?:" + "|".join(sorted(IMPERATIFS, key=len, reverse=True)) + r")(?:-(?:moi|y|en|le|la|les))?\b",
            hors_citations, re.I)):
        return texte
    morceaux = CITE.split(_proteger(texte))
    resultat = "".join(m if i % 2 else _segment(m) for i, m in enumerate(morceaux))
    for protege in re.findall(r": «([^»]*)»", resultat):                       # on retire les « » ajoutés pour protéger
        if "«" + protege + "»" not in texte:
            resultat = resultat.replace(": «" + protege + "»", ": " + protege, 1)
    if RESTE_TU.search(CITE.sub(" ", resultat)):
        return texte
    return resultat
