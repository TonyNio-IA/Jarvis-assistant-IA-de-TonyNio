# -*- coding: utf-8 -*-
"""Essai lot 2 : « oui, j'autorise » ne vaut que pour l'action refusée, et jamais en mode enfant ou invité.
Fichiers provisoires : rien de réel touché."""
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
os.chdir(RACINE)

import jarvis_enfant  # noqa: E402
import jarvis_extras  # noqa: E402
import jarvis_permissions as P  # noqa: E402

DOSSIER = tempfile.mkdtemp(prefix="essai_perm2_")
P.FICHIER = os.path.join(DOSSIER, "permissions.json")
P.BASE = os.path.join(DOSSIER, "historique.db")
P.activer_historique()

echecs = []
total = 0


def verifie(nom, condition, detail=""):
    global total
    total += 1
    if not condition:
        echecs.append(f"{nom} {detail}")
        print("ECHEC", nom, detail)


def remettre():
    try:
        os.remove(P.FICHIER)
    except OSError:
        pass


def mode(enfant=False, invite=False):
    jarvis_enfant.actif = lambda: enfant
    jarvis_extras.invite = lambda: invite


class Conf:
    def __init__(self):
        self.action = None

    def __call__(self, action):
        self.action = action


mode()
INSTALL_A = "winget install --id Mozilla.Firefox"
INSTALL_A2 = "winget install --id VideoLAN.VLC"
INSTALL_B = "pip install requests"
INSTALL_C = "curl.exe -o x.exe https://exemple.fr/x.exe"
SUPPR = "Remove-Item C:\\essai -Recurse"

# 1. Les programmes reconnus
v = P._verbes(INSTALL_A)
verifie("verbes winget", v == {"installation": ["winget"]}, str(v))
verifie("verbes pip", P._verbes(INSTALL_B) == {"installation": ["pip"]})
verifie("verbes curl", P._verbes(INSTALL_C) == {"installation": ["curl"]}, str(P._verbes(INSTALL_C)))
verifie("verbes suppression", P._verbes(SUPPR) == {"suppression": ["remove-item"]}, str(P._verbes(SUPPR)))
verifie("rien de dangereux : aucun verbe", P._verbes("Get-Date") == {})

# 2. Refus -> « oui, j'autorise » -> la même action passe, une autre non
remettre()
verifie("1re installation refusée", P.decision(INSTALL_A) is not None)
r = P.commande("oui, j'autorise")
verifie("oui j'autorise noté", r and "trois minutes" in r, str(r))
verifie("même programme : passe", P.decision(INSTALL_A) is None)
verifie("accord consommé, même action : refusée", P.decision(INSTALL_A) is not None)
P.commande("oui j'autorise")
verifie("même programme, autre logiciel : refusé", P.decision(INSTALL_A2) is not None)
verifie("autre programme (pip) : refusé", P.decision(INSTALL_B) is not None)
verifie("autre programme (curl) : refusé", P.decision(INSTALL_C) is not None)
verifie("autre famille (suppression) : refusée", P.decision(SUPPR) is not None)

# 3. Après le refus de pip, un nouveau « oui » couvre pip (et c'est tout)
P.decision(INSTALL_B)                     # le « oui » vaut pour le DERNIER refus
r = P.commande("oui j'autorise")
verifie("2e autorisation notée", r and "trois minutes" in r, str(r))
verifie("pip maintenant autorisé", P.decision(INSTALL_B) is None)
verifie("winget toujours autorisé ? non : remplacé par pip", P.decision(INSTALL_A) is not None)

# 4. Délai dépassé
remettre()
P.decision(INSTALL_A)
P.commande("oui j'autorise")
import json  # noqa: E402
d = json.load(open(P.FICHIER, encoding="utf-8"))
d["autorisations"]["installation"]["jusqua"] -= 400
json.dump(d, open(P.FICHIER, "w", encoding="utf-8"))
verifie("autorisation expirée : refusée", P.decision(INSTALL_A) is not None)

# 5. Ancien format (nombre seul) : toujours compris, vaut pour toute la famille
remettre()
json.dump({"autorisations": {"installation": __import__("time").time() + 100}}, open(P.FICHIER, "w", encoding="utf-8"))
verifie("ancien format : winget passe", P.decision(INSTALL_A) is None)
verifie("ancien format : pip passe", P.decision(INSTALL_B) is None)
verifie("ancien format : suppression refusée", P.decision(SUPPR) is not None)

# 6. Commande mêlant deux programmes : tous doivent être couverts
remettre()
mixte = "winget install X ; pip install Y"
P.decision(INSTALL_A)
P.commande("oui j'autorise")
verifie("commande mixte winget+pip : refusée", P.decision(mixte) is not None)

# 7. Mode enfant : « oui j'autorise » refusé, rien ne passe
for nom_mode, args in (("enfant", dict(enfant=True)), ("invité", dict(invite=True))):
    remettre()
    mode()
    P.decision(INSTALL_A)
    mode(**args)
    r = P.commande("oui, j'autorise")
    verifie(f"{nom_mode} : « oui j'autorise » refusé", r and "ne peux pas" in r, str(r))
    verifie(f"{nom_mode} : action toujours refusée", P.decision(INSTALL_A) is not None)
    msg = P.decision(INSTALL_A)
    verifie(f"{nom_mode} : message pour Claude", msg and "mode enfant ou invité" in msg, str(msg))
    # une autorisation donnée AVANT par le propriétaire ne sert à rien tant que ce mode est actif
    mode()
    P.autoriser("installation", verbes=["winget"])
    verifie(f"{nom_mode} : (avant) autorisation valable en mode normal", P.decision(INSTALL_A) is None)
    mode(**args)
    verifie(f"{nom_mode} : autorisation déjà donnée ignorée", P.decision(INSTALL_A) is not None)
    # retour au mode normal : tout redevient comme avant
    mode()
    verifie(f"{nom_mode} : retour normal, autorisation valable", P.decision(INSTALL_A) is None)

# 8. Mode enfant : assouplir une permission est refusé, durcir reste possible
remettre()
mode(enfant=True)
c = Conf()
r = P.commande("tu peux installer sans me demander", c)
verifie("enfant : assouplir refusé", r and "ne change pas" in r and c.action is None, str(r))
r = P.commande("interdis les installations", c)
verifie("enfant : durcir possible", r and "interdites" in r, str(r))
mode()
remettre()
c = Conf()
P.commande("interdis les installations", c)
mode(invite=True)
c = Conf()
r = P.commande("mets les installations en confirmation", c)
verifie("invité : assouplir (interdit -> confirmer) refusé", r and "ne change pas" in r, str(r))
verifie("invité : niveau resté interdit", P.niveau("installation") == "interdit")

# 9. Une action déjà préparée avant le mode enfant ne peut plus assouplir
mode()
remettre()
P.regler("installation", "interdit")
c = Conf()
P.commande("mets les installations en confirmation", c)
verifie("action préparée en mode normal", callable(c.action))
mode(enfant=True)
r = c.action()
verifie("action préparée exécutée en mode enfant : refusée", "ne change pas" in r and P.niveau("installation") == "interdit", str(r))

# 10. Niveau interdit : inchangé
mode()
remettre()
P.regler("installation", "interdit")
verifie("interdit : refusé", "interdit" in (P.decision(INSTALL_A) or ""))

# 11. « oui j'autorise » sans refus récent : rien
remettre()
verifie("sans refus : phrase ignorée", P.commande("oui j'autorise") is None)

print(f"\nPermissions lot 2 : {total - len(echecs)} bons, {len(echecs)} échecs")
sys.exit(1 if echecs else 0)
