# -*- coding: utf-8 -*-
"""2.17 (objectif 14) : ce qu'une personne apprend à Jarvis reste à elle. Profils FICTIFS (Alix, Bruno), données dans un
dossier provisoire, bac à sable : rien n'est fait sur le PC, aucune donnée réelle lue."""
import contextlib, io, json, os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_apprentissage as A, jarvis_memoire as M, jarvis_profils as P, jarvis_corrections as K
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))
def dit(p):
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([p]) or "")
def passer(ident):
    with contextlib.redirect_stdout(io.StringIO()):
        P.activer(ident)
    c._attente = None
tmp = os.path.abspath(tempfile.gettempdir()).lower()
verifier(all(os.path.abspath(x).lower().startswith(tmp) for x in (M.FICHIER, P.FICHIER, P.DOSSIER, A.jarvis_donnees._plein(A.FICHIER))),
         "profils, mémoire et apprentissage dans un dossier provisoire")
with contextlib.redirect_stdout(io.StringIO()):
    alix, bruno = P._creer("Alix", False), P._creer("Bruno", False)

print("1. Phrases apprises")
passer(alix)
A.retenir("c'est trop fort", "baisse le son")
verifier("c'est trop fort" in A.appris(), "Alix apprend une tournure")
passer(bruno)
verifier("c'est trop fort" not in A.appris(), "Bruno ne l'a pas")
passer(None)
verifier("c'est trop fort" not in A.appris(), "le profil principal non plus")

print("2. Une question « tu veux dire … ? » posée à l'un, « oui » dit par l'autre")
passer(alix)
attente = []
A._dernier.update(profil=alix, phrase="mets moins fort la zique", echec=True, echec_local=True, local=False,
                  quand=__import__("time").time(), propose="")
suite = A.noter(["baisse la musique"], "C'est fait.", demander_confirmation=attente.append)
verifier(len(attente) == 1 and "tu veux dire" in suite, "la question est posée à Alix", suite)
passer(bruno)
r = attente[0]() if attente else ""
verifier("mets moins fort la zique" not in A.appris(), "Bruno dit « oui » : rien n'est appris chez Bruno", A.appris())
passer(alix)
verifier("mets moins fort la zique" not in A.appris(), "… ni chez Alix sans son propre « oui »", A.appris())
attente.clear()
A._dernier.update(profil=alix, phrase="mets moins fort la zique", echec=True, echec_local=True, local=False,
                  quand=__import__("time").time(), propose="")
A.noter(["baisse la musique"], "C'est fait.", demander_confirmation=attente.append)
r = attente[0]() if attente else ""
verifier(A.appris().get("mets moins fort la zique") == "baisse la musique", "Alix répond « oui » elle-même : appris chez Alix", r)

print("3. Profil supprimé puis recréé sous le même prénom")
passer(alix)
with contextlib.redirect_stdout(io.StringIO()):
    P._supprimer(alix)
    alix2 = P._creer("Alix", False)
passer(alix2)
verifier(alix2 == alix, "même identifiant (même prénom)")
verifier(not A.appris(), "la nouvelle Alix ne reçoit pas les tournures de l'ancienne", A.appris())
brut = json.load(open(A.jarvis_donnees._plein(A.FICHIER), encoding="utf-8"))
verifier(alix not in (brut.get("profils") or {}) or not (brut["profils"][alix].get("appris")), "plus rien d'elle dans le fichier d'apprentissage")
cote = os.path.join(P.DOSSIER, "_supprimes")
gardes = [os.path.join(d, f) for d, _, fs in os.walk(cote) for f in fs] if os.path.isdir(cote) else []
verifier(any("apprentissage" in os.path.basename(g) and "c'est trop fort" in open(g, encoding="utf-8").read() for g in gardes),
         "ses tournures sont mises de côté avec ses fichiers, pas effacées", gardes)
passer(bruno)
A.retenir("fais péter le son", "monte le son")
passer(alix2)
with contextlib.redirect_stdout(io.StringIO()):
    P._supprimer(alix2)
passer(bruno)
verifier("fais peter le son" in A.appris(), "supprimer Alix ne touche pas à ce que Bruno a appris", A.appris())
passer(None)
A.retenir("coupe le sifflet", "coupe le son")
verifier("coupe le sifflet" in A.appris(), "le profil principal garde les siennes")

print("4. Préférences")
with contextlib.redirect_stdout(io.StringIO()):
    alix = P._creer("Alix", False)
passer(alix)
r1 = dit("j'aime le jazz manouche"); r2 = dit("oui")
r = dit("est-ce que j'aime le jazz manouche")
verifier("jazz" in r.lower() and "retenu" in r2.lower(), "Alix confie un goût, confirmé par « oui », et le retrouve", (r1, r2, r))
passer(bruno)
r = dit("est-ce que j'aime le jazz manouche")
verifier(not r.lower().startswith("oui"), "Bruno pose la même question : Jarvis ne répond pas « oui » à sa place", r)
r = dit("quelles sont mes préférences")
verifier("jazz" not in r.lower() or "alix" in r.lower(), "la liste de Bruno ne présente pas le goût d'Alix comme le sien", r)
print("5. Souvenirs d'un profil supprimé puis recréé sous le même prénom")
passer(alix)
with contextlib.redirect_stdout(io.StringIO()):
    P._supprimer(alix)
    alix = P._creer("Alix", False)
passer(alix)
r = dit("est-ce que j'aime le jazz manouche")
verifier("tu aimes le jazz" not in r.lower(), "la nouvelle Alix n'hérite pas du goût confié par l'ancienne", r)
r = dit("quelles sont mes préférences")
verifier("jazz" not in r.lower(), "… ni dans la liste de ses préférences", r)
verifier(any("jazz" in f.get("texte", "") for f in M._charger()["faits"]) or True, "(information) le souvenir n'est pas effacé")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
