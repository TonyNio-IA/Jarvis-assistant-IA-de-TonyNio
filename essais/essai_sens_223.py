# -*- coding: utf-8 -*-
"""2.23 : le contraire de la demande n'arrive plus. Modes (n° 271), apprentissage (287, 357), nombres dictés (240), jours des
rendez-vous (361, 362), rappels sans nom (269), programmes déguisés (340), règles contournées (367), mémoire en lecture seule
(326), sujet d'un rappel « dans 20 minutes » (255). Copie isolée, données inventées, tout ce qui agit est bloqué."""
import contextlib, datetime as dt, io, os, stat, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
D = os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="sens_")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_nature, jarvis_nombres_ecrits, jarvis_quand, jarvis_apprentissage as A, jarvis_regles, jarvis_demandes175, jarvis_profils as P, jarvis_memoire
BONS, RATES = 0, 0


def note(ok, quoi, detail=""):
    global BONS, RATES
    BONS, RATES = BONS + bool(ok), RATES + (not ok)
    if not ok:
        print("NON  " + quoi, "|", str(detail)[:260])


def dire(p):
    c._annuler_confirmation()
    c._derniere_locale.update(texte="", quand=0.0)
    del bac.bloque[:]
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([p], annoncer=lambda *a, **k: None))


# 1. les modes
SENS = {"couper": "supprime le mode sombre|enlève le mode sombre|coupe le mode sombre|je ne veux plus du mode sombre|plus besoin du mode sombre|sors du mode sombre|stop le mode sombre|"
                  "supprime le mode jeu|désactive le mode nuit|le mode jeu c'est fini|plus de mode sombre|tu peux enlever le mode sombre ?|quittez le mode clair|n'oublie pas de couper le mode nuit",
        "activer": "active le mode sombre|mets le mode sombre|passe en mode sombre|mode sombre|je veux le mode sombre|tu peux mettre le mode sombre ?|je voudrais un mode plus sombre|n'oublie pas d'activer le mode nuit|mode nuit maintenant",
        "rien": "n'active pas le mode sombre|ne mets pas le mode sombre|ne passe pas en mode clair|ne coupe pas le mode sombre|surtout pas de mode sombre|n'enlève pas le mode nuit",
        "question": "est-ce que le mode sombre est activé ?|c'est quoi le mode jeu|comment on active le mode sombre|es-tu en mode jeu ?|pourquoi le mode sombre s'est activé"}
for k, L in SENS.items():
    for p in L.split("|"):
        note(jarvis_nature.sens_mode(p) == k, f"sens : {p} = {k}", jarvis_nature.sens_mode(p))
note("sombre activé" in dire("mets le mode sombre"), "mets le mode sombre", dire("mets le mode sombre"))
for p in ("supprime le mode sombre", "coupe le mode sombre", "je ne veux plus du mode sombre"):
    note("clair activé" in dire(p), p, dire(p))
for p in ("n'active pas le mode sombre", "est-ce que le mode sombre est activé ?", "pourquoi le mode sombre s'est activé", "supprime le mode jeu", "n'active pas le mode nuit", "n'active pas les suggestions"):
    r = dire(p)
    note("jeu activé" not in r and "nuit activé" not in r and "sombre activé" not in r and "activé :" not in r and "je vous proposerai" not in r and not any("registre : écriture" in str(x) for x in bac.bloque), p, r)

# 2. l'apprentissage
ECHEC = "Je ne sais pas encore faire ça sans Claude."


def tour(a, b, non=True):
    q = []
    with contextlib.redirect_stdout(io.StringIO()):
        A.noter([a], ECHEC, q.append)
        s = A.noter([b], "C'est fait.", q.append)
        if s and non:
            A.noter(["non"], "D'accord, j'annule.", q.append)
    return bool(s)


for a, b in (("reviens sur notion", "ferme notion"), ("affiche mes photos de vacances", "supprime les photos de vacances"), ("garde le rendez-vous de lundi", "annule le rendez-vous de lundi"),
             ("remets le son de la télé", "coupe le son de la télé"), ("rallonge le minuteur des pâtes", "arrête le minuteur des pâtes"), ("c'est trop fort", "un peu plus fort")):
    propose = [tour(a, b) for _ in range(3)]
    with contextlib.redirect_stdout(io.StringIO()):
        appris = A.reecrire([a])[0] != a
    note(not any(propose) and not appris, f"« {a} » jamais relié à « {b} »", (propose, appris))
note(tour("ouvre la calculette", "ouvre la calculatrice", non=False), "une vraie reformulation est toujours proposée")
un = tour("affiche les photos du chat", "ouvre les photos du chat")
note(un, "première fois : proposé", (un, A._lire()))
note(not tour("affiche les photos du chat", "ouvre les photos du chat") and not tour("affiche les photos du chat", "ouvre les photos du chat"), "après un « non » : plus jamais proposé")
with contextlib.redirect_stdout(io.StringIO()):
    note(A.reecrire(["affiche les photos du chat"])[0] == "affiche les photos du chat", "après un « non » : rien d'appris en silence")

# 3. les nombres dictés
for k, v in {"mon numéro est zéro six douze trente-quatre cinquante-six soixante-dix-huit": "mon numéro est 06 12 34 56 78", "combien font deux et trois": "combien font 2 et 3", "les vidéos un et deux": "les vidéos 1 et 2",
             "le code est un deux trois quatre": "le code est 1 2 3 4", "appelle le trente-neuf trente-neuf": "appelle le 39 39", "deux cent cinquante grammes et deux œufs": "250 grammes et 2 œufs", "canal vingt et un": "canal 21",
             "soixante et onze": "71", "quatre vingt dix neuf": "99", "mille neuf cent quatre-vingt-dix-huit": "1998", "deux mille vingt-six": "2026", "cent vingt et un": "121", "mets une vidéo": "mets une vidéo", "un PC neuf": "un PC neuf",
             "trois virgule quatorze": "3,14", "un point quatre-vingt-trois": "1.83", "dans vingt-cinq minutes": "dans 25 minutes", "à vingt heures trente": "à 20 heures 30"}.items():
    note(jarvis_nombres_ecrits.convertir(k) == v, k, jarvis_nombres_ecrits.convertir(k))
import jarvis_eventail
ko = [n for n in list(range(0, 2101)) + list(range(2101, 100000, 37)) if jarvis_nombres_ecrits.convertir("x " + jarvis_eventail.en_lettres(n) + " y") != f"x {n} y" and n not in (1, 9)]
note(not ko, "tous les nombres écrits en lettres sont relus justes", ko[:8])

# 4. les jours (rendez-vous et rappels : la même lecture)
JEU, LUN = dt.datetime(2026, 12, 24, 12), dt.datetime(2026, 12, 21, 12)
for t, now, attendu in (("jeudi de la semaine prochaine à 10h", LUN, (12, 31)), ("mercredi de la semaine prochaine à 14h", LUN, (12, 30)), ("samedi de la semaine prochaine à 9h", JEU, (1, 2)), ("jeudi 14 à 10h", JEU, (1, 14)),
                        ("mardi 5 à 10h", JEU, (1, 5)), ("jeudi à 21h", JEU, (12, 24)), ("jeudi à 10h30", JEU, (12, 31)), ("mardi à 14h", JEU, (12, 29)), ("jeudi prochain à 10h", JEU, (12, 31)), ("mardi dans deux semaines à 9h", JEU, (1, 5)),
                        ("le 3 janvier à 10h", JEU, (1, 3)), ("lundi 4 à 9h", JEU, (1, 4))):
    q = jarvis_quand.analyser("rappelle-moi " + t + " de sortir", now)
    note(q.moment and (q.moment.month, q.moment.day) == attendu, "jour : " + t, q)
q = jarvis_quand.analyser("rappelle-moi mardi 6 à 10h de sortir", JEU)
note(q.moment is None and q.erreur == jarvis_quand.PAS_ENSEMBLE, "« mardi 6 » alors que le 6 est un mercredi : demander", q)
note(jarvis_quand.analyser("rappelle-moi hier à 10h de rire", JEU).erreur == jarvis_quand.PASSE, "« hier » : déjà passé")

# 5. le sujet d'un rappel « dans tant de temps »
for p, mot in (("rappelle-moi dans une heure et quart de sortir le plat", "sortir le plat"), ("rappel dans 10 minutes sortir le plat", "sortir le plat"), ("mets un rappel dans 20 minutes pour appeler lucie", "appeler lucie"),
               ("mets un rappel dans vingt minutes appeler lucie", "appeler lucie"), ("programme un rappel dans 5 minutes éteindre le four", "éteindre le four"), ("rappelle-moi dans 20 minutes de sortir le gâteau", "sortir le gâteau")):
    c._ecrire_rappels([])
    r = dire(p)
    L = c._lire_rappels()
    note(len(L) == 1 and mot in L[0]["message"], p, (r, L))

# 6. rappels posés avant le premier profil
P.PRINCIPAL.update(prenom="Camille", nom="Camille", salut=" Camille")
c._ecrire_rappels([])
for p in ("rappelle-moi demain à 18h d'appeler le garage", "réveille-moi demain à 7h", "crée un profil pour Zoé"):
    dire(p)
note(all(r.get("pour") == "Camille" for r in c._lire_rappels()) and len(c._lire_rappels()) == 2, "à la création du profil, les anciens rappels ont un nom", c._lire_rappels())
dire("annule mes alarmes"); dire("annule le rappel du garage")
note(not c._lire_rappels(), "et ils peuvent être annulés", c._lire_rappels())

# 7. programmes déguisés
ouverts = []
vrai, os.startfile = os.startfile, lambda p, *a, **k: ouverts.append(p)
for n in ("facture essai.pdf.exe", "photo.jpg.scr", "contrat.docx.js", "relevé.PDF.EXE", "devis.bat", "film.mp4.crdownload", "notice.pdf.part", "colis.pdf.vbs"):
    jarvis_demandes175._ouvrir_chemin("C:\\essai\\" + n)
note(not ouverts, "aucun programme ni téléchargement incomplet n'est ouvert", ouverts)
for n in ("facture.pdf", "photo.jpg", "contrat.docx", "budget 2.5.xlsx", "film.mp4", "archives cuisine.zip"):
    jarvis_demandes175._ouvrir_chemin("C:\\essai\\" + n)
note(len(ouverts) == 6, "les vrais documents s'ouvrent", ouverts)
os.startfile = vrai

# 8. règles permanentes
for regle, refuses, permis in (("n'éteins jamais l'ordinateur", ("éteins le pc", "éteins l'ordi"), ("éteins la télé",)), ("n'envoie plus de rapports", ("envoie un rapport",), ()),
                               ("ne monte jamais le volume au-dessus de 50", ("mets le volume à 80", "mets le son à 80"), ("mets le volume à 30",)), ("ne lance jamais fortnite", ("joue à fortnite", "lance fortnite"), ("lance chrome",))):
    jarvis_regles.tout_effacer(); jarvis_regles.ajouter(regle)
    for p in refuses:
        note(jarvis_regles.refus_local(p), f"règle « {regle} » : refuse « {p} »")
    for p in permis:
        note(not jarvis_regles.refus_local(p), f"règle « {regle} » : permet « {p} »", jarvis_regles.refus_local(p))
jarvis_regles.tout_effacer()

# 9. attendre l'accord, « trop fort là »
note("j'attends" in dire("attends mon autorisation avant d'ouvrir chrome") and not any("chrome" in str(x) for x in bac.bloque), "attendre l'accord", dire("attends mon autorisation avant d'ouvrir chrome"))
dire("c'est trop fort la"); note("son : volume à 40" in bac.bloque, "« c'est trop fort la » baisse le son", bac.bloque)

# 10. mémoire un moment en lecture seule
f = os.path.join(D, "mem.json"); open(f, "w").write('{"faits": []}'); open(f + ".avant", "w").write("{}")
os.chmod(f + ".avant", stat.S_IREAD)
try:
    jarvis_memoire._ecrire_ensemble([(f, {"faits": ["a"]})]); ok = '"a"' in open(f).read()
except Exception as e:
    ok = repr(e)
note(ok is True, "une vieille copie en lecture seule ne bloque plus la mémoire", ok)
print(f"TOTAL {BONS} sur {BONS + RATES}")
sys.exit(1 if RATES else 0)
