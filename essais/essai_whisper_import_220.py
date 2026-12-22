"""2.20 : Whisper ne doit plus être coupé au démarrage par un import simultané de la détection de voix
(« deadlock detected by _ModuleLock('faster_whisper.vad') », vu dans les rapports). Dans des interpréteurs NEUFS, les deux
vraies fonctions de Jarvis sont lancées en même temps, avec plusieurs décalages. Aucun micro, aucun réseau, aucun réglage."""
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail != "" and not cond else ""))


source_claude = (RACINE / "jarvis_claude.py").read_text("utf8")
source_conv = (RACINE / "jarvis_conversation.py").read_text("utf8")
verifier("jarvis_conversation.importer_whisper()" in source_claude and "from faster_whisper import WhisperModel" not in source_claude,
         "jarvis_claude charge Whisper par l'import protégé")
verifier(source_conv.count("with VERROU_IMPORT_WHISPER:") == 2, "les deux imports de faster_whisper sont sous le même verrou")

import importlib.util
installe = importlib.util.find_spec("faster_whisper") is not None
if not installe:
    print("faster_whisper n'est pas installé ici : essai réel non fait.")

CODE = r'''
import sys, threading, time
sys.path.insert(0, sys.argv[1])
import jarvis_conversation as C
erreurs = []
depart = threading.Barrier(2)
def whisper():
    depart.wait()
    try:
        C.importer_whisper()
    except Exception as e:
        erreurs.append("whisper : " + str(e)[:90])
def voix():
    depart.wait()
    time.sleep(float(sys.argv[2]))
    try:
        C._modele()
    except Exception as e:
        erreurs.append("vad : " + str(e)[:90])
fils = [threading.Thread(target=whisper), threading.Thread(target=voix)]
[f.start() for f in fils]; [f.join() for f in fils]
print("ERREUR " + " | ".join(erreurs) if erreurs else "bon")
'''
if installe:
    for decalage in ("0", "0.05", "0.2", "0.6"):
        p = subprocess.run([sys.executable, "-X", "utf8", "-c", CODE, str(RACINE), decalage], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=240, cwd=str(RACINE))
        derniere = (p.stdout.strip().splitlines() or [p.stderr.strip()[-200:]])[-1]
        verifier(derniere == "bon", f"imports simultanés, décalage {decalage} s : Whisper et la détection de voix se chargent tous les deux", derniere[:200])

print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
