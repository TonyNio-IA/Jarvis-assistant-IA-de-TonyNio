# -*- coding: utf-8 -*-
"""
JARVIS 2.17 (objectif 9) - ouvrir un navigateur sur le PROFIL demandé (Chrome, Edge, Brave, Vivaldi : profils Chromium ;
Firefox : profils de profiles.ini).

  « ouvre Chrome avec mon profil perso », « lance Edge sur le profil Travail », « ouvre le profil de Marie dans Chrome »,
  « quels sont mes profils Chrome ? »

Avant (2.16) : « profil » était pris pour un profil de Jarvis (« Je ne sais pas qui parle… ») et Chrome n'était jamais
ouvert sur le bon profil. Ouvrir Chrome seul quand un profil est demandé est un échec : si le profil n'est pas trouvé,
Jarvis le dit et cite les profils existants ; si plusieurs conviennent, il demande lequel.

Lecture seule des fichiers du navigateur (« Local State » ou « profiles.ini ») : rien n'est modifié, rien n'est envoyé.
Les adresses électroniques des comptes ne sont jamais dites ni notées.
"""
import configparser
import difflib
import json
import os
import re
import unicodedata

import jarvis_web

# programme (comme dans jarvis_web) -> (noms prononcés, dossier des données sous %LOCALAPPDATA% ou %APPDATA%)
CHROMIUM = {
    "chrome": (("chrome", "google chrome", "crome", "chrom"), os.path.join("Google", "Chrome", "User Data")),
    "msedge": (("edge", "microsoft edge", "aidje", "eidge"), os.path.join("Microsoft", "Edge", "User Data")),
    "brave": (("brave", "brève", "breve"), os.path.join("BraveSoftware", "Brave-Browser", "User Data")),
    "vivaldi": (("vivaldi",), os.path.join("Vivaldi", "User Data")),
}
FIREFOX_NOMS = ("firefox", "fire fox", "faillefox")
# formes courtes que les gens disent pour leurs profils
_SYNONYMES = {"perso": ("perso", "personnel", "personnelle", "privé", "prive", "maison"),
              "pro": ("pro", "professionnel", "professionnelle", "travail", "boulot", "bureau", "taf"),
              "ecole": ("école", "ecole", "scolaire", "classe", "college", "lycée", "lycee")}


def _sa(t):
    return "".join(c for c in unicodedata.normalize("NFD", (t or "").lower()) if unicodedata.category(c) != "Mn")


def _local():
    return os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local")


def _roaming():
    return os.environ.get("APPDATA") or os.path.expanduser(r"~\AppData\Roaming")


def _champ_valide(valeur):
    return isinstance(valeur, str) and bool(valeur.strip()) and valeur.isprintable()


def profils(programme):
    """[(dossier, nom affiché)] des profils d'un navigateur, dans l'ordre du navigateur. Liste vide si rien."""
    if programme == "firefox":
        ini = os.path.join(_roaming(), "Mozilla", "Firefox", "profiles.ini")
        lu = configparser.ConfigParser(interpolation=None)
        try:
            lu.read(ini, encoding="utf-8-sig")
        except (OSError, configparser.Error, UnicodeError):
            return []
        liste = [(lu[s].get("Path", ""), lu[s].get("Name", "")) for s in lu.sections()
                 if s.lower().startswith("profile")]
        return liste if all(_champ_valide(v) for entree in liste for v in entree) else []
    if programme not in CHROMIUM:
        return []
    etat = os.path.join(_local(), CHROMIUM[programme][1], "Local State")
    try:
        with open(etat, encoding="utf-8-sig") as f:
            cache = json.load(f)["profile"]["info_cache"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    if not isinstance(cache, dict):
        return []
    liste = []
    # Un catalogue partiellement lisible pourrait faire disparaître un homonyme.
    for dossier, info in cache.items():
        if not isinstance(info, dict) or not _champ_valide(dossier):
            return []
        nom = info.get("name", "") if "name" in info else info.get("gaia_given_name") or dossier
        if not _champ_valide(nom):
            return []
        liste.append((dossier, nom))
    return sorted(liste, key=lambda x: (x[0] != "Default", x[0]))


def _identite(t):
    """Garder l'ordre et les numéros. Dans un nom de profil, « un » en fin de nom est un numéro."""
    import jarvis_nombres_ecrits
    t = jarvis_nombres_ecrits.convertir(_sa(t).strip())
    t = re.sub(r"\b(un|une|neuf)$",lambda m: "9" if m[1]=="neuf" else "1",t)
    t = re.sub(r"^(?:(?:mon|ma|le|la|profil|compte|session|numero) +)+", "", t)
    return tuple(_CANONIQUE.get(m,m) for m in re.findall(r"[\w']+|[^\w\s'-]",t))


def _forme(t):
    return set(_identite(t))


def _exact(voulu, nom):
    return _sa(voulu).strip() == _sa(nom).strip() or (
        bool(_identite(voulu)) and _identite(voulu) == _identite(nom))


def _prononcable(nom):
    return "nom masqué" if "@" in nom else nom


_CANONIQUE = {_sa(f): cle for cle, formes in _SYNONYMES.items() for f in formes}


def choisir(liste, voulu):
    """Les profils (dossier, nom) qui correspondent au nom dit. Exact d'abord, puis synonymes, puis nom proche."""
    v = _sa(voulu).strip()
    if not v:
        return []
    exacts = [p for p in liste if _sa(p[1]).strip() == v]
    if exacts:
        return exacts
    fv = _forme(voulu)
    # Chaque précision doit correspondre. Un mot commun ne valide pas le compte.
    par_sens = [p for p in liste if fv and fv <= _forme(p[1])]
    if par_sens:
        return par_sens
    # La ressemblance phonétique n'autorise ni à perdre un mot ni à changer un numéro.
    if len(fv) != 1 or any(c.isdigit() for c in v):
        return []
    proches = [p for p in liste if len(_forme(p[1])) == 1 and not any(c.isdigit() for c in p[1])
               and difflib.SequenceMatcher(None, _sa(p[1]), v).ratio() >= 0.8]
    return proches


# 2.17 (test vocal) : « ouvre le navigateur avec le profil Travail » : le navigateur habituel de Windows, sans le nommer
_NAV_HABITUEL = ("mon navigateur internet", "le navigateur internet", "navigateur internet", "mon navigateur", "le navigateur",
                 "navigateur", "internet")
_SANS_SELECTION = ("opera gx", "opéra gx", "opera", "opéra", "internet explorer")
_NAV = "|".join(sorted({re.escape(n) for v in CHROMIUM.values() for n in v[0]} | {re.escape(n) for n in FIREFOX_NOMS}
                       | {re.escape(n) for n in _NAV_HABITUEL + _SANS_SELECTION}, key=len, reverse=True))
# « ouvre chrome (avec|sur|dans) (mon|le) profil X », « ouvre le profil X (de|dans|sur) chrome »
_OUVRIR = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:tu peux|peux-tu|est-ce que tu peux|pourrais-tu)\s+)?"
                     r"(?:ouvre|ouvrir|lance|lancer|démarre|demarre|mets|va sur|passe sur|bascule sur)(?:-moi| moi)?\s+"
                     r"(?:(?P<nav1>" + _NAV + r")\s+(?:avec|sur|dans|en)\s+(?:mon |ma |le |la |son |un )?(?:profil|profile|compte|session)"
                     r"(?:\s+(?:de |d'|du |appel[ée] |nomm[ée] )?(?P<nom1>.+?))?"
                     r"|(?:mon |ma |le |la )?(?:profil|profile|compte|session)\s+(?P<nom2>.+?)\s+(?:de|dans|sur|d'|du|avec)\s+(?P<nav2>" + _NAV + r"))"
                     r"\W*(?:s'il te pla[iî]t|stp|svp)?\W*$", re.I)
_LISTER = re.compile(r"\b(?:quels sont|liste|donne|montre|dis)(?:-moi| moi)?\s+(?:les |mes |tes )?(?:profils|comptes)\s+"
                     r"(?:de |d'|du |dans |sur )?(?P<nav>" + _NAV + r")\b|\b(?:combien de|quels) profils\s+(?:j'ai\s+)?"
                     r"(?:sur |dans |de |d')?(?P<nav2>" + _NAV + r")\b", re.I)


def _programme(nom_dit):
    n = _sa(nom_dit)
    if any(n == _sa(x) for x in _NAV_HABITUEL):
        try:
            prog = jarvis_web.navigateur_par_defaut()["programme"]
        except Exception:
            return None
        return prog if prog == "firefox" or prog in CHROMIUM else None
    if any(n == _sa(f) for f in FIREFOX_NOMS):
        return "firefox"
    for prog, (noms, _) in CHROMIUM.items():
        if any(n == _sa(x) for x in noms):
            return prog
    return None


def _nom_lu(prog):
    return jarvis_web.nom_navigateur(prog)


def _citer(liste):
    noms = [_prononcable(p[1]) for p in liste][:6]
    return ", ".join(noms[:-1]) + " et " + noms[-1] if len(noms) > 1 else (noms[0] if noms else "")


def lancer(prog, dossier, nom="", adresse=None):
    """Ouvre le navigateur sur ce profil (Chromium : par son dossier ; Firefox : par son NOM, comme le veut « -P »).
    Renvoie True si le navigateur a pu être lancé."""
    arguments = (["-P", nom or dossier, "-no-remote"] if prog == "firefox" else ["--profile-directory=" + dossier])
    if not dossier or (prog != "firefox" and (dossier in (".","..") or re.search(r"[\\/:]",dossier))):
        return False
    if adresse:
        arguments.append(adresse)
    return bool(jarvis_web.lancer_navigateur(*arguments, programme=prog))


_DEBUT_SITE = re.compile(
    r"^(?:jarvis[ ,]+)?(?:(?:tu peux|peux-tu|est-ce que tu peux|pourrais-tu|pouvez-vous|vous pouvez) )?"
    r"(?:ouvre|ouvrir|lance|lancer|va sur|affiche|mets)(?:[- ]moi)? (.+)$", re.I)
_PROFIL_SITE = re.compile(
    r"(?P<avant>.+?) (?:avec|sur|dans|en) (?:mon |ma |le |la |ton |son |un )?"
    r"(?P<type>profils?|profile|session|compte) (?:de |d'|du |nomm[ée] )?(?P<apres>.+)$", re.I)
_NAV_FIN = re.compile(r"(.+?) (?:dans|sur|avec|de|du) (" + _NAV + r")$", re.I)


def _site_profil(texte):
    """Séparer le service, le navigateur et le profil avant de résoudre ces trois contraintes."""
    if not re.search(r"\b(?:profils?|profile|session|compte)\b", texte, re.I):
        return None
    m = _DEBUT_SITE.fullmatch(re.sub(r"[, ]+(?:stp|svp|s'il te pla[iî]t|s'il vous pla[iî]t)$", "", texte.strip(" .!?"), flags=re.I))
    p = m and _PROFIL_SITE.fullmatch(m[1])
    if not p:
        return None
    site, voulu = p["avant"], p["apres"]
    nav = None
    if re.fullmatch(_NAV, site, re.I):
        suite = re.fullmatch(r"(.+?) (?:sur|pour|avec) (.+)", voulu, re.I)
        if not suite:
            return None
        nav, voulu, site = site, suite[1], suite[2]
    else:
        gauche, droite = _NAV_FIN.fullmatch(site), _NAV_FIN.fullmatch(voulu)
        if gauche and droite:
            return False
        if gauche:
            site, nav = gauche.groups()
        if droite:
            voulu, nav = droite.groups()
    from jarvis_commandes_base import SITES_CONNUS
    cle = re.sub(r"^(?:le site (?:de |d'|du |des )?|le |la |les |l')", "", site.lower()).strip()
    for motif, nom, adresse in SITES_CONNUS:
        if re.fullmatch(motif, cle) and adresse.startswith("https://"):
            if not nav and p["type"].lower() in ("compte","session"):
                return False
            return nav or "mon navigateur", voulu, nom, adresse
    return False if nav or re.match(r"le site\b", site, re.I) else None


def _restreint():
    import jarvis_enfant, jarvis_extras
    return jarvis_enfant.actif() or jarvis_extras.invite()


def suite_profil(phrase, precedent, age, meme_personne, contexte=None):
    """Ne reprend que la destination de la dernière commande de profil reconnue."""
    if not precedent or not meme_personne or not 0 <= age <= 20 or _restreint():
        return None
    texte = phrase.strip(" .,!?").replace("’","'")
    m = re.fullmatch(r"(?:(?:non|plutôt|plutot|en fait|finalement)[, ]+)?"
                     r"(?:avec |sur )?(?:le |la |mon |ma |celui du |celui de )?"
                     r"(?:profil |compte |session )?([\w-]+(?: [\w-]+){0,2})", texte, re.I)
    if not m:
        return None
    nom = m[1]
    if re.search(r"\b(?:et|puis|pas|sans|jamais|ouvre|lance|ferme|efface|annule|non|oui|arrete|stop|merci)\b", _sa(nom)):
        return None
    destination = _site_profil(precedent)
    court = _sa(texte) == _sa(nom)
    if court and contexte is not None and not contexte.get('question'):
        return None
    if court and contexte is None:
        # Un mot isolé comme « bureau » n'est une réponse qu'après un choix demandé.
        question = _OUVRIR.match(precedent)
        if not question or question["nom1"] or question["nom2"] or _sa(nom) not in _CANONIQUE:
            return None
    if destination:
        nav, _, site, _ = destination
    else:
        ancien = _OUVRIR.match(precedent)
        if not ancien:
            return None
        nav, site = ancien["nav1"] or ancien["nav2"], ""
    if contexte is not None:
        prog = contexte.get("programme")
        if prog != "firefox" and prog not in CHROMIUM:
            return None
        nav = "firefox" if prog == "firefox" else CHROMIUM[prog][0][0]
    else:
        prog = _programme(nav)
    if not prog:
        return None
    candidats = profils(prog)
    if court and contexte is None and len(candidats) < 2:
        return None
    correspondances = choisir(candidats,nom)
    if not any(_exact(nom,n) for _,n in correspondances):
        return None
    # Le circuit normal recontrôle les restrictions, la disponibilité et les homonymes.
    demande = f"ouvre {site} dans {nav}" if site else f"ouvre {nav}"
    return "commande", demande + " avec le profil " + nom


def commande(t, contexte=None):
    """Phrase à dire, ou None si la demande ne concerne pas les profils d'un navigateur."""
    texte = (t or "").strip().replace("’", "'")
    destination = _site_profil(texte)
    if destination is False:
        return "Je ne peux pas identifier le site et le profil ensemble. Je n'ouvre rien."
    if destination:
        if _restreint():
            return "Je ne change pas de profil de navigateur dans cette session."
        nav, voulu, site, adresse = destination
        prog = _programme(nav)
        if not prog or not jarvis_web.navigateur_installe(prog):
            return "Je ne peux pas ouvrir ce navigateur avec le profil demandé."
        liste = profils(prog)
        if contexte is not None:
            contexte.update(programme=prog, question=True)
        choix = choisir(liste, voulu)
        if len(choix) != 1 or not _exact(voulu, choix[0][1]):
            return "Quel est le nom exact du profil à utiliser ? Je n'ouvre rien."
        if contexte is not None:
            contexte["question"] = False
        dossier, nom = choix[0]
        if not lancer(prog,dossier,nom,adresse):
            return "Je n'ai pas pu lancer le navigateur sur le profil demandé."
        return f"J'ai demandé l'ouverture de {site} dans {_nom_lu(prog)} avec le profil {_prononcable(nom)}."
    m = _LISTER.search(_sa(texte))
    if m:
        if _restreint():
            return "Je ne liste pas les profils de navigateur dans cette session."
        prog = _programme(m.group("nav") or m.group("nav2"))
        if not prog:
            return "Je ne peux pas consulter les profils de ce navigateur."
        liste = profils(prog)
        if not liste:
            return f"Je ne trouve aucun profil {_nom_lu(prog)} sur ce PC."
        return f"{_nom_lu(prog)} a {len(liste)} profil{'s' if len(liste) > 1 else ''} : {_citer(liste)}."
    m = _OUVRIR.match(texte)
    if not m:
        return None
    if _restreint():
        return "Je ne change pas de profil de navigateur dans cette session."
    prog = _programme(m.group("nav1") or m.group("nav2") or "")
    voulu = (m.group("nom1") or m.group("nom2") or "").strip(" .,!?")
    if not prog:
        return "Je ne peux pas choisir de profil dans ce navigateur."
    if not jarvis_web.navigateur_installe(prog):
        return f"{_nom_lu(prog)} n'est pas installé sur ce PC."
    liste = profils(prog)
    if not liste:
        return (f"Je ne trouve pas les profils de {_nom_lu(prog)} sur ce PC. "
                f"Ouvrez-le une première fois, puis redemandez-moi.")
    if contexte is not None:
        contexte.update(programme=prog, question=False)
    if not voulu:
        if len(liste) == 1:
            return (f"J'ouvre {_nom_lu(prog)} sur le profil {_prononcable(liste[0][1])}." if lancer(prog, liste[0][0], liste[0][1])
                    else f"Je n'ai pas réussi à ouvrir {_nom_lu(prog)}.")
        if contexte is not None:
            contexte["question"] = True
        return f"Quel profil {_nom_lu(prog)} ? Il y a {_citer(liste)}."
    trouves = choisir(liste, voulu)
    if contexte is not None:
        contexte["question"] = len(trouves) != 1 or not _exact(voulu,trouves[0][1])
    if not trouves:
        return f"Je ne trouve pas de profil « {_prononcable(voulu)} » dans {_nom_lu(prog)}. Les profils sont : {_citer(liste)}."
    if len(trouves) > 1:
        return f"Plusieurs profils {_nom_lu(prog)} conviennent : {_citer(trouves)}. Lequel ?"
    dossier, nom = trouves[0]
    if not _exact(voulu,nom):
        return f"Le nom le plus proche est « {_prononcable(nom)} ». Quel est le nom complet du profil ?"
    if lancer(prog, dossier, nom):
        return f"J'ouvre {_nom_lu(prog)} sur le profil {_prononcable(nom)}."
    return f"Je n'ai pas réussi à ouvrir {_nom_lu(prog)} sur le profil {_prononcable(nom)}."
