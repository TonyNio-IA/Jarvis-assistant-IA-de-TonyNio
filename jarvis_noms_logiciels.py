# -*- coding: utf-8 -*-
"""2.23 : le logiciel nommé, et jamais un autre (n° 94, 95, 96, 276, 319, 372, 383, 387).

Une ressemblance de lettres ne suffit pas : « LibreOffice » n'est pas « LibreWolf », « Google Earth » n'est pas
« Google Chrome », « Amazon Music » n'est pas « Amazon Games ». Tout ce qui choisit un logiciel d'après un nom dit passe
par « convient ». Ce module ne lit rien sur le PC et n'ouvre rien : il compare des noms."""
import difflib
import re
import unicodedata

# Mots partagés par beaucoup de logiciels : à eux seuls ils n'en désignent aucun
VAGUES = set("""microsoft google adobe nvidia samsung windows logitech mozilla apple amazon sony asus hp dell lenovo acer intel amd
autodesk corel cyberlink wondershare movavi magix elgato nch studio pro manager player media reader editor viewer launcher client
browser navigateur app application appli logiciel programme desktop free premium suite classic one plus games game gaming jeu jeux
onglet fenetre page version edition bureau""".split())
VIDES = set("de du des le la les l d pour et the of un une mon ma mes ton ta tes moi".split())
# Logiciels connus : bien dits, ils ne désignent jamais un AUTRE logiciel au nom voisin
CONNUS = {n.replace(" ", "") for n in """libre office|libre wolf|only office|open office|word|word pad|excel|opera|opera gx|firefox|
thunderbird|brave|battle net|steam|teams|telegram|zoom|signal|discord|spotify|deezer|vlc|gimp|krita|blender|audacity|obs|handbrake|notion|
obsidian|onenote|outlook|photoshop|illustrator|lightroom|premiere|acrobat|paint|paint net|minecraft|roblox|itunes|whatsapp|messenger|
skype|edge|chrome|vivaldi|powerpoint|access|publisher|winrar|bitwarden|bitdefender|kodi|foxit|winamp|slack|rufus|viber|shotcut|canva|
figma|filmora|capcut|kobo|kindle|twitch|netflix|fortnite|valorant|anydesk|teamviewer|sharex|greenshot|inkscape|scribus|calibre""".replace("\n", "").split("|")}
# Variantes installées à côté du vrai logiciel : jamais proposées quand le vrai est là
_VARIANTE = re.compile(r"\b(?:skinned|reset|safe mode|mode sans echec|debug|diagnostic|diagnostics|repair|reparer|uninstall\w*|desinstall\w*|"
                       r"website|site web|release notes|readme|help|aide|documentation|crash reporter|updater)\b")


_DOC = r"(?:uninstall|d[ée]sinstall(?:er|ation)|manuals?|manuel|documentation|(?:module )?docs|help|aide|user(?:'s)? guide|guide|faqs?|website|web ?site|home ?page|site (?:web|internet)|license|licence|reset (?:configuration|settings)[^)]*|(?:quick )?start(?:ed| guide)|getting started|(?:git )?release notes|notes de version|what'?s new|nouveaut[ée]s(?: de (?:cette|la) version)?|" \
       r"read ?me|lisez[- ]moi|changelog|on the web|page d'accueil)"
_DOC_DEBUT = re.compile(r"^\W*(?:uninst\w*|d[ée]sinstall\w*|remove|page d'accueil(?: de)?)\b", re.I)
_DOC_SEUL = re.compile(r"^\W*" + _DOC + r"(?:\W*\([^)]*\))?\W*$", re.I)
_DOC_FIN = re.compile(r"\b" + _DOC + r"(?:\W*\([^)]*\))?\W*$", re.I)
_DOC_DE = re.compile(r"^(?:aide|manuel|guide|documentation|notes)(?: de| d'| du| des)\s+", re.I)


def pas_un_logiciel(nom, tous=()):
    """2.23 (n° 295, 377) : les modes d'emploi et désinstalleurs du menu Démarrer. « Tomb Raider », « Google Docs » et « Sticky Notes »
    étaient cachés parce que leur nom contient « aide », « docs » ou « notes »."""
    if re.search(r"\bjarvis\b", nom, re.I) or _DOC_DEBUT.search(nom) or _DOC_SEUL.search(nom):
        return not re.search(r"\bpro\b|\buninstaller\b", nom, re.I) or not _DOC_SEUL.search(nom) and _DOC_DEBUT.search(nom) is not None
    autres = [a.lower() for a in tous if a.lower() != nom.lower()]
    for m, au_debut in ((_DOC_FIN.search(nom), False), (_DOC_DE.search(nom), True)):
        if m:
            base = (nom[m.end():] if au_debut else nom[:m.start()]).strip(" -:").lower()
            if base and any(a.startswith(base) or base.startswith(a) for a in autres if a):
                return True
    return False


def cle(nom):
    t = unicodedata.normalize("NFD", str(nom or "").casefold().replace("œ", "oe"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return " ".join(re.findall(r"[a-z0-9]+", t))


def _mots(nom):
    return [m for m in cle(nom).split() if m not in VIDES]


def _proche(a, b):
    if a == b:
        return True
    if a.isdigit() or b.isdigit() or len(a) < 4 or len(b) < 4 or a in CONNUS:
        return False
    if b.startswith(a) or (a.startswith(b) and len(a) - len(b) <= 2):
        return True
    return a[0] == b[0] and difflib.SequenceMatcher(None, a, b, False).ratio() >= 0.8


def _suite_collee(demande, mots):
    """« pdf element » = « PDFelement », « team viewer » = « TeamViewer » : le nom collé retrouvé sur des mots entiers."""
    colle = "".join(demande)
    if len(colle) < 3:
        return False
    for i in range(len(mots)):
        for j in range(i + 1, len(mots) + 1):
            autre = "".join(mots[i:j])
            if colle == autre:
                return True
            if (len(colle) >= 5 and colle not in CONNUS and autre not in CONNUS - {colle} and colle[0] == autre[0]
                    and not re.search(r"\d", colle + autre) and difflib.SequenceMatcher(None, colle, autre, False).ratio() >= 0.88):
                return True
            if (len(colle) >= 5 and colle not in CONNUS and autre in CONNUS and colle[0] == autre[0]
                    and difflib.SequenceMatcher(None, colle, autre, False).ratio() >= 0.85):
                return True
    return False


def convient(demande, nom):
    """Vrai si « nom » peut être le logiciel demandé (mal entendu compris) ; faux si c'en est manifestement un autre."""
    d, n = _mots(demande), _mots(nom)
    d = [re.sub(r"(?<=[a-z]{2})(?:64|32)(?:bits?)?$", "", x) for x in d]       # « obs64 »
    if not d or not n:
        return False
    chiffres, siens = [x for x in d if x.isdigit()], [x for x in n if x.isdigit()]
    if chiffres and siens and not set(chiffres) & set(siens):
        return False                                   # « GIMP 3 » n'est pas « GIMP 2 »
    if d == n or _suite_collee(d, n):
        return True
    propres = [x for x in d if x not in VAGUES and not x.isdigit()]
    if propres:
        if all(any(_proche(x, y) for y in n) for x in propres):
            return True
    elif all(x in n for x in d):
        return True
    if "".join(d) in CONNUS or len(d) > 3:
        return False
    # à l'oreille (« right game » pour « Riot Games ») : tout le nom, très proche, jamais un autre logiciel connu
    if "".join(n) in CONNUS and "".join(d)[:1] != "".join(n)[:1]:
        return False
    import jarvis_fenetres
    if len(d) == 1 and len(n) == 1 and abs(len(d[0]) - len(n[0])) <= 1 and d[0][:2] == n[0][:2] and n[0] not in CONNUS:
        return jarvis_fenetres.ressemblance(d[0], n[0]) >= 0.7       # « immo » pour « Imou »
    a, b = " ".join(d), " ".join(n[:max(len(d), 1)])
    return a[0] == b[0] and not (set(propres) and set(d) & set(n) & VAGUES and len(d) > 1 and not any(_proche(x, y) for x in propres for y in n)
                                 and jarvis_fenetres.ressemblance(a, b) < 0.8) and jarvis_fenetres.ressemblance(a, b) >= 0.8


def sans_variantes(cles):
    """« VLC media player » et « VLC media player skinned » : la variante ne compte que si elle est seule."""
    vrais = [c for c in cles if not _VARIANTE.search(cle(c))]
    return vrais or list(cles)


def par_les_mots(demande, liste):
    """Les clés de « liste » dont le nom contient TOUS les mots dits, où qu'ils soient (« Wondershare Filmora 16 » pour « filmora »)."""
    d = _mots(demande)
    if not d or all(x in VAGUES for x in d) or len("".join(d)) < 3:
        return []
    trouves = []
    for c in liste:
        n = _mots(c)
        if all(x in n for x in d) or (len(d) > 1 or len(d[0]) >= 5) and any("".join(d) == "".join(n[i:j]) for i in range(len(n)) for j in range(i + 1, len(n) + 1)):
            trouves.append(c)
    trouves = sans_variantes(trouves)
    if len(trouves) > 1:                               # le nom exact, sinon le seul qui commence par ce qui est dit (« Python 3.15 », pas « IDLE Python 3.15 »)
        voulu = cle(demande)
        exacts = [c for c in trouves if cle(c) == voulu]
        debuts = [c for c in trouves if cle(c).startswith(voulu + " ")]
        trouves = exacts[:1] or (debuts if len(debuts) == 1 else trouves)
    if len(trouves) > 1:                               # le même logiciel sous deux noms (« X » et « X (64bit) »)
        trouves.sort(key=len)
        reste = [c for c in trouves[1:] if not re.fullmatch(re.escape(cle(trouves[0])) + r"(?: (?:64|32) ?bits?| x64| x86)?", cle(c))]
        trouves = trouves[:1] + reste
    return trouves


_ENTOURE = re.compile(r"^(?:moi )?(?:(?:le |la |les |mon |ma |mes |l'|un |une )?(?:logiciel |application |appli |programme |dossier |fenêtre (?:de |d')?)?)?"
                      r"(?:de |des |du )?(?:le |la |les |mon |ma |mes |ton |ta |tes |vos |votre |l'|un |une )?|"
                      r"(?:\s+(?:s'il (?:te|vous) pla[iî]t|stp|svp|merci|maintenant|tout de suite|vite|jarvis|de windows|du pc|de mon pc|de l'ordinateur|"
                      r"de fichiers|internet|web|par d[ée]faut|en grand|devant|pour moi))+$", re.I)



# Noms génériques uniquement. Une correction concerne un titre complet, jamais
# un mot dans une phrase, et n'est valable que si la cible existe chez la personne.
_VARIANTES_224 = {
    "reblox": "roblox", "ro blox": "roblox", "roblocks": "roblox",
    "robloxe": "roblox", "roblocs": "roblox", "rob locks": "roblox",
}

def titre_entendu(demande, catalogue, raccourcis):
    """Renvoie la cible locale ou les variantes à départager, sans rien lancer."""
    cible = _VARIANTES_224.get(demande)
    if not cible or demande in raccourcis or demande in catalogue:
        return None, []
    presents = {**catalogue, **raccourcis}
    if cible not in presents:
        return None, []
    # « Reblox Studio » et « Roblox » peuvent désigner deux programmes différents.
    if any(nom.startswith(demande+" ") for nom in presents):
        return None, []
    return cible, voisins_ambigus(demande, presents, cible)


def voisins_ambigus(demande, programmes, cible=None):
    """Ne pas choisir le premier nom d'une liste en cas de quasi-égalité."""
    if not 5 <= len(demande) <= 64 or demande in programmes or len(programmes) < 2:
        return []
    # Même première lettre et longueur voisine avant la comparaison coûteuse.
    candidats = [k for k in programmes if k[:1] == demande[:1] and abs(len(k)-len(demande)) <= 2]
    if len(candidats) < 2:
        return []
    proches = difflib.get_close_matches(demande, candidats, n=6, cutoff=0.82)
    if cible and cible not in proches:
        proches.append(cible)
    if len(proches) < 2:
        return []
    score = lambda nom: difflib.SequenceMatcher(None, demande, nom, autojunk=False).ratio()
    note = max(score(nom) for nom in proches)
    choix = []
    vus = set()
    for nom in proches:
        if nom != cible and (note-score(nom) > 0.045 or not convient(demande, nom)):
            continue
        libelle = str(programmes[nom][0]).lower()
        if libelle not in vus:
            vus.add(libelle)
            choix.append(programmes[nom])
    return choix if len(choix) >= 2 else []

def nom_seul(reste):
    """« ma calculatrice s'il te plaît » → « calculatrice »."""
    t = reste.replace("’", "'").strip(" .!?,-")
    return _ENTOURE.sub("", _ENTOURE.sub("", t)).strip(" .!?,-")
