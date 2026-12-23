# -*- coding: utf-8 -*-
"""Essai (05/12/2026) : la fin de la phrase est repérée à la voix, et non plus au texte provisoire de Vosk.
Mesuré sur 517 vraies demandes : Jarvis attendait 2,3 s de silence après le dernier mot au lieu de 1 s.
La vraie fonction ecouter_demande est extraite de jarvis_claude.py et rejouée avec une horloge, un micro, une
première écoute et une détection de voix simulés : rien n'est lancé, aucun son, aucune fenêtre."""
import ast
import json
import os
import queue
import re
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("JARVIS_DONNEES_ESSAI", tempfile.mkdtemp(prefix="jarvis_fin_parole_0512_"))
os.environ["JARVIS_SANS_VOIX"] = "1"
sys.path.insert(0, RACINE)
os.chdir(RACINE)
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
import numpy as np
import jarvis_conversation as C

rates = []


def verifie(nom, condition, detail=""):
    print(("OK   " if condition else "NON  ") + nom + (f"  [{detail}]" if detail and not condition else ""))
    if not condition:
        rates.append(nom)


source = open(os.path.join(RACINE, "jarvis_claude.py"), encoding="utf-8").read()
VOULUS = {"SILENCE_FIN", "SILENCE_FIN_LIAISON", "DUREE_MAX_DEMANDE", "_MOT_DE_LIAISON"}
code = []
for n in ast.parse(source).body:
    if isinstance(n, ast.Assign) and any(isinstance(c, ast.Name) and c.id in VOULUS for c in n.targets):
        code.append(ast.get_source_segment(source, n))
    if isinstance(n, ast.FunctionDef) and n.name in ("ecouter_demande", "_nom_seul"):
        code.append(ast.get_source_segment(source, n))
code.insert(0, "def _extrait_explicite(oui):\n    pass\ndef _extrait_simple(octets, texte):\n    pass\ndef _extrait_suite():\n    pass")      # 2.20 : accroche de l'audio des demandes ratées, sans effet ici

VOIX = np.full(1600, 3000, dtype=np.int16).tobytes()       # 0,1 s « avec voix »
SILENCE = bytes(3200)                                       # 0,1 s de silence


class Horloge:
    t = 0.0

    def time(self):
        return Horloge.t


class Micro:
    def __init__(self, blocs):
        self.blocs, self.i = blocs, 0

    def get(self, timeout=0.2):
        Horloge.t += 0.1
        if self.i >= len(self.blocs):
            raise queue.Empty
        self.i += 1
        return self.blocs[self.i - 1]


class Ecoute:
    """Première écoute simulée : « textes » donne le texte provisoire après chaque bloc ; à « valide », le texte
    est validé (comme Vosk, plus d'une seconde après le dernier mot)."""

    def __init__(self, textes, valide=None):
        self.textes, self.valide, self.i = textes, valide, 0

    def AcceptWaveform(self, data):
        self.i += 1
        return self.valide is not None and self.i == self.valide

    def _texte(self):
        return self.textes[min(self.i, len(self.textes)) - 1] if self.textes else ""

    def Result(self):
        texte, self.textes = self._texte(), []
        return json.dumps({"text": texte})

    def PartialResult(self):
        return json.dumps({"partial": self._texte()})

    def FinalResult(self):
        return json.dumps({"text": self._texte()})


class Muet:
    def __getattr__(self, nom):
        return lambda *a, **k: None


espace = {"time": Horloge(), "json": json, "queue": queue, "re": re, "jarvis_conversation": C,
          "sous_titre": lambda *a, **k: None, "jarvis_voix": Muet(), "jarvis_locuteur": Muet(), "jarvis_reparation": Muet(), "jarvis_nom_appel": type("N", (), {"motif": staticmethod(lambda: "jarvis")})(),
          "sans_whisper": lambda t: True, "derniers_textes": [], "sons_perdus": 0, "audio_queue": None,
          "transcrire": lambda *a, **k: None, "combiner": lambda *a, **k: ""}
exec("\n\n".join(code), espace)
verifie("la fonction d'écoute est retrouvée dans jarvis_claude.py", "ecouter_demande" in espace)
verifie("elle se sert de la fin de phrase repérée à la voix", "FinDeParole" in code[-1])

C.actif = lambda: False
C._charger_vad_en_fond = lambda: None
vraie_proba = C.probabilite_voix


def fausse_proba(tampon):
    return np.array([1.0 if abs(float(tampon[-1])) > 0.01 else 0.0] * 4, dtype=np.float32)


def essai(blocs, textes, valide=None, a_la_voix=True, pret=True, proba=fausse_proba, delai=8):
    C.FIN_PAR_LA_VOIX = a_la_voix
    C._vad = object() if pret else None
    C.probabilite_voix = proba
    espace["audio_queue"] = Micro(blocs)
    Horloge.t = 0.0
    texte = espace["ecouter_demande"](Ecoute(textes, valide), delai)
    return round(Horloge.t, 1), texte


# une demande de 2 s ; Vosk garde son texte provisoire 1,5 s de plus avant de le valider, comme en vrai
phrase = "allume la lumière du salon"
mots = phrase.split()
textes = [" ".join(mots[:1 + i * len(mots) // 20]) for i in range(20)] + [phrase] * 60
blocs = [VOIX] * 20 + [SILENCE] * 60
fin_avant, texte_avant = essai(blocs, textes, valide=35, a_la_voix=False)
fin, texte = essai(blocs, textes, valide=35)
verifie("avant : la fin attend la validation de Vosk puis 1 s (plus de 4 s)", fin_avant >= 4.4, str(fin_avant))
verifie("à la voix : la phrase se termine 1 s après le dernier mot", 3.0 <= fin <= 3.4, str(fin))
verifie("le texte entendu est le même, en entier", texte == texte_avant == phrase, repr((texte, texte_avant)))

fin, texte = essai(blocs, textes, valide=35, pret=False)
verifie("détection de voix pas encore prête : exactement comme avant", (fin, texte) == (fin_avant, texte_avant), str(fin))


def en_panne(tampon):
    raise RuntimeError("panne")


fin, texte = essai(blocs, textes, valide=35, proba=en_panne)
verifie("détection de voix en panne : exactement comme avant", (fin, texte) == (fin_avant, texte_avant), str(fin))

# une pause de 0,8 s au milieu de la phrase : pas de coupure
blocs2 = [VOIX] * 10 + [SILENCE] * 8 + [VOIX] * 10 + [SILENCE] * 60
textes2 = ["rappelle-moi"] * 18 + ["rappelle-moi de sortir les poubelles"] * 70
fin, texte = essai(blocs2, textes2, valide=45)
verifie("une pause de 0,8 s au milieu ne coupe pas la phrase", texte == "rappelle-moi de sortir les poubelles" and 3.7 <= fin <= 4.2, repr((fin, texte)))

# phrase arrêtée sur un mot de liaison : on laisse plus de temps (1,8 s)
liaison = "cherche sur youtube les"
verifie("« %s » finit bien par un mot de liaison" % liaison, bool(espace["_MOT_DE_LIAISON"].search(liaison)))
blocs3 = [VOIX] * 10 + [SILENCE] * 15 + [VOIX] * 10 + [SILENCE] * 60
textes3 = [liaison] * 25 + [liaison + " recettes de crêpes"] * 70
fin, texte = essai(blocs3, textes3, valide=55)
verifie("après un mot de liaison, 1,5 s de pause ne coupe pas", texte == liaison + " recettes de crêpes", repr((fin, texte)))
fin, texte = essai([VOIX] * 10 + [SILENCE] * 60, [liaison] * 70, valide=30)
verifie("mais on n'attend pas plus de 1,8 s après un mot de liaison", 2.7 <= fin <= 3.2 and texte == liaison, repr((fin, texte)))

# une voix très basse que la détection n'entend pas : tant que le texte avance, on ne coupe pas
textes4 = [" ".join(("un deux trois quatre cinq six sept huit neuf dix".split())[:1 + i // 3]) for i in range(30)] + ["un deux trois quatre cinq six sept huit neuf dix"] * 50
fin, texte = essai([SILENCE] * 80, textes4, valide=45)
verifie("voix non détectée mais texte qui avance : la phrase n'est pas coupée", texte == "un deux trois quatre cinq six sept huit neuf dix", repr((fin, texte)))
verifie("et elle se termine 1 s après le dernier mot nouveau", 3.6 <= fin <= 4.0, str(fin))

# une commande d'un mot
fin, texte = essai([VOIX] * 4 + [SILENCE] * 60, ["stop"] * 64, valide=20)
verifie("un seul mot (« stop ») : entendu, fin 1 s après", texte == "stop" and 1.3 <= fin <= 1.8, repr((fin, texte)))

# « Jarvis »… une pause de 1,5 s… puis la demande : on attend la demande, comme avant
blocs5 = [VOIX] * 6 + [SILENCE] * 15 + [VOIX] * 15 + [SILENCE] * 60
textes5 = ["jarvis"] * 21 + ["jarvis ouvre ma note du jour"] * 80
fin, texte = essai(blocs5, textes5, valide=60)
verifie("« Jarvis » seul puis une pause : la demande qui suit n'est pas perdue", texte == "jarvis ouvre ma note du jour", repr((fin, texte)))
verifie("et elle se termine 1 s après son dernier mot", 4.5 <= fin <= 4.9, str(fin))

# du bruit sans aucun mot : on attend le délai, comme avant
fin, texte = essai([VOIX] * 100, [""] * 100, delai=3)
verifie("du bruit sans mot : pas de demande, fin au délai prévu", texte == "" and 3.0 <= fin <= 3.4, repr((fin, texte)))

# la voix continue (télé) alors que Vosk a fini : on ne dépasse jamais l'ancienne fin
fin, texte = essai([VOIX] * 80, textes, valide=35)
verifie("voix de fond continue : jamais plus tard qu'avant", fin <= fin_avant and texte == phrase, repr((fin, fin_avant)))

# un bloc de taille bizarre ne plante pas
fin, texte = essai([VOIX] * 10 + [b"abc"] + [SILENCE] * 60, [phrase] * 80, valide=30)
verifie("un bloc de son abîmé ne plante pas l'écoute", texte == phrase, repr((fin, texte)))

# mode conversation (fin à 0,7 s) : la fin à la voix garde 1 s
C.actif = lambda: True
fin, texte = essai(blocs, textes, valide=35)
verifie("mode conversation : fin à la voix après 1 s, pas moins", 3.0 <= fin <= 3.4 and texte == phrase, str(fin))
C.actif = lambda: False

# l'objet lui-même
C.probabilite_voix, C._vad, C.FIN_PAR_LA_VOIX = fausse_proba, object(), True
f = C.FinDeParole()
verifie("sans avis, pas de repère", f.repere(5.0) is None)
for i in range(6):
    f.bloc(VOIX, 10.0 + i / 10)
for i in range(5):
    f.bloc(SILENCE, 10.6 + i / 10)
verifie("le repère est le dernier instant avec de la voix", abs(f.repere(9.0) - 10.5) < 0.01, str(f.repere(9.0)))
verifie("ou le dernier changement de texte s'il est plus récent", f.repere(10.9) == 10.9)
C.FIN_PAR_LA_VOIX = False
g = C.FinDeParole()
for i in range(8):
    g.bloc(VOIX, 1.0 + i / 10)
verifie("interrupteur éteint : aucun avis", g.repere(1.0) is None)
C.FIN_PAR_LA_VOIX = True
C.probabilite_voix = vraie_proba

print()
print("TOUT EST BON : 0 vérification(s) ratée(s)" if not rates else f"{len(rates)} raté(s) : " + " | ".join(rates))
sys.exit(1 if rates else 0)
