# -*- coding: utf-8 -*-
"""2.17 (objectifs 1, 15, 17) : les questions sur les voix de Jarvis ont une réponse locale et vraie, sans IA ni recherche
de fichier ; les ordres de changer de voix changent toujours la voix ; les phrases sur la voix des gens ne sont pas prises.
Bac à sable (rien n'est fait sur le PC). Les phrases « inédites » n'ont pas servi pendant le développement."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
ok = []
def verifier(cond, nom):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom)

def essai(p):
    c._attente = None
    c.DERNIER_MODULE["nom"] = ""
    with contextlib.redirect_stdout(io.StringIO()):
        r = c.commande_instantanee([p])
    return r or "", c.DERNIER_MODULE.get("nom", "")

LISTE = ["quelles voix as-tu", "tu as d'autres voix ?", "combien de voix tu connais", "liste les voix disponibles",
         "montre-moi tes voix",
         # inédites
         "t'as plusieurs voix ?", "est-ce que tu as d'autres voix que celle-là", "quelles sont les voix possibles",
         "Jarvis, donne-moi tes voix", "il existe des nouvelles voix pour toi ?"]
INSTALLER = ["trouve moi de nouvelles voix", "est-ce que tu peux télécharger une nouvelle voix",
             # inédites
             "rajoute-moi des voix", "tu pourrais installer une autre voix ?", "cherche-moi de nouvelles voix stp"]
CHANGER = ["change de voix", "mets une autre voix", "prends une voix de femme", "cherche une voix de femme",
           # inédites
           "prends la voix de Denise", "reprends ta voix d'homme"]
PAS_POUR_MOI = ["ignore les autres voix", "j'entends d'autres voix dans la pièce", "les enfants ont de nouvelles voix",
                "j'aime bien ta nouvelle voix",
                # inédites
                "le micro capte plusieurs voix", "reconnais les voix de la famille"]
for p in LISTE:
    r, m = essai(p)
    verifier(m == "petites_reponses" and "Henri" in r and "Denise" in r, f"liste locale : « {p} » ({m})")
for p in INSTALLER:
    r, m = essai(p)
    verifier(m == "petites_reponses" and "ne peux pas installer" in r and "Henri" in r,
             f"pas d'installation promise, voix listées : « {p} » ({m})")
for p in CHANGER:
    r, m = essai(p)
    verifier(m == "reglages.voix" and ("voix" in r.lower()), f"la voix change toujours : « {p} » ({m})")
for p in PAS_POUR_MOI:
    r, m = essai(p)
    verifier(m != "petites_reponses" and "ne peux pas installer" not in r, f"pas pris pour la liste des voix : « {p} » ({m or '-'})")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
