# -*- coding: utf-8 -*-
"""Essai de la lecture de la musique du PC (1.81) avec un faux dossier Musique (noms accentués compris)."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_musique_locale as m

racine = tempfile.mkdtemp(prefix="jarvis-faux-musique-")
for sous, nom in (("Barbara", "Göttingen - Barbara.mp3"), ("Barbara", "Nantes.flac"), ("Daft Punk", "Get Lucky.m4a"),
                  ("", "Imagine.wav"), ("", "notes.txt"), ("Daft Punk", "pochette.jpg")):
    d = os.path.join(racine, sous)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, nom), "wb").write(b"x")
m._dossiers_musique = lambda: [racine]
ouverts = []
os.startfile = lambda p: ouverts.append(p)
fichiers = m.trouver_fichiers()
assert len(fichiers) == 4, fichiers
for phrase, attendu in (("mets ma musique", "4 morceaux"), ("lis toute ma musique", "4 morceaux"),
                        ("mets de la musique avec le Media Player", "4 morceaux"),
                        ("mets Barbara de ma musique", "2 morceaux"), ("mets Imagine de ma musique", "1 morceau"),
                        ("lance ma musique au hasard", "4 morceaux"), ("mets Goettingen de ma musique", "ne trouve pas")):
    r = m.commande(phrase)
    print(phrase, "=>", r)
    assert r and attendu in r, (phrase, r)
assert m.commande("mets de la musique") is None and m.commande("mets de la musique sur YouTube") is None
assert m.commande("ouvre mon dossier musique") is None and m.commande("mets ma musique", enfant=True) is None
assert m.commande("mets de la musique sur la télé") is None
lecture = open(ouverts[0], encoding="utf-8").read()
assert "Göttingen" in lecture and lecture.startswith("#EXTM3U") and "notes.txt" not in lecture, lecture
print("OK :", len(ouverts), "listes ouvertes ;", ouverts[0])
