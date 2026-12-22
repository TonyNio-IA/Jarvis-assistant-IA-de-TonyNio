# -*- coding: utf-8 -*-
"""1.74 - Claude ne répond pas à cause du compte : vraie raison, une seule fois, une seule action ; puis court ;
secours silencieux ; « oui » tardif (écrit). Bac à sable : rien ne se passe sur le PC."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_claude as j
import jarvis_commandes as c
import jarvis_reglages_ui as r
import jarvis_assistants
import jarvis_enfant
import jarvis_extras
import jarvis_personnalite
import jarvis_conversation
sys.stdout.reconfigure(encoding="utf-8")
ok = total = 0


def verifier(bon, quoi):
    global ok, total
    total += 1
    ok += bool(bon)
    print("OK " if bon else "NON", quoi)


ouvertures = []
r.ouvrir = lambda: ouvertures.append(r._fenetre.pop("page", None))
j.CLAUDE_EXE = __file__
jarvis_assistants.utilisable_maintenant = lambda: False
jarvis_assistants.reponse_action = lambda *a, **k: None
jarvis_personnalite.vouvoiement = lambda: False
j.recherche_seule = lambda d: None
ETAT = {"v": "ok"}
_VRAIE_LECTURE = j.etat_compte_claude
j.etat_compte_claude = lambda force=False: ETAT["v"]


class Faux:
    def demander(self, message, *a, **k):
        return j.message_limite(), True


def zero():
    j.claude = Faux()
    j._derniers_messages.clear()
    j._limite_connue.update(message="", quand=0.0)     # 2.17 : la limite est mémorisée 5 minutes, chaque cas repart de zéro
    j._proposition.update(action=None, fin=0.0)
    c._attente = None
    del ouvertures[:]


Q = "raconte-moi l'histoire de Rome"
# ---------- A. vraie limite ----------
zero()
rep, err = j.demander_avec_secours(Q, Q)
verifier(err and rep.startswith("Claude a atteint sa limite") and "dis oui" in rep and rep.count("oui") == 1,
         "limite, 1re fois : raison + une seule action -> " + rep)
verifier(len(rep) < 200, f"… message court ({len(rep)} caractères, 320 avant)")
verifier(j.claude_indisponible(rep) and c.confirmation_en_attente(), "… compte comme « Claude indisponible », « oui » attendu")
dits = [j.demander_avec_secours(Q, Q)[0] for _ in range(6)]
verifier(set(dits) == {"Claude est encore à sa limite. Dis « branche Gemini » pour continuer avec une IA gratuite."}, "les 6 demandes suivantes : seulement « " + dits[0] + " »")
verifier(all(j.claude_indisponible(d) for d in dits), "… toujours reconnues comme « Claude indisponible »")
j._derniers_messages["compte_limite"] = time.time() - 5 * 3600
verifier(j.demander_avec_secours(Q, Q)[0] == "Claude est encore à sa limite. Dis « branche Gemini » pour continuer avec une IA gratuite.", "5 heures après : toujours la version courte")
j._derniers_messages["compte_limite"] = time.time() - 7 * 3600
verifier("dis oui" in j.demander_avec_secours(Q, Q)[0], "7 heures après : le message complet peut être redit une fois")

# ---------- B. Claude installé mais pas relié (7abe19) ----------
zero()
ETAT["v"] = "deconnecte"
rep, err = j.demander_avec_secours(Q, Q)
verifier("pas encore relié à ton compte" in rep and "limite" not in rep and "Dis oui" in rep, "pas relié : la vraie raison -> " + rep)
t, rep2, a = b.essayer("oui")
verifier("Connecter mon compte" in str(rep2) and ouvertures == ["Assistants"], "« oui » -> réglages, bouton Connecter : " + str(rep2)[:90])
rep, err = j.demander_avec_secours(Q, Q)
verifier(rep == "Claude n'est toujours pas relié à ton compte : dis « connecte Claude », ou « branche Gemini » pour une IA gratuite.", "ensuite : " + rep)

# ---------- C. compte gratuit ----------
zero()
ETAT["v"] = "sans_abonnement"
rep, err = j.demander_avec_secours(Q, Q)
verifier("compte gratuit" in rep and "limite" not in rep and "dis oui" in rep, "compte gratuit : la vraie raison -> " + rep)
verifier(j.demander_avec_secours(Q, Q)[0] == "Claude ne marche pas avec un compte gratuit : dis « branche Gemini » pour une IA gratuite.", "ensuite : version courte")

# ---------- D. la raison change : la nouvelle est dite une fois ----------
ETAT["v"] = "ok"
rep, err = j.demander_avec_secours(Q, Q)
verifier(rep.startswith("Claude a atteint sa limite"), "la raison change (gratuit -> abonné à sa limite) : dite une fois")

# ---------- E. « oui » tardif, demande écrite (7abe19 : « oui » parti vers Claude) ----------
zero()
rep, err = j.demander_avec_secours(Q, Q)
c._attente = None                                      # les 20 secondes sont passées
rep, err = j.demander_avec_secours("oui", "oui")
verifier(not err and "onglet Assistants" in rep and ouvertures == ["Assistants"], "« oui » après 20 s : les assistants s'ouvrent -> " + rep[:70])
rep, err = j.demander_avec_secours("oui", "oui")
verifier("pas de question en attente" in rep and len(ouvertures) == 1, "un 2e « oui » ne rouvre rien")
from unittest.mock import patch
import jarvis_actions_ia as actions
for vous, accord, dire, demande in [(True, "votre accord", "Dites oui", "votre demande"),
                                   (False, "ton accord", "Dis oui", "ta demande")]:
    with patch.object(jarvis_personnalite, "vouvoiement", return_value=vous):
        verifier(demande in j.rattrapage_local("oui"), "réponse sans question adaptée au profil")
        for commandes in ["FAIRE: installe Firefox", "FAIRE: installe Firefox\nFAIRE: installe VLC"]:
            attente, executees = [], []
            _, annonce = actions.executer(commandes, executees.append, confirmer=attente.append)
            verifier(accord in annonce and dire in annonce and len(attente) == 1 and not executees,
                     "accord adapté avant toute action " + str(annonce))
zero()
j.demander_avec_secours(Q, Q)
c._attente = None
for mot in ("Ouais.", "ok", "d'accord", "vas-y"):
    j._proposition.update(action=j._montrer_assistants, fin=time.time() + 300)
    verifier("onglet Assistants" in j.demander_avec_secours(mot, mot)[0], f"« {mot} » accepté comme un oui")
j._proposition.update(action=j._montrer_assistants, fin=time.time() + 300)
del ouvertures[:]
verifier("onglet Assistants" not in j.demander_avec_secours("non", "non")[0] and not ouvertures, "« non » n'ouvre rien")
j._proposition.update(action=j._montrer_assistants, fin=time.time() - 1)
verifier("onglet Assistants" not in j.demander_avec_secours("oui", "oui")[0], "« oui » après 5 minutes : plus de proposition")

# ---------- F. vouvoiement, enfant, invité ----------
zero()
jarvis_personnalite.vouvoiement = lambda: True
rep = j.demander_avec_secours(Q, Q)[0]
verifier("dites oui" in rep and "vous montrer" in rep, "vouvoiement -> " + rep[60:])
ETAT["v"] = "deconnecte"
verifier("votre compte" in j.demander_avec_secours(Q, Q)[0], "vouvoiement, pas relié")
ETAT["v"] = "ok"
jarvis_personnalite.vouvoiement = lambda: False
for nom, module, attr in (("enfant", jarvis_enfant, "actif"), ("invité", jarvis_extras, "invite")):
    zero()
    ancien = getattr(module, attr)
    setattr(module, attr, lambda: True)
    rep = j.demander_avec_secours(Q, Q)[0]
    verifier(rep == "Claude est encore à sa limite. Dis « branche Gemini » pour continuer avec une IA gratuite." and not c.confirmation_en_attente() and not j._proposition["action"],
             f"mode {nom} : jamais de proposition -> " + rep)
    setattr(module, attr, ancien)

# ---------- G. un assistant est branché : il répond, annoncé une seule fois ----------
zero()
jarvis_assistants.utilisable_maintenant = lambda: True
jarvis_assistants.demander = lambda *a, **k: ("Les marées viennent de la Lune.", "Google Gemini", None)
rep, err = j.demander_avec_secours(Q, Q)
verifier(not err and rep == "Claude n'est pas disponible, je passe par Google Gemini. Les marées viennent de la Lune.", "1re fois : " + rep)
suites = [j.demander_avec_secours(Q, Q) for _ in range(5)]
verifier(all(s == ("Les marées viennent de la Lune.", False) for s in suites), "ensuite : la réponse seule, sans parler de Claude (5 fois)")
verifier(not c.confirmation_en_attente(), "… et aucun « dis oui »")
jarvis_assistants.demander = lambda *a, **k: ("", "", None)
jarvis_assistants.pourquoi_indisponible = lambda: ""
rep = j.demander_avec_secours(Q, Q)[0]
verifier("dis oui" in rep, "l'assistant ne répond plus : la raison de Claude est alors dite (une fois) -> " + rep[:50])
jarvis_assistants.utilisable_maintenant = lambda: False

# ---------- H. autres pannes : rien de changé ----------
zero()
j.claude.demander = lambda m, *a, **k: ("Je n'arrive pas à joindre Claude.", True)
verifier(j.demander_avec_secours(Q, Q)[0] == "Je n'arrive pas à joindre Claude.", "autre panne : message inchangé")
j.claude.demander = lambda m, *a, **k: ("Voici l'histoire de Rome.", False)
verifier(j.demander_avec_secours(Q, Q) == ("Voici l'histoire de Rome.", False), "Claude répond : rien de changé")
zero()
rep = j.demander_avec_secours("x", "Réponds-moi à ma question. Quelle heure est-il ?")[0]
verifier("Il est" in rep or "heure" in rep.lower(), "pendant la limite, « … Quelle heure est-il ? » est traité en local -> " + rep[:50])

# ---------- I. lecture du compte (claude auth status simulé) ----------
import subprocess as sp
j.etat_compte_claude = _VRAIE_LECTURE


class R:
    def __init__(self, s):
        self.stdout = s


def lire(sortie=None, existe=True, erreur=None):
    j.CLAUDE_EXE = __file__ if existe else r"C:\rien\claude.exe"

    def run(*a, **k):
        if erreur:
            raise erreur
        return R(sortie)
    j.subprocess.run = run
    return j.etat_compte_claude(force=True)


for abo in ("pro", "max", "ultra", "team", "enterprise", "Pro"):
    verifier(lire(json.dumps({"loggedIn": True, "authMethod": "claude.ai", "subscriptionType": abo})) == "ok", f"abonnement {abo} : ok")
verifier(lire(json.dumps({"loggedIn": True, "authMethod": "claude.ai", "subscriptionType": "free"})) == "sans_abonnement",
         "abonnement 'free' : compte gratuit")
for abo in (None, ""):                       # 2.19 : formule non indiquée : on ne conclut rien (jamais « gratuit » à tort)
    verifier(lire(json.dumps({"loggedIn": True, "authMethod": "claude.ai", "subscriptionType": abo})) == "",
             f"abonnement {abo!r} : inconnu, on ne dit pas « gratuit » à tort")
verifier(lire(json.dumps({"loggedIn": True, "authMethod": "claude.ai", "subscriptionType": "nouvelle_formule"})) == "ok",
         "formule inconnue : on ne dit pas « gratuit » à tort")
verifier(lire(json.dumps({"loggedIn": False})) == "deconnecte", "pas connecté")
verifier(lire(json.dumps({"loggedIn": True, "authMethod": "api_key"})) == "ok", "clé d'API : pas d'abonnement à vérifier")
verifier(lire("") == "" and lire("pas du json") == "" and lire("[]") == "", "réponse vide ou illisible : on ne conclut rien")
verifier(lire("{}", erreur=sp.TimeoutExpired("claude", 20)) == "", "claude ne répond pas : on ne conclut rien")
verifier(lire("{}", existe=False) == "absent", "Claude pas installé")
j._compte.update(quand=time.time(), etat="deconnecte")
j.subprocess.run = lambda *a, **k: (_ for _ in ()).throw(AssertionError("ne doit pas être relancé"))
verifier(j.etat_compte_claude() == "deconnecte", "résultat gardé 5 minutes (pas de nouvelle vérification à chaque demande)")
j._compte["quand"] = 0.0
ETAT["v"] = ""
j.etat_compte_claude = lambda force=False: ETAT["v"]
verifier(j.message_limite().startswith("Claude a atteint sa limite"), "compte illisible + erreur de limite : message de limite")
verifier("ultra" in jarvis_conversation._ABONNEMENTS, "mode conversation : l'abonnement Ultra est accepté")
print(f"\n{ok} / {total} essais réussis.")
sys.exit(0 if ok == total else 1)          # un échec doit se voir dans tout_verifier
