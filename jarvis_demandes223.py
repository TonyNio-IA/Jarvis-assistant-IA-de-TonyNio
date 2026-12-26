# -*- coding: utf-8 -*-
"""2.23 : demandes de tous les jours restées sans réponse en 2.22 (mode discret, fenêtres dites autrement, rappel répété sans
heure, sauvegarde à la voix, deuxième écran, capture retrouvée...). Même forme de réponse que jarvis_quotidien.repondre.
Aucune donnée n'est envoyée, et rien ici ne touche aux rapports."""
import datetime
import os
import re
import subprocess
import time

from jarvis_courant import plat

_attente = {"quoi": "", "quand": 0.0, "suite": ""}
_J = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
_MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
_NOMS = ("zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize dix-sept dix-huit dix-neuf vingt").split()
_APPLIS = r"(?:google )?chrome|edge|firefox|opera|brave|vivaldi|discord|word|excel|powerpoint|outlook|spotify|steam|vlc|le bloc-notes|bloc-notes|paint"
_PIECE = r"processeur|carte graphique|carte mere|memoire vive|ram|disque dur|adresse ip"
CAPTURES = os.path.join(os.path.expanduser("~"), "Pictures", "Jarvis")

_REDIRE = [(re.compile(a), b) for a, b in (
    (r"(?:vire|degage|enleve)(?:-moi| moi) (" + _APPLIS + r")", r"ferme \1"),
    (r"(?:remets?|mets?)(?:-moi)? (?:la |cette )?fenetre en grand", "agrandis la fenêtre"),
    (r"mets? (" + _APPLIS + r") (?:sur|dans) (?:la )?(?:moitie |partie )?(gauche|droite)(?: de l'ecran)?", r"mets \1 à \2"),
    (r"(?:passe|bascule|reviens|retourne) sur (" + _APPLIS + r")|(?:montre|affiche)(?:-moi)? (" + _APPLIS + r")", None),
    (r"(?:c'est quoi|dis-moi) (?:tous )?mes rappels", "quels sont mes rappels"),
    (r"quel jour (?:on sera|serons-nous|sera-t-on|ca tombe|sera) le (\d{1,2}|premier|1er) ([a-z]+)(?: (\d{4}))?", None),
    (r"(?:est-ce qu')?il (?:neige|neigera|va neiger) (demain|apres-demain|ce soir|cette semaine)", None),
    (r"c'est quoi (?:mon|ma) (" + _PIECE + r")", None),
    (r"(?:fais|lance)(?:-moi)? un test de (?:vitesse|debit)(?: internet)?", "teste le débit Internet"),
    (r"(?:ouvre|fais|cree)(?:-moi)? (?:un )?nouveau dossier", "crée un dossier"),
    (r"(?:ouvre|va sur) impots?\.? ?(?:point )?gouv", "ouvre impots.gouv.fr"),
    (r"(?:ouvre|lance|va sur)(?:-moi)? (?:le )?(?:site|reseau social|reseau|appli|application) x", "ouvre Twitter"),
    (r"ouvre (?:le )?(?:panneau|paneau) de (?:config|configue)", "ouvre le panneau de configuration"),
    (r"(?:mets|passe)(?: le| mon)? (?:pc|ordinateur|ordi) en (?:silencieux|muet|sourdine)", "coupe le son"),
)]


def _vous():
    try:
        import jarvis_caractere
        return jarvis_caractere.vouvoie()
    except Exception:
        return False


def _capture():
    """La dernière capture faite par Jarvis (dossier Images, Jarvis), ou None."""
    try:
        f = [e for e in os.scandir(CAPTURES) if e.name.lower().endswith(".png")]
        return max(f, key=lambda e: e.stat().st_mtime).path if f else None
    except OSError:
        return None


def _ouvrir(chemin):
    os.startfile(chemin)


def en_huit(jour, base=None):
    """« samedi en huit » : le samedi de la semaine d'après le prochain samedi."""
    base = base or datetime.date.today()
    ecart = (_J.index(jour) - base.weekday()) % 7 or 7
    return base + datetime.timedelta(days=ecart + 7)


def _reglages(page):
    import jarvis_demandes
    return jarvis_demandes._ouvrir_reglages(page)


def _sauver():
    try:
        import jarvis_reglages_ui
        chemin = jarvis_reglages_ui.sauvegarder()
        if os.path.getsize(chemin) > 0:
            return "C'est fait : la sauvegarde est dans Documents, dossier « Jarvis - sauvegardes »."
    except Exception as erreur:
        print("Sauvegarde à la voix :", type(erreur).__name__, erreur)
    return "Je n'ai pas réussi à faire la sauvegarde."


def _explorateur():
    sans = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.run(["taskkill", "/F", "/IM", "explorer.exe"], capture_output=True, creationflags=sans)
    time.sleep(1)
    subprocess.Popen(["explorer.exe"])
    return "J'ai relancé l'explorateur de Windows."


def _ecran():
    subprocess.Popen(["DisplaySwitch.exe", "/extend"])
    return "J'ai demandé à Windows d'étendre l'affichage sur les deux écrans. Si rien ne change, vérifie le câble et que l'écran est allumé."


def suite(texte, avant="", enfant=False, invite=False):
    """Avant toutes les commandes : la note attendue, et les corrections dites juste après un ajout à la liste.
    ("phrase", demande) | ("dire", réponse) | None."""
    t = " ".join(str(texte or "").replace("’", "'").split()).strip(" .!?")
    s = plat(t)
    if _attente["quoi"] == "note":
        _attente["quoi"] = ""
        if time.time() - _attente["quand"] < 60 and s:
            if re.fullmatch(r"(?:non|rien|annule|stop|laisse tomber|oublie)(?: .{0,15})?", s):
                return ("dire", "D'accord, je ne note rien.")
            return ("phrase", "note : " + t) if len(t.split()) > 1 else ("phrase", "note : penser à " + t)
    if re.fullmatch(r"(?:n')?ajoute (?:rien|plus rien)(?: a (?:la|ma) liste(?: de courses)?)?", s):
        return ("dire", "D'accord, je n'ajoute rien.")
    m = re.fullmatch(r"(?i)ajoute (?:à|a) (?:la|ma) liste(?: de courses| des courses)?,? ajoute (.+)", t)
    if m:
        return ("phrase", f"ajoute {m[1]} à la liste de courses")
    m = re.fullmatch(r"(?i)non,? pas (?:le |la |les |de |du |des |l'|d')([^,]+)", t)
    if m and re.match(r"ajoute|mets|rajoute|et (?:du|de|des)\b", plat(avant)) and "liste" in plat(avant) + " " + _attente["suite"]:
        return ("phrase", f"enlève {m[1]} de la liste de courses")
    m = re.fullmatch(r"(?i)(?:(?:apprends|retiens|note|sache) que )?(?:quand|si|lorsque) je (?:te )?dis (?:« ?)?(.+?)(?: ?»)?(?:,| :)? (?:tu |il faut que tu |alors )?"
                     r"(mets|ouvres?|lances?|fermes?|coupes?|baisses?|montes?|allumes?|éteins|joues?|affiches?) (.+)", t)
    if m and len(m[1].split()) <= 5 and not re.search(r"\b(?:ça|ca|cela|je) (?:veut|veux) dire\b", m[1], re.I):
        verbe = m[2].lower()
        verbe = verbe if verbe in ("mets", "éteins") else verbe.rstrip("s")
        reste = re.sub(r"(?i),? (?:et|puis|et puis|et ensuite) (?:tu )?(?=(?:mets|ouvre|lance|ferme|coupe|baisse|monte|allume|éteins|joue|affiche|dis|lis|donne)s?\b)", " puis ", m[3])
        return ("phrase", f"crée la routine {m[1]} avec {verbe} {reste}")
    _attente["suite"] = "liste" if re.search(r"\bliste\b", s) or (_attente["suite"] == "liste" and re.match(r"et (?:du|de|des|un|une)\b", s)) else (
        _attente["suite"] if _attente["quoi"] else "")
    return None


def repondre(texte, avant="", invite=False, enfant=False, sans_ia=True):
    t = " ".join(str(texte or "").replace("’", "'").split()).strip(" .!?")
    s = re.sub(r"^(?:(?:hey|ok|dis) )?jarvis ", "", plat(texte))
    if not s or len(s) > 200:
        return None
    if _attente["quoi"] and time.time() - _attente["quand"] < 60:
        quoi, suite = _attente["quoi"], _attente["suite"]
        _attente["quoi"] = ""
        if quoi == "heure" and re.fullmatch(r"(?:a |vers )?(?:\d{1,2} ?(?:h|heures?)(?: ?\d{2})?|midi|minuit|[a-z]+(?:-[a-z]+)? heures?(?: [a-z-]+)*)", s):
            return ("phrase", suite.format(re.sub(r"(?i)^(?:à|a|vers) ", "", t)))

    # --- dit autrement
    for motif, vers in _REDIRE:
        m = motif.fullmatch(s)
        if not m:
            continue
        if vers:
            return ("phrase", m.expand(vers))
        if "neig" in s:
            return ("phrase", f"quel temps fera-t-il {m[1].replace('apres', 'après')}")
        if s.startswith("quel jour"):
            return ("phrase", f"quel jour tombe le {m[1]} {m[2]}" + (f" {m[3]}" if m[3] else ""))
        if s.startswith("c'est quoi"):
            return ("phrase", re.sub(r"(?i)^c'est quoi (mon|ma)", lambda x: ("quel est " if x[1].lower() == "mon" else "quelle est ") + x[1], t))
        return ("phrase", "ouvre " + (m[1] or m[2]))

    # --- calculs et petites demandes
    m = re.fullmatch(r"(?:convertis |combien (?:font|fait) )?(\d+(?:[.,]\d+)?) ?(km/h|km h|kmh|kilometres?(?: a l'| par |/)heure|miles?(?: a l'| par )heure|mph) en (miles?|mph|km/h|km h|kilometres?)(?: ?(?:a l'|par |/)?h(?:eure)?)?", s)
    if m:
        n, vers_miles = float(m[1].replace(",", ".")), m[2].startswith("k")
        if vers_miles == m[3].startswith("m"):
            x = f"{n / 1.609344 if vers_miles else n * 1.609344:.0f}"
            return ("dire", f"{m[1]} {'kilomètres' if vers_miles else 'miles'} à l'heure, ça fait environ {x} {'miles' if vers_miles else 'kilomètres'} à l'heure.")
    m = re.fullmatch(r"compte jusqu'a (\d{1,2}|[a-z-]+)", s)
    if m:
        sans = [plat(x) for x in _NOMS]
        n = int(m[1]) if m[1].isdigit() else sans.index(m[1]) if m[1] in sans else 0
        if 1 <= n <= 20:
            return ("dire", ", ".join(_NOMS[1:n + 1]).capitalize() + ".")
        if n > 20:
            return ("dire", "Je compte jusqu'à vingt au maximum, sinon c'est long.")
    if re.fullmatch(r"prends (?:une )?note|(?:cree|fais|ajoute|ecris)(?:-moi)? une (?:nouvelle )?note", s) and not enfant:
        _attente.update(quoi="note", quand=time.time())
        return ("dire", "Je t'écoute : que faut-il noter ?")
    if re.fullmatch(r"(?:encore )?une autre|encore une", s) and re.search(r"\bblague\b|^(?:encore )?une autre$|^encore une$", plat(avant)):
        return ("phrase", "raconte une autre blague")

    # --- rappels : heure manquante, « en huit »
    m = re.fullmatch(r"(?i)(?:rappelle|rappelez)-moi (?:chaque|tous les) (" + "|".join(_J) + r")s? (de |d'|que )(.+)", t)
    if m and not re.search(r"\b(?:\d{1,2} ?h|heures?|midi|minuit)\b", s):
        _attente.update(quoi="heure", quand=time.time(), suite=f"rappelle-moi tous les {m[1].lower()}s à {{}} {m[2]}{m[3].replace('{', '').replace('}', '')}")
        return ("dire", f"À quelle heure, le {m[1].lower()} ?")
    m = re.search(r"(?i)\b(?:le )?(" + "|".join(_J) + r") en huit\b", t)
    if m and re.match(r"rappelle|j'ai (?:un )?(?:rendez|rdv)|ajoute|mets", s):
        d = en_huit(m[1].lower())
        date = f"le {m[1].lower()} {d.day} {_MOIS[d.month - 1]}"
        if re.fullmatch(r"rappelle-moi (?:le )?[a-z]+ en huit", s):
            return ("dire", f"Ce sera {date}. Que faut-il te rappeler, et à quelle heure ?")
        return ("phrase", t[:m.start()] + date + t[m.end():])

    # --- Jarvis lui-même
    m = re.fullmatch(r"(?:(active|allume|remets|desactive|coupe|enleve|arrete|quitte) (?:le |ton )?)?mode discret", s)
    if m and not enfant and not invite:
        import jarvis_reglages_ui
        oui = m[1] not in ("desactive", "coupe", "enleve", "arrete", "quitte")
        jarvis_reglages_ui.regler("discret", oui, annulable=True)
        return ("dire", "Le mode discret est activé : au repos, mon réacteur se fait plus petit." if oui else "Le mode discret est coupé : mon réacteur garde sa taille.")
    if re.fullmatch(r"(?:remets|reprends) (?:ton |le )?nom (?:de )?(?:jarvis|d'origine)|(?:re)?appelle-toi jarvis", s):
        import jarvis_nom_appel
        dit = jarvis_nom_appel.commande("reviens à ton nom d'origine", enfant, invite)
        return ("dire", dit) if isinstance(dit, str) and dit else ("dire", "Je m'appelle déjà Jarvis.")
    if re.fullmatch(r"(?:mets-toi|passe) en petit|(?:fais-toi|sois) plus petit", s):
        return ("phrase", "réduis-toi")
    if re.fullmatch(r"(?:quelle est|c'est quoi|dis-moi) ma ville|(?:quelle est )?ma ville c'est quoi", s) and not invite:
        import jarvis_commandes
        ville = jarvis_commandes.VILLE_DEFAUT
        return ("dire", f"Pour la météo, ta ville est {ville[0]}." if ville and ville[0] else "Tu ne m'as pas encore donné ta ville. Dis par exemple : ma ville est Toulouse.")
    if re.fullmatch(r"(?:change|modifie)(?: la| ma| une| mes)? routines?", s):
        return ("dire", "Pour changer une routine, redis-la en entier. Par exemple : quand je dis au travail, ouvre Word et mets de la musique.")

    # --- le PC
    if re.fullmatch(r"(?:ou est|ouvre|montre(?:-moi)?|retrouve) ma (?:derniere )?capture(?: d'ecran)?", s) and not invite:
        chemin = _capture()
        if not chemin:
            return ("dire", "Je ne trouve aucune capture faite par moi. Pour en faire une, dis : fais une capture d'écran.")
        _ouvrir(chemin)
        return ("dire", "J'ouvre ta dernière capture. Elle est dans tes images, dossier Jarvis.")
    if re.fullmatch(r"(?:remets|reaffiche) (?:toutes )?(?:les|mes) fenetres", s):
        return ("dire", "Dis-moi laquelle remettre, par exemple : ouvre Chrome. Pour les voir toutes, appuie sur les touches Windows et Tabulation.")
    if re.fullmatch(r"(?:mets? a jour|fais les mises? a jour de) (?:tous )?(?:mes |les )?(?:logiciels|programmes|applications|applis)", s) and not enfant and not invite:
        def magasin():
            _ouvrir("ms-windows-store://downloadsandupdates")
            return "J'ouvre les mises à jour du Microsoft Store. Clique sur « Rechercher les mises à jour »."
        return ("demander", magasin, "Je peux ouvrir les mises à jour du Microsoft Store. Les autres logiciels se mettent à jour depuis leur propre menu. J'ouvre ?")
    if re.fullmatch(r"(?:redemarre|relance) l'explorateur(?: de fichiers| windows| de windows)?", s) and not enfant and not invite:
        return ("demander", _explorateur, "Le Bureau va disparaître quelques secondes et les dossiers ouverts se fermeront. Je relance l'explorateur ?")
    if re.fullmatch(r"(?:branche|active|allume|utilise) (?:le |mon )?(?:deuxieme|second|2e) ecran|etends? (?:l'affichage|l'ecran)", s) and not enfant and not invite:
        return ("dire", _ecran())
    if re.fullmatch(r"(?:ouvre|lance)(?:-moi)? un jeu", s):
        return ("dire", "Quel jeu ? Dis par exemple « lance » suivi de son nom, ou « ouvre mes jeux Steam ».")
    if re.fullmatch(r"(?:passe|saute|zappe) (?:la |cette )?(?:pub|publicite|annonce)", s):
        return ("dire", "Je ne sais pas passer une publicité à ta place : le bouton « Ignorer » est dans la vidéo.")
    if re.fullmatch(r"(?:compresse|zippe) (?:le |mon |ce )?dossier(?: .+)?", s):
        return ("dire", "Je ne sais pas encore compresser un dossier. Fais un clic droit dessus, puis choisis de le compresser en fichier ZIP.")
    m = re.fullmatch(r"(?i)(?:[ée]cris[- ]moi|comment (?:on |tu |ça )?(?:s'|l')?[ée]cri(?:s|t|vez)|comment [ée]crire) (?:le nombre |le chiffre |le |la )?(\d[\d ]*)(?: (en (?:toutes )?lettres|en chiffres romains))?", t.strip(" .!?"))
    if m:
        return ("phrase", f"écris {m[1].strip()} {m[2] or 'en lettres'}")
    m = re.fullmatch(r"(?i)[ée]cris (?!.{1,30} en (?:toutes )?(?:lettres|chiffres)\b)(?!(?:un|une|des|le|la|les|l'|mon|ma|mes|à|a|au|aux|sur|dans|moi|lui|leur|ceci|sous|en|plus|moins|tout|ce|cette)\b|-)(.+)", t)
    if sans_ia and m and not enfant and not invite:
        return ("proposer", f"tape {m[1]}", f"J'écris « {m[1]} » dans la fenêtre devant ?")
    if sans_ia and re.fullmatch(r"resume(?:-moi)? (?:cette|la) page(?: web)?", s):
        return ("dire", "Pour résumer une page, il me faut une IA. Dis « branche une IA gratuite », et je te guide.")

    # --- vie privée et sauvegardes (n° 218), sans toucher aux rapports
    if re.fullmatch(r"(?:fais|cree|lance)(?:-moi)? une (?:sauvegarde|copie)(?: de (?:secours|securite))?(?: de (?:jarvis|toi|(?:tes|mes|tous tes|tous mes) (?:donnees|reglages|parametres|souvenirs)|ta memoire))?|"
                    r"(?:sauvegarde|enregistre une copie de)(?:-toi| (?:tes|mes|tous tes|tous mes) (?:donnees|reglages|parametres|souvenirs)| ta memoire)", s):
        return ("dire", "Les sauvegardes, c'est pour la personne qui gère ce PC." if enfant or invite else _sauver())
    if re.fullmatch(r"(?:restaure|remets|recupere) (?:(?:la |ma |ta |une )?(?:derniere )?sauvegarde(?: de jarvis| de (?:tes|mes) reglages)?|(?:tes|mes) reglages(?: sauvegardes| d'avant| de la sauvegarde))", s):
        if enfant or invite:
            return ("dire", "Les sauvegardes, c'est pour la personne qui gère ce PC.")
        ouvert = _reglages("Système")
        return ("dire", "J'ouvre mes réglages : à la ligne Sauvegarde, clique sur « Restaurer », puis choisis la plus récente." if ouvert else "Je n'arrive pas à ouvrir mes réglages.")
    if re.fullmatch(r"(?:efface|supprime) (?:toutes )?(?:mes|les) (?:donnees|informations)(?: personnelles)?", s):
        return ("dire", "Je n'ai rien effacé. Dis-moi quoi : « efface ta mémoire », « efface mes notes », « annule tous mes rappels » ou « oublie ma voix ».")
    return None
