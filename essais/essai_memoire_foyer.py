# -*- coding: utf-8 -*-
"""Essai de la mémoire du foyer (04/12/2026), dans un dossier temporaire : rien de réel n'est touché."""
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_memoire as M
import jarvis_profils as P
import jarvis_enfant as E

ok = ko = 0


def verif(nom, cond):
    global ok, ko
    if cond:
        ok += 1
    else:
        ko += 1
        print("RATE :", nom)


racine = tempfile.mkdtemp(prefix="jarvis_foyer_")
os.makedirs(os.path.join(racine, "profils", "tiz"))
os.makedirs(os.path.join(racine, "profils", "elo"))


def ecrire(chemin, d):
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)


ecrire(os.path.join(racine, "memoire.json"), {"faits": [
    {"texte": "Élodie est née le 12 mai 1990", "date": "2026-11-01 10:00", "source": "toi"},
    {"texte": "ma voiture est une Clio", "date": "2026-11-02 10:00", "source": "toi"}], "echanges": [
    {"date": "2026-12-04 08:00", "demande": "bonjour", "reponse": "bonjour"}]})
ecrire(os.path.join(racine, "profils", "tiz", "memoire.json"), {"faits": [
    {"texte": "ma console est une PS5", "date": "2026-11-03 10:00", "source": "toi"},
    {"texte": "Ma date de naissance : le 3 mars 2015", "date": "2026-11-04 10:00", "source": "toi"}], "echanges": []})

profils = {"tiz": {"prenom": "Tiziano", "enfant": True}, "elo": {"prenom": "Élodie"}}
etat = {"actif": None, "enfant": False}
P.actif = lambda: etat["actif"]
P._lire = lambda: profils
P.PRINCIPAL["prenom"] = "TonyNio"
E.actif = lambda: etat["enfant"]
M._racine_officielle = lambda: racine
M._peut_ranger = lambda: True              # comme dans le Jarvis qui tourne
M._vers_obsidian = lambda demarrage=False: None
M._invite = lambda: False


def profil(ident):
    etat["actif"] = ident
    etat["enfant"] = ident == "tiz"
    M.FICHIER = os.path.join(racine, "memoire.json") if not ident else os.path.join(racine, "profils", ident, "memoire.json")
    M._donnees = None


try:
    profil(None)
    textes = M.faits()
    verif("rangement : 4 souvenirs dans le foyer", len(textes) == 4)
    verif("foyer écrit", os.path.isfile(os.path.join(racine, "memoire_foyer.json")))
    verif("copie de sécurité", os.path.isfile(os.path.join(racine, "profils", "tiz", "memoire.avant_foyer.json")))
    perso = json.load(open(os.path.join(racine, "memoire.json"), encoding="utf-8"))
    verif("profil principal : échanges gardés", len(perso["echanges"]) == 1 and perso["faits"] == [])
    dits = M.faits_dits()
    verif("TonyNio voit la console de Tiziano", "Tiziano m'a dit : ma console est une PS5" in dits)
    verif("ses propres souvenirs sans prénom", "ma voiture est une Clio" in dits)
    verif("miens", M.faits(miens=True) == ["Élodie est née le 12 mai 1990", "ma voiture est une Clio"])

    # profil Tiziano (enfant)
    profil("tiz")
    verif("Tiziano voit la date de naissance d'Élodie", "Élodie est née le 12 mai 1990" in M.faits())
    verif("sa date de naissance à lui", M.faits(miens=True)[-1] == "Ma date de naissance : le 3 mars 2015")
    verif("pas la voiture de TonyNio comme la sienne", "TonyNio m'a dit : ma voiture est une Clio" in M.faits_dits())
    verif("l'enfant ne peut pas effacer un souvenir d'adulte", M.oublier("Élodie est née le 12 mai 1990") == M.PROTEGE)
    verif("l'enfant retient dans le foyer", M.retenir("le chat s'appelle Mimi") is True)
    verif("l'enfant peut effacer son propre souvenir", M.oublier("le chat s'appelle Mimi") == "le chat s'appelle Mimi")
    r = M.commande("retiens en secret que je prépare une carte pour maman")
    verif("secret retenu", r == ("dire", "C'est retenu, rien que pour toi."))
    verif("secret dans le profil", any(f.get("prive") for f in M._charger()["faits"]))
    M.tout_effacer()
    verif("l'enfant efface tout : les souvenirs d'adultes restent", "Élodie est née le 12 mai 1990" in M.faits())

    # profil Élodie : voit le foyer, pas le secret de Tiziano
    profil("elo")
    verif("Élodie ne voit pas le secret de Tiziano", not any("carte pour maman" in t for t in M.faits()))
    verif("Élodie voit le foyer", "Élodie est née le 12 mai 1990" in M.faits())
    verif("même phrase, autre personne : deux souvenirs", M.retenir("ma voiture est une Clio") is True)
    verif("déjà retenu pour elle", M.retenir("ma voiture est une Clio") is False)
    verif("corriger ne touche pas la voiture de TonyNio",
          M.corriger("ma voiture est une Twingo") == "ma voiture est une Clio")
    profil(None)
    verif("la voiture de TonyNio est toujours une Clio", "ma voiture est une Clio" in M.faits(miens=True))
    verif("celle d'Élodie a changé", "Élodie m'a dit : ma voiture est une Twingo" in M.faits_dits())
    ctx = M.contexte()
    verif("contexte : entête du foyer", "foyer de" in ctx and "Élodie m'a dit : ma voiture est une Twingo" in ctx)
    verif("contexte assistants", "Élodie m'a dit : ma voiture" in M.contexte_assistant("voiture"))
    verif("Tiziano avait effacé ce qu'il m'avait appris", not any("PS5" in t for t in M.faits()))
    # changement fait par un autre profil pendant que celui-ci est chargé : relu
    M.faits()
    foyer = json.load(open(os.path.join(racine, "memoire_foyer.json"), encoding="utf-8"))
    foyer["faits"].append({"texte": "le code du portail est 1234", "date": "2026-12-04 12:00", "auteur": "elo"})
    import time
    time.sleep(0.05)
    ecrire(os.path.join(racine, "memoire_foyer.json"), foyer)
    os.utime(os.path.join(racine, "memoire_foyer.json"), None)
    verif("relu après un changement extérieur", "le code du portail est 1234" in M.faits())
    verif("secret retiré du texte", M._sans_secret("je prépare une surprise, c'est un secret") == ("je prépare une surprise", True))
    verif("pas de secret", M._sans_secret("le chat est gris")[1] is False)
finally:
    shutil.rmtree(racine, ignore_errors=True)

print(f"{ok} réussis, {ko} ratés.")
