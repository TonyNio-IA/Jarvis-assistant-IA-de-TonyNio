# -*- coding: utf-8 -*-
"""Essai (05/12/2026) : le guide Telegram (2.05). Les étapes de la fenêtre (avec la clé repérée toute seule dans le
presse-papiers, la vérification, le code de liaison), la page « déjà relié », les phrases à la voix, la carte des
Réglages et la cascade des commandes. Telegram est simulé : aucun appel sur Internet."""
import os
import re
import sys
import tempfile
import time

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("JARVIS_DONNEES_ESSAI", tempfile.mkdtemp(prefix="jarvis_tg_guide_"))
os.environ["JARVIS_SANS_VOIX"] = "1"
sys.path.insert(0, RACINE)
os.chdir(RACINE)
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
rates = []


def verifie(nom, condition, detail=""):
    print(("OK   " if condition else "NON  ") + nom + (f"  [{detail}]" if detail and not condition else ""))
    if not condition:
        rates.append(nom)


def source(nom):
    with open(os.path.join(RACINE, nom), encoding="utf-8") as f:
        return f.read()


import jarvis_telegram as T
import jarvis_telegram_ui as U

with open(T.jarvis_config.chemin(T.FICHIER), "w", encoding="utf-8") as _f:
    _f.write("{}")                                  # départ sans liaison
CLE = "7712345678:AAHk3xQ_essaiEssaiEssaiEssai-0123456789"
coffre, envoyes, appels = {"cle": ""}, [], []
MOI = 424242


def faux_appel(methode, params=None, delai=20, la_cle=None):
    appels.append(methode)
    if methode == "getMe":
        if la_cle != CLE:
            raise T.ErreurTelegram("HTTP 401 Unauthorized", 401)
        return {"username": "JarvisEssai_bot", "is_bot": True}
    if methode == "getUpdates":
        code = T.reglages().get("code")
        if code and appels.count("getUpdates") >= 2:
            return [{"update_id": 50, "message": {"message_id": 1, "date": time.time(), "text": code,
                                                   "from": {"id": MOI, "is_bot": False},
                                                   "chat": {"id": MOI, "type": "private"}}}]
        return []
    if methode == "sendMessage":
        envoyes.append(params)
        return {"message_id": len(envoyes)}
    return True


T.appel = faux_appel
T.cle = lambda: coffre["cle"]
T.ranger_cle = lambda v: coffre.__setitem__("cle", v.strip()) or True
ouvertures = []
U.ouvrir = lambda: ouvertures.append(1)

# ---------------------------------------------------------------- 1. repérer la clé
MESSAGE_BOTFATHER = ("Done! Congratulations on your new bot. You will find it at t.me/JarvisEssai_bot. "
                     "Use this token to access the HTTP API:\n" + CLE + "\nKeep your token secure")
verifie("clé trouvée dans le message entier de BotFather", U.cle_dans(MESSAGE_BOTFATHER) == CLE)
verifie("rien trouvé dans un texte ordinaire", U.cle_dans("bonjour, 12:30 rendez-vous") == "")

# ---------------------------------------------------------------- 2. la fenêtre, étape par étape
f, g, var_cle, dessiner = U.fenetre(boucle=False)


def etiquettes(parent):
    for w in parent.winfo_children():
        if w.winfo_class() == "Label":
            yield w
        yield from etiquettes(w)


def titre():
    return next(w.cget("text") for w in etiquettes(f) if w.cget("text"))


def boutons():
    sortie = {}

    def parcourir(w):
        for c in w.winfo_children():
            if c.winfo_class() == "Button":
                sortie[c.cget("text")] = c
            parcourir(c)
    parcourir(f)
    return sortie


def pomper(duree=0.3):
    t = time.time()
    while time.time() - t < duree:
        f.update()
        time.sleep(0.02)


def attendre(condition, maxi=6.0):
    t = time.time()
    while time.time() - t < maxi and not condition():
        pomper(0.1)
    return condition()


pomper()
verifie("accueil : ce qu'il faut, et « Commencer »", "depuis votre téléphone" in titre() and "Commencer" in boutons(), titre())
boutons()["Commencer"].invoke(); pomper()
verifie("étape 1 : BotFather (avec la coche bleue)", "BotFather" in titre() and "coche bleue" in U.TEXTES["botfather"][1])
boutons()["Suivant"].invoke(); pomper()
verifie("étape 2 : /newbot, nom, identifiant en « bot »", "créez votre robot" in titre() and "/newbot" in U.TEXTES["creer"][1]
        and "already taken" in U.TEXTES["creer"][1])
boutons()["Suivant"].invoke(); pomper()
verifie("étape 3 : copier la clé (et ne la donner à personne)", "copiez la clé" in titre()
        and "Ne la donnez jamais" in U.TEXTES["copier"][1])
boutons()["Retour"].invoke(); pomper()
verifie("« Retour » revient à l'étape d'avant", "créez votre robot" in titre())
boutons()["Suivant"].invoke(); pomper(); boutons()["Suivant"].invoke(); pomper()
verifie("étape 4 : « Vérifier » bloqué sans clé", "donnez la clé" in titre() and str(boutons()["Vérifier"].cget("state")) == "disabled")
f.clipboard_clear(); f.clipboard_append("un texte sans rapport"); pomper(1.2)
verifie("un texte sans rapport copié n'est pas pris", var_cle.get() == "")
f.clipboard_clear(); f.clipboard_append(MESSAGE_BOTFATHER); pomper(1.4)
verifie("la clé copiée est repérée toute seule", var_cle.get() == CLE, var_cle.get())
def tous(w):
    for c in w.winfo_children():
        yield c
        yield from tous(c)


verifie("le champ cache la clé (•)", any(c.winfo_class() == "Entry" and c.cget("show") == "•" for c in tous(f)))
f.clipboard_clear(); f.clipboard_append(" ")
var_cle.set("7712345678:AAHmauvaiseCleMauvaiseCleMauvaise12"); pomper()
boutons()["Vérifier"].invoke()
verifie("clé refusée par Telegram : on reste, avec l'explication",
        attendre(lambda: any("refuse cette clé" in w.cget("text") for w in etiquettes(f)))
        and "donnez la clé" in titre() and not coffre["cle"])
var_cle.set(CLE); pomper()
boutons()["Vérifier"].invoke()
verifie("bonne clé : rangée, puis étape 5 avec le code", attendre(lambda: "reliez votre compte" in titre())
        and coffre["cle"] == CLE and re.fullmatch(r"\d{6}", g.code or "") and g.robot == "JarvisEssai_bot", titre())
verifie("le code est affiché en grand", any(c.winfo_class() == "Label" and c.cget("text") == " ".join(g.code)
                                            for c in tous(f)))
verifie("le code reçu relie le compte, puis « C'est prêt »", attendre(lambda: "C'est prêt" in titre(), 8)
        and T.proprietaire() == MOI and any("C'est relié" in e["text"] for e in envoyes), titre())
verifie("la fin explique : écrit, vocal, confirmation, réponse écrite",
        all(m in U.TEXTES["fin"][1] for m in ("vocal", "Confirmer", "par écrit", "déconnecte Telegram")))
verifie("la clé n'apparaît dans aucun texte de la fenêtre",
        all(CLE not in (c.cget("text") if c.winfo_class() in ("Label", "Button") else "") for c in tous(f)))
f.destroy()

# ---------------------------------------------------------------- 3. déjà relié
g2 = U.Guide()
verifie("déjà relié : la page le dit", g2.page == "deja")
g2.recommencer()
verifie("« Relier un autre compte » repart de l'étape 1", g2.page == "botfather")


# ---------------------------------------------------------------- 4. à la voix
OUVRENT = ["connecte Telegram", "Jarvis, relie mon télégramme", "configure le bot Telegram", "aide-moi à installer Telegram",
           "je voudrais te parler depuis mon téléphone", "comment je peux t'écrire depuis mon iPhone",
           "branche Telegram", "relie Telegram à Jarvis"]
NON = ["ouvre Telegram", "envoie un message sur Telegram à Marie", "quelle heure est-il", "lance Telegram",
       "j'ai reçu un message sur Telegram", "mets la musique", "c'est quoi Telegram"]
U.deja_relie = lambda: False
for ph in OUVRENT:
    n = len(ouvertures)
    rep = U.commande(ph)
    verifie("ouvre le guide : « " + ph + " »", bool(rep) and "guide" in rep and len(ouvertures) == n + 1, rep)
for ph in NON:
    n = len(ouvertures)
    rep = U.commande(ph)
    verifie("pas pour le guide : « " + ph + " »", rep is None and len(ouvertures) == n, rep)
n = len(ouvertures)
verifie("« déconnecte Telegram » sans liaison : rien à ouvrir", "rien à déconnecter" in (U.commande("déconnecte Telegram") or "")
        and len(ouvertures) == n)
verifie("« est-ce que Telegram est connecté ? » : réponse, sans fenêtre",
        "Pas encore" in (U.commande("est-ce que Telegram est connecté ?") or "") and len(ouvertures) == n)
U.deja_relie = lambda: True
verifie("déjà relié : « est-ce que Telegram est relié ? »", (U.commande("est-ce que Telegram est relié ?") or "").startswith("Oui"))
verifie("déjà relié : « déconnecte Telegram » ouvre la fenêtre (confirmation par le bouton)",
        "Déconnecter Telegram" in (U.commande("déconnecte Telegram") or "") and len(ouvertures) == n + 1)
T._etat["en_cours"] = {"t": time.time(), "capture": True}
verifie("demandé depuis Telegram : rien ne s'ouvre à la maison", "déjà depuis Telegram" in (U.commande("connecte Telegram") or "")
        and len(ouvertures) == n + 1)
T._etat["en_cours"] = None
import jarvis_enfant
_avant = jarvis_enfant.actif
jarvis_enfant.actif = lambda: True
verifie("profil enfant : réservé aux adultes", "adultes" in (U.commande("connecte Telegram") or "") and len(ouvertures) == n + 1)
jarvis_enfant.actif = _avant

# ---------------------------------------------------------------- 5. Réglages et cascade
SR, SCo = source("jarvis_reglages_ui.py") + source("jarvis_reglages_pages.py"), source("jarvis_commandes.py")   # 15/12 : pages sorties de _construire
verifie("Réglages : carte Telegram dans Personnes > Comptes (guide, ou Déconnecter avec confirmation)",
        'section("Téléphone (Telegram)")' in SR and "jarvis_telegram_ui.ouvrir" in SR and "jarvis_telegram.oublier()" in SR
        and SR.index('section("Téléphone (Telegram)")') < SR.index('section("Navigateur")')
        and "messagebox.askyesno" in SR[SR.index('section("Téléphone (Telegram)")'):SR.index('section("Navigateur")')])
verifie("cascade : « connecte Telegram » passe par le guide", '("telegram", lambda: __import__("jarvis_telegram_ui").commande(t))' in SCo)
ST = source("jarvis_telegram_ui.py").split('"""', 2)[2]
verifie("le guide n'ouvre ni navigateur ni page web", not re.search(r"webbrowser|startfile|https?://", ST))

print()
print(f"{'TOUT EST BON' if not rates else 'ÉCHEC'} : {len(rates)} vérification(s) ratée(s)")
sys.exit(1 if rates else 0)
