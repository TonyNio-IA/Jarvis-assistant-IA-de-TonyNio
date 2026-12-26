# -*- coding: utf-8 -*-
"""1.74 - santé du PC : réponses sur des PC simulés (disque plein, mémoire saturée, vieux PC, portable...), au « tu »
et au « vous ». Rien n'est lu ni changé sur le vrai PC pendant les cas simulés."""
import os, re, sys, time
from types import SimpleNamespace as N
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_sante_pc as S
import jarvis_personnalite as P
ok = total = 0


def verifier(bon, quoi):
    global ok, total
    total += 1
    ok += bool(bon)
    print("OK " if bon else "NON", quoi)


GO = 1024 ** 3
PC = {}


def simuler(ram_total=16, ram_pct=40, disque_total=500, disque_libre=200, jours=1, demarrage=(), cpu=5, procs=None,
            materiel=None, disque="SSD", batterie=None):
    PC.update(locals())
    S.psutil.virtual_memory = lambda: N(total=ram_total * GO, percent=ram_pct, available=ram_total * GO * (100 - ram_pct) / 100)
    S.psutil.disk_usage = lambda p: N(total=disque_total * GO, free=disque_libre * GO)
    S.psutil.boot_time = lambda: time.time() - jours * 86400
    S.psutil.sensors_battery = lambda: batterie
    S._demarrage = lambda: list(demarrage)
    S.charge_processeur = lambda: cpu
    S.processus = lambda duree=0.5: (procs or {"Chrome": [3.0, 2 * GO], "Discord": [1.0, 0.5 * GO]},
                                     {"cpu": 2.0, "ram": 700 * 1024 ** 2, "claude_cpu": 0.0, "claude_ram": 250 * 1024 ** 2})
    S._materiel = lambda: materiel or {"processeur": "Ryzen 5 5600", "coeurs": 6, "fils_de_calcul": 12, "memoire_go": ram_total,
                                       "cartes_graphiques": [{"nom": "RX 580", "memoire_go": 8}], "disque_go": disque_total,
                                       "disque_libre_go": disque_libre, "windows": "Windows 11"}
    S._type_disque = lambda: disque


P.vouvoiement = lambda: False
# ---------- bilan ----------
simuler()
r = S.bilan()
verifier(r.startswith("Ton PC va bien.") and "Conseil" not in r and "Je n'ai rien changé" in r, "PC en forme -> " + r)
simuler(disque_total=237, disque_libre=13)
r = S.bilan()
verifier("coup de pouce" in r and "libère de la place sur le disque C" in r and "13 Go" in r, "disque presque plein (059b04) -> " + r)
simuler(ram_pct=92, procs={"Chrome": [5.0, 6 * GO], "Steam": [1.0, 1 * GO]})
r = S.bilan()
verifier("ferme les programmes" in r and "Chrome" in r, "mémoire saturée : nomme le plus gros -> " + r)
simuler(jours=12)
r = S.bilan()
verifier("redémarre le PC" in r and "12 jours" in r and "un point à surveiller" in r, "allumé depuis 12 jours -> " + r)
simuler(demarrage=[f"Prog{i}" for i in range(14)] + ["Jarvis", "SecurityHealth"])
r = S.bilan()
verifier("désactive des programmes au démarrage : il y en a 14" in r, "14 programmes au démarrage (Jarvis et sécurité non comptés)")
simuler(demarrage=["Jarvis", "Centre de contrôle Jarvis", "SecurityHealth"] + [f"P{i}" for i in range(9)])
verifier("démarrage" not in S.bilan(), "9 programmes + Jarvis + sécurité : pas de conseil (seuil 10)")
simuler(cpu=95, procs={"Chrome": [80.0, 2 * GO]})
r = S.bilan()
verifier("regarde Chrome" in r, "processeur à 95 % -> " + r)
simuler(disque_libre=5, ram_pct=95, jours=30, cpu=90, demarrage=[f"P{i}" for i in range(20)])
r = S.bilan()
verifier("besoin d'attention" in r and r.count(";") <= 2, "tout va mal : au plus deux conseils -> " + r)
simuler(batterie=N(percent=34.0, power_plugged=False))
verifier("Batterie à 34 %." in S.bilan(), "portable : batterie dite")
simuler(batterie=N(percent=80.0, power_plugged=True))
verifier("Batterie à 80 %, sur secteur." in S.bilan(), "portable branché")
simuler(jours=0.2)
verifier("allumé depuis" not in S.bilan(), "allumé depuis quelques heures : rien dit")
simuler(jours=1.5)
verifier("depuis 1 jour." in S.bilan(), "1 jour au singulier")

# ---------- gourmands ----------
simuler(procs={"Chrome": [12.0, 3 * GO], "Discord": [4.0, 1 * GO], "Steam": [0.5, 0.4 * GO], "Spotify": [0.1, 0.3 * GO]})
r = S.gourmands("tout")
verifier("Chrome (12 %)" in r and "Discord (4 %)" in r and "Steam" not in r.split("Mémoire")[0], "processeur : seulement ceux qui travaillent -> " + r)
verifier("Chrome (3 Go)" in r and "moi, Jarvis (700 Mo)" in r and "Moi, avec Claude" not in r, "mémoire : les 3 plus gros, et Jarvis")
r = S.gourmands("ram")
verifier("processeur" not in r and "Chrome (3 Go)" in r, "« mémoire » seulement -> " + r)
simuler(procs={"Chrome": [0.5, 1 * GO]}, cpu=3)
r = S.gourmands("cpu")
verifier("calme (3 %)" in r, "processeur calme -> " + r)

# ---------- Jarvis ----------
r = S.consommation_jarvis()
verifier("je prends 700 Mo" in r and "Claude" in r and "250 Mo" in r, "consommation de Jarvis -> " + r)

# ---------- accélérer, RAM ----------
simuler(ram_total=8, ram_pct=88, jours=5, demarrage=[f"P{i}" for i in range(9)], disque="HDD")
r = S.accelerer()
verifier("ferme ce que tu n'utilises pas" in r and "redémarre le PC" in r and "Je ne change rien sans toi" in r,
         "vieux PC lent : conseils mesurés -> " + r)
simuler(ram_total=8, ram_pct=88)
r = S.accelerer(ram_seulement=True)
verifier("il faut en ajouter : ton PC a 8 Go" in r, "RAM disponible sur un PC de 8 Go -> " + r)
simuler(ram_total=32, ram_pct=30, jours=1)
r = S.accelerer(ram_seulement=True)
verifier("il faut en ajouter" not in r, "32 Go : pas de conseil d'achat -> " + r)
simuler(ram_pct=30, jours=1, demarrage=["Jarvis"], disque="SSD")
r = S.accelerer()
verifier(r.startswith("Ton PC n'a rien de bloquant"), "rien à conseiller -> " + r)

# ---------- composant faible ----------
simuler(disque="HDD")
verifier("le disque" in S.composant_faible() and "SSD" in S.composant_faible(), "disque dur classique : c'est lui")
simuler(ram_total=4, materiel={"memoire_go": 4, "fils_de_calcul": 4, "cartes_graphiques": [{"nom": "Intel UHD", "memoire_go": 1}]})
r = S.composant_faible()
verifier("la mémoire : 4 Go" in r, "4 Go de mémoire passent avant le reste -> " + r[:90])
simuler()
r = S.composant_faible()
verifier("rien n'est vraiment faible" in r and "Ryzen 5 5600" in r, "bon PC (4cd8ad) -> " + r)
simuler(materiel={"processeur": "Intel N150", "coeurs": 4, "fils_de_calcul": 4, "memoire_go": 7.6,
                  "cartes_graphiques": [{"nom": "Intel(R) Graphics", "memoire_go": 2}]})
r = S.composant_faible()
verifier("la mémoire : 8 Go" in r, "petit portable (c5a6fb, 7,6 Go) -> " + r[:110])

# ---------- démarrage ----------
simuler(demarrage=["Discord", "Jarvis", "NetmarbleLauncher", "SecurityHealth", "Steam"])
r = S.demarrage()
verifier("5 programmes se lancent" in r and "enlève Discord du démarrage" in r, "liste -> " + r)
simuler(demarrage=["Jarvis", "SecurityHealth"])
r = S.demarrage()
verifier("Pour en retirer un" not in r, "seulement Jarvis et la sécurité : rien à proposer de retirer")
ouvert = []
S.os.startfile = lambda x: ouvert.append(x)
simuler(demarrage=["Discord", "NetmarbleLauncher"])
r = S.commande("annule le démarrage au démarrage du pc de netmarble")
verifier("« NetmarbleLauncher »" in r and ouvert == ["ms-settings:startupapps"], "Netmarble retrouvé, page de Windows ouverte -> " + r)
r = S.commande("enlève Discord du démarrage")
verifier("« Discord »" in r, "Discord -> " + r)
r = S.commande("désactive Photoshop au démarrage")
verifier("Je ne le vois pas" in r, "absent de la liste : dit honnêtement")

# ---------- mémoire libre ----------
simuler(ram_total=16, ram_pct=75)
verifier(S.commande("combien de mémoire libre") == "Mémoire vive : 4 Go libres sur 16 Go (75 % utilisés).", "mémoire libre")
verifier(S.commande("combien de souvenirs as-tu dans ta mémoire") is None, "la mémoire de Jarvis n'est pas la RAM")

# ---------- vouvoiement : plus aucune trace de « tu » ----------
P.vouvoiement = lambda: True
TU = re.compile(r"\b(?:tu|ton|ta|tes|toi|dis|redémarre|désactive|libère)\b|(?<!ne )\bferme\b")
textes = []
for reglage in (dict(disque_libre=5, ram_pct=95, jours=30, cpu=90, demarrage=[f"P{i}" for i in range(20)]),
                dict(ram_total=8, ram_pct=88, jours=5, demarrage=[f"P{i}" for i in range(9)], disque="HDD")):
    simuler(**reglage)
    textes += [S.bilan(), S.accelerer(), S.accelerer(True), S.gourmands("tout"), S.consommation_jarvis(), S.composant_faible(),
               S.configuration(), S.demarrage()]
textes.append(S.commande("enlève Discord du démarrage"))
restes = [m.group(0) + " : " + t[:60] for t in textes for m in [TU.search(t)] if m]
verifier(not restes, "vouvoiement : aucun « tu », « ton », « dis »… oublié" + (" -> " + " | ".join(restes[:3]) if restes else ""))
verifier("Votre PC" in textes[0] and "libérez de la place" in textes[0] and "fermez les programmes" in textes[0], "vouvoiement -> " + textes[0])
P.vouvoiement = lambda: False

# ---------- phrases qui ne sont pas pour ce module ----------
for phrase in ("parle plus vite", "réponds plus vite", "qui prend le bus demain", "qu'est-ce qui se passe demain",
               "combien de ram j'ai", "il reste combien de place sur le disque", "quel processeur j'ai",
               "combien de temps tu prends", "que dois-je changer dans ma recette", "ouvre le gestionnaire des tâches",
               "état du pc", "fais un diagnostic", "qui utilise mon ordinateur", "mets de la musique plus fluide"):
    verifier(S.commande(phrase) is None, f"« {phrase} » : pas pour la santé du PC")
print(f"\n{ok} / {total} essais réussis.")
sys.exit(0 if ok == total else 1)          # un échec doit se voir dans tout_verifier
