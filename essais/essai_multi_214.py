# -*- coding: utf-8 -*-
"""2.14 point 2 (17/12/2026) : commandes multiples et corrections naturelles (jarvis_multi), dans le bac à sable.
- la phrase ENTIÈRE est analysée avant la moindre action : corrections successives (seule la dernière intention),
  « laisse tomber », négations clause par clause, verbe non répété, « un autre de cinq », « celle de la chambre » ;
- les contenus libres (message, dictée, recherche, rappel, titre, citation) ne sont jamais découpés et les modules
  d'action ne les touchent pas ;
- une condition n'est jamais ignorée : avec un assistant, la phrase lui est confiée entière (rien n'est fait) ; sans
  assistant, Jarvis explique sa limite et ne fait RIEN ;
- exécution : ordre respecté, dépendances (une étape qui échoue saute celles qui en dépendent, pas les autres), arrêt
  à une confirmation (le reste n'est pas fait et c'est dit), jamais « tout est fait » quand une partie manque, phrase
  jamais renvoyée à l'assistant quand une action a déjà été faite ;
- les commandes simples ne passent pas par l'analyse (aucun changement, aucun ralentissement)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b          # applique le bac à sable avant de charger Jarvis
c = b.c
import jarvis_commandes_base as B
import jarvis_multi as M

ok = []


def verifier(bon, texte):
    ok.append(bool(bon))
    print(("OK   " if bon else "ÉCHEC") + " " + texte, flush=True)


def plan(p):
    return M.analyser(p, B._propre)


def etapes(p):
    r = plan(p)
    return [e["t"] for e in r["etapes"]] if r and r.get("type") == "plan" else r


# ---------------------------------------------------------------- 1. analyse : corrections, négations, listes
verifier(plan("Ouvre Chrome") is None and plan("Allume la télé") is None and plan("Mets le volume à quinze") is None,
         "commande simple : pas d'analyse multiple (chemin habituel inchangé)")
verifier(etapes("Allume la télé et monte le son de cinq.") == ["allume la télé", "monte le son de cinq sur la télé"],
         "télé puis son : le son va à la télé, dans l'ordre")
verifier(plan("Allume la télé et monte le son de cinq.")["etapes"][1]["depend"] == 0, "le son dépend de la télé")
verifier(etapes("Ouvre Chrome, enfin non, Firefox.") == ["ouvre firefox"], "« enfin non » : Chrome n'est jamais ouvert")
verifier(etapes("Ouvre Chrome, non Firefox, finalement Edge.") == ["ouvre edge"], "corrections successives : la dernière")
verifier(etapes("Mets le son à 30, non 20, finalement 15.") == ["mets le son à 15"], "valeurs successives : 15")
verifier(etapes("Mets le volume à vingt, non, plutôt quinze.") == ["mets le volume à 15"], "« non, plutôt quinze »")
r = plan("Ouvre Chrome, non laisse tomber.")
verifier(r and r["type"] == "reponse" and "rien" in r["texte"], "« laisse tomber » : rien n'est fait, et c'est dit")
verifier(etapes("Allume la télé, non laisse tomber, ouvre YouTube.") == ["ouvre youtube"], "abandon puis nouvelle demande")
verifier(etapes("Allume la télé, enfin non, éteins-la.") == ["éteins la télé"], "« éteins-la » après correction")
r = plan("Allume la télé, mais ne monte pas le son.")
verifier([e["t"] for e in r["etapes"]] == ["allume la télé"] and r["ignorees"], "négation : le son n'est pas monté")
r = plan("Ne ferme pas Chrome, ferme seulement Firefox.")
verifier([e["t"] for e in r["etapes"]] == ["ferme firefox"], "« ne ferme pas Chrome, ferme seulement Firefox »")
verifier(etapes("Ouvre Chrome mais ne lance pas YouTube.") == ["ouvre chrome"], "« mais ne lance pas YouTube »")
verifier(etapes("Ouvre Chrome, Firefox et Spotify.") == ["ouvre chrome", "ouvre firefox", "ouvre spotify"],
         "verbe non répété : trois ouvertures")
verifier(etapes("Mets un minuteur de dix minutes et un autre de cinq.") == ["mets un minuteur de dix minutes",
                                                                            "mets un minuteur de 5 minutes"],
         "« et un autre de cinq » : deux minuteurs")
verifier(etapes("Allume la télé du salon et celle de la chambre.") == ["allume la télé du salon",
                                                                       "allume la télé de la chambre"],
         "« et celle de la chambre »")
verifier(etapes("Lance Spotify et mets le volume à dix") == ["lance spotify", "mets le volume à dix"],
         "« lance Spotify et mets le volume » : deux actions, pas une recherche")
verifier(plan("Ouvre YouTube et mets de la musique.") is None, "« ouvre YouTube et mets de la musique » : une demande (1.80)")
verifier(etapes("Allume la télé, passe sur HDMI 2 et monte le son de trois.")[1] == "mets la télé sur hdmi 2",
         "« passe sur HDMI 2 » après la télé : sur la télé")
# ---------------------------------------------------------------- 2. contenus libres : jamais découpés
for p in ("Écris un message à Paul : ouvre la porte et ferme la fenêtre", "Dicte : j'ai ouvert Chrome et mis le son",
          "Écris à Paul : ouvre Chrome et ferme Firefox.", "Cherche comment ouvrir Chrome et fermer Firefox.",
          "Rappelle-moi demain d'allumer la télé et de fermer les volets.", "Traduis : ferme la porte et ouvre la fenêtre",
          "Note : acheter du pain et ouvrir le garage", "Envoie un mail à Marie : allume la télé et ferme Chrome"):
    r = plan(p)
    verifier(r is not None and r.get("type") == "libre", "contenu libre protégé : " + p)
for p in ("Mets de la musique de Simon et Garfunkel", "Ouvre le site de pain et vin", "Joue Tom et Jerry"):
    r = plan(p)
    verifier(r is None or (r.get("type") == "plan" and len(r["etapes"]) == 1), "titre non découpé : " + p)
verifier(plan('Mets la chanson « Ferme les yeux et ouvre ton cœur »')["type"] == "libre", "titre entre guillemets")


def _ferme():
    return c._commande_fermer("ferme firefox")


M.regler_libre(True)
verifier(M.ignorer_module(lambda: c._commande_fermer("x")) and M.ignorer_module(lambda: c.jarvis_tele.commande("x")),
         "phrase libre : les modules d'action sont sautés")
verifier(not M.ignorer_module(lambda: c._commande_rappel("x", "x")), "phrase libre : le rappel reste possible")
M.regler_libre(False)
verifier(not M.ignorer_module(lambda: c._commande_fermer("x")), "hors phrase libre : rien n'est sauté")
# ---------------------------------------------------------------- 3. conditions : jamais ignorées
for p in ("Si la télé est allumée, éteins-la.", "Si Chrome est déjà ouvert, mets-le au premier plan.",
          "Si tu ne peux pas ouvrir Spotify, ouvre YouTube.", "Éteins la télé si elle est allumée"):
    verifier((plan(p) or {}).get("type") == "ia", "condition repérée : " + p)
verifier(plan("Ouvre Chrome si tu peux") is None, "« si tu peux » (politesse) n'est pas une condition")
verifier((plan("une musique douce sans publicité si te plaît") or {}).get("type") != "ia",
         "« si te plaît » (s'il te plaît mal entendu) n'est pas une condition")

appels = []
vrai = c._commande_instantanee


def _faux(textes, annoncer=None):
    appels.append(textes[0])
    t = textes[0]
    if "inexistante" in t or "hdmi" in t:
        return None
    if "firefox" in t and "ouvre" in t:
        return "Firefox n'est pas installé sur ce PC."
    return "C'est fait : " + t + "."


c._commande_instantanee = _faux
import jarvis_claude_reglages, jarvis_assistants
for dispo in (False, True):
    jarvis_claude_reglages.installe = lambda d=dispo: d
    jarvis_assistants.utilisable_maintenant = lambda d=dispo: d
    del appels[:]
    c._attente = None
    r = c.commande_instantanee(["Si la télé est allumée, éteins-la."], annoncer=lambda *a, **k: None)
    if dispo:
        verifier(r is None and not appels, "avec assistant : condition confiée entière à l'assistant, rien fait ici")
    else:
        verifier(r and "condition" in r and not appels, "sans assistant : limite expliquée, aucune action")
    del appels[:]
    r = c.commande_instantanee(["Allume la télé et monte le son de cinq."], annoncer=lambda *a, **k: None)
    verifier(appels == ["allume la télé", "monte le son de cinq sur la télé"] and r,
             f"{'avec' if dispo else 'sans'} assistant : deux étapes faites localement, dans l'ordre")
jarvis_claude_reglages.installe = lambda: False
jarvis_assistants.utilisable_maintenant = lambda: False
# ---------------------------------------------------------------- 4. exécution : réussite partielle, dépendances
del appels[:]
r = c.commande_instantanee(["Ouvre Chrome, enfin non, Firefox."], annoncer=lambda *a, **k: None)
verifier(appels == ["ouvre firefox"] and "pas installé" in r and "j'ouvre" not in r.lower(),
         "correction : seul Firefox est demandé, son absence est dite (pas de Chrome à la place)")
del appels[:]
r = c.commande_instantanee(["Ouvre Chrome et une application inexistante."], annoncer=lambda *a, **k: None)
verifier(appels == ["ouvre chrome", "ouvre une application inexistante"] and "pas tout fait" in r,
         "réussite partielle annoncée comme partielle")
del appels[:]
r = c.commande_instantanee(["Allume la télé, passe sur HDMI 2 et monte le son de trois."], annoncer=lambda *a, **k: None)
verifier(appels == ["allume la télé", "mets la télé sur hdmi 2", "monte le son de trois sur la télé"]
         and "hdmi" in r.lower() and "pas tout fait" in r,
         "HDMI non compris : dit ; le son (qui dépend de la télé allumée, pas de HDMI) est monté")
verifier(plan("Allume la télé, passe sur HDMI 2 et monte le son de trois.")["etapes"][2]["depend"] == 0,
         "le son dépend de l'allumage de la télé")
journal = []
pl = {"type": "plan", "ignorees": [], "etapes": [{"t": "a", "libre": False, "depend": None},
                                                 {"t": "b", "libre": False, "depend": None},
                                                 {"t": "c", "libre": False, "depend": 1}]}
rep, n = M.executer(pl, lambda t: (journal.append(t), "Impossible." if t == "b" else "Fait " + t + ".")[1])
verifier(journal == ["a"] + ["b"] and n == 1 and "Fait a" in rep and "pas tout fait" in rep,
         "échec d'une étape : l'indépendante est faite, la dépendante non")
attente = []
rep, n = M.executer(pl, lambda t: (attente.append(t), "Dites oui pour confirmer.")[1], lambda: bool(attente))
verifier(attente == ["a"] and "après votre réponse" in rep, "confirmation en attente : on s'arrête, le reste est annoncé")
rep, n = M.executer({"type": "plan", "ignorees": [], "etapes": [{"t": "x", "libre": False, "depend": None},
                                                                  {"t": "y", "libre": False, "depend": None}]},
                    lambda t: None)
verifier(rep is None and n == 0, "aucune étape comprise : rien fait, la phrase peut aller à l'assistant")
c._commande_instantanee = vrai
# ---------------------------------------------------------------- 5. contexte : juste après la télé, le son de la télé
verifier(M.contexte_tele("Monte le son de cinq", "allume la télé du salon", 100, 130) == "monte le son de cinq sur la télé",
         "« allume la télé » puis « monte le son de cinq » : la télé")
verifier(M.contexte_tele("Monte le son de cinq", "allume la télé", 100, 200) is None, "plus d'une minute après : le PC")
verifier(M.contexte_tele("Monte le son de Spotify", "allume la télé", 100, 130) is None, "autre appareil nommé : inchangé")
verifier(M.contexte_tele("Monte le son", "ouvre chrome", 100, 130) is None, "commande d'avant sans télé : le PC")
verifier(M.contexte_tele("Monte le son de la télé", "allume la télé", 100, 130) is None, "télé déjà nommée : inchangé")
# ---------------------------------------------------------------- 6. vitesse : les commandes simples restent rapides
debut = time.perf_counter()
for _ in range(200):
    plan("Ouvre Chrome")
    plan("Mets le volume à quinze")
ms = (time.perf_counter() - debut) * 1000 / 400
verifier(ms < 3, f"analyse d'une commande simple : {ms:.2f} ms (< 3 ms)")

print(f"\n{sum(ok)}/{len(ok)} vérifications réussies")
sys.exit(0 if all(ok) else 1)
