# -*- coding: utf-8 -*-
"""2.20 : branchement des réglages du PC à la voix (module jarvis_reglages_pc, écrit par Codex, relu par Claude).

Appelé en DERNIER recours par jarvis_commandes, après toutes les commandes déjà connues : une phrase que Jarvis
comprenait avant la 2.20 garde exactement sa réponse d'avant. Ici :
- une question ou une demande d'explication (« comment supprimer un fichier ? », « quel est le meilleur antivirus ? »)
  n'est pas un ordre : elle n'est ni exécutée ni refusée, elle part vers l'assistant comme avant ;
- un réglage courant est fait tout de suite ; un réglage sensible est refusé, ou fait après un « oui » ;
- le « oui » ne vaut que pour la demande exacte et pour le profil qui l'a faite (adulte, jamais enfant ni invité).
"""
import re

_QUESTION = re.compile(r"^\W*(?:jarvis\W+)?(?:dis[- ]moi\s+)?(?:comment|pourquoi|c'est quoi|c est quoi|qu'est[- ]ce qu|qu est ce qu|"
                       r"quel(?:le)?s?\s|explique|raconte|parle[- ]moi|à quoi sert|a quoi sert|que veut dire|ça veut dire|"
                       r"est[- ]ce que (?:je|c'est|c est|on|ça|ca|l'on)\b|peux[- ]tu m'expliquer|tu peux m'expliquer|"
                       r"conseille|quelle est la différence|c'est dangereux|faut[- ]il)", re.I)


def profil():
    """« enfant », « invite » ou « adulte », d'après le profil actif en ce moment."""
    try:
        import jarvis_enfant
        if jarvis_enfant.actif():
            return "enfant"
    except Exception:
        return "enfant"                        # dans le doute, le profil le plus protégé
    try:
        import jarvis_extras
        if jarvis_extras.invite():
            return "invite"
    except Exception:
        return "invite"
    return "adulte"


def _voix():
    """La voix reconnue en ce moment (ou None) : le « oui » d'une page sensible ne vaut que pour la même personne."""
    try:
        import sys
        return getattr(sys.modules.get("jarvis_locuteur"), "dernier_identifie", None)
    except Exception:
        return None


def _limite_connue(brut):
    """Vrai si Jarvis avait déjà, avant la 2.20, un refus franc pour cette phrase (formater, réinitialiser…)."""
    try:
        import sys
        import jarvis_limites
        commandes = sys.modules.get("jarvis_commandes")
        propre = commandes._propre(brut) if commandes else brut.lower()
        return bool(jarvis_limites.commande(propre, brut))
    except Exception:
        return False


def repondre(textes, demander_confirmation):
    """La réponse à dire si la phrase est un réglage du PC, sinon None (la phrase continue son chemin habituel)."""
    import jarvis_reglages_pc as P
    demande = None
    for brut in textes or []:
        if not brut:
            continue
        propre = brut.replace("’", "'").strip()
        d = P.analyser(propre)
        if d is None:
            continue
        if _QUESTION.match(propre) and (d["sensible"] or d["action"] == "lire" and re.match(r"^\W*(?:jarvis\W+)?c'?\s?est quoi", propre, re.I)):
            return None                        # une question sur un sujet sensible : l'assistant répond, rien n'est fait
        if d["sensible"] and d["action"] == "refuser" and _limite_connue(brut):
            return None                        # « formate mon PC » : le refus franc d'avant (jarvis_limites) garde la main
        demande = d
        break
    if demande is None:
        return None
    qui = profil()
    reussi, phrase = P.executer(demande, False, qui)
    if not reussi and demande["sensible"] and demande["action"] == "ouvrir" and phrase.startswith("Confirme par oui"):
        voix = _voix()

        def confirmer():
            if profil() != qui or _voix() != voix:     # le profil ou la personne a changé entre la demande et le « oui »
                return "Le profil a changé depuis la demande : je n'ouvre rien."
            return P.executer(demande, True, qui)[1]
        demander_confirmation(confirmer)
    return phrase


# « ouvre la page des rapports » (cherchait un site sur Google) et « ouvre les options de Discord » (« je ne trouve pas ») :
# la phrase ENTIÈRE doit correspondre, sinon elle garde son chemin habituel (« la page des rapports de ventes »…).
_POLI = r"^\W*(?:jarvis\W+)?(?:s'il te pla[iî]t\W+)?(?:est[- ]ce que )?(?:tu peux |peux[- ]tu |pourrais[- ]tu |vous pouvez |pouvez[- ]vous )?"
_OUVRE = r"(?:m')?(?:ouvre|ouvres|ouvrir|ouvrez|affiche|affiches|afficher|affichez|montre|montres|montrer|montrez|va|vas|aller|allez)(?:[- ]moi)? "
_FIN = r"(?: s'il (?:te|vous) pla[iî]t)?\W*$"
_RAPPORTS = re.compile(
    _POLI + r"(?:" + _OUVRE + r"(?:dans |sur )?(?:la |ta |tes |les |l'|mes )?(?:page|onglet|rubrique|section|r[eé]glages?|param[eè]tres?|options?)"
    r" (?:des |de |du |sur les |de mes |de tes )?rapports?(?: de jarvis)?(?: (?:dans|de) (?:les |tes |mes )?(?:r[eé]glages?|param[eè]tres?))?"
    r"|(?:je (?:veux|voudrais) )?(?:changer|modifier|change|modifie) (?:mes|mon choix (?:de|des|pour les)|le niveau (?:de mes|des)) rapports?)"
    + _FIN, re.I)
_OPTIONS_APPLI = re.compile(
    _POLI + _OUVRE + r"(?:dans |sur )?(?:les |mes )?(?:options?|pr[eé]f[eé]rences?|param[eè]tres?) (?:de |d'|du |dans )(?:l'application )?"
    r"(?P<appli>discord|steam|spotify|obs(?: studio)?|vlc)" + _FIN, re.I)
_OU_REGLER = {
    "discord": ("Discord", "{cliquer} sur la roue dentée en bas à gauche, à côté {ton} pseudo"),
    "steam": ("Steam", "{ouvrir} le menu Steam en haut à gauche, puis Paramètres"),
    "spotify": ("Spotify", "{cliquer} sur {ta} photo de profil en haut, puis sur les préférences"),
    "obs": ("OBS", "{cliquer} sur Paramètres, en bas à droite"),
    "vlc": ("VLC", "{ouvrir} le menu Outils, puis Préférences"),
}


def pages_precises(textes):
    """Ouvre la page Rapports des réglages de Jarvis, ou dit où se trouvent les options d'une application que Jarvis ne
    peut pas ouvrir lui-même. None : ce n'est pas une de ces deux demandes."""
    for brut in textes or []:
        if not brut or len(brut) > 120:
            continue
        propre = brut.replace("’", "'").strip()
        if _RAPPORTS.match(propre):
            if profil() != "adulte":
                return None                    # enfant, invité : le chemin habituel décide
            import jarvis_demandes
            if jarvis_demandes._ouvrir_reglages("Rapports"):
                return "J'ouvre la page Rapports de mes réglages."
            return "Je n'arrive pas à ouvrir mes réglages."
        m = _OPTIONS_APPLI.match(propre)
        if m:
            import jarvis_demandes
            nom, ou = _OU_REGLER[m.group("appli").lower().split()[0]]
            ou = jarvis_demandes._tv(ou.format(cliquer="clique", ouvrir="ouvre", ton="de ton", ta="ta"),
                                     ou.format(cliquer="cliquez", ouvrir="ouvrez", ton="de votre", ta="votre"))
            return f"Je ne peux pas ouvrir moi-même les options {'d' + chr(39) if nom[0] in 'AEIOU' else 'de '}{nom}. Dans {nom}, {ou}."
    return None


# « ouvre les réglages d'affichage », « montre les paramètres du wifi », « ouvre les options de connexion » : une page
# précise des paramètres de Windows. Vérifié avant les commandes plus anciennes, qui ouvraient les réglages de Jarvis
# ou ne trouvaient rien. Le premier filtre est volontairement très bon marché : il tourne à chaque demande.
_PAGE = re.compile(r"\b(?:ouvr\w*|affich\w*|montr\w*|va (?:dans|sur)|emm[eè]ne[- ]moi|acc[eè]de)\b.{0,40}"
                   r"\b(?:param[eè]tr\w*|r[eé]glages?|options?|configuration|applications? install[ée]e?s?)\b", re.I)


def page_windows(textes, demander_confirmation):
    """La réponse si la phrase demande d'ouvrir une page précise des paramètres de Windows, sinon None."""
    for brut in textes or []:
        if not brut or not _PAGE.search(brut):
            continue
        import jarvis_reglages_pc as P
        propre = brut.replace("’", "'").strip()
        demande = P.analyser(propre)
        if demande is None or demande["action"] != "ouvrir" or not demande["sensible"]:
            continue                           # son, Bluetooth, affichage… : la commande de la 2.17 (jarvis_demandes175) s'en charge
        qui = profil()
        reussi, phrase = P.executer(demande, False, qui)
        if not reussi and demande["sensible"] and phrase.startswith("Confirme par oui"):
            def confirmer(demande=demande, qui=qui, voix=_voix()):
                if profil() != qui or _voix() != voix:
                    return "Le profil a changé depuis la demande : je n'ouvre rien."
                return P.executer(demande, True, qui)[1]
            demander_confirmation(confirmer)
        return phrase
    return None
