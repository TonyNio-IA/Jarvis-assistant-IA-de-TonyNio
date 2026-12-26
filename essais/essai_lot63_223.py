# -*- coding: utf-8 -*-
"""2.23 : une note qui parle d'un jour va bien dans les notes, et un jour n'est jamais pris pour un nom de liste."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_courant, jarvis_listes

ok = []


def verifier(quoi, bon):
    ok.append(bool(bon))
    print("OK   " if bon else "ÉCHEC", quoi)


import jarvis_pratique as P
for jour in ("demain", "jeudi", "ce soir", "aujourd'hui", "samedi matin"):
    avant = dict(P._lire_listes())
    r = jarvis_listes.commande(f"ajoute du lait à ma liste pour {jour}")
    verifier(f"« pour {jour} » ne crée pas de liste -> {r}", jour not in P._lire_listes() and P._lire_listes() == avant)
r = jarvis_listes.commande("ajoute une tente à ma liste vacances")
verifier(f"une vraie liste marche toujours -> {r}", "vacances" in P._lire_listes())
import jarvis_vouvoyer as V
r = V.vouvoyer("Dans le doute, je ne fais rien. Redemande-le-moi, puis réponds juste oui.")
verifier(f"tout en « vous » -> {r}", r.endswith("Redemandez-le-moi, puis répondez juste oui."))
for s in ("Je ne réponds pas à cette question.", "Le téléphone envoie la photo.", "Il écoute la radio."):
    verifier(f"inchangé : {s}", V.vouvoyer(s) == s)
print(f"\n{sum(ok)} / {len(ok)} essais réussis.")
sys.exit(0 if all(ok) else 1)
