# -*- coding: utf-8 -*-
"""2.23, lot 26 : maison connectée (135, 136, appareils simulés), impression (181), choix du navigateur (84), invitation Discord une seule fois (59, 67), installateur en « vous » (69). Bac à sable, rien ne s'ouvre, aucun serveur."""
import contextlib, io, os, re, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_maison as M, jarvis_accueil_calme as A, jarvis_pratique as P, jarvis_fenetres as F, jarvis_web as W, jarvis_enfant as E, jarvis_mails
ok = []
def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK   " if cond else "NON  ", nom, "" if cond else f"| {str(detail)[:300]}")
def dire(t):
    with contextlib.redirect_stdout(io.StringIO()): return str(c.commande_instantanee([t], annoncer=lambda *a, **k: None))

# --- 135, 136 : une fausse maison
ETATS = {"light.salon": "off", "light.cuisine": "off", "light.ch": "off", "fan.salon": "off", "media_player.tv": "off", "light.zoe": "off"}
ordres = []
faux = Path(tempfile.mkdtemp()) / "maison.json"; faux.write_text("{}")
M.fichier = lambda profil: faux
jarvis_mails.profil_actif = lambda: "essai"
M._empreinte_association = lambda p: "x"
M.charger = lambda p: {"appareils": {"lumiere salon": "light.salon", "lumiere cuisine": "light.cuisine", "lumiere chambre parents": "light.ch", "lumiere coin lecture": "light.zoe", "ventilateur salon": "fan.salon", "tele salon": "media_player.tv"}}
M._etat = lambda cfg, i: {"state": ETATS[i], "attributes": {"brightness": 128}}
def appel(cfg, chemin, donnees=None):
    ordres.append((chemin, donnees["entity_id"])); ETATS[donnees["entity_id"]] = "on" if chemin.endswith("on") else "off"
M.appel = appel
def m(q): ordres.clear(); return str(M.commande(q))
r = m("allume la lumière du salon"); v(r == "La lumière du salon est allumée." and len(ordres) == 1, "allumer : dit avec articles et accents", r)
r = m("éteins-la"); v(r == "La lumière du salon est éteinte." and ordres == [("services/light/turn_off", "light.salon")], "« éteins-la » : la dernière", (r, ordres))
r = m("rallume-la"); v(r == "La lumière du salon est allumée.", "« rallume-la »", (r, ordres))
r = m("éteins la lumière du salon et allume celle de la cuisine"); v(r == "La lumière du salon est éteinte. La lumière de la cuisine est allumée." and len(ordres) == 2, "deux ordres dans la phrase", (r, ordres))
for q in ("allumes la lumière de la cuisine", "alume la lumière de la cuisine", "lume la lumière de la cuisine"):
    ETATS["light.cuisine"] = "off"; r = m(q); v(r == "La lumière de la cuisine est allumée.", f"« {q} »", r)
r = m("allume la télé"); v(ordres == [("services/media_player/turn_on", "media_player.tv")], "la seule télé associée", (r, ordres))
r = m("allume la lumière de la chambre parents"); v(r == "La lumière de la chambre parents est allumée.", "chambre nommée", r)
r = m("allume la lumière coin lecture"); v("coin lecture" in r and "allumée" in r, "nom choisi par la personne gardé", r)
r = m("allume le ventilateur du salon"); v(r == "Le ventilateur du salon est allumé.", "accord au masculin", r)
r = m("est-ce que la lumière de la cuisine est allumée"); v("la lumière de la cuisine est allumée" in r and not ordres, "question : lecture seule", r)
r = m("éteins toutes les lumières"); v("la lumière du salon" in r and "la lumière de la cuisine" in r and all(ETATS[k] == "off" for k in ETATS if k.startswith("light")), "toutes les lumières", r)
r = m("allume la lumière du garage"); v("pas associé" in r and not ordres, "appareil inconnu : rien", r)
M._dernier.update(quand=time.time() - 700); r = m("rallume-la"); v(r == "None" and not ordres, "dix minutes après : on ne devine plus", r)
E.actif = lambda: True; r = m("allume la lumière du salon"); r2 = m("éteins la lumière du salon et allume celle de la cuisine"); v("réservé" in r and "réservé" in r2 and not ordres, "mode enfant : toujours refusé", (r, r2)); E.actif = lambda: False
for q in ("allume le radiateur du salon", "ouvre la serrure", "allume le four et allume la lumière du salon", "allume l'écran", "coupe la musique", "quelle heure est-il"):
    r = m(q); v(not ordres, f"« {q} » : aucun ordre à la maison", (r, ordres))

# --- 181
env = []; P.touches = lambda *k: env.append(k) or True; P._premiere_fenetre = lambda: 5
for q in ("imprime ce document", "imprime la page", "imprime cette page", "imprime"):
    env.clear(); r = dire(q); avant = list(env); r2 = dire("oui"); v("impression" in r and not avant and env == [(P.CTRL, 0x50)] and "sur Imprimer" in r2, f"« {q} » : demande, puis la fenêtre d'impression", (r, r2, avant, env))
env.clear(); dire("imprime ce document"); dire("non"); v(not env, "« non » : rien n'est envoyé", env)

# --- 84
import jarvis_commandes
dits = []; garde = jarvis_commandes.annonceur; jarvis_commandes.annonceur = lambda t, *a, **k: dits.append(t)
F.fenetres = lambda *a, **k: [(9, "Sélectionner une application", "OpenWith.exe")]; W._surveiller_choix(0.05); time.sleep(0.5); v(dits and "quel navigateur" in dits[0], "Windows demande quel navigateur : dit", dits)
dits.clear(); F.fenetres = lambda *a, **k: [(9, "Accueil", "chrome")]; W._surveiller_choix(0.05); time.sleep(0.5); v(not dits, "navigateur ouvert : rien n'est dit", dits)
jarvis_commandes.annonceur = garde
S = open(os.path.join(bac.SOURCE, "jarvis_web.py"), encoding="utf-8").read(); i = S.index("def ouvrir_devant"); v("_surveiller_choix()" in S[i:i + 700], "surveillé à chaque ouverture")

# --- 59, 67
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
import jarvis_config
r0 = A.invitation_vue(); r = dire("arrête d'ouvrir le lien d'invitation"); v(not r0 and "je n'ouvre plus" in r and A.invitation_vue(), "« arrête d'ouvrir le lien d'invitation » : retenu", (r0, r))
S = open(os.path.join(bac.SOURCE, "jarvis_claude.py"), encoding="utf-8").read(); i = S.index("jarvis_discord.apres_succes"); v("invitation_vue()" in S[i - 300:i], "après une mise à jour : seulement si jamais montrée")

# --- 69
INSTALLATEUR = os.path.join(bac.SOURCE, "installateur", "Installer-Jarvis.bat")      # corps.ps1 n'est pas publié : le .bat le contient
if os.environ.get("JARVIS_CONTROLE_DOSSIER_INSTALLE") == "1" and not os.path.isfile(INSTALLATEUR):
    print("SAUTÉ dans un dossier installé : textes de l'installateur, absent d'une installation ; vérifiés sur la publication")
else:
    S = open(INSTALLATEUR, "rb").read().split(b"#==JARVIS-POWERSHELL==#", 1)[1].decode("utf-8")
    v("Réponds à ces questions" not in S and "Répondez à ces questions" in S and "Votre assistant vocal" in S, "l'installateur dit « vous »")
    v("« Jarvis, mets-toi à jour »" in S and "« branche Gemini »" in S, "les commandes à dire n'ont pas changé")
print(f"\n{sum(ok)}/{len(ok)}"); sys.stdout.flush(); os._exit(0 if all(ok) else 1)
