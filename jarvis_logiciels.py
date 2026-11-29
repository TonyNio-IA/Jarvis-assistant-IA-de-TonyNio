"""
JARVIS - épeler un mot, savoir si un programme est ouvert (version 1.76).

  « épelle bonjour », « épelle le mot chat »   Jarvis dit les lettres une à une
  « est-ce que Claude est ouvert ? »            oui ou non, d'après les programmes qui tournent

(L'installation d'un logiciel est dans jarvis_demandes175.py, avec confirmation et permissions.)
"""

import re
import subprocess

SANS_FENETRE = 0x08000000

_EPELLE = re.compile(r"^\W*(?:jarvis\W+)?(?:[ée]pelle|epelle|[ée]pelles|[ée]peler)(?:[- ]moi)?\s*(?:le mot |ce mot |le nom )?"
                     r"(?P<mot>[^?!.]*)\W*$", re.I)


def _simple(t):
    t = t.lower().replace("’", "'")
    for accents, base in (("àâä", "a"), ("éèêë", "e"), ("îï", "i"), ("ôö", "o"), ("ùûü", "u"), ("ç", "c")):
        for lettre in accents:
            t = t.replace(lettre, base)
    return t.strip()


def commande_epeler(t):
    m = _EPELLE.match(t.replace("’", "'"))
    if not m:
        return None
    mot = re.sub(r"[^\wÀ-ÿ'-]", "", m.group("mot").strip().split(" ")[0] if m.group("mot").strip() else "")
    if not mot:
        return "Dis-moi quel mot épeler, par exemple : épelle bonjour."
    lettres = [("tiret" if c == "-" else "apostrophe" if c == "'" else c.upper()) for c in mot]
    return f"{mot} s'écrit : " + ", ".join(lettres) + "."


# ---------- « Claude est ouvert ? » ----------

# nom dit -> (nom affiché, nom du processus Windows)
PROGRAMMES_SURVEILLES = {
    "claude": ("Claude", "claude"), "chrome": ("Chrome", "chrome"), "google chrome": ("Chrome", "chrome"),
    "firefox": ("Firefox", "firefox"), "edge": ("Edge", "msedge"), "spotify": ("Spotify", "Spotify"),
    "discord": ("Discord", "Discord"), "vlc": ("VLC", "vlc"), "steam": ("Steam", "steam"),
    "word": ("Word", "WINWORD"), "excel": ("Excel", "EXCEL"), "teams": ("Teams", "ms-teams"),
}
_OUVERT = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:est[- ]ce que|dis[- ]moi si|regarde si|v[ée]rifie si|v[ée]rifie que|"
                     r"tu peux v[ée]rifier si)\s+)?(?:l'application |l'appli |le logiciel |le programme )?"
                     r"(?:le |la |l'|mon |ma )?(?P<nom>[\w+ ]+?)\s+(?:est|tourne|marche|fonctionne)(?: bien| déjà| deja)?"
                     r"(?: ouvert[e]?| lanc[ée]e?| en cours| allum[ée]e?| en marche)?(?: en ce moment| maintenant)?\s*\??\W*$", re.I)
_OUVERT_VERIFIE = re.compile(r"^\W*(?:jarvis\W+)?(?:v[ée]rifie|regarde|dis[- ]moi)\s+si\s+(?:l'application |l'appli |le logiciel )?"
                             r"(?:le |la |l')?(?P<nom>[\w+ ]+?)\s+(?:est|tourne)\s+(?:ouvert[e]?|lanc[ée]e?|allum[ée]e?)?\W*$", re.I)


def _processus_ouverts(nom_processus, sans_cli=False):
    """Nombre de processus de ce nom (pour Claude : l'application, pas le Claude Code que Jarvis lance lui-même)."""
    script = (f"@(Get-Process -Name '{nom_processus}' -ErrorAction SilentlyContinue | "
              + ("Where-Object { $_.Path -and $_.Path -notmatch '\\\\\\.local\\\\bin\\\\' } | " if sans_cli else "")
              + "Measure-Object).Count")
    r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True,
                       text=True, timeout=20, creationflags=SANS_FENETRE)
    return int((r.stdout or "0").strip() or 0)


def commande_ouvert(t):
    t = t.replace("’", "'")
    m = _OUVERT_VERIFIE.match(t) or _OUVERT.match(t)
    if not m:
        return None
    nom = _simple(m.group("nom"))
    if nom not in PROGRAMMES_SURVEILLES:
        return None
    # « ça marche » sans le mot « ouvert » est une phrase banale (« chrome marche bien ») : il faut une vraie question
    if not re.search(r"\b(ouvert|lance|tourne|v[ée]rifie|regarde|dis[- ]moi|est[- ]ce que)\w*", t, re.I) and "?" not in t:
        return None
    affiche, processus = PROGRAMMES_SURVEILLES[nom]
    try:
        n = _processus_ouverts(processus, sans_cli=(nom == "claude"))
    except Exception:
        return f"Je n'arrive pas à vérifier si {affiche} est ouvert."
    if n > 0:
        return f"Oui, {affiche} est ouvert."
    return f"Non, {affiche} n'est pas ouvert. Dis « ouvre {nom} » si tu veux que je le lance."


# ---------- « Claude est installé ? » ----------

_INSTALLE = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:est[- ]ce que|dis[- ]moi si|regarde si|v[ée]rifie si|tu peux v[ée]rifier si)\s+)?"
                       r"(?:l'application |l'appli |le logiciel |le programme )?(?:le |la |l'|mon |ma )?(?P<nom>[\w+. ]+?)\s+"
                       r"(?:est|serait|est bien)\s+(?:d[ée]j[àa] )?install[ée]e?(?:\s+(?:sur (?:mon|le|ce) (?:pc|ordi|ordinateur)|"
                       r"dans (?:ton|le|ce) programme|chez moi|ici))?\s*\??\W*$", re.I)
# nom dit -> mot cherché dans le menu Démarrer / les applications Windows
_CHERCHE_INSTALLE = {"claude": "Claude", "chrome": "Chrome", "google chrome": "Chrome", "firefox": "Firefox",
                     "edge": "Edge", "spotify": "Spotify", "discord": "Discord", "vlc": "VLC", "steam": "Steam",
                     "word": "Word", "excel": "Excel", "teams": "Teams", "ollama": "Ollama", "gemini": "Gemini"}


def _installe(mot):
    """Cherche dans le menu Démarrer (Get-StartApps : programmes classiques et applications du Store)."""
    mot = re.sub(r"[^\w+ .-]", "", mot)
    script = f"@(Get-StartApps | Where-Object {{ $_.Name -like '*{mot}*' }} | Measure-Object).Count"
    r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True,
                       text=True, timeout=30, creationflags=SANS_FENETRE)
    return int((r.stdout or "0").strip() or 0)


def commande_installe(t):
    m = _INSTALLE.match(t.replace("’", "'"))
    if not m:
        return None
    nom = _simple(m.group("nom"))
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


def commande(t, demander, annoncer=None):
    return commande_epeler(t) or commande_ouvert(t) or commande_installe(t)
