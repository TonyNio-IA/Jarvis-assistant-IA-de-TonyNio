# -*- coding: utf-8 -*-
"""1.82 : à la mise à jour, ceux qui n'ont pas encore Gemini entendent la phrase de la 1.78 et le guide s'ouvre ;
ceux qui ont Gemini n'entendent rien de plus (la liste des nouveautés suffit). Jamais en mode enfant ni invité."""
import os, sys
sys.path.insert(0, r"C:\Jarvis")
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_maj as m, jarvis_guide_ia, jarvis_enfant, jarvis_extras, threading
ok = ko = 0
def verif(nom, cond):
    global ok, ko
    ok += bool(cond); ko += not cond
    print("OK " if cond else "NON", nom)

ouverts = []
class FauxTimer:
    def __init__(self, d, f): self.f = f
    def start(self): ouverts.append(self.f)
threading.Timer = FauxTimer
jarvis_enfant.actif = lambda: False
jarvis_extras.invite = lambda: False
PHRASE = m.PHRASES_DE_VERSION["1.78"]

for depuis in ("1.79", "1.80", "1.81", "1.76", "1.70"):
    m._gemini_connecte = lambda: False
    del ouverts[:]
    r = m.phrase_de_version(depuis, "1.82")
    verif(f"sans Gemini, {depuis} -> 1.82 : phrase Gemini", r == PHRASE)
    verif(f"sans Gemini, {depuis} -> 1.82 : le guide s'ouvre", ouverts == [jarvis_guide_ia.ouvrir])
    m._gemini_connecte = lambda: True
    del ouverts[:]
    r = m.phrase_de_version(depuis, "1.82")
    verif(f"avec Gemini, {depuis} -> 1.82 : rien de plus", r == "" and not ouverts)

m._gemini_connecte = lambda: False
del ouverts[:]
verif("déjà en 1.82 (pas de mise à jour) : rien", m.phrase_de_version("1.82", "1.82") == "" and not ouverts)
jarvis_enfant.actif = lambda: True
verif("mode enfant : rien", m.phrase_de_version("1.80", "1.82") == "" and not ouverts)
jarvis_enfant.actif = lambda: False
jarvis_extras.invite = lambda: True
verif("mode invité : rien", m.phrase_de_version("1.80", "1.82") == "" and not ouverts)
jarvis_extras.invite = lambda: False
# l'ancienne règle de la 1.78 reste intacte
del ouverts[:]
verif("1.77 -> 1.78 : phrase et guide comme avant", m.phrase_de_version("1.77", "1.78") == PHRASE and ouverts)
print(f"{ok} / {ok + ko} essais réussis.")
sys.exit(1 if ko else 0)
