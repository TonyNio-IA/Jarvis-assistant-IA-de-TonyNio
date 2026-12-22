"""2.20 : la recherche des programmes qui jouent du son (pause automatique pendant que Claude parle) ne recrée plus le
périphérique de sortie toutes les 5 secondes : elle passe par le gestionnaire gardé, comme le suivi de la musique.
La vraie fonction lecture_en_cours est extraite de jarvis_claude.py et jouée avec de faux programmes : mêmes réponses
qu'avant. Aucun son, aucun micro, aucun réseau, aucun réglage."""
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail != "" and not cond else ""))


source = (RACINE / "jarvis_claude.py").read_text("utf8")
trouve = re.search(r"^def lecture_en_cours\(\):\n.*?(?=^\S)", source, re.S | re.M)
verifier(trouve is not None, "la fonction lecture_en_cours est retrouvée dans jarvis_claude.py")
corps = trouve.group(0) if trouve else ""
verifier("_toutes_sessions()" in corps, "elle passe par le gestionnaire de sessions gardé")
verifier("GetAllSessions" not in corps, "elle ne recrée plus le périphérique de sortie à chaque recherche")
verifier("DELAI_RECHERCHE_PROGRAMMES" in corps, "la liste n'est toujours relue que de temps en temps")


class Compteur:
    def __init__(self, niveau):
        self.niveau = niveau

    def GetPeakValue(self):
        return self.niveau


class Controle:
    def __init__(self, niveau):
        self.niveau = niveau

    def QueryInterface(self, _interface):
        return Compteur(self.niveau)


class Session:
    def __init__(self, nom, niveau):
        self.nom, self._ctl = nom, Controle(niveau)


class Horloge:
    maintenant = 1000.0

    def time(self):
        return self.maintenant


def jouer(sessions, audio=object()):
    """Renvoie (réponse, nombre de recherches) pour deux appels rapprochés puis un appel 6 secondes plus tard."""
    recherches = []

    def toutes():
        recherches.append(1)
        if isinstance(sessions, Exception):
            raise sessions
        return list(sessions)

    horloge = Horloge()
    espace = {"time": horloge, "AudioUtilities": audio, "IAudioMeterInformation": object(), "_compteurs": [],
              "_compteurs_date": 0.0, "DELAI_RECHERCHE_PROGRAMMES": 5, "PROGRAMMES_A_IGNORER": ("claude.exe",),
              "_toutes_sessions": toutes, "_nom_programme": lambda s: s.nom}
    exec(corps, espace)
    premiere = espace["lecture_en_cours"]()
    horloge.maintenant += 1
    deuxieme = espace["lecture_en_cours"]()
    apres_deux = len(recherches)
    horloge.maintenant += 6
    troisieme = espace["lecture_en_cours"]()
    return premiere, deuxieme, troisieme, apres_deux, len(recherches)


if corps:
    r = jouer([Session("claude.exe", 0.4), Session("chrome.exe", 0.0)])
    verifier(r[:3] == (True, True, True), "Claude joue du son : lecture en cours", r)
    verifier(r[3] == 1 and r[4] == 2, "une seule recherche pour deux appels rapprochés, une nouvelle après 5 secondes", r)
    r = jouer([Session("claude.exe", 0.0), Session("chrome.exe", 0.9)])
    verifier(r[:3] == (False, False, False), "seul un autre programme joue : pas de lecture en cours", r)
    r = jouer([Session("", 0.9), Session("spotify.exe", 0.9)])
    verifier(r[:3] == (False, False, False), "un programme sans nom n'est jamais pris pour Claude", r)
    r = jouer([Session("claude.exe", 0.005)])
    verifier(r[:3] == (False, False, False), "Claude ouvert mais silencieux : pas de lecture en cours", r)
    r = jouer([])
    verifier(r[:3] == (False, False, False), "aucun programme : pas de lecture en cours", r)
    r = jouer(OSError("sortie son débranchée"))
    verifier(r[:3] == (False, False, False), "sortie son indisponible : réponse « non », sans erreur", r)
    r = jouer([Session("claude.exe", 0.4)], audio=None)
    verifier(r[:3] == (False, False, False) and r[4] == 0, "sans la bibliothèque de son : « non », aucune recherche", r)

print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
