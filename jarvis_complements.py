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
                             r"\b(?:mets|met) (?:windows|mon pc|le pc|l'ordinateur) (?:à|a) jour\b")


def windows_update(t):
    if not _WINDOWS_UPDATE.search(t) or re.search(r"\bjarvis\b.*\bjour\b.*\bjarvis\b", t):
        return None
    os.startfile("ms-settings:windowsupdate")
    return _tu("J'ouvre Windows Update. Clique sur « Rechercher des mises à jour » ; Windows peut demander de redémarrer le PC.",
               "J'ouvre Windows Update. Cliquez sur « Rechercher des mises à jour » ; Windows peut demander de redémarrer le PC.")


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


def trouver_fichiers(termes, extensions=(), limite_s=4.0):
    trouves, fin = [], time.time() + limite_s
    for racine in _dossiers():
        for dossier, sous, fichiers in os.walk(racine):
            sous[:] = [s for s in sous if not s.startswith((".", "$")) and s.lower() not in ("appdata", "node_modules")]
            for f in fichiers:
                base, ext = os.path.splitext(f)
                if extensions and ext.lower() not in extensions:
                    continue
                simple = _simple(base).replace("_", " ").replace("-", " ")
                if all(m in simple for m in termes):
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
    m = _FICHIER.match(t)
    if not m:
        return None
    genre = m.group("genre")
    termes = [x for x in re.split(r"[\s'’]+", _simple(m.group("nom"))) if x and x not in _VIDES]
    if not termes or len(termes) > 8:
        return None
    trouves = trouver_fichiers(termes, _EXTENSIONS.get(genre, ()))
    nom = " ".join(termes)
    if not trouves:
        return _tu(f"Je n'ai trouvé aucun fichier « {nom} » sur ton Bureau, dans tes Documents, tes Téléchargements ou OneDrive. "
                   "Redis-moi son nom, ou dis : cherche le fichier, suivi d'un mot de son nom.",
                   f"Je n'ai trouvé aucun fichier « {nom} » sur votre Bureau, dans vos Documents, vos Téléchargements ou OneDrive. "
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
                                                  ", technique seulement : c'est le niveau choisi dans les réglages."))


_REESSAYER = re.compile(r"^\W*(?:jarvis\W+)?(?:réessaie|reessaie|réessaye|reessaye|relance|réveille|reveille|débloque|debloque)"
                        r"(?:-moi| moi)? (?:les |mes |tes )?(?:autres )?assistants?\W*$")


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
    for f in (windows_update, menu_demarrer, photo, ouvrir_fichier, rapport, assistants,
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
