# -*- coding: utf-8 -*-
"""Essai (04/12/2026 au soir) : le gardien passe au réacteur léger après des plantages de l'affichage (PC 0b1577), et un
installateur bloqué depuis plus de 20 minutes est arrêté (PC b5c708). Dossier provisoire (mkdtemp), faux processus."""
import json
import os
import sys
import tempfile
import time
import types

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROVISOIRE = tempfile.mkdtemp(prefix="jarvis_blocages_")
os.environ.setdefault("JARVIS_DONNEES_ESSAI", PROVISOIRE)
os.environ["JARVIS_SANS_VOIX"] = "1"
sys.path.insert(0, RACINE)
os.chdir(RACINE)
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
rates = []


def verifie(nom, condition, detail=""):
    print(("OK   " if condition else "NON  ") + nom + (f"  [{detail}]" if detail and not condition else ""))
    if not condition:
        rates.append(nom)


# ---------------------------------------------------------------- 1. le gardien et les plantages de l'affichage
import jarvis_gardien as G

G.chemin = lambda *m: os.path.join(PROVISOIRE, *m)
G.noter = lambda message: None
reprises, retours = [], []
G.ecrire_reprise = lambda cause, detail: reprises.append((cause, detail))
G.sauvegarde_en_attente = lambda: True
G.revenir_en_arriere = lambda: retours.append(1) or ("2.03", "2.01")
leger = os.path.join(PROVISOIRE, "mode_leger.json")
lire = lambda: json.load(open(leger, encoding="utf-8")) if os.path.exists(leger) else None
ACCES = 0xC0000005

G._plantages_memoire = 0
n = G.apres_arret(ACCES, 14, 0)
verifie("1er plantage de l'affichage : rien n'est encore changé", lire() is None and n == 1)
n = G.apres_arret(ACCES, 6, n)
verifie("2e plantage de suite : réacteur léger", (lire() or {}).get("choix") == "toujours" and "gardien" in lire().get("raison", ""))
verifie("... et pas de retour en arrière de version", n == 0 and not retours)
n = G.apres_arret(ACCES, 6, n)
n = G.apres_arret(ACCES, 6, n)
n = G.apres_arret(ACCES, 6, n)
verifie("si ça plante encore en léger : le retour en arrière joue comme avant (3 arrêts)", len(retours) == 1)

os.remove(leger)
retours.clear()
G._plantages_memoire = 0
json.dump({"choix": "jamais"}, open(leger, "w", encoding="utf-8"))
n = G.apres_arret(ACCES, 5, 0)
n = G.apres_arret(ACCES, 5, n)
verifie("la personne a choisi « jamais » : son choix est respecté", lire() == {"choix": "jamais"})
os.remove(leger)
G._plantages_memoire = 0
json.dump({"choix": "auto", "actif": False}, open(leger, "w", encoding="utf-8"))
G.apres_arret(ACCES, 5, 0)
G.apres_arret(1, 5, 0)                       # un autre plantage entre les deux : le compte repart
G.apres_arret(ACCES, 5, 0)
verifie("deux plantages de l'affichage non consécutifs : rien", lire().get("choix") == "auto")
G.apres_arret(ACCES, 5, 0)
verifie("le réglage « auto » existant est gardé et complété", lire().get("choix") == "toujours" and lire().get("actif") is False)
os.remove(leger)
G._plantages_memoire = 0
G.apres_arret(ACCES, 300, 0)
G.apres_arret(ACCES, 300, 0)
verifie("plantages après plus de 2 minutes de marche : pas concernés", lire() is None)
retours.clear()
n = 0
for _ in range(3):
    n = G.apres_arret(1, 5, n)
verifie("un plantage ordinaire après une mise à jour : retour en arrière, comme avant", len(retours) == 1 and lire() is None)

# ---------------------------------------------------------------- 2. l'installateur bloqué
import jarvis_maj as M

tues = []


class FauxProcessus:
    def __init__(self, nom, age):
        self.info = {"name": nom, "create_time": time.time() - age}

    def kill(self):
        tues.append(self.info["name"])


def faux_psutil(liste):
    m = types.ModuleType("psutil")
    m.process_iter = lambda champs=None: iter(liste)
    return m


vrai = sys.modules.get("psutil")
try:
    sys.modules["psutil"] = faux_psutil([FauxProcessus("Installer-Jarvis.exe", 90), FauxProcessus("chrome.exe", 99999),
                                         FauxProcessus("pythonw.exe", 99999)])
    verifie("installateur lancé depuis 90 secondes : laissé tranquille", M._arreter_installateur_bloque() == 0 and not tues)
    sys.modules["psutil"] = faux_psutil([FauxProcessus("Installer-Jarvis.exe", 3900), FauxProcessus("Installer-Jarvis-2.exe", 1500),
                                         FauxProcessus("chrome.exe", 99999), FauxProcessus("Installer-Autre.exe", 99999),
                                         FauxProcessus(None, 99999)])
    verifie("installateurs de Jarvis bloqués depuis plus de 20 minutes : arrêtés, et eux seuls",
            M._arreter_installateur_bloque() == 2 and sorted(tues) == ["Installer-Jarvis-2.exe", "Installer-Jarvis.exe"], str(tues))
finally:
    if vrai is not None:
        sys.modules["psutil"] = vrai
    else:
        sys.modules.pop("psutil", None)
source = open(os.path.join(RACINE, "jarvis_maj.py"), encoding="utf-8").read()
verifie("appelé quand le fichier de l'installateur est déjà utilisé",
        source.index("if _arreter_installateur_bloque():") > source.index("installateur déjà lancé : pas la connexion"))

print()
print(f"{'TOUT EST BON' if not rates else 'ÉCHEC'} : {len(rates)} vérification(s) ratée(s)")
sys.exit(1 if rates else 0)
