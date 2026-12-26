"""
JARVIS - un profil par personne du foyer.

Chaque personne a sa propre mémoire (ce que Jarvis a retenu, ses derniers échanges) et ses propres notes.
Le profil principal est celui de la personne qui a installé Jarvis : ses fichiers ne changent pas de place.
Les autres profils sont rangés dans le dossier profils/ (gardé sur ce PC, jamais publié).
Restent communs à tout le foyer : les rappels et minuteurs, la liste de courses, la ville.
Les mails ne se lisent que sur le profil principal (ce sont les siens).

  « Jarvis, crée un profil pour Marie »            (ou « crée un profil enfant pour Léo » : mode enfant d'office)
  « Jarvis, c'est Marie », « je suis Marie », « passe sur le profil de Marie »
  « Jarvis, qui suis-je ? », « quels sont les profils ? »
  « Jarvis, supprime le profil de Marie »          (après confirmation ; ses fichiers sont mis de côté, pas effacés)

Au démarrage, Jarvis est sur le profil principal.
"""

import difflib
import json
import os
import re
import shutil
import time

import jarvis_config
import jarvis_donnees

FICHIER = jarvis_config.chemin("profils.json")
DOSSIER = jarvis_config.chemin("profils")
PRINCIPAL = {"prenom": jarvis_config.PRENOM, "nom": jarvis_config.NOM, "salut": jarvis_config.SALUT}

_choix_manuel = 0.0       # moment où quelqu'un a dit lui-même qui il est (« Jarvis, c'est Marie »)
DUREE_CHOIX_MANUEL = 15 * 60
_auteur_actif = None             # identifiant historique ou identité de mémoire après recréation
_actif = None                    # identifiant du profil en cours (None = profil principal)
_enfant_avant = None             # état du mode enfant avant d'entrer dans un profil enfant
_origine = {}                    # chemins des fichiers du profil principal


def _simple(texte):
    texte = texte.lower().strip()
    for a, b in (("àâä", "a"), ("éèêë", "e"), ("îï", "i"), ("ôö", "o"), ("ùûü", "u"), ("ç", "c")):
        for lettre in a:
            texte = texte.replace(lettre, b)
    return re.sub(r"[^a-z0-9]+", "-", texte).strip("-")


def _lire():
    try:
        donnees = jarvis_donnees.lire_json(FICHIER, signaler=False)
        profils = donnees.get("profils") if isinstance(donnees, dict) else None
        return profils if isinstance(profils, dict) else {}
    except (OSError, ValueError):
        return {}


def _ecrire(profils):
    try:                                          # les autres réglages du fichier sont gardés
        donnees = jarvis_donnees.lire_json(FICHIER, signaler=False)
        if not isinstance(donnees, dict):
            donnees = {}
    except (OSError, ValueError):
        donnees = {}
    donnees["profils"] = profils
    jarvis_donnees.ecrire_json_ou_erreur(FICHIER, donnees, indent=1)


def actif():
    """Identifiant du profil en cours, ou None pour le profil principal."""
    return _actif


def auteur_memoire(ident):
    """Le dossier est réutilisable, l'identité des souvenirs est propre à une personne."""
    if not ident:
        return ""
    if ident == _actif:
        return _auteur_actif or ident
    return _lire().get(ident, {}).get("auteur_memoire", ident)


def profil_enfant_actif():
    """Seul activer() positionne cette sauvegarde, à l'entrée sur un profil enfant."""
    return _actif is not None and _enfant_avant is not None


def prenom_actif():
    if _actif is None:
        return PRINCIPAL["prenom"]
    return _lire().get(_actif, {}).get("prenom", "")


def consigne():
    """Ajoutée aux consignes de Claude quand ce n'est pas le profil principal."""
    if _actif is None:
        return ""
    prenom = prenom_actif()
    return (f" En ce moment, ce n'est pas {PRINCIPAL['nom']} qui te parle mais {prenom}, une autre personne "
            f"de son foyer : adresse-toi à {prenom}. La mémoire ci-dessous est celle du foyer : un souvenir dit à la "
            f"première personne (« ma », « mon », « je ») est celui de {prenom}, sauf s'il commence par « Prénom m'a dit : ».")


def _son(texte):
    """Écriture approchée de la prononciation : « Mat et eau », « ma théo » et « Mathéo » se ressemblent."""
    t = _simple(texte).replace("-", "")
    for a, b in (("eau", "o"), ("au", "o"), ("ou", "u"), ("ph", "f"), ("qu", "k"), ("ch", "x"), ("ck", "k"),
                 ("y", "i"), ("h", ""), ("z", "s"), ("un", "an"), ("en", "an"), ("om", "on"), ("am", "an")):
        t = t.replace(a, b)
    t = re.sub(r"c(?=[ei])", "s", t).replace("c", "k")
    t = re.sub(r"(?<=\w\w)(?:es|e|s|t|x|d)$", "", t)     # finales muettes : « pôles » sonne comme « Paul »
    return re.sub(r"(.)\1+", r"\1", t)


def _trouver(nom):
    """Identifiant du profil dont le prénom ressemble à ce nom ("" = profil principal, None = aucun).
    Tolère les prénoms mal entendus (« Mat et eau », « ma théo » pour « Mathéo »)."""
    nom = re.sub(r"(?i)^([ld])'(?=\w)", r"\1", nom.strip())   # « c'est l'éo » : « Léo »
    cherche = _simple(nom)
    if not cherche:
        return None
    candidats = {ident: _simple(p.get("prenom", "")) for ident, p in _lire().items()}
    if PRINCIPAL["prenom"]:
        candidats[""] = _simple(PRINCIPAL["prenom"])
    if cherche in candidats.values():
        return next(i for i, n in candidats.items() if n == cherche)
    meilleur, note = None, 0.0
    son = _son(nom)
    for ident, n in candidats.items():
        r = max(difflib.SequenceMatcher(None, cherche, n).ratio(),
                difflib.SequenceMatcher(None, son, _son(n)).ratio())
        if r > note:
            meilleur, note = ident, r
    return meilleur if note >= 0.78 else None


_reprise_notee = None             # le profil enfant écrit sur le disque (n° 166)


def _noter_reprise(ident):
    """2.23 (n° 166) : le profil ENFANT en cours est écrit dans profils.json : après une coupure ou une mise à jour, Jarvis y
    revient au lieu de donner à l'enfant le profil (mémoire, notes, rappels) du parent."""
    global _reprise_notee
    try:
        donnees = jarvis_donnees.lire_json(FICHIER, signaler=False)
        if not isinstance(donnees, dict):
            return
        if ident:
            donnees["enfant_en_cours"] = {"profil": ident, "avant": bool(_enfant_avant)}
        else:
            donnees.pop("enfant_en_cours", None)
        jarvis_donnees.ecrire_json_ou_erreur(FICHIER, donnees, indent=1)
        _reprise_notee = ident
    except (OSError, ValueError) as erreur:
        print("Profil enfant (reprise) :", erreur)


def reprendre():
    """Au démarrage : revient sur le profil enfant qui était en cours."""
    global _enfant_avant, _reprise_notee
    donnees = jarvis_donnees.lire_json(FICHIER, signaler=False)
    note = donnees.get("enfant_en_cours") if isinstance(donnees, dict) else None
    ident = note.get("profil") if isinstance(note, dict) else None
    if _actif is not None or not ident or not _lire().get(ident, {}).get("enfant"):
        return None
    _enfant_avant, _reprise_notee = bool(note.get("avant")), ident
    prenom = activer(ident)
    import jarvis_enfant
    jarvis_enfant._regler(True)
    print("(Profil enfant repris au démarrage.)")
    return prenom


def activer(ident):
    """Passe sur un profil (None ou "" = profil principal). Renvoie le prénom."""
    global _actif, _enfant_avant, _auteur_actif
    import jarvis_commandes
    import jarvis_enfant
    import jarvis_extras
    import jarvis_memoire
    ident = ident or None
    profils = _lire()
    if ident is not None and ident not in profils:
        raise KeyError(ident)
    if not _origine:
        _origine.update(memoire=jarvis_memoire.FICHIER, notes=jarvis_commandes.FICHIER_NOTES)
    if ident is None:
        memoire, notes = _origine["memoire"], _origine["notes"]
        prenom = PRINCIPAL["prenom"]
        jarvis_config.PRENOM, jarvis_config.NOM, jarvis_config.SALUT = (PRINCIPAL["prenom"], PRINCIPAL["nom"],
                                                                       PRINCIPAL["salut"])
    else:
        dossier = os.path.join(DOSSIER, ident)
        os.makedirs(dossier, exist_ok=True)
        memoire, notes = os.path.join(dossier, "memoire.json"), os.path.join(dossier, "notes.txt")
        prenom = profils[ident].get("prenom", "")
        jarvis_config.PRENOM, jarvis_config.NOM, jarvis_config.SALUT = prenom, prenom, " " + prenom
    with jarvis_memoire._verrou:                    # la mémoire suit le profil
        jarvis_memoire.FICHIER = memoire
        jarvis_memoire._donnees = None
        jarvis_memoire._non_transmis.clear()
        jarvis_memoire._retires.clear()
        jarvis_memoire._retires_recents.clear()
    jarvis_commandes.FICHIER_NOTES = notes
    # Profil enfant : le mode enfant s'active tout seul, et revient à son état d'avant en quittant le profil
    enfant = ident is not None and bool(profils[ident].get("enfant"))
    if enfant and _enfant_avant is None:
        _enfant_avant = jarvis_enfant.actif()
        jarvis_enfant._regler(True)
    elif not enfant and _enfant_avant is not None:
        jarvis_enfant._regler(_enfant_avant)
        _enfant_avant = None
    if (enfant or _reprise_notee) and not (enfant and _reprise_notee == ident):
        _noter_reprise(ident if enfant else None)
    changement = ident != _actif
    if changement:
        import jarvis_contexte
        jarvis_contexte.invalider_choix()
    _actif = ident
    _auteur_actif = profils[ident].get("auteur_memoire", ident) if ident else None
    try:                                             # heures calmes : propres a chaque profil
        import jarvis_reglages_ui
        jarvis_reglages_ui.appliquer_nuit_profil()
    except Exception as erreur:
        print("Heures calmes du profil :", erreur)
    try:                                       # 1.85 : le reglage des routines programmees est celui de CE profil
        import jarvis_routines_prog
        import jarvis_veille
        jarvis_routines_prog.actualiser_affichage()
        jarvis_veille.actualiser_affichage()
    except Exception:
        pass
    try:                                       # 1.85 : le coffre Obsidian du profil, en tache de fond
        import threading, jarvis_obsidian_auto
        threading.Thread(target=jarvis_obsidian_auto.profil_change, daemon=True).start()
    except Exception:
        pass
    try:                                             # coucher, devoirs : propres au profil qu'on quitte
        import jarvis_famille
        jarvis_famille.profil_change(ident)
    except Exception as erreur:
        print("Profil :", erreur)
    if changement:
        jarvis_extras.redemarrer_claude = True      # nouvelle conversation, avec la mémoire de cette personne
    return prenom


def _creer(prenom, enfant):
    if _refus_gestion():
        return None
    profils = _lire()
    ident = _simple(prenom)
    if not ident:
        return None
    if ident not in profils:
        if not profils:
            __import__("jarvis_commandes").rappels_au_principal()      # 2.23 (n° 269) : avant, plus personne ne pouvait les annuler
        profils[ident] = {"prenom": prenom, "enfant": bool(enfant), "cree": time.strftime("%Y-%m-%d")}
        archives = os.path.join(DOSSIER, "_supprimes")
        if os.path.isdir(archives) and any(
                re.fullmatch(re.escape(ident) + r"-\d{8}-\d{6}(?:-\d+)?", item)
                for item in os.listdir(archives)):
            import uuid
            profils[ident]["auteur_memoire"] = ident + ":" + uuid.uuid4().hex
        _ecrire(profils)
        os.makedirs(os.path.join(DOSSIER, ident), exist_ok=True)
    return ident


def _refus_gestion():
    # Vérifier aussi au moment d'exécuter une confirmation différée.
    if profil_enfant_actif():
        return "Un profil enfant ne peut pas ajouter ni supprimer de profils."
    import jarvis_extras
    if jarvis_extras.invite():
        return "Les profils du foyer sont privés en mode invité."
    return None


def _supprimer(ident):
    refus = _refus_gestion()
    if refus:
        return refus
    profils = _lire()
    prenom = profils.get(ident, {}).get("prenom", "")
    if not prenom or ident != _simple(prenom):
        return "Je ne retrouve pas ce profil. Je n’ai rien supprimé."
    # Les anciens rappels identifient le destinataire par son prénom.
    # Les conserver avec le profil retiré, jamais avec un futur homonyme.
    import jarvis_commandes as commandes
    try:
        if _actif == ident:
            activer(None)
        with commandes._verrou_rappels:
            avant = commandes._lire_rappels(strict=True)
            prives, restants = [], []
            for rappel in avant:
                if not isinstance(rappel, dict):
                    raise ValueError("rappel illisible")
                (prives if rappel.get("pour") == prenom and not rappel.get("foyer")
                 else restants).append(rappel)
            if prives:
                import uuid
                dossier = os.path.join(DOSSIER, ident)
                os.makedirs(dossier, exist_ok=True)
                archive = os.path.join(dossier, "rappels_prives_" + uuid.uuid4().hex + ".json")
                with open(archive, "x", encoding="utf-8") as sortie:
                    json.dump(prives, sortie, ensure_ascii=False, indent=1)
                    sortie.flush()
                    os.fsync(sortie.fileno())
                commandes._ecrire_rappels(restants)
            auteur_retire = profils.pop(ident).get("auteur_memoire") or ident
            try:
                _ecrire(profils)
            except Exception:
                if prives:
                    commandes._ecrire_rappels(avant)
                raise
    except (OSError, ValueError):
        return "Je n’ai pas pu terminer la suppression du profil. Vérifie ses rappels avant de réessayer."
    try:
        import jarvis_liaison
        if jarvis_liaison.ACTIF:
            jarvis_liaison.profil_supprime(auteur_retire)
    except Exception as erreur:
        print("Profils (retrait Discord non enregistré) :", type(erreur).__name__)
    try:                                            # sa boîte mail et son agenda ne restent pas dans le coffre de Windows
        import jarvis_agenda
        import jarvis_coffre
        import jarvis_mails
        for nom in (jarvis_mails.cible(jarvis_mails.CIBLE, ident), jarvis_mails.cible(jarvis_mails.CIBLE_REGLAGES, ident),
                    jarvis_agenda.cible(ident)):
            jarvis_coffre.retirer(nom)
    except Exception as erreur:
        print("Profils (comptes du profil supprimé) :", erreur)
    try:                                            # 2.19 : son association Home Assistant (adresse et jeton chiffrés) non plus
        import jarvis_maison
        jarvis_maison.oublier(ident)
    except Exception as erreur:
        print("Profils (maison du profil supprimé) :", type(erreur).__name__)
    dossier = os.path.join(DOSSIER, ident)
    try:                                            # 2.17 : ses tournures apprises partent avec ses fichiers (sinon un
        import jarvis_apprentissage                 # nouveau profil du même prénom en héritait)
        appris = jarvis_apprentissage.retirer_profil(ident)
        if appris.get("appris") or appris.get("candidats"):
            os.makedirs(dossier, exist_ok=True)
            with open(os.path.join(dossier, "apprentissage_du_profil.json"), "w", encoding="utf-8") as f:
                json.dump(appris, f, ensure_ascii=False, indent=1)
    except Exception as erreur:
        print("Profils (apprentissage du profil supprimé) :", erreur)
    if os.path.isdir(dossier):                      # les fichiers sont mis de côté, jamais effacés
        cote = os.path.join(DOSSIER, "_supprimes")
        os.makedirs(cote, exist_ok=True)
        destination = os.path.join(cote, ident + "-" + time.strftime("%Y%m%d-%H%M%S"))
        chemin, numero = destination, 0
        while os.path.exists(chemin):
            numero += 1
            chemin = f"{destination}-{numero}"
        shutil.move(dossier, chemin)
    return f"Le profil de {prenom} est supprimé."


def _prenom_propre(nom):
    nom = re.sub(r"\b(s'il te pla[iî]t|stp|merci|jarvis)\b", "", nom).strip(" .!?,;:«»\"'")
    nom = re.sub(r"(?i)^([ld])'(?=\w)", r"\1", nom)     # « l'éo » : c'est « Léo » mal découpé
    return " ".join(m.capitalize() for m in nom.split())


_CREER = re.compile(r"\b(?:cr[ée]e|cr[ée]er|cr[ée]es|ajoute|ajouter|fais|nouveau)\b.*?\bprofil\b(?P<enfant> enfant)?"
                    r"\s+(?:pour |de |d'|au nom de |nomm[ée] |qui s'appelle |appel[ée] )+(?P<nom>[\w\-' ]+)")
_CHANGER = re.compile(r"\b(?:passe|passer|repasse|repasser|repas|reviens|retourne|mets|va|bascule|change|prends|utilise|"
                      r"active)\b.*?\bprofil\b"
                      r"(?:\s+(?:de |d'|pour |à |a ))?\s*(?P<nom>[\w\- ]*)")
_CEST = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:non|mais non|ah|euh|eh|oui|attends)\W+(?:jarvis\W+)?)?"
                   r"(?:(?:bonjour|salut|coucou|bonsoir)\W+(?:jarvis\W+)?)?"
                   r"(?:c'est moi|moi c'est|c'est|c'é|cet|ces|ses|je suis|ici)\s*(?P<nom>[\w\-']+(?: [\w\-]+){0,2})\W*$")
# 1.77 (rapports du 29/11/2026) : « Jarvis, c'est Catia. Normalement je dis Jarvis, c'est Catia mais plus fort ! » :
# le prénom connu après « Jarvis, c'est » suffit, même entouré de quelques mots de la personne qui insiste.
_CEST_ENTOURE = re.compile(r"^\W*(?:(?:[\w']+\W+){0,8}?)jarvis\W+c'est\s+(?P<nom>[\w\-']+)"
                           r"(?:\W+(?:mais\W+|et\W+)?(?:plus (?:fort|doucement|lentement|vite)|s'il (?:te|vous) pla[iî]t|merci))?\W*$")
# « peux-tu créer d'autres profils ? », « on peut ajouter un autre profil ? », « combien de profils je peux avoir ? »
_QUESTION_PROFILS = re.compile(r"\b(?:peux|peut|pouvez|puis|pourrais|pourriez)\b.*\b(?:cr[ée]+r?|ajouter|faire|avoir|mettre)\b.*"
                               r"\b(?:d'autres|plusieurs|plus de|un autre|une autre|autres|nouveaux?) profils?\b"
                               r"|\bcombien de profils\b|\bautant de profils\b")
_SUPPRIMER = re.compile(r"\b(?:su+p+rime[rs]?|efface|effacer|enl[eè]ve|retire)\b.*?\bprofil\b"
                        r"\s+(?:de |d'|pour )?(?P<nom>[\w\- ]+)")


def _noms():
    noms = [p.get("prenom", "") for p in _lire().values()]
    return ([PRINCIPAL["prenom"]] if PRINCIPAL["prenom"] else []) + noms


def commande(t, demander_confirmation):
    """Renvoie la phrase à dire, ou None si la demande ne concerne pas les profils."""
    t = t.replace("’", "'").lower()
    # 1.78 : « pas sur le profil de Paul » = « passe sur le profil de Paul » mal entendu (seulement en début de phrase)
    t = re.sub(r"^(\W*(?:jarvis\W+)?)(?:pas|pass|passes|pace|paces)(?=\s+sur\s+(?:le|mon|ton)\s+profil)", r"\1passe", t)
    import jarvis_extras
    identite = re.search(r"^\W*(?:jarvis\W+)?(?:qui suis[- ]je|tu sais qui je suis|à qui (?:tu parles|parles[- ]tu)|"
                 r"tu parles à qui|c'est qui qui te parle)\W*$", t)
    if jarvis_extras.invite():
        if identite:
            return "Le mode invité est actif. Je ne peux pas identifier la personne qui me parle."
        # Ne pas chercher les prénoms du foyer, même pour une présentation spontanée.
        if re.search(r"\bprofils?\b", t):
            return "Les profils du foyer sont privés en mode invité."
        return None
    # Une personne du foyer peut avoir un profil adulte ou enfant. Ne pas choisir à sa place.
    if re.fullmatch(r"(?:jarvis[ ,]+)?(?:r?ajoute[rz]?) (?:[\w'-]+ ){1,4}"
                    r"(?:comme membre (?:du foyer|de la famille)|au foyer|[àa] la famille|dans (?:le foyer|la famille))\W*", t):
        refus = _refus_gestion()
        if refus:
            return refus
        return ("Pour ajouter une personne au foyer, il faut préciser le type de profil. "
                "Par exemple, « crée un profil pour Camille » ou « crée un profil enfant pour Camille ».")
    parle_de_profil = re.search(r"\bprofils?\b", t)
    if parle_de_profil:
        if _SUPPRIMER.search(t) or _CREER.search(t):
            refus = _refus_gestion()
            if refus:
                return refus
        m = _SUPPRIMER.search(t)
        if m:
            ident = _trouver(m.group("nom"))
            if ident == "":
                return "Le profil principal ne peut pas être supprimé."
            if ident is None:
                return f"Je ne connais pas de profil au nom de {_prenom_propre(m.group('nom'))}."
            prenom = _lire()[ident].get("prenom", "")
            demander_confirmation(lambda: _supprimer(ident))
            return f"Tu veux vraiment supprimer le profil de {prenom} ? Dis oui pour confirmer."
        m = _CREER.search(t)
        if m:
            prenom = _prenom_propre(m.group("nom"))
            if not prenom or len(prenom.split()) > 3 or len(prenom.replace(" ", "")) < 2:
                return "Dis-moi le prénom : par exemple, crée un profil pour Marie."
            deja = _trouver(prenom)
            if deja is not None:
                return f"Il y a déjà un profil pour {prenom}. Pour l'utiliser, dis : Jarvis, c'est {prenom}."
            ident = _creer(prenom, bool(m.group("enfant")) or bool(re.search(r"\benfants?\b", t)))
            if ident is None:
                return "Je n'ai pas compris le prénom. Dis par exemple : crée un profil pour Marie."
            enfant = " enfant" if _lire()[ident].get("enfant") else ""
            return (f"Le profil{enfant} de {prenom} est créé, avec sa propre mémoire. "
                    f"Pour l'utiliser, dis : Jarvis, c'est {prenom}.")
        if _QUESTION_PROFILS.search(t) and not re.search(r"\bpour\s+\w", t):
            return ("Oui, tu peux en créer autant que tu veux, un par personne, chacun avec sa propre mémoire. "
                    "Dis par exemple : crée un profil pour Marie. Et pour un enfant : crée un profil enfant pour Léo.")
        if (re.search(r"\bmon (?:propre )?profil\b", t) and not _CREER.search(t)
                and not re.search(r"\b(?:quel|quels|quelle|c'est quoi|combien|liste)\b", t)):
            noms = [n for n in _noms() if n]
            exemple = noms[0] if noms else "Marie"
            return (f"Je ne sais pas qui parle. Dis-moi qui tu es : Jarvis, c'est suivi de ton prénom, par exemple Jarvis, c'est {exemple}. "
                    "Pour le profil principal, dis : passe sur le profil principal.")
        if re.search(r"\b(quels?|liste|combien|montre|dis-moi)\b.*\bprofils\b|\bprofils\b.*\b(existent|disponibles)\b", t):
            noms = _noms()
            if noms and not PRINCIPAL["prenom"]:
                noms = ["principal"] + noms
            if len(noms) <= 1:
                return "Il n'y a que le profil principal. Pour en ajouter un, dis : crée un profil pour Marie."
            return "Les profils sont : " + ", ".join(noms[:-1]) + " et " + noms[-1] + "."
        if re.search(r"\b(quel|sur quel|c'est quel)\b.*\bprofil\b", t):
            return _qui()
        m = _CHANGER.search(t)
        if m:
            nom = m.group("nom").strip()
            if re.search(r"\bprincipal\b", t):
                return _passer("")
            if not nom:
                noms = _noms()
                return ("Sur quel profil ? " + ", ".join(noms) + "." if len(noms) > 1
                        else "Il n'y a que le profil principal pour l'instant.")
            ident = _trouver(nom)
            if ident is None:
                return f"Je ne connais pas de profil au nom de {_prenom_propre(nom)}."
            return _passer(ident)
        return None
    if identite:
        return _qui()
    m = _CEST.match(t) or _CEST_ENTOURE.match(t)
    if m:                                            # « c'est Marie » : seulement pour un prénom connu
        ident = _trouver(m.group("nom"))
        if ident is not None:
            return _passer(ident, voix_confirmee=True)
    return None


def _qui():
    prenom = prenom_actif()
    if not prenom:
        return "Je suis sur le profil principal."
    return f"Je parle avec {prenom}." if _actif is not None else f"Je parle avec {prenom}, sur le profil principal."


def choix_recent():
    """Vrai pendant 15 minutes après « Jarvis, c'est … » : la voix ne fait alors pas changer de profil."""
    return time.time() - _choix_manuel < DUREE_CHOIX_MANUEL


def _passer(ident, voix_confirmee=False):
    """voix_confirmee : seulement pour « c'est Marie » (la personne dit qui ELLE est). « Passe sur le profil
    de Marie » peut être dit par quelqu'un d'autre : sa voix ne doit jamais aller dans l'empreinte de Marie."""
    global _choix_manuel
    _choix_manuel = time.time()
    if (ident or None) == _actif:
        prenom = prenom_actif()
        return f"Je suis déjà sur le profil de {prenom}." if prenom else "Je suis déjà sur le profil principal."
    quitte_enfant = profil_enfant_actif()
    prenom = activer(ident)
    try:                                             # sa voix vient d'être entendue : l'empreinte s'affine
        import jarvis_locuteur
        if voix_confirmee:
            jarvis_locuteur.confirmer(ident)
        else:
            jarvis_locuteur.oublier_confirmable()
    except Exception as erreur:
        print("Empreinte de voix :", erreur)
    enfant = ident and _lire().get(ident, {}).get("enfant")
    fin = "Attention, le mode enfant est terminé. " if quitte_enfant and not enfant else ""      # 2.23 (n° 132) : un parent l'entend
    if not prenom:
        return fin + "Je passe sur le profil principal."
    attente = ""
    try:                                             # 2.23 : un message laissé pour cette personne se dit maintenant, pas à la demande d'après
        import jarvis_foyer
        attente = jarvis_foyer.messages_en_attente(ident).strip() if ident else ""
    except Exception as erreur:
        print("Messages :", type(erreur).__name__, erreur)
    return fin + f"Bonjour {prenom} ! Je passe sur ton profil" + (", en mode enfant." if enfant else ".") + (" " + attente if attente else "")


def refus(t):
    """Les mails sont ceux du profil principal."""
    if _actif is not None and re.search(r"\b(mails?|e-mails?|courriels?)\b", t):
        qui = PRINCIPAL["prenom"] or "la personne du profil principal"
        return f"Les mails sont ceux de {qui} : je ne les lis que sur son profil."
    return None
