# -*- coding: utf-8 -*-
"""2.17 (défaut du parc P4, audit de Codex) : des écritures en mémoire répétées pour une phrase mêlant un verbe de
lancement et une heure.
1. « rappelle-toi / n'oublie pas / souviens-toi DE + infinitif » est une chose à faire : rappel, rien en mémoire.
   « … QUE + fait » reste un souvenir.
2. Quand personne n'a demandé de retenir, l'assistant n'écrit qu'un souvenir par réponse, et jamais une variante
   d'un souvenir déjà là ; une demande explicite n'est pas bridée.
3. Le souvenir lui-même n'est plus écrit dans le journal ; les anciens journaux sont filtrés à l'export.
Bac à sable, mémoire et rappels provisoires, données fictives."""
import contextlib, io, os, sys, time
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
    import jarvis_commandes as c
    import jarvis_memoire as mem
    import jarvis_rapports as rap
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))
def rappels():
    return sorted(str(r.get("message")) for r in c._lire_rappels())
def dire(q):
    with contextlib.redirect_stdout(io.StringIO()):
        o, r, e = b.essayer(q)
    return str(r or ""), [str(x) for x in e]

verifier(list(mem.faits()) == [] and rappels() == [], "départ : mémoire et rappels fictifs vides", (list(mem.faits()), rappels()))
print("1. Une chose à faire n'est pas un souvenir")
for q, mot in (("rappelle-toi de lancer la machine à 10 heures", "machine"), ("n'oublie pas de lancer le four à 18 heures", "four"),
               ("rappelle-toi de sortir le plat dans 20 minutes", "plat"), ("n'oublie pas de me réveiller à 7 heures", None),
               ("retiens de lancer le jeu à 20 heures", "jeu"), ("souviens-toi d'arroser les plantes à 9 heures", "plantes")):
    fa, ra = list(mem.faits()), rappels()
    r, e = dire(q)
    nouveaux = [x for x in rappels() if x not in ra]
    verifier(list(mem.faits()) == fa and len(nouveaux) == 1 and (mot is None or mot in nouveaux[0]) and not e,
             f"« {q} » : un rappel, rien en mémoire", (r, nouveaux, list(mem.faits())))
fa, ra = list(mem.faits()), rappels()
r, e = dire("rappelle-toi de lancer la machine à 10 heures")
verifier(list(mem.faits()) == fa, "la même phrase redite : toujours rien en mémoire", (r, list(mem.faits())))
print("2. Un fait reste un souvenir")
for q, mot in (("rappelle-toi que mon chat s'appelle Fictif", "Fictif"), ("n'oublie pas que le rendez-vous fictif est à 10 heures", "rendez-vous"),
               ("retiens que je lance la radio fictive tous les matins", "radio"), ("retiens : la voiture fictive est bleue", "bleue")):
    ra = rappels()
    r, e = dire(q)
    verifier(any(mot in f for f in mem.faits()) and rappels() == ra, f"« {q} » : souvenir, aucun rappel", (r, list(mem.faits())))
ra, fa = rappels(), list(mem.faits())
r, e = dire("rappelle-moi à 11 heures de lancer la lessive")
verifier(list(mem.faits()) == fa and len(rappels()) == len(ra) + 1, "« rappelle-moi à 11 heures de … » : rappel, comme avant", r)

print("3. L'assistant qui retient de lui-même")
def balises(demande, reponse):
    rap._derniere_demande.update(texte=demande, t=time.time())
    avant = list(mem.faits())
    with contextlib.redirect_stdout(io.StringIO()) as s:
        dit = mem.appliquer_balises(reponse)
    return dit, [f for f in mem.faits() if f not in avant], s.getvalue()
dit, plus, journal = balises("mets la radio fictive", "D'accord.\nRETENIR: J'écoute la radio fictive le matin")
verifier(plus == ["J'écoute la radio fictive le matin"] and dit == "D'accord.", "un souvenir spontané nouveau est retenu", (dit, plus))
verifier("radio" not in journal and "retenu" in journal, "le journal dit qu'une information est retenue, sans la citer", journal)
for variante in ("J'écoute radio fictive chaque matin", "Le matin j'écoute la radio fictive", "J'écoute la radio fictive le matin."):
    dit, plus, journal = balises("mets la radio fictive", "Bien.\nRETENIR: " + variante)
    verifier(plus == [] and dit == "Bien.", f"variante « {variante} » : rien de plus en mémoire", plus)
dit, plus, journal = balises("raconte-moi ta journée", "Voilà.\nRETENIR: Mon voisin fictif s'appelle Dominique\nRETENIR: Ma tortue fictive s'appelle Olive\nRETENIR: Mon vélo fictif est rouge")
verifier(len(plus) == 1 and dit == "Voilà.", "trois lignes spontanées dans une réponse : une seule est retenue", plus)
dit, plus, journal = balises("retiens que ma tortue fictive s'appelle Olive et que mon vélo fictif est rouge",
                             "C'est noté.\nRETENIR: Ma tortue fictive s'appelle Olive\nRETENIR: Mon vélo fictif est rouge")
verifier(len(plus) == 2, "demande explicite de retenir deux choses : les deux sont retenues", plus)
dit, plus, journal = balises("retiens que mon vélo fictif est vert maintenant", "D'accord.\nRETENIR: Mon vélo fictif est vert")
verifier(plus == ["Mon vélo fictif est vert"], "demande explicite proche d'un ancien souvenir : retenue quand même", plus)
dit, plus, journal = balises("oublie mon vélo", "C'est oublié.\nOUBLIER: Mon vélo fictif est vert")
verifier("vélo" not in journal and "oublié" in journal, "un oubli est journalisé sans citer le souvenir", journal)

print("4. Export des anciens journaux")
anciennes = ["12:00:01 Mémoire : retenu : Mon chien fictif s'appelle Rex", "Mémoire : oublié : le code fictif du portail",
             "Mémoire : retenu : une information.", "Mémoire : oublié : (rien ne correspondait)", "JARVIS : Il est 10 heures."]
rap._dernieres_lignes_log = lambda n=50: list(anciennes)
sortie = rap.journal_pour_rapport(5)
verifier(not any("Rex" in l or "portail" in l for l in sortie), "ancien journal : le souvenir ne part pas dans le rapport", sortie)
verifier(sortie[2] == anciennes[2] and sortie[3] == anciennes[3] and sortie[4] == anciennes[4], "les lignes sans souvenir sont intactes", sortie)
verifier("Rex" not in rap.anonymiser("Mémoire : retenu : Mon chien fictif s'appelle Rex"), "anonymiser retire aussi le souvenir")
from unittest.mock import patch
for reussi in (False, True):
    with patch.object(mem, "_invite", return_value=False), patch.object(mem, "_retenir_demande", return_value=True), patch.object(mem, "retenir", return_value=reussi):
        bilan = {}
        mem.appliquer_balises("RETENIR: Mon stylo fictif est vert", bilan=bilan)
        verifier(bool(bilan.get("retenu")) == reussi, "confirmation conforme à l’écriture", bilan)
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
