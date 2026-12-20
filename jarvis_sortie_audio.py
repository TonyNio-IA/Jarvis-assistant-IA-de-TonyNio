"""2.17 (objectif 17) : la sortie audio demandée à la voix, avec les outils qui existent déjà (jarvis_audio_choix, 1.85).

Ce que Jarvis sait faire : dire sur quel haut-parleur sort SA voix, lister les sorties que Windows voit, faire sortir sa
voix sur l'une d'elles (le réglage « voix » des Réglages, relu à chaque phrase) ou revenir à celle de Windows.
Ce qu'il ne sait pas faire : changer la sortie par défaut de WINDOWS (musique, jeux, navigateur). Windows n'offre pas de
moyen public pour cela (seulement une interface interne non documentée) : Jarvis le dit, ne touche à rien, et propose
ce qu'il sait faire. Une cible ambiguë ou inconnue ne change rien. Le réglage vaut pour tout le PC : il n'est pas
modifiable en mode invité ni par un profil enfant."""
import re
import unicodedata

_FAMILLES = (("casque", "casques", "headphone", "headphones", "headset", "ecouteur", "ecouteurs", "earphone", "earphones", "earbuds", "oreillette", "oreillettes"),
             ("enceinte", "enceintes", "haut-parleur", "haut-parleurs", "haut parleur", "haut parleurs", "speaker", "speakers", "baffle", "baffles"),
             ("ecran", "moniteur", "monitor", "display"), ("tele", "television", "tv", "televiseur"),
             ("bluetooth",), ("usb",), ("hdmi",))
_DEBUT = r"^(?:(?:est-ce que )?(?:tu peux|peux-tu|pourrais-tu|tu pourrais) )?"
_SORTIE = r"(?:la |ta |de |ma )?sortie (?:audio|son|sonore|du son|de ta voix|de la voix)"
_VOIX = r"(?:ta voix|ta sortie(?: audio| son)?|la sortie de ta voix|le son de ta voix)"
_VERS = r" (?:sur|dans|vers|en|par) (?:le |la |les |l'|mon |ma |mes |ce |cet |cette )?(?P<cible>[\w' .()-]{2,60})$"
_CHANGER_VOIX = re.compile(_DEBUT + r"(?:change[rz]?|mets?|mettre|passe[rz]?|bascule[rz]?|envoie|envoyer|regle[rz]?|fais sortir|fais passer) "
                           + _VOIX + _VERS + r"|" + _DEBUT + r"(?:parle[rz]?|reponds|repondre)(?:[- ]moi)? (?:dans|sur|par) (?:le |la |les |l'|mon |ma |mes )"
                           r"(?P<cible2>casque|ecouteurs?|enceintes?|haut[- ]parleurs?|tele|television|ecran)$")
_CHANGER_PC = re.compile(_DEBUT + r"(?:change[rz]?|mets?|mettre|passe[rz]?|bascule[rz]?|envoie|envoyer|regle[rz]?)(?: de)? "
                         r"(?:" + _SORTIE + r"|le son|l'audio|le son du pc|le son de l'ordinateur)(?:" + _VERS[:-1] + r")?$")
_WINDOWS = re.compile(_DEBUT + r"(?:remets?|reviens|repasse[rz]?|utilise[rz]?|reprends|laisse[rz]?) (?:sur |a )?(?:" + _VOIX + r" (?:sur |a |en )?)?"
                      r"(?:la sortie|le haut[- ]parleur|celle|celui)?(?: audio| son)? ?(?:de windows|par defaut|d'origine|automatique)$")
_LISTE = re.compile(r"^(?:quelles (?:sont les )?sorties (?:audio|son)(?: (?:sont )?(?:disponibles|branchees|possibles))?(?: (?:as[- ]tu|tu as|il y a))?"
                    r"|(?:liste|donne[- ]moi|dis[- ]moi|affiche) (?:les |tes )?(?:sorties (?:audio|son)|haut[- ]parleurs)(?: disponibles| branchees)?"
                    r"|quels (?:sont les )?haut[- ]parleurs(?: (?:sont )?(?:disponibles|branches))?(?: (?:as[- ]tu|tu as|il y a))?"
                    r"|sur quoi (?:est[- ]ce que )?(?:tu peux|peux[- ]tu) parler)$")
_PERIPHERIQUE = re.compile(
    r"(?:quel(?:le)? est|c'est quoi|dis[- ]moi) "
    r"(?:(?:le|mon|un) peripherique de sortie(?: audio| son)?"
    r"|(?:la|ma) sortie (?:audio|son)(?= (?:de windows|du pc|de mon pc|par defaut)))"
    r"(?: (?P<cible>de ta voix|de windows|du pc|de mon pc|par defaut|actuel|utilise))?")
_ETAT = re.compile(r"^(?:(?:quelle est|c'est quoi|dis[- ]moi) (?:la |ta )?sortie (?:audio|son|de ta voix)(?: (?:actuelle|en cours|utilisee|que tu utilises))?"
                   r"|(?:sur|dans|par) (?:quoi|quel(?:le)? (?:sortie|haut[- ]parleur|appareil|enceinte)) (?:est[- ]ce que )?(?:tu parles|parles[- ]tu|sort ta voix|ta voix sort|tu sors)"
                   r"|(?:d')?ou sort (?:ta voix|le son de ta voix))$")
RIEN = "Je n'ai rien changé."
_PAS_WINDOWS = ("Je ne sais pas changer la sortie audio de Windows : pour la musique et les autres programmes, ouvre les "
                "paramètres de son de Windows. Je peux seulement faire sortir ma voix ailleurs : dis par exemple "
                "« mets ta voix sur le casque ». " + RIEN)


def _simple(s):
    s = unicodedata.normalize("NFD", str(s or "").casefold().replace("’", "'"))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.strip(" .!?").split())


def _phrase(t):
    s = _simple(t)
    s = re.sub(r"^\W*(?:jarvis\W+)?", "", s)
    return re.sub(r"[\s,]*(?:s'il (?:te|vous) plait|stp|svp|jarvis)\W*$", "", s).strip(" .!?,")


def _mots(s):
    return set(re.findall(r"[a-z0-9]+", _simple(s).replace("haut-parleur", "haut parleur")))


def _correspond(cible, nom):
    """Vrai si l'appareil de ce nom est celui que désigne la cible : tous ses mots y sont, ou un mot de la même famille
    (« casque » pour « Headphones »)."""
    voulus, presents = _mots(cible), _mots(nom)
    if not voulus:
        return False
    for mot in voulus:
        if mot in presents:
            continue
        famille = next((f for f in _FAMILLES if mot in _mots(" ".join(f))), None)
        if famille is None or not (_mots(" ".join(famille)) & presents):
            return False
    return True


def _restreint():
    try:
        import jarvis_enfant, jarvis_extras
        return bool(jarvis_enfant.actif() or jarvis_extras.invite())
    except Exception:
        return True                                   # dans le doute, aucun réglage n'est modifié


def _sorties():
    import jarvis_audio_choix as A
    return list(A.lister_haut_parleurs())


def _dire_liste(sorties):
    return "Je vois " + (f"{len(sorties)} sorties : " if len(sorties) > 1 else "une sortie : ") + ", ".join(sorties) + "."


def _etat():
    import jarvis_audio_choix as A
    nom = A.choix("voix")
    if not nom:
        return "Ma voix sort sur le haut-parleur de Windows : aucun autre n'est choisi."
    if not A.disponible("voix"):
        return f"Ma voix devrait sortir sur {nom}, mais il n'est pas branché : j'utilise le haut-parleur de Windows."
    return f"Ma voix sort sur {nom}."


def _changer(cible):
    import jarvis_audio_choix as A
    if _restreint():
        return "Ce réglage vaut pour tout le PC : je ne le change pas en mode invité ni pour un profil enfant. " + RIEN
    try:
        sorties = _sorties()
    except Exception:
        return "Je n'arrive pas à lire les sorties audio de ce PC. " + RIEN
    if not sorties:
        return "Je ne vois aucune sortie audio sur ce PC. " + RIEN
    trouvees = [n for n in sorties if _correspond(cible, n)]
    if not trouvees:
        return f"Je ne vois pas de sortie qui corresponde à « {cible} ». " + _dire_liste(sorties) + " " + RIEN
    if len(trouvees) > 1:
        return (f"{len(trouvees)} sorties correspondent à « {cible} » : " + ", ".join(trouvees)
                + ". Dis-moi laquelle avec un mot de son nom. " + RIEN)
    nom, avant = trouvees[0], A.choix("voix")
    if avant and A._meme_appareil(avant, nom) and A.disponible("voix"):
        return f"Ma voix sort déjà sur {nom}. " + RIEN
    A.regler("voix", nom)
    if A.choix("voix") != nom or A.index_voix() is None:
        A.regler("voix", avant)                       # non confirmé : on remet le choix d'avant
        return f"Je n'ai pas pu passer ma voix sur {nom} : j'ai remis le réglage d'avant."
    return (f"C'est fait, ma voix sort maintenant sur {nom}. Les autres sons du PC restent sur la sortie de Windows. "
            "Pour revenir en arrière, dis : remets ta voix sur la sortie de Windows.")


def _revenir():
    import jarvis_audio_choix as A
    if _restreint():
        return "Ce réglage vaut pour tout le PC : je ne le change pas en mode invité ni pour un profil enfant. " + RIEN
    if not A.choix("voix"):
        return "Ma voix sort déjà sur le haut-parleur de Windows. " + RIEN
    A.regler("voix", A.AUTO)
    if A.choix("voix"):
        return "Je n'ai pas pu enregistrer ce réglage. " + RIEN
    return "C'est fait, ma voix suit de nouveau le haut-parleur de Windows."


def commande(t):
    """La phrase à dire, ou None si la demande ne parle pas de la sortie audio."""
    s = _phrase(t)
    if not s or len(s) > 140 or not re.search(r"\b(?:sortie|sorties|voix|son|audio|parle\w*|reponds|repondre|haut[- ]parleurs?)\b", s):
        return None
    try:
        peripherique = _PERIPHERIQUE.fullmatch(s)
        if peripherique:
            if peripherique["cible"] == "de ta voix":
                return _etat()
            import jarvis_sortie_windows as W
            if W._restreint():
                return "Je ne peux pas consulter la sortie de Windows avec ce profil."
            try:
                sorties, ident = W._lire()
                nom = W._nom(sorties, ident) if ident else ""
            except Exception:
                nom = ""
            if not nom:
                return "Je ne peux pas identifier la sortie audio de Windows."
            return f"La sortie audio par défaut de Windows est {nom}."
        if _LISTE.fullmatch(s):
            sorties = _sorties()
            return (_dire_liste(sorties) + " " + _etat()) if sorties else "Je ne vois aucune sortie audio sur ce PC."
        if _ETAT.fullmatch(s):
            return _etat()
        if _WINDOWS.fullmatch(s) and re.search(r"\b(?:voix|sortie|haut[- ]parleur)\b", s):
            return _revenir()
        m = _CHANGER_VOIX.fullmatch(s)
        if m:
            cible = (m["cible"] or m["cible2"]).strip()
            if re.fullmatch(r"(?:sortie )?(?:de )?windows|(?:sortie )?par defaut", cible):
                return _revenir()
            return _changer(cible)
        m = _CHANGER_PC.fullmatch(s)
        if m:                                         # la sortie par défaut de Windows : voir jarvis_sortie_windows
            import jarvis_sortie_windows
            return jarvis_sortie_windows.demande((m["cible"] or "").strip())
    except Exception:
        return "Je n'ai pas pu consulter les sorties audio de ce PC. " + RIEN
    return None
