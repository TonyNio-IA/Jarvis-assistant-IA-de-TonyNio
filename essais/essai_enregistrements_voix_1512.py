# -*- coding: utf-8 -*-
"""15/12/2026 - les enregistrements de voix gardés sur ce PC.
1. Deux demandes dans la même seconde ne s'écrasent plus (nom « …_2 »), et restent rangées dans l'ordre.
2. index.txt garde une ligne par son, au même nom ; les plus anciens sons s'effacent au-delà de la limite.
3. « Effacer mes enregistrements » efface bien tout : sons, index.txt, dernière demande, sons du réglage tablette.
Tout se passe dans un dossier provisoire : aucun vrai enregistrement n'est lu, écrit ni effacé."""
import os, re, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
os.chdir(RACINE)
import jarvis_config

D = tempfile.mkdtemp(prefix="essai_voix_")
_vrai_chemin = jarvis_config.chemin
jarvis_config.chemin = lambda *m: os.path.join(D, *m)            # tout ce que Jarvis range va dans le dossier provisoire
import jarvis_claude as C
import jarvis_reglages_ui as U
C.DOSSIER_ENREGISTREMENTS = os.path.join(D, "enregistrements")
C.AUDIO_DIAGNOSTIC = os.path.join(D, "derniere_demande.wav")

ok = total = 0


def verifier(cond, texte):
    global ok, total
    total += 1
    ok += bool(cond)
    print(("OK  " if cond else "RATÉ ") + texte)


son = b"\x01\x00" * 1600
fige = time.mktime((2026, 12, 15, 10, 20, 30, 0, 0, -1))
vrai_strftime = time.strftime
C.time.strftime = lambda f, t=None: vrai_strftime(f, time.localtime(fige))   # trois demandes « dans la même seconde »
try:
    for i in range(3):
        C.garder_enregistrement(son, f"phrase {i}", f"vosk {i}")
finally:
    C.time.strftime = vrai_strftime
sons = sorted(f for f in os.listdir(C.DOSSIER_ENREGISTREMENTS) if f.endswith(".wav"))
verifier(sons == ["2026-12-15_10h20m30.wav", "2026-12-15_10h20m30_2.wav", "2026-12-15_10h20m30_3.wav"],
         "même seconde : trois sons distincts, dans l'ordre : " + ", ".join(sons))
lignes = open(os.path.join(C.DOSSIER_ENREGISTREMENTS, "index.txt"), encoding="utf-8").read().splitlines()
noms_index = [l.split(" | ")[0] for l in lignes]
verifier(noms_index == [s[:-4] for s in sons], "index.txt : une ligne par son, au même nom")
verifier(all(re.match(r"(\S+) \| Whisper : (.*?) \| Vosk : (.*)$", l) for l in lignes),
         "index.txt reste lisible par les outils de mesure (même format)")
verifier(lignes[2].endswith("phrase 2 | Vosk : vosk 2"), "chaque ligne garde son propre texte")

# limite : les plus anciens partent
C.NB_ENREGISTREMENTS = 3
C.garder_enregistrement(son, "phrase 3", "vosk 3")
sons2 = sorted(f for f in os.listdir(C.DOSSIER_ENREGISTREMENTS) if f.endswith(".wav"))
verifier(len(sons2) == 3 and "2026-12-15_10h20m30.wav" not in sons2, "au-delà de la limite, le plus ancien s'efface")

# effacer tout
C._enregistrer_diagnostic(son)
veille = os.path.join(D, "tests", "sortie", "veille")
os.makedirs(veille)
open(os.path.join(veille, "102030.wav"), "wb").write(son)
verifier(os.path.exists(C.AUDIO_DIAGNOSTIC), "la dernière demande est bien gardée avant d'effacer")
restants = U.effacer_enregistrements_voix()
verifier(restants == 0, "effacer : rien ne reste à effacer")
verifier(not os.path.exists(C.DOSSIER_ENREGISTREMENTS), "les sons et index.txt sont effacés")
verifier(not os.path.exists(C.AUDIO_DIAGNOSTIC), "la dernière demande est effacée")
verifier(not os.path.exists(veille), "les sons du réglage de la tablette sont effacés")
verifier(U.effacer_enregistrements_voix() == 0, "effacer quand il n'y a plus rien : pas d'erreur")

# un son encore ouvert (en cours d'écriture) : il est compté comme restant, sans planter
os.makedirs(C.DOSSIER_ENREGISTREMENTS)
f = open(os.path.join(C.DOSSIER_ENREGISTREMENTS, "ouvert.wav"), "wb")
try:
    r = U.effacer_enregistrements_voix()
finally:
    f.close()
verifier(r == 1, f"son en cours d'écriture : compté comme restant ({r}), le message dira de réessayer")
verifier(U.effacer_enregistrements_voix() == 0, "une fois fermé, il s'efface")

# le vrai Jarvis : la limite et le texte de la fonction sont d'accord
src = open(os.path.join(RACINE, "jarvis_claude.py"), encoding="utf-8").read()
verifier("300 derniers sons" not in src, "le texte ne parle plus de 300 sons (la limite est NB_ENREGISTREMENTS)")

jarvis_config.chemin = _vrai_chemin
print(f"\n{ok} / {total} essais réussis.")
sys.exit(0 if ok == total else 1)
