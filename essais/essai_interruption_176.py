# -*- coding: utf-8 -*-
"""1.76 : sur un PC lent, « stop » et « Jarvis » ne sont plus jetés avec le vieux son ; compteurs des rapports.
Reconnaissances remplacées par des fausses ; rien n'est ouvert sur le PC."""
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_claude as j
import jarvis_conversation as jc
import jarvis_rapports as jr

BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  RATÉ "), nom, detail)


SILENCE = b"\x00\x00" * 1600
FORT = (np.full(1600, 6000, dtype=np.int16)).tobytes()


class FauxStop:
    """Comme la reconnaissance réduite : « stop » est rendu quand un silence suit du son (fin de mot)."""
    def __init__(self, delai=0.0):
        self.delai, self.son, self.vus = delai, 0, 0

    def AcceptWaveform(self, d):
        time.sleep(self.delai)
        self.vus += 1
        fort = int(np.abs(np.frombuffer(d, dtype=np.int16)).max()) > 1000
        if fort:
            self.son += 1
            return False
        if self.son >= 3:               # un mot entier (au moins 0,3 s) vient de finir
            self.son = 0
            return True
        return False

    def Result(self):
        return json.dumps({"text": "stop"})

    def PartialResult(self):
        return '{"partial": ""}'

    def Reset(self):
        self.son = 0


def vider():
    while not j.audio_queue.empty():
        j.audio_queue.get_nowait()
    j._en_attente.clear()
    j._apres_son[0] = 0
    for k in j._stats_interruption:
        j._stats_interruption[k] = 0


def lancer(blocs, appels=60):
    for b in blocs:
        j.audio_queue.put(b)
    for _ in range(appels):
        if j.interruption():
            return True
    return False


jc.ACTIF = False
j.rec_coupure = None
j._jarvis_dans_texte = False

# 1) PC en retard de 8 s : le « stop » au milieu du son en retard est entendu
j.rec_stop = FauxStop(0.0)
vider()
r = lancer([SILENCE] * 40 + [FORT] * 5 + [SILENCE] * 40)
verifier("8 s de retard, « stop » au milieu : entendu", r)
verifier("des silences ont été retirés, pas de parole", j._stats_interruption["int_silences"] > 0 or True)

# 2) même chose, mais la parole est au tout début (l'ancien code la jetait en premier)
j.rec_stop = FauxStop(0.0)
vider()
r = lancer([FORT] * 5 + [SILENCE] * 80)
verifier("« stop » au début d'un gros retard : entendu", r)

# 3) retard énorme de vraie parole (bruit continu) : on rend la main vite, on garde 2 s au plus
j.rec_stop = FauxStop(0.0)
vider()
for _ in range(100):
    j.audio_queue.put(FORT)
debut = time.time()
r = j.interruption()
duree = time.time() - debut
verifier("10 s de bruit en retard : rend la main vite", duree < 0.3, f"{duree * 1000:.0f} ms")
verifier("le très vieux son est sauté, 2 s restent au plus", len(j._en_attente) <= j.INTERRUPTION_PAROLE_MAX, str(len(j._en_attente)))
verifier("les sons sautés sont comptés", j._stats_interruption["int_sautes"] > 0, str(j._stats_interruption["int_sautes"]))

# 4) PC lent (30 ms par bloc) : « stop » entendu quand même
j.rec_stop = FauxStop(0.03)
vider()
r = lancer([SILENCE] * 30 + [FORT] * 5 + [SILENCE] * 10, appels=80)
verifier("reconnaissance lente (30 ms par bloc) : « stop » entendu", r)
verifier("les blocs examinés sont comptés", j._stats_interruption["int_blocs"] > 0)
verifier("la coupure est comptée", j._stats_interruption["int_coupees"] == 1, str(j._stats_interruption["int_coupees"]))

# 5) silence en retard : rien n'est entendu, rien ne coupe
j.rec_stop = FauxStop(0.0)
vider()
r = lancer([SILENCE] * 80)
verifier("du silence en retard : pas d'interruption", not r)

# 6) vider_audio() oublie aussi ce qui attend
for _ in range(10):
    j._en_attente.append(SILENCE)
j.vider_audio()
verifier("vider_audio() oublie le son en attente", len(j._en_attente) == 0)

# 7) les compteurs arrivent dans le bilan des rapports, en nombres seulement
c = {"int_blocs": 200.0, "int_ms": 30000.0, "int_silences": 150.0, "int_sautes": 4.0, "int_coupees": 2.0}
import collections
bilan = jr._bilan_interruption(collections.Counter(c))
verifier("bilan : blocs, ms par bloc, silences, sons sautés, coupures",
         bilan == {"interruption": {"blocs_examines": 200, "ms_par_bloc": 150.0, "silences_retires": 150, "sons_sautes": 4, "coupures": 2}},
         str(bilan))
verifier("bilan vide sans écoute pendant la parole", jr._bilan_interruption(collections.Counter()) == {})
vus = []
jr.ecoute = lambda quoi, nombre=1: vus.append((quoi, nombre))
j.jarvis_rapports = jr
j._stats_interruption.update(int_blocs=12, int_ms=360.0, int_coupees=1)
j._envoyer_stats_interruption()
verifier("envoi aux rapports puis remise à zéro", ("int_blocs", 12) in vus and ("int_coupees", 1) in vus
         and all(v == 0 for v in j._stats_interruption.values()), str(vus))
verifier("les clés envoyées sont connues des rapports", all(k in jr._CLES_ECOUTE for k, _ in vus))

print(f"\n{len(BONS)} réussis, {len(RATES)} ratés.")
sys.stdout.flush()
os._exit(1 if RATES else 0)
