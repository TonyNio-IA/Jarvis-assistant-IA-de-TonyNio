# -*- coding: utf-8 -*-
"""2.17 (objectif 16) : la voix d enfant est réservée aux profils enfants, et c est dit, avec ou sans assistant.
Bac à sable, aucun réglage réel."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_STYLE_ESSAI"] = "naturel"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:320]})" if not cond else ""), flush=True)


def moteur(q):
    del b.bloque[:]
    with contextlib.redirect_stdout(io.StringIO()):
        r = b.essayer(q)
    # seule lecture tolérée : la liste des programmes du menu Démarrer, que le moteur consulte (bloquée par le bac)
    return str(r[1]), [e for e in r[2] if "[Console]::OutputEncoding" not in e]


def fin():
    print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
    sys.stdout.flush()
    os._exit(0 if all(ok) else 1)


import jarvis_voix as V, jarvis_reglages as G, jarvis_personnalite as P
avant = (V.VOIX, V.voix_enfant_active())
verifier(not V.voix_enfant_active(), "profil de l'essai : pas un profil enfant")
for q in ["prends la voix d'enfant", "mets une voix d'enfant", "parle avec la voix d'un enfant", "je veux la voix de petite fille", "passe à la voix d'Éloïse",
          "Jarvis, prends une voix de bébé", "utilise la voix enfant"]:
    r = G.commande_voix(q)
    verifier(r and "réservée aux profils enfants" in r and "Henri" in r, f"« {q} » : refus expliqué", r)
for q in ["prends la voix d'enfant", "mets une voix d'enfant"]:
    r, effets = moteur(q)
    verifier("réservée aux profils enfants" in r and "ce style" not in r and not effets, f"moteur : « {q} » → la protection, pas la réponse de style", (r, effets))
verifier((V.VOIX, V.voix_enfant_active()) == avant, "aucune voix changée", (avant, V.VOIX))
reel = V.voix_enfant_active
V.voix_enfant_active = lambda: True
r = G.commande_voix("prends la voix d'enfant")
verifier(r == "C'est déjà la voix que j'utilise avec ce profil.", "profil enfant : c'est déjà sa voix", r)
V.voix_enfant_active = reel
for q in ["j'entends une voix d'enfant dehors", "pourquoi tu as une voix d'enfant", "c'est quoi la voix d'enfant"]:
    r = G.commande_voix(q)
    verifier(not r or "réservée" not in r, f"« {q} » : pas pris pour une demande de voix", r)
r = G.commande_voix("prends une voix de femme")
verifier(r == "Voilà ma nouvelle voix.", "« prends une voix de femme » → Denise (inchangé)", r)
r = G.commande_voix("reprends la voix d'Henri")
verifier(r == "Je reprends la voix d'Henri.", "« reprends la voix d'Henri » (inchangé)", r)
fin()
