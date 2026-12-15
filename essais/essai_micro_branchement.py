# -*- coding: utf-8 -*-
"""Branchement / débranchement d'un micro ou d'un casque : vu en une seconde, micro rouvert aussitôt.
Simulé : la liste des appareils et le micro sont remplacés par des faux ; rien n'est ouvert sur le PC."""
import os, sys, time, queue
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_claude as j

BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  RATÉ "), nom, detail)


vrai = j._peripheriques_audio()
verifier("Windows donne la liste des appareils", isinstance(vrai, tuple) and len(vrai) >= 2, str(vrai))

liste = [(("Micro intégré",), ("Haut-parleurs",))]
j._peripheriques_audio = lambda: liste[0]
j._audio_vu.update(liste=None, quand=0.0, revoir=0.0)
verifier("premier regard : pas de changement", not j._peripheriques_changes())
j._audio_vu["quand"] = 0.0
verifier("rien ne change : pas de changement", not j._peripheriques_changes())
liste[0] = (("Micro intégré", "Microphone (KLIM Voice)"), ("Haut-parleurs", "KLIM Voice"))
verifier("au plus un regard par seconde", not j._peripheriques_changes())
j._audio_vu["quand"] = 0.0
verifier("casque branché : vu", j._peripheriques_changes())
j._audio_vu["quand"] = 0.0
verifier("vu une seule fois", not j._peripheriques_changes())
j._audio_vu["quand"] = 0.0
j._audio_vu["revoir"] = time.time() - 0.1
verifier("deuxième essai 3 s après (Windows a choisi le nouvel appareil)", j._peripheriques_changes())


class FauxMicro:
    def __init__(self):
        self.rouvert = 0

    def rouvrir(self, reinit, attente):
        self.rouvert += 1
        return b"\x00\x00" * 1600


micro = FauxMicro()
j._micro_actif = micro
file = queue.Queue()
for _ in range(3):
    file.put(b"\x01\x00" * 1600)
liste[0] = (("Microphone (KLIM Voice)",), ("KLIM Voice",))        # micro intégré débranché
j._audio_vu["quand"] = 0.0
debut = time.time()
bloc, recu = j._prochain_bloc(file, debut, True)
verifier("changement vu pendant que le son arrive : micro rouvert", micro.rouvert == 1 and bloc == b"\x00\x00" * 1600)
vide = queue.Queue()
liste[0] = (("Micro intégré",), ("Haut-parleurs",))
j._audio_vu["quand"] = 0.0
debut = time.time()
bloc, recu = j._prochain_bloc(vide, debut, True)
verifier("micro muet puis changement : rouvert en 1 s environ", micro.rouvert == 2 and time.time() - debut < 2.5,
         f"{time.time() - debut:.1f} s")
j._micro_actif = None
print(f"\n{len(BONS)} réussis, {len(RATES)} ratés.")
sys.stdout.flush()
os._exit(1 if RATES else 0)
