# -*- coding: utf-8 -*-
"""2.17 (objectif 17) : la charge du processeur et la recherche de mise à jour demandées autrement (« à combien est le
processeur ? », « est-ce que tu as une mise à jour ? ») reçoivent la même réponse locale que les formulations connues.
Bac à sable : aucun réseau (la recherche de mise à jour échoue proprement), aucune installation, aucune action."""
import contextlib, io, os, re, sys
sys.stdout.reconfigure(encoding="utf-8")
# Les réponses exactes vérifiées ici sont celles du style naturel, également hors de la suite.
os.environ["JARVIS_STYLE_ESSAI"] = "naturel"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
    import jarvis_maj as M, jarvis_commandes_base as B
ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:260]})" if not cond else ""), flush=True)


def moteur(q):
    with contextlib.redirect_stdout(io.StringIO()):
        return b.essayer(q)


print("1. Charge du processeur")
_, reference, _ = moteur("quelle est la charge du processeur")
verifier(reference and "processeur" in str(reference).lower(), "référence : « quelle est la charge du processeur » répond localement", reference)
for q in ["à combien est le processeur", "le processeur est utilisé à combien", "le processeur tourne à combien",
          "est-ce que le pc est chargé en ce moment", "est-ce que le processeur est très occupé", "l'ordinateur est-il surchargé"]:
    verifier(re.search(B._ETAT_PC, q), f"« {q} » : reconnue comme une question d'état du PC")
    traitee, r, effets = moteur(q)
    verifier(traitee and "processeur" in str(r).lower() and not effets, f"« {q} » : réponse locale, aucun effet", (r, effets))
for q in ["à combien est le dollar", "le processeur est de quelle marque", "à combien est le volume", "le pc est à qui",
          "à combien est le processeur le moins cher", "le facteur est occupé", "à combien est le processeur chez ldlc"]:
    verifier(not re.search(B._ETAT_PC, q), f"« {q} » : pas une question de charge")

print("2. Mise à jour")
for q in ["est-ce que tu as une mise à jour", "tu as une mise à jour", "as-tu une nouvelle version", "tu as des mises à jour à faire",
          "est-ce qu'une mise à jour est disponible", "une mise à jour est disponible", "tu n'as pas une mise à jour",
          "est-ce que tu as reçu une mise à jour"]:
    verifier(M._variantes_maj(q) == "cherche les mises à jour", f"« {q} » : ramenée à « cherche les mises à jour »", M._variantes_maj(q))
for q in ["y a-t-il une mise à jour", "cherche les mises à jour", "es-tu à jour"]:
    verifier(M._variantes_maj(q) == "cherche les mises à jour" or M._CHERCHE.search(M._variantes_maj(q) or ""), f"« {q} » : comme avant")
for q in ["est-ce que tu as une mise à jour de windows", "tu as une mise à jour pour chrome", "est-ce que j'ai une mise à jour de mes pilotes"]:
    verifier(M._variantes_maj(q) is None, f"« {q} » : un autre logiciel, pas Jarvis", M._variantes_maj(q))
for q in ["tu as eu la mise à jour de league of legends", "tu as vu les nouveautés de la mise à jour de fortnite"]:
    verifier(M._AUTRE_MAJ.search(q) and not M._MAJ_DE_JARVIS.search(q), f"« {q} » : un jeu, pas Jarvis")
for q in ["installe la mise à jour disponible", "mets-toi à jour"]:
    verifier(M._variantes_maj(q) != "cherche les mises à jour" or "install" not in q, f"« {q} » : reste une demande d'installation", M._variantes_maj(q))
for q in ["est-ce que tu as une mise à jour", "une mise à jour est disponible"]:
    traitee, r, effets = moteur(q)
    # (le bac à sable note la consultation de la page des versions, qu'il bloque : c'est la seule trace permise)
    verifier(traitee and all(str(e).startswith("internet : https://api.github.com/") for e in effets)
             and re.search(r"joindre GitHub|à jour", str(r)), f"« {q} » : réponse locale, rien d'installé", (r, effets))
_, r0, e0 = moteur("y a-t-il une mise à jour")
_, r1, e1 = moteur("est-ce que tu as une mise à jour")
verifier(r0 == r1 and e0 == e1, "même réponse et mêmes traces que « y a-t-il une mise à jour »", (r0, e0, r1, e1))

print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
