"""2.22 : « ferme tout sauf X », programme en arrière-plan, « affichage sur écran 2 », « ouvre VS Code ». Fausses fenêtres et faux
programmes : rien n'est fermé ni ouvert pour de vrai."""
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).parent.resolve()))
import bac_a_sable as b
import jarvis_demandes218 as d218
import jarvis_demandes222 as d
import jarvis_fenetres as f
import jarvis_placement as pl

c = b.c
ok = []


def verifier(nom, cond, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))


OUVERTES = [(1, "Roblox", "RobloxPlayerBeta"), (2, "Accueil - Google Chrome", "chrome"), (3, "Mails - Google Chrome", "chrome"),
            (4, "Lettre - Word", "WINWORD"), (5, "Discord", "Discord"), (6, "Documents", "explorer")]
fermees, attente = [], []
confirmer = attente.append


def dire(phrase, active=2):
    fermees.clear()
    attente.clear()
    with patch.object(f, "fenetres", lambda: [x for x in OUVERTES if x[0] not in fermees]), \
         patch.object(f, "fermer", fermees.append), patch.object(f, "active", lambda: active), \
         patch.object(d218, "_restreint", lambda: False), patch.object(d218.time, "sleep", lambda s: None):
        r = d.commande(phrase, confirmer)
        avant = list(fermees)
        if attente:
            attente[-1]()
        return r, avant, sorted(fermees)


for phrase, attendu in (
        ("ferme toutes les applications à part roblox.", [2, 3, 4, 5]), ("ferme tout sauf chrome", [1, 4, 5]),
        ("ferme toutes les fenêtres sauf discord et word", [1, 2, 3]), ("tu peux fermer tous les programmes ouverts sauf le navigateur", [1, 4, 5]),
        ("ferme tout sauf cette fenêtre", [1, 4, 5]), ("quitte toutes mes applis, sauf google chrome s'il te plaît", [1, 4, 5]),
        ("ferme tout mais laisse discord", [1, 2, 3, 4]), ("ferme les autres", None), ("ferme tout sauf toi", [1, 2, 3, 4, 5]),
        ("ferme toutes les autres fenêtres sauf roblox et chrome", [4, 5])):
    r, avant, apres = dire(phrase)
    if attendu is None:
        verifier(f"« {phrase} » : pas pour ici", r is None, r)
    else:
        verifier(f"« {phrase} » : bonnes fenêtres, et seulement après le oui", r and avant == [] and apres == attendu, (r, avant, apres))
r, _a, apres = dire("ferme tout sauf minecraft")
verifier("programme à garder introuvable : rien n'est fermé", "n'ai rien fermé" in r and not attente and apres == [], r)
r, _a, _b = dire("ferme toutes les applications à part roblox")
verifier("la question dit ce qui est gardé et ce qui est fermé", "Je garde Roblox" in r and "Chrome" in r and "Discord" in r, r)
r, _a, apres = dire("ferme tous les onglets sauf celui-là")
verifier("onglets sauf un : limite dite, rien n'est fermé", "rien fermé" in r and apres == [], r)
with patch.object(d218, "_restreint", lambda: True):
    r = d.commande("ferme tout sauf chrome", confirmer)
    verifier("profil enfant ou invité : refus", r and "rien fermé" in r or "ne ferme pas" in r, r)


# programme en arrière-plan
class Faux:
    def __init__(self, nom):
        self.info = {"name": nom, "exe": None}

    def terminate(self):
        MARCHE.discard(self.info["name"].lower())


MARCHE = {"steam.exe", "discord.exe"}


def fond(phrase, fenetres=()):
    attente.clear()
    with patch.object(d, "_processus", lambda exes: [Faux(n) for n in sorted(MARCHE) if n in exes]), \
         patch.object(d218, "_fenetres", lambda: list(fenetres)), patch.object(d218, "_restreint", lambda: False), \
         patch.object(d.time, "sleep", lambda s: None):
        r = d.commande(phrase, confirmer)
        tourne = set(MARCHE)
        return r, tourne, attente[-1]() if attente else None


r, tourne, fin = fond("steam est ouvert en arriere plan ferme le")
verifier("« steam est ouvert en arrière-plan, ferme-le » : question, puis arrêt vérifié", "arrière-plan" in r and "steam.exe" in tourne
         and fin == "C'est fait : Steam est complètement fermé.", (r, fin))
r, _t, fin = fond("ferme steam complètement")
verifier("Steam ne tourne plus : c'est dit", r and "ne tourne pas" in r and fin is None, r)
r, _t, _f = fond("ferme discord", [(5, "Discord", "Discord")])
verifier("Discord a une fenêtre : fermeture habituelle", r is None, r)
r, _t, fin = fond("ferme discord")
verifier("Discord sans fenêtre : question, puis arrêt", r and "arrière-plan" in r and "complètement fermé" in (fin or ""), (r, fin))
for phrase in ("ferme la porte", "ferme obs complètement", "coupe le son", "arrête la musique", "ferme chrome", "quitte la session", "steam est ouvert"):
    r, _t, _f = fond(phrase)
    verifier(f"« {phrase} » : pas pour ici", r is None, r)

# l'aiguillage complet : « sauf » ne peut plus fermer ce qu'il fallait garder
with patch.object(f, "fenetres", lambda: OUVERTES), patch.object(f, "fermer", fermees.append), patch.object(d218, "_restreint", lambda: False):
    fermees.clear()
    r = c.commande_instantanee(["ferme tout sauf chrome"])
    verifier("dans Jarvis entier : « ferme tout sauf chrome » ne ferme pas Chrome", fermees == [] and "Je garde Chrome" in str(r), r)

# écran
for phrase, ecran in (("affichage sur écran 2", 2), ("affichange sur ecran 2", 2), ("affiche-toi sur l'écran 2", 2), ("affichage sur l'autre écran", "autre"),
                      ("affiche youtube sur l'écran 2", None), ("affiche la météo", None), ("ouvre les paramètres d'affichage", None)):
    dem = pl._demande(phrase)
    verifier(f"« {phrase} » : {ecran or 'pas pour ici'}", (dem or {}).get("ecran") == ecran and (ecran or dem is None), dem)

# VS Code
ouverts = []
menu = {"visual studio code": ("Visual Studio Code", r"C:\faux\code.lnk")}
with patch.object(c, "_menu_demarrer", lambda *a: menu), patch.object(c.os, "startfile", ouverts.append, create=True), \
     patch.object(c, "_apprendre", lambda *a: None), patch.object(c, "applications_connues", lambda: {}):
    for phrase in ("ouvre mon vs code", "ouvre vscode", "lance vs code", "ouvre visual studio code"):
        ouverts.clear()
        r = c._commande_ouvrir(phrase)
        verifier(f"« {phrase} » ouvre Visual Studio Code", ouverts == [r"C:\faux\code.lnk"] and "Visual Studio Code" in str(r), r)
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
