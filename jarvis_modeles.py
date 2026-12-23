# -*- coding: utf-8 -*-
"""JARVIS - les modèles d'écoute téléchargés : version figée, empreinte contrôlée, copie de secours - 2.22 (23/12/2026).

Pourquoi : l'auteur de Parakeet a remplacé son fichier en ligne et l'écoute s'est dégradée sans message sur une partie des
PC. Whisper était pris de la même façon (« la dernière version »). Désormais chaque fichier a une version et une empreinte
précises ; si le site d'origine ne répond plus ou ne donne plus le bon fichier, Jarvis prend la copie identique du projet."""
import hashlib
import os
import re
import urllib.error
import urllib.request

SECOURS = "https://github.com/TonyNio-IA/Jarvis-fichiers-de-secours/releases/download/{lot}/{fichier}"
DELAI_RESEAU = 45                # secondes sans rien recevoir avant d'abandonner une adresse
MORCEAU = 1 << 20

# NE PAS remettre « main » : pour changer de modèle, le comparer d'abord sur de vraies voix, puis changer révision et empreintes.
WHISPER_REVISION = "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66"
WHISPER_ORIGINE = "https://huggingface.co/Systran/faster-whisper-base/resolve/" + WHISPER_REVISION + "/{fichier}"
WHISPER_LOT = "whisper-base-ebe41f7"
WHISPER = {                                          # taille en octets, SHA-256
    "config.json": (2309, "56a6d8110d311f19c8f0471e562832c7527f146b567275bfca59fcf7c184da9a"),
    "vocabulary.txt": (459861, "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913"),
    "tokenizer.json": (2203239, "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab"),
    "model.bin": (145217532, "d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9"),
}


def adresse_secours(lot, fichier):
    return SECOURS.format(lot=lot, fichier=fichier) if SECOURS else None


def _taille(chemin):
    try:
        return os.path.getsize(chemin)
    except OSError:
        return -1


def complet(dossier, attendus):
    """Vrai si tous les fichiers sont là, à la bonne taille (l'empreinte est contrôlée une fois, à la réception)."""
    return all(_taille(os.path.join(dossier, f)) == attendus[f][0] for f in attendus)


def empreinte(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as entree:
        while True:
            bloc = entree.read(MORCEAU)
            if not bloc:
                return h.hexdigest()
            h.update(bloc)


def _recevoir_de(adresse, part, taille):
    deja = max(0, _taille(part))
    if deja > taille:                                # reste d'un autre fichier
        os.remove(part)
        deja = 0
    if deja == taille:
        return
    entetes = {"User-Agent": "Jarvis-assistant"}
    if deja:
        entetes["Range"] = f"bytes={deja}-"
    with urllib.request.urlopen(urllib.request.Request(adresse, headers=entetes), timeout=DELAI_RESEAU) as reponse:
        if deja and reponse.status != 206:           # le site ne reprend pas : ce fichier repart de zéro
            deja = 0
        annonce = re.search(r"/(\d+)", reponse.headers.get("Content-Range") or "")
        total = int(annonce.group(1)) if annonce else deja + int(reponse.headers.get("Content-Length") or 0)
        if total and total != taille:                # le fichier a été remplacé : inutile de tout recevoir
            raise IOError("fichier différent de celui attendu")
        with open(part, "ab" if deja else "wb") as sortie:
            while True:
                bloc = reponse.read(MORCEAU)
                if not bloc:
                    break
                deja += len(bloc)
                if deja > taille:
                    raise IOError("fichier plus grand que prévu")
                sortie.write(bloc)
    if deja != taille:
        raise IOError("téléchargement interrompu")


def recevoir(adresses, final, taille, sha):
    """Met en place « final » depuis la première adresse qui donne exactement le bon fichier. Un téléchargement coupé reprend
    où il s'était arrêté, même sur l'autre adresse (c'est le même fichier). Lève la dernière erreur si aucune ne convient."""
    os.makedirs(os.path.dirname(final), exist_ok=True)
    part, derniere = final + ".part", None
    for adresse in [a for a in adresses if a]:
        try:
            _recevoir_de(adresse, part, taille)
            if empreinte(part) != sha:
                raise IOError("fichier reçu abîmé")
            os.replace(part, final)
            return adresse
        except Exception as erreur:
            derniere = erreur
            if isinstance(erreur, OSError) and getattr(erreur, "errno", None) == 28:
                raise                                # disque plein : l'autre adresse n'y changera rien
            if "interrompu" not in str(erreur) and not isinstance(erreur, urllib.error.URLError) and _taille(part) >= taille:
                try:
                    os.remove(part)                  # reçu en entier mais faux : ne jamais le compléter
                except OSError:
                    pass
    raise derniere or IOError("aucune adresse")


def whisper(racine):
    """Le dossier du modèle Whisper figé. Déjà présent : rendu tout de suite, sans aller sur Internet. Sinon il est reçu et
    contrôlé, fichier par fichier."""
    ancien = os.path.join(racine, "models--Systran--faster-whisper-base", "snapshots", WHISPER_REVISION)
    if complet(ancien, WHISPER):
        return ancien
    dossier = os.path.join(racine, "base-" + WHISPER_REVISION[:7])
    for f, (taille, sha) in WHISPER.items():
        if _taille(os.path.join(dossier, f)) != taille:
            print(f"Whisper : téléchargement de {f}.")
            de = recevoir((WHISPER_ORIGINE.format(fichier=f), adresse_secours(WHISPER_LOT, f)), os.path.join(dossier, f), taille, sha)
            if SECOURS and de == adresse_secours(WHISPER_LOT, f):
                print(f"Whisper : {f} pris sur la copie de secours.")
    return dossier
