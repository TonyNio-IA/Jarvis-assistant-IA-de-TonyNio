# -*- coding: utf-8 -*-
"""2.23 : dates (n° 52, 120, 283), clics avec accord (256, 257), PS5 (217), panne passagère de Gemini (334), Wikipédia (347, 350, 356),
Disney+ (323), bouts de conversation (106), lecture vérifiée (24), dictée relue (207), chaînes (179). Rien n'agit, aucun réseau."""
import contextlib, datetime, io, os, re, sys, tempfile, types
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="lot8_")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
BONS = RATES = 0


def note(ok, quoi, detail=""):
    global BONS, RATES
    BONS, RATES = BONS + bool(ok), RATES + (not ok)
    if not ok:
        print("NON  " + quoi, "|", str(detail)[:280])


def dire(p, neuf=True):
    if neuf: c._annuler_confirmation(); c._derniere_locale.update(texte="", quand=0.0)
    del bac.bloque[:]
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([p], annoncer=lambda *a, **k: None))


# 1. dates, le 24 décembre 2026
import jarvis_local as L, jarvis_eventail as E
class Jour(datetime.date):
    @classmethod
    def today(cls): return cls(2026, 12, 24)
faux = types.SimpleNamespace(**{k: getattr(datetime, k) for k in ("datetime", "timedelta", "time", "timezone")}, date=Jour)
L.datetime = faux; E.datetime = faux
for p, mots in {"quel jour tombe Noël l'année prochaine": ("samedi 25 décembre 2027",), "quel jour tombe Noël": ("vendredi 25 décembre 2026",), "quel jour tombe Noël en 2030": ("mercredi 25 décembre 2030",), "combien de jours depuis le 1er janvier": ("357 jours",),
                "quel jour est né quelqu'un né le 5 mars 1990": ("était un lundi",), "combien de jours entre le 1er mars et le 15 avril": ("Du ", "45 jours"), "dans combien de temps on sera en été": ("179 jours",), "combien de jours avant le 14 juillet": ("202 jours",), "dans combien de jours c'est Noël": ("demain",),
                "quel jour était le 14 juillet 2020": ("était un mardi",), "c'est quand l'hiver": ("21 décembre",), "quel jour tombe le 14 juillet": ("mercredi",)}.items():
    r = dire(p); note(all(m in r for m in mots) and "Entrez" not in r, p, r)

# 2. boutons et clics
import jarvis_boutons as B, jarvis_web as W, jarvis_pratique as P
CLICS = []; B.lecteur = lambda: {"hwnd": 1, "titre": "Fausse boutique", "boutons": ["Suivant", "Acheter maintenant", "Supprimer le compte", "Payer", "Choisir un pays"]}
B.cliqueur = lambda h, n: (CLICS.append(n) or True, "")
# Une autre fenêtre des réglages peut être visible sur le même bureau d'essai.
# Simuler aussi le premier plan, comme le lecteur de boutons et le navigateur.
from unittest.mock import patch
import jarvis_demandes223_b as choix
with patch.object(choix, "_reglages_devant", return_value=True):
    r = dire("clique sur acheter maintenant")
    note("mes propres réglages" in r and not CLICS, "dans les réglages, aucun clic", r)
with patch.object(choix, "_reglages_devant", return_value=False):
    note("Suivant" in dire("quels sont les boutons ?"), "quels sont les boutons", dire("quels sont les boutons ?"))
    r = dire("clique sur suivant"); note(not CLICS and "?" in r, "un bouton : demande", r); r = dire("oui", neuf=False); note(CLICS == ["Suivant"], "oui : clique", (r, CLICS))
    for p in ("clique sur acheter maintenant", "clique sur supprimer le compte", "clique sur payer"):
        del CLICS[:]; r = dire(p); dire("oui", neuf=False); note("jamais" in r and not CLICS, p, (r, CLICS))
    note(B.interdit("Payer") and B.interdit("Paiement") and not B.interdit("Choisir un pays") and not B.interdit("Paysages"), "pays n'est pas payer")
    B.lecteur = lambda: {"hwnd": 1, "titre": "Page", "boutons": []}
    El = lambda nom, genre, y: types.SimpleNamespace(nom=nom, genre=genre, haut=y, gauche=0, dans_page=True)
    PAGE = [El("Recettes de crêpes", 50005, 100), El("Envoyer", 50000, 200), El("Accepter les cookies", 50000, 300), El("Comment envoyer un mail avec Gmail en trois minutes", 50005, 400)]
    W._elements_visibles = lambda hors_ecran=False: list(PAGE); FAITS = []; W._activer = lambda e: FAITS.append(e.nom); W.navigateur_actif = lambda: True; W._refus_jeu = lambda: None; P._premiere_fenetre = lambda: 7
    r = dire("clique sur recettes de crêpes"); note(FAITS == ["Recettes de crêpes"], "un lien : tout de suite", (r, FAITS)); del FAITS[:]
    r = dire("clique sur envoyer"); note(not FAITS and "jamais" in r, "envoyer : refusé", (r, FAITS))
    r = dire("clique sur accepter les cookies"); note(not FAITS and "oui" in r, "cookies : demande", r); dire("oui", neuf=False); note(FAITS == ["Accepter les cookies"], "cookies : après le oui", FAITS); del FAITS[:]

# 3. PS5
import jarvis_ps5 as S
S._commande_action_vraie = S._commande_action; ACTES = []; S._commande_action = lambda t, conf, enf: ACTES.append(t) or "ACTION"
for p, mot in {"pourquoi la PS5 s'allume toute seule": "HDMI", "coupe le son de la PS5": "son", "arrête la musique de la PS5": "son", "connecte la manette de la ps5": "manette", "éteins la PS5 à 21h": "programmer", "dans dix minutes éteins la PS5": "programmer"}.items():
    del ACTES[:]; r = str(S.commande(p)); note(not ACTES and mot in r, p, (r, ACTES))
for p in ("allume la PS5", "éteins la play", "allume la console", "mets la PS5 en veille", "éteins la console"):
    del ACTES[:]; S.commande(p); note(ACTES, p, ACTES)
for p in ("allume la console xbox", "allume la lumière", "joue à la console"):
    note(S.commande(p) is None, p, S.commande(p))

# 4. Gemini
import jarvis_assistants as A
ATT = []; _vrai = __import__("time"); A.time = types.SimpleNamespace(**{**{k: getattr(_vrai, k) for k in dir(_vrai) if not k.startswith("__")}, "time": lambda: 1000.0, "sleep": ATT.append})
def poser(pannes, genre="panne"):
    n = [0]
    def req(cpt, chemin, corps=None, delai=0):
        n[0] += 1
        if n[0] <= pannes: raise A.Erreur(genre, "panne")
        return {"choices": [{"message": {"content": "réponse claire"}}]}
    A._requete = req
    try: return A._poser({"modele": "m", "fournisseur": "gemini", "id": "x"}, "question"), n[0]
    except A.Erreur as e: return "ERREUR " + e.genre, n[0]
note(poser(1) == ("réponse claire", 2) and poser(2) == ("réponse claire", 3), "une ou deux erreurs passagères : invisibles")
note(poser(9) == ("ERREUR panne", 3) and poser(9, "quota") == ("ERREUR quota", 1), "vraie panne, ou limite : pas d'insistance"); note(A.PAUSE_PANNE_S == 45, "pause courte")

# 5. Wikipédia
import jarvis_wikipedia as K, jarvis_recherche as R
for a, b, v in (("tour effet", "tour eiffel", 0), ("marie cure", "marie curie", 0), ("m'ont blanc", "mont blanc", 0), ("trou noir", "troue noire", 1), ("victor hugo", "victor ugo", 1), ("photosynthèse", "photosinthese", 1), ("albert einstein", "albert einstien", 1)):
    note(K._proche(a, b) == bool(v), f"correction {b} en {a}")
note(K._resume("Le Machu Picchu (prononcé [ˈma tʃu (ˈpik tʃu) est une ancienne cité inca du XVe siècle au Pérou.").startswith("Le Machu Picchu") and "prononcé" not in K._resume("Le Machu Picchu (prononcé [ma) est une ancienne cité inca du Pérou, perchée sur un promontoire."), "parenthèses")
for titre, s, v in (("Tour Eiffel", "tour Eiffel", 1), ("Effet Dunning-Kruger", "tour Eiffel", 0), ("Tant mieux", "mieux", 0), ("UK garage", "code du garage", 0), ("Jean-Marie Vianney", "Marie Curie", 0), ("Trou noir", "trous noirs", 1), ("Marie Curie", "Marie Curie", 1), ("Volcan", "les volcans", 1), ("Napoléon Ier", "Napoléon", 1)):
    note((K.du_sujet(titre, s) if titre != "Tant mieux" else R.analyser("explique mieux") is not None) == bool(v), f"article {titre} pour {s}")
note(R.analyser("c'est quoi le code du garage") is None or K.du_sujet("UK garage", "code du garage") is False, "le code du garage")

# 6. le reste
r = dire("cherche Le Roi Lion sur Disney Plus"); note(re.search(r"tapez? le titre", r) and any("disneyplus.com" in str(x) and "search" not in str(x) for x in bac.bloque), "Disney+", (r, bac.bloque))
for p in ("mets ton manteau", "lance-moi la balle", "on ouvre les cadeaux demain", "le son de la mer est magnifique", "mets la table", "la musique était trop forte hier", "range ta chambre"):
    r = dire(p); note(("laisse les choses" in r) and not bac.bloque, p, (r, bac.bloque))
for p in ("mets la musique", "lance la musique", "on ouvre youtube", "ouvre la calculatrice", "le son est trop fort"):
    r = dire(p); note("laisse les choses" not in r, p + " reste une demande", r)
import jarvis_musique as M
for etat, p, touche, mot in ((False, "mets en pause", 0, "Rien ne joue"), (True, "mets en pause", 1, "pause"), (None, "mets en pause", 1, "pause"), (False, "chanson suivante", 0, "Rien ne joue"), (True, "chanson suivante", 1, "Suivant"), (True, "reprends la musique", 0, "joue déjà"), (False, "reprends la musique", 1, "rien en pause")):
    M.joue_en_ce_moment = lambda e=etat: e; M.time = types.SimpleNamespace(sleep=lambda s: None, time=__import__("time").time)
    r = dire(p); note(mot in r and bool(bac.bloque) == bool(touche), f"{p} (joue : {etat})", (r, bac.bloque))
r = dire("dicte un texte"); note("écoute" in r and not bac.bloque, "dicte un texte", (r, bac.bloque)); r = dire("bonjour, voici ma lettre", neuf=False); note("Bonjour, voici ma lettre" in r and not bac.bloque, "relit", (r, bac.bloque)); r = dire("oui", neuf=False); note(bac.bloque, "écrit après le oui", (r, bac.bloque))
dire("dicte un texte"); r = dire("annule", neuf=False); note("rien" in r and not bac.bloque, "annule la dictée", r)
note(c._chaine_dite("mets la une") == "mets TF1 à la télé" and c._chaine_dite("mets une vidéo") == "mets une vidéo" and c._chaine_dite("mets la deuxième vidéo") == "mets la deuxième vidéo", "mets la une")
print(f"TOTAL {BONS} sur {BONS + RATES}")
sys.exit(1 if RATES else 0)
