# -*- coding: utf-8 -*-
"""Essai du contrôle des versions publiées (réseau remplacé par de fausses réponses : rien n'est téléchargé)."""
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI) if os.path.exists(os.path.join(os.path.dirname(ICI), "jarvis_maj.py")) else ICI
sys.path.insert(0, RACINE)
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(RACINE, "tests"))
import verifier_release_publiee as V  # noqa: E402

echecs = []


def verifie(nom, condition, detail=""):
    if not condition:
        echecs.append(nom)
        print("ECHEC", nom, detail)


def faux_depot(assets, body="", tag="v9.9", etiquettes=("v9.9", "v1.0")):
    version = {"tag_name": tag, "prerelease": False, "draft": False, "published_at": "2026-01-01T00:00:00Z", "body": body,
               "assets": [{"name": n, "browser_download_url": "https://exemple.invalid/" + n} for n in assets]}

    def lire_json(adresse):
        return [version] if "/releases" in adresse else [{"name": t} for t in etiquettes]
    return lire_json


muet = lambda *a, **k: None  # noqa: E731

# 1. fichiers manquants
p = V.controler(None, lire_json=faux_depot(["Installer-Jarvis.bat"]), sortie=muet)
verifie("fichiers manquants signalés", any("manquants" in x for x in p), str(p))

# 2. manifeste dont la signature est fausse : refusé
p = V.controler(None, lire_json=faux_depot(V.REQUIS), lire=lambda a: b'{"etiquette": "v9.9", "code": {}}' if a.endswith(".json") else b"AAAA",
                empreinte_flux=lambda a: "0" * 64, sortie=muet)
verifie("fausse signature refusée", any("manifeste refusé" in x for x in p), str(p))

# 3. étiquette inconnue
p = V.controler("v0.0", lire_json=faux_depot(V.REQUIS), sortie=muet)
verifie("étiquette inconnue signalée", any("aucune version publiée" in x for x in p), str(p))

# 4. aucune version stable
def seulement_pre(adresse):
    if "/releases" in adresse:
        return [{"tag_name": "v1.0", "prerelease": True, "assets": []}]
    return []
p = V.controler(None, lire_json=seulement_pre, sortie=muet)
verifie("aucune stable signalée", any("aucune version stable" in x for x in p), str(p))

# 5. les clés publiques de Jarvis refusent une signature quelconque
import base64  # noqa: E402
import jarvis_maj  # noqa: E402
verifie("signature quelconque refusée", jarvis_maj.verifier_signature(b"x", base64.b64encode(b"\x01" * 384)) is None)

print("Contrôle des publications :", "TOUT EST BON" if not echecs else f"{len(echecs)} échec(s) : {echecs}")
sys.exit(1 if echecs else 0)
