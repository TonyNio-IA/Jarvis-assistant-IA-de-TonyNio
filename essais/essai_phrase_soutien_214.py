# -*- coding: utf-8 -*-
"""17/12/2026 : la phrase dite apres la mise a jour vers la 2.14 (choisie par TonyNio : plusieurs ordres dans une phrase,
et le soutien volontaire mis en avant) et la commande « Soutenir Jarvis » qu'elle demande de dire. Sans reseau, sans
paiement, aucun vrai reglage touche (la page, l'enfant et le profil sont simules)."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_maj
import jarvis_soutien as S

ECHECS = []
jarvis_maj.FICHIER_SUIVI = os.path.join(tempfile.mkdtemp(), "suivi.json")


def v(nom, c, d=""):
    print(("OK    " if c else "RATE  ") + nom + ((" | " + str(d)[:200]) if d and not c else ""))
    if not c:
        ECHECS.append(nom)


def phrase(depuis, actuelle, vous=False, enfant=False, invite=False):
    import jarvis_enfant
    import jarvis_extras
    jarvis_maj._vous = lambda: vous
    jarvis_enfant.actif = lambda: enfant
    jarvis_extras.invite = lambda: invite
    return jarvis_maj.phrase_de_version(depuis, actuelle)


tu = phrase("2.13", "2.14")
v("2.13 -> 2.14 : phrase choisie (tutoiement)", tu.startswith("Tu peux maintenant me donner plusieurs ordres dans une même phrase."), tu)
v("elle met le soutien en avant, volontaire et gratuit", "Soutenir Jarvis" in tu and "volontaire" in tu and "reste gratuit" in tu, tu)
v("elle finit par « quoi de neuf ? »", tu.endswith("quoi de neuf ?"), tu)
vous = phrase("2.13", "2.14", vous=True)
v("vouvoiement", vous.startswith("Vous pouvez maintenant") and "dites-moi : Soutenir Jarvis" in vous and "demandez-moi" in vous, vous)
v("depuis la 2.11 : la 2.14 (pas la 2.12)", phrase("2.11", "2.14") == tu, phrase("2.11", "2.14"))
v("depuis la 2.12 : la 2.14", phrase("2.12", "2.14") == tu)
v("depuis la 2.14 (deja a jour) : rien", phrase("2.14", "2.14") == "")
v("vers la 2.13 : pas la 2.14", "plusieurs ordres" not in phrase("2.12", "2.13"))
v("jamais en profil enfant", phrase("2.13", "2.14", enfant=True) == "")
v("jamais en mode invite", phrase("2.13", "2.14", invite=True) == "")
v("depuis avant Jarvis 2 : jamais vide", phrase("1.90", "2.14") != "")
v("les 2.12 / 2.08 / 2.07 / 2.06 sont conservees", all(k in jarvis_maj.PHRASES_DE_VERSION for k in ("2.0", "2.02", "2.06", "2.07", "2.08", "2.12")))

# la commande vocale que la phrase demande de dire
ouvertes = []
S.ouvrir_page = lambda *a, **k: ouvertes.append(1)
S.enfant = lambda: False
S.proposition_en_attente = lambda attente: False
for dit in ("Soutenir Jarvis", "soutenir Jarvis", "dis-moi Soutenir Jarvis", "dis-moi : Soutenir Jarvis", "je veux soutenir Jarvis",
            "Jarvis, soutenir Jarvis", "soutiens le projet", "dites-moi soutenir Jarvis"):
    ouvertes.clear()
    r = S.commande(dit, lambda *a, **k: True)
    v(f"« {dit} » ouvre la page du soutien", bool(r) and len(ouvertes) == 1, r)
for dit in ("comment soutenir Jarvis", "je ne veux pas soutenir Jarvis", "soutenir Jarvis demain matin a huit heures",
            "ouvre Chrome", "soutenir la bibliotheque"):
    v(f"« {dit} » n'ouvre pas la page directement", not S._DIRECT.search(S._propre(dit)), S._propre(dit))
S.enfant = lambda: True
ouvertes.clear()
r = S.commande("Soutenir Jarvis", lambda *a, **k: True)
v("profil enfant : rien n'est ouvert, il faut demander a un adulte", not ouvertes and "adulte" in (r or ""), r)
v("le lien est toujours l'adresse officielle unique", S.LIEN_SOUTIEN.startswith("https://paypal.me/"))

print(f"=== {len(ECHECS)} ECHEC(S) ===")
sys.exit(1 if ECHECS else 0)
