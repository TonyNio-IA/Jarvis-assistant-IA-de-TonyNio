# -*- coding: utf-8 -*-
"""2.17 (objectifs 4/11) : un service connu mal découpé ou mal entendu (« ouvre nette flix ») ouvre le bon site, sans
fausse prise : un prénom proche (« Amélie »), un logiciel ou un mot courant ne deviennent pas un site. Bac à sable (le
navigateur n'est jamais ouvert : le bac à sable note l'adresse)."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_commandes_base as B
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

BONS = {"nette flix": "Netflix", "netflics": "Netflix", "dee zer": "Deezer", "spoti fy": "Spotify", "insta gram": "Instagram",
        "face book": "Facebook", "tic toc": "TikTok", "ama zone": "Amazon", "docto lib": "Doctolib", "vin ted": "Vinted",
        # inédites
        "net flix": "Netflix", "face bouc": "Facebook", "outlouk": "Outlook", "chat g p t": "ChatGPT"}
# LIMITE CONNUE (2.17, notée dans le suivi) : un nom court déformé (« deezeur ») reste sans réponse, parce qu'à cette longueur
# un prénom proche (« Amélie » / Ameli) ne doit pas ouvrir un site. Affiché, pas compté.
print("info  « deezeur » :", B._site_connu("deezeur"))
for dit_, attendu in BONS.items():
    r = B._site_connu(dit_)
    verifier(r and r[0] == attendu, f"« {dit_} » → {attendu}", r)
for dit_ in ("amélie", "email", "word", "excel", "paint", "steam", "discord", "orange", "free", "cafe", "calculatrice",
             "mon compte", "la fnaque de Lyon", "imports", "watsap", "spotifaille", "léa", "marie", "notepad"):
    verifier(B._site_connu(dit_) is None, f"« {dit_} » : pas pris pour un site connu")
for p, attendu in (("ouvre nette flix", "Netflix"), ("va sur dee zer", "Deezer"), ("ouvre le site insta gram", "Instagram")):
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()):
        r = c.commande_instantanee([p]) or ""
    verifier(attendu in r, f"« {p} » : {attendu} ouvert", r)
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
