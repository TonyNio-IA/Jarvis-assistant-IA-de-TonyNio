"""Essai 1.85 : alertes materiel parlees - coupees par defaut, cinq minutes de suite, programme responsable, 2 par jour."""
import datetime
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_alertes as A

echecs = []


def verifier(nom, ok, detail=""):
    print(("OK   " if ok else "ECHEC"), nom, ("" if ok else detail))
    if not ok:
        echecs.append(nom)


tmp = tempfile.mkdtemp(prefix="essai_materiel_")
A._fichier_force = os.path.join(tmp, "alertes.json")
import jarvis_reglages_ui as UI
UI.FICHIER = os.path.join(tmp, "preferences.json")      # jamais les vraies preferences
dites, gardees, lectures = [], [], []
A.diffuseur = lambda i, t: dites.append(t) or True
A.consigneur = lambda i, t: gardees.append(t)
A.sonde_internet = lambda: True
heure = [datetime.datetime(2026, 12, 2, 14, 0).timestamp()]
A.maintenant = lambda: heure[0]
etat = {"cpu": 5.0, "memoire": 40.0, "temperature": None,
        "processus": [("chrome", 60.0, 5.0), ("chrome", 25.0, 4.0), ("Code", 30.0, 3.0), ("System Idle Process", 0, 0)]}


def lecteur():
    lectures.append(1)
    return dict(etat)


A.lecteur_charge = lecteur


def tours(n, **maj):
    etat.update(maj)
    sortie = []
    for _ in range(n):
        heure[0] += 60
        sortie += A.controle_materiel()
    return sortie


# 1) coupees par defaut : un_tour ne lit rien
verifier("coupees par defaut", A.actif("materiel") is False and A.actif() is True)
A.un_tour(1)
verifier("coupees : aucune lecture de la charge", not lectures)

# 2) l'utilisateur les active a la voix
r = A.commande("active les alertes matériel")
verifier("activees a la voix", A.actif("materiel") is True and r and "matériel" in r, str(r))
A.un_tour(2)
verifier("activees : la charge est lue", len(lectures) >= 1)

# 3) cinq minutes de suite avant de parler
tours(4, cpu=95.0)
verifier("4 minutes : rien dit", not dites)
v = tours(1, cpu=95.0)
verifier("5e minute : alerte dite", "dire" in v and len(dites) == 1, str(v))
verifier("programme responsable nomme (regroupe par nom)", dites and "chrome" in dites[0], str(dites))
verifier("ne propose pas de fermer", dites and "ferme" not in dites[0].lower())
verifier("l'Idle n'est jamais accuse", dites and "idle" not in dites[0].lower())

# 4) pas de repetition (cooldown)
v = tours(5, cpu=95.0)
verifier("pas de repetition tout de suite", len(dites) == 1, str(dites))

# 5) memoire presque pleine : 3 minutes
heure[0] += 3600
etat["cpu"] = 10.0
tours(2, memoire=97.0)
verifier("memoire : 2 minutes, rien", len(dites) == 1)
v = tours(1, memoire=97.0)
verifier("memoire : 3e minute, alerte dite", len(dites) == 2 and "mémoire" in dites[1], str(dites))

# 6) plafond de 2 par jour : la 3e est seulement gardee
heure[0] += 3600
etat.update(memoire=40.0)
tours(1)
heure[0] += 4 * 3600
v = tours(5, cpu=96.0, processus=[("Zoom", 70.0, 2.0)])
verifier("3e alerte du jour : gardee, pas dite", len(dites) == 2 and any("Zoom" in g for g in gardees), str((dites, gardees)))

# 7) la nuit : jamais dite
heure[0] = datetime.datetime(2026, 12, 3, 23, 30).timestamp()
avant = len(dites)
etat.update(cpu=5.0, processus=[("Word", 80.0, 1.0)])
tours(1)
tours(5, cpu=97.0)
verifier("la nuit : rien dit", len(dites) == avant, str(dites))

# 8) programme inconnu : on le dit honnetement
heure[0] = datetime.datetime(2026, 12, 4, 12, 0).timestamp()
etat.update(cpu=5.0)
tours(1)
v = tours(5, cpu=98.0, processus=[])
verifier("responsable inconnu : phrase honnete", dites and "Je ne vois pas quel programme" in dites[-1], str(dites))

# 9) desactivation a la voix
r = A.commande("désactive les alertes matériel")
verifier("desactivees a la voix", A.actif("materiel") is False, str(r))

# 9b) l'interrupteur des Reglages suit la voix, et l'inverse
verifier("Reglages : valeur d'origine = coupe", A.MATERIEL_AFFICHE is False and UI.DEFAUTS.get("alertes_materiel") in (None, False))
A.commande("active les alertes matériel")
verifier("voix -> Reglages a jour", UI.choix_actuel("alertes_materiel") is True)
UI.regler("alertes_materiel", False)
verifier("Reglages -> alertes coupees", A.actif("materiel") is False)
UI.regler("alertes_materiel", True)
verifier("Reglages -> alertes actives", A.actif("materiel") is True)
A.commande("désactive les alertes matériel")

# 9c) plan a la lettre : « processeur > 90 % » (90 pile ne suffit pas) ; temperature : le programme responsable est dit
A.commande("active les alertes mat\u00e9riel")
heure[0] += 2 * 86400
A._charge["cpu"], A._charge["memoire"] = [], []
avant = len(dites)
tours(5, cpu=90.0, temperature=None, processus=[("Zoom", 70.0, 2.0)])
verifier("90 % pile pendant 5 minutes : rien dit", len(dites) == avant, str(dites[avant:]))
heure[0] += 86400
etat.update(cpu=5.0)
tours(1, temperature=95.0, processus=[("Blender", 90.0, 3.0)])
verifier("temperature : le programme responsable est dit", len(dites) > avant and "chauffe beaucoup" in dites[-1]
         and "Blender" in dites[-1] and "ferme" not in dites[-1].lower(), str(dites[-1:]))
etat.update(temperature=None)
A.commande("d\u00e9sactive les alertes mat\u00e9riel")

# 10) les autres alertes restent comme avant
verifier("internet toujours actif par defaut", A.actif("internet") is True and A.actif("systeme") is True)

print("RESULTAT :", "tout est bon" if not echecs else f"{len(echecs)} echec(s)")
sys.exit(1 if echecs else 0)
