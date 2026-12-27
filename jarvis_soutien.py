# -*- coding: utf-8 -*-
"""
JARVIS 2.14 - Soutien financier volontaire (16/12/2026, validé par TonyNio).

Jarvis est gratuit et le restera : aucun objectif, aucun compteur, aucun plafond, aucun abonnement, aucune fonction
réservée aux donateurs, aucune publicité envahissante.

  - LIEN_SOUTIEN : LA seule adresse du soutien (https, officielle). Rien n'est chargé depuis PayPal au démarrage :
    aucun appel réseau tant que la personne ne choisit pas elle-même d'ouvrir PayPal (bouton de la page).
  - La page « Soutenir Jarvis » des Réglages est dans jarvis_soutien_ui.py (chargée seulement à l'ouverture de
    l'onglet, avec son QR code fait sur le PC).
  - Le bandeau au-dessus du réacteur (jarvis_affichage) : 1 passage de la chaîne YouTube sur 5 présente le soutien.
  - La voix : réponses aux questions sur le créateur ou la gratuité, avec AU PLUS une proposition spontanée par profil
    adulte (jamais répétée, jamais après un refus, jamais pour un enfant) ; demandes directes ; refus ponctuel ou
    permanent (« ne me parle plus des dons » coupe les suggestions, réactivables dans les Réglages).

Sécurité : aucune donnée bancaire, aucun identifiant PayPal, aucune clé d'API, aucun montant ni nom de donateur n'est
demandé ou gardé ; aucun paiement par la voix ; une question n'est jamais une autorisation de paiement ; Jarvis ne dit
jamais qu'un don a été fait (il ne peut pas le savoir). Seuls sont gardés : le réglage des suggestions (preferences.json)
et, par profil, le fait qu'une proposition a été faite ou refusée (profils.json).
"""
import random
import re
import sys
import threading
import time

import jarvis_config

LIEN_SOUTIEN = "https://paypal.me/TonyNio82"
PAGE = "Soutenir Jarvis"                    # le nom de l'onglet des Réglages

# Les phrases du bandeau (une, tirée au sort, à chaque passage du soutien)
PHRASES_BANDEAU = ("Jarvis est gratuit et le restera. Votre soutien l'aide à évoluer plus vite.",
                   "Vous aimez Jarvis ? Soutenez son développement.",
                   "Même un euro peut contribuer à l'avenir de Jarvis.",
                   "Ensemble, faisons évoluer Jarvis encore plus loin.",
                   "Aidez TonyNio à rendre Jarvis toujours plus performant.",
                   "Votre soutien permet de concrétiser de nouvelles idées.",
                   "Participez à l'aventure Jarvis en faisant un don.",
                   "Grâce à votre soutien, Jarvis peut devenir encore plus ambitieux.")
# Version courte, quand la place manque (jamais de texte coupé)
PHRASES_COURTES = {PHRASES_BANDEAU[0]: "Jarvis est gratuit. Votre soutien l'aide à grandir.",
                   PHRASES_BANDEAU[7]: "Votre soutien rend Jarvis plus ambitieux."}
LIBELLE_PASTILLE = "Soutenir Jarvis"

_verrou = threading.Lock()


# ---------------------------------------------------------------- réglage et état
# Le réglage des suggestions est un réglage ordinaire (preferences.json, clé « soutien_suggestions », jarvis_reglages_ui) ;
# l'état de chaque profil (proposition faite, refus) est rangé avec ses autres réglages (profils.json, clé « soutien »).
SUGGESTIONS = True               # appliqué par jarvis_reglages_ui au démarrage


def suggestions_actives():
    """Les suggestions de soutien (bandeau et voix) : actives par défaut, coupables dans les Réglages ou à la voix."""
    return bool(SUGGESTIONS)


def regler_suggestions(actif):
    """Enregistré comme les autres réglages (la voix peut l'annuler : « annule ta dernière action »)."""
    global SUGGESTIONS
    try:
        import jarvis_reglages_ui
        jarvis_reglages_ui.regler("soutien_suggestions", bool(actif), annulable=True)
    except Exception as erreur:
        print("Soutien (réglage) :", erreur)
    SUGGESTIONS = bool(actif)
    _memo.clear()
    return True


class ProfilInconnu(Exception):
    """La détection du profil a échoué : par prudence, aucune suggestion (et la page des dons reste fermée)."""


def _profil():
    """L'identifiant du profil en cours (None = profil principal). ProfilInconnu si la détection échoue."""
    try:
        import jarvis_profils
        return jarvis_profils.actif()
    except Exception as erreur:
        raise ProfilInconnu(str(erreur))


def _enfant_ou_inconnu():
    """True : enfant (profil ou mode enfant) ; False : adulte ; None : on ne sait pas (détection en échec)."""
    try:
        _profil()
        import jarvis_famille
        if jarvis_famille.enfant_actif():
            return True
    except Exception:
        return None
    try:
        import jarvis_enfant
    except ImportError:
        return False
    try:
        return bool(jarvis_enfant.actif())
    except Exception:
        return None


def enfant():
    """Un enfant, OU un profil qu'on n'a pas pu reconnaître (prudence) : jamais de sollicitation, jamais de page de dons
    ouverte par la voix ou par la pastille, jamais PayPal."""
    return _enfant_ou_inconnu() is not False


def _etat_profil():
    """L'état du profil en cours ; si on ne peut pas le lire, on fait comme si la proposition avait déjà été faite."""
    try:
        _profil()
        import jarvis_famille
        e = jarvis_famille._reglage("soutien")
        return e if isinstance(e, dict) else {}
    except Exception:
        return {"propose": 1, "illisible": True}


def _noter_profil(**valeurs):
    with _verrou:
        e = _etat_profil()
        if e.get("illisible"):
            return
        e.update(valeurs)
        try:
            import jarvis_famille
            jarvis_famille._regler(_profil(), soutien=e)
        except Exception as erreur:
            print("Soutien (profil) :", erreur)


def proposition_possible():
    """Une proposition SPONTANÉE est-elle permise ? Adulte reconnu, suggestions actives, jamais faite à ce profil."""
    if enfant() or not suggestions_actives():
        return False
    e = _etat_profil()
    return not e.get("propose") and not e.get("refus")


# ---------------------------------------------------------------- bandeau au-dessus du réacteur
_memo = {}


def bandeau_autorise():
    """Le message de soutien peut-il remplacer la chaîne YouTube ? Relu au plus toutes les 5 s (rien au repos), et tout
    de suite si le profil a changé ou si les suggestions viennent d'être coupées."""
    maintenant = time.time()
    try:
        ident = _profil()
    except ProfilInconnu:
        _memo.pop("bandeau", None)
        return False
    m = _memo.get("bandeau")
    if m is None or maintenant - m[0] > 5 or m[1] != ident or m[2] != suggestions_actives():
        try:
            m = (maintenant, ident, suggestions_actives(), suggestions_actives() and not enfant())
        except Exception:
            m = (maintenant, ident, suggestions_actives(), False)
        _memo["bandeau"] = m
    return m[3]


def profil_change(ident=None):
    """Appelé à chaque changement de profil (jarvis_famille.profil_change) : le bandeau est revu tout de suite, et une
    proposition de soutien en attente est annulée (le « oui » d'un autre ne vaut pas)."""
    _memo.clear()
    cm = sys.modules.get("jarvis_commandes")
    if cm is not None and proposition_en_attente(getattr(cm, "_attente", None)):
        try:
            cm._annuler_confirmation()
        except Exception as erreur:
            print("Soutien (changement de profil) :", erreur)


def phrase_bandeau(numero):
    """La phrase de soutien du passage « numero » (toujours la même pendant un passage)."""
    return PHRASES_BANDEAU[random.Random(numero * 7 + 3).randrange(len(PHRASES_BANDEAU))]


# ---------------------------------------------------------------- ouvrir la page (jamais PayPal directement)
def _ouvrir_reglages():
    import jarvis_reglages_ui
    jarvis_reglages_ui._fenetre["page"] = PAGE
    jarvis_reglages_ui.ouvrir()


ouvrir_reglages = _ouvrir_reglages          # (les essais le remplacent : aucune fenêtre ouverte pendant les essais)


def ouvrir_page():
    """Ouvre l'onglet « Soutenir Jarvis » des Réglages (et rien d'autre : PayPal ne s'ouvre que d'un clic là-bas).
    Jamais pour un enfant (ni si le profil n'a pas pu être reconnu).
    2.16 (sujet 2) : renvoie True seulement quand la rubrique est VRAIMENT affichée, False si la fenêtre a échoué,
    None si elle n'est pas encore là au bout du délai (PC lent). Avant, True était renvoyé avant la construction de la
    fenêtre : Jarvis annonçait l'ouverture même quand elle échouait ensuite."""
    if enfant():
        return False
    try:
        depuis = time.time()
        ouvrir_reglages()
        if ouvrir_reglages is not _ouvrir_reglages:       # (essais : aucune vraie fenêtre, la fausse a « réussi »)
            return True
        import jarvis_reglages_ui
        return jarvis_reglages_ui.attendre_page(PAGE, depuis)
    except Exception as erreur:
        print("Soutien (ouverture de la page) :", erreur)
        return False


def _annonce(ouverte, tu, vous):
    """La phrase d'ouverture seulement si la page est vraiment affichée ; sinon une réponse honnête et utile."""
    if ouverte is True:
        return _dire(tu, vous)
    if ouverte is None:
        return _dire("La page « Soutenir Jarvis » est en train de s'ouvrir, elle met un peu de temps.",
                     "La page « Soutenir Jarvis » est en train de s'ouvrir, elle met un peu de temps.")
    return _dire("Je n'ai pas réussi à ouvrir la page « Soutenir Jarvis ». Tu peux l'ouvrir toi-même : dis « ouvre les "
                 "réglages », puis choisis « Soutenir Jarvis » dans la rubrique Aide.",
                 "Je n'ai pas réussi à ouvrir la page « Soutenir Jarvis ». Vous pouvez l'ouvrir vous-même : dites « ouvre "
                 "les réglages », puis choisissez « Soutenir Jarvis » dans la rubrique Aide.")


def ouvrir_paypal():
    """Le bouton « Faire un don avec PayPal » : le navigateur par défaut, sur LE lien officiel. Seul appel réseau.
    Refusé pour un enfant (ou un profil non reconnu) : rien n'est ouvert."""
    if enfant():
        return False
    import webbrowser
    assert LIEN_SOUTIEN.startswith("https://paypal.me/")
    return webbrowser.open(LIEN_SOUTIEN)


# ---------------------------------------------------------------- la voix
class _Paresseux:
    """Une expression régulière compilée seulement à la première phrase (rien au démarrage de Jarvis)."""
    def __init__(self, motif, options=0):
        self.motif, self.options, self._re = motif, options, None

    def __getattr__(self, nom):
        if self._re is None:
            self._re = re.compile(self.motif, self.options)
        return getattr(self._re, nom)


_DOMAINE = r"(?:dons?|donations?|soutien|soutenir|paypal|contribu\w*)"
# Refus PERMANENT : plus aucune suggestion (bandeau et voix), réactivables dans les Réglages
_PERMANENT = _Paresseux(
    r"\b(?:arr[eê]te|arr[eê]tez|cesse|cessez|stop)\b.{0,30}\b(?:propos\w*|parler|demander|sugg[ée]r\w*|"
    r"sollicit\w*|embêter|ennuyer)\b.{0,35}\b" + _DOMAINE + r"\b"
    r"|\bne (?:me |nous )?(?:parle|parlez|propose|proposez|demande|demandez|sugg[eè]re|sugg[ée]rez|sollicite)s? plus\b"
    r".{0,35}\b" + _DOMAINE + r"\b"
    r"|\bplus jamais\b.{0,30}\b" + _DOMAINE + r"\b"
    r"|\b(?:d[ée]sactive|d[ée]sactivez|coupe|coupez|enl[eè]ve|enlevez|retire|retirez|supprime|supprimez|cache|cachez)"
    r"\b.{0,20}\b(?:suggestions?|messages?|propositions?) (?:de |du |des )?(?:soutien|dons?)\b")
_REACTIVER = _Paresseux(r"\b(?:r[ée]active|r[ée]activez|remets|remettez|rallume|rallumez|active|activez)\b.{0,20}"
                        r"\b(?:suggestions?|messages?|propositions?) (?:de |du |des )?(?:soutien|dons?)\b")
# Refus PONCTUEL : rien n'est ouvert, rien n'est redemandé (le réglage ne change pas)
_PONCTUEL = _Paresseux(
    r"\b(?:je |j')?(?:ne |n')?(?:veux|voudrais|souhaite|compte|vais|peux)\b.{0,8}\bpas\b.{0,30}"
    r"\b(?:dons?|donations?|soutien(?: financier)?|soutenir (?:jarvis|tonynio|le projet|ce projet|ton cr[ée]ateur|"
    r"financi[eè]rement)|contribuer financi[eè]rement)\b"
    r"|\b(?:ne |n')(?:m'|me |nous )?(?:ouvre|ouvrez|lance|lancez|affiche|affichez|montre|montrez)\b.{0,6}\bpas\b.{0,25}"
    r"\b(?:paypal|(?:la )?page (?:de |du )?soutien|soutenir jarvis|dons?)\b"
    r"|\bpas de dons?\b|\bsans (?:faire de )?dons?\b")
_REFUS_REPONSE = _Paresseux(
    r"^\W*(?:jarvis\W+)?(?:non|nan|nope|non merci|merci non|pas maintenant|pas tout de suite|plus tard|une autre fois|"
    r"pas aujourd'hui|laisse|laisse tomber|laissez|c'est bon|ça ira|ca ira|non ça ira|sans façon|surtout pas|"
    r"je (?:ne )?veux pas|je (?:ne )?préfère pas|je n'ai pas (?:les moyens|d'argent)|pas pour l'instant|"
    r"pas question|jamais|finalement non|non plus tard)\b")
# Demandes DIRECTES (toujours possibles pour un adulte, même suggestions coupées)
_DIRECT = _Paresseux(
    r"\b(?:je (?:voudrais|veux|souhaite|souhaiterais|aimerais|vais|compte|pense)|j'aimerais|j'ai envie de|"
    r"puis-je|est-ce que je peux|est-ce qu'on peut|comment (?:je peux|puis-je|faire pour|on peut|peut-on|pourrais-je|"
    r"je pourrais))\b.{0,20}\b(?:faire (?:un |une )?(?:don|donation|petit don)|soutenir financi[eè]rement|"
    r"contribuer financi[eè]rement|participer financi[eè]rement|aider financi[eè]rement|donner (?:quelque chose|un peu|de l'argent))"
    r"|\b(?:ouvre|ouvrez|affiche|affichez|montre|montrez)(?:[- ]moi)?\b.{0,12}\b(?:la |ta |votre )?page (?:de |du |pour le )?"
    r"(?:soutien|dons?)\b"
    r"|\b(?:ouvre|ouvrez|affiche|affichez|montre|montrez)(?:[- ]moi)?\b.{0,12}\bsoutenir jarvis\b"
    r"|\bcomment (?:vous|te|le|l'|t'|les|jarvis) (?:soutenir|aider) financi[eè]rement\b"
    r"|\b(?:soutenir|aider|contribuer|participer) financi[eè]rement (?:à |a )?(?:jarvis|tonynio|le projet|ce projet|"
    r"ton cr[ée]ateur)\b"
    r"|\b(?:faire|fais|ferai|ferais) (?:un |une )?(?:don|donation)\b.{0,25}\b(?:jarvis|tonynio|toi|ton cr[ée]ateur|"
    r"au cr[ée]ateur|ce projet|au projet)\b"
    r"|\bo[uù] (?:est|se trouve) la page (?:de |du )?(?:soutien|dons?)\b"
    r"|^\W*(?:jarvis\W+)?(?:(?:dis|dites)[- ]moi\W+|je (?:veux|voudrais|souhaite)\W+)?(?:soutenir|soutiens|soutenez)\W+"
    r"(?:jarvis|le projet|ce projet)\W*$"
    # 2.16 (sujet 3) : formulations réelles mal comprises (« comment on fait pour faire un don ? », « est-ce qu'on peut
    # faire des dons pour Jarvis ? », « ouvre la page pour les dons », « comment soutenir Jarvis financièrement ? »)
    r"|\b(?:comment|est-ce qu'on peut|est-ce que (?:je|on|l'on|nous) (?:peux|peut|pouvons)|peut-on|on peut|puis-je|"
    r"je peux|pourrais-je|je pourrais|je (?:voudrais|veux|souhaite|souhaiterais|aimerais)|j'aimerais)\b.{0,30}"
    r"\b(?:faire|fait|fais) (?:un |une |des |le |mon |notre )?(?:petit )?(?:dons?|donations?)\b"
    r"(?!\s+(?:de|d'|du|des)\s*(?:sang|organes?|plasma|moelle|cheveux|v[eê]tements|jouets|nourriture|soi)\b)"
    r"|\bdonner (?:de l'argent|quelque chose|un peu)\b.{0,15}\b(?:jarvis|tonynio|toi|vous|ton cr[ée]ateur|projet)\b"
    r"|\b(?:ouvre|ouvrez|affiche|affichez|montre|montrez)(?:[- ]moi)?\b.{0,12}\b(?:la |ta |votre )?page "
    r"(?:de |du |des |pour (?:le |les )?)(?:soutien|dons?)\b"
    r"|\bo[uù] (?:est|se trouve) la page (?:des |pour (?:le |les )?)(?:soutien|dons?)\b"
    r"|\b(?:soutenir|aider|encourager) (?:jarvis|tonynio|le projet|ce projet|ton cr[ée]ateur) financi[eè]rement\b")
# 2.16 : « faire un don » mal retranscrit (« faire un dom », « faire un dent ») ; seulement dans cette tournure exacte,
# jamais « des dents » (un bébé qui fait ses dents), « dentiste » ni les DOM-TOM
_TRANSCRIPTION = _Paresseux(r"\b(faire|fais|fait|faites|ferai\w*) (un|une) (?:dom|dent)\b")
_TRANSCRIPTION_PAGE = _Paresseux(r"\bpage (des|de|du|pour les) (?:doms|dents)\b")
# 2.16 : une QUESTION (« comment on fait pour faire un don ? ») n'est pas une demande de paiement
_QUESTION = _Paresseux(r"^\W*(?:jarvis\W+)?(?:comment|est-ce|peut-on|on peut|puis-je|je peux|o[uù]|pourrais-je)\b")
# Un don ailleurs (« faire un don au Téléthon ») : ce n'est pas pour Jarvis
_AUTRE_CAUSE = _Paresseux(r"\b(?:dons?|donation|donner|donne|donnez|verse|versez|envoie|envoyez|euros?|€)\b.{0,20}"
                          r"\b(?:à|a|au|aux|pour)\b(?!.{0,5}\b(?:jarvis|tonynio|"
                          r"toi|ton|ta|vous|votre|le cr[ée]ateur|ce projet|projet|lui|le soutien|soutien|paypal|"
                          r"faire un don|le don)\b)")
# Une demande de PAIEMENT par la voix : jamais faite (on ouvre seulement la page, la personne décide elle-même)
_PAIEMENT = _Paresseux(
    r"\b(?:fais|fait|faites|envoie|envoyez|verse|versez|paye|payez|paie|donne|donnez|transf[eè]re|vire|virez)\b"
    r".{0,15}\b(?:un don|une donation|\d+\s*(?:€|euros?|centimes?)|de l'argent)\b")
_CONTEXTE_PAIEMENT = _Paresseux(r"\b(?:jarvis|tonynio|cr[ée]ateur|paypal|soutien)\b")   # (pas « don » : « un don de sang »)
# Questions qui appellent la réponse d'abord, puis (rarement) une proposition douce
_CREATEUR = _Paresseux(r"^\W*(?:jarvis\W+)?(?:qui t'a (?:créé|cree|crée|fait|programmé|inventé|développé)|qui est ton "
                       r"créateur|qui est ton papa|qui t'a construit|qui est ton développeur|qui t'a conçu)\W*\??$")
_GRATUIT = _Paresseux(
    r"\bpourquoi\b.{0,25}\b(?:tu es|es-tu|t'es|tu restes|jarvis est|jarvis est-il|tu serais|tu n'es pas payant)\b.{0,15}"
    r"\b(?:gratuit|pas payant)\b"
    r"|\b(?:es-tu|tu es|t'es|est-ce que tu es|est-ce que jarvis est|jarvis est-il|jarvis est|tu restes|tu resteras)\b"
    r".{0,10}\b(?:gratuit|payant)\b"
    r"|\bcombien tu co[uû]tes\b|\bcombien co[uû]tes[- ]tu\b|\bcombien co[uû]te jarvis\b|\bjarvis co[uû]te combien\b|"
    r"\btu co[uû]tes combien\b"
    r"|\b(?:faut-il|dois-je|est-ce que je dois|il faut|on doit) (?:te payer|payer (?:pour )?(?:jarvis|toi|t'utiliser))\b")
_FINANCE = _Paresseux(r"\bcomment (?:es-tu|tu es|jarvis est|est) financ|\bqui te financ\w*\b|\bcomment (?:vit|gagne "
                      r"sa vie) (?:ton cr[ée]ateur|tonynio)\b|\bde quoi vit (?:ton cr[ée]ateur|tonynio)\b")
_AIDER = _Paresseux(r"\bcomment\b.{0,25}\b(?:aider|soutenir|remercier|encourager)\b.{0,20}\b(?:ton cr[ée]ateur|tonynio|"
                    r"jarvis|le projet jarvis|ton auteur|ton d[ée]veloppeur)\b"
                    r"|\bcomment (?:je peux|puis-je|on peut|peut-on|pourrais-je|je pourrais) t'aider\b(?! à)")


def _vous():
    try:
        import jarvis_personnalite
        return bool(jarvis_personnalite.vouvoiement())
    except Exception:
        return False


def _dire(tu, vous):
    return vous if _vous() else tu


def _propre(t):
    t = (t or "").lower().replace("’", "'").replace("œ", "oe")
    return re.sub(r"\s+", " ", t).strip()


class _Proposition:
    """L'action d'un « oui » à la proposition : ouvrir l'onglet des Réglages, rien d'autre. Au moment du « oui », tout
    est revérifié : le même profil, un adulte reconnu, et les suggestions toujours actives."""
    soutien = True

    def __init__(self):
        try:
            self.profil = _profil()
        except ProfilInconnu:
            self.profil = ProfilInconnu

    def __call__(self):
        try:
            meme = _profil() == self.profil
        except ProfilInconnu:
            meme = False
        if not meme or enfant() or not suggestions_actives():
            return "D'accord, je n'ouvre rien."
        return _annonce(ouvrir_page(), "Je t'ouvre la page « Soutenir Jarvis ». Merci de penser à TonyNio !",
                        "Je vous ouvre la page « Soutenir Jarvis ». Merci de penser à TonyNio !")


def _proposer(demander_confirmation):
    """Une proposition douce, une seule fois pour ce profil ; le « oui » passe par la confirmation habituelle (20 s,
    annulée si on change de sujet)."""
    _noter_profil(propose=int(time.time()))
    demander_confirmation(_Proposition())
    return _dire(random.choice((
        " Si tu le souhaites, tu peux soutenir son travail : veux-tu que je t'ouvre la page « Soutenir Jarvis » ?",
        " Si le cœur t'en dit, tu peux aussi l'encourager : veux-tu voir la page « Soutenir Jarvis » ?")),
        random.choice((
            " Si vous le souhaitez, vous pouvez soutenir son travail : voulez-vous que je vous ouvre la page « Soutenir Jarvis » ?",
            " Si le cœur vous en dit, vous pouvez aussi l'encourager : voulez-vous voir la page « Soutenir Jarvis » ?")))


def proposition_en_attente(attente):
    """« attente » : la confirmation en cours de jarvis_commandes ((action, limite) ou None)."""
    return bool(attente) and getattr(attente[0], "soutien", False) and time.time() < attente[1]


def _desactiver():
    regler_suggestions(False)
    return _dire("D'accord, je ne te proposerai plus de soutenir Jarvis. Tu pourras réactiver ces suggestions dans les "
                 "Réglages, page « Soutenir Jarvis ».",
                 "D'accord, je ne vous proposerai plus de soutenir Jarvis. Vous pourrez réactiver ces suggestions dans "
                 "les Réglages, page « Soutenir Jarvis ».")


def commande(texte, demander_confirmation, attente=None, annuler=None):
    """Ce que la voix demande au sujet du soutien. Renvoie la réponse, ou None si la phrase n'en parle pas.
    attente : la confirmation en cours ; annuler : fonction qui l'annule."""
    t = _propre(texte)
    if not t:
        return None
    t = _TRANSCRIPTION.sub(r"\1 \2 don", t)
    t = _TRANSCRIPTION_PAGE.sub(r"page \1 dons", t)
    en_attente = proposition_en_attente(attente)
    petit = enfant()
    # 1. Refus permanent : il coupe les suggestions (jamais depuis un profil enfant : le réglage est celui du foyer)
    if _PERMANENT.search(t):
        if en_attente and annuler:
            annuler()
        if petit:
            return "D'accord."
        _noter_profil(refus="permanent")
        return _desactiver()
    if _REACTIVER.search(t) and not petit:
        regler_suggestions(True)
        return _dire("C'est fait : les suggestions de soutien sont réactivées.",
                     "C'est fait : les suggestions de soutien sont réactivées.")
    # 2. Refus ponctuel (réponse à la proposition, ou négation) : rien n'est ouvert, rien n'est redemandé
    if (en_attente and _REFUS_REPONSE.match(t)) or _PONCTUEL.search(t):
        if en_attente and annuler:
            annuler()
        if not petit:
            _noter_profil(refus="ponctuel")
        return _dire("D'accord, pas de souci : je n'ouvre rien.", "D'accord, aucun souci : je n'ouvre rien.")
    if en_attente:
        return None              # « oui » : la confirmation habituelle ouvre la page ; autre chose : changement de sujet
    # 3. Une demande de paiement : jamais par la voix
    if _PAIEMENT.search(t) and _CONTEXTE_PAIEMENT.search(t) and not _AUTRE_CAUSE.search(t) and not _QUESTION.search(t):
        if petit:
            return "Je ne fais jamais de paiement. Pour un don, il faut demander à un adulte."
        ouverte = ouvrir_page()
        avant = _dire("Je ne fais jamais de paiement à ta place : un don se fait uniquement par toi, sur PayPal, du "
                      "montant que tu choisis. ",
                      "Je ne fais jamais de paiement à votre place : un don se fait uniquement par vous, sur PayPal, du "
                      "montant que vous choisissez. ")
        return avant + _annonce(ouverte, "Je t'ouvre la page qui présente les différentes possibilités de contribution.",
                                "Je vous ouvre la page qui présente les différentes possibilités de contribution.")
    # 4. Demande directe
    if _DIRECT.search(t) and not _AUTRE_CAUSE.search(t):
        if petit:
            return "C'est gentil ! Pour ça, il faut demander à un adulte."
        return _annonce(ouvrir_page(),
                        "Merci pour ton soutien. Je t'ouvre la page qui présente les différentes possibilités de contribution.",
                        "Merci pour votre soutien. Je vous ouvre la page qui présente les différentes possibilités de "
                        "contribution.")
    # 5. Questions sur le créateur, la gratuité, le financement, comment aider : la réponse d'abord
    if _AIDER.search(t):
        reponse = _dire("Tu peux parler de Jarvis autour de toi, et signaler un problème ou proposer une idée depuis les "
                        "Réglages, rubrique Aide.",
                        "Vous pouvez parler de Jarvis autour de vous, et signaler un problème ou proposer une idée depuis "
                        "les Réglages, rubrique Aide.")
        if petit:
            return reponse
        if proposition_possible():
            return reponse + _proposer(demander_confirmation)
        return reponse + _dire(" La page « Soutenir Jarvis » des Réglages présente aussi la possibilité de faire un don.",
                               " La page « Soutenir Jarvis » des Réglages présente aussi la possibilité de faire un don.")
    if _GRATUIT.search(t) or _FINANCE.search(t):
        reponse = "Je suis gratuit, et je le resterai : TonyNio veut rendre l'intelligence artificielle accessible à tous."
        if _FINANCE.search(t):
            reponse += " Son développement est soutenu par les dons volontaires de ceux qui le souhaitent, sans aucune obligation."
        if proposition_possible():
            return reponse + _proposer(demander_confirmation)
        return reponse
    if _CREATEUR.search(t) and proposition_possible():
        return "J'ai été créé par TonyNio." + _proposer(demander_confirmation)
    return None                  # (la question sur le créateur garde sinon sa réponse habituelle)
