# -*- coding: utf-8 -*-
"""2.23, lot 20 : demandes restées sans réponse, doublons, routine en une phrase, filtre adultes (n° 14, 28, 53, 60, 112, 134, 142, 165, 174, 188, 218, 228). Phrases inventées, bac à sable, rien ne s'ouvre."""
import contextlib, datetime, io, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_demandes223 as D, jarvis_protection_adulte as A, jarvis_wifi as W, jarvis_reglages_ui as R
ok = []
def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK   " if cond else "NON  ", nom, "" if cond else f"| {str(detail)[:300]}")
def dire(t):
    with contextlib.redirect_stdout(io.StringIO()): return str(c.commande_instantanee([t], annoncer=lambda *a, **k: None))
def suite(*l):
    c._annuler_confirmation(); D._attente["quoi"] = ""
    return [dire(t) for t in l]
menu = {c._sans_accents(n.lower()): (n, "C:\\Faux\\" + n + ".lnk") for n in ("Google Chrome", "Bloc-notes", "Steam")}
c._menu_demarrer = lambda rafraichir=False: dict(menu)

# --- doublons
r = suite("rappelle-moi demain à 8 heures de téléphoner", "rappelle-moi demain à 8 heures de téléphoner", "quels sont mes rappels")
v("1 rappel" in r[2], "le même rappel dit deux fois : gardé une fois", r[2])
r = suite("rappelle-moi demain à 9 heures de téléphoner", "quels sont mes rappels"); v("2 rappels" in r[1], "une autre heure : bien ajouté", r[1])
r = suite("j'ai rendez-vous chez le dentiste mardi à 9h", "j'ai rendez-vous chez le dentiste mardi à 9h", "j'ai rendez-vous chez le coiffeur mercredi à 10h", "c'est quoi mon prochain rendez-vous", "quels sont mes rendez-vous", "annule le rendez-vous chez le dentiste")
v("déjà noté" in r[1], "le même rendez-vous : une seule fois", r[1]); v(r[3].startswith("Prochain") and r[3].count("rendez-vous chez") == 1, "le prochain rendez-vous : un seul", r[3])
v("dentiste" in r[4] and "coiffeur" in r[4], "tous les rendez-vous : les deux", r[4]); v("annulé" in r[5] and ",  a " not in r[5], "annulé, phrase complète", r[5])

# --- notes, listes, routines
r = suite("prends note", "acheter du pain demain", "lis mes notes"); v("noter" in r[0] and "acheter du pain demain" in r[2], "« prends note », puis la note", r)
r = suite("prends note", "laisse tomber"); v("ne note rien" in r[1], "« laisse tomber » : rien de noté", r)
r = suite("note : le wifi du salon est lent"); v("not" in r[0] and "signal" not in r[0], "une note qui parle du Wi-Fi", r); v(W.diagnostic("prends note que le wifi est lent") is None, "module Wi-Fi : laisse la note")
r = suite("ajoute rien à la liste", "ajoute à la liste ajoute du lait", "lis ma liste de courses"); v("n'ajoute rien" in r[0] and "lait" in r[2] and "rien" not in r[2] and "ajoute" not in r[2], "« ajoute rien », « ajoute à la liste ajoute du lait »", r)
r = suite("ajoute du beurre à la liste de courses", "et du pain", "non pas le pain", "lis ma liste de courses"); v("beurre" in r[3] and "pain" not in r[3], "« non pas le pain » : retiré", r)
for q, a in (("quand je dis bonne sieste, coupe le son et ouvre le bloc-notes", "crée la routine bonne sieste avec coupe le son puis ouvre le bloc-notes"), ("apprends que quand je dis au travail tu ouvres Chrome", "crée la routine au travail avec ouvre Chrome")):
    x = D.suite(q); v(x == ("phrase", a), f"« {q} »", x)
for q in ("quand je dis kérodi, c'est Kéroudi", "ajoute du riz à la liste", "non pas ce soir", "note que je pars lundi", "ouvre Chrome"): x = D.suite(q); v(x is None, f"« {q} » : laissé", x)

# --- dit autrement
for q, a in (("vire-moi chrome", "ferme chrome"), ("mets chrome sur la moitié gauche", "mets chrome à gauche"), ("passe sur chrome", "ouvre chrome"), ("montre-moi chrome", "ouvre chrome"), ("c'est quoi mes rappels", "quels sont mes rappels"),
             ("quel jour on sera le 14 juillet", "quel jour tombe le 14 juillet"), ("il neige demain", "quel temps fera-t-il demain"), ("c'est quoi ma carte graphique", "quelle est ma carte graphique"), ("fais un test de vitesse", "teste le débit Internet"),
             ("mets le pc en silencieux", "coupe le son"), ("ouvre le site x", "ouvre Twitter"), ("ouvre impots.gouv", "ouvre impots.gouv.fr"), ("ouvre le panneau de config", "ouvre le panneau de configuration"), ("mets-toi en petit", "réduis-toi")):
    x = D.repondre(q); v(x == ("phrase", a), f"« {q} »", x)
for q in ("passe sur le casque", "passe sur le profil de Marie", "montre-moi des photos de chats", "mets la télé en silencieux", "c'est quoi mon anniversaire", "c'est quoi un processeur", "compte rendu", "enlève chrome de la liste", "quitte chrome", "résume le livre", "ouvre un jeu de cartes", "efface mes notes", "fais une pause", "active le mode nuit"):
    x = D.repondre(q); v(x is None, f"« {q} » : laissé", x)
x = D.repondre("une autre", "raconte une blague"); v(x == ("phrase", "raconte une autre blague"), "« une autre » après une blague", x); x = D.repondre("une autre", "mets une chanson"); v(x is None, "« une autre » après une chanson : laissé", x)
x = D.repondre("100 km/h en miles"); v("62 miles" in x[1], "100 km/h en miles", x); x = D.repondre("compte jusqu'à dix"); v(x[1].endswith("neuf, dix."), "compte jusqu'à dix", x)
v(D.en_huit("samedi", datetime.date(2026, 12, 25)) == datetime.date(2027, 1, 2) and D.en_huit("vendredi", datetime.date(2026, 12, 25)) == datetime.date(2027, 1, 8), "« samedi en huit », « vendredi en huit »")
r = suite("rappelle-moi chaque lundi de sortir les poubelles", "à 19 heures"); v("quelle heure" in r[0] and "lundis à 19 heures" in r[1], "rappel répété sans heure : l'heure est demandée", r)

# --- Jarvis, sauvegarde, profils
r = suite("active le mode discret"); v(R.choix_actuel("discret") is True, "mode discret activé pour de vrai", r); r = suite("coupe le mode discret"); v(R.choix_actuel("discret") is False, "mode discret coupé", r)
r = suite("fais une sauvegarde de Jarvis"); v("C'est fait" in r[0], "sauvegarde à la voix", r)
x = D.repondre("fais une sauvegarde", enfant=True); v("gère ce PC" in x[1], "sauvegarde : pas pour un enfant", x); x = D.repondre("redémarre l'explorateur", enfant=True); v(x is None, "explorateur : pas pour un enfant", x)
r = suite("redémarre l'explorateur"); v("?" in r[0] and c.confirmation_en_attente(), "relancer l'explorateur : demandé avant", r); c._annuler_confirmation()
r = suite("efface mes données"); v("rien effacé" in r[0], "« efface mes données » : rien d'effacé, on demande quoi", r)
r = suite("crée un profil pour Zorbine", "quels sont les profils"); v("Zorbine" in r[1] and "n'y a que" not in r[1], "les profils : Zorbine est citée", r)

# --- filtre adultes : exceptions, et ce qui doit rester refusé
for q in ("ouvre le site x s'il te plaît", "cherche un film x-men avec wolverine", "cherche un pull en xxl", "cherche des vidéos de cochons d'inde", "cherche des vidéos pour adultes sourds", "cherche un film pour adultes et ados", "cherche le sexe du chaton", "mets une vidéo xbox"):
    v(not A.refus(q), f"« {q} » : permis")
for q in ("cherche un film x-men porno", "ouvre le site x porno", "cherche des vidéos pour adultes", "va sur un site pour adultes", "cherche des films x gratuits", "ouvre un site x gratuit", "cherche des vidéos de sexe", "ouvre xhamster", "mets un film érotique", "cherche des vidéos xxx gratuites"):
    v(A.refus(q), f"« {q} » : refusé")
print(f"{sum(ok)}/{len(ok)}")
sys.exit(0 if all(ok) else 1)
