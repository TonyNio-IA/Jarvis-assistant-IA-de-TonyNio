# -*- coding: utf-8 -*-
"""Essai du chat d'assistance (1.72), contre le FAUX relais local (tests\\faux_relais\\serveur.js, port 8766),
avec un faux numéro de PC. Rien ne part sur Internet. À lancer avec : python tests\\lancer_isole.py essai_chat_172.py"""
import json, os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# Le banc privé fournit des ports locaux jetables. Aucun hôte n'est configurable.
RELAIS = "http://127.0.0.1:%d/" % int(globals().get("PORT_SIMULE", 8766))
os.environ["JARVIS_CHAT_RELAIS"] = RELAIS
import jarvis_chat, jarvis_annonces, jarvis_commandes, jarvis_enfant

FAUX_ID = "e55a1" + "9" * 27
CLE = "t" * 48
jarvis_chat._mon_id = lambda: FAUX_ID
dits = []
jarvis_annonces.signaler_local = lambda i, t: dits.append((i, t)) or True
bons = faux = 0


def v(nom, cond, detail=""):
    global bons, faux
    if cond:
        bons += 1
        print("  ok   ", nom)
    else:
        faux += 1
        print("  ÉCHEC", nom, detail)


import re as _re
_ECOUTE = _re.compile(r"^Oui, je (?:t'|vous )écoute(?:, [^.]+)?\.$")
_PAS_POSSIBLE = _re.compile(r"^Ce n'est pas possible dans ce mode")
_BLOQUE = _re.compile(r"^(?:Tu as|Vous avez) été bloquée? par mon créateur : (?:tes|vos) messages ne lui sont plus transmis(?:, [^.]+)?\.")


def ecoute(rep):
    """« Oui, je t'écoute. » ou, en majordome qui vouvoie, « Oui, je vous écoute, Chef. »"""
    return bool(rep) and bool(_ECOUTE.match(rep))


def admin(**d):
    d["cle"] = CLE
    req = urllib.request.Request(RELAIS, data=json.dumps(d).encode(), headers={"Content-Type": "application/json"})
    with __import__("jarvis_rapports").ouvrir_relais(req, timeout=10) as r:
        return json.loads(r.read())


v("le créateur s'enregistre", admin(genre="admin_init").get("ok"))
jarvis_chat.effacer()
v("pas de conversation au départ", not jarvis_chat.a_une_conversation())

r, t = jarvis_chat.envoyer("Bonjour, le micro coupe souvent.")
v("envoi", r == "envoye", r)
v("message gardé", len(jarvis_chat.messages()) == 1 and jarvis_chat.messages()[0]["sens"] == "u")
v("conversation en cours", jarvis_chat.a_une_conversation())
r2, _ = jarvis_chat.envoyer("   ")
v("message vide refusé", r2 == "vide")

liste = admin(genre="admin_liste")["conversations"]
c = next((x for x in liste if x["pc"] == FAUX_ID), None)
v("le créateur voit la conversation", c is not None and c["non_lus"] == 1 and c["etat"] == "à répondre", c)
v("le créateur répond", admin(genre="admin_repondre", pc=FAUX_ID, texte="Bien reçu, je regarde ça.").get("ok"))

nouvelles = jarvis_chat.synchroniser()
v("réponse reçue", len(nouvelles) == 1 and nouvelles[0]["sens"] == "c")
# 05/12/2026 (demande de TonyNio) : une réponse ordinaire n'est plus dite au hasard d'un moment calme ;
# Jarvis la signale juste après avoir répondu à une demande (rappel_apres_reponse), au plus toutes les 30 minutes.
# (18/12/2026 : l'essai attendait encore l'ancienne annonce immédiate ; la voix des fiches d'aide reste couverte ailleurs.)
v("réponse ordinaire : pas dite au hasard", len(dits) == 0, dits)
_rap = jarvis_chat.rappel_apres_reponse()
v("signalée juste après une réponse de Jarvis", bool(_rap) and "message du créateur de Jarvis" in _rap, _rap)
jarvis_chat.synchroniser()
v("pas redite", len(dits) == 0 and jarvis_chat.rappel_apres_reponse() is None)
v("1 non lue", jarvis_chat.non_lus() == 1)
jarvis_chat.marquer_lu()
v("lue", jarvis_chat.non_lus() == 0)

# sans Internet : le message attend puis part tout seul
os.environ["JARVIS_CHAT_RELAIS"] = "http://127.0.0.1:%d/" % int(globals().get("PORT_FERME", 1))
r, _ = jarvis_chat.envoyer("Message écrit sans Internet.")
v("sans Internet : mis en attente", r == "attente", r)
v("affiché « pas encore parti »", jarvis_chat.messages()[-1].get("attente") is True)
os.environ["JARVIS_CHAT_RELAIS"] = RELAIS
jarvis_chat.synchroniser()
msgs = jarvis_chat.messages()
v("parti au retour d'Internet", not any(m.get("attente") for m in msgs) and msgs[-1]["texte"] == "Message écrit sans Internet.", msgs)
v("le créateur l'a", any(m["texte"] == "Message écrit sans Internet." for m in admin(genre="admin_conversation", pc=FAUX_ID)["messages"]))

# rythme de relecture
jarvis_chat._etat["dernier_envoi"] = 0
jarvis_chat.onglet_ouvert(False)
v("30 min onglet fermé", jarvis_chat._intervalle() == 1800)
jarvis_chat.onglet_ouvert(True)
v("30 s onglet ouvert", jarvis_chat._intervalle() == 30)
jarvis_chat.onglet_ouvert(False)
jarvis_chat._etat["dernier_envoi"] = time.time()
v("30 s juste après un envoi", jarvis_chat._intervalle() == 30)

# ----- la voix -----
def dire(phrase):
    return jarvis_commandes.commande_instantanee([phrase, phrase])

avant = len(admin(genre="admin_conversation", pc=FAUX_ID)["messages"])
_r = dire("Jarvis, envoie un message à ton créateur")
v("« envoie un message à ton créateur »", ecoute(_r), _r)
v("Jarvis attend la suite", jarvis_commandes.confirmation_en_attente())
rep = dire("La météo me donne Paris au lieu de ma ville.")
v("la phrase suivante est envoyée", rep and rep.startswith("C'est envoyé à mon créateur"), rep)
v("plus d'attente", not jarvis_commandes.confirmation_en_attente())
derniers = admin(genre="admin_conversation", pc=FAUX_ID)["messages"]
v("reçue par le créateur", len(derniers) == avant + 1 and "météo" in derniers[-1]["texte"], derniers[-1:])

rep = dire("dis à ton créateur que le réacteur clignote quand je parle")
v("en une phrase (« dis à ton créateur que... »)", rep and rep.startswith("C'est envoyé"), rep)
v("seulement la fin est envoyée", admin(genre="admin_conversation", pc=FAUX_ID)["messages"][-1]["texte"].startswith("le réacteur clignote"))
rep = dire("Jarvis, écris à ton créateur : merci pour la mise à jour.")
v("« écris à ton créateur : ... »", rep and rep.startswith("C'est envoyé"), rep)

_r = dire("écris un mot à TonyNio")
v("« écris un mot à TonyNio »", ecoute(_r), _r)
v("annuler", dire("non laisse tomber") == "D'accord, je n'envoie rien.")
v("rien envoyé après annulation", not admin(genre="admin_conversation", pc=FAUX_ID)["messages"][-1]["texte"].startswith("non"))
v("autres phrases inchangées : l'heure", "heure" not in str(dire("envoie un message à ton créateur")) and dire("annule") == "D'accord, je n'envoie rien.")
heure = dire("quelle heure est-il")
v("l'heure marche toujours", heure and "Oui, je t'écoute" not in heure and any(ch.isdigit() for ch in heure), heure)
autre = dire("envoie un message à Élise")
v("un message à quelqu'un d'autre n'est pas pour le créateur", not ecoute(autre), autre)
v("« qui est ton créateur » n'envoie rien", not ecoute(dire("qui est ton créateur")))

vrai_actif = jarvis_enfant.actif
jarvis_enfant.actif = lambda: True
_r = dire("envoie un message à ton créateur")
v("mode enfant : refusé à la voix", bool(_r) and bool(_PAS_POSSIBLE.match(_r)), _r)
v("mode enfant : refusé par écrit", jarvis_chat.envoyer("coucou")[0] == "interdit")
jarvis_enfant.actif = vrai_actif

v("le créateur bloque ce PC", admin(genre="admin_bloquer", pc=FAUX_ID, bloquer=True).get("ok"))
v("bloqué : résultat « bloque »", jarvis_chat.envoyer("encore un message")[0] == "bloque")
_r = dire("dis à ton créateur que je suis encore là")
v("bloqué : Jarvis le dit", bool(_r) and bool(_BLOQUE.match(_r)), _r)
v("le créateur débloque", admin(genre="admin_bloquer", pc=FAUX_ID, bloquer=False).get("ok")
  and jarvis_chat.envoyer("merci de m'avoir débloqué")[0] == "envoye")
v("effacer ma conversation", jarvis_chat.effacer() and not jarvis_chat.messages())
v("effacée chez le créateur aussi", admin(genre="admin_conversation", pc=FAUX_ID)["messages"] == [])

print(f"\n{bons} bons, {faux} échecs")
sys.exit(1 if faux else 0)
