# -*- coding: utf-8 -*-
"""
Jarvis - son cerveau dans Obsidian (30/11/2026).

Seulement si Obsidian est INSTALLÉ et que les notes Obsidian sont activées (Réglages > Personnes > Comptes). Sinon rien
ne change : la mémoire reste dans memoire.json, comme toujours (memoire.json reste d'ailleurs toujours la référence).

Un dossier « Mémoire de Jarvis » dans le coffre, à la manière d'Obsidian (beaucoup de petites notes reliées) :
  Mémoire de Jarvis.md            l'accueil : les thèmes, les personnes et choses, le journal (tenu par Jarvis)
  <Thème>.md                      une note par thème avec ses souvenirs : modifiable, c'est la mémoire elle-même
  Personnes et choses/<Nom>.md    une note par prénom ou nom cité dans les souvenirs : tout ce que Jarvis sait dessus
  Journal/Appris le <date>.md     ce que Jarvis a appris ou oublié ce jour-là : son cerveau grandit, jour après jour
Les souvenirs relient les personnes et les choses par des liens (« mon fils [[Léo]] ») : la vue graphique
d'Obsidian montre toute la toile. Propriétés (souvenirs, mis à jour) et étiquette #jarvis/mémoire sur chaque note.

Dans les deux sens (notes de thème) :
  - une ligne effacée est oubliée, une ligne ajoutée (« - … ») est retenue, une ligne modifiée remplace l'ancienne ;
  - une ligne déplacée dans une autre note de thème change de thème ; une nouvelle note dans le dossier = un nouveau
    thème ; une note renommée = un thème renommé.
Prudences :
  - Jarvis attend que les notes n'aient plus bougé depuis quelques secondes avant de les lire ou de les réécrire ;
  - une note de thème supprimée, une mémoire vidée d'un coup ou plus de la moitié des lignes retirées d'un coup :
    rien n'est oublié, les notes sont réécrites (pour tout effacer : « Jarvis, efface toute ta mémoire ») ;
  - Jarvis ne supprime jamais une note qu'il n'a pas créée ; ce qu'il retire va dans la corbeille d'Obsidian (.trash) ;
  - seulement la vraie mémoire, dans le Jarvis principal ; jamais en mode invité ; un dossier par profil.
"""
import datetime
import json
import os
import re
import sys
import threading
import time

import jarvis_obsidian as O

NOM_NOTE = "Mémoire de Jarvis"
DOSSIER_LIENS = "Personnes et choses"
DOSSIER_JOURNAL = "Journal"
ETIQUETTE = "jarvis/mémoire"
INTERVALLE = 4.0               # secondes entre deux coups d'œil aux notes
CALME = 6.0                    # les notes doivent être immobiles depuis ce temps avant d'être lues ou réécrites
# Mots avec une majuscule qui ne sont pas des personnes ni des choses à relier
_PAS_UN_LIEN = set("""Jarvis Monsieur Madame Mademoiselle Chef Je Tu Il Elle On Nous Vous Ils Elles Le La Les Un Une Des Mon Ma
Mes Ton Ta Tes Son Sa Ses Notre Votre Leur Ce Cette Et Ou Mais Donc Car Ni Si Quand Lundi Mardi Mercredi Jeudi Vendredi
Samedi Dimanche Janvier Février Mars Avril Mai Juin Juillet Août Septembre Octobre Novembre Décembre Noël Pâques OK Oui Non
Claude Gemini Obsidian Windows""".split())

_verrou = threading.Lock()
_veilleur = {"lance": False}
_minuteur = {"t": None}
dernier_message = ""           # pour les essais et le journal : ce que la dernière synchronisation a fait


# ---------- quand le faire ----------

def _invite():
    try:
        import jarvis_extras
        return bool(jarvis_extras.invite())
    except Exception:
        return False


def memoire_officielle():
    """Vrai si jarvis_memoire travaille sur LA mémoire du profil en cours (C:\\Jarvis\\memoire.json, ou celle du profil
    dans C:\\Jarvis\\profils\\...). Une mémoire d'essai ou une copie (tests, bac à sable) n'est jamais reliée à Obsidian :
    sinon ses souvenirs iraient dans le vrai coffre, et le vrai coffre dans la mémoire d'essai."""
    try:
        import jarvis_config
        import jarvis_memoire as M
        import jarvis_profils
        ident = jarvis_profils.actif()
        attendu = (jarvis_config.chemin("profils", ident, "memoire.json") if ident
                   else jarvis_config.chemin("memoire.json"))
        return os.path.normcase(os.path.realpath(M.FICHIER)) == os.path.normcase(os.path.realpath(attendu))
    except Exception:
        return False


def processus_principal():
    """Vrai seulement dans le Jarvis qui tourne (le réacteur). Une autre fenêtre lancée à part (aide, guide, outil du
    créateur, essais) garderait une copie figée de la mémoire : en réécrivant les notes avec, elle ferait croire au vrai
    Jarvis que des souvenirs ont été effacés. Elle ne synchronise donc jamais."""
    principal = sys.modules.get("__main__")
    nom = os.path.basename(str(getattr(principal, "__file__", "") or "")).lower()
    return nom in ("jarvis_reacteur.py", "jarvis_claude.py") or "jarvis_reacteur" in sys.modules


def coffre_actif():
    """Le coffre où tenir la mémoire, ou None (Obsidian pas installé, notes pas activées, dossier introuvable, invité,
    pas la vraie mémoire du profil, ou pas le Jarvis principal)."""
    try:
        if not processus_principal() or not memoire_officielle():
            return None
        r = O.reglages()
        if not r["actif"] or not os.path.isdir(r["dossier"]) or _invite():
            return None
        if not O.obsidian_installe():
            return None
        return r["dossier"]
    except Exception:
        return None


# ---------- où ----------

def _nom_fichier(texte):
    return re.sub(r'[\\/:*?"<>|#^\[\]]', "", texte).strip(" .") or "Sans nom"


def dossier_memoire(coffre):
    nom = NOM_NOTE
    try:
        import jarvis_profils
        ident = jarvis_profils.actif()
        if ident:
            prenom = (jarvis_profils._lire().get(ident) or {}).get("prenom") or ident
            nom += " - " + _nom_fichier(prenom)
    except Exception:
        pass
    return os.path.join(coffre, nom)


def chemin_note(coffre):
    """La note d'accueil de la mémoire (celle qu'on ouvre)."""
    dossier = dossier_memoire(coffre)
    return os.path.join(dossier, os.path.basename(dossier) + ".md")


def ancienne_note(coffre):
    """La note unique d'avant le 30/11/2026 au soir (« Mémoire de Jarvis.md » à la racine du coffre)."""
    return dossier_memoire(coffre) + ".md"


def _a_la_corbeille(coffre, chemin):
    """Range une note dans la corbeille d'Obsidian (dossier .trash du coffre) au lieu de la supprimer."""
    corbeille = os.path.join(coffre, ".trash")
    os.makedirs(corbeille, exist_ok=True)
    base, ext = os.path.splitext(os.path.basename(chemin))
    cible, n = os.path.join(corbeille, base + ext), 1
    while os.path.exists(cible):
        n += 1
        cible = os.path.join(corbeille, f"{base} {n}{ext}")
    os.replace(chemin, cible)


# ---------- lire ----------

def sans_liens(texte):
    """« mon fils [[Léo]] » -> « mon fils Léo » ; « [[Léo|mon fils]] » -> « mon fils »."""
    texte = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", texte)
    return re.sub(r"\[\[([^\]]+)\]\]", r"\1", texte)


def _corps(texte):
    """Le texte d'une note sans ses propriétés (le bloc --- … --- du début)."""
    if texte.startswith("---"):
        fin = texte.find("\n---", 3)
        if fin != -1:
            return texte[fin + 4:]
    return texte


def lignes_de(texte):
    """Les souvenirs d'une note : chaque ligne de liste (« - », « * », « + », case à cocher comprise), sans les liens."""
    lignes = []
    for brut in _corps(texte).splitlines():
        m = re.match(r"^\s*[-*+]\s+(?:\[[ xX]\]\s+)?(.+?)\s*$", brut)
        if m:
            t = " ".join(sans_liens(m.group(1)).split()).strip(" .,;:!?«»\"")
            if len(t) >= 3:
                lignes.append(t)
    return lignes


def _notes_de_theme(dossier):
    """{nom du thème: chemin} : les notes .md du dossier (pas l'accueil, pas les sous-dossiers)."""
    notes = {}
    if not os.path.isdir(dossier):
        return notes
    accueil = os.path.basename(dossier)
    for nom in os.listdir(dossier):
        chemin = os.path.join(dossier, nom)
        if nom.lower().endswith(".md") and os.path.isfile(chemin) and not os.path.islink(chemin):
            theme = nom[:-3]
            if theme != accueil:
                notes[theme] = chemin
    return notes


def _signature(dossier):
    """Ce qui change quand on touche une note de thème : leurs noms et leurs dates."""
    notes = _notes_de_theme(dossier)
    return "|".join(f"{n}:{os.path.getmtime(c):.3f}" for n, c in sorted(notes.items()))


# ---------- écrire ----------

def noms_a_relier(faits):
    """Les prénoms et noms à relier : les prénoms des profils, et les mots avec une majuscule au milieu d'un souvenir."""
    noms = set()
    try:
        import jarvis_profils
        noms |= {p.get("prenom", "") for p in jarvis_profils._lire().values() if p.get("prenom")}
    except Exception:
        pass
    for f in faits:
        mots = re.findall(r"[\wÀ-ÿœŒ'-]+", f["texte"])
        for i, mot in enumerate(mots):
            mot = mot.split("'")[-1].strip("-")
            if i and len(mot) >= 3 and mot[:1].isupper() and not mot.isupper() and mot not in _PAS_UN_LIEN:
                noms.add(mot)
    # seulement les noms vraiment cités dans un souvenir (un prénom de profil jamais cité ne crée pas de note)
    textes = " ".join(f["texte"] for f in faits)
    return {n for n in noms if n and n not in _PAS_UN_LIEN
            and re.search(r"(?<![\w])" + re.escape(n) + r"(?![\w])", textes)}


def avec_liens(texte, noms):
    """Entoure de liens [[…]] les noms cités (la première fois dans le souvenir)."""
    for nom in sorted(noms, key=len, reverse=True):
        texte = re.sub(r"(?<![\[\w])(" + re.escape(nom) + r")(?![\w\]])", r"[[\1]]", texte, count=1)
    return texte


def _proprietes(genre, **valeurs):
    lignes = ["---", f"jarvis: {genre}", f"tags: [{ETIQUETTE}]"]
    lignes += [f"{cle}: {json.dumps(val, ensure_ascii=False) if isinstance(val, str) else val}" for cle, val in valeurs.items()]
    return lignes + ["---"]


def _journaux(dossier):
    d = os.path.join(dossier, DOSSIER_JOURNAL)
    return sorted((f[:-3] for f in os.listdir(d) if f.endswith(".md")), reverse=True) if os.path.isdir(d) else []


def notes_voulues(faits, dossier):
    """{chemin: contenu} de toutes les notes tenues par Jarvis, d'après la mémoire. faits : dicts {"texte", "theme"?}."""
    import jarvis_memoire as M
    accueil = os.path.basename(dossier)
    noms = noms_a_relier(faits)
    ranges = M.ranger(faits)
    maintenant = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    voulues = {}
    par_nom = {}
    for theme, groupe in ranges:
        fichier = _nom_fichier(theme)
        lignes = _proprietes("thème", souvenirs=len(groupe), mis_a_jour=maintenant)
        lignes += [f"# {theme}", f"Fait partie de [[{accueil}]].", ""]
        lignes += ["- " + avec_liens(f["texte"], noms) for f in groupe]
        voulues[os.path.join(dossier, fichier + ".md")] = "\n".join(lignes) + "\n"
        for f in groupe:
            for nom in noms:
                if re.search(r"(?<![\w])" + re.escape(nom) + r"(?![\w])", f["texte"]):
                    par_nom.setdefault(nom, []).append((fichier, f["texte"]))
    # une note par personne ou chose : tout ce que Jarvis sait dessus (elle se complète à chaque nouveau souvenir)
    for nom, souvenirs in par_nom.items():
        lignes = _proprietes("lien", souvenirs=len(souvenirs), mis_a_jour=maintenant)
        lignes += [f"# {nom}", f"Ce que [[{accueil}|Jarvis]] sait sur {nom}. Note tenue par Jarvis : pour changer un "
                               "souvenir, modifie-le dans sa note de thème.", ""]
        lignes += [f"- {avec_liens(t, noms - {nom})}  · [[{theme}]]" for theme, t in souvenirs]
        voulues[os.path.join(dossier, DOSSIER_LIENS, _nom_fichier(nom) + ".md")] = "\n".join(lignes) + "\n"
    # l'accueil
    lignes = _proprietes("accueil", souvenirs=len(faits), themes=len(ranges), liens=len(par_nom), mis_a_jour=maintenant)
    lignes += [f"# {accueil}", "",
               "> Le cerveau de Jarvis : une note par thème, reliées entre elles et aux personnes et choses dont il se "
               "souvient. Ouvre la vue graphique d'Obsidian (bouton « Ouvrir la vue graphique », dans la barre de gauche) "
               "pour voir toute la toile. Cette page est tenue par Jarvis : pour changer sa mémoire, modifie les notes "
               "de thème.", ""]
    if not faits:
        lignes += ["_Jarvis n'a encore rien retenu. Dis-lui : « Jarvis, retiens que… », ou crée une note de thème ici "
                   "avec une ligne « - … »._", ""]
    lignes += ["## Thèmes"] + [f"- [[{_nom_fichier(t)}]] ({len(g)})" for t, g in ranges] + [""]
    if par_nom:
        lignes += ["## Personnes et choses"]
        lignes += [f"- [[{_nom_fichier(n)}]] ({len(par_nom[n])})" for n in sorted(par_nom, key=lambda n: (-len(par_nom[n]), n))]
        lignes += [""]
    journaux = _journaux(dossier)
    if journaux:
        lignes += ["## Ce que Jarvis a appris, jour après jour"] + [f"- [[{j}]]" for j in journaux[:30]] + [""]
    lignes += ["## Comment faire",
               "- Pour qu'il oublie : efface la ligne dans sa note de thème.",
               "- Pour qu'il retienne : ajoute une ligne « - … » dans une note de thème.",
               "- Pour changer de thème : déplace la ligne dans une autre note de thème.",
               "- Nouveau thème : crée une note dans ce dossier. Renommer une note renomme le thème.",
               "- Les notes « Personnes et choses » et le journal sont tenus par Jarvis : ils se complètent tout seuls."]
    voulues[os.path.join(dossier, accueil + ".md")] = "\n".join(lignes) + "\n"
    return voulues


def noter_au_journal(coffre, quoi, textes):
    """« Ce que Jarvis a appris aujourd'hui » : ajoute des lignes à la note du jour du journal (elle ne fait que grandir)."""
    if not textes:
        return
    dossier = os.path.join(dossier_memoire(coffre), DOSSIER_JOURNAL)
    os.makedirs(dossier, exist_ok=True)
    jour = datetime.date.today()
    chemin = os.path.join(dossier, "Appris le " + jour.strftime("%Y-%m-%d") + ".md")
    if not O._dans(coffre, chemin):
        return
    import jarvis_memoire as M
    noms = noms_a_relier([{"texte": t} for t in list(textes) + M.faits()])
    neuf = not os.path.exists(chemin)
    with open(chemin, "a", encoding="utf-8", newline="\n") as f:
        if neuf:
            f.write("\n".join(_proprietes("journal", jour=jour.strftime("%Y-%m-%d")))
                    + f"\n# Ce que Jarvis a appris le {jour.strftime('%d/%m/%Y')}\n"
                      f"Fait partie de [[{os.path.basename(dossier_memoire(coffre))}]].\n\n")
        heure = time.strftime("%H:%M")
        for t in textes:
            f.write(f"- {heure} · {quoi} : {avec_liens(t, noms)}\n" if quoi else f"- {heure} · {t}\n")


def effacer_traces(coffre, textes):
    """2.23 (n° 327, décision du 25/12/2026) : un souvenir oublié disparaît aussi du journal et de la corbeille d'Obsidian.
    Il reste seulement « un souvenir oublié », avec l'heure. Seules les lignes qui portent ce souvenir EXACT sont retirées."""
    import jarvis_memoire as M
    cles = [k for k in (M._simple(t) for t in textes) if len(k) >= 3]
    if not cles:
        return 0
    journal, corbeille = os.path.join(dossier_memoire(coffre), DOSSIER_JOURNAL), os.path.join(coffre, ".trash")
    retirees = 0
    for dossier in (journal, corbeille):
        if not os.path.isdir(dossier):
            continue
        for nom in os.listdir(dossier):
            chemin = os.path.join(dossier, nom)
            if not nom.endswith(".md") or not O._dans(coffre, chemin):
                continue
            if dossier == corbeille and not _est_de_jarvis(chemin):
                continue                             # une note à la personne : jamais touchée
            try:
                with open(chemin, encoding="utf-8", errors="replace") as f:
                    lignes = f.read().split("\n")
                gardees = []
                for l in lignes:
                    s = M._simple(re.sub(r"^\s*[-*]\s*(?:\d{1,2}:\d{2}\s*·\s*)?(?:(?:retenu|oublié)(?: \([^)]*\))?\s*:\s*)?", "", sans_liens(l)))
                    if not (l.lstrip().startswith(("-", "*")) and s in cles):
                        gardees.append(l)
                if len(gardees) != len(lignes):
                    retirees += len(lignes) - len(gardees)
                    if dossier == corbeille and not any(l.lstrip().startswith(("- ", "* ")) for l in gardees):
                        os.remove(chemin)            # une note de Jarvis, vidée par l'oubli
                    else:
                        _ecrire(chemin, "\n".join(gardees))
            except OSError as erreur:
                print("Mémoire dans Obsidian (oubli) :", type(erreur).__name__)
    return retirees


def _noter_oublis(coffre, textes):
    """Le journal garde l'heure de l'oubli, jamais le texte."""
    if textes:
        effacer_traces(coffre, textes)
        noter_au_journal(coffre, None, ["un souvenir oublié"] * len(textes))


def _ecrire(chemin, texte):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    provisoire = chemin + ".tmp"
    with open(provisoire, "w", encoding="utf-8", newline="\n") as f:
        f.write(texte)
    os.replace(provisoire, chemin)


def _est_de_jarvis(chemin):
    """Une note écrite par Jarvis (propriété « jarvis: … ») : il peut la réécrire ou la ranger à la corbeille."""
    try:
        with open(chemin, encoding="utf-8", errors="replace") as f:
            debut = f.read(300)
        return bool(re.match(r"---\s*\njarvis:\s*(thème|lien|accueil)", debut))
    except OSError:
        return False


def _sans_date(texte):
    return re.sub(r"(?m)^mis_a_jour: .*$", "", texte or "")


# ---------- synchroniser ----------

def _faits_actuels(complets=False):
    import jarvis_memoire as M
    faits = [f for f in reversed(M.tous()) if not f["perime"]]                 # du plus ancien au plus récent
    return faits if complets else [f["texte"] for f in faits]


def _themes_montres():
    """{souvenir simplifié: nom de la note de thème où Jarvis l'a rangé}."""
    import jarvis_memoire as M
    return {M._simple(f["texte"]): _nom_fichier(nom) for nom, groupe in M.ranger(_faits_actuels(True)) for f in groupe}


def _reprendre_ancienne_note(coffre, compte):
    """La note unique d'avant : ce qu'on y avait ajouté est retenu, puis elle va à la corbeille d'Obsidian."""
    import jarvis_memoire as M
    ancienne = ancienne_note(coffre)
    if not os.path.isfile(ancienne):
        return
    with open(ancienne, encoding="utf-8", errors="replace") as f:
        lues = lignes_de(f.read())
    deja = {M._simple(t) for t in _faits_actuels()}
    for t in lues:
        if M._simple(t) not in deja and M.retenir(t, "toi"):
            compte.append("repris de l'ancienne note : " + t)
    _a_la_corbeille(coffre, ancienne)
    compte.append("ancienne note rangée dans la corbeille d'Obsidian")


def synchroniser(force=False):
    """Un tour : lit tes changements dans les notes de thème (s'il y en a), puis réécrit les notes d'après la mémoire.
    Renvoie un petit compte rendu (texte), ou "" si rien n'a été fait."""
    global dernier_message
    if not _verrou.acquire(blocking=False):
        return ""                                   # un tour est déjà en cours
    try:
        coffre = coffre_actif()
        if not coffre:
            return ""
        import jarvis_memoire as M
        dossier = dossier_memoire(coffre)
        if not O._dans(coffre, dossier):
            return ""
        # Jarvis 2 : ni la mémoire ni aucune note n'a bougé depuis le dernier tour complet -> rien à faire (avant :
        # toutes les notes étaient recalculées et relues toutes les 4 s ; 8 % du temps de Jarvis au repos)
        notes = _notes_de_theme(dossier)
        maintenant_s = time.time()
        if not force and any(0 <= maintenant_s - os.path.getmtime(c) < CALME for c in notes.values()):
            return ""                               # tu es peut-être en train d'écrire : on repassera
        etat = O.etat_memoire()
        compte = []
        a_effacer = []
        if etat is not None and "fichiers" not in etat:
            etat = None                             # état de l'ancienne note unique : on repart de la mémoire
        _reprendre_ancienne_note(coffre, compte)
        if not force and not compte and _cle_tour(coffre, dossier) == _dernier_tour["cle"]:
            return ""
        simple = M._simple
        if notes and etat is not None and _signature(dossier) != etat.get("fichiers"):
            dans_notes = {}                         # {souvenir simplifié: (texte, thème)}
            for theme, chemin in sorted(notes.items()):
                with open(chemin, encoding="utf-8", errors="replace") as f:
                    for t in lignes_de(f.read()):
                        dans_notes.setdefault(simple(t), (t, theme))
            memoire = {simple(t): t for t in _faits_actuels()}
            avant = {simple(t): t for t in etat.get("lignes", [])}
            disparues = {theme for theme in etat.get("themes", []) if theme not in notes}
            retires = [t for k, t in avant.items() if k not in dans_notes]
            if disparues:                           # une note de thème supprimée : ses souvenirs ne sont pas oubliés
                montres = _themes_montres()
                retires = [t for t in retires if montres.get(simple(t)) not in disparues]
            if retires and ((not dans_notes and len(avant) >= 3) or (len(retires) >= 5 and len(retires) > len(avant) / 2)):
                compte.append(f"prudence : {len(retires)} lignes retirées d'un coup, la mémoire est gardée")
                retires = []
            oublies, appris = [], []
            for t in retires:
                vrai = memoire.get(simple(t))
                if vrai and M.oublier_exact(vrai):
                    oublies.append(vrai)
            for k, (t, theme) in dans_notes.items():
                if k not in avant and k not in memoire and M.retenir(t, "toi"):
                    appris.append(t)
            compte += ["un souvenir oublié" for _ in oublies] + ["retenu : " + t for t in appris]
            # une ligne dans une autre note de thème (ou une note renommée, ou nouvelle) : le thème suit
            montres = _themes_montres()
            vrais = {simple(t): t for t in _faits_actuels()}
            for k, (t, theme) in dans_notes.items():
                if k in vrais and montres.get(k) != theme:
                    if M.changer_theme(vrais[k], theme):
                        compte.append(f"rangé dans « {theme} » : {vrais[k]}")
            noter_au_journal(coffre, "retenu (ajouté dans Obsidian)", appris)
            _noter_oublis(coffre, oublies)
            a_effacer = oublies
        elif etat is not None:
            # changements venus de la voix (ou d'une conversation) depuis la dernière fois : au journal
            avant = {simple(t) for t in etat.get("lignes", [])}
            maintenant = _faits_actuels()
            noter_au_journal(coffre, "retenu", [t for t in maintenant if simple(t) not in avant])
            gardes = {simple(t) for t in maintenant}
            a_effacer = [t for t in etat.get("lignes", []) if simple(t) not in gardes]
            _noter_oublis(coffre, a_effacer)
        # réécrire les notes tenues par Jarvis (seulement celles qui changent)
        complets = _faits_actuels(True)
        voulues = notes_voulues(complets, dossier)
        for chemin, texte in voulues.items():
            if not O._dans(coffre, chemin):
                continue
            ancien = None
            if os.path.exists(chemin):
                with open(chemin, encoding="utf-8", errors="replace") as f:
                    ancien = f.read()
            if ancien is None or _sans_date(ancien) != _sans_date(texte):
                if ancien is None and not os.path.isdir(dossier):
                    compte.append("cerveau créé dans Obsidian")
                _ecrire(chemin, texte)
        # les notes de Jarvis qui ne servent plus (thème vidé, nom plus cité) : à la corbeille d'Obsidian
        liens = os.path.join(dossier, DOSSIER_LIENS)
        a_voir = list(_notes_de_theme(dossier).values())
        if os.path.isdir(liens):
            a_voir += [os.path.join(liens, f) for f in os.listdir(liens) if f.endswith(".md")]
        for chemin in a_voir:
            if chemin not in voulues and _est_de_jarvis(chemin):
                _a_la_corbeille(coffre, chemin)
        effacer_traces(coffre, a_effacer)                     # les notes rangées à l'instant dans la corbeille aussi
        O.garder_etat_memoire([f["texte"] for f in complets], _signature(dossier), themes=sorted(_notes_de_theme(dossier)))
        _dernier_tour["cle"] = _cle_tour(coffre, dossier)          # après les écritures : le prochain tour sait qu'il est à jour
        if compte:
            dernier_message = " ; ".join(compte)
            print("Mémoire dans Obsidian :", dernier_message)
        return "; ".join(compte)
    except Exception as erreur:
        print("Mémoire dans Obsidian :", erreur)
        return ""
    finally:
        _verrou.release()


_dernier_tour = {"cle": None}


def _cle_tour(coffre, dossier):
    """Empreinte de tout ce dont dépend un tour : la mémoire (en mémoire vive) et chaque fichier du dossier (nom, date,
    taille). Quelques millisecondes, au lieu de recalculer et relire toutes les notes."""
    import jarvis_memoire as M
    morceaux = [str(coffre), str(dossier), repr(M.faits())]
    for racine, _dossiers, fichiers in os.walk(dossier):
        for nom in fichiers:
            try:
                st = os.stat(os.path.join(racine, nom))
                morceaux.append(f"{racine}|{nom}|{st.st_mtime_ns}|{st.st_size}")
            except OSError:
                pass
    return hash("\n".join(morceaux))


def _veiller():
    while True:
        time.sleep(INTERVALLE)
        try:
            if coffre_actif():
                synchroniser()
        except Exception as erreur:
            print("Mémoire dans Obsidian (veille) :", erreur)


def demarrer():
    """Lance la veille des notes (une seule fois). Appelé par jarvis_memoire au premier chargement."""
    if _veilleur["lance"]:
        return
    _veilleur["lance"] = True
    threading.Thread(target=_veiller, daemon=True, name="memoire-obsidian").start()


def planifier():
    """La mémoire vient de changer : les notes seront réécrites dans un instant (sans bloquer Jarvis)."""
    demarrer()
    ancien = _minuteur["t"]
    if ancien:
        ancien.cancel()
    t = threading.Timer(1.0, synchroniser)
    t.daemon = True
    _minuteur["t"] = t
    t.start()


def ouvrir():
    """Ouvre l'accueil de la mémoire (dans Obsidian). Renvoie la réponse à dire, ou None si pas activé."""
    coffre = coffre_actif()
    if not coffre:
        return None
    synchroniser(force=True)
    note = chemin_note(coffre)
    if not os.path.exists(note):
        return None
    O.ouvrir_note(coffre, note)
    return ("J'ouvre ma mémoire dans Obsidian : une note par thème, reliées entre elles. Tu peux les modifier, "
            "j'en tiendrai compte.")
