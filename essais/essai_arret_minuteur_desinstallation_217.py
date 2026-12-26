# -*- coding: utf-8 -*-
"""2.17 (défauts du parc, audit de Codex) :
1. « désactive le minuteur de 15 heures » ne CRÉE plus de minuteur ; arrêter un minuteur vise une seule cible exacte,
   sinon Jarvis demande laquelle sans rien écrire ; négation, aide, durée seule, rappel à créer : aucun minuteur perdu ;
   même décision sur la tablette ; les rappels ordinaires ne sont jamais touchés.
2. « désinstalle Firefox » ne renvoie plus à la désinstallation de Jarvis ; rien n'est jamais désinstallé à la voix.
Chemins complets dans le bac à sable, état relu dans les fichiers provisoires. Données fictives."""
import contextlib, io, os, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
    import jarvis_commandes as c
    import jarvis_tablette as tab
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def etat():
    return sorted((r.get("nom") or "-") + "|" + str(r.get("message", ""))[:30] for r in c._lire_rappels() if r.get("quand", 0) > time.time())
def minuteurs():
    return sorted(e.split("|")[0] for e in etat() if e.split("|")[1].startswith("Le minuteur"))
def dire(q):
    with contextlib.redirect_stdout(io.StringIO()):
        o, r, e = b.essayer(q)
    return str(r or ""), [str(x) for x in e]
def sans_changement(q, nom, attendu_dans=None):
    avant = etat()
    r, e = dire(q)
    verifier(etat() == avant and not e and (attendu_dans is None or attendu_dans.lower() in r.lower()), nom, (q, r, e, etat()))
    return r

verifier(os.path.abspath(c.FICHIER_RAPPELS if os.path.isabs(c.FICHIER_RAPPELS) else c.jarvis_config.chemin(c.FICHIER_RAPPELS)).lower()
         .startswith(os.path.abspath(tempfile.gettempdir()).lower()), "rappels dans le dossier provisoire")
print("1. Minuteurs sur le PC")
sans_changement("désactive le minuteur de 15 heures", "aucun minuteur : « désactive le minuteur de 15 heures » n'en crée pas", "aucun minuteur")
verifier(etat() == [], "toujours aucun rappel ni minuteur")
dire("mets un minuteur pâtes de 10 minutes"); dire("mets un minuteur riz de 20 minutes"); dire("rappelle-moi dans 30 minutes d'appeler le garage")
verifier(minuteurs() == ["pâtes", "riz"] and len(etat()) == 3, "départ : deux minuteurs nommés et un rappel ordinaire", etat())
sans_changement("annule le minuteur", "deux minuteurs, aucun nommé : Jarvis demande lequel, rien n'est écrit", "quel minuteur")
sans_changement("arrête le minuteur de 10 minutes", "une durée seule ne désigne pas un minuteur : question, rien n'est écrit", "quel minuteur")
sans_changement("désactive le minuteur de 15 heures", "durée inconnue : rien n'est créé ni annulé")
sans_changement("désactive le minuteur du four", "nom inconnu : rien n'est annulé", "quel minuteur")
sans_changement("n'annule pas le minuteur des pâtes", "négation : rien n'est annulé")
sans_changement("ne supprime pas le minuteur", "négation sans nom : rien n'est annulé")
sans_changement("surtout pas, laisse le minuteur du riz", "refus : rien n'est annulé")
sans_changement("comment annuler un minuteur", "demande d'aide : explication, rien n'est annulé", "annule le minuteur")
sans_changement("je voulais annuler le minuteur des pâtes hier", "récit : rien n'est annulé")
r, e = dire("rappelle-moi dans 10 minutes de désactiver le minuteur du riz")
verifier(minuteurs() == ["pâtes", "riz"] and len(etat()) == 4 and not e and any(x.startswith("-|Rappel : désactiver") for x in etat()),
         "« rappelle-moi dans 10 minutes de désactiver le minuteur du riz » : un rappel est créé, le minuteur riz reste", (r, etat()))
r, e = dire("annule le minuteur des pâtes")
verifier(minuteurs() == ["riz"] and len(etat()) == 3, "« annule le minuteur des pâtes » : lui seul est annulé", (r, etat()))
r, e = dire("annule le minuteur du riz s'il te plaît")
verifier(minuteurs() == [] and len(etat()) == 2, "formule de politesse : le minuteur riz est annulé, les rappels restent", (r, etat()))
dire("mets un minuteur de 5 minutes")
r, e = dire("annule le minuteur")
verifier(len(etat()) == 2 and not any("minuteur de 5" in x.lower() for x in etat()), "un seul minuteur sans nom : « annule le minuteur » l'annule", (r, etat()))
dire("mets un minuteur four de 5 minutes"); dire("mets un minuteur de 3 minutes")
r, e = dire("annule tous les minuteurs")
verifier(len(etat()) == 2 and all("rappel" in x.lower() for x in etat()), "« annule tous les minuteurs » : les 2 minuteurs partent, les 2 rappels restent", (r, etat()))
r, e = dire("mets un minuteur de 10 minutes")
verifier(len(etat()) == 3, "créer un minuteur marche toujours", (r, etat()))

print("2. Même décision sur la tablette")
T = "tablette-fictive"
def tm():
    return sorted(m.get("nom") or "-" for m in tab._lire_minuteurs().get(T, []) if m["fin"] > time.time())
def td(q):
    with contextlib.redirect_stdout(io.StringIO()):
        return str(tab._minuteur(q, T) or "")
verifier("aucun" in td("désactive le minuteur de 15 heures").lower() and tm() == [], "tablette : aucun minuteur créé par « désactive le minuteur de 15 heures »", tm())
td("minuteur pâtes 10 minutes"); td("minuteur riz 20 minutes")
verifier(tm() == ["pâtes", "riz"], "tablette : deux minuteurs nommés", tm())
for q, nom in (("annule le minuteur", "aucun nommé : question"), ("arrête le minuteur de 10 minutes", "durée seule : question"),
               ("n'annule pas le minuteur des pâtes", "négation"), ("comment annuler un minuteur", "aide"),
               ("rappelle-moi dans 10 minutes de désactiver le minuteur du riz", "rappel à créer")):
    r = td(q)
    verifier({"pâtes", "riz"} <= set(tm()), f"tablette, {nom} : aucun minuteur perdu", (q, r, tm()))
r = td("annule le minuteur des pâtes")
verifier("pâtes" not in tm() and "riz" in tm(), "tablette : « annule le minuteur des pâtes » n'annule que lui", (r, tm()))
verifier(minuteurs() != [] or len(etat()) == 3, "les minuteurs du PC n'ont pas bougé pendant les essais de la tablette", etat())

print("3. Désinstallation")
JARVIS = "pour me désinstaller"
for q in ("désinstalle Firefox", "comment désinstaller Firefox", "désinstalle les programmes inutiles", "jarvis désinstalle le navigateur",
          "je voudrais désinstaller Steam"):
    r, e = dire(q)
    verifier(JARVIS not in r.lower() and ("rien désinstallé" in r or "rien retiré" in r) and all("winget list" in str(x) for x in e), f"« {q} » : autre application, pas la désinstallation de Jarvis, aucun effet", (r, e))
for q in ("comment te désinstaller", "désinstalle Jarvis", "je veux désinstaller jarvis", "désinstalle-toi", "comment supprimer jarvis"):
    r, e = dire(q)
    verifier(JARVIS in r.lower() and not e, f"« {q} » : explication pour Jarvis, aucun effet", (r, e))
for q in ("ne désinstalle pas Firefox", "il m'a dit de désinstaller Chrome", "surtout ne te désinstalle pas",
          "hier j'ai désinstallé Firefox", "merci de ne rien désinstaller"):
    r, e = dire(q)
    verifier(not e and "rien désinstallé" not in r and "paramètres de windows" not in r.lower(), f"« {q} » : ni conseil de désinstallation ni effet", (r, e))
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
