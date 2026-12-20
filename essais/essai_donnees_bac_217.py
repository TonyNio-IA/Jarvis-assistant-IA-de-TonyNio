"""Le répertoire du code ne fournit jamais les données d'un profil à l'essai suivant."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

fichiers = ("config.json", "ville.txt", "applications.json", "accueil.json", "reglages_voix.json", "rapports.json")
with tempfile.TemporaryDirectory() as temporaire:
    source = Path(temporaire, "installation")
    source.mkdir()
    for nom in fichiers:
        (source / nom).write_text('{"prenom":"TemoinFictif"}', encoding="utf-8")
    for nom in ("jarvis_claude_reglages", "jarvis_commandes", "jarvis_assistants"):
        (source / (nom + ".py")).write_text("fictif = True\n", encoding="utf-8")
    code = """
import sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import bac_a_sable as b
assert b.c.fictif and Path(b.c.__file__).parent == Path(b.DOSSIER)
assert Path.cwd() == Path(b.DOSSIER)
copies = [nom for nom in sys.argv[2:] if Path(nom).exists()]
if copies:
    raise RuntimeError("Copies inattendues : " + ", ".join(copies))
print("ISOLATION_OK")
"""
    env = dict(os.environ, TEMP=temporaire, TMP=temporaire, JARVIS_BAC_SOURCE=str(source))
    r = subprocess.run([sys.executable, "-B", "-I", "-X", "utf8", "-c", code,
                        str(Path(__file__).resolve().parent), *fichiers], cwd=temporaire,
                       env=env, encoding="utf-8", capture_output=True, timeout=60, creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if r.returncode or "ISOLATION_OK" not in r.stdout or not all(
            (source / nom).read_text(encoding="utf-8") == '{"prenom":"TemoinFictif"}' for nom in fichiers):
        print("RATÉ", r.stderr[-350:])
        sys.exit(1)
    print("OK : programmes chargés, six fichiers exclus et originaux intacts.")
