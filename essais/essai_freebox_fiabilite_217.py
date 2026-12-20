"""2.17 (objectif 13) : la Freebox FICTIVE (aucun réseau). Un refus de la box n'est plus pris pour une réponse vide :
plus de « pas connectée à Internet », « 0 appareil » ou « aucun appel » quand elle a seulement refusé de répondre ;
la fermeture du Wi-Fi invité n'est dite « fermée » qu'après relecture."""
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as b
import jarvis_freebox as fb, jarvis_enfant, jarvis_extras
from unittest.mock import patch

ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:260]})" if not cond else ""))
    sys.stdout.flush()


REFUS = {"success": False, "error_code": "insufficient_rights", "msg": "droits insuffisants"}
lectures = {}                 # chemin -> réponse complète de la box
cles, requetes, affiches = [], [], []
regles = {"liste": None, "suppression": True, "session": "jeton", "panne": None}


def appel(chemin, donnees=None, session=None):
    if chemin == "login/logout/":
        return {"success": True}
    if regles["panne"]:
        raise regles["panne"]
    return lectures[chemin]


def requete(chemin, session, donnees=None, methode=None):
    requetes.append((methode or ("POST" if donnees else "GET"), chemin))
    if regles["panne"]:
        raise regles["panne"]
    if chemin == "wifi/bss/":
        return {"success": True, "result": [{"status": {"custom_key_ssid": "Maison-invites"}}]}
    if chemin == "wifi/custom_key/" and methode is None:
        return regles["liste"] if regles["liste"] else {"success": True, "result": list(cles)}
    if methode == "DELETE":
        if regles["suppression"] is True:
            cles[:] = [k for k in cles if str(k["id"]) != chemin.rsplit("/", 1)[1]]
            return {"success": True}
        if isinstance(regles["suppression"], Exception):
            raise regles["suppression"]
        return dict(REFUS)
    if methode == "POST":
        cles.append({"id": len(cles) + 1, "remaining": 3600, "params": {"description": fb.DESCRIPTION, "key": donnees["key"]}})
        return {"success": True}
    raise AssertionError(chemin)


def remise(n_cles=1):
    lectures.clear()
    lectures.update({"connection/": {"success": True, "result": {"state": "up", "media": "ftth", "bandwidth_down": 1e9, "rate_down": 250000, "rate_up": 125000}},
                     "lan/browser/pub/": {"success": True, "result": [{"active": True}, {"active": True}, {"active": False}]},
                     "call/log/": {"success": True, "result": []}})
    cles[:] = [{"id": i + 1, "remaining": 7200, "params": {"description": fb.DESCRIPTION, "key": "abcd-efgh-jkmn"}} for i in range(n_cles)]
    cles.append({"id": 99, "remaining": 7200, "params": {"description": "autre application", "key": "zzzz"}})
    requetes.clear()
    affiches.clear()
    regles.update(liste=None, suppression=True, session="jeton", panne=None)


with patch.object(fb, '_appel', appel), patch.object(fb, '_requete', requete), patch.object(fb, '_session', lambda: regles["session"]), \
        patch.object(fb, '_afficher', lambda texte: affiches.append(texte) or True), patch.object(fb, '_montrer_qr', lambda *a, **k: False), \
        patch.object(jarvis_enfant, 'actif', lambda: False), patch.object(jarvis_extras, 'invite', lambda: False):
    for vous, attendu in [(True, "puis validez sur"), (False, "puis valide sur")]:
        with patch.object(fb, "_appareils", side_effect=PermissionError), patch("jarvis_personnalite.vouvoiement", return_value=vous):
            verifier(attendu in fb.commande("combien d'appareils sont connectés au wifi"), "accord de la consigne de connexion")
    # --- lectures normales : inchangées
    remise()
    r = fb.commande("est-ce qu'internet marche")
    verifier(r.startswith("Oui, Internet fonctionne, par la fibre"), "connexion : réponse normale inchangée", r)
    r = fb.commande("combien d'appareils sont connectés au wifi")
    verifier(r.startswith("2 appareils sont connectés"), "appareils : compte normal inchangé", r)
    r = fb.commande("qui m'a appelé")
    verifier("aucun appel" in r, "journal vraiment vide : « aucun appel »", r)
    lectures["connection/"]["result"]["state"] = "down"
    r = fb.commande("est-ce qu'internet marche")
    verifier(r == "La Freebox n'est pas connectée à Internet en ce moment.", "connexion vraiment coupée : dit", r)
    # --- refus de la box : jamais pris pour une réponse vide
    for q, faux in [("est-ce qu'internet marche", "pas connectée"), ("combien d'appareils sont connectés au wifi", "0 appareil"), ("qui m'a appelé", "aucun appel"),
                    ("quel est le débit", "pas connectée")]:
        remise()
        for chemin in list(lectures):
            lectures[chemin] = dict(REFUS)
        r = fb.commande(q)
        verifier(r == fb._REFUS and faux not in r, f"droits refusés, « {q} » : refus dit, pas « {faux} »", r)
    remise()
    lectures["connection/"] = {"success": True, "result": {}}
    r = fb.commande("est-ce qu'internet marche")
    verifier("pas connectée" not in r and "ne peux pas dire" in r, "état absent de la réponse : pas de « pas connectée »", r)
    lectures["lan/browser/pub/"] = {"success": True}
    r = fb.commande("qui est connecté")
    verifier("0 appareil" not in r and "ne peux pas les compter" in r, "liste absente : pas de « 0 appareil »", r)
    lectures["lan/browser/pub/"] = {"success": True, "result": []}
    r = fb.commande("qui est connecté")
    verifier(r.startswith("0 appareil est connecté"), "liste vraiment vide : 0 dit", r)
    remise()
    regles["panne"] = OSError("simulé")
    for q in ["est-ce qu'internet marche", "qui est connecté", "supprime le wifi invité"]:
        r = fb.commande(q)
        verifier("n'arrive pas à joindre" in r, f"box muette, « {q} » : échec dit", r)
    remise()
    regles["session"] = None
    r = fb.commande("est-ce qu'internet marche")
    verifier("pas encore accès" in r, "sans autorisation : inchangé", r)
    # --- Wi-Fi invité : fermeture relue
    remise(2)
    r = fb.commande("supprime le wifi invité")
    verifier(r.startswith("C'est fermé") and [k["id"] for k in cles] == [99] and [m for m, _ in requetes].count("DELETE") == 2,
             "fermeture : seuls les accès créés par Jarvis sont supprimés, puis relu", (r, requetes))
    verifier(requetes[-1] == ("GET", "wifi/custom_key/"), "la dernière requête est la relecture", requetes)
    remise()
    regles["suppression"] = False
    r = fb.commande("ferme le wifi invité")
    verifier("encore ouvert" in r and "C'est fermé" not in r and len(cles) == 2, "suppression refusée par la box : « encore ouvert », jamais « fermé »", r)
    remise()
    regles["suppression"] = OSError("coupure")
    r = fb.commande("désactive le wifi invité")
    verifier("encore ouvert" in r and "C'est fermé" not in r, "coupure pendant la suppression : relu, encore ouvert", r)
    remise(0)
    r = fb.commande("supprime le wifi invité")
    verifier(r == "Il n'y avait pas d'accès invité ouvert." and not [m for m, _ in requetes if m == "DELETE"], "rien d'ouvert : dit, aucune suppression", r)
    for q in ["supprime le wifi invité", "affiche le code du wifi invité", "crée un wifi invité pour 1 heure"]:
        remise()
        regles["liste"] = dict(REFUS)
        r = fb.commande(q)
        verifier("a refusé" in r and "rien changé" in r and not [m for m, _ in requetes if m in ("DELETE", "POST")] and not affiches,
                 f"droit Wi-Fi refusé, « {q} » : dit, aucune écriture, rien d'affiché", (r, requetes))
    # --- création et affichage : inchangés, le code n'est jamais dans la phrase
    remise(0)
    r = fb.commande("crée un wifi invité pour 1 heure")
    code = cles[-1]["params"]["key"]
    verifier("ouvert pour 1 heure, Internet seulement" in r and code not in r and affiches == ["Wi-Fi invité : " + code], "création : inchangée, code affiché mais jamais dit", r)
    affiches.clear()
    r = fb.commande("affiche le code du wifi invité")
    verifier(code not in r and affiches == ["Wi-Fi invité : " + code], "affichage : code montré, jamais dit", r)
    # --- profils
    for mod, cle in [(jarvis_enfant, 'actif'), (jarvis_extras, 'invite')]:
        remise()
        with patch.object(mod, cle, lambda: True):
            r = fb.commande("supprime le wifi invité")
        verifier("mode enfant" in r and not requetes, f"{mod.__name__} : fermeture refusée sans aucune requête", r)
    for q in ["invite marie à manger", "le wifi marche ?", "mets un minuteur"]:
        remise()
        verifier(fb.commande(q) is None and not requetes, f"« {q} » : pas la Freebox")

# --- « qui a appelé ? » sans « m' » : même question, mais jamais une question générale
for q in ["qui a appelé", "qui a appelé ?", "qui a téléphoné à la maison", "qui nous a appelés hier", "qui a appelé ce matin",
          "dis-moi qui a appelé pendant mon absence", "qui a appelé sur le fixe cette semaine", "qui m'a appelé", "j'ai eu des appels"]:
    verifier(fb._APPELS.search(q), f"« {q} » : les appels de la box")
for q in ["qui a appelé le médecin", "qui a appelé son chien Médor", "qui a téléphoné au président en premier",
          "qui a appelé cette chanson comme ça", "sais-tu qui a appelé la police dans ce film"]:
    verifier(not fb._APPELS.search(q) and fb.commande(q) is None, f"« {q} » : pas la Freebox")

print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
