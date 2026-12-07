# -*- coding: utf-8 -*-
"""1.80 : recherches YouTube / Google / Wikipedia / Amazon faites en local (phrases vues chez une utilisatrice : Gemini n'a pas
Internet et repondait "je ne peux pas faire de recherche"), couleur du reacteur mal entendue, "l'application YouTube".
Tout se passe dans le bac a sable : rien n'est ouvert sur le PC."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import sys
sys.path.insert(0, os.path.join(_RACINE, "tests")); sys.path.insert(0, _RACINE)
import bac_a_sable as b
n = e = 0
def ok(c, nom):
    global n, e
    n += 1
    if not c:
        e += 1
    print("OK   " if c else "ERREUR", nom)
def cherche(phrase, quoi, site, url_part):
    traitee, r, actions = b.essayer(phrase)
    bon = bool(r) and quoi in str(r).lower() and site in str(r) and any(url_part in a for a in actions)
    ok(bon, f"{phrase} -> {r} {[a[:60] for a in actions][:1]}")
cherche("Fais une recherche YouTube sur les derniers glitches GTA 6.", "glitches gta 6", "YouTube", "youtube.com/results")
cherche("Fais une recherche sur YouTube des derniers glitchs GTA 6.", "glitchs gta 6", "YouTube", "youtube.com/results")
cherche("Fais une recherche tube sur les derniers glitch GTA 6.", "glitch gta 6", "YouTube", "youtube.com/results")
cherche("Je veux que tu ouvres YouTube et que tu me mettes les dernières glitches sorties sur GTA 6.", "glitches sorties sur gta 6", "YouTube", "youtube.com/results")
cherche("Tu peux m'ouvrir une page Google avec les derniers glitches de GTA 6.", "glitches de gta 6", "Google", "google.com/search")
cherche("Ouvre YouTube et cherche des vidéos de chats", "vidéos de chats", "YouTube", "youtube.com/results")
cherche("Ouvre YouTube et mets les dernières vidéos de Squeezie", "squeezie", "YouTube", "youtube.com/results")
cherche("Fais-moi une recherche sur Google sur la recette du gratin", "recette du gratin", "Google", "google.com/search")
cherche("Fais une recherche sur la recette du gratin sur Google", "recette du gratin", "Google", "google.com/search")
cherche("Cherche sur YouTube les derniers glitches GTA 6", "glitches gta 6", "YouTube", "youtube.com/results")
cherche("Ouvre Google et cherche un restaurant italien", "restaurant italien", "Google", "google.com/search")
cherche("Ouvre une page YouTube pour les bandes annonces de films", "bandes annonces", "YouTube", "youtube.com/results")
cherche("Fais une recherche sur Amazon pour un casque audio", "casque audio", "Amazon", "amazon.fr")
cherche("Lance une recherche sur YouTube de musique relaxante", "musique relaxante", "YouTube", "youtube.com/results")
cherche("Cherche des vidéos de chats sur YouTube", "vidéos de chats", "YouTube", "youtube.com/results")
cherche("Fais une recherche Wikipédia sur le trou noir", "trou noir", "Wikip", "wikipedia.org")
# la couleur du reacteur, mal entendue
for ph in ("Je veux que tu mettes le racteur en range", "Pour la couleur du Raptor, je veux orange.", "Mets le rappeur en orage",
           "Je veux que tu mettes le réacteur en orange."):
    traitee, r, actions = b.essayer(ph)
    ok(bool(r) and "orange" in str(r) and "réacteur" in str(r), f"{ph} -> {r}")
# ouvrir YouTube lui-meme : le site, pas une video au hasard
for ph in ("Lance l'application YouTube", "Ouvre YouTube", "Ouvre le site YouTube"):
    traitee, r, actions = b.essayer(ph)
    ok(bool(r) and "YouTube" in str(r) and "recherche" not in str(r) and any(a.endswith("youtube.com") for a in actions), f"{ph} -> {r} {actions[:1]}")
# ce qui ne doit PAS changer
traitee, r, actions = b.essayer("Est-ce qu'il y aura un orage demain ?")
ok(bool(r) and "orange" not in str(r).lower() and "réacteur" not in str(r), "l'orage reste la météo : " + str(r))
traitee, r, actions = b.essayer("Mets Get Lucky de Daft Punk")
ok(not any("google.com/search" in a for a in actions), "une chanson reste une chanson : " + str(r))
traitee, r, actions = b.essayer("Cherche le fichier facture sur mon PC")
ok(not any("google.com/search" in a for a in actions), "chercher un fichier reste local : " + str(r))
print(f"\nRÉSULTAT : {n - e} bons, {e} ratés")
sys.exit(1 if e else 0)
