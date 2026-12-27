# -*- coding: utf-8 -*-
"""
JARVIS - associer le Freebox Player POP (Android TV) à Jarvis, une seule fois.

Lance ce fichier, puis regarde la télé : un code de 6 caractères s'y affiche. Tape-le ici.
Jarvis crée alors son propre certificat (dossier « tele », jamais publié) et peut ensuite piloter le Player :
allumer, éteindre, volume, chaînes, pause... Comme la télécommande de l'application Google TV.
"""
import asyncio
import os
import sys

DOSSIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DOSSIER)

import jarvis_tele


_echecs = []        # codes de diagnostic fixes (jamais le code tapé, l'adresse ni le message d'erreur)


def _diagnostics(codes):
    """Après coup, hors de l'échange avec la télé : jarvis_maison.diagnostic ne note rien si Jarvis n'a pas transmis
    son accord à cette fenêtre, ne crée aucune préférence et ne lève jamais."""
    try:
        import jarvis_maison
        for code in dict.fromkeys(codes):
            jarvis_maison.diagnostic("association", code)
    except Exception:
        pass


async def associer(ip):
    from androidtvremote2 import AndroidTVRemote, InvalidAuth, CannotConnect, ConnectionClosed
    os.makedirs(jarvis_tele.DOSSIER_CERT, exist_ok=True)
    tele = AndroidTVRemote("Jarvis", jarvis_tele.CERT, jarvis_tele.CLE, ip)
    await tele.async_generate_cert_if_missing()
    try:
        await tele.async_connect()
        print("Le Player est déjà associé à Jarvis : rien à faire.")
        tele.disconnect()
        return True
    except InvalidAuth:
        pass
    except (CannotConnect, ConnectionClosed) as erreur:
        print("Je n'arrive pas à joindre le Player :", erreur)
        _echecs.append("tv_injoignable")
        return False
    for essai in range(3):
        await tele.async_start_pairing()
        code = input("\nRegarde la télé : tape ici le code affiché (6 caractères), puis Entrée : ").strip()
        try:
            await tele.async_finish_pairing(code)
            print("Associé !")
            await tele.async_connect()
            print("Connexion réussie au Player.")
            tele.disconnect()
            return True
        except InvalidAuth:
            print("Code refusé, on recommence (un nouveau code va s'afficher).")
            _echecs.append("tv_code")
        except ConnectionClosed:
            print("La télé a fermé la fenêtre du code, on recommence.")
            _echecs.append("tv_fermee")
    return False


def _noter_associee(appareil):
    """Retient dans tele/teles.json que cette télé est associée (Jarvis s'y connecte alors dès son démarrage)."""
    import json
    try:
        with open(jarvis_tele.FICHIER_TELES, encoding="utf-8-sig") as f:
            donnees = json.load(f)
        for tele in donnees.get("teles", []):
            if tele.get("appareil", "").lower() == appareil.lower():
                tele["associee"] = True
        with open(jarvis_tele.FICHIER_TELES, "w", encoding="utf-8") as f:
            json.dump(donnees, f, ensure_ascii=False, indent=1)
    except (OSError, ValueError) as erreur:
        print("Réglage des télés non mis à jour :", erreur)


_annule = []        # 2.24 : une ou plusieurs télés trouvées, mais aucune choisie


def _demander_numero(combien, essais=5):
    """2.24 : le numéro choisi. Un numéro faux est expliqué et redemandé (avant, l'outil s'arrêtait en disant qu'il ne trouvait
    pas la télé). None : Entrée sans rien, ou cinq réponses fausses."""
    import re
    for essai in range(essais):
        try:
            rep = input(f"Tape le numéro de la bonne télé, de 1 à {combien}, puis Entrée (Entrée sans rien pour annuler) : ").strip()
        except EOFError:
            return None
        if not rep:
            return None
        m = re.fullmatch(r"(?:n°|no|numéro|numero|la|le)?\s*([0-9]{1,3})\s*[.)]?", rep.lower())
        if m and 1 <= int(m[1]) <= combien:
            return int(m[1])
        print(f"Il n'y a pas de télé numéro {int(m[1])} : les numéros vont de 1 à {combien}." if m else
              f"Je n'ai pas compris. Tape seulement le chiffre écrit devant la télé, de 1 à {combien}.")
    return None


def _choisir_sur_le_reseau():
    """2.23 (n° 190) : sans Freebox, ou avec plusieurs télés : la liste de celles qui s'annoncent. (nom, ip) ou (None, None)."""
    import jarvis_tele_reseau
    print("Je cherche les télés Android TV et Google TV sur ton réseau (quelques secondes)...")
    liste = jarvis_tele_reseau.chercher(forcer=True, duree=5.0)
    if not liste:
        return None, None
    choix = liste[0]
    if len(liste) > 1:
        print("\nJ'ai trouvé plusieurs télés :")
        for i, t in enumerate(liste, 1):
            print(f"  {i}. {t['nom']}")
        numero = _demander_numero(len(liste))
        if not numero:
            _annule.append(True)
            return None, None
        choix = liste[numero - 1]
        print(f"Tu as choisi : {choix['nom']}.")
    return choix["nom"], choix["ip"]


def main():
    appareil = sys.argv[1] if len(sys.argv) > 1 else None        # une autre télé que le Player (voir tele/teles.json)
    nom = appareil or "Freebox Player POP"
    try:
        ip = jarvis_tele._adresse_freebox(appareil=appareil)
    except Exception:
        ip = None
    trouvee = None
    if not ip and appareil:
        ip = jarvis_tele.adresse(appareil=appareil)
    elif not ip:
        del _annule[:]
        trouvee, ip = _choisir_sur_le_reseau()
        nom = trouvee or "de télé Android TV ou Google TV"
    del _echecs[:]
    if not ip and _annule:                           # trouvée mais pas choisie : ce n'est pas une télé injoignable
        print("Aucune télé choisie : rien n'a été changé. Relance « associe la télé » quand tu veux.")
    elif not ip:
        print(f"Je ne trouve pas {nom} sur le réseau. La télé est allumée, et sur le même réseau que ce PC ?")
        _diagnostics(["tv_injoignable"])
    else:
        print(f"{nom} trouvé. Allume la télé, puis attends le code.")
        try:
            ok = asyncio.run(associer(ip))
        except Exception:
            _diagnostics(["tv_erreur"])
            raise
        if ok and appareil:
            _noter_associee(appareil)
        if ok and trouvee:
            import jarvis_tele_reseau
            jarvis_tele_reseau.garder(trouvee)
        if not ok:                                   # un code mal tapé puis une association réussie n'est pas un échec
            _diagnostics(_echecs)
        print("\nC'est fini, tu peux fermer cette fenêtre." if ok else "\nÇa n'a pas marché : relance ce fichier.")
    input("\nAppuie sur Entrée pour fermer.")


if __name__ == "__main__":
    main()
