# -*- coding: utf-8 -*-
"""2.17 (objectif 4) : noms anglais écrits « à la française » par la transcription (« crome », « aoutlouk »,
« ouatsape », « spotifaille »). En dernier recours seulement : Jarvis réessaie avec le nom anglais et répond comme
pour le vrai nom ; un nom inconnu reste « introuvable » (rien d'ouvert au hasard). Bac à sable (rien n'est ouvert)."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
# Comme la suite, comparer le texte naturel. Les deux tons sont testes par essai_tons_memoire_217.
os.environ["JARVIS_STYLE_ESSAI"] = "naturel"
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_commandes as J
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def dit(p):
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([p]) or "")

for entendu, vrai in (("ouatsape", "whatsapp"), ("spotifaille", "spotify"), ("fortnaite", "fortnite"),
                      ("youtioube", "youtube"), ("crome", "chrome"), ("gougueul crome", "google chrome"),
                      ("steamme", "steam"), ("ouorde", "word"), ("excelle", "excel"), ("poweur point", "power point"),
                      ("mainecraft", "minecraft"), ("teleguerame", "telegram"), ("aoutlouk", "outlook"),
                      ("epique games", "epic games"), ("discorde", "discord")):
    verifier(J._anglais_entendu(entendu) == vrai, f"« {entendu} » → « {vrai} »", J._anglais_entendu(entendu))
for nom in ("chrome", "outlook", "poste", "impots", "calculatrice", "bloc note"):
    verifier(J._anglais_entendu(nom) == nom, f"« {nom} » n'est pas modifié")
# même réponse que pour le vrai nom (installé ou non sur ce PC)
for entendu, vrai in (("ouvre crome", "ouvre chrome"), ("ouvre aoutlouk", "ouvre outlook"),
                      ("ouvre ouatsape", "ouvre whatsapp"), ("ouvre spotifaille", "ouvre spotify")):
    r1, r2 = dit(entendu), dit(vrai)
    verifier(r1 == r2 and "ne trouve pas" not in r1, f"« {entendu} » répond comme « {vrai} »", (r1, r2))
# rien d'inventé : un nom inconnu reste introuvable, un site français connu ne change pas
r = dit("ouvre zorglub")
verifier("ne trouve pas" in r and "zorglub" in r, "nom inconnu : toujours « introuvable » avec le nom entendu", r)
r = dit("ouvre crayon")
verifier("ne trouve pas" in r and "crayon" in r, "« crayon » ne devient pas autre chose", r)
r = dit("ouvre la poste")
verifier("La Poste" in r, "site français connu inchangé", r)
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
