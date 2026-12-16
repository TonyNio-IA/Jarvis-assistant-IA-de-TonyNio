# -*- coding: utf-8 -*-
"""16/12/2026 (audit 2.13, point 7) - la file du son du micro a une limite.
Si personne ne lit le micro pendant longtemps (Jarvis bloqué sur une longue tâche), le son s'accumulait sans fin
(environ 115 Mo par heure). Maintenant la file garde au plus FILE_MICRO_MAX blocs : le plus ancien saute, le plus
récent est toujours gardé, et le rappel du micro reste instantané. Faux blocs de son ; aucun micro ouvert."""
import os, sys, time
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_claude as j

ok = total = 0


def verifier(cond, texte):
    global ok, total
    total += 1
    ok += bool(cond)
    print(("OK  " if cond else "RATÉ ") + texte)


limite = getattr(j, "FILE_MICRO_MAX", None)
verifier(isinstance(limite, int) and 100 <= limite <= 3000, f"limite de la file définie (FILE_MICRO_MAX = {limite})")
j.vider_audio()
jetes_avant = getattr(j, "sons_jetes", 0)
N = 6000                                   # 10 minutes de son jamais lues
debut = time.perf_counter()
for i in range(N):
    j.audio_callback(i.to_bytes(4, "little") + b"\x00" * 3196, j.BLOC_AUDIO, None, None)
duree = time.perf_counter() - debut
taille = j.audio_queue.qsize()
verifier(taille <= (limite or 3000), f"file bornée ({taille} blocs gardés pour {N} reçus)")
dernier = None
while not j.audio_queue.empty():
    dernier = j.audio_queue.get_nowait()
verifier(dernier is not None and int.from_bytes(dernier[:4], "little") == N - 1, "le bloc le plus récent est gardé")
verifier(getattr(j, "sons_jetes", 0) - jetes_avant == N - taille, f"blocs sautés comptés ({getattr(j, 'sons_jetes', 0) - jetes_avant})")
verifier(duree / N < 0.0005, f"rappel du micro instantané ({duree / N * 1e6:.0f} µs par bloc)")
print(f"{ok} / {total} essais réussis.")
sys.stdout.flush()
os._exit(0 if ok == total else 1)
