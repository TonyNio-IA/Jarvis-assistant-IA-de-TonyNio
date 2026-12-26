# -*- coding: utf-8 -*-
"""2.23 (lot 39) : une routine créée se lance avec « lance la routine… », listes et souvenirs corrigés dans la foulée,
place du disque, multiples, voix, navigateur. Tout dans le bac à sable."""
import contextlib
import io
import sys
import bac_a_sable as bac
c = bac.c
rates = 0
import jarvis_fenetres
jarvis_fenetres.fenetres = lambda *a, **k: []
c._menu_demarrer = lambda rafraichir=False: {"calculatrice": ("Calculatrice", "C:\\Faux\\Calculatrice.lnk")}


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


r = dire("crée une routine détente qui met le volume à 30 puis ouvre la calculatrice")
ok("« qui met… puis ouvre… » : les verbes sont gardés", "mets le volume à 30" in r and "ouvre la calculatrice" in r, r)
ok("la routine est gardée", "gardé" in dire("oui"))
for t in ("lance la routine détente", "lance détente", "démarre ma routine détente"):
    r = dire(t)
    ok(t, "pas de routine" not in r and r != "None", r)
r = dire("lance la routine jardin")
ok("une routine inconnue : dit clairement", "jardin" in r and "routine" in r, r)
neuf()
dire("retiens que ma voiture est garée au parking nord")
r = dire("corrige, elle est garée au parking sud")
ok("souvenir corrigé dans la foulée", "sud" in r, r)
r = dire("où est garée ma voiture")
ok("et redit corrigé", "sud" in r and "nord" not in r, r)
neuf()
dire("ajoute deux paquets de pâtes à la liste de courses")
r = dire("enlève les pâtes")
ok("« enlève les pâtes » juste après l'ajout", "pâtes" in r and "liste" in r, r)
dire("ajoute du lait à la liste de courses")
r = dire("enlève la musique")
ok("« enlève la musique » ne touche pas à la liste", "liste" not in r, r)
for t, mot in (("combien de place il reste sur mon disque", "disque"), ("quelle place reste-t-il sur le PC", "disque"), ("quel est le septième multiple de 8", "56"),
               ("c'est quoi le 12e multiple de 15", "180"), ("c'est quoi les multiples de 9", "81"), ("ferme les onglets à droite", "clic droit"),
               ("change la couleur du réacteur en bleu", "bleu"), ("mets ta voix plus basse", "olume")):
    neuf()
    r = dire(t)
    ok(t, mot in r, r)
for t in ("lance la calculatrice mais pas maintenant", "mets le son à 30 % mais pas maintenant"):
    neuf()
    r = dire(t)
    ok("rien n'est fait : " + t, "ouvre" not in r and "Volume à" not in r, r)
import jarvis_prive
import jarvis_urgences
for t in ("j'ai Gemini qui ne répond pas", "la lumière du salon ne répond plus", "mon assistant ne répond pas"):
    ok("pas une urgence : " + t, jarvis_urgences.genre(t) is None, jarvis_urgences.genre(t))
ok("toujours une urgence", jarvis_urgences.genre("ma grand-mère est par terre et ne répond plus") == "medical")
for t in ("ne me donne pas le rapport", "pas de rapport avant l'heure"):
    ok("rien à voir avec les envois : " + t, jarvis_prive.genre(t) is None, jarvis_prive.genre(t))
ok("un vrai refus reste un refus", jarvis_prive.genre("n'envoie rien à ton créateur") == "refus" and jarvis_prive.genre("arrête d'envoyer des rapports") == "refus")
print("TOUT EST BON" if not rates else f"{rates} RATÉ(S)")
sys.exit(1 if rates else 0)
