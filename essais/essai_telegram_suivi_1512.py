# -*- coding: utf-8 -*-
"""15/12/2026 - Telegram : plus aucun message perdu sans le dire, et jamais rejoué.
Telegram est simulé (aucun appel sur Internet), les réglages vont dans un dossier provisoire."""
import os, sys, tempfile, time
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("JARVIS_DONNEES_ESSAI", tempfile.mkdtemp(prefix="jarvis_telegram_suivi_"))
os.environ["JARVIS_SANS_VOIX"] = "1"
sys.path.insert(0, RACINE)
os.chdir(RACINE)
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_telegram as T
import jarvis_commandes

ok = total = 0


def verifier(cond, texte):
    global ok, total
    total += 1
    ok += bool(cond)
    print(("OK  " if cond else "RATÉ ") + texte)


envoyes, deposes = [], []
panne = [False]


def faux_appel(methode, params=None, delai=20, la_cle=None):
    if methode == "sendMessage":
        if panne[0]:
            raise T.ErreurTelegram("pas d'Internet", 0)
        envoyes.append(params["text"])
        return {"message_id": len(envoyes)}
    return True


open(T.jarvis_config.chemin(T.FICHIER), "w", encoding="utf-8").write("{}")
T.appel = faux_appel
T.cle = lambda: "123456789:AAEhBP0av28tqGnJkXx-1234567890abcdefGHI"
jarvis_commandes.confirmation_en_attente = lambda: False
T._etat["deposer"] = deposes.append
MOI, AUTRE = 111222333, 999888777
T._ecrire(proprietaire=MOI, chat=MOI, actif=True)
T.proprietaire = lambda: MOI


def message(n, texte, de=MOI):
    return {"update_id": n, "message": {"message_id": n, "date": time.time(), "text": texte,
                                        "from": {"id": de}, "chat": {"id": de, "type": "private"}}}


def suivi():
    return T.reglages().get("suivi")


def redemarrer():
    """Jarvis s'arrête net et redémarre : la mémoire est vide, seul telegram.json reste."""
    T._etat.update(attente=None, en_cours=None, textes=[], question_jarvis=0.0, repris=False)


# 1. message reçu puis demande en attente de confirmation : suivi « attente », offset avancé
T.recevoir_avec_suivi(message(10, "allume la lumière du salon"))
verifier(T.reglages().get("offset") == 11, "offset avancé avant le traitement (jamais rejoué)")
verifier((suivi() or {}).get("etat") == "attente", "suivi : la demande attend la confirmation")

# 2. arrêt net pendant l'attente : au redémarrage, Jarvis le dit, ne refait rien
redemarrer()
envoyes.clear()
verifier(T._reprendre_apres_arret() and "attendait ta confirmation" in envoyes[-1] and "allume la lumière" in envoyes[-1],
         "après l'arrêt : « elle est annulée, rien n'a été fait » dit sur Telegram")
verifier(suivi() is None and not deposes, "rien n'est rejoué, le suivi est effacé")
verifier(T._reprendre_apres_arret() and len(envoyes) == 1, "dit une seule fois")

# 3. confirmée puis Jarvis s'arrête pendant le traitement
T.recevoir_avec_suivi(message(11, "éteins la télé"))
T.recevoir_avec_suivi(message(12, "oui"))
verifier(deposes == ["éteins la télé"] and (suivi() or {}).get("etat") == "en_cours", "confirmée : en cours chez Jarvis")
redemarrer()
envoyes.clear()
T._reprendre_apres_arret()
verifier("pendant que je traitais ta demande" in envoyes[-1] and "éteins la télé" in envoyes[-1],
         "après l'arrêt : « elle a pu n'être faite qu'en partie, vérifie »")
verifier(deposes == ["éteins la télé"], "pas refaite toute seule")

# 4. traitement normal : suivi effacé à la fin
deposes.clear()
T.recevoir_avec_suivi(message(13, "quelle heure est-il"))
T.recevoir_avec_suivi(message(14, "oui"))
T.debut_traitement(T.Demande(deposes[-1]))
T.capturer("Il est midi.")
T.fin_traitement()
verifier(suivi() is None, "demande terminée et réponse envoyée : plus de suivi")
redemarrer()
envoyes.clear()
verifier(T._reprendre_apres_arret() and not envoyes, "redémarrage normal : rien à dire")

# 5. arrêt net au moment où le message arrive (avant même de le lire)
T._ecrire(offset=16, suivi={"etat": "recu", "texte": "ferme les volets", "t": time.time()})
redemarrer()
T._reprendre_apres_arret()
verifier("au moment où ton message « ferme les volets » arrivait" in envoyes[-1], "message reçu mais pas lu : dit")

# 6. une erreur pendant le traitement : dite à la personne tout de suite
vrai_recevoir = T.recevoir
T.recevoir = lambda maj, maintenant=None: 1 / 0
envoyes.clear()
T.recevoir_avec_suivi(message(20, "mets de la musique"))
T.recevoir = vrai_recevoir
verifier(envoyes and "Je n'ai pas pu traiter ton message « mets de la musique »" in envoyes[-1], "erreur : dite sur Telegram")
verifier(suivi() is None, "et pas répétée au prochain démarrage")

# 7. un inconnu : aucune réponse, et le suivi de la vraie demande n'est pas touché
T.recevoir_avec_suivi(message(21, "ouvre la porte"))
avant = dict(suivi() or {})
envoyes.clear()
T.recevoir_avec_suivi(message(22, "salut", de=AUTRE))
verifier(not envoyes and suivi() == avant, "un inconnu : ni réponse, ni changement du suivi")
T._annuler()
T._sauver_suivi()

# 8. Internet coupé au redémarrage : le suivi reste, et sera dit plus tard
T._ecrire(suivi={"etat": "en_cours", "texte": "lance Netflix", "t": time.time()})
redemarrer()
panne[0] = True
verifier(T._reprendre_apres_arret() is False and suivi(), "pas d'Internet : le suivi est gardé pour plus tard")
panne[0] = False
verifier(T._reprendre_apres_arret() and suivi() is None, "Internet revenu : c'est dit")

# 9. une demande sans réponse au bout de 10 minutes : dite au lieu d'être oubliée
T._etat["en_cours"] = {"t": time.time() - 11 * 60, "capture": True, "texte": "règle le chauffage"}
envoyes.clear()
verifier(T._occupe(time.time()) is False and "règle le chauffage" in envoyes[-1] and "pas eu de réponse" in envoyes[-1],
         "demande bloquée plus de 10 minutes : dite")

# 10. un vieux suivi (Jarvis éteint plus d'une semaine) : oublié sans message
T._ecrire(suivi={"etat": "recu", "texte": "x", "t": time.time() - 8 * 24 * 3600})
envoyes.clear()
verifier(T._reprendre_apres_arret() and not envoyes and suivi() is None, "suivi de plus d'une semaine : oublié")

print(f"\n{ok} / {total} essais réussis.")
sys.exit(0 if ok == total else 1)
