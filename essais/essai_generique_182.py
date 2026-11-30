# -*- coding: utf-8 -*-
"""1.82 - rapport du 30/11/2026 : un générique de dessin animé se cherche sur YouTube (en local, sans Gemini),
« la musique du générique de X » n'est pas « ma musique » du PC, « je lance ... » = « lance ... »."""
import json, os, subprocess, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
ICI = os.path.dirname(os.path.abspath(__file__))
CAS = [
    ("Je lance la musique au no-gami, c'est le générique de Dragon Ball Super Birus, le remake.", "youtube", "g%C3%A9n%C3%A9rique%20dragon%20ball%20super"),
    ("lance la musique du générique de Dragon Ball Super", "youtube", "g%C3%A9n%C3%A9rique%20dragon%20ball%20super"),
    ("mets le générique de Dragon Ball Super", "youtube", "g%C3%A9n%C3%A9rique%20dragon%20ball%20super"),
    ("Jarvis, je lance le générique de One Piece", "youtube", "g%C3%A9n%C3%A9rique%20one%20piece"),
    ("mets la musique de Dragon Ball Super", "youtube", "dragon%20ball%20super"),
    ("lance la chanson Thriller de Michael Jackson", "youtube", "thriller"),
    ("mets ma musique", "local", None),
    ("lance la musique du PC", "local", None),
    ("mets la musique de mon ordinateur", "local", None),
    ("mets Barbara de ma musique", "local", None),
]
f = os.path.join(tempfile.mkdtemp(), "p.txt")
open(f, "w", encoding="utf-8").write("\n".join(c[0] for c in CAS) + "\n")
sortie = os.path.join(tempfile.mkdtemp(), "r.json")
subprocess.run([sys.executable, os.path.join(ICI, "bac_a_sable.py"), f, sortie], capture_output=True)
res = {r["phrase"].lstrip("﻿"): r for r in json.load(open(sortie, encoding="utf-8"))}
bons = faux = 0
for phrase, ou, morceau in CAS:
    r = res.get(phrase) or {}
    actions = " ".join(r.get("actions") or [])
    if ou == "youtube":
        ok = r.get("traitee") and "youtube.com" in actions and morceau in actions
    else:
        ok = r.get("traitee") and "youtube.com" not in actions and "dossier Musique" in str(r.get("reponse"))
    bons += bool(ok); faux += not ok
    print(("  ok   " if ok else "  NON  ") + phrase + ("" if ok else f" | {r.get('reponse')} {actions}"))
print(f"{bons} / {bons + faux} essais réussis.")
sys.exit(1 if faux else 0)
