# -*- coding: utf-8 -*-
"""2.17 (objectifs 11/12) : « baisse la musique », « la vidéo est trop forte » règlent le son du PC (avant : rien, ou une
recherche YouTube ouverte à tort). Bac à sable : le vrai volume n'est jamais touché (faux volume du bac à sable)."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def dit(p, depart=50):
    c._volume().SetMasterVolumeLevelScalar(depart / 100, None)
    c._attente = None
    c.DERNIER_MODULE["nom"] = ""
    with contextlib.redirect_stdout(io.StringIO()):
        r = c.commande_instantanee([p])
    import re as _re
    v = _re.search(r"Volume à (\d+) pour cent", r or "")
    return r or "", c.DERNIER_MODULE.get("nom", ""), int(v.group(1)) if v else depart

BAISSE = ["baisse la musique", "la musique est trop forte", "le film est trop fort", "musique trop forte",
          # inédites
          "diminue un peu la vidéo", "Jarvis, la chanson est beaucoup trop forte", "baisse encore la musique"]
MONTE = ["monte la musique", "la vidéo est trop basse", "monte un peu la vidéo",
         # inédites
         "augmente le film", "la musique n'est pas assez forte", "remonte légèrement la chanson"]
for p in BAISSE:
    r, m, v = dit(p)
    verifier(m == "volume" and v < 50, f"« {p} » baisse le son ({m}, {v} %)", r)
for p in MONTE:
    r, m, v = dit(p)
    verifier(m == "volume" and v > 50, f"« {p} » monte le son ({m}, {v} %)", r)
r, m, v = dit("baisse la musique à 20 pour cent")
verifier(v == 20, "« baisse la musique à 20 pour cent » : 20 %", (m, v, r))
for p in ("mets la musique", "mets de la musique", "change de musique", "j'aime cette musique", "quel est ce film"):
    r, m, v = dit(p)
    verifier(m != "volume" and v == 50, f"« {p} » ne touche pas au volume ({m or '-'})")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
