# -*- coding: utf-8 -*-
"""2.23, lot 15 : la vie de tous les jours (n° 9, 12, 49, 92, 141, 145, 180, 198, 262, 275, 279, 280, 288, 289, 333, 342, 343, 358, 366, 368, 369, 370).
Prénoms et rendez-vous inventés, bac à sable, aucun dossier réel."""
import contextlib, io, os, sys, tempfile, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_quotidien as Q, jarvis_foyer as FO, jarvis_memoire as M, jarvis_regles as RG, jarvis_actions_bureau as A, jarvis_personnalite as PE
ok = []
def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK   " if cond else "NON  ", nom, "" if cond else f"| {str(detail)[:300]}")
def dire(t):
    with contextlib.redirect_stdout(io.StringIO()): return str(c.commande_instantanee([t], annoncer=lambda *a, **k: None))
def agenda(): return [e["quoi"] for e in FO._lire(FO.FICHIER_CALENDRIER, [])]
vj = "vendredi" if datetime.date.today().weekday() != 4 else "jeudi"
r = dire(f"Léo a piscine {vj} à 14h"); v(any("piscine" in x and "léo" in x.lower() for x in agenda()), "« Léo a piscine vendredi à 14h » sans profil Léo", (r, agenda()))
r = dire("Marie a dentiste le 12 janvier à 15h"); v(any("dentiste" in x for x in agenda()), "« Marie a dentiste le 12 janvier à 15h »", r)
r = dire("ajoute un devoir de maths pour lundi")
devoirs = [e for e in FO._lire(FO.FICHIER_CALENDRIER, []) if e["quoi"] == "devoir de maths"]
maintenant = datetime.datetime.now()
lundi = datetime.datetime.combine(maintenant.date()+datetime.timedelta(days=(-maintenant.weekday())%7), datetime.time(8,0))
if lundi < maintenant - datetime.timedelta(seconds=60):
    lundi += datetime.timedelta(days=7)
jour = {0:"aujourd'hui", 1:"demain"}.get((lundi.date()-maintenant.date()).days, "lundi")
v(len(devoirs) == 1 and datetime.datetime.fromtimestamp(devoirs[0]["quand"]) == lundi and jour in r,
  "« ajoute un devoir de maths pour lundi » : bonne date, bonne heure et formulation relative", (r, agenda()))
r = dire("quels sont les devoirs"); v("maths" in r and "1 devoir" in r, "« quels sont les devoirs »", r)
r = dire("les devoirs de maths sont faits"); v("devoir de maths" not in agenda(), "devoir fait : retiré", (r, agenda()))
r = dire("annule la piscine de Zoé"); v(any("piscine" in x for x in agenda()), "« annule la piscine de Zoé » : celle de Léo reste", r)
for q in ("Le train a du retard demain à 8 h", "il a mangé une pomme", "elle a rendez-vous demain à 9h", "Paris a gagné hier", "aide-moi pour mes devoirs", "on fait les devoirs"): x = Q.repondre(q); v(x is None, f"« {q} » : laissé", x)
r = dire("mon fils va à la piscine tous les samedis"); v("retienne" in r and not any("piscine" in f for f in M.faits()), "activité de chaque semaine : proposée", r); dire("oui"); v(any("piscine tous les samedis" in f for f in M.faits()), "puis « oui » : retenue")
r = dire("je dois appeler Paul demain"); v("heure" in r.lower() and "Google" not in r, "« je dois appeler Paul demain » : l'heure est demandée", r)
r = dire("je dois prendre le train demain à 8 h"); v("oui" in r.lower() and "rappel" in r, "avec l'heure : proposé", r); r = dire("oui"); v("demain" in r and "8 heures" in r, "puis « oui » : posé", r)
for q in ("je dois partir", "combien je dois à Paul", "est-ce que je dois prendre un parapluie demain", "je dois dire que tu es drôle"): x = Q.a_faire(q, Q.plat(q)); v(x is None, f"« {q} » : rien", x)
r = dire("je suis allergique aux arachides"); v("souvienne" in r and not any("arachides" in f for f in M.faits()), "santé : seulement après un oui", r); dire("non"); v(not any("arachides" in f for f in M.faits()), "puis « non » : rien retenu")
r = dire("je suis malade"); v("rétablissement" in r, "« je suis malade »", r)
g = PE._prenom_connu
try:
    PE._prenom_connu = lambda: "Camille"
    r = dire("mon prénom est Paul"); v("Camille" in r and "crée un profil" in r, "« mon prénom est Paul » : demandé", r); dire("non")
    v(Q.sur_soi("mon prénom est Camille", "mon prenom est camille") is None and Q.sur_soi("je m'appelle comment", "je m'appelle comment") is None, "prénom déjà connu : inchangé")
finally: PE._prenom_connu = g
r = dire("quelle heure est-il"); M.noter_echange("ouvre la calculatrice", "J'ouvre la calculatrice."); r = dire("qu'est-ce que je t'ai demandé tout à l'heure"); v("ouvre la calculatrice" in r, "« qu'est-ce que je t'ai demandé »", r); r = dire("résume ma journée"); v("calculatrice" in r, "« résume ma journée »", r)
r = dire("fais mon point du jour"); v("décembre" in r or str(datetime.date.today().year) in r or "Nous sommes" in r or "On est" in r, "point du jour sans IA", r)
r = dire("j'ai des messages sur WhatsApp"); v("ne peux pas lire vos messages WhatsApp" in r.replace(" tes ", " vos "), "messages WhatsApp : dit franchement", r); dire("non")
for q in ("envoie un message à Marie", "ouvre discord", "lis mes mails", "est-ce que j'ai un message du créateur"): x = Q.limites(q, Q.plat(q)); v(x is None, f"« {q} » : inchangé", x)
for q, m in (("mon téléphone est où", "iCloud"), ("internet est lent", "box"), ("range mon bureau", "sans que"), ("montre-moi la caméra", "caméra"), ("éjecte la clé usb", "Éjecter"), ("quel est mon mot de passe wifi", "jamais")): r = dire(q); v(m in r, f"« {q} »", r)
r = dire("il paraît qu'il faut ouvrir Chrome"); v("J'ouvre" not in r and "oui" in r.lower(), "« il paraît qu'il faut ouvrir Chrome » : demandé", r); dire("non")
x = Q.repondre("est-il possible de baisser le son"); v(x == ("phrase", "baisse le son"), "« est-il possible de baisser le son »", x); x = Q.repondre("est-il possible de vivre sur mars"); v(x is None, "« est-il possible de vivre sur mars » : une question", x)
import jarvis_local; v(all(jarvis_local._QUESTION.match(q) for q in ("est-il possible de vivre sur mars", "peut-on respirer sous l'eau", "existe-t-il des licornes")), "questions retournées reconnues")
x = Q.repondre("fais une recherche en arrière-plan sur les volcans"); v(x and x[1] == "fais une recherche sur les volcans", "recherche en arrière-plan", x)
r = dire("réveille-moi en musique à 7h"); v("7 heures" in r and "musique" in r, "réveil en musique : posé, et la limite dite", r)
x = Q.repondre("lance une vidéo avec VLC"); v(x and x[0] == "puis" and x[1] == "ouvre VLC", "« lance une vidéo avec VLC »", x); x = Q.repondre("mets une vidéo de chats"); v(x is None, "« mets une vidéo de chats » : inchangé", x)
x = Q.repondre("la même chose avec Excel", "mets VLC à gauche"); v(x == ("phrase", "mets Excel à gauche"), "« la même chose avec Excel »", x); x = Q.repondre("fais pareil pour la calculatrice", "ouvre Chrome"); v(x == ("phrase", "ouvre calculatrice"), "« pareil pour la calculatrice »", x)
r = dire("mets le volume à 30"); r = dire("double le volume"); v("pour cent" in r, "« double le volume »", r); r = dire("moitié moins fort"); v("pour cent" in r, "« moitié moins fort »", r)
RG._ecrire([]); r = dire("n'éteins jamais l'ordinateur"); v(RG.toutes() and "règle" in r, "« n'éteins jamais l'ordinateur » : retenu", r); RG._ecrire([]); r = dire("interdiction d'ouvrir YouTube"); v(RG.toutes(), "« interdiction d'ouvrir YouTube »", r); RG._ecrire([]); r = dire("ne parle plus"); v(not RG.toutes(), "« ne parle plus » : pas une règle", r); RG._ecrire([])
D = tempfile.mkdtemp(prefix="bureau-"); A._source_emplacement = lambda cle: D
r = dire("Crée un dossier nommé quoi de neuf ? sur le bureau"); v("« quoi de neuf »" in r and "oui" in r, "dossier « quoi de neuf »", r); r = dire("oui"); v(os.path.isdir(os.path.join(D, "quoi de neuf")), "créé après « oui »", (r, os.listdir(D)))
r = dire("Crée un fichier texte sur le bureau qui s'appelle essai jarvis"); v("essai jarvis" in r, "fichier texte", r); r = dire("oui"); v(os.path.isfile(os.path.join(D, "essai jarvis.txt")), "créé", (r, os.listdir(D)))
r = dire("dis à tout le monde que le repas est prêt"); v("personne d'autre" in r or "message" in r.lower() or "dirai" in r, "message à tous", r)
print("TOTAL", sum(ok), "sur", len(ok)); sys.exit(0 if all(ok) else 1)
