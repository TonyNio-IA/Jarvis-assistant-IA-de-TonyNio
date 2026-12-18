# -*- coding: utf-8 -*-
"""Essai de la regulation de charge de la suite (18/12/2026) : donnees fictives, aucune mesure reelle, aucun essai lance."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import regulation_charge as rc
_tmp = tempfile.TemporaryDirectory()      # dossier provisoire : l'essai tourne ailleurs que dans le dossier de Jarvis

echecs = 0
def verif(nom, ok):
    global echecs
    print("ok  " if ok else "ECHEC", nom)
    if not ok:
        echecs += 1

class Faux:
    """Horloge et mesure simulees : le temps n'avance que quand le regulateur dort."""
    def __init__(self, cpus, ram=8000):
        self.t = 0.0
        self.cpus = list(cpus)
        self.ram = ram
        self.dormi = 0.0
    def horloge(self):
        return self.t
    def dormir(self, s):
        self.t += s
        self.dormi += s
    def mesure(self):
        self.t += 0.0
        c = self.cpus.pop(0) if len(self.cpus) > 1 else self.cpus[0]
        return c, self.ram

def regul(cpus, ram=8000):
    f = Faux(cpus, ram)
    return f, rc.Regulateur(mesure=f.mesure, horloge=f.horloge, dormir=f.dormir)

# 1. charge basse : aucun temps d'attente
f, r = regul([20])
verif("charge basse : lance tout de suite", r.feu_vert() == 0 and f.dormi == 0 and r.pauses == 0)
verif("charge basse : second lancement aussi", r.feu_vert() == 0 and r.lancements == 2)

# 2. 95 % : pause, puis reprise quand la moyenne repasse sous 90 (essais en cours non touches : seule l'attente change)
f, r = regul([95, 95, 95, 40, 40, 40, 40])
att = r.feu_vert()
verif("95 % : on attend avant de lancer", att > 0 and r.pauses == 1)
verif("95 % : on reprend quand la charge baisse", r.lancements == 1 and r.forces == 0)

# 3. charge toujours a 99 % : jamais d'attente infinie
f, r = regul([99])
att = r.feu_vert()
verif("99 % en continu : lance quand meme au bout de l'attente maximale", rc.ATTENTE_MAX_S <= att <= rc.ATTENTE_MAX_S + rc.PAUSE_S + 0.1 and r.forces == 1)
verif("99 % en continu : la pause est comptee", r.pauses == 1)

# 4. entre 70 et 90 % : lancements espaces d'au moins ESPACE_S
f, r = regul([85])
r.feu_vert()
t1 = f.t
r.feu_vert()
verif("85 % : deux lancements espaces", f.t - t1 >= rc.ESPACE_S - 0.01)

# 5. memoire presque pleine : meme regle que pour le processeur
f, r = regul([10], ram=500)
att = r.feu_vert()
verif("memoire libre trop basse : attente (bornee)", att >= rc.ATTENTE_MAX_S and r.forces == 1)

# 6. mesure impossible : comportement d'avant, aucune attente, aucune erreur
def casse():
    raise RuntimeError("psutil absent")
f = Faux([0])
r = rc.Regulateur(mesure=casse, horloge=f.horloge, dormir=f.dormir)
verif("mesure impossible : aucune attente", r.feu_vert() == 0 and f.dormi == 0)

# 7. bilan pour le rapport
f, r = regul([95, 95, 95, 40, 40, 40, 40])
r.feu_vert()
b = r.bilan()
verif("bilan : pauses, attente, pic", b["pauses"] == 1 and b["attente_s"] >= 2 and b["pic_cpu"] >= 95 and b["lancements"] == 1)

# 8. reglages : les seuils demandes ne sont ni baisses ni supprimes
verif("seuils : pause a 90 %, cible 80 %", rc.SEUIL_PAUSE == 90.0 and rc.CIBLE_HAUTE == 80.0)

# 9. (18/12 soir) mesure centralisee : un seul echantillonneur, feu_vert ne mesure plus lui-meme (aucun blocage)
class Source:
    def __init__(self, cpus, ram=8000, disques=None):
        self.cpus, self.ram, self.disques, self.appels = list(cpus), ram, list(disques or []), 0
    def __call__(self):
        self.appels += 1
        c = self.cpus.pop(0) if len(self.cpus) > 1 else self.cpus[0]
        d = self.disques.pop(0) if self.disques else None
        return c, self.ram, d
f = Faux([0])
src = Source([20, 40, 60])
e = rc.Echantillonneur(source=src, horloge=f.horloge)
for _ in range(3):
    e.prelever()
    f.t += 1
verif("echantillonneur : moyenne lissee des 3 dernieres mesures", e.valeur() == (40.0, 8000.0))
r = rc.Regulateur(horloge=f.horloge, dormir=f.dormir, echantillonneur=e)
appels = src.appels
verif("charge basse : feu vert sans mesurer ni attendre", r.feu_vert() == 0 and f.dormi == 0 and src.appels == appels)

# 10. charge haute dans l'echantillonneur : pause, puis reprise quand il voit la baisse
f = Faux([0])
src = Source([95, 95, 95, 40, 40, 40, 40])
e = rc.Echantillonneur(source=src, horloge=f.horloge)
for _ in range(3):
    e.prelever()
def dormir_et_mesurer(s):
    f.dormir(s)
    e.prelever()
r = rc.Regulateur(horloge=f.horloge, dormir=dormir_et_mesurer, echantillonneur=e)
att = r.feu_vert()
verif("echantillonneur a 95 % : attente puis reprise sous 90 %", att > 0 and r.pauses == 1 and r.forces == 0 and r.lancements == 1)

# 11. echantillonneur a 99 % en continu : jamais d'attente infinie
f = Faux([0])
e = rc.Echantillonneur(source=Source([99]), horloge=f.horloge)
e.prelever()
r = rc.Regulateur(horloge=f.horloge, dormir=f.dormir, echantillonneur=e)
att = r.feu_vert()
verif("echantillonneur a 99 % : lance au bout de l'attente maximale", rc.ATTENTE_MAX_S <= att <= rc.ATTENTE_MAX_S + rc.PAUSE_S + 0.1 and r.forces == 1)

# 12. memoire presque pleine vue par l'echantillonneur : meme regle
f = Faux([0])
e = rc.Echantillonneur(source=Source([10], ram=500), horloge=f.horloge)
e.prelever()
r = rc.Regulateur(horloge=f.horloge, dormir=f.dormir, echantillonneur=e)
verif("echantillonneur : memoire trop basse -> attente bornee", r.feu_vert() >= rc.ATTENTE_MAX_S and r.forces == 1)

# 13. source en panne : comportement d'avant, aucune attente
def panne():
    raise RuntimeError("psutil absent")
f = Faux([0])
e = rc.Echantillonneur(source=panne, horloge=f.horloge)
e.prelever()
r = rc.Regulateur(horloge=f.horloge, dormir=f.dormir, echantillonneur=e)
verif("echantillonneur en panne : aucune attente", r.feu_vert() == 0 and f.dormi == 0)

# 14. statistiques pour le rapport : temps au-dessus de 90 / 98 %, zone 70-90, moyenne, memoire min, disque
f = Faux([0])
e = rc.Echantillonneur(source=Source([50, 75, 85, 92, 99, 100], ram=6000, disques=[0, 500, 1500, 1500, 1500, 1500]), horloge=f.horloge)
for _ in range(6):
    e.prelever()
    f.t += 1
b = e.bilan()
verif("bilan de mesure : 3 s >= 90 %, 2 s >= 98 %, 2 s entre 70 et 90 %",
      b["s_au_dessus_90"] == 3 and b["s_au_dessus_98"] == 2 and b["s_entre_70_et_90"] == 2 and b["echantillons"] == 6)
verif("bilan de mesure : moyenne, pic, memoire minimale", b["charge_moyenne"] == 83.5 and b["pic_cpu"] == 100 and b["ram_libre_min_mo"] == 6000)
verif("bilan de mesure : activite disque (1000 ms en 1 s = 100 %)", b["disque_occupation_pic_pct"] == 100)
r = rc.Regulateur(horloge=f.horloge, dormir=f.dormir, echantillonneur=e)
r.feu_vert()
verif("bilan du regulateur : contient la mesure centralisee", "mesure" in r.bilan() and r.bilan()["mesure"]["echantillons"] == 6)
verif("seuils inchanges avec l'echantillonneur (90 / 80 / 30 s / 1500 Mo)",
      rc.SEUIL_PAUSE == 90.0 and rc.CIBLE_HAUTE == 80.0 and rc.ATTENTE_MAX_S == 30.0 and rc.RAM_LIBRE_MIN_MO == 1500)

_tmp.cleanup()
print("ECHECS :", echecs)
sys.exit(1 if echecs else 0)
