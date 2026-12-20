# -*- coding: utf-8 -*-
"""2.17 (objectif 15) : les styles SANS assistant. Un style que Jarvis n'a pas (« parle comme un pirate », « réponds-moi
en vers ») est dit franchement avec ceux qui existent hors ligne ; « quels styles tu connais » ; « sois plus drôle » ne
répond plus « plus discret » ; « parle normalement » n'annonce plus un mode nuit désactivé quand il ne l'était pas.
Bac à sable, réglages provisoires, aucun réseau, aucun assistant."""
import contextlib, io, os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
os.environ.pop("JARVIS_STYLE_ESSAI", None)
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_personnalite as P, jarvis_caractere as K, jarvis_voix as V, jarvis_local as L
ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[-260:]})" if not cond else ""), flush=True)


def dit(p):
    c._attente = None
    del b.bloque[:]
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([p]) or "")


verifier(os.path.abspath(P.FICHIER).lower().startswith(os.path.abspath(tempfile.gettempdir()).lower()), "réglages dans un dossier provisoire", P.FICHIER)
verifier(not L._claude_installe(), "aucun assistant dans le bac")

# 1. Un style qui n'existe pas hors ligne : dit, rien n'est changé, rien n'est envoyé
avant = dict(P.reglages())
for q in ["parle comme un pirate", "parle comme un robot", "réponds-moi en vers", "Jarvis, parle-moi comme Yoda s'il te plaît", "imite un commentateur sportif",
          "prends l'accent marseillais" if False else "prends l'accent du sud", "tu peux parler comme un chevalier", "réponds en rimes", "parle en verlan",
          "exprime-toi à la manière d'un poète", "fais la voix d'un vieux sage"]:
    r = P.style_hors_ligne(q)
    verifier(r and "Sans assistant" in r and "majordome" in r and "Denise" in r, f"« {q} » : limite dite avec les styles disponibles", r)
for q in ["parle comme un pirate", "réponds-moi en vers", "imite un robot"]:
    r = dit(q)
    # seule lecture tolérée : la liste des programmes du menu Démarrer, que le moteur consulte avant (bloquée par le bac)
    verifier("je ne sais pas prendre ce style" in r and all("[Console]::OutputEncoding" in e for e in b.bloque),
             f"moteur : « {q} » → réponse locale, aucune action", (r, b.bloque))
verifier(dict(P.reglages()) == avant, "aucun réglage modifié par ces demandes", (avant, P.reglages()))

# 2. Ce qui n'est pas un style à imiter
for q in ["parle comme avant", "parle comme d'habitude", "parle en anglais", "réponds en anglais", "parle plus fort", "parle comme Denise", "parle comme un majordome",
          "imite", "parle-moi de la lune", "réponds comme tu veux", "fais comme chez toi", "prends la voix de Denise", "parle comme ça", "réponds en une phrase",
          "écris comme un pirate une lettre de dix pages pour mon patron et envoie-la par mail"]:
    verifier(P.style_hors_ligne(q) is None, f"« {q} » : pas pris pour un style à imiter", P.style_hors_ligne(q))

# 3. Les styles qui existent : listés, puis utilisables
for q in ["quels styles tu connais", "quels sont tes styles", "quelles façons de parler tu as", "quels styles sont disponibles"]:
    r = dit(q)
    verifier("majordome" in r and "naturelle" in r and "Denise" in r, f"« {q} » : la liste, sans assistant", r)
r = dit("passe en style naturel")
verifier(K.style() == "naturel", "« passe en style naturel » fonctionne toujours", (r, K.style()))
r = dit("redeviens majordome")
verifier(K.style() == "majordome", "« redeviens majordome » fonctionne toujours", (r, K.style()))

# 4. Le sens de l'humour : monter ne dit plus « plus discret »
dit("arrête les blagues")
verifier(K.niveau() == 0, "« arrête les blagues » → sérieux", K.niveau())
r = dit("sois plus drôle")
verifier(K.niveau() == 1 and "plus discret" not in r and "humour" in r, "de sérieux à « plus drôle » : un cran de plus, dit sans contresens", (r, K.niveau()))
r = dit("sois plus drôle")
verifier(K.niveau() == 2 and "mesuré" in r, "encore un cran : humour mesuré (inchangé)", (r, K.niveau()))
r = dit("moins d'humour")
verifier(K.niveau() == 1 and "plus discret" in r, "en descendant : « plus discret » (inchangé)", (r, K.niveau()))

# 5. « parle normalement » : vrai selon le mode nuit
V.forcer_nuit(False)
r = dit("parle normalement")
verifier("n'est pas activé" in r and "Mode nuit désactivé" not in r, "mode nuit éteint : pas d'annonce fausse", r)
V.forcer_nuit(True)
r = dit("parle normalement")
verifier("Mode nuit désactivé" in r and not V.mode_nuit(), "mode nuit allumé : il est bien désactivé (inchangé)", r)
V.forcer_nuit(True)
r = dit("désactive le mode nuit")
verifier("Mode nuit désactivé" in r, "« désactive le mode nuit » inchangé", r)
V.forcer_nuit(False)

print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
