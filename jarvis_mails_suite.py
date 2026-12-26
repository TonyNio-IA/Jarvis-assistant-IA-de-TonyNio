# -*- coding: utf-8 -*-
"""JARVIS 2.23 - écrire un mail en parlant normalement (problèmes n° 137, 138, 226, 227).

  - « écris à Paul que je passe demain », « remercie Marie par mail », « envoie un mail à Paul et à Marie… » ;
  - « je l'aime » devient « je t'aime », « est-ce qu'elle vient » devient « est-ce que tu viens » (ou « vous » : demandé une fois par personne) ;
  - avant l'envoi : « change le message en… », « ajoute que… », « le deuxième », « Durand », « annule ».
Rien ne part jamais sans « oui »."""
import re
import time

import jarvis_config
from jarvis_reponses import plat

FICHIER_TON = jarvis_config.chemin("mails_ton.json")           # {adresse: "tu" ou "vous"} ; reste sur ce PC
_attente = {"genre": "", "quand": 0.0, "donnees": None}        # question posée : « ton » ou « qui »
_pret = {"quand": 0.0, "donnees": None}                        # le dernier mail relu, pas encore envoyé
DUREE = 180

_FEMININ = re.compile(r"\b(?:maman|mere|soeur|tante|tata|mamie|grand-mere|femme|epouse|fille|copine|cousine|madame|patronne|directrice|collegue|voisine|amie)\b")
_MASCULIN = re.compile(r"\b(?:papa|pere|frere|oncle|tonton|papi|papy|grand-pere|mari|epoux|fils|copain|cousin|monsieur|patron|directeur|voisin|ami)\b")
_PROCHE = re.compile(r"\b(?:maman|papa|(?:mon|ma) (?:mere|pere|soeur|frere|tante|oncle|femme|mari|fille|fils|copine|copain|cousine?|grand-mere|grand-pere|meilleure? amie?|pote)|mamie|papi|papy|tata|tonton|cheri\w*)\b")
_FAMILLE = {"mere": "maman", "pere": "papa", "grand-mere": "mamie", "grand mere": "mamie", "grand-pere": "papi", "grand pere": "papi", "tante": "tata", "oncle": "tonton"}

_V = {"vient": ("viens", "venez"), "est": ("es", "êtes"), "a": ("as", "avez"), "peut": ("peux", "pouvez"), "veut": ("veux", "voulez"), "va": ("vas", "allez"), "doit": ("dois", "devez"), "sera": ("seras", "serez"), "fait": ("fais", "faites"),
      "rentre": ("rentres", "rentrez"), "arrive": ("arrives", "arrivez"), "mange": ("manges", "mangez"), "passe": ("passes", "passez"), "pense": ("penses", "pensez"), "aime": ("aimes", "aimez"), "viendra": ("viendras", "viendrez"),
      "pourra": ("pourras", "pourrez"), "apporte": ("apportes", "apportez"), "sait": ("sais", "savez"), "prend": ("prends", "prenez"), "aura": ("auras", "aurez"), "ira": ("iras", "irez"), "fera": ("feras", "ferez"), "devra": ("devras", "devrez"),
      "travaille": ("travailles", "travaillez"), "reste": ("restes", "restez"), "part": ("pars", "partez"), "trouve": ("trouves", "trouvez"), "cherche": ("cherches", "cherchez"), "peux": ("peux", "pouvez"), "voudrait": ("voudrais", "voudriez"),
      "pourrait": ("pourrais", "pourriez"), "était": ("étais", "étiez"), "avait": ("avais", "aviez"), "voit": ("vois", "voyez"), "dort": ("dors", "dormez"), "garde": ("gardes", "gardez"), "ramène": ("ramènes", "ramenez"), "amène": ("amènes", "amenez")}
_IMPERSONNEL = {"fait": r"\s*(?:-?\d|moins|plus|très |trop |si |assez )?\s*(?:froid|chaud|beau|mauvais|gris|bon|nuit|jour|noir|doux|frais|lourd|soleil|un temps|\d)",
                "est": r"\s*(?:\d|une? heure|midi|minuit|tard|tôt|temps|possible|interdit|important|urgent|dommage|question|prévu)",
                "va": r"\s*(?:pleuvoir|neiger|faire (?:froid|chaud|beau|mauvais)|y avoir|falloir)", "sera": r"\s*(?:tard|\d)", "doit": r"\s*(?:pleuvoir|neiger|y avoir)", "peut": r"\s*(?:pleuvoir|neiger|y avoir)", "reste": r"\s*(?:\d|du|de la|des|un|une|encore|plus)"}
_POSS = {"son": ("ton", "votre"), "sa": ("ta", "votre"), "ses": ("tes", "vos")}


def genre_de(qui, message):
    """« f », « m » ou None. Sans mot de famille, un message qui COMMENCE par elle / il parle à la personne."""
    q = plat(qui)
    if _FEMININ.search(q):
        return "f"
    if _MASCULIN.search(q):
        return "m"
    m = re.match(r"(?:que |qu'|si |s'|est-ce qu')*(elle|il)\b", plat(message))
    return {"elle": "f", "il": "m"}.get(m[1]) if m else None


def a_la_personne(message, qui="", vous=False):
    """Le message, dit à la personne : « je l'aime » -> « je t'aime ». Inchangé dans le doute."""
    t = str(message or "").strip()
    if not t or len(t) > 400:
        return t
    suj = {"f": "elle", "m": "il"}.get(genre_de(qui, t))
    p, k = ("vous", 1) if vous else ("tu", 0)
    debut = t
    if suj:
        def sujet(m):
            verbe, suite = m.group(3).lower(), t[m.end():].lower()
            avant = t[:m.start()].lower()
            if verbe not in _V or (suj == "il" and ((m.group(2) or "").strip() == "y" or re.match(_IMPERSONNEL.get(verbe, r"(?!)"), suite))):
                return m.group(0)
            if re.search(r"\b(?:mon|ma|notre|le|la|un|une) \w+(?: \w+)?(?: est| a| va)? ?[^.]{0,30}, ?$", avant) or re.search(r"\b(?:mon|ma|notre) \w+ [^,.]*(?:et |car |mais |parce qu')$", avant):
                return m.group(0)                            # « mon frère est malade, il vient demain » : il, c'est mon frère
            tete = m.group(1).lower()
            return ("Que " if m.group(1)[:1] == "Q" else "que ") + p + " " + (m.group(2) or "") + _V[verbe][k] if tete.startswith("qu") else ("Si " if m.group(1)[:1] == "S" else "si ") + p + " " + (m.group(2) or "") + _V[verbe][k] if tete.startswith("s") else \
                (p.capitalize() if m.group(0)[:1].isupper() else p) + " " + (m.group(2) or "") + _V[verbe][k]
        t = re.sub(r"(qu'|s'|si |\b)" + suj + r" ((?:nous |me |m'|y |en |ne |n')?)([a-zàâéèêîôûç]+)", sujet, t, flags=re.I)
    voy = "aeiouéèêàh"
    t = re.sub(r"\bje (ne |n')?l'([a-zàâéèêîôûç]+)\b", lambda m: "je " + (m[1] or "") + ("vous " if vous else ("t'" if m[2][0].lower() in voy else "te ")) + m[2] if re.match(r"(?:aim|attend|embrass|appel|ador|invit|admir|accompagn|aid|emm)", m[2], re.I) else m.group(0), t, flags=re.I)
    t = re.sub(r"\bje (ne )?(?:la|le) (rappelle|remercie|vois|retrouve|verrai|rejoins|préviens|rappellerai|félicite|dépose|récupère|ramène|recontacte)\b", lambda m: "je " + (m[1] or "") + ("vous " if vous else "te ") + m[2], t, flags=re.I)
    t = re.sub(r"\bje (ne )?lui ([a-zàâéèêîôûç]+)", lambda m: "je " + (m[1] or "") + ("vous " if vous else ("t'" if m[2][0].lower() in voy else "te ")) + m[2], t, flags=re.I)
    parle = t != debut or bool(suj and re.match(r"(?i)(?:que |qu')?(?:son|sa|ses) ", t))
    if parle or re.match(r"(?i)(?:que )?(?:son|sa|ses) (?:colis|commande|dossier|rendez-vous|cadeau|gâteau|train|vol|billet|argent|chèque|clés?|lettre|courrier|voiture|téléphone|ordinateur|facture|papiers?|affaires)\b", t):
        t = re.sub(r"(?i)\b(son|sa|ses)\b(?= \w)", lambda m: (lambda x: x.capitalize() if m[0][0].isupper() else x)(_POSS[m[1].lower()][k]), t)
    t = re.sub(r"\bEst-ce que tu\b", "Est-ce que tu", t)
    return t[:1].upper() + t[1:]


# ---------- « tu » ou « vous » : demandé une seule fois par personne ----------

def _tons():
    try:
        import jarvis_donnees
        d = jarvis_donnees.lire_json(FICHIER_TON, {}, signaler=False)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _garder_ton(adresse, ton):
    try:
        import jarvis_donnees
        d = _tons()
        d[adresse.lower()] = ton
        jarvis_donnees.ecrire_json(FICHIER_TON, d)
    except Exception as erreur:
        print("Mails (tu ou vous) :", type(erreur).__name__)


def preparer(adresse, nom, message, qui, demande, confirmer, sujet=None):
    """Adapte le message à la personne. Renvoie la question « tu ou vous », ou la relecture habituelle."""
    import jarvis_mails as M
    if nom != "toi":
        adapte = a_la_personne(message, qui)
        if adapte != message:
            ton = _tons().get(adresse.lower()) or ("tu" if _PROCHE.search(plat(qui)) or _PROCHE.search(plat(nom)) else None)
            if ton is None:
                _attente.update(genre="ton", quand=time.time(), donnees=(adresse, nom, message, qui, demande, sujet))
                return f"Pour écrire à {nom} : je dis « tu » ou « vous » ? Je te le demande une seule fois."
            message = a_la_personne(message, qui, vous=ton == "vous")
    return relire(adresse, nom, message, demande, confirmer, sujet)


def relire(adresse, nom, message, demande, confirmer, sujet=None):
    import jarvis_mails as M
    r = M._preparer(adresse, nom, message, demande, confirmer, sujet)
    _pret.update(quand=time.time(), donnees=(adresse, nom, message, demande, sujet))
    return r


def plusieurs(qui, message, demande, confirmer, sujet=None):
    """« à Paul et à Marie » : un mail à chacun, après UN seul oui. None si ce n'est pas plusieurs personnes."""
    import jarvis_mails as M
    noms = [re.sub(r"^(?:à|a|au|aux)\s+", "", x.strip()) for x in re.split(r"\s*,\s*|\s+et\s+(?:à\s+|a\s+)?", qui) if x.strip()]
    if len(noms) < 2 or len(noms) > 5:
        return None
    dests = []
    for n in noms:
        d = M._destinataire(n)
        if isinstance(d, str):
            return d + " Je n'ai rien préparé."
        dests.append(d)
    prenom = jarvis_config.PRENOM
    objet = sujet or (f"Message de {prenom}" if prenom else "Message")
    corps = f"Bonjour,\n\n{message}\n" + (f"\n{prenom}\n" if prenom else "")

    def envoyer():
        bilan = [(d[1], M.envoyer(d[0], d[1], objet, corps)) for d in dests]
        rates = [n for n, r in bilan if not str(r).startswith("C'est envoyé")]
        return ("C'est envoyé à " + " et à ".join(n for n, _r in bilan if n not in rates) + "." if len(rates) < len(bilan) else "") + (" Je n'ai pas réussi pour " + " et ".join(rates) + "." if rates else "")
    confirmer(envoyer)
    return f"Je vais envoyer à {' et à '.join(d[1] for d in dests)} : « {message} » Je l'envoie ? Dis oui pour confirmer."


# ---------- Avant les commandes habituelles ----------

_QUI = r"(?P<qui>(?:mon |ma |mes )?[a-z][a-z' -]{1,40}?)"


def mieux_dit(texte):
    """« écris à Paul que je passe demain » -> « envoie un mail à Paul pour lui dire que je passe demain ». None si ce n'en est pas un."""
    t = re.sub(r"(?i)^\W*(?:jarvis\W+)?", "", " ".join(str(texte or "").replace("’", "'").split())).strip()
    s = plat(t)
    m = re.match(r"(?i)(?:écris|ecris|réponds|reponds)(?:[- ]moi)? (?:à|a|au) (?P<qui>[^,:]{2,40}?) (?:par mail )?(?P<suite>(?:que |qu'|pour lui |:).+)$", t)
    if m and not re.match(r"(?i)(?:l'écran|ma place|la main|l'ordinateur|jarvis)\b", m["qui"]):
        return f"envoie un mail à {m['qui']} " + (m["suite"] if m["suite"][0] == ":" or m["suite"].lower().startswith("pour") else "pour lui dire " + m["suite"])
    m = re.match(r"(?i)(?:dis|demande) (?:à|a|au) (?P<qui>[^,:]{2,40}?) par (?:mail|e-?mail|courriel) (?P<suite>(?:que |qu'|si |s'|de |d').+)$", t)
    if m:
        return f"envoie un mail à {m['qui']} pour lui {'demander' if re.match(r'(?i)demande', t) else 'dire'} {m['suite']}"
    m = re.match(r"(?i)(?:envoie|écris|ecris)(?:[- ]moi)? (?:à|a|au) (?P<qui>[^,:]{2,40}?) un (?:petit )?(?:mail|e-?mail|courriel) (?P<suite>.+)$", t)
    if m:
        return f"envoie un mail à {m['qui']} {m['suite']}"
    m = re.match(r"(?i)(?:remercie (?P<a>[^,:]{2,40}?) par (?:mail|e-?mail|courriel)|envoie un mail (?:à|a|au) (?P<b>[^,:]{2,40}?) pour (?:le|la|les) remercier)(?: (?P<s>(?:pour|de|d').*))?$", t)
    if m:
        suite = re.sub(r"(?i)^d(?:e |')(?=(?:avoir|être|m'|nous))", "de ", (m["s"] or "").strip())
        return f"envoie un mail à {m['a'] or m['b']} pour lui dire merci" + (" " + suite if suite else "")
    return None


def avant(texte, confirmer, enfant=False, invite=False):
    """La réponse à un mail en préparation, ("phrase", …) quand la demande est mieux dite autrement, ou None."""
    if enfant or invite:
        return None
    import jarvis_mails as M
    t = " ".join(str(texte or "").replace("’", "'").split())
    s = plat(t)
    if _attente["donnees"] and time.time() - _attente["quand"] < DUREE:
        d, genre = _attente["donnees"], _attente["genre"]
        if re.fullmatch(r"(?:non )?(?:annule|laisse tomber|oublie|rien|stop)(?: le mail| tout)?", s):
            _attente["donnees"] = None
            return ("dire", "D'accord, j'oublie ce mail. Rien n'est parti.")
        if genre == "ton":
            m = re.fullmatch(r"(?:je |on |dis |dis-lui |mets |plutot |avec )*(?:se )?(?:lui )?(?:dis )?(?P<x>tu|vous|tutoie|vouvoie|tutoies?-l[ae]|vouvoies?-l[ae]|le tu|le vous)(?: s'il te plait)?", s)
            if m:
                ton = "vous" if "vou" in m["x"] else "tu"
                adresse, nom, message, qui, demande, sujet = d
                _attente["donnees"] = None
                _garder_ton(adresse, ton)
                return ("dire", relire(adresse, nom, a_la_personne(message, qui, vous=ton == "vous"), demande, confirmer, sujet))
        if genre == "qui":
            contacts, message, demande, qui, sujet = d
            rang = {"premier": 0, "premiere": 0, "un": 0, "deuxieme": 1, "second": 1, "seconde": 1, "deux": 1, "troisieme": 2, "trois": 2, "dernier": -1, "derniere": -1}
            m = re.fullmatch(r"(?:c'est |plutot |a |non )*(?:le |la |numero )?(" + "|".join(rang) + ")", s)
            choix = None
            if m and -1 <= rang[m[1]] < len(contacts):
                choix = contacts[rang[m[1]]]
            else:
                trouves = M.trouver(re.sub(r"^(?:c'est |plutot |a |pour |non )+", "", s), contacts) if len(s.split()) <= 4 else []
                choix = trouves[0] if len(trouves) == 1 else None
            if choix:
                _attente["donnees"] = None
                return ("dire", preparer(choix[1], M._nom_dit(choix), message, qui, demande, confirmer, sujet))
    if _pret["donnees"] and time.time() - _pret["quand"] < DUREE:
        adresse, nom, message, demande, sujet = _pret["donnees"]
        nouveau = None
        m = re.match(r"(?i)\W*(?:non,? )?(?:change|remplace|corrige|modifie)(?:[- ]le)?(?: (?:le texte|tout|ça|le message|le mail))? (?:en|par|pour) (?P<x>.+)$", t)
        if m:
            nouveau = M._message_propre(m["x"])
        else:
            m = re.match(r"(?i)\W*(?:r?ajoute|précise|precise)(?: aussi| lui)?(?: à la fin)? (?:que |qu')(?P<x>.+)$", t)
            if m:
                nouveau = message.rstrip() + " " + M._message_propre(m["x"])
        if nouveau:
            return ("dire", relire(adresse, nom, nouveau, False, confirmer, sujet))
        m = re.match(r"(?i)\W*(?:mets|change|le) (?:comme |le |en )?(?:sujet|objet)(?: (?:en|par|c'est|:))? (?P<x>.{2,80})$", t)
        if m:
            return ("dire", relire(adresse, nom, message, demande, confirmer, m["x"].strip(" .")[:1].upper() + m["x"].strip(" .")[1:]))
        if re.fullmatch(r"(?:non )?(?:annule|laisse tomber|n'envoie (?:pas|rien)|ne l'envoie pas|oublie(?: le mail| ce mail)?)(?: le mail| ce mail)?", s):
            _pret["donnees"] = None
            import jarvis_commandes
            jarvis_commandes._annuler_confirmation()
            M._brouillon.update(qui="", adresse="", message="", demande=False, quand=0.0)
            return ("dire", "D'accord, j'oublie ce mail. Rien n'est parti.")
    if M._brouillon.get("quand") and time.time() - M._brouillon["quand"] < M.BROUILLON_DUREE and re.fullmatch(r"(?:non )?(?:annule|laisse tomber|oublie)(?: le mail| ce mail)?", s):
        M._brouillon.update(qui="", adresse="", message="", demande=False, quand=0.0)
        return ("dire", "D'accord, j'oublie ce mail. Rien n'est parti.")
    if re.match(r"(?:envoie|ecris)(?:-moi)? un (?:e-?mail|mail|courriel) a .{2,40}? (?:demain|ce soir|lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|dans \w+ (?:minutes?|heures?|jours?)|a \d{1,2} ?h)(?: matin| soir)?(?: \d{1,2} ?h)?(?: a \d{1,2} ?h(?:eures?)?)? (?:pour|disant|qui)\b", s):
        return ("dire", "Je ne sais pas envoyer un mail plus tard. Redis-le-moi sans le moment, et je le prépare tout de suite ; ou demande-moi un rappel.")
    mieux = mieux_dit(t)
    return ("phrase", mieux) if mieux else None


def plusieurs_contacts(qui, adresses, message, demande, sujet=None):
    """Garde les personnes trouvées, pour comprendre « Durand » ou « le deuxième » juste après."""
    _attente.update(genre="qui", quand=time.time(), donnees=(list(adresses[:3]), message, demande, qui, sujet))
