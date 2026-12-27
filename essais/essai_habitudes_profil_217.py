# -*- coding: utf-8 -*-
"""2.17 (objectif 14) : l'apprentissage local des habitudes se règle par profil, se consulte et s'efface à la voix.
Rien n'est programmé sans « oui » (inchangé). Fausse horloge, profils fictifs, bac à sable : aucun vrai fichier."""
import contextlib, datetime, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_STYLE_ESSAI"] = "naturel"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
    import jarvis_initiative as I
ok = []
HORLOGE = [0.0]
PROFIL = ["alix"]
I.maintenant = lambda: HORLOGE[0]
I._profil = lambda: PROFIL[0]
I._vous = lambda: False
I._empeche = lambda enfant=False, invite=False: bool(enfant or invite)
ATTENTE = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:300]})" if not cond else ""), flush=True)


def a(jour, h, m=0):
    return datetime.datetime(2026, 12, 4, h, m).timestamp() + jour * 86400


def demande(phrase, ts):
    HORLOGE[0] = ts
    ATTENTE.clear()
    return I.apres(phrase, "Réponse fictive.", ATTENTE.append)


def vus(profil):
    return I._lire().get("profils", {}).get(profil, {}).get("vus", {})


def moteur(q):
    del b.bloque[:]
    with contextlib.redirect_stdout(io.StringIO()):
        r = b.essayer(q)
    return str(r[1]), list(r[2])


# Comparer au vrai dossier de cette séance, y compris si le chemin temporaire
# est personnalisé. Refuser toute suppression avant cette vérification.
import tempfile
racine = os.path.realpath(tempfile.gettempdir())
journal = os.environ.get("JARVIS_JOURNAL_ESSAI")
dossier = os.path.realpath(os.path.dirname(journal) if journal else b.DOSSIER)
chemin = os.path.realpath(I._chemin())
attendu = os.path.join(dossier, "initiative.json")
dans_essai = (chemin == attendu and os.path.commonpath((dossier, racine)) == racine
              and dossier != racine and os.path.basename(dossier).startswith(
                 "jarvis-essais-" if journal else "jarvis-bac-a-sable-"))
verifier(dans_essai, "le fichier des habitudes est celui de l'essai", chemin)
if not dans_essai:
    raise SystemExit(1)
if os.path.exists(chemin):
    os.remove(chemin)

# 1. Rien de noté : c'est dit
HORLOGE[0] = a(0, 8)
r = I.commande("qu'est-ce que je te demande le plus souvent")
verifier(r and "aucune habitude sur ce profil" in r and "météo, les actualités ou l'agenda" in r, "rien de noté : dit, avec ce qui est noté d'ordinaire", r)

# 2. Des demandes sont notées pour ce profil seulement, puis consultées
for j in (0, 3, 4):
    demande("quelle est la météo", a(j, 8, 5))
demande("les infos du jour", a(4, 19))
HORLOGE[0] = a(4, 20)
r = I.commande("Jarvis, qu'est-ce que je te demande le plus souvent ?")
verifier(r and "la météo 3 fois, plutôt le matin" in r and "les actualités 1 fois, plutôt le soir" in r and "reste sur ce PC" in r, "résumé des habitudes notées", r)
r = I.commande("quelles habitudes tu as remarquées")
verifier(r and "la météo 3 fois" in r, "« quelles habitudes tu as remarquées »", r)
r = I.commande("à quelle heure je te demande la météo d'habitude")
verifier(r and "plutôt le matin, vers 8 heures : 3 fois" in r, "heure habituelle d'une habitude notée", r)
r = I.commande("à quelle heure je lance un programme fictif d'habitude")
verifier(r and "Je ne retiens pas ça" in r, "ce qui n'est pas noté : dit honnêtement", r)
r = I.commande("propose-moi une routine")
verifier(r and "la météo 3 fois" in r and "crée une routine" in r and not ATTENTE, "« propose-moi une routine » : résumé, rien de programmé", r)
PROFIL[0] = "bao"
r = I.commande("qu'est-ce que je te demande le plus souvent")
verifier(r and "aucune habitude sur ce profil" in r, "un autre profil ne voit pas les habitudes du premier", r)

# 3. Refus par profil : plus rien n'est noté pour lui, l'autre profil continue
r = I.commande("arrête d'apprendre mes habitudes")
verifier(r and "je ne note plus tes habitudes sur ce profil" in r, "refus dit", r)
demande("quelle est la météo", a(5, 8))
verifier(not vus("bao"), "profil qui a refusé : rien n'est noté", vus("bao"))
r = I.commande("qu'est-ce que je te demande le plus souvent")
verifier(r and "Je ne note pas tes habitudes sur ce profil" in r, "consultation après refus : dit", r)
PROFIL[0] = "alix"
demande("quelle est la météo", a(5, 8))
verifier(len(vus("alix").get("meteo", [])) == 4, "l'autre profil est toujours noté", vus("alix"))
for q in ["ne retiens plus mes habitudes", "je ne veux plus que tu notes mes habitudes", "cesse d'observer mes habitudes", "n'apprends pas mes habitudes"]:
    PROFIL[0] = "cleo"
    I.commande("tu peux apprendre mes habitudes")
    r = I.commande(q)
    verifier(r and "ne note plus" in r and I._lire()["profils"]["cleo"]["observer"] is False, f"« {q} » : refus enregistré", r)

# 4. Accord explicite : on renote, et ce qui est gardé est expliqué
PROFIL[0] = "bao"
r = I.commande("tu peux apprendre mes habitudes")
verifier(r and "je note seulement" in r and "rien n'est programmé sans ton accord" in r, "accord : ce qui est noté et la règle du oui sont dits", r)
demande("quelle est la météo", a(6, 8))
verifier(len(vus("bao").get("meteo", [])) == 1, "après accord : de nouveau noté", vus("bao"))

# 5. Le oui reste obligatoire : 4 jours à la même heure → une proposition, rien de créé sans confirmation
PROFIL[0] = "dan"
textes = [demande("quelle est la météo", a(j, 8)) for j in (0, 1, 2, 3)]
verifier(textes[-1].strip() and len(ATTENTE) == 1 and not any(t.strip() for t in textes[:3]), "proposition au 4e jour, en attente d'un oui", textes)
import jarvis_routines_prog as RP
verifier(not os.path.exists(RP.FICHIER) or "météo" not in open(RP.FICHIER, encoding="utf-8").read(), "aucune routine programmée sans oui")

# 6. Oublier : seulement ce profil, par le moteur entier
PROFIL[0] = "alix"
HORLOGE[0] = a(6, 9)
r, effets = moteur("oublie mes habitudes")
verifier("J'ai effacé les 5 moments" in r and not vus("alix") and not effets, "« oublie mes habitudes » efface les moments notés de ce profil", (r, vus("alix")))
verifier(len(vus("dan").get("meteo", [])) == 4 and len(vus("bao").get("meteo", [])) == 1, "les autres profils gardent les leurs", (vus("dan"), vus("bao")))
r, _ = moteur("oublie mes habitudes")
verifier("Je n'avais retenu aucune de tes préférences" in r, "plus rien à effacer : réponse d'avant", r)
r, _ = moteur("oublie mes préférences")
verifier("habitudes" not in r, "« oublie mes préférences » ne touche pas aux habitudes notées", r)

# 7. Par le moteur entier ; invité ou enfant : rien
PROFIL[0] = "dan"
for q, mot in [("qu'est-ce que je te demande le plus souvent", "la météo 4 fois"), ("arrête d'apprendre mes habitudes", "ne note plus"),
               ("tu peux apprendre mes habitudes", "je note seulement"), ("propose-moi une routine", "crée une routine"),
               ("à quelle heure je lance un programme fictif d'habitude", "Je ne retiens pas ça")]:
    r, effets = moteur(q)
    verifier(mot in r and not effets, f"moteur : « {q} »", (r, effets))
I._empeche = lambda enfant=False, invite=False: True
r = I.commande("qu'est-ce que je te demande le plus souvent")
verifier(r and "Je ne note aucune habitude" in r, "invité, enfant ou jeu : rien n'est lu ni noté", r)
I._empeche = lambda enfant=False, invite=False: bool(enfant or invite)

I._vous = lambda: True
r = I.commande("arrête d'apprendre mes habitudes")
verifier(r and "je ne note plus vos habitudes" in r and "dites" in r, "vouvoiement respecté", r)
I._vous = lambda: False
I.commande("tu peux apprendre mes habitudes")

# 8. Voisins : les réglages d'avant et les phrases qui ne sont pas pour ici
r = I.commande("arrête tes propositions")
verifier(r and "ne te proposerai plus rien" in r, "« arrête tes propositions » inchangé", r)
r = I.commande("tu peux de nouveau me proposer des choses")
verifier(r and "quand je remarquerai une habitude" in r, "« tu peux de nouveau me proposer » inchangé", r)
for q in ["à quelle heure je dois partir", "quand est-ce que je pars en vacances", "note mes courses", "retiens que j'aime le café", "à quelle heure j'ai rendez-vous",
          "apprends-moi l'anglais", "quelles sont mes habitudes", "à quelle heure je me lève d'habitude", "propose-moi un film", "quand je lance un jeu mets le mode jeu"]:
    verifier(I.commande(q) is None, f"« {q} » : laissé au reste de Jarvis", I.commande(q))

# 9. Un refus du disque ne doit pas produire un accord fictif ni programmer de routine.
from unittest.mock import patch
PROFIL[0] = "alix"
demande("quelle est la météo", a(7, 8))
avant = I._lire()
with patch.object(I.jarvis_donnees, "ecrire_json_ou_erreur", side_effect=OSError("disque fictif plein")):
    for phrase in ("arrête d'apprendre mes habitudes", "tu peux apprendre mes habitudes",
                   "arrête tes propositions", "tu peux de nouveau me proposer des choses"):
        r = I.commande(phrase)
        verifier("pas pu enregistrer" in r, "échec d’écriture signalé : " + phrase, r)
    r, effets = moteur("oublie mes habitudes")
    verifier("pas pu effacer" in r and not effets, "aucun effacement annoncé à tort", r)
    with patch.object(I, "habitude", return_value=("08:00", [0, 1, 2], "matin")):
        r = demande("quelle est la météo", a(8, 8))
        verifier(not r and not ATTENTE, "écriture refusée : aucune proposition ni attente", r)
verifier(I._lire() == avant, "aucune modification des profils après les écritures refusées")

print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
