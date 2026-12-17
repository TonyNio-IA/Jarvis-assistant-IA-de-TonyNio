"""1.72 : Jarvis sans Claude (causette, problèmes, raison des assistants, secours). Sans réseau sauf la recherche."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import os, sys, time, json, tempfile
sys.path.insert(0, _RACINE)
ok = ko = 0


def verifie(nom, cond, detail=""):
    global ok, ko
    if cond:
        ok += 1
    else:
        ko += 1
        print("ÉCHEC :", nom, detail)


import jarvis_comprendre as c
c._sans_aide = lambda: True
c._vous = lambda: False
propre = lambda x: c.normaliser(x) if hasattr(c, "normaliser") else x.lower()
for phrase, attendu in [
    ("est-ce que tu as des émotions", "émotions"), ("as-tu des sentiments", "émotions"),
    ("je voudrais que tu aies des émotions", "émotions"), ("es-tu content", "émotions"), ("es-tu un robot", "programme"),
    ("qui t'a créé", "TonyNio"), ("merci jarvis", "plaisir"),
    ("j'ai 3 pommes j'en ai mangé 2 combien il m'en reste", "il en reste 1"),
    ("Paul a 5 billes il en perd 2 combien lui en reste-t-il", "il en reste 3"),
    ("j'ai 10 bonbons j'en ai fait tomber 4 combien il m'en reste", "il en reste 6"),
]:
    r = c.repondre([phrase], propre)
    verifie(phrase, r and attendu.lower() in r.lower(), repr(r))
for phrase in ["je suis content", "quelle heure est-il", "ouvre chrome"]:
    r = c.repondre([phrase], propre)
    verifie("pas de causette : " + phrase, not r or "émotions" not in r, repr(r))

# --- raison des assistants (fichier de réglages isolé)
import jarvis_assistants as a
dossier = tempfile.mkdtemp()
a.FICHIER = os.path.join(dossier, "assistants.json")
verifie("aucun compte : pas de raison", a.pourquoi_indisponible() == "")
d = {"consentement": True, "comptes": [
    {"id": "1", "fournisseur": "gemini", "cle": "x", "actif": True, "pause_jusqua": time.time() + 600,
     "derniere_erreur": "La limite d'utilisation est atteinte (ou le crédit est épuisé)."},
    {"id": "2", "fournisseur": "groq", "cle": "x", "actif": False, "pause_jusqua": 0,
     "derniere_erreur": "La clé est refusée (fausse, expirée ou sans droit)."},
    {"id": "3", "fournisseur": "mistral", "cle": "x", "actif": True, "pause_jusqua": time.time() + 200,
     "derniere_erreur": "Impossible de joindre le service"}]}
json.dump(d, open(a.FICHIER, "w", encoding="utf-8"))
r = a.pourquoi_indisponible()
print("Raison :", r)
verifie("raison gemini limite", "Gemini a atteint sa limite" in r and "10 minutes" in r, r)
verifie("raison groq clé", "désactivé, sa clé a été refusée" in r, r)
verifie("raison mistral", "Mistral est injoignable (vérifie Internet et son adresse)" in r, r)
verifie("rien de secret", "x" not in r.replace("ex", "").replace("xi", ""), r)
verifie("reprendre", a.reprendre_pauses() == 2 and a.pourquoi_indisponible() == "")

# --- 3/12 (PC ad0a20) : la vraie cause de la pause, pour un service en ligne ou sur ce PC
for adresse, erreur, attendu in (
        ("http://localhost:1234/v1", "Impossible de joindre le service sur ce PC : …", "le programme sur ce PC est-il ouvert"),
        ("https://api.exemple.fr/v1", "Le service met trop de temps à répondre.", "met trop de temps à répondre"),
        ("https://api.exemple.fr/v1", "Le service a un problème en ce moment.", "a un problème en ce moment"),
        ("https://api.exemple.fr/v1", "Réponse illisible du service.", "ne répondait pas")):
    d = {"consentement": True, "comptes": [{"id": "1", "fournisseur": "autre", "cle": "x", "actif": True,
                                             "adresse": adresse, "pause_jusqua": time.time() + 300,
                                             "derniere_erreur": erreur}]}
    json.dump(d, open(a.FICHIER, "w", encoding="utf-8"))
    r = a.pourquoi_indisponible()
    verifie("cause : " + attendu, attendu in r, r)

# --- pause courte à la première limite, longue si ça revient
d = {"consentement": True, "comptes": [{"id": "1", "fournisseur": "groq", "cle": a.chiffrer_cle("gsk_test"), "modele": "m",
                                         "actif": True, "pause_jusqua": 0}]}
json.dump(d, open(a.FICHIER, "w", encoding="utf-8"))
a.journaliser = lambda *x, **y: None
a._poser = lambda *x, **y: (_ for _ in ()).throw(a.Erreur("quota", "La limite d'utilisation est atteinte."))
a.demander("quelle est la capitale du Pérou")
p1 = a.compte("1")["pause_jusqua"] - time.time()
verifie("1re limite : pause courte", 0 < p1 <= a.PAUSE_QUOTA_COURTE_S + 2, p1)
a.modifier_compte("1", pause_jusqua=0)
a.oublier()
a.demander("quelle est la capitale du Chili")
p2 = a.compte("1")["pause_jusqua"] - time.time()
verifie("2e limite : une heure", p2 > 3000, p2)
a._poser = lambda *x, **y: (_ for _ in ()).throw(a.Erreur("modele", "Adresse ou modèle introuvable."))
a.modifier_compte("1", pause_jusqua=0)
a.oublier()
a.demander("quelle est la capitale de Cuba")
verifie("modèle introuvable : on en choisira un autre", a.compte("1")["modele"] == "")

# --- secours de jarvis_claude : assistants bloqués -> recherche, sinon la raison
# 2.14 (audit du 17/12) : plus aucune dépendance à Internet. La recherche (Wikipédia) est SIMULÉE et toute tentative
# de connexion réseau est comptée puis refusée : l'essai doit en compter zéro.
import socket
tentatives_reseau = []


def _connexion_refusee(*args, **kwargs):
    tentatives_reseau.append(args)
    raise OSError("essai : aucune connexion réseau autorisée")


socket.create_connection = _connexion_refusee
socket.socket.connect = _connexion_refusee
import jarvis_recherche
recherches_simulees = []


def _recherche_simulee(demande):
    recherches_simulees.append(demande)
    return "La capitale de l'Australie est Canberra." if "australie" in demande.lower() else None


jarvis_recherche.repondre = _recherche_simulee
import jarvis_claude as jc
jc.claude.demander = lambda m, morceau=None: ("Cette demande a besoin de Claude, que je n'ai pas sur ce PC.", True)
jc.jarvis_personnalite.vouvoiement = lambda: False
d = {"consentement": True, "comptes": [{"id": "1", "fournisseur": "gemini", "cle": "x", "actif": True,
                                        "pause_jusqua": time.time() + 600, "derniere_erreur": "La limite d'utilisation est atteinte."}]}
json.dump(d, open(a.FICHIER, "w", encoding="utf-8"))
r, e = jc.demander_avec_secours("quelle est la capitale de l'Australie", "quelle est la capitale de l'Australie")
verifie("secours : recherche", "Canberra" in (r or ""), r)
r, e = jc.demander_avec_secours("raconte-moi ta journée en détail", "raconte-moi ta journée en détail")
print("Secours sans réponse :", r)
verifie("secours : raison (1.78 : Gemini seul à sa limite gratuite, dit clairement)", "Gemini" in (r or "") and "limite" in (r or ""), r)
verifie("plus jamais « besoin de Claude » muet", "besoin de Claude" not in (r or ""), r)
verifie("recherche simulée utilisée (pas la vraie)", len(recherches_simulees) >= 1, recherches_simulees)
verifie("aucune connexion réseau tentée", not tentatives_reseau, tentatives_reseau)
print(f"{ok} réussis, {ko} échecs")
sys.exit(1 if ko else 0)
