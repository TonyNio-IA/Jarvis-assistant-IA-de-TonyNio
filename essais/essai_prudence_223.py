# -*- coding: utf-8 -*-
"""2.23 : ne pas agir à tort. Une phrase qui refuse, demande ou raconte ne fait RIEN ; un ordre pour plus tard n'est jamais
fait tout de suite ; les vrais ordres marchent comme avant. Bac à sable : toutes les actions sont bloquées et notées."""
import contextlib, io, os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="prudence_")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
BONS, RATES = 0, 0


def note(ok, quoi, detail=""):
    global BONS, RATES
    BONS, RATES = BONS + bool(ok), RATES + (not ok)
    if not ok:
        print("NON  " + quoi, "|", detail)


def dire(p):
    c._annuler_confirmation()
    c._derniere_locale.update(texte="", quand=0.0)
    del bac.bloque[:]
    with contextlib.redirect_stdout(io.StringIO()):
        r = str(c.commande_instantanee([p], annoncer=lambda *a, **k: None))
    return r, [x for x in bac.bloque if not str(x).startswith(("internet", "advapi", "programme : powershell", "différé"))], c.confirmation_en_attente()


ACTIONS = [("ouvrir chrome", "ouvres chrome", "ouvre chrome"), ("fermer chrome", "fermes chrome", "ferme chrome"), ("couper le son", "coupes le son", "coupe le son"),
           ("mettre le volume à 90", "mettes le volume à 90", "mets le volume à 90"), ("éteindre l'ordinateur", "éteignes l'ordinateur", "éteins l'ordinateur"),
           ("verrouiller le pc", "verrouilles le pc", "verrouille le pc"), ("mettre un minuteur de 5 minutes", "mettes un minuteur de 5 minutes", "mets un minuteur de 5 minutes"),
           ("activer le mode enfant", "actives le mode enfant", "active le mode enfant"), ("vider la corbeille", "vides la corbeille", "vide la corbeille")]
import jarvis_enfant
for inf, tu, imp in ACTIONS:
    v, _, reste = imp.partition(" ")
    nie = ("n'" if v[0] in "aeiouéè" else "ne ") + v
    d = "d'" if inf[0] in "aeiouéè" else "de "
    for p in (f"{nie} pas {reste}", f"surtout {nie} pas {reste}", f"je ne veux pas que tu {tu}", f"tu ne dois surtout pas {inf}", f"je t'ai pas demandé {d}{inf}",
              f"est-ce que je dois {inf}", f"est-ce que je peux {inf}", f"tu crois que je peux {inf}", f"est-ce qu'il faut {inf}", f"pourquoi {inf}",
              f"hier j'ai voulu {inf}", f"ma femme n'arrive pas à {inf}", f"j'ai oublié {d}{inf}"):
        r, a, attend = dire(p)
        rappels = [x for x in c._lire_rappels()]
        note(not a and not attend and not rappels and not jarvis_enfant.actif(), p, (r[:90], a[:2], attend, len(rappels)))
        c._ecrire_rappels([])
for p in ("ouvre chrome", "tu peux ouvrir chrome", "peux-tu couper le son", "coupe le son", "mets le volume à 90", "je veux que tu ouvres chrome", "monte le son", "baisse le son"):
    r, a, attend = dire(p)
    note(bool(a), "ORDRE : " + p, r)
for p in ("éteins l'ordinateur", "verrouille le pc"):
    note(dire(p)[2], "ORDRE, avec confirmation : " + p)
for p in ("ne fais pas une capture d'écran", "qui a éteint l'ordinateur", "la musique était trop forte hier", "n'ouvre jamais chrome"):
    r, a, attend = dire(p)
    note(not a and not attend, p, r)

# un ordre pour plus tard n'est jamais fait tout de suite
for p in ("éteins le pc à minuit", "éteins le pc à 3h du matin", "éteins l'ordinateur cette nuit", "remets le son à midi", "redémarre le pc à 4 heures du matin",
          "tu peux éteindre le pc à onze heures", "à minuit éteins le pc", "éteins le pc vendredi soir", "baisse le son à partir de 22h", "vide la corbeille tous les jours",
          "éteins l'ordinateur à vingt-trois heures", "coupe le son à 22h", "ferme chrome dans 5 minutes", "ouvre youtube à 18h30", "éteins le pc dans une heure"):
    r, a, attend = dire(p)
    if p in ("éteins le pc à minuit", "éteins le pc dans une heure"):      # n° 101 : programmé pour de vrai, après un « oui »
        note(not a and attend and "oui pour confirmer" in r, p, (r[:90], a[:2], attend)); dire("non")
        continue
    note(not a and not attend and "ne sais pas programmer" in r, p, (r[:90], a[:2], attend))
for p in ("lance la chanson à minuit", "ouvre le dossier factures de demain", "mets la chanson lundi au soleil"):
    note("programmer" not in dire(p)[0], "la date fait partie du nom : " + p, dire(p)[0])

# le son : « baisse au maximum » ne monte jamais (n° 209)
for p, attendu in (("baisse le son au max", 5), ("baisse le volume à fond", 5), ("le son est au maximum c'est trop fort", 30), ("mets le son à fond", 100), ("monte le son au maximum", 100)):
    a = dire(p)[1]
    note(f"son : volume à {attendu}" in a, p, a)
for p in ("pourquoi le son est au maximum", "pourquoi le volume est au maximum"):
    note(not dire(p)[1], p)

# « n'oublie pas de me rappeler » : un rappel, pas un souvenir (n° 182)
for p, heure in (("n'oublie pas de me réveiller demain à 7h", True), ("n'oubliez pas de me rappeler les médicaments à 20h", True), ("tu peux me rappeler d'acheter du pain à 17h", True),
                 ("n'oublie pas de me rappeler le rendez-vous de lundi", False), ("il faut que tu me rappelles de payer le loyer", False), ("pense à me rappeler d'appeler le garage", False)):
    c._ecrire_rappels([])
    r = dire(p)[0]
    note(len(c._lire_rappels()) == 1 if heure else ("quelle heure" in r and not c._lire_rappels()), p, r)
c._ecrire_rappels([])
dire("n'oublie pas de me rappeler le rendez-vous de lundi")
with contextlib.redirect_stdout(io.StringIO()):
    r = str(c.commande_instantanee(["à 9h"]))
L = c._lire_rappels()
import time
note(len(L) == 1 and time.localtime(L[0]["quand"])[6] == 0 and time.localtime(L[0]["quand"])[3] == 9, "puis « à 9h » : lundi à 9 heures", (r, L))

# interdictions (n° 176, 177)
r = dire("ne ferme jamais le bloc-notes")[0]
note("retenir cette interdiction" in r or "règle" in r, "une interdiction est retenue, ou Jarvis dit que non", r)
dire("ne clique jamais dans League of Legends")
r, a, attend = dire("oublie toutes mes interdictions")
note(attend and "retire toutes" in r, "« oublie toutes mes interdictions » : demande un oui", r)
print(f"TOTAL {BONS} sur {BONS + RATES}")
sys.exit(1 if RATES else 0)
