# -*- coding: utf-8 -*-
"""2.23, lot 37 (n° 23) : ce que l'aide, les nouveautés ou un bouton annoncent a toujours une réponse. Données fictives."""
import contextlib, io, os, sys
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
c = b.c
import jarvis_promis as P, jarvis_reglages_ui as U, jarvis_fenetres as F, jarvis_foyer as Y, jarvis_enfant as E
ok = []; pages = []
U.ouvrir = lambda *a, **k: pages.append(U._fenetre.pop("page", None))
def v(cond, quoi, detail=""):
    ok.append(bool(cond))
    if not cond: print("NON", quoi, "|", str(detail)[:200])
def dit(p):
    with contextlib.redirect_stdout(io.StringIO()): return str(c.commande_instantanee([p]) or "")
for p, page in (("efface mes enregistrements", "Rapports"), ("supprime tous mes enregistrements de voix", "Rapports"), ("efface ma conversation avec ton créateur", "Assistance"),
                ("ouvre la page assistance", "Assistance"), ("ouvre la page comptes", "Comptes"), ("montre-moi tes réglages de confidentialité", "Rapports"), ("ouvre la rubrique vie privée", "Rapports"),
                ("crée un nouveau coffre", "Mémoire"), ("connecte mon compte Google", "Comptes"), ("tu peux relier mon compte mail", "Comptes")):
    pages.clear(); r = dit(p); v(pages == [page] and "ouvre la page" in r, p, (pages, r))
    with patch.object(E, "actif", return_value=True): pages.clear(); r = dit(p); v(not pages, p + " (enfant)", (pages, r))
for p in ("ouvre YouTube", "efface la note", "ouvre la page d'accueil", "crée un dossier", "connecte le bluetooth", "va sur la page Facebook"): v(P.tot(p) is None, "laissé : " + p, P.tot(p))
v("mode léger" in dit("mets le mode léger"), "mets le mode léger"); v("tablette" in dit("change mon code"), "change mon code")
with patch.object(F, "trouver", return_value=None):
    v("pas de fenêtre Chrome" in dit("mets Chrome à gauche"), "fenêtre absente"); v(P.tard("mets la musique devant") is None and P.tard("mets la vidéo à gauche") is None, "pas une fenêtre")
with patch.object(F, "trouver", return_value=42): v(P.tard("mets Chrome à gauche") is None, "fenêtre présente : la commande habituelle")
v("crée une routine mode travail" in dit("lance la routine mode travail").lower() , "routine inconnue")
v("profil pour Léa" in dit("dis à Léa que je rentre tard"), "personne sans profil"); v(P.tard("dis à Google de chercher un vélo") is None and P.tard("dis à ton créateur que ça marche") is None, "pas une personne")
v("défi" in dit("donne-moi mon défi").lower(), "défi sans profil enfant")
v("Je ne vois pas « natation »" in dit("quel jour j'ai natation"), "rien au calendrier")
v("natation" in dit("j'ai natation mercredi à 14 heures"), "la phrase conseillée ajoute vraiment")
for p in ("quel jour j'ai natation", "à quelle heure j'ai natation", "c'est quand la natation", "quand est-ce que j'ai natation"): v("ercredi à 14 heures" in dit(p), "retrouvé : " + p, dit(p))
v("Noël" in dit("c'est quand Noël"), "les fêtes : comme avant"); v(P.tard("quand j'ai dit ça") is None, "récit laissé")
print(sum(ok), "/", len(ok)); assert all(ok)
