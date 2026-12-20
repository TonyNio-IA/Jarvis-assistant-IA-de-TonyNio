# -*- coding: utf-8 -*-
"""2.17 (objectif 16) : la voix d'enfant (Eloise) est réservée aux profils enfants, sur le PC et sur la tablette.
Choix de la voix seulement (aucun son produit, aucun accès réseau). Profils FICTIFS dans un dossier provisoire."""
import contextlib, io, os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="essai_voix_profils_")
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
import jarvis_profils as P, jarvis_enfant as E, jarvis_voix as V
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

ESSAI = os.path.abspath(tempfile.gettempdir()).lower()       # dossier d'essai ou bac à sable : provisoires tous les deux
verifier(os.path.abspath(P.DOSSIER).lower().startswith(ESSAI) and os.path.abspath(E.FICHIER).lower().startswith(ESSAI),
         "profils et mode enfant dans le dossier d'essai (rien de réel touché)", (P.DOSSIER, E.FICHIER))
E._regler(False)
adulte = P._creer("Adulte Fictif", False)
enfant = P._creer("Enfant Fictif", True)
with contextlib.redirect_stdout(io.StringIO()):
    P.activer(adulte)
verifier(V.voix_du_moment() == V.VOIX and V.VOIX != V.VOIX_ENFANT, "profil adulte : voix habituelle", V.voix_du_moment())
with contextlib.redirect_stdout(io.StringIO()):
    P.activer(enfant)
verifier(E.actif() and V.voix_du_moment() == V.VOIX_ENFANT, "profil enfant : mode enfant + voix d'enfant", V.voix_du_moment())
with contextlib.redirect_stdout(io.StringIO()):
    P.activer(adulte)
verifier(not E.actif() and V.voix_du_moment() == V.VOIX, "retour au profil adulte : voix habituelle rétablie", V.voix_du_moment())
with contextlib.redirect_stdout(io.StringIO()):
    P.activer(None)
verifier(V.voix_du_moment() == V.VOIX, "profil principal : voix habituelle")
# Un adulte ne peut pas choisir la voix d'enfant comme voix habituelle
avant = V.VOIX
try:
    V.regler_voix("eloise")
except Exception:
    pass
verifier(V.VOIX in V.VOIXS.values() and V.VOIX != V.VOIX_ENFANT, "« eloise » refusée comme voix habituelle", V.VOIX)
V.VOIX = avant
# Tablette : la voix suit le profil de la tablette, pas le mode du PC
import jarvis_tablette as T
src = open(T.__file__, encoding="utf-8").read()
verifier("jarvis_voix.VOIX_ENFANT if enfant and jarvis_voix.VOIX_ENFANT_ACTIVE else jarvis_voix.VOIX" in src,
         "tablette : voix d'enfant seulement si le profil de la tablette est enfant")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
