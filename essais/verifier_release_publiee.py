# -*- coding: utf-8 -*-
"""Contrôle d'une version déjà PUBLIQUE sur GitHub (lecture seule, gratuit, rien n'est écrit ni installé).

    python tests\\verifier_release_publiee.py              -> la dernière version stable
    python tests\\verifier_release_publiee.py v1.75        -> une version précise (stable ou pré-version)
    python tests\\verifier_release_publiee.py v1.75 --code -> vérifie aussi chaque fichier du code, à l'étiquette

Ce que ça vérifie :
  1. la version a ses 4 fichiers : Installer-Jarvis.exe, Installer-Jarvis.bat, manifeste.json, manifeste.sig ;
  2. la signature du manifeste est bonne (mêmes clés publiques que Jarvis) et il est bien celui de cette étiquette ;
  3. l'empreinte SHA-256 de chaque fichier publié correspond au manifeste signé ;
  4. si les notes de la version affichent un tableau d'empreintes, il est identique ;
  5. (avec --code) chaque fichier du code, à cette étiquette, a l'empreinte du manifeste ;
  6. inventaire : étiquettes sans version publiée, versions sans manifeste signé (anciennes : seulement signalé).
Code de sortie 0 : tout est bon ; 1 : au moins un problème."""
import hashlib
import json
import os
import re
import sys
import urllib.request

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

DEPOT = "TonyNio-IA/Jarvis-assistant-IA-de-TonyNio"
API = f"https://api.github.com/repos/{DEPOT}"
REQUIS = ("Installer-Jarvis.exe", "Installer-Jarvis.bat", "manifeste.json", "manifeste.sig")


def _ouvrir(adresse, timeout=60):
    return urllib.request.urlopen(urllib.request.Request(adresse, headers={"User-Agent": "Jarvis-controle"}), timeout=timeout)


def lire(adresse):
    with _ouvrir(adresse) as r:
        return r.read()


def lire_json(adresse):
    return json.loads(lire(adresse).decode("utf-8"))


def empreinte_flux(adresse):
    """SHA-256 (majuscules) d'un fichier téléchargé en flux : rien n'est gardé sur le disque."""
    h = hashlib.sha256()
    with _ouvrir(adresse, 120) as r:
        for morceau in iter(lambda: r.read(1 << 20), b""):
            h.update(morceau)
    return h.hexdigest().upper()


def controler(etiquette=None, code=False, lire=lire, lire_json=lire_json, empreinte_flux=empreinte_flux, sortie=print):
    """Renvoie la liste des problèmes (vide : tout est bon). Les trois fonctions réseau sont remplaçables pour les essais."""
    import jarvis_maj
    problemes = []

    def mal(texte):
        problemes.append(texte)
        sortie("PROBLÈME  " + texte)

    def bien(texte):
        sortie("ok        " + texte)

    versions = lire_json(API + "/releases?per_page=100")
    etiquettes = [t["name"] for t in lire_json(API + "/tags?per_page=100")]
    if etiquette:
        cible = next((v for v in versions if v.get("tag_name") == etiquette), None)
        if not cible:
            mal(f"aucune version publiée pour l'étiquette {etiquette}")
            return problemes
    else:
        cible = next((v for v in versions if not v.get("prerelease") and not v.get("draft")), None)
        if not cible:
            mal("aucune version stable trouvée")
            return problemes
    tag = cible["tag_name"]
    sortie(f"Version contrôlée : {tag} ({'pré-version' if cible.get('prerelease') else 'stable'}, publiée le {cible.get('published_at')})")
    actifs = {a["name"]: a["browser_download_url"] for a in cible.get("assets", [])}

    manquants = [n for n in REQUIS if n not in actifs]
    if manquants:
        mal("fichiers manquants dans la version : " + ", ".join(manquants))
    else:
        bien("les 4 fichiers sont là")

    manifeste = None
    if "manifeste.json" in actifs and "manifeste.sig" in actifs:
        donnees, signature = lire(actifs["manifeste.json"]), lire(actifs["manifeste.sig"])
        try:
            manifeste = jarvis_maj.verifier_manifeste(donnees, signature)
            bien(f"signature du manifeste valide (clé {manifeste.get('_cle')})")
        except ValueError as erreur:
            mal(f"manifeste refusé : {erreur}")
        if manifeste:
            if manifeste.get("etiquette") != tag:
                mal(f"le manifeste est celui de {manifeste.get('etiquette')}, pas de {tag}")
            else:
                bien("le manifeste est bien celui de cette étiquette")

    if manifeste:
        publie = manifeste.get("publication") or {}
        if not publie:
            mal("le manifeste ne donne aucune empreinte des fichiers publiés")
        for nom, attendue in publie.items():
            if nom not in actifs:
                mal(f"{nom} est dans le manifeste mais pas dans la version")
                continue
            vraie = empreinte_flux(actifs[nom])
            if vraie == str(attendue).upper():
                bien(f"{nom} : empreinte conforme au manifeste")
            else:
                mal(f"{nom} : empreinte {vraie[:12]}… différente du manifeste {str(attendue)[:12]}…")
        bloc = re.search(r"<!-- jarvis:empreintes -->(.*?)<!-- /jarvis:empreintes -->", cible.get("body") or "", re.S)
        if bloc:
            for nom, valeur in re.findall(r"\|\s*([\w.\-]+)\s*\|\s*`([0-9A-Fa-f]{64})`", bloc.group(1)):
                if nom in publie and publie[nom].upper() != valeur.upper():
                    mal(f"{nom} : le tableau des notes ne correspond pas au manifeste")
                elif nom in publie:
                    bien(f"{nom} : tableau des notes identique")
        else:
            sortie("à noter   les notes de la version n'ont pas de tableau d'empreintes")
        if code:
            for chemin, attendue in sorted((manifeste.get("code") or {}).items()):
                adresse = f"https://raw.githubusercontent.com/{DEPOT}/{tag}/{chemin}"
                try:
                    vraie = jarvis_maj.empreinte_canonique(chemin, lire(adresse))
                except Exception as erreur:
                    mal(f"{chemin} : illisible à l'étiquette {tag} ({type(erreur).__name__})")
                    continue
                if vraie != str(attendue).upper():
                    mal(f"{chemin} : empreinte différente du manifeste")
            if not any("illisible" in p or "différente" in p for p in problemes):
                bien(f"{len(manifeste.get('code') or {})} fichiers du code conformes au manifeste")

    # inventaire
    publiees = {v["tag_name"] for v in versions}
    sans_version = [t for t in etiquettes if t not in publiees]
    sortie(f"Inventaire : {len(versions)} versions publiées, {len(etiquettes)} étiquettes (100 premières)")
    if sans_version:
        sortie("à noter   étiquettes sans version publiée : " + ", ".join(sans_version[:30]) + (" …" if len(sans_version) > 30 else ""))
    sans_manifeste = [v["tag_name"] for v in versions if not any(a["name"] == "manifeste.sig" for a in v.get("assets", []))]
    if sans_manifeste:
        sortie("à noter   versions sans manifeste signé : " + ", ".join(sans_manifeste[:30]) + (" …" if len(sans_manifeste) > 30 else ""))
    return problemes


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    p = controler(args[0] if args else None, code="--code" in sys.argv)
    print("\nRésultat :", "TOUT EST BON" if not p else f"{len(p)} problème(s)")
    sys.exit(1 if p else 0)
