# -*- coding: utf-8 -*-
"""Demandes de tous les jours vues dans les rapports des utilisateurs (1.72), que Jarvis ne comprenait pas :
  - « est-ce qu'il fait beau demain » : la météo de demain ;
  - « fais les mises à jour de Windows » : Windows Update (pas la mise à jour de Jarvis) ;
  - « ouvre le menu Démarrer » : la touche Windows ;
  - « ouvre le fichier lettre de motivation », « ouvre le PDF facture » : le fichier, cherché dans les dossiers de la
    personne (Bureau, Documents, Téléchargements, OneDrive), et non une application introuvable ;
  - « prends une photo » : l'application Caméra de Windows (Jarvis ne prend jamais de photo lui-même) ;
  - « envoie ton rapport » : le rapport (si la personne a accepté les rapports) ;
  - « réessaie les assistants » : les assistants mis en pause après une limite repartent.
Chaque fonction renvoie la phrase à dire, ou None. Ne lève jamais d'erreur."""
import difflib
import os
import re
import threading
import time
import unicodedata

PERSO = os.path.expanduser("~")


def _vous():
    try:
        import jarvis_personnalite
        return bool(jarvis_personnalite.vouvoiement())
    except Exception:
        return False


def _tu(tu, vous):
    return vous if _vous() else tu


def _simple(texte):
    texte = unicodedata.normalize("NFD", str(texte or "").lower())
    return "".join(c for c in texte if unicodedata.category(c) != "Mn")


# ------------------------------------------------------------------ météo dite autrement
_BEAU = re.compile(r"\b(?:est-ce qu'il |est ce qu'il |il |va-t-il |fera-t-il |ça va )?(?:va |vas )?(?:fait|faire|fera|ferait)\s+"
                   r"(?:beau|chaud|froid|moche|mauvais|bon)\b|\b(?:va-t-il|est-ce qu'il va|il va|ça va|est-ce que ça va) "
                   r"(?:pleuvoir|neiger|y avoir du soleil)\b|\by aura-t-il du soleil\b")


def meteo(t, brut, commande_meteo):
    """« Est-ce qu'il fait beau demain ? » -> la météo du jour demandé (aujourd'hui par défaut ; la ville dite est gardée)."""
    if not _BEAU.search(t) or re.search(r"\b(?:dans le jeu|film|chanson)\b", t):
        return None
    jour = "après-demain" if re.search(r"après[- ]demain|apres[- ]demain", t) else "demain" if "demain" in t else ""
    return commande_meteo(("météo " + jour).strip(), brut or t)


# ------------------------------------------------------------------ Windows
_WINDOWS_UPDATE = re.compile(r"\bwindows update\b|\bmises? (?:à|a) jour (?:de |du |sur )?(?:windows|l'ordinateur|l'ordi|mon pc|du pc)\b|"
                             r"\b(?:mets|mettre|met|fais|faire) (?:à|a) jour (?:windows|l'ordinateur|mon pc|le pc)\b|"
                             r"\b(?:mets|met) (?:windows|mon pc|le pc|l'ordinateur) (?:à|a) jour\b|"
                             r"\b(?:mon|le|ce) (?:pc|ordinateur|ordi|windows) (?:est|est-il|est il|serait|est-ce qu'il est) (?:bien |vraiment |totalement )?(?:à|a) jour\b|"
                             r"\bwindows (?:est|est-il|est il) (?:bien )?(?:à|a) jour\b|"
                             r"\bmises? (?:à|a) jour (?:(?:à|a) (?:faire|installer)|disponibles?|en attente)\b.{0,15}\b(?:mon|le|ce) (?:pc|ordinateur|ordi)\b")


def windows_update(t):
    if (not _WINDOWS_UPDATE.search(t) or re.search(r"\bjarvis\b.*\bjour\b.*\bjarvis\b", t)
            or re.search(r"\bjour\b.*\b(?:jarvis|toi)\b", t)):
        return None
    os.startfile("ms-settings:windowsupdate")
    return _tu("J'ouvre Windows Update. Clique sur « Rechercher des mises à jour » ; Windows peut demander de redémarrer le PC.",
               "J'ouvre Windows Update. Cliquez sur « Rechercher des mises à jour » ; Windows peut demander de redémarrer le PC.")


# 2.17 (test vocal, Q-C217-014) : les pilotes. Jarvis n'installe JAMAIS un pilote. Une demande ou une question reçoit une
# explication, sans rien ouvrir ; la page de Windows ne s'ouvre que si on demande de l'ouvrir. Regardé avant Windows Update.
_PILOTES = re.compile(r"\b(?:pilotes?|drivers?)\b")
_PILOTES_SUJET = re.compile(
    r"\b(?:mets?|mettre|mettez|mise|mises|faire|fais) (?:moi )?(?:[àa] jour|les mises? [àa] jour)\b|\b[àa] jour\b|\bmises? [àa] jour\b|"
    r"\b(?:install\w*|r[ée]install\w*|actualis\w*|v[ée]rifi\w*|t[ée]l[ée]charg\w*|cherch\w*|trouv\w*|r[ée]cents?|anciens?|"
    r"obsol[èe]tes?|p[ée]rim[ée]s?|manquants?|carte graphique|carte son|imprimante|wifi|wi-fi|bluetooth|audio|clavier|souris|"
    r"[ée]cran|webcam|p[ée]riph[ée]riques?|mat[ée]riel|nvidia|amd|intel|realtek)\b")
_PILOTES_OUVRIR = re.compile(r"^\W*(?:jarvis\W+)?(?:oui\W+)?(?:ouvre|ouvrir|ouvrez|affiche|montre|va (?:sur|dans|voir)|emm[èe]ne[- ]moi)\b")
_FACULTATIVES = re.compile(r"^\W*(?:jarvis\W+)?(?:ouvre|ouvrir|ouvrez|affiche|montre)(?:-moi| moi)? (?:les |la page des )?"
                           r"mises? [àa] jour (?:facultatives?|optionnelles?)\W*$")


def pilotes(t):
    facultatives = bool(_FACULTATIVES.match(t))
    if not facultatives and not (_PILOTES.search(t) and _PILOTES_SUJET.search(t)):
        return None
    if re.search(r"\b(?:avion|bus|taxi|ligne|formule|course|drone|automatique|auto)\b", t):
        return None                          # un pilote de ligne, le pilote automatique : pas le matériel du PC
    if len(t.split()) > 25:
        return None
    if facultatives or _PILOTES_OUVRIR.match(t):
        try:
            os.startfile("ms-settings:windowsupdate-optionalupdates")
        except Exception as erreur:
            print("Pilotes :", type(erreur).__name__)
            return _tu("Je n'arrive pas à ouvrir cette page. Ouvre les Paramètres, Windows Update, Options avancées, "
                       "Mises à jour facultatives.",
                       "Je n'arrive pas à ouvrir cette page. Ouvrez les Paramètres, Windows Update, Options avancées, "
                       "Mises à jour facultatives.")
        return _tu("J'ouvre les mises à jour facultatives de Windows : les pilotes proposés y sont listés. C'est toi qui "
                   "choisis et qui installes, je n'installe rien.",
                   "J'ouvre les mises à jour facultatives de Windows : les pilotes proposés y sont listés. C'est vous qui "
                   "choisissez et qui installez, je n'installe rien.")
    return _tu("Je n'installe jamais de pilote moi-même : un mauvais pilote peut dérégler le PC. Windows les propose dans "
               "Windows Update, Options avancées, Mises à jour facultatives ; pour une carte graphique, le programme de son "
               "fabricant est plus à jour. Si tu veux que j'ouvre cette page, dis : ouvre les mises à jour facultatives.",
               "Je n'installe jamais de pilote moi-même : un mauvais pilote peut dérégler le PC. Windows les propose dans "
               "Windows Update, Options avancées, Mises à jour facultatives ; pour une carte graphique, le programme de son "
               "fabricant est plus à jour. Si vous voulez que j'ouvre cette page, dites : ouvre les mises à jour facultatives.")


_DEMARRER = re.compile(r"^\W*(?:jarvis\W+)?(?:ouvre|ouvrir|affiche|montre)(?:-moi| moi)? (?:le )?menu (?:démarrer|demarrer|windows)\W*$")


def menu_demarrer(t):
    if not _DEMARRER.match(t):
        return None
    import jarvis_fenetres
    threading.Timer(0.4, jarvis_fenetres._touche, args=(0x5B,)).start()
    return "J'ouvre le menu Démarrer."


_PHOTO = re.compile(r"^\W*(?:jarvis\W+)?(?:tu peux |peux-tu |est-ce que tu peux )?(?:prends?|prendre|fais|faire)(?:-moi| moi)? "
                    r"(?:une |un )?(?:photo|selfie|selfy)\b|^\W*(?:jarvis\W+)?(?:ouvre|lance) (?:la |l')?(?:caméra|camera|webcam|appareil photo)\W*$")


def photo(t):
    if not _PHOTO.search(t) or re.search(r"\b(?:écran|ecran|page|fenêtre|fenetre)\b", t):
        return None
    os.startfile("microsoft.windows.camera:")
    return _tu("J'ouvre l'application Caméra : appuie sur le bouton de l'appareil photo pour prendre la photo. "
               "Elle sera rangée dans tes Images, dossier Pellicule.",
               "J'ouvre l'application Caméra : appuyez sur le bouton de l'appareil photo pour prendre la photo. "
               "Elle sera rangée dans vos Images, dossier Pellicule.")


# ------------------------------------------------------------------ ouvrir un fichier par son nom
_FICHIER = re.compile(r"^\W*(?:jarvis\W+)?(?:ouvre|ouvrir|ouvres|affiche|lance)(?:-moi| moi)?\s+(?:le |la |l'|mon |ma )?"
                      r"(?P<genre>fichier|document|doc|pdf|word|excel|tableur|tableau excel|présentation powerpoint|powerpoint)\s+"
                      r"(?:pdf |word |excel )?(?:qui s'appelle |nommé |appelé |intitulé |de |du |des |d')?(?P<nom>.+?)\W*$")
_EXTENSIONS = {"pdf": (".pdf",), "word": (".doc", ".docx", ".odt", ".rtf"), "doc": (".doc", ".docx", ".odt", ".rtf"),
               "excel": (".xls", ".xlsx", ".ods", ".csv"), "tableur": (".xls", ".xlsx", ".ods", ".csv"),
               "tableau excel": (".xls", ".xlsx", ".ods", ".csv"), "powerpoint": (".ppt", ".pptx", ".odp"),
               "présentation powerpoint": (".ppt", ".pptx", ".odp")}
_VIDES = {"le", "la", "les", "l", "un", "une", "mon", "ma", "mes", "de", "du", "des", "d", "en", "et"}


def _dossiers():
    noms = ["Desktop", "Documents", "Downloads", "Bureau", "Téléchargements"]
    liste = [os.path.join(PERSO, n) for n in noms]
    try:
        for n in os.listdir(PERSO):                              # OneDrive, OneDrive - Personnel...
            if n.lower().startswith("onedrive"):
                liste.append(os.path.join(PERSO, n))
    except OSError:
        pass
    vus, sortie = set(), []
    for d in liste:
        reel = os.path.normcase(os.path.realpath(d))
        if os.path.isdir(d) and reel not in vus:
            vus.add(reel)
            sortie.append(d)
    return sortie


_DOCUMENTS = (".pdf", ".doc", ".docx", ".odt", ".rtf", ".xls", ".xlsx", ".ods", ".csv", ".ppt", ".pptx", ".odp", ".txt")
_LIEUX = (("documents", re.compile(r"\b(?:dans|sur|depuis|de) (?:mes |mon |le |les |ma |la )?(?:documents?|docs)\b")),
          ("bureau", re.compile(r"\b(?:dans|sur|depuis|de) (?:mon |le |ce |l')?(?:bureau|desktop)\b")),
          ("telechargements", re.compile(r"\b(?:dans|sur|depuis|de) (?:mes |les |le |mon )?(?:t[ée]l[ée]chargements?|downloads?)\b")))
_NOMS_LIEU = {"documents": ("documents", "document"), "bureau": ("desktop", "bureau"),
              "telechargements": ("downloads", "telechargements")}
_OUVRIR_FICHIER = re.compile(r"^\W*(?:jarvis\W+)?(?:[\w']+\W+){0,3}?(?:(?:peux|pourrais|veux)[- ]tu\W+)?(?:(?:s'il (?:te|vous) pla[iî]t\W+))?"
                             r"(?:ouvre|ouvrir|ouvres|affiche|lance|trouve|retrouve)(?:-moi| moi)?\s+"
                             r"(?:le |la |l'|mon |ma |un |une |mes )?"
                             r"(?:(?P<genre>fichier|document|doc|pdf|word|excel|tableur|tableau excel|présentation powerpoint|powerpoint)[\s,]+)?"
                             r"(?:pdf |word |excel )?(?:qui s'appelle |nommé |appelé |intitulé |de |du |des |d')?(?P<nom>.+?)\W*$")


def _dossiers_du_lieu(lieu):
    tous = _dossiers()
    if not lieu:
        return tous
    voulus = _NOMS_LIEU[lieu]
    choisis = [d for d in tous if os.path.basename(d).lower() in voulus or os.path.basename(d).lower().startswith("onedrive")]
    return choisis or tous


def _correspond(termes, simple, flou):
    mots = [x for x in re.split(r"[^a-z0-9]+", simple) if x]
    # 2.17 : un mot de 1 ou 2 lettres doit commencer ou finir un mot (« EA » trouvait « umath-validation-set-README »)
    if any(len(m) <= 2 and not any(w.startswith(m) or w.endswith(m) for w in mots) for m in termes):
        return False
    if not flou:
        return all(m in simple for m in termes)
    for m in termes:
        if m in simple:
            continue
        if len(m) < 4 or not any(difflib.SequenceMatcher(None, m, w).ratio() >= 0.75 for w in mots):
            return False
    return True


def trouver_fichiers(termes, extensions=(), limite_s=4.0, dossiers=None, flou=False):
    trouves, fin = [], time.time() + limite_s
    for racine in (dossiers if dossiers is not None else _dossiers()):
        for dossier, sous, fichiers in os.walk(racine):
            sous[:] = [s for s in sous if not s.startswith((".", "$")) and s.lower() not in ("appdata", "node_modules")]
            for f in fichiers:
                base, ext = os.path.splitext(f)
                if extensions and ext.lower() not in extensions:
                    continue
                simple = _simple(base).replace("_", " ").replace("-", " ")
                if _correspond(termes, simple, flou):
                    chemin = os.path.join(dossier, f)
                    try:
                        trouves.append((os.path.getmtime(chemin), chemin))
                    except OSError:
                        pass
            if time.time() > fin or len(trouves) >= 200:
                break
        if time.time() > fin:
            break
    trouves.sort(reverse=True)
    return [c for _, c in trouves]


def ouvrir_fichier(t):
    """« ouvre le fichier lettre de motivation », mais aussi « dans mes documents ouvre lettre de motivation »,
    « ouvre lettre motivation » (1.77, rapports du 29/11/2026 : Jarvis cherchait une application)."""
    lieu = None
    sans_lieu = t
    for nom_lieu, motif in _LIEUX:
        if motif.search(sans_lieu):
            lieu = lieu or nom_lieu
            sans_lieu = motif.sub(" ", sans_lieu)
    sans_lieu = re.sub(r"\s{2,}", " ", sans_lieu).strip()
    if re.search(r"\b(?:comment|pourquoi|quand|où|qu'est-ce que|est-ce que|combien)\b", sans_lieu):
        return None                          # une question, pas l'ordre d'ouvrir un fichier
    m = _OUVRIR_FICHIER.match(sans_lieu) or _FICHIER.match(sans_lieu)
    if not m:
        return None
    genre = m.group("genre")
    termes = [x for x in re.split(r"[\s'’]+", _simple(m.group("nom"))) if x and x not in _VIDES]
    # 1.86 (PC c883a0, 01/12) : « ouvre le dossier de téléchargement » cherchait un FICHIER nommé « dossier ».
    # Sans autre mot que « dossier », c'est le dossier lui-même : on laisse l'ouverture des dossiers le faire.
    termes = [x for x in termes if x not in ("dossier", "dossiers", "repertoire", "de", "du", "des", "d")]
    if not termes or len(termes) > 8:
        return None
    if not genre and not lieu and len(termes) < 2:
        return None                          # « ouvre chrome » : une application, pas un fichier
    if not genre and re.search(r"\b(?:application|applications|appli|applis|app|logiciel|programme|jeu|lanceur|launcher)\b",
                               " ".join(termes)):
        return None                          # 2.17 : « lance l'application EA » : une application, pas un fichier
    extensions = _EXTENSIONS.get(genre, ()) if genre else _DOCUMENTS
    from jarvis_permissions import refus_documents_windows
    refus = refus_documents_windows()
    if refus:
        # Deux mots peuvent aussi désigner une application. Sans indication de
        # fichier, laisser les autres outils décider sans parcourir le disque.
        return refus if genre or lieu else None
    dossiers = _dossiers_du_lieu(lieu)
    trouves = trouver_fichiers(termes, extensions, dossiers=dossiers)
    if not trouves:
        trouves = trouver_fichiers(termes, extensions, dossiers=dossiers, flou=True)   # « l'être motivation »
    nom = " ".join(termes)
    if not trouves:
        if not genre and not lieu:
            return None                      # rien de tel : c'est peut-être une application
        ou = {"documents": "dans tes Documents", "bureau": "sur ton Bureau",
              "telechargements": "dans tes Téléchargements"}.get(lieu, "sur ton Bureau, dans tes Documents, tes Téléchargements ou OneDrive")
        ou_v = ou.replace("tes ", "vos ").replace("ton ", "votre ")
        return _tu(f"Je n'ai trouvé aucun fichier « {nom} » {ou}. "
                   "Redis-moi son nom, ou dis : cherche le fichier, suivi d'un mot de son nom.",
                   f"Je n'ai trouvé aucun fichier « {nom} » {ou_v}. "
                   "Redites-moi son nom, ou dites : cherche le fichier, suivi d'un mot de son nom.")
    os.startfile(trouves[0])
    titre = os.path.splitext(os.path.basename(trouves[0]))[0]
    if len(trouves) == 1:
        return f"J'ouvre {titre}."
    return _tu(f"J'ouvre le plus récent : {titre}. J'en ai trouvé {len(trouves)} avec ce nom ; pour un autre, dis : "
               f"cherche le fichier {nom}.",
               f"J'ouvre le plus récent : {titre}. J'en ai trouvé {len(trouves)} avec ce nom ; pour un autre, dites : "
               f"cherche le fichier {nom}.")


# ------------------------------------------------------------------ rapport, assistants
_RAPPORT = re.compile(r"^\W*(?:jarvis\W+)?(?:envoie|envoyer|envoies|transmets|fais partir)(?:-moi| moi)?\s+(?:ton|le|un|mon|ce|ta|la)\s+"
                      r"(?:rapport|bilan)(?: complet| technique| d'utilisation| du jour)?(?: maintenant| tout de suite)?\W*$")


# 2.17 (test vocal) : « tu peux envoyer un rapport ? » partait à l'assistant, qui répondait que non. C'est une QUESTION :
# Jarvis dit ce qu'il sait faire et comment le demander, sans rien envoyer.
_PEUT_RAPPORT = re.compile(r"\b(?:tu (?:peux|sais|pourrais|saurais)|peux[- ]tu|sais[- ]tu|pourrais[- ]tu|vous (?:pouvez|savez)|"
                           r"pouvez[- ]vous|est[- ]il possible|c'est possible|comment)\b.{0,20}\b(?:envoyer|envoies?|transmettre|"
                           r"faire partir)\s+(?:un|ton|le|ce|mon|tes|des|les|ta|la)\s+(?:rapports?|bilans?)"
                           r"(?!\s+(?:de|du|des|d'|sur)\b)")


def peut_rapport(t):
    if not _PEUT_RAPPORT.search(t):
        return None
    import jarvis_rapports
    if jarvis_rapports.niveau() == "aucun":
        return _tu("Oui, je sais envoyer un rapport à mon créateur, mais les rapports sont éteints sur ce PC. Pour les "
                   "allumer : Réglages, page Rapports. Je n'ai rien envoyé.",
                   "Oui, je sais envoyer un rapport à mon créateur, mais les rapports sont éteints sur ce PC. Pour les "
                   "allumer : Réglages, page Rapports. Je n'ai rien envoyé.")
    niveau = "Complet" if jarvis_rapports.niveau() == "complet" else "Technique"
    return _tu(f"Oui. Ils partent tout seuls, au niveau {niveau} choisi dans les réglages, et tu peux en demander un tout "
               "de suite en disant : envoie ton rapport. Là, je n'ai rien envoyé.",
               f"Oui. Ils partent tout seuls, au niveau {niveau} choisi dans les réglages, et vous pouvez en demander un "
               "tout de suite en disant : envoie ton rapport. Là, je n'ai rien envoyé.")


def rapport(t):
    if not _RAPPORT.match(t):
        return None
    import jarvis_rapports
    if jarvis_rapports.niveau() == "aucun":
        return _tu("Les rapports sont éteints sur ce PC. Pour les allumer : Réglages, page Rapports.",
                   "Les rapports sont éteints sur ce PC. Pour les allumer : Réglages, page Rapports.")
    threading.Thread(target=jarvis_rapports.envoyer_rapport, kwargs={"force": True}, daemon=True, name="rapport").start()
    complet = jarvis_rapports.niveau() == "complet"
    return ("J'envoie mon rapport maintenant" + (", avec les échanges (sans les mails ni l'agenda)." if complet else
                                                  ", niveau Technique (choisi dans les réglages) : des chiffres et des erreurs, et seulement la phrase et la "
                                                  "réponse des demandes confiées à une IA ou qui ont fini en erreur, nettoyées."))


_REESSAYER = re.compile(r"^\W*(?:jarvis\W+)?(?:réessaie|reessaie|réessaye|reessaye|relance|réveille|reveille|débloque|debloque)"
                        r"(?:-moi| moi)? (?:les |mes |tes )?(?:autres )?assistants?\W*$")


# 2.17 (test vocal) : « quels assistants sont branchés ? », « est-ce que Claude est disponible ? » : Jarvis le sait
# lui-même (lecture seule, rien de secret : ni clé ni compte), inutile de le demander à un assistant.
_QUELS_ASSISTANTS = re.compile(r"\b(?:quels?|quelles?|combien d[e'])\s*(?:autres? )?(?:assistants?|ia|intelligences? artificielles?)\b"
                               r".{0,30}\b(?:utilises?|branch\w*|reli\w*|connect\w*|disponibles?|as[- ]tu|tu as|actifs?|"
                               r"install\w*|marchent|fonctionnent)\b"
                               r"|\b(?:est[- ]ce que |est[- ]ce qu')?(?:claude|gemini|groq|ton assistant|l'assistant) (?:est|marche|"
                               r"fonctionne|r[ée]pond)\b.{0,12}\b(?:disponible|branch\w*|reli\w*|connect\w*|install\w*|en panne|"
                               r"en ligne|hors ligne)\b\W*$")


def etat_assistants(t):
    if not _QUELS_ASSISTANTS.search(t):
        return None
    import sys
    phrases = []
    j = sys.modules.get("jarvis_claude")
    etat = ""
    try:
        etat = j.etat_compte_claude() if j is not None else ""
    except Exception:
        etat = ""
    phrases.append({"ok": "Claude est installé et relié à un compte.", "absent": "Claude n'est pas installé sur ce PC.",
                    "deconnecte": "Claude est installé, mais pas encore relié à un compte.",
                    "sans_abonnement": "Claude est relié à un compte gratuit, qui ne suffit pas pour moi."}
                   .get(etat, "Je ne sais pas dire pour l'instant si Claude est disponible."))
    try:
        import jarvis_assistants
        comptes = jarvis_assistants.charger().get("comptes") or []
        noms = []
        for c in comptes:
            nom = jarvis_assistants.nom_affiche(c)
            if nom not in noms:
                noms.append(nom)
        if noms:
            phrases.append(("Autre assistant branché : " if len(noms) == 1 else "Autres assistants branchés : ")
                           + ", ".join(noms[:6]) + ".")
            raison = jarvis_assistants.pourquoi_indisponible()
            if raison:
                phrases.append(raison)
        else:
            phrases.append("Aucun autre assistant n'est branché.")
    except Exception as erreur:
        print("Compléments (assistants) :", type(erreur).__name__)
    return " ".join(phrases)


def assistants(t):
    if not _REESSAYER.match(t):
        return None
    import jarvis_assistants
    n = jarvis_assistants.reprendre_pauses()
    if n:
        return "C'est fait : je réessaierai tes assistants dès la prochaine question." if not _vous() else \
            "C'est fait : je réessaierai vos assistants dès la prochaine question."
    raison = jarvis_assistants.pourquoi_indisponible()
    return raison or _tu("Tes assistants ne sont pas en pause. Pour les vérifier, dis : ouvre les assistants.",
                         "Vos assistants ne sont pas en pause. Pour les vérifier, dites : ouvre les assistants.")


def commande(t, brut, commande_meteo):
    """Essaie chaque demande ci-dessus, dans l'ordre. Une erreur n'empêche jamais Jarvis de continuer."""
    for f in (pilotes, windows_update, menu_demarrer, photo, ouvrir_fichier, peut_rapport, rapport, etat_assistants, assistants,
              lambda x: meteo(x, brut, commande_meteo)):
        try:
            r = f(t)
            if r:
                return r
        except Exception as erreur:
            print("Compléments :", type(erreur).__name__, erreur)
    return None


_MOTEUR = re.compile(r"\s*\b(?:dans|sur|avec|depuis|d'un|par) (?:le navigateur|mon navigateur|chrome|google chrome|google|internet|"
                     r"le web|firefox|edge|microsoft edge|opera|brave)\b", re.I)


def nettoyer_recherche(texte):
    """« des recettes de crêpes dans Chrome » -> « des recettes de crêpes » ; « Google des chaussures » -> « chaussures »."""
    propre = _MOTEUR.sub("", str(texte or ""))
    propre = re.sub(r"^\s*(?:google|chrome|internet)\s+(?:des |de la |du |de l'|les |le |la |l'|de |d')?", "", propre, flags=re.I)
    propre = re.sub(r"\s{2,}", " ", propre).strip(" ,.;:!?")
    return propre or str(texte or "").strip()
