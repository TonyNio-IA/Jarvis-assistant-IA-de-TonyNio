# -*- coding: utf-8 -*-
"""Jarvis 2.18 : compréhension locale de demandes qui partaient à l'IA ou étaient mal comprises.

Chaque demande est ramenée à une commande que Jarvis connaît déjà (comme jarvis_demandes185 et jarvis_demandes207) ;
rien de nouveau n'est fait sur le PC, sauf la fermeture des programmes, qui exige un « oui ».

- « je cherche pour les années 80 et non 50 »  -> précision demandée si le sujet musical est implicite (jarvis_nature ne
  l'abandonne plus : « je cherche » est une demande, pas une personne qui fait l'action elle-même)
- « ferme les programmes en cours d'utilisation », « ferme tout ce qui est ouvert »
                                              -> la liste est dite, rien n'est fermé sans un « oui » ; la fermeture est
                                                 normale (les programmes peuvent proposer d'enregistrer) ; Jarvis, les
                                                 consoles et l'explorateur Windows ne sont jamais touchés
- « ouvre ton application »                   -> ses réglages (c'est sa fenêtre)
- « page précédente »                         -> retour du navigateur, seulement si un navigateur est devant
- « micro » (seul)                            -> l'état du micro
- « température », « quelle température fait-il » -> la météo (la température du processeur reste « analyse mon pc »)
"""
import re
import threading
import time

_local = threading.local()

_POLI = r"(?:(?:jarvis|s'il te pla[iî]t|s'il vous pla[iî]t|stp|svp|merci)\W+)*"
_FIN = r"(?:\W+(?:jarvis|s'il te pla[iî]t|s'il vous pla[iî]t|stp|svp|merci))*\W*$"
_PEUX = r"(?:(?:est-ce que |est ce que )?(?:tu |vous )?(?:peux|peut|pouvez|pourrais|pourriez)[- ](?:tu |vous )?)?"


def _tu(a, b):
    try:
        import jarvis_caractere
        return b if jarvis_caractere.vouvoie() else a
    except Exception:
        return a


def _relance(relancer, phrase):
    """Fait traiter la phrase connue par les commandes habituelles, sans repasser ici."""
    if relancer is None:
        return None
    _local.profondeur = getattr(_local, "profondeur", 0) + 1
    try:
        return relancer(phrase)
    finally:
        _local.profondeur -= 1


# ---------------------------------------------------------------- « je cherche pour les années 80 et non 50 »
_ANNEES = r"(?:les )?ann[ée]es? (?:19)?(?P<{}>\d0)s?"
_DECENNIE = re.compile(
    r"^" + _POLI + r"(?:je (?:cherche|recherche|veux|voudrais|souhaite)|j'aimerais|cherche(?:-moi)?)\s+"
    r"(?:plut[ôo]t |bien )?(?:pour |de la musique (?:de |des )?|la musique (?:de |des )?|du son (?:de |des )?)?"
    + _ANNEES.format("bonne") +
    r"(?:\s*,?\s*(?:et |mais )?(?:non|pas|plus|ni)\s+(?:pour |de |des )?(?:" + _ANNEES.format("mauvaise") + r"|(?:19)?(?P<mauvaise2>\d0)s?))?"
    + _FIN)


def _decennie(t, relancer):
    m = _DECENNIE.match(t)
    if not m:
        return None
    bonne = m.group("bonne")
    mauvaise = m.group("mauvaise") or m.group("mauvaise2")
    debut = (f"D'accord, les années {bonne} et pas les années {mauvaise}. " if mauvaise and mauvaise != bonne
             else f"D'accord, les années {bonne}. ")
    if not re.search(r"\b(?:musique|du son)\b", t):
        return debut + _tu(f"Si tu parles de musique, dis « mets de la musique des années {bonne} ».",
                           f"Si vous parlez de musique, dites « mets de la musique des années {bonne} ».")
    reponse = _relance(relancer, f"mets de la musique années {bonne}")
    if reponse:
        return debut + str(reponse)
    return debut + _tu(f"Dis : mets de la musique des années {bonne}, et je la lance.",
                       f"Dites : mets de la musique des années {bonne}, et je la lance.")


# ---------------------------------------------------------------- fermer les programmes en cours d'utilisation
_FERMER_EN_COURS = re.compile(
    r"^" + _POLI + _PEUX + r"(?:ferme|fermes|fermez|fermer|quitte|quittes|quittez|quitter)(?:[- ]moi)?\s+"
    r"(?:(?:tous|toutes) (?:les |mes |ces )?|(?:les |mes |ces )|tout ce qui (?:est|reste) )"
    r"(?:(?:programmes?|applications?|applis?|logiciels?|fen[êe]tres?)\s+)?"
    r"(?:(?:qui (?:sont |restent |tournent )?|actuellement |en ce moment )*)"
    r"(?:en cours(?: d'utilisation| d'ex[ée]cution| de fonctionnement)?|ouverte?s?|ouverts|actifs?|en utilisation|"
    r"utilis[ée]e?s?|qui tournent|lanc[ée]e?s?|ouvert)(?: (?:sur (?:le |mon |ce )?(?:pc|ordinateur|ordi)|maintenant|en ce moment))?"
    + _FIN)
_FERMER_TOUT = re.compile(r"^" + _POLI + _PEUX + r"(?:ferme|fermes|fermez|fermer)(?:[- ]moi)? "
                            r"(?:tout(?: maintenant)?|ce qui tourne|toutes les (?:penettes|planettes|fenettes|ven[êe]tres)|(?:tous les sites[, ]+(?:et )?)?toutes les applications"
                            r"(?: et les fen[êe]tres)?(?: en fait)?)" + _FIN)

# jamais touchés : Jarvis lui-même (déjà exclu par jarvis_fenetres), l'explorateur Windows, les consoles (un script y tourne)
_PROTEGES = {"explorer", "python", "pythonw", "jarvis", "cmd", "powershell", "pwsh", "windowsterminal", "conhost",
             "searchhost", "startmenuexperiencehost", "shellexperiencehost", "textinputhost", "lockapp", "taskmgr"}
_MAX_NOMS = 8


def _restreint():
    try:
        import jarvis_enfant
        import jarvis_extras
        return bool(jarvis_enfant.actif() or jarvis_extras.invite())
    except Exception:
        return True


def _fenetres():
    import jarvis_fenetres
    return jarvis_fenetres.fenetres()


def _fermer_fenetre(hwnd):
    import jarvis_fenetres
    jarvis_fenetres.fermer(hwnd)          # fermeture normale : le programme peut proposer d'enregistrer


def _a_fermer():
    """[(hwnd, programme)] : les fenêtres ouvertes qui peuvent être fermées, un seul programme dit une fois."""
    sortie = []
    for hwnd, _titre, programme in _fenetres():
        nom = (programme or "").strip().lower()
        if not nom or nom in _PROTEGES:
            continue
        sortie.append((hwnd, nom))
    return sortie


def _nom_lisible(hwnd, programme):
    """2.23 (n° 17) : « le Bloc-notes », « Paint », et le vrai nom d'une application du Store (« Applicationframehost »)."""
    if programme == "applicationframehost":
        try:
            import jarvis_fenetres
            nom = jarvis_fenetres.nom_court(hwnd)
            return "une application Windows" if nom == "la fenêtre" else nom
        except Exception:
            return "une application Windows"
    try:
        import jarvis_sante_pc
        return jarvis_sante_pc._nom_programme(programme)
    except Exception:
        return programme[:1].upper() + programme[1:]


def _noms_dits(liste):
    noms = []
    for h, nom in liste:
        joli = _nom_lisible(h, nom)
        if joli not in noms:
            noms.append(joli)
    if len(noms) > _MAX_NOMS:
        return ", ".join(noms[:_MAX_NOMS]) + f" et {len(noms) - _MAX_NOMS} autre" + ("s" if len(noms) - _MAX_NOMS > 1 else "")
    return ", ".join(noms[:-1]) + " et " + noms[-1] if len(noms) > 1 else (noms[0] if noms else "")


def _fermeture_confirmee(avant, attente=1.5):
    """Exécutée seulement après le « oui » : ferme les fenêtres de la liste qui sont toujours là, au même programme."""
    if _restreint():
        return "Je n’ai rien fermé. Ce profil ne permet pas cette action."
    try:
        encore = dict(_a_fermer())
    except Exception:
        return "Je ne peux plus vérifier les fenêtres. Je n’ai rien fermé."
    cibles = [(h, nom) for h, nom in avant if encore.get(h) == nom]
    if not cibles:
        return "Ces programmes sont déjà fermés. Je n'ai rien fait de plus."
    for h, _nom in cibles:
        try:
            _fermer_fenetre(h)
        except Exception as erreur:
            print("Fermer les programmes :", type(erreur).__name__, erreur)
    time.sleep(attente)
    try:
        restant = set(_a_fermer())
        restent = [c for c in cibles if c in restant]
    except Exception:
        return "Fermeture demandée. Je ne peux pas vérifier les fenêtres restantes."
    if not restent:
        return f"C'est fait : {len(cibles)} fenêtre" + ("s" if len(cibles) > 1 else "") + " fermée" + ("s" if len(cibles) > 1 else "") + "."
    return (f"J'ai demandé la fermeture de {len(cibles)} fenêtre" + ("s" if len(cibles) > 1 else "") + ". "
            + _tu("Il en reste d'ouvertes : ", "Il en reste d'ouvertes : ") + _noms_dits(restent) + ". "
            + _tu("Elles attendent sans doute ta réponse (enregistrer ton travail ?). Je n'ai rien forcé.",
                  "Elles attendent sans doute votre réponse (enregistrer votre travail ?). Je n'ai rien forcé."))


def _fermer_en_cours(demander_confirmation, garder=()):
    """garder (2.22) : les fenêtres à ne pas fermer (« ferme tout sauf Roblox »), dites dans la question."""
    if _restreint():
        try:
            import jarvis_extras, jarvis_enfant
            if jarvis_extras.invite():
                return "Je ne ferme pas les programmes en mode invité."
            if not jarvis_enfant.actif():
                return "Je n’ai pas pu vérifier les autorisations. Je n’ai rien fermé."
        except Exception:
            return "Je n’ai pas pu vérifier les autorisations. Je n’ai rien fermé."
        return _tu("Je ne ferme pas les programmes dans ce mode : demande à un adulte.",
                   "Je ne ferme pas les programmes dans ce mode : demandez à un adulte.")
    try:
        toutes = _a_fermer()
        liste = [x for x in toutes if x[0] not in garder]
        gardees = [x for x in toutes if x[0] in garder]
    except Exception as erreur:
        print("Fermer les programmes :", type(erreur).__name__, erreur)
        return "Je n'arrive pas à voir les programmes ouverts. Je n'ai rien fermé."
    if not liste:
        return "Je ne vois aucun programme à fermer. Je n'ai rien fermé."
    confirmer = demander_confirmation
    if confirmer is None:
        try:
            import jarvis_commandes
            confirmer = jarvis_commandes.demander_confirmation
        except Exception:
            confirmer = None
    if confirmer is None:
        return "Je ne peux pas te demander de confirmation ici : je n'ai rien fermé."
    import jarvis_contexte
    profil = jarvis_contexte.profil_actuel()
    confirmer(lambda: _fermeture_confirmee(liste) if profil == jarvis_contexte.profil_actuel()
              else "Le profil a changé. Je n’ai rien fermé.")
    n = len(liste)
    if gardees:
        reste = f"Je garde {_noms_dits(gardees)}. " + (f"Les {n} autres fenêtres : " if n > 1 else "L'autre fenêtre : ") + _noms_dits(liste) + ". "
        if n == 1:
            return _tu(reste + "Elle peut te proposer d'enregistrer ton travail. Tu veux que je la ferme ? Dis oui.",
                       reste + "Elle peut vous proposer d'enregistrer votre travail. Voulez-vous que je la ferme ? Dites oui.")
        return _tu(reste + "Elles peuvent te proposer d'enregistrer ton travail. Tu veux que je les ferme ? Dis oui.",
                   reste + "Elles peuvent vous proposer d'enregistrer votre travail. Voulez-vous que je les ferme ? Dites oui.")
    return _tu(f"{n} fenêtre" + ("s sont ouvertes" if n > 1 else " est ouverte") + f" : {_noms_dits(liste)}. Je les ferme "
               "normalement : elles peuvent te proposer d'enregistrer ton travail. Je ne ferme ni moi, ni l'explorateur. "
               "Tu veux que je les ferme ? Dis oui.",
               f"{n} fenêtre" + ("s sont ouvertes" if n > 1 else " est ouverte") + f" : {_noms_dits(liste)}. Je les ferme "
               "normalement : elles peuvent vous proposer d'enregistrer votre travail. Je ne ferme ni moi, ni l'explorateur. "
               "Voulez-vous que je les ferme ? Dites oui.")


# ---------------------------------------------------------------- « ouvre ton application »
_TON_APPLI = re.compile(
    r"^" + _POLI + _PEUX + r"(?:ouvre|ouvres|ouvrez|ouvrir|lance|lances|lancez|affiche|montre)(?:[- ](?:moi|nous))?\s+"
    r"(?:ton|ta|votre|ton propre|ta propre)\s+(?:application|appli|app|programme|logiciel|fen[êe]tre)"
    r"(?: (?:jarvis|principale|de jarvis))?" + _FIN)


def _ton_application(t, relancer):
    if not _TON_APPLI.match(t):
        return None
    reponse = _relance(relancer, "ouvre tes paramètres")
    if reponse:
        return _tu("Mon application, c'est ma fenêtre de réglages : ", "Mon application, c'est ma fenêtre de réglages : ") + str(reponse)
    return None


# ---------------------------------------------------------------- « page précédente »
_PAGE_PRECEDENTE = re.compile(
    r"^" + _POLI + _PEUX + r"(?:(?:va|vas|aller|retourne|retournes|revenir|reviens|reviens|recule|reculer|remets?|mets?)(?: en arri[èe]re)?"
    r"(?:[- ]moi)?\s+(?:[àa] |sur |vers )?(?:la )?|(?:affiche|ouvre)(?:[- ]moi)? (?:la )?|retour (?:[àa] |sur )?(?:la )?)?"
    r"(?:page pr[ée]c[ée]dente|pr[ée]c[ée]dente page|page d'avant|page avant|page pr[ée]c[ée]dante)" + _FIN)


def _navigateur_devant():
    """Vrai si la fenêtre au premier plan est un navigateur ; None si on ne peut pas le savoir."""
    try:
        import jarvis_web
        programme = jarvis_web._programme_actif()
        return programme in jarvis_web.NAVIGATEURS
    except Exception:
        return None


def _touche_retour():
    import jarvis_pratique
    if not _navigateur_devant() or jarvis_pratique.touches(jarvis_pratique.ALT, 0x25) != 4:
        raise OSError("Navigation non confirmée")


def _page_precedente(t):
    if not _PAGE_PRECEDENTE.match(t):
        return None
    devant = _navigateur_devant()
    if devant is None:
        return "Je ne peux pas voir quelle fenêtre est devant. Je n'ai rien fait."
    if not devant:
        return _tu("Je ne vois pas de navigateur au premier plan, je n'ai rien fait. Mets ta page devant, puis redis : "
                   "page précédente.",
                   "Je ne vois pas de navigateur au premier plan, je n'ai rien fait. Mettez votre page devant, puis redites : "
                   "page précédente.")
    try:
        _touche_retour()
    except Exception as erreur:
        print("Page précédente :", type(erreur).__name__, erreur)
        return "Je n'ai pas réussi à revenir à la page précédente."
    return "Je reviens à la page précédente."       # une touche envoyée, sans pouvoir vérifier ce que le site en fait


# ---------------------------------------------------------------- « micro » dit seul
_MICRO_SEUL = re.compile(r"^" + _POLI + r"(?:le |mon |ton |ce |un )?(?:micro(?:phone)?|micron)(?: (?:ici|l[àa]|maintenant))?" + _FIN)


# ---------------------------------------------------------------- « température »
_TEMP_PC = re.compile(r"\b(?:processeur|cpu|proc|gpu|carte graphique|ram|disque|ssd|pc|ordi\w*|ordinateur|machine|batterie|"
                      r"ventilat\w*|portable|jarvis|toi)\b")
_TEMP_AUTRE = re.compile(r"\b(?:four|eau|corps|fi[èe]vre|frigo|r[ée]frig[ée]rateur|cong[ée]lateur|piscine|bain|chaudi[èe]re|"
                         r"chauffage|radiateur|thermostat|pi[èe]ce|salon|chambre|cuisson|viande|lait|b[ée]b[ée]|enfant|"
                         r"cuire|cuit|cuis\w*|poulet|g[âa]teau|d[ée]gr[ée]s? de|convertis|conversion|fahrenheit|kelvin|couleur|"
                         r"[ée]bullition|fusion)\b")
_TEMPERATURE = re.compile(
    r"^" + _POLI + r"(?:(?:quelle|quel|quelles) (?:est |sera |fera |va[- ]t[- ]il faire )?(?:la |cette )?|"
    r"(?:c'est quoi|donne[- ]moi|dis[- ]moi|affiche(?:[- ]moi)?|montre(?:[- ]moi)?|je voudrais|je veux savoir|je veux) (?:la |cette )?|"
    r"la )?"
    r"(?:temp[ée]rature|temp[ée]ratures)\b(?P<reste>.*?)" + _FIN)
_MOTS_DEHORS = re.compile(r"\b(?:actuelle|actuellement|ext[ée]rieure|exterieure|dehors|dans la rue|qu'il (?:fait|y a)|fait[- ]il|"
                          r"il fait|fera[- ]t?[- ]?il|maintenant|en ce moment|aujourd'hui|l[àa]|ici)\b")
_VILLE_TEMPERATURE = re.compile(r"^(?:(?:[àa]|au|aux|sur|pour|de)\s+|d')(?:la |le |les |l')?([a-zà-ÿ][a-zà-ÿ' \-]{1,28})$", re.I)


def _temperature(t, relancer):
    m = _TEMPERATURE.match(t)
    if not m:
        return None
    reste = (m.group("reste") or "").strip(" ,")
    if _TEMP_AUTRE.search(t):
        return None                                        # le four, l'eau, la fièvre… : pas la météo
    if _TEMP_PC.search(t):
        if re.search(r"\b(?:gpu|carte graphique|ram|disque|ssd|batterie)\b", t):
            return "Je n’ai pas de mesure de température pour ce composant."
        import jarvis_sante_pc
        return jarvis_sante_pc.commande("température du processeur")
    jour = ""
    mj = re.search(r"\b(apr[èe]s[- ]demain|demain|ce soir|ce matin|cet apr[èe]s[- ]midi|cette nuit)\b", reste)
    if mj:
        jour = mj.group(1).replace("apres", "après").replace("après demain", "après-demain")
        reste = (reste[:mj.start()] + " " + reste[mj.end():])
    reste = re.sub(r"\s+", " ", _MOTS_DEHORS.sub(" ", reste)).strip(" ,")
    ville = ""
    if reste:
        mv = _VILLE_TEMPERATURE.match(reste)
        if (not mv or len(mv.group(1).split()) > 3
                or re.search(r"\b(?:heure|semaine|jour|moment|instant|maison|moi|nous|chez|ville|un|une|des|du|et|ou|est|sont|"
                             r"que|qui|pour|avec|dans|cuire|faire|avoir)\b", mv.group(1), re.I)):
            return None                                    # une suite qu'on ne comprend pas : pas de devinette
        ville = mv.group(1).strip()
    if not ville and re.search(r"\b(?:fera|fera-t-il|va[- ]t[- ]il faire|sera)\b", t):
        # Laisser le module local répondre avec sa prévision de température détaillée.
        return None
    phrase = " ".join(x for x in ("quel temps fait-il", jour, ("à " + ville) if ville else "") if x)
    return _relance(relancer, phrase)


def aide_locale(t):
    if re.fullmatch(_POLI + r"comment (?:je peux |faire pour )?(?:mettre|lancer|écouter|ecouter) "
                    r"(?:de la |la |ma )?musique(?: avec (?:toi|vous|jarvis))?" + _FIN, t):
        return ("Pour écouter un morceau, indique son titre et le service, par exemple « mets du jazz sur YouTube ». "
                "Pour les morceaux du PC, dis « mets ma musique ».")
    if re.fullmatch(_POLI + r"(?:claude (?:code )?(?:ne )?se connecte (?:pas|plus)(?: correctement)?|"
                    r"(?:je n'arrive pas|impossible) [àa] (?:me connecter [àa]|connecter) claude)" + _FIN, t):
        return ("Dis « connecte Claude » pour ouvrir les réglages des assistants. Si le navigateur ne s’ouvre pas, "
                "le guide de connexion indique la commande à lancer dans le Terminal Windows. "
                "Les commandes locales restent disponibles.")


def fermeture_ciblee(t, confirmer):
    try:
        return _fermeture_ciblee(t, confirmer)
    except Exception:
        return "Impossible de vérifier la fenêtre ciblée. Je ne peux pas confirmer sa fermeture."


def _fermeture_ciblee(t, confirmer):
    m = re.fullmatch(_POLI + _PEUX + r"(ferme[rzs]?|quitte[rzs]?|arr[êe]te[rzs]?|lose|los|close) (?:les |the )?"
                     r"(netflix|sims?(?: [234])?|le jeu|(?:google )?chrome|google)" + _FIN, t)
    if not m:
        return None
    if _restreint():
        return "La fermeture n’est pas disponible avec ce profil."
    import jarvis_fenetres as fenetres
    import jarvis_contexte
    profil = jarvis_contexte.profil_actuel()
    netflix = m[2] == "netflix"
    chrome = m[2] in ("google", "chrome", "google chrome")
    jeu = m[2] == "le jeu"
    def cibles():
        if chrome:
            return [(h, p) for h, titre, p in _fenetres() if (p or "").lower() == "chrome"]
        if jeu:
            import jarvis_jeux
            actif = fenetres.active()
            return [(h, p) for h, titre, p in _fenetres() if h == actif and p
                    and p.lower() not in fenetres._NAVIGATEURS
                    and (jarvis_jeux.nom_du_jeu(p) or re.fullmatch(r"ts[234](?:_x64|_dx9_x64|w)?", p, re.I))]
        if netflix:
            return [(h, p) for h, titre, p in _fenetres() if (p or "").lower() == "netflix"]
        version = m[2][-1] if m[2][-1].isdigit() else "[234]"
        return [(h, p) for h, titre, p in _fenetres()
                if re.fullmatch(r"(?:ts|sims)" + version + r"(?:_x64|_dx9_x64|w)?(?:\.exe)?", p or "", re.I)]
    avant = cibles()
    def fermer():
        if _restreint() or profil != jarvis_contexte.profil_actuel() or cibles() != avant:
            return "La cible ou le profil a changé. Je n’ai rien fermé."
        if not avant and netflix:
            return fenetres._fermer_onglet_nomme("netflix")
        if chrome:
            return _fermeture_confirmee(avant)
        h = avant[0][0]
        fenetres.fermer(h)
        return fenetres.verifier_action(fenetres.fermer, h, "la fenêtre", "La fenêtre est fermée.")
    if not avant and not netflix:
        if chrome:
            return "Je ne vois pas de fenêtre Chrome ouverte. Je n’ai rien fermé."
        if jeu:
            return "Je n’identifie pas le jeu au premier plan. Quel jeu faut-il fermer ?"
        return "Je ne vois pas Les Sims ouverts. Je n’ai rien fermé."
    if len(avant) > 1 and not chrome:
        return "Plusieurs fenêtres correspondent. Laquelle faut-il fermer ?"
    if not netflix or m[1] in ("lose", "los", "close"):
        if not confirmer:
            return "La fermeture nécessite une confirmation."
        confirmer(fermer)
        if chrome:
            cible = "Chrome et tous ses onglets"
        elif jeu:
            cible = "le jeu au premier plan"
        else:
            cible = ("Netflix" if avant else "l’onglet Netflix") if netflix else "Les Sims"
        return f"Faut-il fermer {cible} ? Dis oui pour confirmer."
    return fermer()


def commande(t, relancer=None, demander_confirmation=None):
    """La réponse de Jarvis, ou None. t : la demande déjà nettoyée (minuscules, sans « Jarvis » au début)."""
    if getattr(_local, "profondeur", 0) or not t:
        return None
    t = str(t).lower().replace("’", "'").strip()
    if len(t) > 160:
        return None
    if re.fullmatch(_POLI + r"(?:(?:quel est )?(?:le )?(?:prix|tarif) de |combien co[uû]te )"
                    r"(?:l'abonnement (?:à )?)?claude(?: pro| max)?(?: en euros?| en dollars?)?" + _FIN, t):
        return "Je ne peux pas vérifier le tarif ni le taux de change en direct. Consulte les offres sur le site officiel de Claude."
    if re.fullmatch(_POLI + _PEUX + r"(?:ajoute[rz]?|crée[rz]?|note[rz]?) (?:un |le )?rendez[- ]vous\b"
                    r"[^?!;]{0,100}[.!]?", t) and not re.search(r"\b(?:rappel|rappelle|google|outlook|connecteur|pas)\b", t):
        return "Je peux lire l’agenda local, mais je ne peux pas y ajouter de rendez-vous. Rien n’a été créé. Tu peux aussi me demander un rappel."
    if re.fullmatch(_POLI + _PEUX + r"(?:change[rz]?|modifie[rz]?|mettre|mets?) (?:la couleur (?:du|de mon|de ton|de ce) texte|(?:le|mon|ton) texte en (?:bleu|rouge|vert|jaune|rose|noir|blanc))(?: (?:de jarvis|en (?:bleu|rouge|vert|jaune|rose|noir|blanc)))?" + _FIN, t):
        return "De quel texte s’agit-il, celui de Jarvis ou celui d’un document ? Je n’ai rien modifié."
    if re.fullmatch(_POLI + _PEUX + r"(?:ouvre|lance) (?:le|la|les|un|une|mon|ma|ton|ta)" + _FIN, t):
        return "Quel fichier, site ou programme faut-il ouvrir ?"
    if re.fullmatch(r"(?:devis|factures?|contrats?) et (?:devis|factures?|contrats?)[ .!?]*", t):
        return "S’agit-il du nom d’un dossier ou d’un document à ouvrir ? Je n’ai rien ouvert."
    aide = aide_locale(t)
    if aide:
        return aide
    reponse = _decennie(t, relancer)
    if reponse:
        return reponse
    if _FERMER_EN_COURS.match(t) or _FERMER_TOUT.match(t):
        return _fermer_en_cours(demander_confirmation)
    reponse = _ton_application(t, relancer)
    if reponse:
        return reponse
    reponse = _page_precedente(t)
    if reponse:
        return reponse
    if _MICRO_SEUL.match(t):
        return _relance(relancer, "est-ce que mon micro fonctionne")
    return _temperature(t, relancer)
