# -*- coding: utf-8 -*-
"""1.82 : imprimante 3D (rapport du PC 7912fb : « connecte-toi à ma Anycubic Kobra X »), ajouter une imprimante,
et « à quel Wi-Fi est connecté le PC ». Rien n'est ouvert ni lu pour de vrai : tout est simulé."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import sys
sys.path.insert(0, _RACINE)
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_imprimante3d as i3, jarvis_wifi as w, jarvis_vouvoyer as v
ok = ko = 0


def verif(nom, cond, detail=""):
    global ok, ko
    ok += bool(cond); ko += not cond
    print("OK " if cond else "NON", nom, ("| " + str(detail)) if detail and not cond else "")


ouverts = []
i3.ouvrir = ouverts.append
i3._raccourcis = []
for phrase, marque in (("conncte toi a ma anycubic kobra x", "Anycubic"), ("comment te connecter a ma anycubic kobra x", "Anycubic"),
                       ("connecte-toi à mon imprimante 3d", ""), ("relie-toi à ma bambu lab", "Bambu Lab"),
                       ("lance une impression sur ma creality ender 3", "Creality"), ("où en est l'impression de mon imprimante 3d", ""),
                       ("tu peux piloter ma prusa", "Prusa"), ("imprime ce fichier sur mon imprimante 3d", "")):
    r = i3.commande(phrase)
    verif(f"« {phrase} » : réponse honnête", r and r.startswith("Je ne sais pas encore piloter une imprimante 3D") and
          (marque in r), r)
verif("sans logiciel : conseil Anycubic Slicer Next", "Anycubic Slicer Next" in i3.commande("connecte-toi à ma kobra x"))
verif("rien n'a été ouvert sans logiciel installé", ouverts == [])
i3._raccourcis = [r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs\Anycubic\Désinstaller Anycubic Slicer Next.lnk",
                  r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs\Anycubic\Anycubic Slicer Next.lnk"]
r = i3.commande("connecte toi à ma anycubic kobra x")
verif("logiciel installé : il est ouvert (pas le désinstalleur)", ouverts and ouverts[-1].endswith("\\Anycubic Slicer Next.lnk"), ouverts)
verif("logiciel installé : on le dit", "J'ouvre Anycubic Slicer Next" in (r or ""), r)
i3._raccourcis = [r"C:\x\OrcaSlicer.lnk"]
del ouverts[:]
r = i3.commande("connecte-toi à ma creality k1")
verif("autre marque : un slicer général (OrcaSlicer) est ouvert", ouverts == [r"C:\x\OrcaSlicer.lnk"], ouverts)
i3._raccourcis = []
for phrase in ("c'est quoi une imprimante 3d", "quelle est la meilleure imprimante 3d", "combien coûte une anycubic kobra x",
               "quelle imprimante 3d choisir"):
    verif(f"« {phrase} » : laissé à l'assistant", i3.commande(phrase) is None)
del ouverts[:]
for phrase in ("connecte-toi à mon imprimante", "ajoute mon imprimante", "installe l'imprimante", "relie l'imprimante au pc",
               "connecter une imprimante", "configure mon imprimante"):
    r = i3.commande(phrase)
    verif(f"« {phrase} » : Imprimantes et scanners", r and "Imprimantes et scanners" in r and ouverts[-1:] == ["ms-settings:printers"], r)
for phrase in ("l'imprimante a encore de l'encre", "comment va l'imprimante", "imprime ce document", "ouvre chrome"):
    verif(f"« {phrase} » : pas pour ce module", i3.commande(phrase) is None)
r = i3.commande("connecte-toi à mon imprimante")
verif("vouvoiement : la phrase passe entière", "Il suffit d'allumer" in v.vouvoyer(r) and v.vouvoyer(r) != "" , v.vouvoyer(r))
r3 = i3.commande("connecte-toi à ma kobra x")
verif("vouvoiement 3D : « passez par », « dites-moi »", "passez par" in v.vouvoyer(r3) and "dites-moi" in v.vouvoyer(r3), v.vouvoyer(r3))

NETSH_FR = """
Il existe 1 interface sur le système :

    Nom                    : Wi-Fi
    Description            : Intel(R) Wi-Fi 6 AX201 160MHz
    État                   : connecté
    SSID                   : Freebox-3A2B1C
    BSSID                  : 34:27:92:aa:bb:cc
    Type de réseau         : Infrastructure
"""
NETSH_DECO = """
    Nom                    : Wi-Fi
    État                   : déconnecté
"""
w.lecteur = lambda: NETSH_FR
for phrase in ("tu es connecté au même wifi", "à quel wifi est connecté le pc", "quel est mon wifi", "sur quel réseau tu es connecté",
               "on est sur le même réseau", "quel wifi j'utilise"):
    r = w.commande(phrase)
    verif(f"« {phrase} » : nom du Wi-Fi", r and "« Freebox-3A2B1C »" in r and "34:27" not in r, r)
verif("même réseau : explication en plus", "même réseau" in w.commande("tu es connecté au même wifi"))
w.lecteur = lambda: NETSH_DECO
verif("pas de Wi-Fi : câble", "câble" in w.commande("à quel wifi est connecté le pc"))
w.lecteur = lambda: ""
verif("pas de carte Wi-Fi : câble", "câble" in w.commande("quel est mon wifi"))
w.lecteur = lambda: (_ for _ in ()).throw(OSError("x"))
verif("erreur de lecture : phrase claire", "n'arrive pas" in w.commande("quel est mon wifi"))
w.lecteur = lambda: NETSH_FR
r = w.commande("le wifi est lent")       # 2.19 : diagnostic local, d'après ce que Windows indique (jamais inventé)
verif("« le wifi est lent » : diagnostic local, avec le test de débit proposé", r and "débit" in r and "signal" in r.lower(), r)
w.lecteur = lambda: NETSH_DECO
verif("« le wifi est lent », Wi-Fi déconnecté : dit", "déconnectée" in (w.commande("le wifi est lent") or ""), w.commande("le wifi est lent"))
w.lecteur = lambda: NETSH_FR
for phrase in ("change le mot de passe du wifi", "quel est le mot de passe du wifi", "connecte-toi au wifi", "coupe le wifi",
               "ouvre les paramètres wifi"):
    verif(f"« {phrase} » : pas pour ce module", w.commande(phrase) is None, w.commande(phrase))
print(f"{ok} / {ok + ko} essais réussis.")
sys.exit(1 if ko else 0)
