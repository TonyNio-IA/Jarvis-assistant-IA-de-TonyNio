# -*- coding: utf-8 -*-
"""Essai fictif : Netflix et Deezer (et leurs voisins) ne doivent partir ni vers YouTube ni vers une autre application.
Tout passe par le bac à sable : rien n'est ouvert, aucun fichier personnel n'est lu."""
import sys
from pathlib import Path
from unittest.mock import patch
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as b

c = b.c
resultats = []
ouvertures = []


def test(phrase, attendu, interdit=("youtube",)):
    """Une phrase doit ouvrir une adresse contenant `attendu` et aucune de `interdit`."""
    del ouvertures[:]
    _, reponse, effets = b.essayer(phrase)
    vus = [unquote(str(u)).lower() for u in ouvertures] + [unquote(str(e)).lower() for e in effets]
    ok = any(attendu in v for v in vus) and not any(i in v for v in vus for i in interdit)
    resultats.append(ok)
    print(("OK  " if ok else "ECHEC"), phrase, "->", attendu, "|", vus[:2], "|", str(reponse)[:60])


def test_sans_plateforme(phrase, interdit):
    """Garde-fou : une demande sans plateforme ne doit pas être détournée."""
    del ouvertures[:]
    _, reponse, effets = b.essayer(phrase)
    vus = [unquote(str(u)).lower() for u in ouvertures] + [unquote(str(e)).lower() for e in effets]
    ok = not any(i in v for v in vus for i in interdit)
    resultats.append(ok)
    print(("OK  " if ok else "ECHEC"), phrase, "-> pas", interdit, "|", vus[:2])


with patch.object(c.jarvis_web, "ouvrir_devant", side_effect=lambda *a, **k: ouvertures.append(a[0] if a else "")):
    with patch.object(c, "_menu_demarrer", return_value={}), patch.object(c, "_store", {}), \
            patch.object(c, "_application_windows", return_value=None), \
            patch.object(c, "_programme_sans_raccourci", return_value=None), \
            patch.object(c, "applications_connues", return_value={}):
        # usages existants à préserver
        test("ouvre Netflix et mets le film Coco", "netflix.com")
        test("mets Stromae sur Deezer", "deezer.com")
        test("lance Stromae sur Spotify", "spotify.com")
        test("ouvre Deezer", "deezer.com")
        test("ouvre Netflix", "netflix.com")
        test("va sur le site de Netflix", "netflix.com")
        # noms mal entendus ou mal découpés
        test("ouvre nette flix", "netflix.com")
        test("ouvre Netflixe", "netflix.com")
        test("lance Stranger Things sur nette flix", "netflix.com")
        test("mets Stranger Things sur Netflix", "netflix.com")
        test("regarde Stranger Things sur netflics", "netflix.com")
        test("ouvre dee zer", "deezer.com")
        test("ouvre dizer", "deezer.com")
        test("mets Stromae sur dee zer", "deezer.com")
        test("joue Stromae sur dizeur", "deezer.com")
        with patch("jarvis_musique._piloter_session", return_value="absent"), \
                patch("jarvis_demandes1412._etat_son", return_value="ferme"), \
                patch.dict("jarvis_demandes1412._ouverture", service="", quand=0):
            test("mets de la musique sur Deezer", "deezer.com")
        test("va sur Netflix et mets le film Coco", "netflix.com/search?q=coco")
        test("peux-tu lancer des vidéos à partir de Netflix ?", "netflix.com")
        test("lance Deezer musique", "deezer.com")
        test("lance Deezer puis cherche Stromae", "deezer.com")
        # garde-fous : sans plateforme, le comportement habituel reste
        test_sans_plateforme("ouvre YouTube", ("netflix.com", "deezer.com"))
        test_sans_plateforme("mets Stromae sur YouTube", ("netflix.com", "deezer.com"))

print(sum(resultats), "/", len(resultats))
sys.exit(0 if all(resultats) else 1)
