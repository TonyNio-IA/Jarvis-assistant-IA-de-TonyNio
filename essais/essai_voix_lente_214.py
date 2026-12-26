"""Essai 2.14 point 7.4 : voix en ligne trop lente ou muette -> la voix Windows prend le relais, sans attente sans fin
et sans réponse dite deux fois. Faux service de voix, faux haut-parleur, aucun son joué, aucun Internet (le bac à sable
interdit même la boucle asyncio : elle est remplacée par un faux asyncio qui note le délai demandé)."""
import os
import sys
import time
import types

ici = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(ici))
sys.path.insert(0, ici)
import bac_a_sable as b          # applique le bac à sable avant de charger Jarvis
import jarvis_voix as V

ok = []


def verifier(bon, texte):
    ok.append(bool(bon))
    print(("OK    " if bon else "ECHEC ") + texte)


dit_windows, jouees, delais = [], [], []
V.av, V.sd = object(), object()
V.mode_nuit = lambda: False
V.afficher = None
V.VOIX_EN_DIRECT = False
V.TAILLE_MORCEAU = 20
V.voix_windows = lambda t: dit_windows.append(t)
V._jouer_echantillons = lambda s, freq=None, interruption=None: (jouees.append(s), False)[1]
V._decoder = lambda f: "son"
TEXTE = "Première phrase assez longue. Deuxième phrase assez longue. Troisième phrase assez longue."
comportement = {"mode": "lent"}


def faux_run(coro):
    try:
        coro.close()
    except Exception:
        pass
    if comportement["mode"] == "lent":
        raise TimeoutError("trop lent")
    return None


V.asyncio = types.SimpleNamespace(run=faux_run, wait_for=lambda c, t: (delais.append(t), c)[1])

# 1. la fabrication du son est bornée par le délai
try:
    V._son_pour("bonjour")
    erreur = None
except TimeoutError as e:
    erreur = e
verifier(erreur is not None and delais == [V.DELAI_VOIX_S], f"fabrication du son bornée à {V.DELAI_VOIX_S} s")

# 2. phrase longue, service trop lent : voix Windows, une seule fois, aucun son en ligne
debut = time.time()
V.speak(TEXTE)
verifier(time.time() - debut < 4, "phrase longue, service trop lent : pas d'attente sans fin")
verifier(len(dit_windows) == 1 and "Première" in dit_windows[0], "la voix Windows dit la réponse (une seule fois)")
verifier(not jouees, "aucun son en ligne joué en plus (pas de réponse doublée)")

# 3. service normal : rien ne change
comportement["mode"] = "normal"
dit_windows.clear()
jouees.clear()
verifier(V._voix_en_ligne["bloquee"] > time.monotonic(), "après la panne : pause de la voix en ligne")
V._voix_en_ligne["bloquee"] = 0.0                    # la pause de 5 minutes est passée
V.speak(TEXTE)
verifier(not dit_windows and len(jouees) >= 2, f"service normal : {len(jouees)} morceaux joués en ligne, voix Windows non utilisée")

# 4. fabrication bloquée sans fin : l'attente du son est bornée aussi
V.DELAI_VOIX_S, V.MARGE_VOIX_S = 0.3, 0.2
V._son_pour = lambda *a, **k: time.sleep(20)
dit_windows.clear()
jouees.clear()
debut = time.time()
V.speak(TEXTE)
duree = time.time() - debut
verifier(duree < 4 and len(dit_windows) == 1, f"fabrication bloquée : voix Windows après {duree:.1f} s")

print(f"{sum(ok)} / {len(ok)} essais réussis.")
sys.stdout.flush()
sys.exit(0 if all(ok) else 1)
