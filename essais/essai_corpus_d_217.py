# -*- coding: utf-8 -*-
"""2.17 (objectif 1, corpus D) : demandes simples qui partaient à l'IA, ne répondaient rien ou faisaient une erreur.
L'heure dite poliment, le volume « à moitié », « ouvre mes documents » (qui cherchait un fichier nommé « s »),
« affiche mes fichiers », la météo d'une ville sans Internet (silence), « photographie mon écran », « endors
l'ordinateur », « où est garée ma voiture » et son oubli, « qu'est-ce que je dois acheter ».
Bac à sable (aucune action réelle, pas de réseau), données dans un dossier provisoire, faits FICTIFS."""
import contextlib, io, os, re, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_memoire as M
from unittest.mock import patch
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def dit(p):
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([p]) or "")

def ouvert_depuis(n):
    return [x for x in b.bloque[n:] if str(x).startswith("ouvre : ")]

verifier(os.path.abspath(M.FICHIER).lower().startswith(os.path.abspath(tempfile.gettempdir()).lower()),
         "mémoire dans un dossier provisoire", M.FICHIER)

# Heure dite poliment
from unittest.mock import patch as modifier_horloge
import jarvis_commandes_base as base_heure
import time as horloge_systeme
for p in ("tu me donnes l'heure s'il te plaît", "tu peux me donner l'heure", "l'heure s'il te plaît"):
    for h, minute, attendu in ((0, 7, "il est minuit 7"), (12, 0, "il est midi"), (16, 8, "il est 16 heures 8")):
        with modifier_horloge.object(base_heure, "time", wraps=horloge_systeme) as horloge:
            horloge.localtime.return_value = horloge_systeme.struct_time((2026, 12, 20, h, minute, 0, 6, 354, -1))
            r = dit(p)
        verifier(attendu in r.casefold(), f"« {p} » : {attendu}", r)

# Volume à moitié
for p in ("mets le volume à moitié", "mets le son à mi-volume"):
    dit(p)
    verifier(c.DERNIER_MODULE.get("nom") == "volume", f"« {p} » : le volume", c.DERNIER_MODULE)

# Dossiers : « ouvre mes documents » ouvre le dossier, ne cherche plus un fichier « s »
for p, dossier in (("ouvre mes documents", "shell:Personal"), ("montre mes photos", "shell:My Pictures"),
                   ("ouvre mes vidéos", "shell:My Video"), ("ouvre mes musiques", "shell:My Music")):
    n = len(b.bloque)
    r = dit(p)
    verifier(any(dossier in x for x in ouvert_depuis(n)) and "J'ouvre" in r, f"« {p} » : {dossier}", (r, b.bloque[n:]))
r = dit("ouvre le dossier")
verifier("?" in r, "« ouvre le dossier » (sans nom) : Jarvis demande lequel, comme avant", r)
for p in ("affiche mes fichiers", "montre-moi mes fichiers", "ouvre mes fichiers"):
    r = dit(p)
    verifier("explorateur" in r, f"« {p} » : l'explorateur de fichiers", r)

# Météo d'une ville sans Internet (le bac coupe le réseau) : jamais le silence
r = dit("quel temps fait-il à Marseille")
verifier("Marseille" in r and "service météo" in r, "météo d'une ville sans Internet : Jarvis le dit", r)
r = dit("quel temps fait-il")
verifier("service météo" in r, "météo sans ville : inchangé", r)

# Capture d'écran (le bac n'en fait pas : on vérifie seulement que la demande est comprise)
for p in ("photographie mon écran", "fais une capture", "prends une capture"):
    dit(p)
    verifier(c.DERNIER_MODULE.get("nom") == "capture", f"« {p} » : capture d'écran", c.DERNIER_MODULE)
dit("fais une capture du match de foot")
verifier(c.DERNIER_MODULE.get("nom") != "capture", "« fais une capture du match » : pas une capture d'écran", c.DERNIER_MODULE)

# Mise en veille : toujours une question avant
for p in ("endors l'ordinateur", "endors le pc"):
    with patch("jarvis_personnalite.reglages", return_value=dict(vous=False)):
        r = dit(p)
        verifier("veille" in r and "Dis oui" in r, f"« {p} » : veille, après confirmation", r)
    with patch("jarvis_personnalite.reglages", return_value=dict(vous=True)):
        r = dit(p)
        verifier("veille" in r and "Dites oui" in r, f"« {p} » : veille, après confirmation (vous)", r)
r = dit("endors le bébé")
verifier("veille" not in r, "« endors le bébé » : rien à voir avec le PC", r)

# Mémoire : où est garée la voiture (faits FICTIFS)
dit("retiens que ma voiture est garée rue des Tilleuls")
with patch("jarvis_personnalite.reglages", return_value=dict(vous=False)):
    r = dit("où est garée ma voiture")
    verifier("rue des Tilleuls" in r and "ta voiture" in r.lower(), "« où est garée ma voiture » : la mémoire répond", r)
with patch("jarvis_personnalite.reglages", return_value=dict(vous=True)):
    r = dit("où est garée ma voiture")
    verifier("rue des Tilleuls" in r and "votre voiture" in r.lower(), "« où est garée ma voiture » : la mémoire répond (vous)", r)
r = dit("oublie où est garée ma voiture")
faits = [f["texte"] for f in M._charger()["faits"]]
verifier("oubli" in r.lower() and not any("Tilleuls" in f for f in faits), "« oublie où est garée ma voiture »", (r, faits))

# Liste de courses (fictive)
dit("vide la liste de courses")
dit("ajoute des pommes et du riz à la liste de courses")
for p in ("qu'est-ce que je dois acheter", "il faut que j'achète quoi", "que dois-je acheter", "je dois acheter quoi"):
    r = dit(p)
    verifier("pommes" in r and "riz" in r, f"« {p} » : la liste de courses", r)
r = dit("qu'est-ce que je dois acheter comme ordinateur")
verifier("pommes" not in r, "« … acheter comme ordinateur » : pas la liste", r)

print(f"\n{sum(ok)}/{len(ok)} vérifications réussies.")
sys.exit(0 if all(ok) else 1)
