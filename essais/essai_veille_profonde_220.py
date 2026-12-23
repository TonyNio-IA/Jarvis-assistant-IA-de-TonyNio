"""2.20 : le réacteur ne ralentit (5 images par seconde) qu'en veille profonde, et se réveille aussi vite qu'avant.
Les vraies fonctions sont extraites de jarvis_affichage.py et jouées avec un faux réacteur : aucune fenêtre, aucun son,
aucun micro, aucun réglage."""
import math
import re
import sys
import textwrap
import time
from pathlib import Path
from types import SimpleNamespace as Objet

RACINE = Path(__file__).resolve().parent.parent
ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail != "" and not cond else ""))


source = (RACINE / "jarvis_affichage.py").read_text("utf8")
reacteur = (RACINE / "jarvis_reacteur.py").read_text("utf8")


def methode(nom):
    t = re.search(rf"^    def {nom}\(.*?(?=^    def )", source, re.S | re.M)
    return textwrap.dedent(t.group(0)) if t else ""


def nombre(nom, texte):
    t = re.search(rf"^{nom} = (\d+)", texte, re.M)
    return int(t.group(1)) if t else None


profonde, longue, veille = (nombre(n, reacteur) for n in ("IMAGES_VEILLE_PROFONDE", "IMAGES_VEILLE_LONGUE", "IMAGES_VEILLE"))
verifier(profonde == 5 and longue == 8 and veille == 10, "les autres allures de veille n'ont pas changé", (profonde, longue, veille))
verifier(nombre("IMAGES_ACTIF", reacteur) == 30 and nombre("IMAGES_MAIN", reacteur) == 60, "30 images quand Jarvis écoute ou parle (2.22), 60 seulement quand on le déplace ou dans son menu")
delai = nombre("DELAI_PROFOND", source)
verifier(delai == 120, "deux minutes sans rien avant la veille profonde", delai)
code = methode("_veille_profonde") + "\n" + methode("_attendre_profond")
verifier("_veille_profonde" in code and "_attendre_profond" in code, "les deux fonctions sont retrouvées")

claude = Objet(niveau_musique=0.0)
evenements = []
espace = {"math": math, "time": time, "jarvis_claude": claude, "DELAI_PROFOND": delai,
          "pygame": Objet(event=Objet(peek=lambda: bool(evenements)))}
exec(code, espace)


def reac(**change):
    r = Objet(src=Objet(etat_actuel="veille", texte_depuis=0.0), _regard=(0.0, 0.0), _regard_avant=(0.0, 0.0), _forme=0.0,
              _musique=0.0, _dernier_actif=1000.0, _dernier_eveil=1000.0, t0=900.0)
    for nom, valeur in change.items():
        setattr(r, nom, valeur)
    return r


def juge(r, maintenant=1000.0 + 121):
    return espace["_veille_profonde"](r, maintenant)


verifier(juge(reac()) is True, "rien depuis plus de deux minutes : veille profonde")
verifier(not juge(reac(), 1000.0 + 119), "moins de deux minutes : allure habituelle")
verifier(not juge(reac(_dernier_eveil=1100.0)), "fête, vigilance ou texte récent : allure habituelle")
verifier(not juge(reac(_forme=1.0)), "réacteur à sa taille normale : allure habituelle")
verifier(not juge(reac(_musique=0.3)), "il danse encore sur la musique : allure habituelle")
claude.niveau_musique = 0.2
verifier(not juge(reac()), "la musique vient de commencer : allure habituelle")
claude.niveau_musique = 0.0
verifier(not juge(reac(_regard=(3.0, 1.0))), "le cœur suit la souris : allure habituelle")
r = reac(_regard=(3.0, 1.0))
juge(r)
verifier(juge(r), "la souris ne bouge plus : la veille profonde revient")
for etat in ("ecoute", "traitement", "reponse", "erreur", "rappel", "arret", "demarrage"):
    verifier(not juge(reac(src=Objet(etat_actuel=etat, texte_depuis=0.0))), f"état « {etat} » : jamais de veille profonde")
r = reac()
del r._dernier_eveil, r._regard_avant
verifier(not juge(r) and juge(r), "attributs pas encore posés : aucune erreur, prudent à la première image")


def attendre(r, pendant=None):
    vrai, compte = time.sleep, [0]

    def dormir(s):
        vrai(s)
        compte[0] += 1
        if compte[0] == 1 and pendant:
            pendant(r)
    espace["time"] = Objet(perf_counter=time.perf_counter, sleep=dormir)
    d = time.perf_counter()
    coupe = espace["_attendre_profond"](r, d, 0.2)
    return coupe, time.perf_counter() - d


coupe, duree = attendre(reac())
verifier(coupe is False and duree >= 0.199, "sans rien : l'image suivante attend 0,2 s", duree)
for nom, action in (("Jarvis se réveille", lambda r: setattr(r.src, "etat_actuel", "ecoute")),
                    ("un texte arrive", lambda r: setattr(r.src, "texte_depuis", 5.0)),
                    ("la musique commence", lambda r: setattr(claude, "niveau_musique", 0.5)),
                    ("un clic arrive", lambda r: evenements.append(1))):
    coupe, duree = attendre(reac(), action)
    verifier(coupe is True, f"{nom} : l'attente s'arrête tout de suite", duree)
    claude.niveau_musique = 0.0
    evenements.clear()

boucle = source[source.index("    def lancer(self):"):]
verifier(re.search(r"if self\._veille_profonde\(maintenant\) and not actif:\s+if self\._attendre_profond\(debut_image", boucle) is not None,
         "la boucle du réacteur s'en sert, jamais quand Jarvis est actif")
verifier(boucle.index("_veille_profonde") > boucle.index("charge.observer("), "la décision du mode léger n'est pas touchée")

print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
