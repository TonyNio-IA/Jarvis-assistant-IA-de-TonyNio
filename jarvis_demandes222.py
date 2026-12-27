# -*- coding: utf-8 -*-
"""Jarvis 2.22 : fermetures demandées dans les rapports et mal comprises.

- « ferme toutes les applications à part Roblox », « ferme tout sauf Chrome »
      -> la liste est dite, ce qui est nommé est gardé, rien n'est fermé sans un « oui » (avant : « ferme tout sauf Chrome »
         fermait Chrome). Si le programme à garder n'est pas trouvé, rien n'est fermé : le nom a pu être mal entendu.
- « Steam est ouvert en arrière-plan, ferme-le », « ferme Discord complètement »
      -> un programme connu qui tourne sans fenêtre est arrêté, après un « oui », et le résultat est vérifié
"""
import os
import re
import subprocess
import time

from jarvis_demandes218 import _FIN, _PEUX, _POLI, _tu
import jarvis_demandes218 as d218

_FERME = r"(?:ferme|fermes|fermez|fermer|quitte|quittes|quittez|quitter|arr[êe]te|arr[êe]tes|arr[êe]tez|arr[êe]ter|coupe|coupes|couper)"
_QUOI = r"(?:fen[êe]tres?|applications?|applis?|apps?|programmes?|logiciels?|trucs?|jeux|choses?)"
_SAUF = r"(?:sauf|[àa] part|hormis|except[ée]e?s?|[àa] l'exception d[eu]|en gardant|en laissant|sans fermer|mais (?:pas|garde|gardes|laisse|laisses))"
_TOUT_SAUF = re.compile(
    r"^" + _POLI + _PEUX + _FERME + r"(?:[- ]moi)?\s+"
    r"(?:tout(?: ce qui (?:est ouvert|tourne|est en cours))?|(?:tous|toutes|toute)\s+(?:(?:les|mes|ces|vos|tes)\s+)?(?:autres?\s+)?" + _QUOI + r")"
    r"(?:\s+(?:ouverte?s?|lanc[ée]e?s?|en cours|actives?|actifs?|qui (?:sont ouverte?s?|tournent)))*[ ,]+"
    + _SAUF + r"\s+(?P<garde>.{1,80}?)" + _FIN, re.I)
_ONGLETS_SAUF = re.compile(r"^" + _POLI + _PEUX + _FERME + r"(?:[- ]moi)?\s+(?:tous|toutes)\s+(?:(?:les|mes|ces)\s+)?(?:autres?\s+)?"
                           r"(?:onglets?|pages?|sites?)\b.*\b" + _SAUF + r"\b", re.I)
_CELLE_CI = re.compile(r"^(?:(?:la |cette |ma )?fen[êe]tre(?: active| actuelle| ouverte devant| devant)?|celle[- ](?:ci|l[àa])|celui[- ](?:ci|l[àa])|"
                       r"celle (?:qui est )?devant|[çc]a|cela)$", re.I)
_MOI = re.compile(r"^(?:toi|vous|jarvis|toi[- ]m[êe]me)$", re.I)
_SURNOMS = {"vs code": "visual studio code", "vscode": "visual studio code", "mon jeu": "le jeu", "internet": "navigateur"}


def _noms_a_garder(texte):
    noms = []
    for bout in re.split(r"\s*,\s*|\s+et\s+(?:aussi\s+)?|\s+ou\s+|\s*\+\s*", texte.strip(" .!?")):
        bout = re.sub(r"^(?:l'application|l'appli|le programme|le logiciel|le jeu|les|le|la|l'|mon|ma|mes)\s*(?=\S)", "", bout.strip(), flags=re.I) \
            if not re.fullmatch(r"(?:le|mon) jeu|(?:la|cette|ma) fen[êe]tre.*", bout.strip(), re.I) else bout.strip()
        if bout:
            noms.append(_SURNOMS.get(bout.lower(), bout))
    return noms


def _gardees(nom, ouvertes):
    """Les fenêtres de ce programme : [(hwnd, programme)], vide si on ne le trouve pas à coup sûr."""
    import jarvis_fenetres as f
    if _CELLE_CI.match(nom) or nom.lower() in ("le jeu", "mon jeu"):
        actif = f.active()
        cible = next((p for h, _t, p in ouvertes if h == actif), None)
    elif re.fullmatch(r"(?:navigateur|web)(?: internet)?", nom, re.I):
        import jarvis_extras
        return [(h, p) for h, _t, p in ouvertes if (p or "").lower() in jarvis_extras.NAVIGATEURS_FENETRES]
    else:
        serre = lambda x: re.sub(r"[^a-z0-9]", "", d218_sans_accents(x))
        voulu = serre(nom)
        cible = next((p for _h, _t, p in ouvertes if len(voulu) >= 3 and serre(p or "").startswith(voulu)), None)
        if cible is None:
            trouve = f.trouver(nom, f.SEUIL_FERMER)
            h = trouve[0] if isinstance(trouve, (tuple, list)) else trouve
            cible = next((p for h2, _t, p in ouvertes if h and h2 == h), None)
    return [(h, p) for h, _t, p in ouvertes if cible and (p or "").lower() == cible.lower()]


def d218_sans_accents(x):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(x or "").lower()) if unicodedata.category(c) != "Mn")


def fermer_sauf(t, confirmer):
    if _ONGLETS_SAUF.match(t):
        return _tu("Je ne sais pas fermer tous les onglets sauf un. Je n'ai rien fermé. Fais un clic droit sur l'onglet à garder, "
                   "puis choisis « Fermer les autres onglets ».",
                   "Je ne sais pas fermer tous les onglets sauf un. Je n'ai rien fermé. Faites un clic droit sur l'onglet à garder, "
                   "puis choisissez « Fermer les autres onglets ».")
    m = _TOUT_SAUF.match(t)
    if not m:
        return None
    noms = [n for n in _noms_a_garder(m.group("garde")) if not _MOI.match(n)]
    if d218._restreint():
        return d218._fermer_en_cours(confirmer)              # le refus habituel de ces profils
    try:
        ouvertes = d218._fenetres()
        garder, absents = set(), []
        for nom in noms:
            siennes = _gardees(nom, ouvertes)
            garder.update(h for h, _p in siennes)
            if not siennes:
                absents.append(nom)
    except Exception as erreur:
        print("Fermer sauf :", type(erreur).__name__, erreur)
        return "Je n'arrive pas à voir les programmes ouverts. Je n'ai rien fermé."
    if absents:
        quoi = " ni ".join("« " + a + " »" for a in absents)
        return _tu(f"Je ne vois pas {quoi} parmi les fenêtres ouvertes. Pour ne rien fermer par erreur, je n'ai rien fermé.",
                   f"Je ne vois pas {quoi} parmi les fenêtres ouvertes. Pour ne rien fermer par erreur, je n'ai rien fermé.")
    return d218._fermer_en_cours(confirmer, garder=garder)


# ---------------------------------------------------------------- un programme connu qui tourne sans fenêtre
# Seulement des programmes qu'on peut arrêter sans perdre de travail (jamais OBS, une sauvegarde ou un antivirus)
_FOND = {"steam": ("Steam", ("steam.exe",)), "discord": ("Discord", ("discord.exe",)), "discorde": ("Discord", ("discord.exe",)), "stim": ("Steam", ("steam.exe",)), "spotify": ("Spotify", ("spotify.exe",)),
         "epic games": ("Epic Games", ("epicgameslauncher.exe",)), "epic": ("Epic Games", ("epicgameslauncher.exe",)),
         "battle net": ("Battle.net", ("battle.net.exe",)), "battle.net": ("Battle.net", ("battle.net.exe",)),
         "ea": ("EA", ("eadesktop.exe",)), "ea app": ("EA", ("eadesktop.exe",)),
         "ubisoft connect": ("Ubisoft Connect", ("upc.exe", "ubisoftconnect.exe")), "ubisoft": ("Ubisoft Connect", ("upc.exe", "ubisoftconnect.exe")),
         "gog galaxy": ("GOG Galaxy", ("galaxyclient.exe",)), "gog": ("GOG Galaxy", ("galaxyclient.exe",)),
         "telegram": ("Telegram", ("telegram.exe",)), "teams": ("Teams", ("ms-teams.exe", "teams.exe"))}
_NOM_FOND = "(?P<nom>" + "|".join(re.escape(n) for n in sorted(_FOND, key=len, reverse=True)) + ")"
_EN_FOND = r"(?:en (?:arri[èe]re[- ]?plan|fond|t[âa]che de fond)|(?:pr[èe]s|[àa] c[ôo]t[ée]) de l'(?:horloge|heure))"
_FERMER_FOND = re.compile(r"^" + _POLI + _PEUX + _FERME + r"(?:[- ]moi)?\s+(?P<avant>(?:compl[èe]tement|totalement|vraiment|enti[èe]rement)\s+)?(?:l'application |l'appli |le programme )?" + _NOM_FOND
                          + r"(?P<fort>\s+(?:compl[èe]tement|totalement|vraiment|enti[èe]rement|pour de bon|(?:qui (?:est|tourne) (?:ouvert |lanc[ée] )?)?"
                          + _EN_FOND + r"))?" + _FIN, re.I)
_FOND_DIT = re.compile(r"^" + _POLI + _NOM_FOND + r"\s+(?:est|tourne|reste)(?:\s+(?:encore|toujours))?(?:\s+(?:ouvert|lanc[ée]|actif))?\s+" + _EN_FOND
                       + r"[ ,.;]*(?:et |donc |alors )?(?:tu peux |peux-tu )?" + _FERME + r"[- ](?:le|la)(?:[- ]moi)?" + _FIN, re.I)


def _processus(exes):
    import psutil
    trouves = []
    for p in psutil.process_iter(["name", "exe"]):
        if (p.info["name"] or "").lower() in exes:
            trouves.append(p)
    return trouves


def _arreter(nom, exes, attente=8.0):
    """Après le « oui » : arrête le programme et vérifie qu'il ne tourne plus."""
    if d218._restreint():
        return "Je n’ai rien fermé. Ce profil ne permet pas cette action."
    en_cours = _processus(exes)
    if not en_cours:
        return f"{nom} est déjà arrêté."
    steam = next((p.info.get("exe") for p in en_cours if nom == "Steam" and p.info.get("exe")), None)
    if steam and os.path.isfile(steam):                      # Steam sait s'arrêter proprement tout seul
        subprocess.Popen([steam, "-shutdown"], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    else:
        for p in en_cours:
            try:
                p.terminate()
            except Exception as erreur:
                print("Arrêt en arrière-plan :", type(erreur).__name__)
    fin = time.monotonic() + attente
    while time.monotonic() < fin:
        if not _processus(exes):
            return f"C'est fait : {nom} est complètement fermé."
        time.sleep(0.4)
    return f"J'ai demandé à {nom} de se fermer, mais il tourne encore. Je n'ai rien forcé de plus."


def fermer_en_fond(t, confirmer):
    dit = _FOND_DIT.match(t)
    m = dit or _FERMER_FOND.match(t)
    if not m:
        return None
    nom, exes = _FOND[m.group("nom").lower()]
    fort = bool(dit) or bool(m.group("fort")) or bool(m.groupdict().get("avant"))
    en_cours = _processus(exes)
    if not en_cours:
        return f"{nom} ne tourne pas sur ce PC : il n'y a rien à fermer." if fort else None
    if not fort and any((p or "").lower() + ".exe" in exes for _h, _t, p in d218._fenetres()):
        return None                                          # il a une fenêtre : la fermeture habituelle s'en charge
    if d218._restreint():
        return "La fermeture n’est pas disponible avec ce profil."
    if confirmer is None:
        return None
    import jarvis_contexte
    profil = jarvis_contexte.profil_actuel()
    confirmer(lambda: _arreter(nom, exes) if profil == jarvis_contexte.profil_actuel() else "Le profil a changé. Je n’ai rien fermé.")
    return _tu(f"{nom} tourne en arrière-plan. Tu veux que je le ferme complètement ? Dis oui.",
               f"{nom} tourne en arrière-plan. Voulez-vous que je le ferme complètement ? Dites oui.")


# ---------------------------------------------------------------- le réacteur : le retrouver, le cacher, le garder devant
_MOI_AUSSI = r"(?:ton (?:widget|r[ée]acteur|cercle|rond|interface|affichage|logo|ic[ôo]ne)|ta (?:fen[êe]tre|boule))"
_MONTRE = re.compile(r"^" + _POLI + _PEUX + r"(?:montre|montres|affiche|affiches|remontre|r[ée]affiche)(?:[- ]toi|[- ]moi " + _MOI_AUSSI + r"| " + _MOI_AUSSI + r")(?: [àa] l'[ée]cran| devant| sur (?:mon |le )?bureau)?" + _FIN
                     + r"|^" + _POLI + r"(?:je (?:ne )?te vois (?:pas|plus)|(?:t'es|tu es|es[- ]tu) (?:pass[ée]e? )?o[ùu]|o[ùu] (?:es[- ]tu|tu es|t'es|est ton (?:r[ée]acteur|widget)|tu te caches)|(?:r[ée])?apparais|"
                     r"sors de ta cachette|(?:ne te cache|te cache) plus)(?: sur (?:mon |l'|le )?(?:[ée]cran|bureau))?" + _FIN, re.I)
_CACHE = re.compile(r"^" + _POLI + _PEUX + r"(?:(?:cache|caches|masque|masques|camoufle|minimise|minimalise|planque)(?:[- ]toi| " + _MOI_AUSSI + r")|(?:te |t')(?:cacher|masquer|camoufler|minimiser)|rends[- ]toi invisible|disparais"
                    r"|(?:enl[èe]ve|retire|vire)[- ]toi (?:de l'[ée]cran|du bureau))(?: (?:du|de l'|de mon|sur le|sur mon) ?(?:bureau|[ée]cran))?" + _FIN, re.I)
_DEVANT = re.compile(r"^" + _POLI + r"(?:" + _PEUX + r"|(?:tu|vous) (?:ne |n')?(?:peux|pourrais|pouvez|veux) pas )" + r"(?:reste|rester|restes|mets[- ]toi|te mettre|passe|garde[- ]toi|sois)(?: (?:toujours|tout le temps))? (?:au|en) premier plan(?: (?:tout le temps|toujours))?" + _FIN
                     + r"|^" + _POLI + _PEUX + r"(?:reste|rester)(?: toujours)? devant(?: (?:les|toutes les) (?:autres )?fen[êe]tres| tout| tout le temps)?" + _FIN, re.I)
_DERRIERE = re.compile(r"^" + _POLI + _PEUX + r"(?:(?:ne )?reste (?:pas|plus) (?:au premier plan|devant)|(?:mets[- ]toi|te mettre|passe|reste) (?:en arri[èe]re[- ]plan|derri[èe]re(?: les (?:autres )?fen[êe]tres)?|en second plan))" + _FIN, re.I)
_TAILLE = re.compile(r"^" + _POLI + _PEUX + r"(?P<v>r[ée]tr[ée]cis|r[ée]duis|diminue|agrandis|grossis|[ée]largis)(?:[- ]toi| (?:la taille de )?" + _MOI_AUSSI + r")(?:,? je t'ai dit)?" + _FIN, re.I)


def _ou(x, y, largeur, hauteur, liste):
    import jarvis_placement as p
    i = p._ecran_de(x, y, largeur, hauteur, liste)
    g, h, d, b = liste[i]["zone"]
    fx, fy = (x + largeur / 2 - g) / max(1, d - g), (y + hauteur / 2 - h) / max(1, b - h)
    place = " ".join(m for m in ("en haut" if fy < 0.36 else "en bas" if fy > 0.64 else "", "à gauche" if fx < 0.36 else "à droite" if fx > 0.64 else "") if m) or "au milieu"
    if len(liste) == 1:
        return place + " de l'écran"
    return place + (" de l'écran principal" if liste[i]["principal"] else f" de l'écran {i + 1}")


def reacteur(t, affichage=None, liste=None):
    """affichage et liste : pour les essais (une fausse fenêtre, de faux écrans)."""
    if re.search(r"\b(?:chanson|musique|vid[ée]o|photo|image|site|page|appli\w*)\b", t):
        return None
    m = _TAILLE.match(t)
    if m:
        import jarvis_demandes
        return jarvis_demandes.taille("agrandis toi" if m["v"][:2] in ("ag", "gr", "él", "el") else "jarvis plus petit")
    devant, derriere = _DEVANT.match(t), _DERRIERE.match(t)
    if devant or derriere:
        if d218._restreint():
            return "Ce réglage n'est pas disponible avec ce profil."
        import jarvis_reglages_ui
        jarvis_reglages_ui.regler("devant", bool(devant), annulable=True)
        return (_tu("C'est fait : je reste devant les autres fenêtres. Pour revenir comme avant, dis : passe derrière.",
                    "C'est fait : je reste devant les autres fenêtres. Pour revenir comme avant, dites : passe derrière.") if devant else
                _tu("C'est fait : je reste sur le bureau, derrière les fenêtres. Dis « montre-toi » pour me voir.",
                    "C'est fait : je reste sur le bureau, derrière les fenêtres. Dites « montre-toi » pour me voir."))
    montre, cache = _MONTRE.match(t), _CACHE.match(t)
    if not (montre or cache):
        return None
    import jarvis_placement as p
    aff = affichage or p._affichage()
    if aff is None or not getattr(aff, "hwnd", None):
        return "Je n'arrive pas à trouver mon réacteur à l'écran pour le moment."
    try:
        if cache:
            if d218._restreint():
                return "Je reste visible avec ce profil."
            aff._montre_jusqua, aff._cachee = 0, True
            if affichage is None:
                import ctypes
                p._u32().ShowWindow(ctypes.c_void_p(aff.hwnd), 0)
            return _tu("Je me cache. Je t'écoute toujours : dis « Jarvis, montre-toi » pour me revoir. Je reviens aussi au prochain démarrage.",
                       "Je me cache. Je vous écoute toujours : dites « Jarvis, montre-toi » pour me revoir. Je reviens aussi au prochain démarrage.")
        liste = p.ecrans() if liste is None else liste
        x, y, largeur, hauteur = aff.rectangle() if hasattr(aff, "rectangle") else p._rectangle(aff)
        nx, ny, _i, refus = p.calculer({"ecran": None, "h": None, "v": None}, x, y, largeur, hauteur, liste)
        if refus:
            return "Je n'arrive pas à lire la liste des écrans pour le moment."
        aff._cachee, aff._montre_jusqua = False, time.time() + 60
        if hasattr(aff, "deplacer"):
            aff.deplacer(nx, ny)
        else:
            import ctypes
            p._u32().ShowWindow(ctypes.c_void_p(aff.hwnd), 8)                     # visible, sans prendre le clavier
            p._u32().SetWindowPos(aff.hwnd, ctypes.c_void_p(-1), int(nx), int(ny), 0, 0, 0x0001 | 0x0010)
        ou = _ou(nx, ny, largeur, hauteur, liste)
        import jarvis_affichage
        if getattr(jarvis_affichage, "TOUJOURS_DEVANT", False):
            return f"Me voilà, {ou}."
        return _tu(f"Me voilà, {ou}. Je passe devant pendant une minute. Pour me garder devant, dis : reste au premier plan.",
                   f"Me voilà, {ou}. Je passe devant pendant une minute. Pour me garder devant, dites : reste au premier plan.")
    except Exception as erreur:
        print("Réacteur (montrer, cacher) :", type(erreur).__name__, erreur)
        return "Je n'arrive pas à bouger mon réacteur pour le moment."


# ---------------------------------------------------------------- écrire dans le bloc-notes
_BLOC = r"(?:un |le |mon |une )?(?:nouveau |nouvelle )?bloc[- ]?notes?"
_ECRIS = r"(?:(?:et |puis |,|pour )+\s*(?:tu )?(?:y )?|tu )?(?:[ée]cri[st]?|[ée]crire|est [ée]crit|note|noter|marque|tape)(?:[- ](?:moi|y))?"
_NOTE_1 = re.compile(r"^" + _POLI + _PEUX + r"(?:ouvre|ouvrir|lance|prends)(?:[- ]moi)? " + _BLOC + r"[ ,]+" + _ECRIS + r"[ ,:]+(?:(?:dedans|dessus)[ ,:]+)?(?P<x>.{2,350}?)\s*(?:dedans|dessus)?[.!]*$", re.I)
_NOTE_2 = re.compile(r"^" + _POLI + _PEUX + r"(?:[ée]cris|[ée]crire|note|noter|marque|tape)(?:[- ]moi)? dans " + _BLOC + r"[ ,:]+(?P<x>.{2,350}?)[.!]*$", re.I)
_NOTE_3 = re.compile(r"^" + _POLI + _PEUX + r"(?:[ée]cris|[ée]crire|note|noter|marque|tape)(?:[- ]moi)? (?P<x>.{2,350}?) dans " + _BLOC + r"[.!]*$", re.I)


def est_note(brut):
    b = str(brut or "").replace("’", "'").strip()
    from jarvis_tablette_base import telephone_demande
    if _TELEPHONE.match(b) or telephone_demande(b) or _CASQUE.match(b) or any(q.match(b) for q in (_ENREGISTRE_Q, _AUTRES_Q, _PRO_Q)) or (_ECOUTE_Q.match(b) and " si " in b):              # « si je t'installe sur mon téléphone… » : pas une condition
        return True
    return bool(_NOTE_1.match(b) or _NOTE_2.match(b) or _NOTE_3.match(b))


def ecrire_note(brut, maintenant=None):
    """« ouvre un bloc-notes et écris … » : une note rangée dans Documents, puis ouverte (avant : le bloc-notes restait vide)."""
    m = _NOTE_1.match(brut) or _NOTE_2.match(brut) or _NOTE_3.match(brut)
    if not m or re.fullmatch(r"(?:que|quelque chose|un texte|du texte|[çc]a|ceci)", m["x"].strip(), re.I):
        return None
    if d218._restreint():
        return "Je n'écris pas de fichier avec ce profil."
    import jarvis_actions_bureau as b
    texte = re.sub(r"^(?:que |qu')", "", m["x"].strip(" ,:«»\""), flags=re.I)
    texte = texte[:1].upper() + texte[1:]
    try:
        dossier = b._emplacement("documents")
        base = time.strftime("Note du %d-%m-%Y à %Hh%M", time.localtime(maintenant))
        for n in range(1, 50):
            chemin = os.path.join(dossier, base + (f" ({n})" if n > 1 else "") + ".txt")
            try:
                with open(chemin, "x", encoding="utf-8-sig") as f:      # « x » : jamais écrire par-dessus un fichier
                    f.write(texte + "\n")
                break
            except FileExistsError:
                continue
        else:
            raise OSError("trop de notes à la même minute")
    except Exception as erreur:
        print("Note :", type(erreur).__name__)
        return "Je n'ai pas pu écrire la note dans les documents de ce PC. Rien n'a été écrit."
    if not b._en_essai():
        try:
            subprocess.Popen(["notepad.exe", chemin])
        except OSError:
            return "La note est écrite dans Documents, mais je n'ai pas pu l'ouvrir."
    return "C'est écrit dans le bloc-notes. La note est rangée dans Documents."


# ---------------------------------------------------------------- « ouvre Chrome sur mon deuxième écran »
_SUR_ECRAN = re.compile(r"^" + _POLI + _PEUX + r"(?:ouvre|ouvrir|lance|lancer|d[ée]marre|d[ée]marrer)(?:[- ]moi)? (?P<x>.{2,60}?) (?:sur|dans) (?:mon |le |l'|l’)?"
                        r"(?P<ou>(?:premier|deuxi[èe]me|second|troisi[èe]me|1er|[23](?:e|[èe]me)|autre) [ée]cran|"
                        r"[ée]cran (?:(?:num[ée]ro )?(?:[123]|un|deux|trois)|secondaire|principal|vertical|horizontal|"
                        r"(?:en )?(?:portrait|paysage)|(?:(?:de |[àa] )?(?:gauche|droite))))" + _FIN, re.I)


def _destination(ou, zones, principal):
    """Numérotation du réacteur, de gauche à droite puis de haut en bas. Aucune supposition si ambigu."""
    import unicodedata
    mots = "".join(c for c in unicodedata.normalize("NFD", ou.lower()) if not unicodedata.combining(c)).split()
    if not zones:
        return None
    for i, formes in enumerate((("premier", "1er", "1", "un"), ("deuxieme", "second", "2e", "2eme", "2", "deux"),
                               ("troisieme", "3e", "3eme", "3", "trois"))):
        if any(m in formes for m in mots):
            return zones[i][4] if i < len(zones) else None
    if "principal" in mots:
        choix = [z for z in zones if z[4] == principal]
    elif "secondaire" in mots or "autre" in mots:
        choix = [z for z in zones if z[4] != principal]
    elif mots[-1] in ("droite", "gauche"):
        bord = max(z[2] for z in zones) if mots[-1] == "droite" else min(z[0] for z in zones)
        choix = [z for z in zones if z[2 if mots[-1] == "droite" else 0] == bord]
    elif mots[-1] in ("portrait", "vertical"):
        choix = [z for z in zones if z[3] - z[1] > z[2] - z[0]]
    elif mots[-1] in ("paysage", "horizontal"):
        choix = [z for z in zones if z[2] - z[0] > z[3] - z[1]]
    else:
        return None
    return choix[0][4] if len(choix) == 1 else None


def _fenetre_ouverte(nom, avant, attente=15.0):
    """Ne jamais choisir une fenêtre étrangère au seul motif qu'elle vient d'apparaître."""
    import jarvis_fenetres as f
    debut = time.monotonic()
    while time.monotonic() - debut < attente:
        time.sleep(0.4)
        visibles = f.fenetres()
        neuves = [(h, f._noms(t, p)) for h, t, p in visibles if h not in avant]
        trouvee = f.meilleur(nom, neuves, f.SEUIL) if neuves else None
        if trouvee is not None:
            time.sleep(0.6)
            return trouvee
        if avant and time.monotonic() - debut >= 2:
            anciennes = [(h, f._noms(t, p)) for h, t, p in visibles if h in avant]
            trouvee = f.meilleur(nom, anciennes, f.SEUIL_FERMER) if anciennes else None
            if trouvee is not None:
                return trouvee
    return f.trouver(nom, f.SEUIL_FERMER)


def _deplacer_apres(nom, avant, cible):
    try:
        import jarvis_fenetres as f
        h = _fenetre_ouverte(nom, avant)
        if h is not None and not d218._restreint() and f._ecran_de(h) != cible:
            f.vers_autre_ecran(h, cible=cible)
    except Exception as erreur:
        print("Ouverture sur l'autre écran :", type(erreur).__name__)


def ouvrir_autre_ecran(t):
    m = _SUR_ECRAN.match(t)
    if not m:
        return None
    if d218._restreint():
        return "Le déplacement des fenêtres n'est pas disponible avec ce profil."
    import ctypes
    import threading
    import jarvis_commandes
    import jarvis_fenetres as f
    nom = m["x"].strip()
    zones = f.ecrans()
    if not zones:
        return "Je n'arrive pas à identifier les écrans pour le moment."
    if len(zones) > 1:
        f.user32.MonitorFromPoint.restype = ctypes.c_void_p
        principal = f.user32.MonitorFromPoint(ctypes.wintypes.POINT(0, 0), 1)
        cible = _destination(m["ou"], zones, principal)
        if cible is None:
            return f"Je vois {len(zones)} écrans. Sur quel numéro d'écran faut-il ouvrir {nom} ?"
        avant = {h for h, _t, _p in f.fenetres()}
    reponse = jarvis_commandes._commande_ouvrir("ouvre " + nom)
    if not reponse or not re.search(r"j'(?:ouvre|affiche|lance)|c'est ouvert", str(reponse), re.I):
        return reponse
    if len(zones) == 1:
        return str(reponse).rstrip(". ") + ". Je ne vois qu'un seul écran sur ce PC : la fenêtre reste ici."
    threading.Thread(target=_deplacer_apres, args=(re.sub(r"^(?:le |la |les |l'|mon |ma )", "", nom), avant, cible),
                     daemon=True, name="autre-ecran").start()
    numero = next(i for i, z in enumerate(zones, 1) if z[4] == cible)
    lieu = "l'autre écran" if len(zones) == 2 and cible != principal else f"l'écran {numero}"
    return str(reponse).rstrip(". ") + f". Je vais essayer de placer la fenêtre sur {lieu}."


# ---------------------------------------------------------------- « crée un fichier sur le bureau »
_FICHIER = re.compile(r"^" + _POLI + _PEUX + r"(?:cr[ée]{1,2}[rsz]?|fais|faire|ajoute|mets)(?:[- ]moi)? (?:un |le )?(?:nouveau )?(?:fichier|document)(?: (?:texte|txt|bloc[- ]?notes?))?"
                      r"(?: (?:vide|nomm[ée]|appel[ée]|intitul[ée]|qui s'appelle(?:ra)?|du nom de))?(?: (?P<x>.{1,60}?))? (?:sur (?:le |mon )(?P<bureau>bureau)|dans (?:mes |les |le dossier )?documents)" + _FIN, re.I)
_DOSSIER_SANS_NOM = re.compile(r"^" + _POLI + _PEUX + r"(?:cr[ée]{1,2}[rsz]?|fais|faire)(?:[- ]moi)? (?:un |le )?(?:nouveau )?dossier (?:sur (?:le |mon )bureau|dans (?:mes |les )?documents)" + _FIN, re.I)


def creer_fichier(brut):
    if _DOSSIER_SANS_NOM.match(brut):
        return _tu("Comment je l'appelle ? Dis par exemple : crée un dossier photos sur le bureau.", "Comment je l'appelle ? Dites par exemple : crée un dossier photos sur le bureau.")
    m = _FICHIER.match(brut)
    if not m or re.match(r"(?:word|excel|powerpoint|pdf|image|html?|python)\b", (m["x"] or "").strip(), re.I):
        return None                                          # un vrai document Word ou Excel n'est pas un fichier texte vide
    if d218._restreint():
        return "Je n'écris pas de fichier avec ce profil."
    import jarvis_actions_bureau as b
    nom = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", (m["x"] or "").strip(" .,«»'\"")).strip(" .")
    nom = re.sub(r"\.txt$", "", nom, flags=re.I)[:60].strip(" .") or "Nouveau document"
    if re.fullmatch(r"(?:con|prn|aux|nul|com\d|lpt\d)", nom, re.I):
        nom += " 1"                                          # noms interdits par Windows
    nom = nom[:1].upper() + nom[1:]
    ou = "bureau" if m["bureau"] else "documents"
    try:
        dossier = b._emplacement(ou)
        for n in range(1, 100):
            chemin = os.path.join(dossier, nom + (f" ({n})" if n > 1 else "") + ".txt")
            try:
                open(chemin, "x", encoding="utf-8").close()  # « x » : jamais écrire par-dessus un fichier
                break
            except FileExistsError:
                continue
        else:
            raise OSError("trop de fichiers du même nom")
    except Exception as erreur:
        print("Fichier :", type(erreur).__name__)
        return "Je n'ai pas pu créer ce fichier. Rien n'a été écrit."
    if not b._en_essai():
        try:
            subprocess.Popen(["notepad.exe", chemin])
        except OSError:
            pass
    return f"C'est fait : le fichier « {os.path.basename(chemin)[:-4]} » est {'sur le bureau' if ou == 'bureau' else 'dans Documents'}."


_FOND_ECRAN = re.compile(r"^" + _POLI + _PEUX + r"(?:change|changer|modifie|modifier|choisir|remplace)(?:[- ]moi)? (?:de |mon |le |ton |l'image du |l'image de mon )?fond d'[ée]cran" + _FIN, re.I)


def fond_ecran(t):
    if not _FOND_ECRAN.match(t):
        return None
    if d218._restreint():
        return "Ce réglage n'est pas disponible avec ce profil."
    import jarvis_actions_bureau as b
    if not b._en_essai():
        try:
            os.startfile("ms-settings:personalization-background")
        except OSError:
            return "Je n'arrive pas à ouvrir la page du fond d'écran de Windows."
    return _tu("J'ouvre la page du fond d'écran de Windows : choisis ton image dedans. Je ne le change pas moi-même.",
               "J'ouvre la page du fond d'écran de Windows : choisissez votre image dedans. Je ne le change pas moi-même.")


# ---------------------------------------------------------------- « te connecter à mon téléphone », casque VR, VPN
_TEL = r"(?:t[ée]l[ée]phone|portable|smartphone|mobile|iphone|android|samsung)"
_TOI_VERS = (r"(?:(?:te |t'|toi )?(?:connecte[rs]?|relie[rs]?|lie[rs]?|installe[rs]?|mettre|met(?:s|tre)?|migre[rs]?|transf[ée]re[rs]?|avoir|utilise[rs]?|associe[rs]?)"
             r"(?:[- ]toi| jarvis)?|de connecter|t'avoir)")
_TELEPHONE = re.compile(r"^(?!.*\binstaller? jarvis\b)(?!.*\bcomment\b.*\binstaller?\b)" + _POLI + r"(?:" + _PEUX + r"|comment (?:je peux |puis-je |faire pour |on peut )?|est[- ]il possible de |(?:est[- ]ce )?(?:que c'est |c'est )?possible de |je (?:veux|voudrais|peux) |"
                        r"si je )?" + _TOI_VERS + r" (?:[àa]|sur|avec|au|vers|dans) (?:mon |le |un |ton )?" + _TEL + r"\b(?P<suite>.*)$", re.I)
_CASQUE = re.compile(r"^" + _POLI + r"(?:" + _PEUX + r"|est[- ]il possible de |(?:c'est )?possible de |je (?:veux|voudrais|peux) |si je )?" + _TOI_VERS
                     + r" (?:[àa]|sur|avec|dans) (?:mon |le |un |ton )?(?:casque (?:vr|de r[ée]alit[ée] virtuelle)|meta quest|oculus)\b.*$", re.I)
_VPN = re.compile(r"^" + _POLI + _PEUX + r"(?:mets|met|mettre|installe|installer|active|activer|lance|lancer) (?:moi )?(?:un |des |le |mon )?vpn" + _FIN, re.I)


_ATTENDS = re.compile(r"^(?:jarvis\W+)?(?:(?:non|oui|ok|euh)\W+)?attends?(?:[ ,.!]+(?:attends?|un peu|une? (?:seconde|minute|instant)|deux secondes|stp|s'il te pla[iî]t))*\W*$", re.I)
_CHAINE_SEULE = re.compile(r"^" + _POLI + r"(?:je (?:veux|voudrais) (?:regarder|voir)|ouvre|mets|montre)(?:[- ]moi)? (?:la|une) cha[iî]ne (?:sur )?(?:youtube|yt)" + _FIN, re.I)


_MOBILE_LOIN = re.compile(r"\b(?:[45]\s?g|hors (?:de )?(?:la maison|chez moi|du domicile)|loin de chez moi|"
                           r"(?:a |de |depuis )?l'exterieur|en deplacement|a distance|dehors|en voyage|en vacances|en voiture)\b")
def _guide_exterieur(t, confirmer):
    """Le QR code reste local. Une demande de réacteur ne doit jamais préparer Telegram."""
    if len(t)>215:
        return None
    s=t.casefold().replace("’","'").replace("é","e").replace("è","e").replace("à","a")
    if not _MOBILE_LOIN.search(s) or not re.search(r"\b(?:telephone|portable|smartphone|mobile|iphone|ipad|tablette|android)\b",s):
        return None
    if re.search(r"\b(?:telegram|sms|fichiers?|photos?|notifications?|voiture connectee|bluetooth|usb|appelle|desactive|coupe|partage de connexion)\b",s):
        return None
    if not re.search(r"\b(?:jarvis|reacteur|interface|connect\w*|reli\w*|utilis\w*|acces|qr|associer|t'avoir)\b",s):
        return None
    if d218._restreint():
        return "Seul un adulte peut configurer l’accès à distance."
    aide = ("Le PC doit rester allumé et éveillé, avec Jarvis lancé. À la maison, relier l’appareil au Wi-Fi et scanner le QR code. "
            "À l’extérieur, le QR code seul ne suffit pas. Si le VPN de la box est déjà configuré, le connecter sur l’appareil puis rouvrir Jarvis.")
    if confirmer is None or re.search(r"\b(?:reacteur|interface|ecran|qr|vpn|safari|tablette|ipad|ne|pas|sans)\b",s):
        return aide
    confirmer(lambda: __import__("jarvis_telegram_ui").commande("connecte telegram"))
    return aide + " Telegram permet aussi de discuter avec Jarvis par messages. Ouvrir le guide Telegram ?"


def ailleurs(t, confirmer):
    acces = _guide_exterieur(t, confirmer)
    if acces is not None:
        return acces
    if _ATTENDS.match(t):
        return _tu("D'accord, prends ton temps.", "D'accord, prenez votre temps.")
    if _CHAINE_SEULE.match(t):
        return _tu("Quelle chaîne ? Dis par exemple : regarde la chaîne Arte sur YouTube.", "Quelle chaîne ? Dites par exemple : regarde la chaîne Arte sur YouTube.")
    if _CASQUE.match(t):
        return _tu("Non, pas pour le moment : je fonctionne sur un PC Windows, et je n'ai pas d'application pour casque de réalité virtuelle.",
                   "Non, pas pour le moment : je fonctionne sur un PC Windows, et je n'ai pas d'application pour casque de réalité virtuelle.")
    m = _TELEPHONE.match(t)
    loin = re.search(r"\b(?:telegram|loin|dehors|ext[ée]rieur|d[ée]placement|voyage|vacances|travail|bureau|[45] ?g|voiture)\b", m["suite"], re.I) if m else None
    import jarvis_tablette                       # 2.24 : le téléphone passe par le même QR code que la tablette, plus par Telegram
    r = jarvis_tablette.commande_telephone(t, enfant=d218._restreint())
    if r:
        return r
    if m and not re.search(r"\b(?:wi-?fi|bluetooth|c[âa]ble|usb|fichiers?|photos?)\b", m["suite"]):
        if not loin:
            if d218._restreint():
                return "Pour me parler depuis un téléphone, il faut passer par un adulte de la maison."
            from jarvis_tablette_base import appareil_cite
            return jarvis_tablette.ouvrir_telephone(appareil_cite(t))
        if d218._restreint() or confirmer is None:
            return "Pour me parler depuis un téléphone, il faut passer par un adulte de la maison." if d218._restreint() else None
        # loin de la maison, le QR code ne suffit pas : Telegram, seulement proposé (avant, l'IA répondait « impossible »)
        confirmer(lambda: __import__("jarvis_telegram_ui").commande("connecte telegram"))
        return _tu("Je ne peux pas commander ton téléphone, mais tu peux me parler depuis lui, même loin de la maison : c'est gratuit, avec l'application Telegram. "
                   "Tu veux que j'ouvre le guide pas à pas ? Dis oui.",
                   "Je ne peux pas commander votre téléphone, mais vous pouvez me parler depuis lui, même loin de la maison : c'est gratuit, avec l'application Telegram. "
                   "Voulez-vous que j'ouvre le guide pas à pas ? Dites oui.")
    if _VPN.match(t):
        return _tu("Je n'ai pas de VPN, et je n'en installe pas moi-même. Si tu en as déjà un sur ce PC, dis « ouvre » suivi de son nom.",
                   "Je n'ai pas de VPN, et je n'en installe pas moi-même. Si vous en avez déjà un sur ce PC, dites « ouvre » suivi de son nom.")
    return None


# ---------------------------------------------------------------- les questions sur Jarvis lui-même (« je voulais savoir si toi tu m'écoutais »)
_VEUX_SAVOIR = (r"^" + _POLI + r"(?:(?:non|oui|euh|mais|alors)[ ,]+)*(?:(?:je (?:veux|voulais|voudrais|te demande|te demandais|me demande|me demandais)|j'aimerais|dis[- ]moi)"
                r"(?: juste| simplement)?(?: savoir)? si |est[- ]ce que )?")
_ECOUTE_Q = re.compile(_VEUX_SAVOIR + r"(?:toi |jarvis )?(?:tu|vous) m'(?:[ée]cout\w+|entend\w*)(?: (?:l[àa]|encore|toujours|bien))?" + _FIN, re.I)
_ENREGISTRE_Q = re.compile(_VEUX_SAVOIR + r"(?:quand (?:je|on) .{3,60}?[ ,]+)?(?:toi |jarvis )?(?:tu|vous) (?:m'|nous )(?:enregistr\w+|[ée]coutes? pour)(?: .{1,50}?)?" + _FIN, re.I)
_DONNEES_Q = re.compile(r"^" + _POLI + r"(?:quelles? (?:donn[ée]es?|informations?|infos?) (?:est[- ]ce que )?(?:tu|vous) (?:envoies?|envoyez|enregistres?|gardes?|collectes?)|"
                        r"(?:est[- ]ce que )?(?:tu|vous) (?:envoies?|envoyez) (?:mes donn[ée]es|ma voix|mes informations)(?: .{1,40}?)?)" + _FIN, re.I)
_AUTRES_Q = re.compile(_VEUX_SAVOIR + r"(?:(?:quelqu'un|une personne|une autre personne|d'autres (?:gens|personnes)|les autres)(?: d'autre)? (?:peut|pouvait|peuvent|pouvaient|pourrait) "
                       r"(?:t'activer|te parler|t'utiliser|te commander|te r[ée]veiller)|(?:tu|vous) (?:peux|pouvais|pourrais|ob[ée]is|ob[ée]issais|r[ée]ponds) (?:ob[ée]ir |r[ée]pondre )?[àa] "
                       r"(?:des (?:gens|personnes) autres|d'autres (?:gens|personnes)?|quelqu'un d'autre))(?: .{1,30}?)?" + _FIN, re.I)
_PRO_Q = re.compile(_VEUX_SAVOIR + r"(?:(?:le |un )?(?:compte|abonnement) (?:claude )?(?:pro|payant) (?:est|soit) (?:obligatoire|n[ée]cessaire)(?: pour .{1,60}?)?|claude (?:est|soit) (?:payant|gratuit))" + _FIN, re.I)


def questions_sur_moi(t):
    if len(t) > 160:
        return None
    if _ENREGISTRE_Q.match(t) or _DONNEES_Q.match(t):
        try:                                                 # la réponse dépend de ce que la personne a vraiment choisi
            import jarvis_rapports
            import jarvis_rapports_ui
            niveau = jarvis_rapports.niveau()
            audio = niveau == "complet" and jarvis_rapports_ui.conditions_vues() and not d218._restreint()
        except Exception:
            return None
        if audio:
            duree = "vingt" if jarvis_rapports.accord_long() else "dix"
            debut = _tu(f"Tu as choisi les rapports complets : mon créateur reçoit le texte de tes demandes et, quand j'en rate une dans une conversation ouverte par « Jarvis », un extrait audio de {duree} secondes au plus.",
                        f"Vous avez choisi les rapports complets : mon créateur reçoit le texte de vos demandes et, quand j'en rate une dans une conversation ouverte par « Jarvis », un extrait audio de {duree} secondes au plus.")
        elif niveau == "complet":
            debut = _tu("Aucun son de ta voix n'est envoyé. Avec les rapports complets, mon créateur reçoit le texte de tes demandes.",
                        "Aucun son de votre voix n'est envoyé. Avec les rapports complets, mon créateur reçoit le texte de vos demandes.")
        elif niveau == "technique":
            debut = _tu("Aucun son de ta voix n'est envoyé. Avec les rapports techniques, mon créateur reçoit des informations techniques, et le texte des seules demandes confiées à une IA ou qui ont fini en erreur.", "Aucun son de votre voix n'est envoyé. Avec les rapports techniques, mon créateur reçoit des informations techniques, et le texte des seules demandes confiées à une IA ou qui ont fini en erreur.")
        else:
            debut = _tu("Mon créateur ne reçoit ni ta voix ni tes phrases.", "Mon créateur ne reçoit ni votre voix ni vos phrases.")
        return debut + _tu(" Quand une IA comme Gemini te répond, elle reçoit le texte de ta demande. Tout se change dans les réglages, rubrique Vie privée.",
                           " Quand une IA comme Gemini vous répond, elle reçoit le texte de votre demande. Tout se change dans les réglages, rubrique Vie privée.")
    if _ECOUTE_Q.match(t):
        return _tu("Oui, je suis là et je t'écoute.", "Oui, je suis là et je vous écoute.")
    if _AUTRES_Q.match(t):
        return _tu("Oui : toute personne qui dit « Jarvis » près du micro peut me parler. Je peux apprendre à reconnaître ta voix, mais je ne sais pas encore ignorer celle des autres.",
                   "Oui : toute personne qui dit « Jarvis » près du micro peut me parler. Je peux apprendre à reconnaître votre voix, mais je ne sais pas encore ignorer celle des autres.")
    if _PRO_Q.match(t):
        return _tu("Non, rien de payant n'est obligatoire. Beaucoup de choses marchent sans aucun compte, et Gemini se branche gratuitement. Seul Claude demande un abonnement payant.",
                   "Non, rien de payant n'est obligatoire. Beaucoup de choses marchent sans aucun compte, et Gemini se branche gratuitement. Seul Claude demande un abonnement payant.")
    return None


_PLANTE = re.compile(r"^" + _POLI + r"(?:qu'est[- ]ce qui (?:vient de )?se passer?,? )?(?:est[- ]ce que )?(?:tu (?:as |viens de )?(?:plant[ée]r?|bugu?[ée]r?|crash[ée]r?|accrases?|bugs?|bugues?|plantes?|laggu?e?s?)|t'as (?:plant[ée]|bugu?[ée]|crash[ée]))"
                     r"(?: l[àa]| encore)?" + _FIN, re.I)


def etat_jarvis(t):
    if not _PLANTE.match(t):
        return None
    try:
        import psutil
        minutes = int((time.time() - psutil.Process().create_time()) // 60)
    except Exception:
        return None
    if minutes < 5:
        duree = "Je viens de démarrer, il y a moins de cinq minutes. J'ai peut-être redémarré après un problème."
    else:
        h, m = divmod(minutes, 60)
        duree = "Je tourne sans m'être arrêté depuis " + (f"{h} heure{'s' if h > 1 else ''}" if h else f"{m} minutes") + "."
    return duree + _tu(" Si quelque chose a bloqué, dis « signale un problème » et explique-le : mon créateur le lira.",
                       " Si quelque chose a bloqué, dites « signale un problème » et expliquez-le : mon créateur le lira.")


def commande(t, confirmer):
    """Appelée avant les autres fermetures, qui prendraient « tout sauf Chrome » pour « Chrome »."""
    brut = str(t or "").replace("’", "'").strip()
    t = brut.lower()
    if len(t) > 400:
        return None
    reponse = ecrire_note(brut) or creer_fichier(brut)
    if reponse or len(t) > 160:
        return reponse
    if re.search(r"\b(?:ferm|quitt|arr[êe]t|coup)", t):
        reponse = fermer_sauf(t, confirmer) or fermer_en_fond(t, confirmer)
    return reponse or ouvrir_autre_ecran(t) or reacteur(t) or fond_ecran(t) or ailleurs(t, confirmer) or etat_jarvis(t) or (questions_sur_moi(t) if " si " in t or not _ECOUTE_Q.match(t) else None)
