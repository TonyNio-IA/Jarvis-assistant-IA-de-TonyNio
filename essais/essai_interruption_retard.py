# -*- coding: utf-8 -*-
"""Le micro en retard (PC occupé) ne bloque plus la voix de Jarvis : interruption() rend la main vite.
Reconnaissances remplacées par des fausses (lentes exprès) ; rien n'est ouvert sur le PC."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_claude as j
import jarvis_conversation as jc

BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  RATÉ "), nom, detail)


class Lent:
    def __init__(self, texte=""):
        self.texte, self.vus = texte, 0

    def AcceptWaveform(self, d):
        time.sleep(0.03)            # PC très occupé : 30 ms par bloc
        self.vus += 1
        return False

    def PartialResult(self):
        return '{"partial": "%s"}' % self.texte

    def Reset(self):
        pass


jc.ACTIF = False
j.rec_stop, j.rec_coupure = Lent(), Lent()
bloc = b"\x00\x00" * 1600
while not j.audio_queue.empty():
    j.audio_queue.get_nowait()
for _ in range(80):                 # 8 s de son en retard
    j.audio_queue.put(bloc)
debut = time.time()
r = j.interruption()
duree = time.time() - debut
verifier("8 s de retard : rend la main vite", duree < 0.3, f"{duree * 1000:.0f} ms")
verifier("pas d'interruption sur du silence", not r)
verifier("le vieux son est sauté, il ne reste presque rien", j.audio_queue.qsize() <= j.INTERRUPTION_RETARD_MAX, str(j.audio_queue.qsize()))
# « Jarvis » dit en dernier est toujours entendu
while not j.audio_queue.empty():
    j.audio_queue.get_nowait()
j.rec_coupure = Lent("jarvis")
j._jarvis_dans_texte = False
for _ in range(30):
    j.audio_queue.put(bloc)
r = False
for _ in range(5):
    r = r or j.interruption()
verifier("« Jarvis » dit pendant que le PC est occupé : toujours entendu", bool(r))
print(f"\n{len(BONS)} réussis, {len(RATES)} ratés.")
sys.stdout.flush()
os._exit(1 if RATES else 0)
