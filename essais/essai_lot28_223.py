# -*- coding: utf-8 -*-
"""2.23, lot 28 : demandes que Jarvis renvoyait à une IA (19, 22), impératifs en « vous » (69). Bac à sable, rien ne s'ouvre."""
import contextlib, io, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_demandes223_b as B, jarvis_vouvoyer as V
ok = []
def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK   " if cond else "NON  ", nom, "" if cond else f"| {str(detail)[:300]}")
def dire(t):
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()): return str(c.commande_instantanee([t], annoncer=lambda *a, **k: None))
def forme(t): return B.repondre(t)
for q in ("fais-moi réviser les tables de multiplication", "interroge-moi sur les tables", "je veux réviser mes tables"):
    r = dire(q); v("Combien font" in r, f"« {q} »", r)
for i in range(5):
    a, b = B._tables["a"], B._tables["b"]; r = dire(str(a * b) if i != 2 else "je ne sais pas")
    v(("Bravo" in r) == (i != 2) and (("4 sur 5" in r) if i == 4 else "Combien font" in r), f"question {i + 1}", r)
r = dire("56"); v("Bravo" not in r and "fois" not in r, "après la fin, un nombre seul n'est plus une réponse", r)
dire("fais-moi réviser les tables"); r = dire("quelle heure est-il"); v("il est " in r.lower() and "fois" not in r, "une autre demande pendant la révision est faite", r)
r = dire("arrête"); v("On s'arrête" in r, "« arrête » : la révision s'arrête", r)
r = forme("fais-moi réviser la table de 7"); v(r and "7 fois" in r[1], "une seule table", r); B._tables["fin"] = 0.0
for q, dit in (("donne-moi la météo pour la semaine prochaine", ("phrase", "météo de la semaine")), ("crée un document texte appelé recette", ("phrase", "crée un fichier texte appelé recette")), ("reprends ta couleur normale", ("phrase", "remets ta couleur d'origine")),
               ("remets la taille normale du texte", ("phrase", "remets le texte de windows à la taille normale")), ("fais-moi le résumé du matin", ("phrase", "fais mon point du jour")), ("mets-moi la 3 sur ma télé", ("phrase", "mets la chaîne 3")),
               ("tu utilises quoi comme modèle ?", ("phrase", "quel modèle d'ia utilises-tu")), ("remets-moi sur ma page youtube", ("phrase", "va sur youtube"))):
    v(forme(q) == dit, f"« {q} »", forme(q))
v(forme("quels sont mes périphériques") == ("phrase", "quels sont les périphériques branchés") and forme("quels sont les périphériques branchés") is None, "périphériques : la vraie liste, déjà connue de Jarvis")
for q, mot in (("enlève le vpn", "network-vpn"),):
    r = forme(q); v(r and r[0] == "ouvrir" and mot in r[1], f"« {q} »", r); v(B.repondre(q, enfant=True) is None and B.repondre(q, invite=True) is None, "   ni enfant ni invité")
for q, mot in (("mets-le en veille", "l'écran"), ("mais je n'ai pas Claude", "branche Gemini"), ("tu me vois ?", "ne te vois pas"), ("comment faire", "quoi"), ("d'où vient le widget en bas à droite de mon écran ?", "réacteur"), ("active le bouton", "Quel bouton"), ("bouge ma souris vers la gauche", "souris")):
    r = forme(q); v(r and r[0] == "dire" and mot in r[1], f"« {q} »", r); d = dire(q); v(d != "None", "   à la voix", d)
for q in ("quelle est la météo demain", "météo de la semaine", "crée un fichier texte appelé recette", "comment faire une mayonnaise", "comment on fait un gâteau", "active le bouton marche de la box", "montre-moi la terre de feu", "je suis passé à la table de 7", "mets la 3 dans la liste", "c'est quoi un cercle", "retire le vpn de ma liste de courses", "tu me vois comment dans dix ans", "c'est quoi le truc avec les impôts", "fais un résumé du matin d'hier"):
    v(forme(q) is None, f"« {q} » : laissé", forme(q))
for x, y in (("Relie d'abord ton compte.", "Reliez d'abord votre compte."), ("Éloigne-toi un peu.", "Éloignez-vous un peu."), ("Dis : « Jarvis, redémarre la box » (je te demanderai de confirmer).", "Dites : « Jarvis, redémarre la box » (je vous demanderai de confirmer).")):
    v(V.vouvoyer(x) == y, f"vous : {x}", V.vouvoyer(x))
print(f"\n{sum(ok)}/{len(ok)}"); sys.stdout.flush(); os._exit(0 if all(ok) else 1)
