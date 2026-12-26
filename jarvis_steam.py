# -*- coding: utf-8 -*-
"""2.23 (n° 385) : les jeux Steam. Installer, mettre à jour, désinstaller, vérifier un jeu.

Règles : le jeu et l'action sont nommés, puis Jarvis attend un « oui » avant CHAQUE opération ; rien avec un profil
enfant ou invité ; jamais d'achat ; Jarvis dit ce qu'il a demandé à Steam, jamais que c'est fait (il ne le voit pas).
Steam reçoit seulement ses propres adresses (steam://install, uninstall, nav) suivies d'un numéro de jeu.
"""
import json
import os
import re
import urllib.parse
import urllib.request

_JEU = r"(?:(?:le |mon |ce )?jeu(?: video)? )?"
_SUR = r"(?:(?:sur|dans|avec|via|depuis|par|de) (?:mon compte |ma bibliotheque |l'application |le logiciel )?steam)"
_DEBUT = (r"(?:jarvis[ ,]+)?(?:(?:est-ce que )?(?:tu peux|peux-tu|tu pourrais|pourrais-tu|vous pouvez|pouvez-vous) (?:me |m')?|(?:je (?:veux|voudrais)|j'aimerais) (?:que tu )?)?")
_INSTALLER = r"(?:re)?(?:installe[rsz]?|telecharge[rsz]?)(?:-moi| moi)?"
_RETIRER = r"(?:desinstalle[rsz]?|supprime[rsz]?|enleve[rsz]?|retire[rsz]?)(?:-moi| moi)?"
_MAJ = r"(?:met(?:s|tre|tez)?(?:-moi)? a jour|actualise[rsz]?)"
_FIN = r"(?: (?:s'il te plait|s'il vous plait|stp|merci|(?<!pas )maintenant))?\W*$"
_AVEC = re.compile(rf"^\W*{_DEBUT}(?:(?P<i>{_INSTALLER})|(?P<d>{_RETIRER})|(?P<m>{_MAJ})) {_JEU}(?P<nom>.+?) {_SUR}{_FIN}")
_SANS = re.compile(rf"^\W*{_DEBUT}(?:(?P<d>{_RETIRER})|(?P<m>{_MAJ})) {_JEU}(?P<nom>.+?){_FIN}")
_PAS_UN_JEU = re.compile(r"^(?:tous? |toutes? )?(?:mes |les |des |un |une |ma |mon |le |la )?(?:jeux?|jarvis|steam|bibliotheque|windows|pc|ordinateur|tout|toi|pilotes?|pare-feu)$")
REFUS = "Je n'installe, ne mets à jour et ne désinstalle aucun jeu avec ce profil."


def cle(titre):
    import jarvis_commandes
    return jarvis_commandes._cle_titre_jeu(titre)


def numero(cible):
    m = re.fullmatch(r"steam://(?:rungameid|run)/([1-9][0-9]{0,9})/?", str(cible or "").strip(), re.I)
    return m[1] if m else None


def raccourci_steam(chemin):
    """Le numéro du jeu quand un raccourci du menu Démarrer ou du Bureau lance un jeu Steam, sinon None."""
    if not str(chemin).lower().endswith(".url"):
        return numero(chemin)
    try:
        with open(chemin, encoding="utf-8", errors="replace") as f:
            m = re.search(r"(?im)^URL=(\S+)", f.read(8192))
        return numero(m[1]) if m else None
    except OSError:
        return None


def _permis():
    import jarvis_enfant
    import jarvis_extras
    return not (jarvis_enfant.actif() or jarvis_extras.invite())


def avec_accord(action):
    """L'action seulement si le même profil est encore là au moment du « oui »."""
    import jarvis_permissions
    session = jarvis_permissions.session_historique()

    def faire():
        if not _permis() or session != jarvis_permissions.session_historique():
            return "Le profil a changé : je ne fais rien."
        try:
            return action()
        except OSError:
            return "Je n'ai pas pu transmettre la demande à Steam. Je n'ai rien fait."
    return faire


def _magasin(nom):
    """(titre, numéro, titre identique ?) dans le catalogue public de Steam, ou None. Seul le nom du jeu part."""
    adresse = "https://store.steampowered.com/api/storesearch/?" + urllib.parse.urlencode({"term": nom[:80], "l": "french", "cc": "FR"})
    with urllib.request.urlopen(urllib.request.Request(adresse, headers={"User-Agent": "Mozilla/5.0"}), timeout=6) as reponse:
        trouves = json.loads(reponse.read(400000).decode("utf-8", "replace")).get("items") or []
    trouves = [(str(x.get("name") or ""), str(x.get("id") or "")) for x in trouves if x.get("type", "app") == "app"]
    trouves = [x for x in trouves if x[0] and re.fullmatch(r"[1-9][0-9]{0,9}", x[1])]
    if not trouves:
        return None
    pareil = [x for x in trouves if cle(x[0]) == cle(nom)]
    return (*(pareil or trouves)[0], bool(pareil))


def _installe(nom):
    import jarvis_commandes
    return [(titre, numero(cible)) for titre, cible in jarvis_commandes._jeux_steam(nom) if numero(cible)]


def _steam_present():
    import jarvis_commandes
    try:
        return bool(jarvis_commandes._dossier_steam())
    except (OSError, ImportError):
        return False


def repondre(phrase, invite=False, enfant=False):
    """("dire", texte), ("demander", action, question) ou None quand ce n'est pas un jeu Steam."""
    import jarvis_commandes
    t = " ".join(jarvis_commandes._sans_accents(str(phrase or "").lower()).replace("’", "'").split())
    if len(t) > 160:
        return None
    m, nomme = _AVEC.match(t), True
    if not m:
        m, nomme = _SANS.match(t), False
    if not m:
        return None
    nom = m["nom"].strip(" .,!?«»\"")
    if len(nom) < 2 or _PAS_UN_JEU.match(nom):
        return None
    quoi = "i" if nomme and m.groupdict().get("i") else "d" if m["d"] else "m"
    if invite or enfant:
        return ("dire", REFUS) if nomme else None
    if not _steam_present():
        return ("dire", "Je ne trouve pas Steam sur ce PC. Je n'ai rien fait.") if nomme else None
    ici = _installe(nom)
    if not nomme and not ici:
        return None                                   # « désinstalle 7-Zip » : pas un jeu Steam, la suite s'en occupe
    if len(ici) > 1:
        return ("dire", "Plusieurs jeux portent ce nom dans Steam. Donne-moi le titre complet.")
    if quoi == "i":
        if ici:
            return ("dire", f"{ici[0][0]} est déjà installé dans Steam. Pour jouer, dis « lance {ici[0][0]} ».")
        return _installer(nom)
    if not ici:
        return ("dire", f"Je ne trouve pas « {nom} » parmi les jeux Steam installés sur ce PC. Quel est son titre exact ?")
    titre, ident = ici[0]
    if quoi == "d":
        def retirer():
            os.startfile("steam://uninstall/" + ident)
            return f"J'ai demandé à Steam de désinstaller {titre}. Steam te demande de confirmer dans sa fenêtre."
        return ("demander", avec_accord(retirer), f"Je demande à Steam de désinstaller {titre} ? Dis oui pour confirmer, non pour annuler.")

    def maj():
        os.startfile("steam://nav/games/details/" + ident)
        return (f"J'ai ouvert la page de {titre} dans Steam. Si une mise à jour existe, un bouton « Mettre à jour » "
                "remplace « Jouer » : clique dessus. Je ne peux pas la lancer à ta place.")
    return ("demander", avec_accord(maj), f"J'ouvre la page de {titre} dans Steam pour le mettre à jour ? Dis oui pour confirmer, non pour annuler.")


def _installer(nom):
    try:
        trouve = _magasin(nom)
    except Exception as erreur:
        print("Steam (catalogue) :", type(erreur).__name__)

        def bibliotheque():
            os.startfile("steam://nav/games")
            return f"J'ai ouvert ta bibliothèque Steam. Choisis « {nom} », puis clique sur Installer."
        return ("demander", avec_accord(bibliotheque), "Je n'arrive pas à consulter le catalogue de Steam. J'ouvre ta bibliothèque pour que tu l'installes de là ? Dis oui ou non.")
    if not trouve:
        return ("dire", f"Je ne trouve pas « {nom} » dans le catalogue de Steam. Quel est son titre exact ?")
    titre, ident, pareil = trouve

    def installer():
        os.startfile("steam://install/" + ident)
        return (f"J'ai demandé à Steam d'installer {titre}. Suis sa fenêtre pour choisir l'emplacement. "
                "Si le jeu n'est pas dans ta bibliothèque, Steam ne l'installera pas : je n'achète rien.")
    debut = f"Je demande à Steam d'installer {titre} ?" if pareil else f"Le plus proche dans Steam est « {titre} ». Je demande à Steam de l'installer ?"
    return ("demander", avec_accord(installer), debut + " Dis oui pour confirmer, non pour annuler.")


def proposer_lancement(titre, action):
    """« lance Hades » : la question, puis le jeu seulement après un « oui »."""
    import jarvis_commandes
    jarvis_commandes.demander_confirmation(avec_accord(action))
    return f"Je lance {titre} avec Steam ? Dis oui pour confirmer, non pour annuler."
