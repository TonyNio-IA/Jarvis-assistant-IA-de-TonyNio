# -*- coding: utf-8 -*-
"""2.23, lot 30 : demandes bien entendues mais pas comprises (284, 63). Phrases réécrites, bac à sable, rien ne s'ouvre."""
import contextlib, io, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_demandes223_b as B
ok = []
def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK   " if cond else "NON  ", nom, "" if cond else f"| {str(detail)[:300]}")
def dire(t):
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()): return str(c.commande_instantanee([t], annoncer=lambda *a, **k: None))
for q, dit in (("lance ton application de réglage", "ouvre les réglages"), ("lance Minecraft maintenant", "lance Minecraft"), ("ouvre VLC tout de suite", "ouvre VLC"), ("je veux connaître les informations sur mon PC", "quelle est la configuration de mon pc"),
               ("trouve des baskets sur Google le moins cher possible", "cherche des baskets le moins cher possible sur Google"), ("est-ce que tu es connecté à mon portable ?", "est-ce que tu peux te connecter à mon téléphone"),
               ("ouvre la page Uber Eats à la page pizza", "ouvre Uber Eats"), ("tu peux faire en sorte d'avoir une voix plus humaine", "ouvre les réglages voix et son"), ("essaye d'avoir une voix plus chaude", "ouvre les réglages voix et son"), ("appuie sur stop", "mets en pause")):
    r = B.repondre(q); v(r == ("phrase", dit), f"« {q} »", r); d = dire(q); v(d != "None", "   à la voix", d)
for q, mot in (("est-ce que je peux connecter mon compte Uber Eats avec toi ?", "ne relie pas de compte Uber Eats"), ("commande-moi", "Je ne passe pas de commande"), ("tu as mon accord", "rien à confirmer"), ("qu'est-ce que tu veux dire par là ?", "Redis"), ("mets-toi en 60 fps", "réacteur")):
    r = B.repondre(q); v(r and r[0] == "dire" and mot in r[1], f"« {q} »", r); d = dire(q); v(d != "None", "   à la voix", d)
r = B.repondre("va dans mon disque Sauvegarde"); v(r and r[0] == "ouvrir" and "Ce PC" in r[2] and "Sauvegarde" in r[2], "« va dans mon disque Sauvegarde »", r); v(B.repondre("va dans mon disque Sauvegarde", enfant=True) is None, "   pas en mode enfant")
r = B.repondre("ouvre Discord et va dans les paramètres"); v(r and r[0] == "puis" and r[1] == "ouvre Discord" and "Discord" in r[2], "réglages de Discord : pas ceux de Jarvis", r)
r = B.repondre("comment piloter ma télé sans freebox"); v(r and "Freebox" in r[1], "télé sans freebox : dit clairement (190)", r)
r = B.repondre("alors, est-ce que tu sais travailler sur Photoshop ?"); v(r and "Photoshop" in r[1], "travailler sur Photoshop", r)
r = B.repondre("Euh... affiche Discord au premier plan"); v(r == ("phrase", "mets Discord devant"), "au premier plan", r)
for q in ("ouvre Chrome et lance YouTube maintenant", "mets un rappel maintenant que j'y pense", "commande une pizza", "ouvre la page 3 du document", "va dans ma bibliothèque", "cherche des baskets", "mets la voix de femme", "ok", "oui", "appuie sur Suivant", "que veut dire procrastiner", "va sur le disque de Stromae"):
    r = B.repondre(q); v(r is None, f"« {q} » : laissé", r)
print(f"\n{sum(ok)}/{len(ok)}"); sys.stdout.flush(); os._exit(0 if all(ok) else 1)
