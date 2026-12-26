# -*- coding: utf-8 -*-
"""2.23 (lots 40, 42 et 43) : ce qui ratait encore dans la fenêtre virtuelle le 26/12, surtout une question de Jarvis
laissée sans réponse qui gâchait la demande suivante. Tout dans le bac à sable, météo simulée."""
import contextlib
import datetime
import io
import sys
import bac_a_sable as bac
c = bac.c
rates = 0
import jarvis_fenetres
jarvis_fenetres.fenetres = lambda *a, **k: []


def dire(t):
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([t], annoncer=lambda *a, **k: None))


def ok(nom, vrai, detail=""):
    global rates
    rates += not vrai
    print(("  ok   " if vrai else "  RATE ") + nom + ("" if vrai else "  -> " + str(detail)[:200]))


def neuf():
    c._annuler_confirmation()
    c._derniere_locale.update(texte="", quand=0.0)


PERDU = "réponse locale fiable"
# 1. une question de Jarvis attend un « oui », et on demande autre chose
for t, mot in (("est-ce que mes données sont privées", "voix"), ("est-ce que tu fonctionnes sans internet", "Internet"), ("comment je te coupe", "stop"), ("quelle heure est-il", "Il est ")):
    neuf()
    dire("combien tu coûtes")
    r = dire(t)
    ok("après une question sans réponse : " + t, mot.lower() in r.lower() and PERDU not in r, r)
neuf()
c.demander_confirmation(lambda: "FAIT")
r = dire("oui")
ok("un « oui » fait toujours l'action", "FAIT" in r, r)
neuf()
c.demander_confirmation(lambda: "FAIT")
r = dire("non")
ok("un « non » ne la fait pas", "FAIT" not in r and not c.confirmation_en_attente(), r)
neuf()
c.demander_confirmation(lambda: "FAIT")
dire("est-ce que mes données sont privées")
r = dire("oui")
ok("après une autre demande, « oui » ne refait pas l'ancienne action", "FAIT" not in r, r)

# 2. une demande mieux dite repasse par les petites réponses
neuf()
r = dire("fais-moi le résumé du matin")
ok("le résumé du matin", "Nous sommes" in r, r)

# 3. le gel : la plus basse température de la nuit, pas celle du moment
minuit = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
heures = [minuit + datetime.timedelta(hours=i) for i in range(72)]


def meteo(froid):
    return lambda *a, **k: {"hourly": {"time": [h.isoformat(timespec="minutes") for h in heures], "temperature_2m": [froid if h.hour in (5, 6) else 9 for h in heures]}}


vrai_lieu, vrai_json = c._lieu, c._json
c._lieu = lambda *a, **k: ("Lyon", 45.7, 4.8)
for froid, mot in ((-3, "Oui"), (2, "un peu de gel"), (7, "Non")):
    c._json = meteo(froid)
    neuf()
    r = dire("est-ce qu'il va geler demain")
    ok(f"gel demain, {froid} degrés", mot in r and "Lyon" in r, r)
c._json = meteo(-3)
neuf()
r = dire("est-ce qu'il va geler demain")
ok("« moins 3 degrés » se dit en toutes lettres", "moins 3 degrés" in r, r)
c._lieu, c._json = vrai_lieu, vrai_json

# 4. les autres phrases
dire("ajoute une tâche acheter des piles")
r = dire("marque acheter des piles comme fait")
ok("une tâche marquée faite sort de la liste", "enlève acheter des piles" in r, r)
for t, mot in (("active une alerte pour la pluie", "vigilances"), ("désactive l'alerte pour la pluie", "vigilances"), ("étape suivante", "Aucune recette"), ("arrête la recette", "Aucune recette"),
               ("je t'autorise", "rien à confirmer"), ("vérifie mes périphériques", "périphériques")):
    neuf()
    r = dire(t)
    ok(t, mot in r, r)
neuf()
vrai_run = c.subprocess.run
c.subprocess.run = lambda *a, **k: c.subprocess.CompletedProcess(a, 128, "", "")      # Windows : rien à fermer
r = dire("ferme les réglages")
c.subprocess.run = vrai_run
ok("« ferme les réglages » alors que rien n'est ouvert", "réglages ne sont pas ouverts" in r, r)
neuf()
dire("ouvre les paramètres")
r = dire("ceux de Jarvis")
ok("« ceux de Jarvis » : ses réglages", "mes réglages" in r, r)
print("TOUT EST BON" if not rates else f"{rates} RATÉ(S)")
sys.exit(1 if rates else 0)
