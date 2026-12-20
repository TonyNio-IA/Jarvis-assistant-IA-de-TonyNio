# -*- coding: utf-8 -*-
"""2.17 (objectif 12) : « ouvre le document que j'ai utilisé hier », « mon dernier fichier », « mes fichiers récents ».
Historique de Windows FICTIF (dossier APPDATA provisoire, raccourcis vides datés) ; rien n'est ouvert (témoin)."""
import contextlib, datetime, io, os, shutil, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
base = tempfile.mkdtemp(prefix="essai_recents_")
recent = os.path.join(base, "Microsoft", "Windows", "Recent")
os.makedirs(recent)
maintenant = datetime.datetime.now()
hier = (maintenant - datetime.timedelta(days=1)).replace(hour=15)
avant = maintenant - datetime.timedelta(days=5)
for nom, quand in (("Budget fictif.xlsx", hier), ("Lettre fictive.docx", hier.replace(hour=10)),
                   ("Notes du jour.txt", maintenant - datetime.timedelta(minutes=5)), ("Facture exemple.pdf", avant),
                   ("Dossier perso", maintenant)):                           # un dossier : jamais proposé
    p = os.path.join(recent, nom + ".lnk")
    open(p, "wb").close()
    os.utime(p, (quand.timestamp(), quand.timestamp()))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
# Le bac isole le profil Windows à l'import. Lui fournir ensuite les données fictives.
os.environ["APPDATA"] = base
c = b.c
import jarvis_pilotage_windows as pw
OUVERTS = []
pw._ouvrir = OUVERTS.append
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def dit(p):
    del OUVERTS[:]
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()):
        r = c.commande_instantanee([p])
    return r or ""

def ouvert():
    return [os.path.basename(x)[:-4] for x in OUVERTS]

r = dit("ouvre mon dernier document")
verifier(ouvert() == ["Notes du jour.txt"] and "Notes du jour" in r, "« ouvre mon dernier document » → le plus récent", (OUVERTS, r))
r = dit("ouvre le document que j'ai utilisé hier")
verifier(not OUVERTS and "Hier" in r and "Budget fictif" in r and "Lettre fictive" in r and "Lequel" in r,
         "« … utilisé hier » (2 fichiers) → les nomme et demande lequel", r)
r = dit("rouvre le fichier Word d'hier")
verifier(ouvert() == ["Lettre fictive.docx"], "« rouvre le fichier Word d'hier » (inédite) → la lettre", (OUVERTS, r))
r = dit("ouvre mon dernier tableau Excel")
verifier(ouvert() == ["Budget fictif.xlsx"], "« ouvre mon dernier tableau Excel » (inédite) → le budget", (OUVERTS, r))
r = dit("quels sont mes fichiers récents")
verifier(not OUVERTS and "Notes du jour" in r and "Dossier perso" not in r, "« mes fichiers récents » → liste (sans dossier)", r)
r = dit("ouvre le pdf d'avant-hier")
verifier(not OUVERTS and "avant-hier" in r and "aucun" in r.lower(), "rien avant-hier → le dit honnêtement", r)
verifier(pw.commande_recents("supprime mon dernier fichier") is None, "« supprime mon dernier fichier » : pas pour ce module")
verifier(pw.commande_recents("ouvre mes documents") is None, "« ouvre mes documents » : le dossier, pas un fichier récent")
shutil.rmtree(recent)
r = dit("ouvre mon dernier document")
verifier(not OUVERTS and "aucun fichier récent" in r.lower(), "historique vide → le dit", r)
shutil.rmtree(base, ignore_errors=True)
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
