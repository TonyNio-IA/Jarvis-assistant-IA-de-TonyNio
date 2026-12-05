# -*- coding: utf-8 -*-
"""Essai (05/12/2026) : Telegram, étape 1 (2.05). Liaison par code, compte unique, confirmation obligatoire,
expiration, demande remplacée, question posée par Jarvis, réponse renvoyée sur Telegram sans parler à la maison,
clé jamais écrite ni affichée, branchements dans Jarvis. Telegram est simulé : aucun appel sur Internet."""
import importlib
import os
import re
import sys
import tempfile
import time
import urllib.error

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROVISOIRE = tempfile.mkdtemp(prefix="jarvis_telegram_")
os.environ.setdefault("JARVIS_DONNEES_ESSAI", PROVISOIRE)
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
import jarvis_commandes

CLE = "123456789:AAEhBP0av28tqGnJkXx-1234567890abcdefGHI"
envoyes, deposes = [], []
question = [False]


def faux_appel(methode, params=None, delai=20, la_cle=None):
    if methode == "sendMessage":
        envoyes.append(params)
        return {"message_id": len(envoyes)}
    return True


with open(T.jarvis_config.chemin(T.FICHIER), "w", encoding="utf-8") as _f:   # départ sans liaison
    _f.write("{}")                         # (la copie provisoire reprend sinon la vraie liaison du PC)
T.appel = faux_appel
T.cle = lambda: CLE
jarvis_commandes.confirmation_en_attente = lambda: question[0]
T._etat["deposer"] = deposes.append
MOI, AUTRE, H = 111222333, 999888777, 1_800_000_000.0


def recoit(texte=None, quand=H, de=MOI, type_="private", date=None, **plus):
    """Un message de Telegram reçu au moment « quand » (envoyé au même moment, sauf date= donnée)."""
    m = {"message_id": 1, "date": quand if date is None else date, "from": {"id": de, "is_bot": False},
         "chat": {"id": de, "type": type_}}
    if texte is not None:
        m["text"] = texte
    m.update(plus)
    return T.recevoir({"update_id": 1, "message": m}, quand)


def bouton(data, quand, de=MOI):
    return T.recevoir({"update_id": 2, "callback_query": {"id": "q", "from": {"id": de}, "data": data,
                                                          "message": {"message_id": 5, "chat": {"id": de}}}}, quand)


def dernier():
    return envoyes[-1]["text"] if envoyes else ""


# ---------------------------------------------------------------- 1. clé et liaison
verifie("forme de clé reconnue", T.cle_valide(CLE) and T.cle_valide("  " + CLE + " "))
verifie("autre texte refusé comme clé", not T.cle_valide("bonjour") and not T.cle_valide("123:abc")
        and not T.cle_valide("https://t.me/BotFather"))
verifie("sans compte relié, personne n'est propriétaire", not T.proprietaire())
verifie("message d'un inconnu avant liaison : ignoré, sans réponse", recoit("salut", H, de=AUTRE) == "ignore"
        and not envoyes)
code = T.nouveau_code()
verifie("code de liaison : 6 chiffres", bool(re.fullmatch(r"\d{6}", code)))
T._ecrire(code_t=H)
verifie("mauvais code : ignoré", recoit("000000" if code != "000000" else "111111", H) == "ignore")
verifie("code envoyé dans un groupe : refusé", recoit(code, H, type_="group") == "ignore")
verifie("code expiré : refusé", recoit(code, H + T.CODE_VALIDE_S + 60) == "ignore")
verifie("bon code (même avec un espace) : compte relié", recoit(code[:3] + " " + code[3:], H + 10) == "relie"
        and T.proprietaire() == MOI and "C'est relié" in dernier())
verifie("le code ne sert qu'une fois", not T.reglages().get("code"))
verifie("la clé n'est écrite dans aucun fichier de réglages",
        CLE not in open(T.jarvis_config.chemin(T.FICHIER), encoding="utf-8").read())

# ---------------------------------------------------------------- 2. un seul compte
n = len(envoyes)
verifie("un autre compte, après liaison : ignoré sans réponse", recoit("éteins le PC", H, de=AUTRE) == "ignore"
        and len(envoyes) == n and not deposes)
verifie("mon compte dans un groupe : ignoré", recoit("éteins le PC", H, type_="group") == "ignore")
verifie("bouton cliqué par un autre compte : ignoré", bouton("ok:x", H, de=AUTRE) == "ignore" and not deposes)

# ---------------------------------------------------------------- 3. confirmation obligatoire
verifie("demande : rien n'est fait, Jarvis demande de confirmer", recoit("mets le volume à 30 %", H) == "attente"
        and not deposes and "Confirmer ?" in dernier() and "mets le volume à 30 %" in dernier())
verifie("boutons Confirmer / Annuler", "reply_markup" in envoyes[-1]
        and [b["text"] for b in envoyes[-1]["reply_markup"]["inline_keyboard"][0]] == ["✅ Confirmer", "❌ Annuler"])
ident = T._etat["attente"]["id"]
verifie("« fais-le tout de suite » n'est pas une confirmation", recoit("fais-le tout de suite", H + 1) == "attente"
        and not deposes)
ident2 = T._etat["attente"]["id"]
verifie("l'ancienne demande est remplacée : son bouton ne marche plus", bouton("ok:" + ident, H + 2) == "expire"
        and not deposes)
verifie("« Annuler » : rien n'est fait", bouton("non:" + ident2, H + 3) == "annule" and not deposes)
verifie("« oui » sans demande en attente : rien", recoit("oui", H + 4) == "rien_a_confirmer" and not deposes)
recoit("quelle heure est-il", H + 5)
verifie("« Oui ! » écrit : la demande part dans Jarvis", recoit("Oui !", H + 6) == "lance"
        and deposes == ["quelle heure est-il"] and getattr(deposes[0], "telegram", False))
verifie("pendant le traitement, une autre demande attend", recoit("météo", H + 7) == "occupe" and len(deposes) == 1)

# ---------------------------------------------------------------- 4. la réponse part sur Telegram, Jarvis se tait
verifie("demande ordinaire (pas Telegram) : rien n'est capturé", not T.debut_traitement("quelle heure est-il")
        and not T.capturer("Il est midi."))
verifie("demande Telegram : la voix est capturée", T.debut_traitement(deposes[0]) and T.capturer("Il est 14 h 05.")
        and T.capturer("Il est 14 h 05."))
verifie("pendant une demande Telegram, le son du PC n'est pas baissé", T.en_traitement())
verifie("un rappel sonne quand même à la maison", not T.capturer("Rappel : le linge.", toujours=True))
T.fin_traitement()
verifie("réponse envoyée sur Telegram, sans doublon", dernier() == "Il est 14 h 05.", dernier())
verifie("Jarvis est de nouveau libre", T._etat["en_cours"] is None and not T.capturer("rien"))

# ---------------------------------------------------------------- 5. expiration
recoit("éteins la télé", H + 100)
verifie("« oui » 6 minutes après : trop tard", recoit("oui", H + 100 + T.EXPIRATION_S + 60) == "rien_a_confirmer"
        and len(deposes) == 1)
recoit("éteins la télé", H + 1000)
verifie("bouton 6 minutes après : trop tard",
        bouton("ok:" + T._etat["attente"]["id"], H + 1000 + T.EXPIRATION_S + 60) == "expire" and len(deposes) == 1)
recoit("éteins la télé", H + 1500)
verifie("bouton Confirmer à temps : la demande part", bouton("ok:" + T._etat["attente"]["id"], H + 1520) == "lance"
        and deposes[-1] == "éteins la télé" and "Je m'en occupe" in dernier())
T.debut_traitement(deposes[-1]); T.capturer("C'est fait."); T.fin_traitement()

# ---------------------------------------------------------------- 6. question posée par Jarvis lui-même
recoit("éteins le PC", H + 2000)
verifie("demande confirmée par « ok »", recoit("ok", H + 2001) == "lance" and deposes[-1] == "éteins le PC")
T.debut_traitement(deposes[-1])
T.capturer("Tu veux vraiment éteindre le PC ? Dis oui pour confirmer.")
question[0] = True
T.fin_traitement()
verifie("la question de Jarvis arrive sur Telegram", "Dis oui pour confirmer" in dernier()
        and "« oui » ou « non »" in dernier())
maintenant = time.time()
verifie("« oui » transmis tel quel à Jarvis (c'est déjà la confirmation)", recoit("oui", maintenant) == "lance"
        and deposes[-1] == "oui")
total = len(deposes)
T.debut_traitement(deposes[-1]); T.capturer("D'accord."); question[0] = False; T.fin_traitement()
verifie("un second « oui » n'est plus transmis", recoit("oui", maintenant + 5) == "rien_a_confirmer"
        and len(deposes) == total)
question[0] = True
verifie("question posée à la maison : un « oui » de Telegram ne la confirme pas",
        recoit("oui", maintenant + 6) == "rien_a_confirmer" and len(deposes) == total)
question[0] = False

# ---------------------------------------------------------------- 7. cas particuliers
entendu, telecharges = [""], []
T.telecharger = lambda fid: telecharges.append(fid) or b"OGG"
T.decoder = lambda octets: [0.0] * 16000
T.transcrire = lambda audio: entendu[0]
entendu[0] = "Jarvis, mets le volume à 30 %."
verifie("vocal : transcrit, puis Jarvis demande de confirmer ce qu'il a compris",
        recoit(None, H + 3000, voice={"file_id": "v1", "duration": 3}) == "attente" and telecharges == ["v1"]
        and "J'ai compris : « mets le volume à 30 %. »" in dernier() and "Confirmer ?" in dernier()
        and len(deposes) == total)
verifie("« J'écoute ton vocal… » est envoyé pendant la transcription",
        any("J'écoute ton vocal" in e["text"] for e in envoyes[-3:]))
entendu[0] = "Oui."
verifie("« oui » dit dans un vocal ne confirme jamais", recoit(None, H + 3001, voice={"file_id": "v2", "duration": 1})
        == "vocal_confirmation" and len(deposes) == total and "jamais une confirmation" in dernier())
verifie("bouton Confirmer : la demande entendue part dans Jarvis",
        bouton("ok:" + T._etat["attente"]["id"], H + 3002) == "lance" and deposes[-1] == "mets le volume à 30 %.")
total = len(deposes)
T.debut_traitement(deposes[-1]); T.capturer("Volume à 30 pour cent."); T.fin_traitement()
entendu[0] = "Quelle heure est-il ?"
recoit(None, H + 3010, audio={"file_id": "a1", "duration": 2, "mime_type": "audio/mpeg"})
entendu[0] = "Non, annule !"
verifie("un fichier audio est écouté aussi ; « non » dit dans un vocal annule (sans risque)",
        recoit(None, H + 3011, voice={"file_id": "v3", "duration": 1}) == "annule" and len(deposes) == total)
verifie("vocal trop long : pas même téléchargé", recoit(None, H + 3020, voice={"file_id": "v4", "duration": 600})
        == "vocal_long" and "v4" not in telecharges)
entendu[0] = ""
verifie("vocal sans rien de clair : Jarvis le dit", recoit(None, H + 3030, voice={"file_id": "v5", "duration": 2})
        == "vocal_vide" and "rien compris" in dernier())
entendu[0] = None
verifie("Whisper pas encore prêt : Jarvis le dit", recoit(None, H + 3040, voice={"file_id": "v6", "duration": 2})
        == "pas_pret" and "réessaie" in dernier())


def rate(fid):
    raise T.ErreurTelegram("HTTP 400 Bad Request", 400)


T.telecharger = rate
verifie("vocal impossible à télécharger : Jarvis le dit", recoit(None, H + 3050, voice={"file_id": "v7", "duration": 2})
        == "vocal_erreur" and "récupérer" in dernier())
verifie("vidéo ronde : pas regardée", recoit(None, H + 3060, video_note={"file_id": "n"}) == "video" and len(deposes) == total)
verifie("« oui » écrit avec ponctuation et « merci » reconnu", T._oui_non("Oui, merci !") == "oui"
        and T._oui_non("Non, annule !") == "non" and T._oui_non("oui mets le son") is None)
verifie("message reçu quand Jarvis était éteint : pas traité", recoit("allume la lumière", H + 3600, date=H) == "ancien"
        and "éteint" in dernier() and len(deposes) == total)
verifie("/start : l'aide", recoit("/start", H + 4000) == "aide" and "confirmer" in dernier())
verifie("demande trop longue refusée", recoit("a" * 600, H + 4001) == "trop_long")
T._etat["deposer"] = None
recoit("météo", H + 4002)
verifie("Jarvis pas encore prêt : il le dit (sans « je m'en occupe »)", recoit("oui", H + 4003) == "pas_pret"
        and "pas encore prêt" in dernier() and "Je m'en occupe" not in envoyes[-2]["text"])
T._etat["deposer"] = deposes.append
T.envoyer("mot " * 2000)
verifie("long texte coupé sous la limite de Telegram", len(dernier()) <= T.MAX_ENVOI + 5)

# ---------------------------------------------------------------- 8. la clé ne fuit jamais dans une erreur
T2 = importlib.reload(T)                     # le vrai appel(), sans la simulation
T2.cle = lambda: CLE


def leve(*a, **k):
    raise urllib.error.URLError("refus vers https://api.telegram.org/bot" + CLE + "/getMe")


T2.urllib.request.urlopen = leve
try:
    T2.appel("getMe")
    message = ""
except T2.ErreurTelegram as e:
    message = str(e)
verifie("erreur de réseau : la clé est masquée", bool(message) and CLE not in message and "<clé>" in message, message)

# ---------------------------------------------------------------- 9. branchements dans Jarvis
SC, SV = source("jarvis_claude.py"), source("jarvis_voix.py")
verifie("traiter_ecrit passe par Telegram", "jarvis_telegram.debut_traitement(demande)" in SC
        and "jarvis_telegram.fin_traitement()" in SC and "def _traiter_ecrit_corps(demande, recognizer):" in SC)
verifie("baisser_son ne fait rien pendant une demande Telegram", "jarvis_telegram.en_traitement()" in SC
        and SC.index("jarvis_telegram.en_traitement()") < SC.index("origines = {}"))
import jarvis_personnels
verifie("telegram.json classé parmi les secrets", "telegram.json" in jarvis_personnels.SECRETS)
verifie("le fil Telegram démarre avec Jarvis", "jarvis_telegram.demarrer(demandes_ecrites.put)" in SC)
verifie("la voix est capturée avant de parler", "jarvis_telegram.capturer(texte, toujours)" in SV
        and SV.index("jarvis_telegram.capturer") < SV.index("a_deux_voix = OUVRE_AUTRE_VOIX in texte"))
ST = source("jarvis_telegram.py").split('"""', 2)[2]
verifie("le module ne lance aucun programme", not re.search(r"subprocess|os\.system|startfile|webbrowser", ST))
verifie("la clé n'est jamais affichée", not re.search(r"print\([^)]*(\bk\b|cle\(\))", ST))

print()
print(f"{'TOUT EST BON' if not rates else 'ÉCHEC'} : {len(rates)} vérification(s) ratée(s)")
sys.exit(1 if rates else 0)
