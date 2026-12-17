# -*- coding: utf-8 -*-
"""JARVIS 2 - Jarvis apprend tout seul quand on reformule (nouveau module de la refonte, 02/12/2026).

Le problème : chaque utilisateur parle à sa façon ; une tournure inconnue n'est pas comprise, et il fallait ajouter
des corrections à la main dans le code, version après version.
Ici, sans IA, Jarvis apprend de ses propres échanges, sur chaque PC :
  - une phrase n'est pas comprise (elle part vers l'IA sans succès, ou personne ne peut y répondre) ;
  - juste après (moins de DELAI_S secondes), la personne reformule, et cette fois Jarvis comprend tout seul ;
  - Jarvis relie les deux : « c'est trop fort » -> « baisse le son ».
      * si la première phrase a vraiment échoué, il demande une fois : « Quand tu dis X, tu veux dire Y ? Dis oui. » ;
      * s'il voit la même paire deux fois, il l'apprend en silence.
  - la fois suivante, la phrase apprise est comprise directement ;
  - « non », « pas ça », « c'est pas ce que j'ai dit » juste après une phrase apprise : il l'oublie.
Une phrase n'est reliée qu'à une phrase ENTIÈRE (jamais un mot dans une autre phrase), et seulement si les deux se
ressemblent ou si la première a vraiment échoué : une question suivie d'une autre demande sans rapport n'est pas apprise.
« Qu'est-ce que tu as appris ? », « oublie ce que tu as appris ». Rien ne quitte le PC (apprentissage.json).
"""
import difflib
import re
import threading
import time
import unicodedata

import jarvis_donnees

# Les essais (tests\tout_verifier.py) donnent un fichier à part : avant le 04/12/2026, deux phrases d'essai y avaient été
# apprises (« la youtube sur l'apple tv »…), ce qui faisait échouer les essais suivants.
FICHIER = __import__("os").environ.get("JARVIS_APPRENTISSAGE_ESSAI") or "apprentissage.json"
DELAI_S = 40                   # la reformulation doit suivre de près
DELAI_DESAPPRENDRE_S = 25
MAX_APPRIS = 300
_verrou = threading.Lock()
_dernier = {"phrase": "", "echec": False, "local": True, "quand": 0.0}
_applique = {"phrase": "", "quand": 0.0}


class _DepuisIA:
    """with depuis_ia: ... -> les commandes exécutées viennent d'une ligne FAIRE de l'IA (pas de la personne)."""
    actif = False

    def __enter__(self):
        _DepuisIA.actif = True

    def __exit__(self, *erreur):
        _DepuisIA.actif = False


depuis_ia = _DepuisIA()

_RIEN = re.compile(r"^(?:oui|ouais|non|nan|ok|okay|d'accord|merci|annule|stop|arrete|tais toi|pardon|quoi|hein|"
                   r"jarvis|repete|redis|c'est bon|vas y)$")
_NEGATION = re.compile(r"^(?:non|nan|mais non|pas ca|non pas ca|c'est pas ca|ce n'est pas ca|c'est pas ce que j'ai dit|"
                       r"ce n'est pas ce que j'ai dit|tu as mal compris|t'as mal compris|mauvaise reponse)\b")
_ECHEC_IA = re.compile(r"\b(?:pas compris|pas bien compris|ne comprends pas|peux pas|pas possible|redis|repeter|reformule|"
                       r"je ne sais pas|pas su|n'ai pas reussi)\b")
_VIDES = {"le", "la", "les", "un", "une", "des", "du", "de", "d", "l", "et", "ou", "a", "au", "aux", "en", "dans", "sur",
          "pour", "par", "avec", "moi", "toi", "tu", "je", "il", "elle", "on", "nous", "vous", "me", "te", "se", "mon",
          "ma", "mes", "ton", "ta", "tes", "ce", "cette", "ces", "est", "c", "s", "qu", "que", "qui", "jarvis", "plus",
          "peux", "peut", "veux", "fais", "fait", "mets", "met", "stp", "plait"}


def normaliser(t):
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^a-z0-9' ]+", " ", t)
    t = re.sub(r"^(?:jarvis |s'il te plait |stp |euh |bon |alors |dis )+", "", " ".join(t.split()))
    return re.sub(r" (?:s'il te plait|stp|jarvis|merci)$", "", t).strip()


def _profil():
    """Identifiant du profil en cours (None = profil principal)."""
    try:
        import jarvis_profils
        return jarvis_profils.actif() or None
    except Exception:
        return None


class _Vue(dict):
    """Ce que le profil en cours a appris : « appris » et « candidats ». Le profil principal garde ses données à la
    racine du fichier (comme avant la 2.14, rien n'est déplacé) ; chaque autre profil a les siennes, sous « profils »."""
    brut = None
    ident = None


def _lire():
    brut = jarvis_donnees.lire_json(FICHIER, {}, signaler=False)
    if not isinstance(brut, dict):
        brut = {}
    brut.setdefault("appris", {})
    brut.setdefault("candidats", {})
    ident = _profil()
    source = brut
    if ident:
        profils = brut.get("profils")
        if not isinstance(profils, dict):
            profils = brut["profils"] = {}
        source = profils.get(ident)
        if not isinstance(source, dict):
            source = {}
        source.setdefault("appris", {})
        source.setdefault("candidats", {})
    vue = _Vue(appris=source["appris"], candidats=source["candidats"])
    vue.brut, vue.ident = brut, ident
    return vue


def _ecrire(d):
    if len(d["appris"]) > MAX_APPRIS:                       # les plus anciennes partent d'abord
        for cle in list(d["appris"])[:len(d["appris"]) - MAX_APPRIS]:
            del d["appris"][cle]
    if len(d["candidats"]) > 3 * MAX_APPRIS:
        d["candidats"] = dict(list(d["candidats"].items())[-MAX_APPRIS:])
    brut = getattr(d, "brut", None)
    if brut is None:                                        # ancien appel : le fichier entier
        jarvis_donnees.ecrire_json(FICHIER, d)
        return
    if d.ident:
        brut.setdefault("profils", {})[d.ident] = {"appris": d["appris"], "candidats": d["candidats"]}
    else:
        brut["appris"], brut["candidats"] = d["appris"], d["candidats"]
    jarvis_donnees.ecrire_json(FICHIER, brut)


def _mots(t):
    return {m for m in re.split(r"[\s']+", t) if len(m) > 2 and m not in _VIDES}


def ressemble(a, b):
    """Deux phrases qui parlent visiblement de la même chose (un mot important en commun, ou très proches)."""
    racines_a = {m[:5] for m in _mots(a)}
    if racines_a & {m[:5] for m in _mots(b)}:
        return True
    # 0,8 et pas moins : « c'est nul » et « c'est Zoé » (0,67) ne parlent pas de la même chose (vu dans un essai)
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.8


def _apprenable(a, b):
    return (a and b and a != b and not _RIEN.match(a) and not _RIEN.match(b) and 2 <= len(a.split()) <= 12
            and len(a) >= 4 and not _NEGATION.match(a))


# ---------------------------------------------------------------- utilisé par les commandes

def reecrire(textes):
    """Si la phrase a été apprise, la phrase comprise passe en premier (les retranscriptions d'origine restent après)."""
    if not textes:
        return textes
    n = normaliser(next((x for x in textes if x), ""))
    with _verrou:
        voulu = _lire()["appris"].get(n)
    if not voulu:
        return textes
    _applique.update(phrase=n, quand=time.time(), profil=_profil())
    print(f"(Appris : « {n} » -> « {voulu} »)")
    return [voulu] + [x for x in textes if x]


_INCOMPRIS = re.compile(r"\b(?:besoin de claude|pas compris|pas bien compris|pas entendu la fin|tu voulais dire|vous vouliez dire|"
                        r"que veux tu que je fasse|que voulez vous que je fasse|je ne sais pas encore|je ne comprends pas)\b")


_PROPOSITION = re.compile(r"(?:tu voulais|vous vouliez) dire\s*:?\s*[«\"]\s*(.+?)\s*[»\"]", re.I)
_OUI = re.compile(r"^(?:oui|ouais|ok|okay|d'accord|vas y|c'est ca|exactement|oui c'est ca)$")


def noter(textes, reponse, demander_confirmation=None, confirmation_en_attente=False):
    """Après chaque demande, avec la réponse de Jarvis (None : il n'a pas su, la demande part vers l'IA).
    Renvoie une phrase à ajouter à la réponse (la question « tu voulais dire… ? ») ou ''."""
    n = normaliser(next((x for x in textes if x), ""))
    maintenant = time.time()
    suite = ""
    profil = _profil()
    if _dernier.get("profil", profil) != profil:        # 2.14 : le profil a changé : rien de la phrase d'avant n'est relié à celle-ci
        _dernier.update(phrase="", echec=False, echec_local=False, local=True, quand=0.0, propose="")
    if _applique.get("profil", profil) != profil:
        _applique.update(phrase="", quand=0.0)
    incompris = bool(reponse) and bool(_INCOMPRIS.search(normaliser(reponse)))
    comprise = bool(reponse) and not incompris
    # « non, pas ça » juste après une phrase apprise : on l'oublie
    if _applique["phrase"] and maintenant - _applique["quand"] < DELAI_DESAPPRENDRE_S and _NEGATION.match(n):
        if oublier_phrase(_applique["phrase"]):
            suite = f" Et je ne confondrai plus « {_applique['phrase']} »."
        _applique.update(phrase="", quand=0.0)
    precedent = dict(_dernier)
    propose = _PROPOSITION.search(str(reponse or ""))
    # échec franc : Jarvis a dit qu'il ne comprenait pas ; une demande partie vers l'IA ne l'est que si l'IA échoue aussi
    _dernier.update(profil=profil, phrase=n, echec=incompris, echec_local=incompris, local=comprise, quand=maintenant,
                    propose=normaliser(propose.group(1)) if propose else "")
    a = precedent["phrase"]
    if (precedent.get("propose") and comprise and _OUI.match(n) and maintenant - precedent["quand"] <= DELAI_S
            and _apprenable(a, precedent["propose"])):
        # « Tu voulais dire : « X » ? » -> « oui » : la personne a confirmé elle-même ; compté sans nouvelle question
        n = precedent["propose"]
    elif not comprise or not a or maintenant - precedent["quand"] > DELAI_S or precedent["local"]:
        return suite
    elif not _apprenable(a, n) or not (depuis_ia.actif or precedent["echec"] or ressemble(a, n)):
        return suite
    confirme = n == precedent.get("propose")
    with _verrou:
        d = _lire()
        if a in d["appris"]:
            return ""
        vus = d["candidats"].setdefault(a, {})
        vus[n] = vus.get(n, 0) + 1
        if vus[n] >= 2:                                  # deux fois la même reformulation : appris en silence
            d["appris"][a] = n
            d["candidats"].pop(a, None)
            print(f"(Appris tout seul : « {a} » -> « {n} »)")
        elif confirme:
            print(f"(« {a} » -> « {n} » confirmé : une fois de plus et Jarvis le comprendra seul.)")
        elif depuis_ia.actif:                            # l'IA a traduit la phrase en commande : compté, sans question
            print(f"(L'IA a traduit « {a} » en « {n} » : une fois de plus et Jarvis le comprendra seul.)")
        elif (precedent["echec"] and (precedent.get("echec_local") or ressemble(a, n))
              and demander_confirmation and not confirmation_en_attente):
            # une seule question, et seulement si c'est clairement une reformulation (sinon : compté en silence)
            demander_confirmation(lambda a=a, n=n: retenir(a, n))
            suite = f" Au fait, quand tu dis « {a} », tu veux dire « {n} » ? Dis oui pour que je le retienne."
        _ecrire(d)
    return suite


def noter_reponse_ia(reponse):
    """L'IA a répondu à la dernière demande : si elle n'a pas su (« je n'ai pas compris »...), c'est un vrai échec."""
    if _ECHEC_IA.search(normaliser(reponse)):
        _dernier["echec"] = True


def retenir(a, b):
    a, b = normaliser(a), normaliser(b)
    if not _apprenable(a, b):
        return "Je préfère ne pas retenir cette phrase-là."
    with _verrou:
        d = _lire()
        d["appris"][a] = b
        d["candidats"].pop(a, None)
        _ecrire(d)
    return f"C'est retenu : quand tu dis « {a} », je comprendrai « {b} »."


def oublier_phrase(a):
    with _verrou:
        d = _lire()
        if d["appris"].pop(normaliser(a), None) is not None:
            _ecrire(d)
            print(f"(Oublié : « {a} »)")
            return True
    return False


def appris():
    return dict(_lire()["appris"])


_LISTE = re.compile(r"\b(?:qu'est ce que|qu est ce que|quelles? phrases?|quoi) (?:tu as|t'as|as tu) appris\b|"
                    r"\b(?:phrases|tournures) (?:que tu as )?apprises?\b")
_TOUT_OUBLIER = re.compile(r"\b(?:oublie|efface|supprime)\w* (?:tout )?ce que tu as appris\b|"
                           r"\b(?:oublie|efface)\w* (?:toutes )?(?:tes|les) phrases apprises\b")


def commande(t, demander_confirmation=None):
    """« Qu'est-ce que tu as appris ? », « oublie ce que tu as appris »."""
    n = normaliser(t)
    if _TOUT_OUBLIER.search(n):
        if not appris():
            return "Je n'ai rien appris tout seul pour l'instant."

        def faire():
            with _verrou:
                d = _lire()
                d["appris"], d["candidats"] = {}, {}
                _ecrire(d)
            return "C'est fait, j'ai oublié toutes les phrases apprises."
        if demander_confirmation:
            demander_confirmation(faire)
            return "J'oublie toutes les phrases que j'ai apprises toute seule ? Dis oui pour confirmer."
        return faire()
    if _LISTE.search(n):
        liste = list(appris().items())
        if not liste:
            return "Je n'ai rien appris tout seul pour l'instant. Quand tu reformules une phrase que je n'ai pas comprise, je retiens le lien."
        exemples = " ; ".join(f"« {a} » veut dire « {b} »" for a, b in liste[-4:])
        return f"J'ai appris {len(liste)} phrase{'s' if len(liste) > 1 else ''}. Les dernières : {exemples}."
    return None
