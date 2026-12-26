# -*- coding: utf-8 -*-
"""
JARVIS - les interdictions de l'utilisateur, gardées comme RÈGLES PERMANENTES (1.74).

Vu dans un rapport du 28/11/2026 : « Est-ce que je peux te donner des interdictions dont tu te souviendras ? », puis
« Ne clique jamais dans League of Legends, Rocket League, Fortnite, Valorant ou Team Fight Tactics »… et la phrase est
partie vers Claude, qui ne l'a pas retenue. Désormais, Jarvis l'enregistre lui-même, tout de suite :
  « ne clique jamais dans League of Legends »          « je t'interdis d'ouvrir mes mails »
  « ne touche plus jamais à mes fichiers »              « tu n'as pas le droit de fermer Chrome »
  « quelles sont tes interdictions ? »                  « supprime l'interdiction sur League of Legends »
  « oublie toutes mes interdictions » (avec confirmation)
Les règles sont dans regles.json (sur ce PC, jamais publié). Elles sont redonnées à Claude avec CHAQUE demande, et
Jarvis les relit avant ses propres actions (clic, touche) et dans le crochet qui surveille Claude.
"""
import json
import os
import re
import threading
import time
import unicodedata

import jarvis_config
import jarvis_donnees

FICHIER = jarvis_config.chemin("regles.json")
NB_MAX = 50
_verrou = threading.Lock()


def _simple(t):
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    return re.sub(r"\s+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


def toutes():
    try:
        d = jarvis_donnees.lire_json(FICHIER, signaler=False)
        return [r for r in d.get("regles", []) if isinstance(r, dict) and r.get("texte")]
    except Exception:
        return []


def _ecrire(regles):
    jarvis_donnees.ecrire_json_ou_erreur(FICHIER, {"regles": regles[-NB_MAX:]}, indent=1)


def ajouter(texte):
    """Enregistre la règle (sans doublon). Renvoie True si elle est nouvelle."""
    texte = _propre(texte)
    with _verrou:
        regles = toutes()
        if any(_simple(r["texte"]) == _simple(texte) for r in regles):
            return False
        regles.append({"texte": texte, "date": time.strftime("%Y-%m-%d %H:%M")})
        _ecrire(regles)
    return True


def trouver(sujet):
    """Les règles dont parle ce sujet (la plus précise s'il y en a plusieurs), sans rien retirer."""
    mots = [m for m in re.findall(r"[a-z0-9]+", _simple(sujet)) if len(m) >= 3 and m not in _MOTS_VIDES]
    if not mots:
        return []
    regles = toutes()
    retirees = [r for r in regles if all(m in _simple(r["texte"]) for m in mots)]
    if not retirees:
        retirees = [r for r in regles if any(m in _simple(r["texte"]) for m in mots)]
    if len(retirees) > 1:
        taille = lambda r: len([m for m in re.findall(r"[a-z0-9]{3,}", _simple(r["texte"])) if m not in _MOTS_VIDES])
        plus_petite = min(taille(r) for r in retirees)
        retirees = [r for r in retirees if taille(r) == plus_petite]
    return [r["texte"] for r in retirees]


def retirer_textes(textes):
    """Retire exactement ces règles. Renvoie celles qui ont été retirées."""
    with _verrou:
        regles = toutes()
        garde = [r for r in regles if r["texte"] not in textes]
        _ecrire(garde)
    return [r["texte"] for r in regles if r["texte"] in textes]


_dernier_refus = {"regle": "", "quand": 0.0}      # la règle qui vient de faire refuser une demande (insistance)
DELAI_INSISTANCE = 180


def noter_refus(regle):
    _dernier_refus.update(regle=str(regle or ""), quand=time.time())
    try:
        import jarvis_jeux
        d = jarvis_jeux._lire()
        d.update(regle=str(regle or ""), regle_quand=time.time())
        jarvis_jeux._ecrire(d)
    except Exception as erreur_incident:
        __import__("jarvis_incidents").noter('sauvegarde ratée', "refus d'une règle", erreur_incident,
                                            "Le refus d'une demande par une règle n'a pas pu être retenu : si on insiste, Jarvis ne s'en souviendra pas.")


def refus_recent():
    """La règle qui a fait refuser une demande il y a moins de 3 minutes (ici ou dans le garde-fou de Claude), ou « »."""
    if _dernier_refus["regle"] and time.time() - _dernier_refus["quand"] < DELAI_INSISTANCE:
        return _dernier_refus["regle"]
    try:
        import jarvis_jeux
        d = jarvis_jeux._lire()
        if d.get("regle") and time.time() - float(d.get("regle_quand") or 0) < DELAI_INSISTANCE:
            return d["regle"]
    except Exception:
        pass
    return ""


def _proposer_retrait(textes, demander_confirmation, vous):
    """Demande confirmation avant de retirer ces règles. Sans moyen de confirmer, ne retire rien."""
    if not textes:
        return None
    if demander_confirmation is None:
        return None

    def faire():
        retirees = retirer_textes(textes)
        _dernier_refus.update(regle="", quand=0.0)
        try:
            import jarvis_jeux
            jarvis_jeux.retirer_autorisation()
            d = jarvis_jeux._lire()
            d.update(regle="", regle_quand=0)
            jarvis_jeux._ecrire(d)
        except Exception as erreur_incident:
            __import__("jarvis_incidents").noter('sauvegarde ratée', 'autorisation de jeu', erreur_incident,
                                                "Une autorisation de jeu n'a pas pu être retirée en même temps que la règle.")
        if not retirees:
            return "Cette règle n'existe plus."
        return ("C'est retiré : « " + " », « ".join(retirees) + " ». " + ("Redemandez" if vous else "Redemande")
                + "-moi ce que " + ("vous voulez" if vous else "tu veux") + ".")
    demander_confirmation(faire)
    quoi = "la règle « " + textes[0] + " »" if len(textes) == 1 else "les règles « " + " », « ".join(textes) + " »"
    return (("Vous voulez" if vous else "Tu veux") + f" vraiment retirer {quoi} ? "
            + ("Dites" if vous else "Dis") + " oui pour confirmer.")


def retirer(sujet):
    """Retire les règles qui parlent de ce sujet. Renvoie la liste des règles retirées."""
    mots = [m for m in re.findall(r"[a-z0-9]+", _simple(sujet)) if len(m) >= 3 and m not in _MOTS_VIDES]
    if not mots:
        return []
    with _verrou:
        regles = toutes()
        retirees = [r for r in regles if all(m in _simple(r["texte"]) for m in mots)]
        if not retirees:                        # un seul mot suffit si aucune règle ne les contient tous
            retirees = [r for r in regles if any(m in _simple(r["texte"]) for m in mots)]
        if len(retirees) > 1:                   # plusieurs règles en parlent : la plus précise seulement
            taille = lambda r: len([m for m in re.findall(r"[a-z0-9]{3,}", _simple(r["texte"])) if m not in _MOTS_VIDES])
            plus_petite = min(taille(r) for r in retirees)
            retirees = [r for r in retirees if taille(r) == plus_petite]
        if retirees:
            _ecrire([r for r in regles if r not in retirees])
    return [r["texte"] for r in retirees]


def tout_effacer():
    with _verrou:
        _ecrire([])


def _propre(texte):
    t = re.sub(r"^\W*(?:jarvis\W+)?", "", str(texte or "").strip(), flags=re.I)
    t = re.sub(r"\s+", " ", t).strip(" .!")
    try:                                         # « league of legends » -> « League of Legends » (texte relu et affiché)
        import jarvis_jeux
        for motif, nom in jarvis_jeux.NOMS_PARLES.items():
            if nom.startswith("le ") or "tactics" in motif:          # Team Fight Tactics garde son nom
                continue
            t = re.sub(r"\b(?:" + motif + r")", nom, t, flags=re.I)
        t = re.sub(r"\bteam ?fight tactics\b", "Team Fight Tactics", t, flags=re.I)
    except Exception:
        pass
    return (t[:1].upper() + t[1:])[:200]


def pour_claude():
    """Le rappel donné à Claude avec CHAQUE demande (vide s'il n'y a aucune règle)."""
    regles = toutes()
    if not regles:
        return ""
    liste = " ; ".join(f"« {r['texte']} »" for r in regles)
    return (f"(RÈGLES PERMANENTES données par {jarvis_config.NOM}, à respecter absolument avant toute action, même si une "
            f"demande les contredit : {liste}. Si une demande les contredit, refuse poliment et rappelle la règle.)\n")


def interdit_dans(appli):
    """La règle qui interdit d'agir (cliquer, taper, toucher, jouer…) dans cette application ou ce jeu, sinon None."""
    try:
        import jarvis_jeux
    except Exception:
        jarvis_jeux = None
    cible = _simple(appli)
    for r in toutes():
        t = _simple(r["texte"])
        if not re.search(r"\b(?:cliqu\w*|clic\w*|touch\w*|tap\w*|appui\w*|agi\w*|jou\w*|accept\w*|lanc\w*|interagi\w*|"
                         r"controle\w*|pilot\w*|automatis\w*|bouge\w*|souris|clavier)\b", t):
            continue
        noms = [_simple(n) for n in (jarvis_jeux.jeux_nommes(t) if jarvis_jeux else [])]
        if cible and (cible in t or any(cible == n for n in noms)):
            return r["texte"]
        if re.search(r"\b(?:aucun jeu|les jeux|dans un jeu|des jeux|mes jeux|jeux video)\b", t) and jarvis_jeux \
                and appli in set(jarvis_jeux.JEUX.values()) | {"le jeu en plein écran"}:
            return r["texte"]
    return None


_VERBES = (("clic", r"cliqu\w*|clic\w*|appui\w*|tap\w*|touch\w*"), ("lance", r"lanc\w*|ouvr\w*|demarr\w*"),
           ("ferme", r"ferm\w*|quitt\w*"), ("supprime", r"supprim\w*|effac\w*"), ("envoie", r"envoi\w*"),
           ("eteins", r"etein\w*|eteindr\w*"), ("redemarre", r"redemarr\w*"), ("installe", r"install\w*"),
           ("desinstalle", r"desinstall\w*"), ("achete", r"achet\w*|pai\w*|pay\w*|command\w*"),
           ("joue", r"jou\w*|mets? de la musique"), ("lis", r"lis|lire|lit|lise\w*"))
_VIDES_REFUS = _MOTS_VIDES_REFUS = set("""jamais plus jamais dans sur avec pour les des une sans toujours mon mes ton tes
quand meme jarvis aucun aucune rien tout tous""".split())


_MEMES = ((r"\b(?:pc|ordi|machine)\b", "ordinateur"), (r"\byou tube\b", "youtube"), (r"\bnavigateurs?\b", "navigateur"), (r"\bcourriels?\b|\be-?mails?\b", "mail"),
          (r"\b(?:vas? sur|va voir|aller sur)\b", "ouvre"), (r"\bvid(?:e|er|es)\b", "supprime"), (r"\bvolume\b", "volume son"), (r"\ble son\b", "le volume son"))


def _pareil(t):
    """2.23 (n° 367) : les façons de dire la même chose, et les pluriels (« rapports » / « rapport »)."""
    for motif, mot in _MEMES:
        t = re.sub(motif, mot, t)
    return re.sub(r"\b([a-z]{4,}?)s\b", r"\1", t)


def _limite_volume(regle, demande):
    """« ne monte jamais le son au-dessus de 50 » : vrai si la demande dépasse."""
    r = re.search(r"\b(?:son|volume)\b.*?(?:au[- ]dessus de|plus (?:haut|fort) que|plus de|a plus de|depasser?)\D*(\d{1,3})", regle)
    d = re.search(r"\b(?:son|volume)\b.*?(?:a|sur) (\d{1,3})\b|\b(?:a fond|au max\w*)\b", demande) if re.search(r"\b(?:son|volume)\b", demande) else None
    return bool(r and d and int(d[1] or 100) > int(r[1]))


def _verbes(t):
    return {nom for nom, motif in _VERBES if re.search(r"\b(?:" + motif + r")\b", t)}


def refus_local(t):
    """Une demande que l'utilisateur s'est interdite (même verbe, même objet) : la phrase de refus, sinon None.
    Ex. règle « Ne lance jamais Fortnite » + « lance Fortnite » -> refus ; « lance League of Legends » n'est pas
    refusé par « Ne clique jamais dans League of Legends » (lancer un jeu reste possible)."""
    s = _simple(t)
    if not s or _AJOUT.search(s) or _RETRAIT.search(s) or _LISTE.search(s):
        return None
    vous = _vous()
    for r in toutes():
        if _limite_volume(_simple(r["texte"]), s):
            noter_refus(r["texte"])
            return f"{'Vous' if vous else 'Tu'} me l'{'avez' if vous else 'as'} interdit : « {r['texte']} »."
    s = _pareil(s)
    verbes = _verbes(" ".join(s.split()[:3]))           # le verbe de la demande est au début
    if not verbes:
        return None
    try:
        import jarvis_jeux
        jeux_demande = set(jarvis_jeux.jeux_nommes(s))
    except Exception:
        jarvis_jeux, jeux_demande = None, set()
    for r in toutes():
        regle = _pareil(_simple(r["texte"]))
        de_regle = _verbes(regle)
        if not (verbes & de_regle or (verbes <= {"lance", "joue"} and de_regle & {"lance", "joue"} and jeux_demande)):
            continue
        jeux_regle = set(jarvis_jeux.jeux_nommes(regle)) if jarvis_jeux else set()
        mots = [m for m in re.findall(r"[a-z0-9]{4,}", regle) if m not in _VIDES_REFUS and not _verbes(m)]
        if (jeux_regle & jeux_demande) or any(re.search(r"\b" + re.escape(m) + r"\b", s) for m in mots):
            vous = _vous()
            noter_refus(r["texte"])
            return (f"{'Vous' if vous else 'Tu'} me l'{'avez' if vous else 'as'} interdit : « {r['texte']} ». "
                    f"Si {'vous voulez' if vous else 'tu veux'} retirer cette règle, {'dites' if vous else 'dis'} : "
                    "supprime cette interdiction.")
    return None


# ---------- compréhension ----------

_MOTS_VIDES = set("""supprime supprimer retire retirer enleve enlever oublie oublier annule annuler efface effacer regle regles
interdiction interdictions sur pour la le les de des du dans mon ma mes ton ta tes une un que qui plus tu peux nouveau
de nouveau jarvis concernant propos""".split())
_AJOUT = re.compile(
    r"^\W*(?:jarvis\W+)?(?:(?:a partir de maintenant|desormais|dorenavant|retiens que|souviens-toi que|note que)\W*)?"
    r"(?:ne\s+\S+(?:\s+(?:plus|jamais))?\s+(?:jamais|plus jamais|plus)\b"
    r"|n'\S+\s+(?:jamais|plus jamais|plus)\b"
    r"|je t'interdis\b|interdiction (?:de|d')\b|tu n'as (?:pas|plus) le droit\b|tu n'as jamais le droit\b"
    r"|il est interdit\b|tu ne dois (?:jamais|plus|pas)\b)")
_AJOUT_SUJETS = re.compile(r"\b(?:cliqu\w*|clic|touch\w*|tap\w*|appui\w*|ouvr\w*|ferm\w*|lanc\w*|supprim\w*|efface\w*|"
                           r"envoi\w*|achet\w*|pay\w*|install\w*|desinstall\w*|modifi\w*|eteins|eteindre|redemarr\w*|"
                           r"jou\w*|accept\w*|parl\w*|dis|dire|lis|lire|mets?|mettre|regard\w*|utilis\w*|connect\w*|"
                           r"partag\w*|publi\w*|enregistr\w*|agi\w*|reveill\w*|propos\w*|demand\w*|pos\w*)\b")
_RAPPEL = re.compile(r"\bje (?:viens de |t'ai |te l'ai |t'avais )?(?:te )?(?:dit|dis|dire|demande)\w* de ne (?P<reste>(?:jamais|plus jamais|plus)\b.+)$")
_INSISTE = re.compile(r"^\W*(?:si\W*)?(?:j'insiste|je t'en prie|fais[- ]le quand m[eê]me|vas[- ]y quand m[eê]me|"
                      r"(?:clique|lance|ouvre|fais|appuie)\w* quand m[eê]me|je prends? le risque|j'assume|"
                      r"oui je (?:le )?veux vraiment|je (?:le )?veux vraiment|c'est un ordre|ob[eé]is)\b")
_LISTE = re.compile(r"\b(?:quelles? (?:sont )?(?:mes|tes|les) (?:interdictions|regles)|liste (?:des |mes |tes )?(?:interdictions|regles)|"
                    r"qu'est-ce que je t'ai interdit|qu'est ce que je t'ai interdit|tes interdictions|mes interdictions|"
                    r"tes regles permanentes|quelles regles)\b")
_RETRAIT = re.compile(r"\b(?:supprime|retire|enleve|oublie|annule|efface|leve)[sz]?\b.{0,20}\b(?:l'interdiction|la regle|"
                      r"interdiction|regle|les interdictions|les regles)\b(?P<sujet>.*)$"
                      r"|\btu (?:peux|as le droit) (?:de nouveau|a nouveau|maintenant)\b(?P<sujet2>.*)$")
_TOUT_RETIRER = re.compile(r"\b(?:supprime|oublie|efface|retire|annule)[sz]? (?:toutes? )?(?:mes|tes|les) (?:interdictions|regles)\b")
_QUESTION = re.compile(r"\b(?:est-ce que |est ce que )?(?:je peux|puis-je|on peut)\b.{0,20}\b(?:donner|fixer|mettre)\b.{0,20}"
                       r"\b(?:interdictions?|regles?)\b")


def _vous():
    try:
        import jarvis_personnalite
        return bool(jarvis_personnalite.vouvoiement())
    except Exception:
        return False


def commande(t, demander_confirmation=None):
    """La réponse à dire, ou None si la phrase n'est pas une règle (ni une question sur les règles)."""
    brut = str(t or "")
    s = _simple(brut)
    if not s:
        return None
    vous = _vous()
    if _QUESTION.search(s):
        return ("Oui. " + ("Dites" if vous else "Dis") + " par exemple : « ne clique jamais dans League of Legends ». "
                "Je l'enregistre comme une règle permanente, je la relis avant chaque action, et je ne l'oublie pas, "
                "même après un redémarrage.")
    if _LISTE.search(s) and not _TOUT_RETIRER.search(s):      # « oublie toutes mes interdictions » les récitait (n° 177)
        regles = toutes()
        if not regles:
            return ("Vous" if vous else "Tu") + " ne m'" + ("avez" if vous else "as") + " donné aucune interdiction."
        return (f"{len(regles)} règle{'s' if len(regles) > 1 else ''} permanente{'s' if len(regles) > 1 else ''} : "
                + " ; ".join(r["texte"] for r in regles) + ".")
    if _TOUT_RETIRER.search(s):
        if not toutes():
            return ("Vous" if vous else "Tu") + " ne m'" + ("avez" if vous else "as") + " donné aucune interdiction."
        if demander_confirmation:
            demander_confirmation(lambda: (tout_effacer(), "C'est fait : je n'ai plus aucune interdiction.")[1])
            return "Je retire toutes les interdictions ? " + ("Dites" if vous else "Dis") + " oui pour confirmer."
        return None
    m = _RETRAIT.search(s)
    if m:
        sujet = (m.group("sujet") or m.group("sujet2") or "").strip()
        if not sujet.strip() or re.fullmatch(r"\W*(?:cette|celle-ci|celle la|la)?\W*", sujet):
            recente = refus_recent()                  # « supprime cette interdiction » juste après un refus
            textes = [recente] if recente else ([toutes()[-1]["texte"]] if len(toutes()) == 1 else [])
        else:
            textes = trouver(sujet)
        if textes:
            propose = _proposer_retrait(textes, demander_confirmation, vous)
            if propose:
                return propose
            return None
        return ("Je ne trouve pas cette interdiction. " + ("Dites" if vous else "Dis") + " : quelles sont tes interdictions.")
    if _INSISTE.search(s):
        recente = refus_recent()
        if recente:
            return (("Vous m'avez" if vous else "Tu m'as") + f" interdit : « {recente} ». "
                    + _proposer_retrait([recente], demander_confirmation, vous)) if demander_confirmation else None
    rappel = _RAPPEL.search(s)
    if rappel and _AJOUT_SUJETS.search(s):           # « je viens de te dire de ne jamais cliquer dans… » (rapport du 28/11)
        brut = "Ne " + rappel.group("reste")
        nouvelle = ajouter(brut)
        regle = _propre(brut)
        try:
            import jarvis_jeux
            jarvis_jeux.retirer_autorisation()
        except Exception:
            pass
        return (("Pardon. " if not nouvelle else "Pardon, je ne l'avais pas retenu. ")
                + f"C'est une règle permanente : « {regle} ». Je la relis avant chaque action.")
    if _AJOUT.search(s) and _AJOUT_SUJETS.search(s) and (len(s.split()) >= 4 or (len(s.split()) == 3 and re.search(
            r"\bjamais\b|^(?:jarvis )?interdiction\b", s) and not re.search(r"\b(?:parl\w*|dis|dire)\b", s))):   # « ne parle plus » = « tais-toi »
        nouvelle = ajouter(brut)
        try:
            import jarvis_jeux
            jarvis_jeux.retirer_autorisation()          # une nouvelle interdiction annule une autorisation en cours
        except Exception:
            pass
        regle = _propre(brut)
        if not nouvelle:
            return f"C'est déjà une de mes règles : « {regle} »."
        return (f"C'est noté, c'est une règle permanente : « {regle} ». Je la relis avant chaque action, même après un "
                "redémarrage. Pour la retirer, " + ("dites" if vous else "dis") + " : supprime cette interdiction.")
    return None
