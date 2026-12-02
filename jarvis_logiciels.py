# -*- coding: utf-8 -*-
"""JARVIS - épeler un mot, savoir si un programme est ouvert ou installé (1.76).

  « épelle bonjour », « épelle le mot chat »   Jarvis dit les lettres une à une
  « est-ce que Claude est ouvert ? »            oui ou non, d'après les programmes qui tournent
  « est-ce que Spotify est installé ? »         d'après le menu Démarrer
(L'installation d'un logiciel est dans jarvis_demandes175.py, avec confirmation et permissions.)
"""
import re
import subprocess

SANS_FENETRE = 0x08000000

_EPELLE = re.compile(r"^\W*(?:jarvis\W+)?(?:[ée]pelle|epelle|[ée]pelles|[ée]peler)(?:[- ]moi)?\s*(?:le mot |ce mot |le nom )?"
                     r"(?P<mot>[^?!.]*)\W*$", re.I)
_SANS_ACCENT = str.maketrans("àâäéèêëîïôöùûüç", "aaaeeeeiioouuuc")


def _simple(t):
    return t.lower().replace("’", "'").translate(_SANS_ACCENT).strip()


def commande_epeler(t):
    m = _EPELLE.match(t.replace("’", "'"))
    if not m:
        return None
    brut = m.group("mot").strip()
    mot = re.sub(r"[^\wÀ-ÿ'-]", "", brut.split(" ")[0] if brut else "")
    if not mot:
        return "Dis-moi quel mot épeler, par exemple : épelle bonjour."
    lettres = ["tiret" if c == "-" else "apostrophe" if c == "'" else c.upper() for c in mot]
    return f"{mot} s'écrit : " + ", ".join(lettres) + "."


# nom dit -> (nom affiché, nom du processus Windows) ; aussi les noms cherchés dans le menu Démarrer
PROGRAMMES_SURVEILLES = {
    "claude": ("Claude", "claude"), "chrome": ("Chrome", "chrome"), "google chrome": ("Chrome", "chrome"),
    "firefox": ("Firefox", "firefox"), "edge": ("Edge", "msedge"), "spotify": ("Spotify", "Spotify"),
    "discord": ("Discord", "Discord"), "vlc": ("VLC", "vlc"), "steam": ("Steam", "steam"),
    "word": ("Word", "WINWORD"), "excel": ("Excel", "EXCEL"), "teams": ("Teams", "ms-teams"),
}
_CHERCHE_INSTALLE = {nom: affiche for nom, (affiche, _) in PROGRAMMES_SURVEILLES.items()}
_CHERCHE_INSTALLE.update({"ollama": "Ollama", "gemini": "Gemini"})

_DEBUT = (r"^\W*(?:jarvis\W+)?(?:(?:est[- ]ce que|dis[- ]moi si|regarde si|v[ée]rifie si{}|tu peux v[ée]rifier si)\s+)?"
          r"(?:l'application |l'appli |le logiciel |le programme )?(?:le |la |l'|mon |ma )?")
_OUVERT = re.compile(_DEBUT.format("|v[ée]rifie que") + r"(?P<nom>[\w+ ]+?)\s+(?:est|tourne|marche|fonctionne)"
                     r"(?: bien| déjà| deja)?(?: ouvert[e]?| lanc[ée]e?| en cours| allum[ée]e?| en marche)?"
                     r"(?: en ce moment| maintenant)?\s*\??\W*$", re.I)
_OUVERT_VERIFIE = re.compile(r"^\W*(?:jarvis\W+)?(?:v[ée]rifie|regarde|dis[- ]moi)\s+si\s+(?:l'application |l'appli |le logiciel )?"
                             r"(?:le |la |l')?(?P<nom>[\w+ ]+?)\s+(?:est|tourne)\s+(?:ouvert[e]?|lanc[ée]e?|allum[ée]e?)?\W*$", re.I)
_INSTALLE = re.compile(_DEBUT.format("") + r"(?P<nom>[\w+. ]+?)\s+(?:est|serait|est bien)\s+(?:d[ée]j[àa] )?install[ée]e?"
                       r"(?:\s+(?:sur (?:mon|le|ce) (?:pc|ordi|ordinateur)|dans (?:ton|le|ce) programme|chez moi|ici))?\s*\??\W*$", re.I)
_VRAIE_QUESTION = re.compile(r"\b(ouvert|lance|tourne|v[ée]rifie|regarde|dis[- ]moi|est[- ]ce que)\w*", re.I)


def _compter(script, timeout):
    r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True,
                       text=True, timeout=timeout, creationflags=SANS_FENETRE)
    return int((r.stdout or "0").strip() or 0)


def _processus_ouverts(nom_processus, sans_cli=False):
    """Nombre de processus de ce nom (pour Claude : l'application, pas le Claude Code que Jarvis lance lui-même)."""
    filtre = "Where-Object { $_.Path -and $_.Path -notmatch '\\\\\\.local\\\\bin\\\\' } | " if sans_cli else ""
    return _compter(f"@(Get-Process -Name '{nom_processus}' -ErrorAction SilentlyContinue | {filtre}Measure-Object).Count", 20)


def _installe(mot):
    """Cherche dans le menu Démarrer (Get-StartApps : programmes classiques et applications du Store)."""
    mot = re.sub(r"[^\w+ .-]", "", mot)
    return _compter(f"@(Get-StartApps | Where-Object {{ $_.Name -like '*{mot}*' }} | Measure-Object).Count", 30)


def commande_ouvert(t):
    t = t.replace("’", "'")
    m = _OUVERT_VERIFIE.match(t) or _OUVERT.match(t)
    if not m or _simple(m.group("nom")) not in PROGRAMMES_SURVEILLES:
        return None
    nom = _simple(m.group("nom"))
    if not _VRAIE_QUESTION.search(t) and "?" not in t:      # « chrome marche bien » n'est pas une question
        return None
    affiche, processus = PROGRAMMES_SURVEILLES[nom]
    try:
        n = _processus_ouverts(processus, sans_cli=(nom == "claude"))
    except Exception:
        return f"Je n'arrive pas à vérifier si {affiche} est ouvert."
    if n > 0:
        return f"Oui, {affiche} est ouvert."
    return f"Non, {affiche} n'est pas ouvert. Dis « ouvre {nom} » si tu veux que je le lance."


def commande_installe(t):
    m = _INSTALLE.match(t.replace("’", "'"))
    nom = _simple(m.group("nom")) if m else ""
    if nom not in _CHERCHE_INSTALLE:
        return None
    mot = _CHERCHE_INSTALLE[nom]
    try:
        n = _installe(mot)
    except Exception:
        return f"Je n'arrive pas à vérifier si {mot} est installé."
    if n > 0:
        return f"Oui, {mot} est installé sur ce PC."
    return f"Je ne trouve pas {mot} dans les programmes de ce PC. Dis « installe {nom} » si tu veux que je l'installe."


def commande(t, demander=None, annoncer=None):
    return commande_epeler(t) or commande_ouvert(t) or commande_installe(t)
