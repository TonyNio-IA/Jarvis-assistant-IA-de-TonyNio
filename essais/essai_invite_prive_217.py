# -*- coding: utf-8 -*-
"""Mode invité : rappels privés, agenda personnel et résumé du jour ne sont ni lus, ni modifiés, ni effacés.
Les minuteurs, les dates ordinaires et le partage entre membres du foyer ne changent pas.
Foyer entièrement fictif, dans le bac à sable."""
import contextlib, datetime, io, json, os, sys, tempfile, time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_profils as p, jarvis_foyer as fo, jarvis_famille as fa, jarvis_memoire as M, jarvis_extras as X
import jarvis_agenda as ag
c = b.c
for chemin in (p.FICHIER, p.DOSSIER, c.FICHIER_RAPPELS, fa.FICHIER_RAPPELS_FAITS, fo.FICHIER_CALENDRIER, M.FICHIER):
    assert Path(chemin).resolve().is_relative_to(Path(tempfile.gettempdir()).resolve()), "chemin hors du bac à sable"
_notes = []


def verifier(nom, cond, detail=""):
    _notes.append(bool(cond))
    print("OK   " if cond else "RATÉ", nom, "" if cond else repr(detail)[:230])


def dire(q):
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([q]) or "")


def etat():
    return [Path(f).read_bytes() if os.path.exists(f) else None for f in (c.FICHIER_RAPPELS, fo.FICHIER_CALENDRIER, fa.FICHIER_RAPPELS_FAITS)]


def prive(r):
    return "invité" in r.lower()


p.PRINCIPAL.update(prenom="Alix", nom="Alix", salut=" Alix")
with open(p.FICHIER, "w", encoding="utf-8") as f:
    json.dump({"profils": {"maelle": {"prenom": "Maëlle", "enfant": False}}}, f)
# 3 jours plus tard à 10 h, et demain à 10 h : jamais à cheval sur minuit
demain = (datetime.datetime.now() + datetime.timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0).timestamp()
c._ecrire_rappels([{"quand": demain, "message": "Rappel : biopsie.", "pour": "Alix"},
                   {"quand": demain + 60, "message": "Rappel : saxophone.", "foyer": True},
                   {"quand": demain + 120, "message": "Il est 10 heures, c'est l'heure de te réveiller.", "alarme": True, "pour": "Alix"}])
fo._ecrire(fo.FICHIER_CALENDRIER, [{"quand": demain, "quoi": "orthodontiste", "pour": "", "annonces": []},
                                   {"quand": demain + 600, "quoi": "escalade", "pour": "maelle", "annonces": []}])
fa.noter_rappel_fait({"quand": time.time(), "message": "Rappel : banquier.", "pour": "Alix"})
with contextlib.redirect_stdout(io.StringIO()):
    M.noter_echange("où est le coffret", "Derrière le buffet fictif.")
SECRETS = ("biopsie", "saxophone", "orthodontiste", "escalade", "banquier", "coffret", "buffet", "notaire", "maëlle", "10 heures")


def agenda_relie(debut, fin):
    d = datetime.datetime.fromtimestamp(demain)
    return [{"debut": d, "fin": d, "titre": "notaire", "journee": False, "lieu": ""}] if debut <= d < fin else []


avec_agenda = patch.object(ag, "evenements", side_effect=agenda_relie)
avec_agenda.start()
# --- avant : les membres autorisés ont accès (sinon les refus ne prouveraient rien)
verifier("Alix lit ses rappels", all(x in dire("quels sont mes rappels") for x in ("biopsie", "saxophone")))
r = dire("qu'est-ce qu'on a demain")
verifier("Alix lit le calendrier du foyer et son agenda", all(x in r for x in ("orthodontiste", "escalade", "notaire")), r)
verifier("résumé du jour d'Alix", all(x in fa.note_resume(c._rappels_du_jour(1)) for x in ("banquier", "coffret", "biopsie")))
# Un rappel posé juste avant : « annule » ou une correction dits par l'invité ne doivent pas le viser.
dire("rappelle-moi demain à 18 heures de signer le bail")
avant, jour = etat(), datetime.date.today()
dire("active le mode invité")
verifier("mode invité actif", X.invite())

for q in ("quels sont mes rappels", "liste les rappels", "mes rappels de demain", "est-ce que j'ai un rappel pour la biopsie",
          "cherche dans mes rappels la biopsie", "quelles sont mes alarmes", "qu'est-ce qu'on a demain",
          "quel est mon prochain rendez-vous", "quel est le programme de maëlle", "montre-moi mon agenda",
          "j'ai quoi demain", "c'est quand mon prochain rendez-vous", "qu'est-ce qu'on a fait aujourd'hui",
          "résume ma journée", "annule tous mes rappels", "annule mes alarmes", "supprime le rappel biopsie",
          "rappelle-moi demain à 8 heures de courir", "réveille-moi demain à 7 heures",
          "j'ai piano demain à 15 h", "supprime le rendez-vous orthodontiste"):
    r = dire(q)
    verifier("refus clair : " + q, prive(r) and not any(s in r.lower() for s in SECRETS), r)
for q in ("annule", "ajoute au calendrier que j'ai piano demain à 15 h", "non, à 19 heures", "annule l'orthodontiste", "annule l'escalade de maëlle", "maëlle a piano demain à 15 h",
          "c'est quand l'orthodontiste", "c'est quand le notaire", "bonjour", "bonne nuit", "non"):
    r = dire(q)
    verifier("aucun indice : " + q, not any(s in r.lower() for s in SECRETS) and "rappel" not in r.lower().replace("aux rappels", ""), r)
    with contextlib.redirect_stdout(io.StringIO()):
        c._attente = None
r = fa.note_resume(c._rappels_du_jour(1))
verifier("la consigne du résumé ne contient rien de privé", not any(s in r.lower() for s in SECRETS), r)
verifier("la consigne du résumé dit le refus", "invité" in r, r)
verifier("rien modifié ni effacé", etat() == avant and datetime.date.today() == jour)

# --- les minuteurs et les dates ordinaires restent
r = dire("minuteur pâtes 10 minutes")
verifier("l'invité pose un minuteur", "pâtes" in r and not prive(r), r)
r = dire("combien de temps pour les pâtes")
verifier("l'invité suit le minuteur", "minute" in r and not prive(r), r)
r = dire("où en sont les minuteurs")
verifier("l'invité liste les minuteurs", "pâtes" in r and not prive(r), r)
dire("minuteur de 3 minutes")
r = dire("liste les minuteurs")
verifier("liste des minuteurs sans aucun rappel", not any(s in r.lower() for s in SECRETS), r)
dire("annule le minuteur des pâtes")
verifier("l'invité annule le minuteur", not any(x.get("nom") == "pâtes" for x in c._lire_rappels()))
r = dire("rappelle-moi dans 20 minutes de sortir le plat")
verifier("compte à rebours avec un texte : accepté", not prive(r) and any("plat" in x["message"] for x in c._lire_rappels()), r)
dire("annule")
verifier("l'invité annule celui qu'il vient de poser", not any("plat" in x["message"] for x in c._lire_rappels()))
for q in ("quel jour sommes-nous", "dans combien de jours c'est Noël", "quelle heure est-il"):
    r = dire(q)
    verifier("toujours répondu : " + q, r and not prive(r), r)
verifier("la tablette d'un membre garde ses rendez-vous", [x["quoi"] for x in fo.evenements_a_venir("maelle", 3 * 86400)] == ["escalade"])

# --- retour des membres autorisés
dire("désactive le mode invité")
verifier("mode invité quitté", not X.invite())
r = dire("quels sont mes rappels")
verifier("Alix retrouve tout", all(x in r for x in ("biopsie", "saxophone", "bail")), r)
r = dire("c'est quand le notaire")
verifier("Alix retrouve son agenda", "notaire" in r, r)
dire("c'est Maëlle")
r = dire("qu'est-ce qu'on a demain")
verifier("Maëlle partage le calendrier du foyer", "orthodontiste" in r and "escalade" in r, r)
r = dire("quels sont mes rappels")
verifier("Maëlle entend le rappel du foyer, pas ceux d'Alix", "saxophone" in r and "biopsie" not in r, r)
jour = datetime.datetime(2027, 1, 1, 12)
avec_dates = [{"quand": jour.timestamp(), "pour": "Alix", "message": "privé"},
              {"quand": jour.timestamp()+100, "pour": "Maëlle", "message": "personnel"},
              {"quand": jour.timestamp()+200, "foyer": True, "message": "foyer"},
              {"quand": jour.replace(year=2028).timestamp(), "message": "autre année"}]
with patch.object(c, "_lire_rappels", return_value=avec_dates), patch.object(time, "time", return_value=jour.timestamp()-86400):
    verifier("bonne nuit : le premier rappel est celui du profil ou du foyer, année comprise",
             [r["message"] for r in c._rappels_du_jour(1)] == ["personnel", "foyer"])
avec_agenda.stop()
p.activer(None)
print(f"{sum(_notes)} / {len(_notes)} essais réussis.")
sys.exit(0 if all(_notes) else 1)
