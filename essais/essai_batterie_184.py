# -*- coding: utf-8 -*-
"""Essai 1.84 : santé de la batterie (« bilan de ma batterie ») et « Jarvis, Jarvis. » seul.
Rien n'est lancé pour de vrai sauf une lecture : powercfg est remplacé par de faux rapports, sauf un dernier appel réel (lecture seule)."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import os, sys, subprocess
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, _RACINE)
import jarvis_sante_pc as sp
import jarvis_comprendre as jc

ok = ko = 0


def verif(nom, cond, detail=""):
    global ok, ko
    ok += bool(cond); ko += not cond
    if not cond:
        print("NON", nom, detail)


OUI = [
    "bilan de ma batterie", "fais un bilan de ma batterie", "fais-moi un bilan de la batterie", "santé de la batterie",
    "l'état de santé de la batterie", "quelle est la santé de ma batterie", "l'usure de ma batterie", "ma batterie est-elle usée",
    "ma batterie est usée", "ma batterie est fatiguée", "ma batterie est fatiguée ?", "est-ce que ma batterie est morte",
    "est-ce que ma batterie est foutue", "capacité de la batterie", "quelle est la capacité de ma batterie",
    "combien de cycles a ma batterie", "le nombre de cycles de la batterie", "diagnostic de la batterie",
    "fais un diagnostic de ma batterie", "rapport de batterie", "le rapport de la batterie", "ma batterie est encore bonne",
    "ma batterie est-elle encore bonne", "ma batterie est en bon état", "ma batterie est-elle en bon état",
    "dois-je remplacer ma batterie", "faut-il remplacer la batterie du PC", "est-ce qu'il faut remplacer la batterie",
    "ma batterie vieillit", "la batterie du PC est-elle en bonne santé", "longévité de la batterie",
    "ma batterie est dégradée", "la batterie est abîmée", "ma batterie tient encore", "ma batterie tient toujours",
    "vérifie l'usure de la batterie", "vérifie la santé de ma batterie", "analyse ma batterie : bilan",
    "j'ai envie de faire un bilan de ma batterie", "la batterie de mon ordinateur est-elle usée",
    "la batterie de mon PC portable est usée ?", "bilan batterie", "usure batterie", "santé batterie",
]
NON = [
    "quel est le niveau de la batterie", "combien me reste-t-il de batterie", "la batterie est à combien", "autonomie de ma batterie",
    "ma batterie tient combien de temps", "ma batterie est-elle pleine", "la batterie est faible", "état de la batterie",
    "est-ce que le PC est branché", "mode économie de batterie", "active l'économiseur de batterie",
    "la batterie de mon téléphone est usée", "la batterie de la manette est morte", "la batterie de ma voiture est à plat",
    "remplacer la batterie de ma voiture", "comment changer la batterie du portable", "solo de batterie", "mets une chanson avec de la batterie",
    "batterie de cuisine", "la batterie de la tablette est faible", "la batterie de mon casque est usée",
    "bilan de santé de mon PC", "santé du PC", "j'ai un virus", "ouvre les réglages", "bilan de ma journée", "diagnostic du micro",
    "rapport du jour", "quelle est la capacité du disque", "combien de cycles dure le lave-linge",
]
for p in OUI:
    verif("OUI : " + p, sp.est_batterie_sante(sp._simple(p)), p)
for p in NON:
    verif("NON : " + p, not sp.est_batterie_sante(sp._simple(p)), p)
# la commande complète doit aussi attraper les phrases (sans appeler Windows)
vrai_run = subprocess.run


def faux_run(xml):
    def _f(cmd, **kw):
        sortie = cmd[cmd.index("/output") + 1]
        if xml is not None:
            open(sortie, "w", encoding="utf-8").write(xml)
        return subprocess.CompletedProcess(cmd, 0, b"", b"")
    return _f


def rapport(origine, pleine, cycles):
    return ('<?xml version="1.0" encoding="utf-8"?><BatteryReport xmlns="http://schemas.microsoft.com/battery/2012"><Batteries><Battery>'
            f'<Id>X</Id><DesignCapacity>{origine}</DesignCapacity><FullChargeCapacity>{pleine}</FullChargeCapacity>'
            f'<CycleCount>{cycles}</CycleCount></Battery></Batteries></BatteryReport>')


class _Batt:  # une batterie présente
    percent = 80


vraie_batt = sp.psutil.sensors_battery
sp.psutil.sensors_battery = lambda: _Batt()
try:
    sp.subprocess.run = faux_run(rapport(50000, 47500, 120))
    r = sp.batterie_sante()
    verif("95 % : très bonne santé", "95 %" in r and "très bonne santé" in r and "120 cycles" in r and "47 sur 50" in r, r)
    sp.subprocess.run = faux_run(rapport(50000, 31000, 0))
    r = sp.batterie_sante()
    verif("62 % : assez usée, pas de cycles dits", "62 %" in r and "assez usée" in r and "cycles" not in r, r)
    sp.subprocess.run = faux_run(rapport(50000, 20000, 900))
    r = sp.batterie_sante()
    verif("40 % : très usée, à remplacer", "40 %" in r and "très usée" in r and "900 cycles" in r, r)
    sp.subprocess.run = faux_run(rapport(50000, 38000, 10))
    r = sp.batterie_sante()
    verif("76 % : un peu usée, normal", "76 %" in r and "un peu usée" in r, r)
    sp.subprocess.run = faux_run(rapport(40000, 41000, 3))
    r = sp.batterie_sante()
    verif("capacité > origine : plafonné à 100 %", "100 %" in r, r)
    sp.subprocess.run = faux_run(None)
    r = sp.batterie_sante()
    verif("pas de rapport : phrase honnête, pas de chiffre inventé", "ne me donne pas le rapport" in r and "%" not in r, r)
    sp.subprocess.run = faux_run('<BatteryReport><Batteries><Battery><DesignCapacity>0</DesignCapacity></Battery></Batteries></BatteryReport>')
    r = sp.batterie_sante()
    verif("rapport sans capacité : phrase honnête", "ne me donne pas le rapport" in r, r)
    sp.subprocess.run = faux_run("pas du xml")
    r = sp.batterie_sante()
    verif("rapport illisible : pas de plantage", "ne me donne pas le rapport" in r, r)
    sp.subprocess.run = vrai_run
    sp.psutil.sensors_battery = lambda: None
    r = sp.batterie_sante()
    verif("PC fixe : « pas de batterie »", "n'a pas de batterie" in r, r)
    # commande() complète, avec un faux rapport
    sp.psutil.sensors_battery = lambda: _Batt()
    sp.subprocess.run = faux_run(rapport(50000, 47500, 5))
    r = sp.commande("Jarvis, fais un bilan de ma batterie")
    verif("commande() : bilan de ma batterie", r and "95 %" in r, r)
    r = sp.commande("quel est le niveau de la batterie")
    verif("commande() : le niveau n'est PAS pris pour la santé", r is None, r)
finally:
    sp.subprocess.run = vrai_run
    sp.psutil.sensors_battery = vraie_batt

# « Jarvis » seul
for p in ["jarvis", "Jarvis.", "jarvis, jarvis", "jarvis jarvis jarvis", "Jarvis, Jarvis."]:
    verif("appel seul : " + p, jc._REVEIL.match(jc.propre(p) if hasattr(jc, "propre") else p.lower()), p)
for p in ["jarvis ouvre chrome", "jarvis quelle heure est-il", "jarvis jarvis ouvre chrome", "ouvre jarvis", "jarvis jarvis jarvis jarvis"]:
    verif("pas un appel seul : " + p, not jc._REVEIL.match(p.lower()), p)
for p in ["tu m'entends", "jarvis tu m'entends", "réveille-toi", "tu es là ?"]:
    verif("ancien réveil toujours bon : " + p, jc._REVEIL.match(p.lower()), p)

# lecture réelle, en lecture seule, sur ce PC
print("--- lecture réelle sur ce PC :")
print(sp.batterie_sante())
print(f"{ok} / {ok + ko} essais réussis.")
sys.exit(1 if ko else 0)
