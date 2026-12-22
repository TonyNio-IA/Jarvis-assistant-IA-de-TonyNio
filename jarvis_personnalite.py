"""
JARVIS - façon de parler propre à chaque personne du foyer (comme la personnalité réglable de Cornelius).

Chaque profil peut demander à la voix :
  « réponds-moi plus brièvement », « fais des réponses plus courtes »      réponses en une phrase si possible
  « donne-moi des réponses plus détaillées », « explique-moi plus »        réponses plus complètes
  « mets plus d'humour », « sois plus drôle »                              un peu plus d'humour
  « moins d'humour », « sois plus sérieux »                                 ton sérieux, sans blague
  « vouvoie-moi » / « tutoie-moi »                                          pour cette personne seulement
  « comment tu me parles ? », « quel est ton style avec moi ? »            ce qui est réglé
  « reprends ton style normal », « parle-moi normalement »                  tout revient comme avant
Le réglage est donné à Claude (ses consignes), et une nouvelle conversation démarre pour l'appliquer.
Les réglages restent sur ce PC, dans personnalite.json (jamais publié).
"""

import json
import re
import unicodedata
import threading

import jarvis_config
import jarvis_donnees

FICHIER = jarvis_config.chemin("personnalite.json")
_verrou = threading.Lock()

_COURT = re.compile(r"\b(?:r[ée]ponds?(?:-moi)?|r[ée]ponses?|parle(?:-moi)?|sois|fais)\b.{0,30}"
                    r"\b(?:plus (?:courte?s?|br[èe]ve?s?|bri[èe]vement|concise?s?|court)|moins longue?s?|moins long)\b")
_LONG = re.compile(r"\b(?:r[ée]ponds?(?:-moi)?|r[ée]ponses?|explique(?:-moi)?|sois|fais)\b.{0,30}"
                   r"\b(?:plus (?:d[ée]taill[ée]e?s?|longue?s?|compl[èe]te?s?|en d[ée]tail)|moins courte?s?)\b|"
                   r"\bexplique(?:-moi)? (?:plus|davantage)\b")
_PLUS_HUMOUR = re.compile(r"\b(?:plus d'humour|sois (?:plus )?(?:dr[ôo]le|marrant|rigolo)|fais(?:-moi)? (?:plus )?rire|"
                          r"mets (?:plus )?d'humour|avec (?:plus )?d'humour)\b")
_MOINS_HUMOUR = re.compile(r"\b(?:moins d'humour|sans humour|pas d'humour|arr[êe]te (?:les blagues|l'humour|de blaguer)|"
                           r"sois (?:plus )?s[ée]rieux(?:se)?|"
                           # 2.17 (objectif 15) : « sois moins sarcastique », « arrête l'ironie »
                           r"sois moins (?:sarcastique|ironique|moqueur|moqueuse|piquant|insolent|impertinent|taquin)|"
                           r"arr[êe]te (?:le sarcasme|l'ironie|d'[êe]tre (?:sarcastique|ironique|moqueur|insolent)))")
# 2.17 (objectif 15) : le style (majordome ou naturel), jusqu'ici seulement dans les Réglages
_STYLE_NATUREL = re.compile(r"\b(?:arr[êe]te (?:d'[êe]tre|de faire|de jouer) (?:un |le |mon )?majordome|"
                            r"(?:passe|mets[- ]toi|repasse) (?:en |au )?(?:style|mode|ton) naturel|"
                            r"(?:prends|adopte) (?:le|un) (?:style|ton) naturel|sois (?:plus )?naturel)\b")
_STYLE_MAJORDOME = re.compile(r"\b(?:redeviens (?:un |le |mon )?majordome|sois (?:de nouveau |à nouveau )?(?:un |le |mon )?majordome|"
                              r"(?:passe|mets[- ]toi|repasse) (?:en |au )?(?:style|mode|ton) majordome|"
                              r"(?:reprends|joue) (?:ton r[ôo]le de |le )majordome)\b")
_CHANGER = re.compile(r"\b(?:change (?:ta|de|ta propre) personnalit[ée]|une autre personnalit[ée]|"
                      r"change (?:ton|de) caract[èe]re|change (?:ton|de) style|"
                      # 2.17 (objectif 15) : « quels styles tu connais », « quelles façons de parler tu as »
                      r"quels? (?:sont (?:tes|les) )?styles?(?: (?:tu connais|connais[- ]tu|tu as|as[- ]tu|tu sais faire|tu proposes|"
                      r"tu peux prendre|sont disponibles?|disponibles?))?$|"
                      r"quelles? (?:sont (?:tes|les) )?(?:personnalit[ée]s|fa[çc]ons de parler)(?: (?:tu connais|tu as|as[- ]tu|tu proposes|"
                      r"sont disponibles?|disponibles?))?$)")
_VOUS = re.compile(r"\b(?:vouvoie[- ]moi|tu peux me vouvoyer|vouvoyez[- ]moi)\b")
_TU = re.compile(r"\b(?:tutoie[- ]moi|tu peux me tutoyer|tutoyez[- ]moi|on peut se tutoyer)\b")
_ETAT = re.compile(r"\b(?:comment tu me parles|quel est ton style|ton style avec moi|comment tu me r[ée]ponds|"
                   # 2.17 (objectif 15)
                   r"quelle est ta personnalit[ée]|c'est quoi ta personnalit[ée]|d[ée]cris ta personnalit[ée]|"
                   r"quel est ton caract[èe]re)\b")
_SANS_HUMOUR = re.compile(r"\b(?:sans humour|pas d'humour|arr[êe]te (?:les blagues|l'humour|de blaguer)|"
                          r"sois (?:plus )?s[ée]rieux(?:se)?|humour (?:z[ée]ro|sobre|coup[ée]))\b")
_NIVEAU_DISCRET = re.compile(r"\bhumour (?:tr[èe]s )?discret\b")
_NIVEAU_PSR = re.compile(r"\bhumour pince[- ]sans[- ]rire\b")
_NIVEAU_MAX = re.compile(r"\b(?:humour (?:impertinent|au maximum|maximum|à fond)|sois impertinent|mets l'humour (?:au "
                         r"maximum|à fond))\b")
_TITRE = re.compile(r"^(?:appelle[- ]moi|tu peux m'appeler|appelez[- ]moi)\s+(?!un\b|une\b|le\b|la\b|les\b|mon\b|ma\b|"
                    r"mes\b|des\b|quand\b|d[èe]s\b|demain\b|ce\b|cet\b|cette\b)(?P<titre>[\w'’ -]{2,25})$")
_TITRE_ETAT = re.compile(r"\b(?:comment tu m'appelles|comment tu m'appelle|comment est-ce que tu m'appelles)\b")
_NORMAL = re.compile(r"\b(?:reprends? ton style (?:normal|habituel)|parle[- ]moi normalement|redeviens normal|"
                     r"style (?:normal|par d[ée]faut))\b")

# ---------- Jarvis 2 : « arrête de m'appeler monsieur » (des utilisateurs se plaignaient du « Monsieur » partout) ----------
AUCUN_TITRE = "-"        # valeur gardée dans personnalite.json : la personne ne veut AUCUN titre
_TITRES = r"monsieur|m'sieur|madame|mademoiselle|messieurs|chef|patron|ma[iî]tre|sir|boss|seigneur|majest[ée]"


def _stop_titre(tm, actuel):
    """Vrai si la phrase demande d'arrêter le titre (« Monsieur » ou celui choisi), sous toutes ses formes vues ou
    imaginées : « arrête de m'appeler monsieur », « ne m'appelle pas monsieur », « tu dis trop monsieur »,
    « plus de monsieur », « je ne suis pas un monsieur », « pourquoi tu continues à m'appeler monsieur »…"""
    t = r"(?:" + _TITRES + (r"|" + re.escape(actuel.lower()) if actuel else "") + r"|comme [çc]a|mon (?:nom|pr[ée]nom))"
    return bool(re.search(
        r"\b(?:arr[eê]te[sz]?|arr[eê]ter|cesse[sz]?|stop)\b.{0,25}\b(?:m'appeler|m'appelles?|dire|me dire|r[ée]p[ée]ter|"
        r"avec (?:les|tes|vos|ces|tous? (?:les|tes|ces)))\b.{0,20}\b" + t + r"\b"
        r"|\bne (?:m'appelle[sz]?|m'appeler|me dis|me dites|dis|dites|m'appelez)(?: plus| pas| jamais)\b.{0,15}\b" + t + r"\b"
        r"|\b(?:plus|pas|moins|trop|assez)(?: de| des| d'| avec les)? " + t + r"\b"
        r"|\bje (?:ne )?(?:veux|voudrais|souhaite|aime)(?: plus| pas)\b.{0,30}\b" + t + r"\b"
        r"|\bpourquoi (?:tu )?(?:continues? [àa] |me |m')?(?:m'appeler|m'appelles?|dis|appelles?)\b.{0,10}\b" + t + r"\b"
        r"|\bje (?:ne )?suis pas (?:un |une |ton |votre )?" + t + r"\b"
        r"|^(?:de |d')?m'appeler " + t + r"$", tm))


def plus_de_titre(ancien=""):
    """Plus aucun titre : ni « Monsieur », ni prénom à chaque phrase. Claude reçoit la consigne lui aussi."""
    import jarvis_caractere
    ancien = ancien or jarvis_caractere.titre() or "Monsieur"
    _regler(titre=AUCUN_TITRE)
    if jarvis_caractere.vouvoie():
        return (f"Très bien, je ne vous appelle plus « {ancien} ». Si vous préférez votre prénom, "
                "dites par exemple : appelle-moi Paul.")
    return f"D'accord, je ne t'appelle plus « {ancien} ». Si tu veux ton prénom, dis par exemple : appelle-moi Paul."


def _prenom_connu():
    try:
        import jarvis_profils
        if jarvis_profils.actif() is not None:
            return (jarvis_profils.prenom_actif() or "").strip()
    except Exception:
        pass
    try:
        import jarvis_config
        return (getattr(jarvis_config, "PRENOM", "") or "").strip()
    except Exception:
        return ""


def commande_titre(t):
    """Jarvis 2 : tout ce qui touche au titre (« Monsieur »), tôt dans la cascade. None si la phrase n'en parle pas."""
    import jarvis_caractere
    tm = re.sub(r"^\W*(?:jarvis\W+)?", "", str(t or "").replace("’", "'").lower()).strip(" .!?,")
    if not tm or len(tm.split()) > 30 or not re.search(r"m'appel|mon nom|monsieur|madame|sir|titre|femme|fille|dame|pr[ée]nom|"
                                                       r"comme [çc]a|chef|patron|boss|ma[iî]tre", tm):
        return None
    actuel = jarvis_caractere.titre()
    tu = not jarvis_caractere.vouvoie()
    if _stop_titre(tm, actuel):
        # « …mais appelle-moi Paul » / « …mais que tu m'appelles Paul » : le nouveau nom, dans la même phrase
        m = re.search(r"\b(?:appelle[- ]moi|m'appelles?|m'appeliez|m'appelez)(?: plut[oô]t| donc| juste| simplement)? "
                      r"(?P<n>[\w'-]{2,20})$", tm)
        n = m.group("n") if m else ""
        if n and not re.fullmatch(r"(?:" + _TITRES + r"|comme|par|plus|pas|jamais|[çc]a)", n) and not n.startswith("["):
            n = n[:1].upper() + n[1:]
            _regler(titre=n)
            return f"Très bien, {n}."
        dit = re.search(r"\b(?:" + _TITRES + r")\b", tm)      # le mot que la personne a dit (« monsieur »)
        if dit:
            return plus_de_titre(dit.group(0)[:1].upper() + dit.group(0)[1:])
        return plus_de_titre(actuel if actuel and not re.search(r"comme [çc]a", tm) else "")
    if re.fullmatch(r"(?:mais )?je suis une (?:femme|fille|dame)(?: pas un (?:homme|monsieur|gar[çc]on))?", tm) \
            and actuel.lower() == "monsieur":
        _regler(titre="Madame")
        return "Toutes mes excuses, Madame." if not tu else "Pardon ! C'est noté."
    if re.fullmatch(r"(?:appelle[- ]moi|appelez[- ]moi|tu peux m'appeler|utilise) (?:par )?(?:mon|le) (?:pr[ée]nom|vrai nom)",
                    tm):
        p = _prenom_connu()
        if p:
            _regler(titre=p)
            return f"Très bien, {p}."
        return ("Avec plaisir : quel est ton prénom ? Dis par exemple : appelle-moi Paul." if tu else
                "Avec plaisir : quel est votre prénom ? Dites par exemple : appelle-moi Paul.")
    if _TITRE_ETAT.search(tm) and not actuel:
        return ("Je ne te donne aucun titre : je te parle simplement." if tu else
                "Je ne vous donne aucun titre : je vous parle simplement. Pour un nom, dites par exemple : appelle-moi Paul.")
    return None


def _lire():
    try:
        donnees = jarvis_donnees.lire_json(FICHIER, signaler=False)
        return donnees if isinstance(donnees, dict) else {}
    except (OSError, ValueError):
        return {}


def _ecrire(donnees):
    try:
        jarvis_donnees.ecrire_json_ou_erreur(FICHIER, donnees, indent=1)
    except OSError as erreur:
        print("Personnalité :", erreur)


def _profil():
    try:
        import jarvis_profils
        return jarvis_profils.actif() or ""
    except Exception:
        return ""


def reglages(ident=None):
    ident = _profil() if ident is None else ident
    valeur = _lire().get(ident or "principal")
    return valeur if isinstance(valeur, dict) else {}


def _regler(**valeurs):
    with _verrou:
        donnees = _lire()
        cle = _profil() or "principal"
        actuels = donnees.get(cle) if isinstance(donnees.get(cle), dict) else {}
        actuels.update(valeurs)
        donnees[cle] = {k: v for k, v in actuels.items() if v is not None}
        if not donnees[cle]:
            donnees.pop(cle)
        _ecrire(donnees)
    try:
        import jarvis_extras
        jarvis_extras.redemarrer_claude = True       # nouvelle conversation : Claude reçoit le nouveau style
    except Exception:
        pass


def vouvoiement():
    """True / False si la personne l'a choisi, None sinon (on garde alors le choix de l'accueil).
    Le majordome vouvoie par défaut (jarvis_caractere) : sans choix de la personne, il vouvoie."""
    v = reglages().get("vous")
    if v is None:
        try:
            import jarvis_caractere
            if jarvis_caractere.actif() and jarvis_caractere.vouvoie():
                return True
        except Exception:
            pass
    return v


def consigne():
    """Ajoutée aux consignes de Claude : la façon de parler voulue par la personne qui parle."""
    r = reglages()
    parties = []
    if r.get("longueur") == "court":
        parties.append("Elle préfère des réponses très courtes : une phrase si possible, deux au plus.")
    elif r.get("longueur") == "long":
        parties.append("Elle préfère des réponses plus détaillées : tu peux aller jusqu'à cinq ou six phrases, "
                       "toujours sans liste ni markdown.")
    if r.get("humour") == "plus":
        parties.append("Elle aime l'humour : glisse volontiers une petite touche d'humour bienveillant.")
    elif r.get("humour") == "moins":
        parties.append("Elle préfère un ton sérieux : pas de blague ni de trait d'humour.")
    if r.get("vous") is True:
        parties.append("Vouvoie-la toujours.")
    elif r.get("vous") is False:
        parties.append("Tutoie-la toujours.")
    return (" Façon de parler choisie par la personne qui te parle : " + " ".join(parties)) if parties else ""


def _etat():
    r = reglages()
    morceaux = []
    if r.get("longueur"):
        morceaux.append("des réponses courtes" if r["longueur"] == "court" else "des réponses détaillées")
    if r.get("humour"):
        morceaux.append("plus d'humour" if r["humour"] == "plus" else "un ton sérieux")
    if r.get("vous") is not None:
        morceaux.append("le vouvoiement" if r["vous"] else "le tutoiement")
    try:
        import jarvis_caractere
        if jarvis_caractere.actif():
            niv = jarvis_caractere.NIVEAUX[jarvis_caractere.niveau()]
            ti = jarvis_caractere.titre()
            if jarvis_caractere.personnage() == "denise":     # 2.17 : Denise se présente avec son propre ton
                niv = ("absent", "très discret", "tendre", "taquin")[jarvis_caractere.niveau()]
            return (("Je vous parle avec chaleur" if jarvis_caractere.personnage() == "denise" else "Je suis votre majordome")
                    + f", avec un humour {niv}, et "
                    + (f"je vous appelle « {ti} »." if ti else "je ne vous donne aucun titre.")
                    + (" " + "Avec vous, j'utilise " + ", ".join(morceaux) + "." if morceaux else "")
                    + " Vous pouvez me demander plus ou moins d'humour, ou de vous appeler autrement.")
    except Exception:
        pass
    if not morceaux:
        return "Je te parle avec mon style habituel. Tu peux me demander des réponses plus courtes, plus détaillées, " \
               "plus ou moins d'humour."
    return "Avec toi, j'utilise " + (morceaux[0] if len(morceaux) == 1 else ", ".join(morceaux[:-1]) + " et " + morceaux[-1]) + "."


def commande(t):
    t = re.sub(r"^\W*(?:jarvis\W+)?", "", t.replace("’", "'")).strip(" .!?")
    if any(mot in t for mot in ("motiv", "encourag")):
        import jarvis_caractere
        soutien = jarvis_caractere.encouragement(t)
        if soutien:
            return soutien
    if _ETAT.search(t):
        return _etat()
    tm = t.lower()
    if _TITRE_ETAT.search(tm):
        import jarvis_caractere
        return f"Je vous appelle « {jarvis_caractere.titre()} »." if jarvis_caractere.vouvoie() else \
            f"Je t'appelle « {jarvis_caractere.titre()} »."
    m = _TITRE.search(tm)
    if m:
        titre = m.group("titre").strip(" -'’")
        if titre:
            titre = titre[:1].upper() + titre[1:]
            if titre.casefold() in {"command", "commande", "comment", "commandes"}:
                import jarvis_commandes, jarvis_extras, jarvis_enfant
                profil = _profil()
                def appliquer():
                    if _profil() != profil or jarvis_extras.invite() or jarvis_enfant.actif():
                        return "Le profil ne permet pas cette modification."
                    _regler(titre=titre)
                    return f"Très bien, {titre}."
                if jarvis_extras.invite() or jarvis_enfant.actif():
                    return "Je ne change pas le prénom dans ce mode."
                jarvis_commandes.demander_confirmation(appliquer)
                return f"J’ai entendu « {titre} ». Est-ce bien le prénom à utiliser ?"
            _regler(titre=titre)
            return f"Très bien, {titre}."
    if _SANS_HUMOUR.search(tm):
        _regler(niveau=0, humour="moins")
        return "Très bien, je serai tout à fait sérieux."
    if _NIVEAU_DISCRET.search(tm):
        _regler(niveau=1, humour=None)
        return "Entendu, un humour très discret."
    if _NIVEAU_PSR.search(tm):
        _regler(niveau=2, humour=None)
        return "Parfait, l'humour pince-sans-rire, comme il se doit."
    if _NIVEAU_MAX.search(tm):
        _regler(niveau=3, humour="plus")
        return "Comme vous voudrez. Je m'autoriserai quelques impertinences."
    if _NORMAL.search(t):
        _regler(longueur=None, humour=None, vous=None, niveau=None, titre=None)
        return "D'accord, je reprends mon style habituel."
    # 2.17 (objectif 15) : changer de style à la voix (avant : seulement dans les Réglages)
    if _STYLE_NATUREL.search(tm):
        _regler(style="naturel")
        return "D'accord, je te parle de façon naturelle, sans jouer le majordome."
    if _STYLE_MAJORDOME.search(tm):
        _regler(style="majordome")
        return "Très bien. Je reprends mon rôle de majordome."
    if _CHANGER.search(tm):
        return ("Je peux être un majordome ou parler de façon naturelle, avec plus ou moins d'humour, et changer de "
                "voix : Henri ou Denise. Dis par exemple : passe en style naturel, sois plus drôle, ou prends la voix "
                "de Denise.")
    if _VOUS.search(t):
        _regler(vous=True)
        return "Entendu, je vous vouvoierai désormais."
    if _TU.search(t):
        _regler(vous=False)
        return "Parfait, on se tutoie."
    if _COURT.search(t) or re.fullmatch(r"(?:(?:peux-tu|tu peux|pourrais-tu) )?r[ée]pond(?:s|re)(?:-moi)? (?:par |avec )?(?:des )?r[ée]ponses? plus simples?", tm):
        _regler(longueur="court")
        return "D'accord, je serai plus bref."
    if _LONG.search(t):
        _regler(longueur="long")
        return "D'accord, je te donnerai des réponses plus détaillées."
    if _MOINS_HUMOUR.search(t) or _PLUS_HUMOUR.search(t):
        import jarvis_caractere
        n = jarvis_caractere.niveau() + (1 if _PLUS_HUMOUR.search(t) else -1)
        n = max(0, min(3, n))
        _regler(niveau=n, humour="plus" if n == 3 else "moins" if n == 0 else None)
        if n == 1 and _PLUS_HUMOUR.search(t) and not _MOINS_HUMOUR.search(t):
            return "D'accord, un peu d'humour, très discret pour commencer."   # 2.17 : on monte, on ne devient pas « plus discret »
        return {0: "D'accord, je reste sérieux.", 1: "D'accord, je serai plus discret.",
                2: "Entendu, un humour mesuré.", 3: "Avec plaisir, je m'autorise un peu plus de fantaisie."}[n]
    return None


# 2.17 (objectif 15) : sans assistant, un style que Jarvis n'a pas (« parle comme un pirate », « réponds-moi en vers »)
# n'est ni joué ni envoyé ailleurs : la limite est dite, avec les styles qui existent hors ligne
_QUI = r"(?P<qui>[a-z0-9' -]{2,40})"
_IMITER = re.compile(r"^(?:est[- ]ce que tu peux |tu peux |peux[- ]tu |tu sais |sais[- ]tu )?(?:"
                     r"(?:parler?|parles|reponds|repondre|exprime[- ]toi|cause|ecris)(?:[- ]moi)? (?:comme|a la maniere (?:de |d')|a la facon (?:de |d')|facon) ?" + _QUI + "|"
                     r"(?:parler?|parles|reponds|repondre)(?:[- ]moi)? en (?:vers|rimes?|alexandrins?|verlan|chantant|chanson|rap|poemes?|poesie|argot|langage soutenu|vieux francais)|"
                     r"(?:imiter?|imites) " + _QUI.replace("qui", "qui2") + "|"
                     r"(?:prends|prendre|fais|faire)(?:[- ]moi)? (?:l'accent|la voix|le ton|le style) (?:de |d'|du |des )" + _QUI.replace("qui", "qui3") + ")$")
_PAS_UN_STYLE = re.compile(r"^(?:avant|d'habitude|ca|cela|il faut|tu veux|tu le sens|moi|nous|toi|tout le monde|un humain|une personne|quelqu'un de normal|"
                           r"henri|denise|un majordome|le majordome|d'hab)\b")


def style_hors_ligne(t):
    """Réponse quand aucun assistant n'est disponible et que le style demandé n'existe pas hors ligne, sinon None."""
    s = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"^\W*jarvis\W+", "", s)
    s = " ".join(re.sub(r"[\s,]*(?:s'il (?:te|vous) plait|stp|svp)\W*$", "", s).split()).strip(" .!?,")
    m = _IMITER.fullmatch(s)
    if not m or len(s.split()) > 10:
        return None
    qui = m.group("qui") or m.group("qui2") or m.group("qui3") or ""
    if qui and _PAS_UN_STYLE.search(qui):
        return None
    try:
        import jarvis_caractere
        vous = jarvis_caractere.vouvoie()
    except Exception:
        vous = False
    return ("Sans assistant branché, je ne sais pas prendre ce style : je n'invente pas une façon de parler. Hors ligne, je peux être "
            "un majordome ou parler de façon naturelle, avec plus ou moins d'humour, des réponses courtes ou détaillées, et la voix "
            "d'Henri ou de Denise. " + ("Dites par exemple : passe en style naturel." if vous else "Dis par exemple : passe en style naturel."))
