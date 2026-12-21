# -*- coding: utf-8 -*-
"""16/12/2026 (audit 2.13, point 6) - la voix jouée pendant qu'elle arrive (jarvis_voix_flux).
  1. interrompue (« stop »), elle arrête AUSSI de recevoir et de décoder : avant, le téléchargement et le décodage
     continuaient en fond après l'interruption ;
  2. une phrase coupée par le réseau après le début du son est repérée (jarvis_voix_flux.derniere["incomplete"]) ;
  3. une phrase complète est jouée en entier et n'est pas marquée incomplète ;
  4. le son en attente a une limite (MAX_SON_S) : un service qui n'en finit pas ne remplit pas la mémoire.
Faux service de voix, faux décodeur et faux haut-parleur : aucun accès Internet, aucun son joué."""
import os, sys, threading, time, types
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
os.chdir(RACINE)
import numpy as np

ok = total = 0


def verifier(cond, texte):
    global ok, total
    total += 1
    ok += bool(cond)
    print(("OK  " if cond else "RATÉ ") + texte)


FREQ = 24000
MORCEAU = 2400                           # chaque « morceau MP3 » du faux service = 0,1 s de son
SCENARIO = {"morceaux": 10, "panne_apres": None, "pause": 0.005}
COMPTE = {"envoyes": 0}

# --- faux edge_tts : envoie SCENARIO["morceaux"] morceaux (None = sans fin), ou tombe en panne après N
edge = types.ModuleType("edge_tts")


class Communicate:
    def __init__(self, *a, **k):
        pass

    async def stream(self):
        import asyncio
        i = 0
        while SCENARIO["morceaux"] is None or i < SCENARIO["morceaux"]:
            if SCENARIO["panne_apres"] is not None and i >= SCENARIO["panne_apres"]:
                raise ConnectionError("réseau coupé (simulé)")
            await asyncio.sleep(SCENARIO["pause"])
            COMPTE["envoyes"] += 1
            i += 1
            yield {"type": "audio", "data": bytes(MORCEAU)}


edge.Communicate = Communicate

# --- faux av : chaque bloc lu dans le flux devient une trame de MORCEAU échantillons
av = types.ModuleType("av")


class _Trame:
    def __init__(self, n):
        self.n = n

    def to_ndarray(self):
        return np.full((1, self.n), 1000, np.int16)


class AudioResampler:
    def __init__(self, **k):
        pass

    def resample(self, trame):
        return [trame]


class _Conteneur:
    def __init__(self, flux):
        self.flux = flux

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def decode(self, audio=0):
        while True:
            b = bytearray(MORCEAU)
            n = self.flux.readinto(b)
            if not n:
                return
            yield _Trame(n)


av.AudioResampler = AudioResampler
av.open = lambda flux, **k: _Conteneur(flux)

# --- faux sounddevice : appelle le rappel toutes les 10 ms
sd = types.ModuleType("sounddevice")
JOUES = {"n": 0}


class CallbackStop(Exception):
    pass


class OutputStream:
    def __init__(self, samplerate, channels, dtype, callback, finished_callback, device=None):
        self.cb, self.fin, self.stop = callback, finished_callback, threading.Event()

    def _boucle(self):
        while not self.stop.is_set():
            sortie = np.zeros((240, 1), np.int16)
            try:
                self.cb(sortie, 240, None, None)
                JOUES["n"] += int((sortie[:, 0] != 0).sum())
            except CallbackStop:
                JOUES["n"] += int((sortie[:, 0] != 0).sum())
                break
            time.sleep(0.002)
        self.fin()

    def __enter__(self):
        threading.Thread(target=self._boucle, daemon=True).start()
        return self

    def __exit__(self, *a):
        self.stop.set()
        return False

    def abort(self):
        self.stop.set()


sd.OutputStream, sd.CallbackStop = OutputStream, CallbackStop
sys.modules.update({"edge_tts": edge, "av": av, "sounddevice": sd})
import jarvis_voix_flux as F


def jouer(interruption=None):
    JOUES["n"] = 0
    COMPTE["envoyes"] = 0
    return F.jouer("bonjour", "voix", "+0%", FREQ, lambda: None, lambda niv, bloc: None, interruption)


def fils_voix():
    return [t.name for t in threading.enumerate() if t.name in ("voix-recevoir", "voix-decoder")]


# 1. phrase complète
SCENARIO.update(morceaux=10, panne_apres=None, pause=0.005)
r = jouer()
verifier(r is False, "phrase complète : pas marquée « coupée »")
verifier(JOUES["n"] == 10 * MORCEAU, f"phrase complète : tout le son joué ({JOUES['n']} / {10 * MORCEAU})")
verifier(not getattr(F, "derniere", {}).get("incomplete", True), "phrase complète : pas marquée incomplète")

# 2. réseau coupé après le début du son
SCENARIO.update(morceaux=30, panne_apres=6, pause=0.005)
r = jouer()
verifier(r is False, "réseau coupé : la phrase se termine sans plantage")
verifier(getattr(F, "derniere", {}).get("incomplete") is True, "réseau coupé : phrase repérée comme incomplète")

# 3. interruption : réception et décodage arrêtés aussi
SCENARIO.update(morceaux=None, panne_apres=None, pause=0.01)
debut = time.time()
r = jouer(lambda: time.time() - debut > 0.6)
verifier(r is True, "interruption : renvoie « coupée »")
time.sleep(1.0)
apres1 = COMPTE["envoyes"]
time.sleep(0.5)
verifier(COMPTE["envoyes"] == apres1, f"interruption : la réception s'est arrêtée ({apres1} -> {COMPTE['envoyes']})")
verifier(not fils_voix(), f"interruption : plus aucun fil de la voix ({fils_voix()})")

# 4. service sans fin, jamais interrompu : limite de son en attente
verifier(hasattr(F, "MAX_SON_S") and 0 < F.MAX_SON_S <= 600, "limite de son en attente définie (MAX_SON_S)")
if hasattr(F, "MAX_SON_S"):
    ancien = F.MAX_SON_S
    F.MAX_SON_S = 1.0
    SCENARIO.update(morceaux=None, panne_apres=None, pause=0.0)
    t0 = time.time()
    r = jouer()
    F.MAX_SON_S = ancien
    verifier(time.time() - t0 < 10 and JOUES["n"] <= 1.2 * FREQ,
             f"service sans fin : arrêté à la limite ({JOUES['n'] / FREQ:.1f} s joués, {time.time() - t0:.1f} s)")
    time.sleep(0.5)
    verifier(not fils_voix(), f"service sans fin : plus aucun fil de la voix ({fils_voix()})")

# 5. Sortie débranchée : plus de callback ni de signal de fin du pilote.
class SortieFigee:
    def __init__(self, **kwargs):
        self.arretee = False
    def __enter__(self):
        return self
    def __exit__(self, *args):
        verifier(self.arretee, "sortie figée : arrêt explicite")
    def abort(self):
        self.arretee = True

sd.OutputStream = SortieFigee
F.DELAI_SORTIE_FIGEE = 0.15
SCENARIO.update(morceaux=10, panne_apres=None, pause=0.005)
debut = time.monotonic()
jouer(lambda: time.monotonic() - debut > 3)
verifier(F.derniere["incomplete"] and "sortie audio" in F.derniere["cause"], "sortie figée : cause repérée")

print(f"{ok} / {total} essais réussis.")
sys.stdout.flush()
os._exit(0 if ok == total else 1)
