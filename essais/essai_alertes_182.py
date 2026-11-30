# -*- coding: utf-8 -*-
"""Essai 1.82 : alertes proactives (Internet, Windows, mission, mise à jour), règles anti-harcèlement, centre de notifications."""
import datetime
import os
import shutil
import sys
import tempfile

os.environ["JARVIS_STYLE_ESSAI"] = "naturel"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_alertes as A
import jarvis_annonces as N

ok = ko = 0


def verif(nom, condition, detail=""):
    global ok, ko
    if condition:
        ok += 1
    else:
        ko += 1
        print("ÉCHEC :", nom, "->", detail)


dossier = tempfile.mkdtemp(prefix="essai_alertes_")
A._fichier_force = os.path.join(dossier, "alertes.json")
N.FICHIER_HISTORIQUE = os.path.join(dossier, "historique.json")
N.FICHIER_VUES = os.path.join(dossier, "vues.json")
N._actif = lambda: True


def ts(h, m=0, jour=3):
    return datetime.datetime(2026, 12, jour, h, m).timestamp()


horloge = [ts(10)]
A.maintenant = lambda: horloge[0]
dits, notees = [], []
A.diffuseur = lambda i, t: (dits.append((i, t)), True)[1]
A.consigneur = lambda i, t: (notees.append((i, t)), True)[1]


def raz():
    dits.clear()
    notees.clear()
    try:
        os.remove(A._fichier_force)
    except OSError:
        pass
    A._internet.update({"echecs": 0, "depuis": None, "dite": False, "dernier": None})


# ---------- decider : les règles ----------
raz()
etat = {"vues": {}, "dites": []}
verif("jour : dire", A.decider("internet", "x", False, ts(10), etat) == "dire")
verif("nuit 23 h : noter", A.decider("internet", "x", False, ts(23), etat) == "noter")
verif("nuit 3 h : noter", A.decider("internet", "x", True, ts(3), etat) == "noter")
verif("nuit même grave : noter", A.decider("systeme", "d", True, ts(23, 30), etat) == "noter")
verif("22 h 29 : encore dire", A.decider("internet", "x", False, ts(22, 29), etat) == "dire")
verif("7 h 29 : noter", A.decider("internet", "x", False, ts(7, 29), etat) == "noter")
verif("7 h 31 : dire", A.decider("internet", "x", False, ts(7, 31), etat) == "dire")
etat = {"vues": {"internet|panne": ts(10)}, "dites": [ts(10)]}
verif("même alerte : rien (6 h)", A.decider("internet", "panne", False, ts(15), etat) == "rien")
verif("même alerte après 6 h : dire", A.decider("internet", "panne", False, ts(16, 30), etat) == "dire")
verif("autre alerte < 45 min : noter", A.decider("systeme", "disque", False, ts(10, 30), etat) == "noter")
verif("autre alerte grave < 45 min : dire", A.decider("systeme", "disque", True, ts(10, 30), etat) == "dire")
verif("autre alerte > 45 min : dire", A.decider("systeme", "disque", False, ts(11), etat) == "dire")
etat = {"vues": {}, "dites": [ts(8), ts(9), ts(10)]}
verif("4e du jour : noter", A.decider("systeme", "disque", False, ts(14), etat) == "noter")
verif("4e du jour même grave : noter", A.decider("systeme", "disque", True, ts(14), etat) == "noter")
verif("lendemain : dire", A.decider("systeme", "disque", False, ts(10, 0, jour=4), etat) == "dire")
etat = {"vues": {"mission|123-0": ts(10)}, "dites": []}
verif("mission : une seule fois", A.decider("mission", "123-0", False, ts(10, 0, jour=20), etat) == "rien")
etat = {"vues": {"systeme|disque": ts(10)}, "dites": []}
verif("Windows : 24 h", A.decider("systeme", "disque", False, ts(20), etat) == "rien"
      and A.decider("systeme", "disque", False, ts(10, 5, jour=4), etat) == "dire")

# ---------- Internet ----------
raz()
etat_reseau = [True]
A.sonde_internet = lambda: etat_reseau[0]
horloge[0] = ts(10)
verif("réseau ok : rien", A.controle_internet() is None)
etat_reseau[0] = False
for i in range(2):
    horloge[0] += 120
    verif(f"échec {i + 1} : on attend", A.controle_internet() is None)
horloge[0] += 120
v = A.controle_internet()
verif("3e échec : alerte dite", v == "dire" and len(dits) == 1 and "Internet" in dits[0][1] and "minutes" in dits[0][1], (v, dits))
verif("tutoiement central", "Vous" not in dits[0][1])
horloge[0] += 120
verif("panne qui continue : pas de répétition", A.controle_internet() == "rien" and len(dits) == 1, dits)
for _ in range(30):                                 # une heure de panne, contrôlée toutes les 2 minutes
    horloge[0] += 120
    A.controle_internet()
etat_reseau[0] = True
v = A.controle_internet()
verif("retour dit", v == "dire" and "revenu" in dits[-1][1], (v, dits))
etat_reseau[0] = False
horloge[0] += 120
A.controle_internet()
verif("coupure brève (1 échec) : rien", len(dits) == 2, dits)
etat_reseau[0] = True
horloge[0] += 120
verif("retour sans alerte précédente : rien", A.controle_internet() is None and len(dits) == 2, dits)

raz()                                         # PC en veille : un trou dans les contrôles n'est pas une panne
etat_reseau[0] = False
horloge[0] = ts(10)
A.controle_internet()
horloge[0] += 120
A.controle_internet()
horloge[0] += 3600                            # le PC dormait une heure
verif("après veille : compteur remis à zéro", A.controle_internet() is None and A._internet["echecs"] == 1, A._internet)

raz()                                         # la nuit : gardée, pas dite
etat_reseau[0] = False
horloge[0] = ts(23)
for i in range(3):
    horloge[0] += 120
    v = A.controle_internet()
verif("nuit : alerte gardée sans être dite", v == "noter" and not dits and len(notees) == 1, (v, dits, notees))

# ---------- Windows ----------
raz()
horloge[0] = ts(10)
verif("disque classé grave", A.classer_evenement({"source": "disk", "id": 7})[2] is True)
verif("Ntfs / volmgr aussi", A.classer_evenement({"source": "Ntfs"}) and A.classer_evenement({"source": "volmgr"}))
verif("matériel classé grave", A.classer_evenement({"source": "Microsoft-Windows-WHEA-Logger"})[0] == "materiel")
verif("arrêt brutal : pas grave", A.classer_evenement({"source": "Microsoft-Windows-Kernel-Power", "id": 41})[2] is False)
verif("bruit ignoré", A.classer_evenement({"source": "Service Control Manager", "id": 7000}) is None
      and A.classer_evenement({"source": "Microsoft-Windows-Kernel-Power", "id": 42}) is None)
A.lecteur_evenements = lambda: [{"source": "disk", "id": 7, "niveau": 2}, {"source": "Ntfs", "id": 55, "niveau": 2},
                                {"source": "Truc", "id": 1, "niveau": 2}]
v = A.controle_systeme()
verif("erreur disque : une seule alerte dite", v == ["dire"] and len(dits) == 1 and "disque" in dits[0][1], (v, dits))
horloge[0] += 1800
verif("même erreur 30 min après : rien", A.controle_systeme() == ["rien"] and len(dits) == 1, dits)
A.lecteur_evenements = lambda: [{"source": "Microsoft-Windows-Kernel-Power", "id": 41, "niveau": 1}]
v = A.controle_systeme()
verif("arrêt brutal : gardé sans bruit", v == ["noter"] and len(dits) == 1 and any("éteint brutalement" in t for _, t in notees), (v, notees))
A.lecteur_evenements = lambda: (_ for _ in ()).throw(RuntimeError("journal illisible"))
verif("journal en erreur : aucun plantage", A.controle_systeme() == [])
A.lecteur_evenements = lambda: None
verif("journal vide ou illisible : rien", A.controle_systeme() == [])
A.lecteur_evenements = None
try:                                           # le vrai journal de ce PC : lisible ou non, jamais d'exception ni de fenêtre
    lu = A._lire_journal()
    verif("vrai journal : liste ou None", lu is None or isinstance(lu, list), lu)
except Exception as e:
    verif("vrai journal : pas d'exception", False, e)

# ---------- mission ----------
raz()
horloge[0] = ts(12)
mission = {"etat": "pause", "objectif": "ranger les photos", "etapes": ["a", "b", "c"], "i": 1, "cree": horloge[0] - 300,
           "raison": "Jarvis a été redémarré pendant la mission."}
A.lecteur_mission = lambda: mission
verif("pause toute récente : la mission l'a dite", A.controle_mission() is None and not dits)
mission["cree"] = horloge[0] - 7200
v = A.controle_mission()
verif("mission en pause : alerte", v == "dire" and "ranger les photos" in dits[0][1] and "étape 2 sur 3" in dits[0][1]
      and "reprends la mission" in dits[0][1], (v, dits))
horloge[0] += 3600
verif("mission : jamais redite", A.controle_mission() == "rien" and len(dits) == 1)
mission["etat"] = "en cours"
verif("mission en cours : rien", A.controle_mission() is None)
A.lecteur_mission = lambda: None
verif("pas de mission : rien", A.controle_mission() is None)
A.lecteur_mission = lambda: (_ for _ in ()).throw(RuntimeError("x"))
verif("mission illisible : aucun plantage", A.controle_mission() is None)

# ---------- mise à jour ----------
raz()
horloge[0] = ts(10)
A.lecteur_maj = lambda: ("1.99", "Titre")
v = A.controle_maj()
verif("mise à jour : gardée sans être dite", v == "noter" and not dits and any("1.99" in t for _, t in notees), (v, notees))
verif("mise à jour : une seule fois", A.controle_maj() == "rien")
A.lecteur_maj = lambda: None
verif("pas de mise à jour : rien", A.controle_maj() is None)

# ---------- interrupteurs ----------
raz()
r = A.commande("désactive les alertes proactives")
verif("coupe tout", r and "coupe" in r and not A.actif(), r)
verif("coupé : rien n'est émis", A.emettre("systeme", "disque", "x", grave=True) == "rien" and not dits)
r = A.commande("active les alertes proactives")
verif("remet tout", r and "de nouveau actives" in r and A.actif(), r)
r = A.commande("désactive les alertes d'Internet")
verif("coupe Internet seulement", r and "Internet" in r and not A.actif("internet") and A.actif("systeme"), r)
etat_reseau[0] = False
A._internet.update({"echecs": 5, "depuis": ts(9), "dite": False, "dernier": horloge[0]})
verif("Internet coupé : pas d'alerte", A.emettre("internet", "panne", "x") == "rien")
r = A.commande("réactive les alertes d'Internet")
verif("remet Internet", r and A.actif("internet"), r)
r = A.commande("désactive les alertes de Windows")
verif("coupe Windows", r and not A.actif("systeme") and A.actif("mission"), r)
A.commande("active les alertes de Windows")
r = A.commande("quelles alertes sont actives ?")
verif("liste des alertes", r and "Internet" in r and "Windows" in r and "missions" in r and "jamais la nuit" in r, r)
A.commande("désactive les alertes proactives")
verif("liste : coupées", "coupées" in A.commande("quelles alertes sont actives ?"))
A.commande("active les alertes proactives")
verif("phrases étrangères laissées", all(A.commande(p) is None for p in ["quelle heure est-il", "ouvre mes notifications",
                                                                        "désactive le mode léger", "mets de la musique",
                                                                        "désactive les annonces"]))

# ---------- centre de notifications ----------
raz()
A.consigneur = None                            # le vrai centre, dans un dossier temporaire
A.diffuseur = None
verif("centre vide", "Aucune notification" in A.commande("mes notifications"))
N.consigner("a1", "Je n'arrive plus à joindre Internet depuis environ 7 minutes.")
N.consigner("a2", "Windows a signalé une erreur sur un disque.")
N.consigner("a3", "La version 1.99 de Jarvis est disponible.")
N.consigner("a3", "doublon ignoré")
verif("3 notifications non lues", N.non_lues() == 3, N.non_lues())
r = A.commande("lis mes notifications")
verif("lecture : les 3, la plus récente d'abord", r and r.startswith("3 notifications") and r.index("1.99") < r.index("disque") < r.index("Internet"), r)
verif("lues après lecture", N.non_lues() == 0, N.non_lues())
r = A.commande("est-ce que j'ai des notifications ?")
verif("plus rien de nouveau", r and "Aucune notification non lue" in r and "3 déjà lues" in r, r)
for i in range(5):
    N.consigner(f"b{i}", f"Notification numéro {i}.")
r = A.commande("quelles sont mes notifications")
verif("plus de 3 : les 3 plus récentes et le reste", r and "5 notifications" in r and "Il en reste 2" in r, r)
r = A.commande("marque mes notifications comme lues")
verif("tout marqué lu", r and "marqué comme lu" in r and N.non_lues() == 0, r)
r = A.commande("efface mes notifications")
verif("centre vidé", r and "vidé" in r and not N.historique(), r)
verif("enfant : rien", A.commande("lis mes notifications", enfant=True) is None)
verif("invité : rien", A.commande("lis mes notifications", invite=True) is None)
verif("enfant : l'interrupteur reste", A.commande("désactive les alertes proactives", enfant=True) is not None)
A.commande("active les alertes proactives")
verif("garder : consigne sans dire", A.garder("disque", "Petite info : ton disque est presque plein.") and any(
    "disque" in a["texte"] for a in N.historique()))

# ---------- un tour de surveillance complet ----------
raz()
A.diffuseur = lambda i, t: (dits.append((i, t)), True)[1]
A.consigneur = lambda i, t: (notees.append((i, t)), True)[1]
horloge[0] = ts(10)
etat_reseau[0] = True
A.lecteur_evenements = lambda: [{"source": "disk", "id": 7, "niveau": 2}]
A.lecteur_mission = lambda: None
A.lecteur_maj = lambda: None
for tour in range(0, 31):
    A.un_tour(tour)
verif("un_tour : l'erreur disque est dite une seule fois", sum("disque" in t for _, t in dits) == 1, dits)
A.regler(actif_=False)
dits.clear()
A._ecrire({"coupe": True})
A.un_tour(5)
verif("un_tour coupé : rien", not dits)
N._actif = lambda: False                      # enfant / invité / annonces coupées : aucune sonde
A._ecrire({})
A.un_tour(5)
verif("un_tour sans annonces : rien", not dits)

shutil.rmtree(dossier, ignore_errors=True)
print(f"{ok}/{ok + ko} OK")
sys.exit(1 if ko else 0)
