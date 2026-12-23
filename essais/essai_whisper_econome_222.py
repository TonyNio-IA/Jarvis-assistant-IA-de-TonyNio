"""2.22 : les fils de Whisper s'endorment après 20 ms, réglage posé avant le premier import ; un choix déjà fait est respecté."""
import os, subprocess, sys
import tempfile
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="econome222_")      # jamais les vraies données
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
echecs = 0


def verifier(nom, ok):
    global echecs
    echecs += not ok
    print(("OK    " if ok else "ECHEC ") + nom)


CODE = """import sys; sys.path.insert(0, sys.argv[1])
import jarvis_conversation, os
print('whisper' if 'ctranslate2' in sys.modules else 'pas encore', os.environ.get('KMP_BLOCKTIME'))"""


def lancer(valeur):
    env = {k: v for k, v in os.environ.items() if k != "KMP_BLOCKTIME"}
    if valeur is not None:
        env["KMP_BLOCKTIME"] = valeur
    r = subprocess.run([sys.executable, "-X", "utf8", "-c", CODE, RACINE], env=env, capture_output=True, text=True,
                       encoding="utf-8", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return (r.stdout.strip().splitlines() or [r.stderr[-300:]])[-1]


verifier("20 ms, posé avant que Whisper soit chargé", lancer(None) == "pas encore 20")
verifier("un réglage déjà choisi est respecté", lancer("200") == "pas encore 200")
print("ECHECS :", echecs)
sys.exit(1 if echecs else 0)
