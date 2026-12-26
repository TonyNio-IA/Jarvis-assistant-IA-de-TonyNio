# -*- coding: utf-8 -*-
"""2.23, lot 17 : mails dits naturellement (n° 137, 138, 226, 227), chaînes (n° 189, 191), oui / non (n° 62, 202, 277), site par son adresse (n° 178).
Contacts, adresses et chaînes inventés ou publics. Rien n'est envoyé : ni mail, ni ordre à une télé."""
import contextlib, io, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_mails as M, jarvis_mails_suite as S, jarvis_tele as TV, jarvis_config
ok = []
def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK   " if cond else "NON  ", nom, "" if cond else f"| {str(detail)[:300]}")
def dire(t):
    with contextlib.redirect_stdout(io.StringIO()): return str(c.commande_instantanee([t], annoncer=lambda *a, **k: None))
partis = []
M.envoyer = lambda adresse, nom, sujet, corps: partis.append((adresse, sujet, corps)) or f"C'est envoyé à {nom}."
M._contacts.update(quand=10 ** 12, liste=[("Marie Dupont", "marie.dupont@exemple.fr", 12), ("Maman", "maman@exemple.fr", 9), ("Paul Durand", "paul.durand@exemple.fr", 3), ("Paul Martin", "paul.martin@exemple.fr", 3), ("Luc Petit", "luc.petit@exemple.fr", 5)])
def corps(): return partis[-1][2] if partis else ""
# A) adapter les mots
for q, t, vous, a in [("ma soeur", "Je l'aime.", False, "Je t'aime."), ("Marie", "Est-ce qu'elle vient samedi ?", False, "Est-ce que tu viens samedi ?"), ("Marie", "Est-ce qu'elle vient samedi ?", True, "Est-ce que vous venez samedi ?"), ("papa", "Est-ce qu'il a son billet ?", False, "Est-ce que tu as ton billet ?"),
                      ("maman", "Son colis est arrivé.", False, "Ton colis est arrivé."), ("maman", "Je lui apporte ses clés.", False, "Je t'apporte tes clés."), ("Luc", "Il doit apporter son chargeur.", False, "Tu dois apporter ton chargeur."), ("maman", "Je la rappelle demain.", False, "Je te rappelle demain."),
                      ("Luc", "Il pleut à Lyon.", False, "Il pleut à Lyon."), ("Luc", "Il y a du monde.", False, "Il y a du monde."), ("Luc", "Il fait froid.", False, "Il fait froid."), ("Luc", "Il est midi.", False, "Il est midi."), ("Luc", "Il reste du pain.", False, "Il reste du pain."), ("maman", "Mon frère est malade, il vient demain.", False, "Mon frère est malade, il vient demain."),
                      ("Luc", "Je serai en retard.", False, "Je serai en retard."), ("Luc", "J'ai vu sa voiture.", False, "J'ai vu sa voiture."), ("Luc", "Je l'ai reçu hier.", False, "Je l'ai reçu hier."), ("Luc", "Mon train est arrivé.", False, "Mon train est arrivé.")]:
    x = S.a_la_personne(t, q, vous); v(x == a, f"à {q} : « {t} »", x)
# B) les demandes
r = dire("envoie un mail à maman pour lui dire que je l'aime"); v("Je t'aime" in r and "oui" in r, "maman : « tu » sans demander", r); dire("oui"); v("Je t'aime" in corps(), "le mail dit « Je t'aime »", corps())
r = dire("envoie un mail à Marie pour lui demander si elle vient samedi"); v("« tu » ou « vous »" in r and len(partis) == 1, "Marie : demandé une fois", r)
r = dire("vous"); v("Est-ce que vous venez samedi ?" in r, "« vous »", r); r = dire("oui"); v("vous venez" in corps(), "envoyé avec « vous »", corps())
r = dire("envoie un mail à Marie pour lui dire que son colis est arrivé"); v("Votre colis est arrivé" in r, "ensuite : retenu, plus demandé", r)
r = dire("change le message en je suis malade"); v("Je suis malade." in r, "« change le message en… »", r); r = dire("ajoute que j'apporte le dessert"); v("Je suis malade. J'apporte le dessert." in r, "« ajoute que… »", r)
r = dire("mets le sujet réunion de lundi"); r = dire("oui"); v(partis[-1][1] == "Réunion de lundi" and "dessert" in corps(), "sujet, puis envoyé", partis[-1:])
n = len(partis); r = dire("envoie un mail à Marie pour lui dire que je serai en retard"); r = dire("annule"); v("rien n'est parti" in r.lower(), "« annule »", r); r = dire("oui"); v(len(partis) == n, "puis « oui » : rien ne part", r)
r = dire("écris à Luc que je passe demain"); v("Je passe demain" in r and "Luc" in r, "« écris à Luc que… »", r); dire("non")
r = dire("dis à Luc par mail que le colis est là"); v("Le colis est là" in r, "« dis à Luc par mail que… »", r); dire("non")
r = dire("remercie Luc par mail pour son aide"); v("Merci pour" in r, "« remercie Luc par mail »", r); dire("tu"); dire("non")
r = dire("envoie un mail à Paul pour lui dire que je suis là"); v("plusieurs" in r, "deux Paul : demandé", r); r = dire("Durand"); v("Paul Durand" in r and "Je suis là" in r, "« Durand » suffit", r); dire("non")
r = dire("envoie un mail à Paul pour lui dire que je suis là"); r = dire("le deuxième"); v("Paul" in r and "Je suis là" in r, "« le deuxième »", r); dire("non")
r = dire("envoie un mail à Marie et à Luc pour dire que la fête est samedi"); v("Marie" in r and "Luc" in r and "fête" in r, "deux personnes", r); n = len(partis); r = dire("oui"); v(len(partis) == n + 2, "un mail à chacun", (r, partis[n:]))
r = dire("envoie un mail à Luc demain matin pour lui dire bonjour"); v("plus tard" in r, "envoi différé : dit franchement", r)
r = dire("envoie un mail à ma mère pour lui dire que tout va bien"); v("Maman" in r, "« ma mère » = la fiche Maman", r); dire("non")
for q in ("écris une lettre", "dis à Paul que le repas est prêt", "écris au tableau", "réponds plus court", "écris moi un poème", "change la musique"): x = S.avant(q, lambda f: None); v(x is None, f"« {q} » : laissé", x)
v(S.avant("écris à Luc que je viens", None, invite=True) is None and S.avant("écris à Luc que je viens", None, enfant=True) is None, "invité et enfant : rien ici")
# C) oui, non
fait = []
def question(): fait.clear(); c.demander_confirmation(lambda: fait.append(1) or "C'est fait.")
for q in ("bien sûr", "allez", "affirmatif", "yes", "c'est bon vas-y", "fais-le", "oui merci Jarvis", "carrément", "ouais vas-y", "oui"): question(); r = dire(q); v(fait == [1], f"« {q} » = oui", r)
for q in ("oui a dit paul", "non merci", "surtout pas", "oui non finalement non", "laisse tomber", "oui mais attends", "merci", "peut-être"): question(); r = dire(q); v(not fait and not c.confirmation_en_attente(), f"« {q} » : rien n'est fait", (r, fait))
question(); r = dire("Oui, quelle heure est-il ?"); v(not fait and any(x in r for x in ("heure", "minuit", "midi")), "« oui, quelle heure est-il » : la question, pas l'accord", (r, fait)); r = dire("oui"); v(not fait, "la question d'avant ne vaut plus", r)
question(); r = dire("mets-toi à gauche"); v(not fait and r != "None", "« mets-toi à gauche » après une question : fait", r)
# D) télé
ordres = []
TV.associe = lambda: True
TV.executer = lambda actions, tele=None: (ordres.append(actions), (True, None))[1]
def tele(q):
    ordres.clear(); return TV.commande(q)
num = lambda: "".join(a[1].replace("KEYCODE_", "") for a in (ordres[-1] if ordres else []) if a[0] == "touche")
for q, n in (("mets bfm tv", "13"), ("passe sur W9", "9"), ("mets france 4", "4"), ("mets canal plus", "40"), ("mets TF1 à la télé", "1"), ("mets gulli", "12"), ("mets franceinfo", "16"), ("mets l'équipe", "21"), ("mets la chaîne 6", "6")): r = tele(q); v(num() == n and "demandée" in r, f"« {q} » : chaîne {n}", (r, ordres))
r = tele("appuie sur ok sur la télé"); v(num() == "DPAD_CENTER", "OK sur la télé", (r, ordres)); r = tele("mets les sous-titres sur la télé"); v("ne sais pas" in r and not ordres, "sous-titres : dit", r)
r = tele("mets la console sur la télé"); v("HDMI" in r and not ordres, "console : quelle prise", r)
r = tele("éteins la télé dans une heure"); v("j'éteindrai" in r and TV._extinction["minuteur"] and not ordres, "extinction dans une heure", r); r = tele("annule l'extinction de la télé"); v("ne s'éteindra pas" in r and not TV._extinction["minuteur"], "annulée", r)
TV.associe = lambda: False; r = tele("mets bfm tv"); v(r is None and not ordres, "sans télé associée : la phrase continue son chemin", r); r = tele("mets canal plus"); v(r is None, "Canal+ sans télé : le site", r)
# E) site
import jarvis_sites_perso as SP, jarvis_web as W
r = dire("retiens le site exemple.fr comme mon club"); v("club" in SP.lire(), "« retiens le site exemple.fr comme mon club »", (r, SP.lire()))
ouv = []; W.ouvrir_devant = lambda a, *x, **k: ouv.append(a); r = dire("ouvre mon club"); v(ouv and "exemple.fr" in ouv[-1], "« ouvre mon club »", (r, ouv))
print("TOTAL", sum(ok), "sur", len(ok)); sys.exit(0 if all(ok) else 1)
