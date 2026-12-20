# -*- coding: utf-8 -*-
"""2.17 (défauts du parc P1/P6, audit de Codex) :
1. Le refus d'un autre assistant (JSON brut, identifiant de requête, bout de clé) n'arrive ni dans le journal, ni dans
   le message dit, ni dans un rapport.
2. Action demandée par l'assistant : « inconnue, rien n'a été fait » et « erreur en route, vérifie » sont distingués.
3. Claude à sa limite : il n'est plus rappelé à chaque phrase pendant cinq minutes ; il l'est de nouveau ensuite, et
   dès qu'il répond la mémoire de la limite est effacée.
Bac à sable, aucun service réel, valeurs fictives."""
import contextlib, io, json, os, sys, time, urllib.error
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
    import jarvis_assistants as a
    import jarvis_actions_ia as ia
    import jarvis_claude as j
    import jarvis_rapports as rap
    import jarvis_personnalite
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

CLE, REQ, UUID = "sk-FICTIVE1234567890abcd", "req_FICTIF0123456789", "01234567-89ab-cdef-0123-456789abcdef"
SECRETS = (CLE, "FICTIVE1234", REQ, UUID, "AIzaFICTIF")
def propre(t):
    return not any(x in str(t) for x in SECRETS)

print("1. Refus d'un autre assistant")
corps = json.dumps({"error": {"message": f"Incorrect API key provided: {CLE}. Request {REQ}.", "type": "invalid_request_error",
                              "request_id": REQ, "session_id": UUID}})
d = a._detail_sans_secret(corps)
verifier(propre(d) and "Incorrect API key" in d, "JSON d'erreur : le message reste, sans clé ni identifiant", d)
verifier(a._detail_sans_secret(corps[:60]) == "", "JSON tronqué : rien n'est gardé", a._detail_sans_secret(corps[:60]))
verifier(a._detail_sans_secret("<html><body>502 " + REQ + "</body></html>") == "", "page HTML : rien n'est gardé")
d = a._detail_sans_secret("quota dépassé pour key=AIzaFICTIFabcdefghijklmnop, requête " + REQ)
verifier(propre(d) and "quota" in d, "texte simple : nettoyé", d)

class FauxHTTP(urllib.error.HTTPError):
    def __init__(self, code, contenu):
        super().__init__("https://service.invalid/v1", code, "refus", {}, io.BytesIO(contenu.encode("utf-8")))
def lever(code):
    def ouvrir(req, timeout=0):
        raise FauxHTTP(code, corps)
    return ouvrir
import urllib.request
vrai = urllib.request.urlopen
for code, genre in ((404, "modele"), (400, "autre")):
    urllib.request.urlopen = lever(code)
    try:
        a._requete({"adresse": "https://service.invalid/v1", "cle": ""}, "/chat/completions", {"x": 1})
        verifier(False, f"code {code} : une erreur est levée")
    except a.Erreur as e:
        verifier(e.genre == genre and propre(e), f"code {code} : erreur « {genre} » sans clé ni identifiant", str(e))
urllib.request.urlopen = vrai
compte = {"id": "fictif", "nom": "Assistant fictif", "fournisseur": "fictif", "modele": "modele-fictif"}
with contextlib.redirect_stdout(io.StringIO()) as s:
    a.journaliser(compte, "question fictive", "", "exception : " + corps, 1.2)
verifier("ÉCHEC" in s.getvalue() and propre(s.getvalue()), "journal : l'échec est noté sans clé ni identifiant", s.getvalue())
anciennes = [f"Assistant fictif (modele) : ÉCHEC en 1.2 s : Le service a refusé la demande (code 400). {corps[:100]}",
             f"Secours : HTTPSConnectionPool: Max retries exceeded with url: /v1/models?key=AIzaFICTIFabcdefghijklmnop",
             f"erreur : Authorization: Bearer {CLE}", "JARVIS : Il est 10 heures."]
rap._dernieres_lignes_log = lambda n=50: list(anciennes)
sortie = rap.journal_pour_rapport(5)
verifier(all(propre(l) for l in sortie) and sortie[3] == anciennes[3], "anciens journaux : clés et identifiants filtrés à l'export", sortie)

print("2. Action demandée par l'assistant")
def boum(commande):
    raise RuntimeError("panne fictive")
with contextlib.redirect_stdout(io.StringIO()):
    inconnue = ia._lancer("fais une chose fictive", lambda c: None)
    interrompue = ia._lancer("fais une chose fictive", boum)
    reussie = ia._lancer("fais une chose fictive", lambda c: "C'est fait.")
verifier("rien n'a été fait" in inconnue and "pas réussi" in inconnue, "action inconnue : « rien n'a été fait »", inconnue)
verifier("vérifie" in interrompue and "rien n'a été fait" not in interrompue, "erreur en route : « vérifie avant de redemander »", interrompue)
verifier(reussie == "C'est fait.", "action réussie : réponse inchangée", reussie)

print("3. Claude à sa limite")
jarvis_personnalite.vouvoiement = lambda: False
j.CLAUDE_EXE = __file__
j.etat_compte_claude = lambda force=False: "ok"
a.utilisable_maintenant = lambda: False
a.reponse_action = lambda *x, **k: None
a.essai_actif = lambda: False
j.recherche_seule = lambda d: None
j._compte.update(quand=time.time(), etat="ok")
appels = []
class Faux:
    mode = "limite"
    def demander(self, message, *x, **k):
        appels.append(message)
        return (j.message_limite("limite"), True) if self.mode == "limite" else ("Voici la réponse fictive.", False)
j.claude = Faux()
j._limite_connue.update(message="", quand=0.0)
Q = "raconte-moi une histoire fictive"
with contextlib.redirect_stdout(io.StringIO()):
    reps = [j.demander_avec_secours(Q, Q) for _ in range(5)]
verifier(len(appels) == 1, "cinq demandes à la limite : Claude n'est appelé qu'une fois", len(appels))
verifier(all(e and j.claude_indisponible(r) or "limite" in r for r, e in reps), "les cinq réponses parlent bien de la limite", [r[:40] for r, e in reps])
# Horloge limitée au module qui donne l'heure, sans toucher à la durée du quota.
from unittest.mock import patch as modifier_horloge
import jarvis_commandes_base as base_heure
for h, m, attendu in ((0, 5, "Il est minuit 5."), (12, 0, "Il est midi."), (1, 0, "Il est 1 heure."), (16, 20, "Il est 16 heures 20.")):
    with modifier_horloge.object(base_heure, "time", wraps=time) as horloge, contextlib.redirect_stdout(io.StringIO()):
        horloge.localtime.return_value = time.struct_time((2026, 12, 20, h, m, 0, 6, 354, -1))
        locale = j.demander_avec_secours("blabla. Quelle heure est-il ?", "blabla. Quelle heure est-il ?")
    verifier(len(appels) == 1 and not locale[1] and locale[0] == attendu, "pendant la limite, heure exacte sans appeler Claude : " + attendu, locale)
j._limite_connue["quand"] = time.time() - j.LIMITE_CONNUE_S - 1
Faux.mode = "ok"
with contextlib.redirect_stdout(io.StringIO()):
    r, e = j.demander_avec_secours(Q, Q)
verifier(len(appels) == 2 and not e and r == "Voici la réponse fictive.", "après cinq minutes Claude est rappelé et répond", (len(appels), r))
verifier(j._limite_connue["message"] == "", "la mémoire de la limite est effacée dès qu'il répond")
with contextlib.redirect_stdout(io.StringIO()):
    j.demander_avec_secours(Q, Q)
verifier(len(appels) == 3, "ensuite chaque demande repart vers Claude", len(appels))
class Panne:
    def demander(self, message, *x, **k):
        appels.append(message)
        return "Je n'arrive pas à joindre Claude.", True
j.claude = Panne()
with contextlib.redirect_stdout(io.StringIO()):
    j.demander_avec_secours(Q, Q); j.demander_avec_secours(Q, Q)
verifier(len(appels) == 5, "une panne de réseau n'est pas mémorisée : Claude est réessayé à chaque demande", len(appels))
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
