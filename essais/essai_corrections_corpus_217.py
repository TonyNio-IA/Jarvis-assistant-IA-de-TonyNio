# -*- coding: utf-8 -*-
"""2.17 (objectif 20) : défauts révélés par le corpus indépendant, vérifiés ici avec D'AUTRES phrases que celles du corpus
(qui reste réservé à la mesure). Bac à sable : rien n'est fait sur le PC (touches, ouvertures et luminosité remplacées)."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_reglages as R, jarvis_pratique as Pr, jarvis_pilotage_windows as pw
TOUCHES, REGLAGES, LUM = [], [], []
c._touche = TOUCHES.append
import jarvis_demandes
jarvis_demandes._ouvrir_reglages = lambda: REGLAGES.append(1) or True
R.luminosite = lambda: (50, 1)
R.regler_luminosite = lambda v: LUM.append(v) or True
pw._ouvrir = lambda x: None
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def dit(p):
    del TOUCHES[:], REGLAGES[:], LUM[:]
    c._attente = None
    c.DERNIER_MODULE["nom"] = ""
    with contextlib.redirect_stdout(io.StringIO()):
        return c.commande_instantanee([p]) or ""

r = dit("lance le panneau de configuration")
verifier(not REGLAGES and "panneau de configuration" in r, "« lance le panneau de configuration » : Windows, pas les réglages de Jarvis", (REGLAGES, r))
r = dit("ouvre le panneau de contrôle")
verifier(not REGLAGES and "panneau de configuration" in r, "« ouvre le panneau de contrôle » : Windows", (REGLAGES, r))
r = dit("ouvre ton panneau")
verifier(REGLAGES, "« ouvre ton panneau » : toujours les réglages de Jarvis", r)
r = dit("mets le morceau d'après")
verifier(TOUCHES == [0xB0] and "Suivant" in r, "« mets le morceau d'après » : piste suivante (pas une recherche YouTube)", (TOUCHES, r))
r = dit("remets la chanson d'avant")
verifier(TOUCHES == [0xB1] and "Précédent" in r, "« remets la chanson d'avant » : piste précédente", (TOUCHES, r))
r = dit("ça m'éblouit")
verifier(LUM == [35], "« ça m'éblouit » : luminosité baissée", (LUM, r))
r = dit("l'image est trop sombre")
verifier(LUM == [65], "« l'image est trop sombre » : luminosité montée", (LUM, r))
for p, sens in (("reviens 20 secondes en arrière", "recule de 20"), ("va une minute en avant dans la vidéo", "avance d")):
    t = p
    with contextlib.redirect_stdout(io.StringIO()):
        Pr._fenetre_active = lambda: "Film - Lecteur multimédia"
        r = dit(p)
    verifier(("je recule" in r.lower() or "j'avance" in r.lower()) and sens.split()[0][:5] in r.lower(), f"« {p} »", r)
r = dit("téléphone à ma belle-sœur")
verifier("pas passer d'appel" in r, "« téléphone à ma belle-sœur » : œ compris", r)
r = dit("rétrécis les caractères")
verifier("Taille du texte" in r and "gauche" in r, "« rétrécis les caractères » : taille du texte, vers la gauche", r)
verifier("fais glisser" not in r and "clique" not in r, "réponse sans impératif (pas de mélange tu / vous)", r)
import jarvis_systeme
jarvis_systeme.mesures["temp"] = None
for p in ("à combien chauffe mon processeur", "le CPU est à combien de degrés"):
    verifier("ne me donne pas cette température" in (pw.commande(p) or ""), f"« {p} » sans mesure : limite dite")
jarvis_systeme.mesures["temp"] = 61.0
r = pw.commande("à combien chauffe mon processeur") or ""
verifier("61 degrés" in r and "puce graphique" in r, "avec la mesure de la puce graphique : la vraie valeur", r)
for p in ("il fait chaud dans le salon", "allume le chauffage", "quelle température fait-il dehors", "mon ordinateur chauffe",
          "surveille la température du PC"):
    verifier(pw.commande(p) is None, f"« {p} » : pas la température du processeur")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
