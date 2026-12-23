"""Invitation Discord, sans contact réseau ni lancement de navigateur."""
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_discord as d
import jarvis_soutien
import jarvis_extras

positifs = ("ouvre ton Discord", "ouvre le Discord de Jarvis",
            "lance le Discord de Jarvis", "ouvre ton serveur Discord", "emmène-moi sur ton Discord",
            "je veux rejoindre le serveur Discord de Jarvis", "donne-moi le lien de ton Discord",
            "peux-tu ouvrir le Discord officiel de Jarvis s’il te plaît ?",
            "Jarvis, ouvrez votre Discord, s'il vous plaît !", "Pouvez-vous rejoindre Discord ?")
# 2.22 : « ouvre Discord » seul ouvre l'application (un utilisateur l'a redit cinq fois de suite)
negatifs = ("ouvre Discord", "lance Discord", "ferme Discord", "n’ouvre pas Discord", "ouvre le Discord de mon ami",
            "ouvre juste l’application Discord", "c’est quoi Discord ?", "ouvre Discord salon cinéma",
            "il a dit ouvre Discord", "ouvre mon serveur Discord", "je ne veux pas rejoindre Discord")
for phrase in negatifs:
    assert not d.demande(phrase), phrase
with patch.object(d, "ouvrir", return_value=True) as ouvrir:
    for phrase in positifs:
        assert d.demande(phrase), phrase
        reponse = b.c.commande_instantanee([phrase, "ouvre Discord"])
        assert "invitation" in str(reponse), (phrase, reponse)
    assert ouvrir.call_count == len(positifs), ouvrir.call_count
with tempfile.TemporaryDirectory() as dossier, patch.dict(os.environ, LOCALAPPDATA=dossier), \
     patch.object(os, "startfile") as lancer, patch.object(jarvis_soutien, "enfant", return_value=False), \
     patch.object(jarvis_extras, "invite", return_value=False):
    assert not d.apres_succes("2.18")
    with patch.object(d, "_essai", return_value=False):
        assert d.apres_succes("2.18")
        assert not d.apres_succes("2.18")
        assert not d.apres_succes("?")
        lancer.assert_called_once_with(d.INVITATION)
        with patch.object(jarvis_soutien, "enfant", return_value=True):
            assert not d.ouvrir()
        with patch.object(jarvis_extras, "invite", return_value=True):
            assert not d.ouvrir()
        lancer.side_effect = OSError()
        assert not d.apres_succes("2.19")
        assert not d.apres_succes("2.19")
        assert lancer.call_count == 2
print("OK - Discord 2.18 : voix, collisions, profils, versions et navigateur absent")
import jarvis_affichage as A
import pygame
from types import SimpleNamespace
pygame.font.init()
vue = SimpleNamespace(_forme=0)
cycle = 5 * A.DUREE_IDEE + A.DUREE_CHAINE_YOUTUBE
with patch.object(A.time, "time", return_value=2 * cycle + 2 * A.DUREE_IDEE + 1):
    with patch.object(jarvis_soutien, "bandeau_autorise", return_value=True):
        assert A.Affichage._invite(vue) == d.BANDEAU
    with patch.object(jarvis_soutien, "bandeau_autorise", return_value=False):
        assert A.Affichage._invite(vue) != d.BANDEAU
for w, h in ((150, 25), (300, 65), (600, 130)):
    vue.police_discussion = pygame.font.SysFont("segoeui", h // 3)
    surf = pygame.Surface((w, h))
    d.dessiner(pygame, vue, surf, w/2, h/2, w, h)
    assert surf.get_rect().contains(vue._zone_discord) and vue._zone_discord.collidepoint(w/2, h/2)
    image = vue._image_discord
    d.dessiner(pygame, vue, surf, w/2, h/2, w, h)
    assert image is vue._image_discord
print("OK - Discord : rotation, dessin et cache")
vue._saisie = vue.glisse = None
zone = vue._zone_discord
def souris(type_ev):
    ev = SimpleNamespace(type=type_ev, button=1, pos=zone.center)
    with patch.object(pygame.event, "get", return_value=[ev]):
        A.Affichage._evenements(vue)
with patch.object(d, "clic") as clic:
    souris(pygame.MOUSEBUTTONDOWN)
    vue._zone_discord = None
    souris(pygame.MOUSEBUTTONUP)
    assert not clic.called
    vue._zone_discord = zone
    souris(pygame.MOUSEBUTTONDOWN)
    souris(pygame.MOUSEBUTTONUP)
    clic.assert_called_once()
print("OK - Discord : aucune activation pendant une transition de bandeau")
with patch.object(b.c, "_menu_demarrer", return_value={"discord":("Discord","d.lnk")}), \
     patch.object(b.c, "_store", {}), patch.object(b.c, "_apprendre"), patch.object(d, "ouvrir") as ouvrir:
    _, r, effets = b.essayer("ouvre juste l’application Discord")
    assert not ouvrir.called and any("d.lnk" in str(e) for e in effets), (r, effets)
print("OK - application Discord explicite conservée")
