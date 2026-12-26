"""2.17 (objectif 9) : les demandes courantes de navigateur qui partaient vers un assistant externe ou recevaient une
réponse à côté (« ouvre mes favoris » cherchait une application, « ouvre l'historique du navigateur » ouvrait Chrome).

Règles : un raccourci clavier n'est envoyé QUE si un navigateur connu est au premier plan (sinon rien n'est envoyé et
c'est dit) ; seuls des raccourcis communs à Chrome, Edge, Brave, Opera et Firefox sont utilisés (la navigation privée
dépend du navigateur : il est identifié) ; l'envoi est vérifié ; Jarvis dit ce qu'il a DEMANDÉ au navigateur, jamais
qu'une page est ouverte. Ce qui n'a pas de raccourci commun (dupliquer, épingler, fermer les autres onglets, compter les
onglets) est expliqué localement. Rien d'irréversible : « efface l'historique » ouvre seulement la fenêtre du
navigateur, où l'on valide soi-même ; ni en mode invité ni pour un profil enfant. Le navigateur par défaut est lu dans
Windows ; le changer se fait dans les Paramètres (Windows ne laisse pas un programme le faire)."""
import os
import re
import unicodedata

CTRL, MAJ, ALT = 0x11, 0x10, 0x12
RIEN = "Je n'ai rien envoyé."
_DEBUT = r"^(?:(?:est-ce que )?(?:tu peux|peux-tu|pourrais-tu|tu pourrais) )?"
_PAGE = r"(?:la |cette |de la |dans la |sur la )?page"
_ONGLET = r"(?:l'|cet |a l'|sur l'|d'|au |le )onglet"
# (motif, touches, ce qui est dit, délicat : pas en mode invité ni profil enfant)
_ACTIONS = [
    (r"(?:passe[rz]?|va|aller|change[rz]?|bascule[rz]?) " + _ONGLET + r" (?:suivant|d'apres|de droite|a droite)", (CTRL, 0x09), "de passer à l'onglet suivant", False),
    (r"(?:passe[rz]?|va|aller|reviens|revenir|retourne[rz]?|bascule[rz]?) " + _ONGLET + r" (?:precedent|d'avant|de gauche|a gauche)", (CTRL, MAJ, 0x09), "de revenir à l'onglet précédent", False),
    (r"(?:va|aller|passe[rz]?|reviens|retourne[rz]?) (?:au |sur le |a mon )premier onglet", (CTRL, 0x31), "d'aller au premier onglet", False),
    (r"(?:va|aller|passe[rz]?) (?:au |sur le |a mon )dernier onglet", (CTRL, 0x39), "d'aller au dernier onglet", False),
    (r"(?:descends|descendre|defile|fais defiler)(?: un peu| plus bas)? (?:dans|sur) " + _PAGE, (0x22,), "de descendre dans la page", False),
    (r"(?:va|aller|descends|descendre) (?:tout )?(?:en bas|a la fin|au bout) de " + _PAGE, (0x23,), "d'aller tout en bas de la page", False),
    (r"(?:arrete[rz]?|stoppe[rz]?|annule[rz]?|interromps) (?:le |ce )?chargement(?: de " + _PAGE + r")?", (0x1B,), "d'arrêter le chargement", False),
    (r"(?:ajoute[rz]?|mets?|enregistre[rz]?|garde[rz]?) (?:cette page|ce site|la page|le site) (?:aux|dans (?:les|mes)|en|parmi (?:les|mes)) favoris?",
     (CTRL, 0x44), "d'ajouter cette page aux favoris : valide dans sa petite fenêtre", False),
    (r"(?:ouvre[rz]?|affiche[rz]?|montre[rz]?)(?:[- ]moi)? (?:mes favoris|les favoris|le gestionnaire de favoris|mes marque-pages|la liste de(?:s| mes) favoris)",
     (CTRL, MAJ, 0x4F), "d'ouvrir les favoris", True),
    (r"(?:affiche[rz]?|montre[rz]?|masque[rz]?|cache[rz]?|enleve[rz]?)(?:[- ]moi)? la barre de(?:s)? favoris", (CTRL, MAJ, 0x42), "d'afficher ou de masquer la barre de favoris", False),
    (r"(?:ouvre[rz]?|affiche[rz]?|montre[rz]?)(?:[- ]moi)? (?:l'historique du navigateur|l'historique de navigation|mon historique(?: de navigation| internet)?)",
     (CTRL, 0x48), "d'ouvrir l'historique", True),
    (r"(?:ouvre[rz]?|affiche[rz]?|montre[rz]?)(?:[- ]moi)? les telechargements du navigateur", (CTRL, 0x4A), "d'ouvrir ses téléchargements", True),
    (r"(?:efface[rz]?|supprime[rz]?|vide[rz]?|nettoie) (?:l'historique du navigateur|l'historique de navigation|mon historique(?: de navigation| internet)?|"
     r"les donnees de navigation)", (CTRL, MAJ, 0x2E), "d'ouvrir sa fenêtre d'effacement des données : rien n'est effacé tant que tu n'as pas validé toi-même", True),
    (r"(?:recherche[rz]?|cherche[rz]?|trouve[rz]?) (?:dans|sur) " + _PAGE + r"(?: .{1,60})?", (CTRL, 0x46), "d'ouvrir la recherche dans la page : tape le mot à trouver", False),
    (r"(?:zoome[rz]?|agrandis) (?:sur |dans )?" + _PAGE, (CTRL, 0x6B), "d'agrandir la page", False),
    (r"(?:dezoome[rz]?|reduis|rapetisse) (?:sur |dans )?" + _PAGE, (CTRL, 0x6D), "de réduire la page", False),
    (r"(?:remets?|remettre|reviens au|retablis) (?:le )?zoom (?:normal|par defaut|d'origine|a cent pour cent|a 100 ?%?)", (CTRL, 0x60), "de remettre le zoom normal", False),
    (r"(?:mets?|passe[rz]?|affiche[rz]?) " + _PAGE + r" en plein ecran", (0x7A,), "de passer en plein écran : la touche F11 en sort", False),
    (r"(?:imprime[rz]?) (?:cette page|la page web|cette page web)", (CTRL, 0x50), "d'ouvrir l'impression", False),
]
_ACTIONS = [(re.compile(_DEBUT + m + "$"), touches, dit, delicat) for m, touches, dit, delicat in _ACTIONS]
_PRIVEE = re.compile(_DEBUT + r"(?:ouvre[rz]?|lance[rz]?|demarre[rz]?)(?:[- ]moi)? (?:une |la )?(?:nouvelle )?(?:fenetre|page|session|navigation)(?: de navigation)? "
                     r"(?:privee|incognito|inprivate)$|" + _DEBUT + r"(?:passe[rz]?|mets?)(?:[- ]toi)? en navigation privee$")
_SANS_RACCOURCI = [
    (re.compile(_DEBUT + r"(?:duplique[rz]?|dedouble[rz]?|clone[rz]?) " + _ONGLET + r"(?: actuel)?$"), "dupliquer un onglet", "Dupliquer"),
    (re.compile(_DEBUT + r"(?:epingle[rz]?|fixe[rz]?) " + _ONGLET + r"(?: actuel)?$"), "épingler un onglet", "Épingler"),
    (re.compile(_DEBUT + r"ferme[rz]? (?:tous )?les autres onglets$"), "fermer les autres onglets", "Fermer les autres onglets"),
]
_COMPTER = re.compile(r"^combien (?:d'onglets|j'ai d'onglets)(?: (?:sont|j'ai|ai-je|il y a))?(?: d')?(?: ouverts?)?$|^j'ai combien d'onglets(?: ouverts?)?$")
_DEFAUT_LIRE = re.compile(r"^(?:quel est|c'est quoi|dis[- ]moi|c'est lequel) (?:mon|le|ton) navigateur (?:par defaut|principal)$|"
                          r"^(?:j'utilise|tu utilises|on utilise) quel navigateur(?: par defaut)?$|^quel navigateur (?:est |j'ai )(?:par defaut|choisi)$")
_DEFAUT_CHANGER = re.compile(_DEBUT + r"(?:change[rz]?|modifie[rz]?|choisis) (?:de |mon |le )navigateur par defaut$|"
                             + _DEBUT + r"(?:mets?|definis|utilise[rz]?|choisis|prends) (?P<nom>[a-z ]{3,20}?) (?:comme|en)(?: tant que)? navigateur par defaut$")
# « ouvre un nouvel onglet dans Firefox » : la touche ne part que si CE navigateur est devant
_NOMMES = {"google chrome": "chrome", "chrome": "chrome", "microsoft edge": "msedge", "edge": "msedge", "mozilla firefox": "firefox",
           "firefox": "firefox", "brave": "brave", "opera": "opera", "vivaldi": "vivaldi"}
_ONGLET_NOMME = re.compile(_DEBUT + r"(?:(?:ouvre[rz]?|cree[rz]?|fais|lance[rz]?|mets?)(?:[- ]moi)? )?(?:un |le )?(?:nouvel|nouveau) onglet "
                           r"(?:dans|sur|avec|de|sous) (?:le navigateur )?(?P<nom>" + "|".join(sorted(_NOMMES, key=len, reverse=True)) + r")$")
_PRIVES = {"firefox": (CTRL, MAJ, 0x50), "librewolf": (CTRL, MAJ, 0x50), "waterfox": (CTRL, MAJ, 0x50)}
_NOMS = {"chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox", "brave": "Brave", "opera": "Opera", "vivaldi": "Vivaldi"}


def _simple(s):
    s = unicodedata.normalize("NFD", str(s or "").casefold().replace("’", "'"))
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"^\W*(?:jarvis\W+)?", "", " ".join(s.strip(" .!?").split()))
    return re.sub(r"[\s,]*(?:s'il (?:te|vous) plait|stp|svp)\W*$", "", s).strip(" .!?,")


def _navigateur_devant():
    """Le programme du navigateur au premier plan (« chrome », « firefox »…), ou None."""
    try:
        import jarvis_web
        programme = jarvis_web._programme_actif()
        if programme not in jarvis_web.NAVIGATEURS:
            import jarvis_fenetres, jarvis_pratique
            if jarvis_pratique._devant()[1] is None:              # 2.23 : c'est Jarvis qui est devant (demande écrite)
                autre, son = jarvis_pratique._derniere_fenetre()
                if autre and son in jarvis_web.NAVIGATEURS:
                    jarvis_fenetres.premier_plan(autre)
                    if jarvis_fenetres._constate(lambda: jarvis_pratique._premiere_fenetre() == autre) is True:
                        programme = son
        return programme if programme in jarvis_web.NAVIGATEURS else None
    except Exception:
        return None


def _restreint():
    try:
        import jarvis_enfant, jarvis_extras
        return bool(jarvis_enfant.actif() or jarvis_extras.invite())
    except Exception:
        return True


def _envoyer(codes, dit, delicat=False, prive=False, attendu=None):
    if delicat and _restreint():
        return "Je ne touche pas à l'historique ni aux favoris du navigateur avec ce profil. " + RIEN
    import jarvis_pratique
    programme = _navigateur_devant()
    fenetre = jarvis_pratique._premiere_fenetre()
    if not fenetre or not programme:
        return "Mets d'abord le navigateur au premier plan, puis redemande-le-moi. " + RIEN
    if attendu and programme != attendu:
        return (f"{_NOMS.get(attendu, 'Ce navigateur')} n'est pas au premier plan : dis « ouvre {_NOMS.get(attendu, 'ce navigateur')} », "
                "puis redemande-le-moi. " + RIEN)
    try:
        if prive:
            if programme not in _PRIVES and programme not in ("chrome","msedge","brave","vivaldi","opera"):
                return "Je ne connais pas le raccourci de navigation privée de ce navigateur. " + RIEN
            codes = _PRIVES.get(programme,(CTRL, MAJ, 0x4E))
        if programme == "vivaldi":                     # 2.23 (n° 89)
            codes = {(CTRL, MAJ, 0x09): (CTRL, 0x21), (CTRL, 0x09): (CTRL, 0x22)}.get(tuple(codes), codes)
        if _navigateur_devant() != programme or jarvis_pratique._premiere_fenetre() != fenetre:
            return "Je n'ai pas pu envoyer la commande au navigateur."
        envoyes = jarvis_pratique.touches(*codes)
    except Exception:
        envoyes = 0
    if (envoyes != 2 * len(codes) or _navigateur_devant() != programme
            or (not prive and jarvis_pratique._premiere_fenetre() != fenetre)):
        return "Je n'ai pas pu envoyer la commande au navigateur."
    return f"J'ai demandé à {_NOMS.get(programme, 'ton navigateur')} {dit}."


def _defaut():
    try:
        import jarvis_web
        d = jarvis_web.navigateur_par_defaut()
        return str(d.get("nom") or "").strip()
    except Exception:
        return ""


def commande(t):
    """La phrase à dire, ou None si la demande n'est pas une de celles-ci."""
    s = _simple(t)
    if not s or len(s) > 110 or not re.search(r"\b(?:onglets?|page|favoris?|marque-pages|historique|navigateur|navigation|chargement|zoom|"
                                              r"fenetre|telechargements|site|donnees)\b", s):
        return None
    for motif, codes, dit, delicat in _ACTIONS:
        if motif.fullmatch(s):
            return _envoyer(codes, dit, delicat)
    m = _ONGLET_NOMME.fullmatch(s)
    if m:
        programme = _NOMMES[m.group("nom")]
        if _navigateur_devant() != programme:
            return (f"{_NOMS[programme]} n'est pas au premier plan : dis « ouvre {_NOMS[programme]} », puis redemande-le-moi. " + RIEN)
        return _envoyer((CTRL, 0x54), "d'ouvrir un nouvel onglet", attendu=programme)
    if _PRIVEE.fullmatch(s):
        if _restreint():
            return "Je n'ouvre pas de navigation privée avec ce profil. " + RIEN
        return _envoyer((), "d'ouvrir une fenêtre de navigation privée", prive=True)
    for motif, quoi, entree in _SANS_RACCOURCI:
        if motif.fullmatch(s):
            return (f"Il n'existe pas de raccourci commun à tous les navigateurs pour {quoi} : fais un clic droit sur "
                    f"l'onglet, puis « {entree} ». " + RIEN)
    if _COMPTER.fullmatch(s):
        return "Je ne sais pas compter les onglets ouverts : le navigateur ne me donne pas cette information."
    if _DEFAUT_LIRE.fullmatch(s):
        nom = _defaut()
        return (f"D'après Windows, ton navigateur par défaut est {nom}." if nom
                else "Je n'ai pas pu lire le navigateur par défaut dans Windows.")
    m = _DEFAUT_CHANGER.fullmatch(s)
    if m:
        if _restreint():
            return "Je ne change pas le navigateur par défaut avec ce profil. " + RIEN
        nom = _defaut()
        actuel = f"Ton navigateur par défaut est {nom}. " if nom else ""
        try:
            os.startfile("ms-settings:defaultapps")
        except Exception:
            return (actuel + "Windows ne laisse pas un programme le changer : ouvre Paramètres, Applications, "
                    "Applications par défaut. Je n'ai rien changé.")
        return (actuel + "Windows ne laisse pas un programme le changer : j'ai demandé l'ouverture des Paramètres, page "
                "Applications par défaut. Choisis-y ton navigateur, puis « Définir par défaut ». Je n'ai rien changé.")
    return None
