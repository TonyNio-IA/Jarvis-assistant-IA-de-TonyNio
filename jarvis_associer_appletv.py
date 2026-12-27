# -*- coding: utf-8 -*-
"""
JARVIS - associer l'Apple TV à Jarvis, une seule fois.

Lance ce fichier, puis regarde la télé : un code à 4 chiffres s'y affiche, deux fois (une pour la
télécommande, une pour savoir ce qui passe). Tape chaque code ici. Les clés d'association sont rangées
dans le Gestionnaire d'identification de Windows, jamais dans un fichier.
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jarvis_appletv
from jarvis_coffre import lire, ranger


def _journal(texte):
    """Ce qui s'est passé (jamais de code ni de clé), pour comprendre un échec."""
    import time
    try:
        with open(__import__("jarvis_compte").chemin("jarvis.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("[association Apple TV %d/%m %H:%M:%S] ") + texte + "\n")
    except OSError:
        pass


_echecs = []        # codes de diagnostic fixes (jamais le code tapé, la clé, l'adresse ni le message d'erreur)


def _diagnostics(codes):
    """Après coup, hors de l'échange avec l'Apple TV : jarvis_maison.diagnostic ne note rien si Jarvis n'a pas transmis
    son accord à cette fenêtre, ne crée aucune préférence et ne lève jamais."""
    try:
        import jarvis_maison
        for code in dict.fromkeys(codes):
            jarvis_maison.diagnostic("association", code)
    except Exception:
        pass


async def associer(ip):
    import pyatv
    from pyatv.const import Protocol
    loop = asyncio.get_running_loop()
    trouves = await pyatv.scan(loop, hosts=[ip], timeout=5)
    if not trouves:
        print("L'Apple TV ne répond pas. Elle est allumée ?")
        _echecs.append("apple_erreur")
        return False
    if len(trouves) != 1 or not trouves[0].get_service(Protocol.Companion):
        print("Je n’ai pas identifié une seule Apple TV compatible avec la télécommande. Vérifie la télé sélectionnée.")
        _echecs.append("apple_erreur")
        return False
    conf = trouves[0]
    print(f"Apple TV trouvée : {conf.name}.")
    reussi = True
    for nom in ("Companion", "AirPlay"):
        protocole = getattr(Protocol, nom)
        if not conf.get_service(protocole):
            continue
        for essai in range(3):
            association = await pyatv.pair(conf, protocole, loop, name="Jarvis")
            try:
                await association.begin()
                # la saisie se fait à côté : la connexion avec l'Apple TV reste vivante pendant qu'on tape
                code = await loop.run_in_executor(None, input,
                                                  f"\n[{'télécommande' if nom == 'Companion' else 'ce qui passe'}] "
                                                  "Tape le code à 4 chiffres affiché sur la télé, puis Entrée : ")
                code = code.strip().replace(" ", "")
                if not (len(code) == 4 and code.isascii() and code.isdigit()):
                    print("Saisis uniquement les quatre chiffres du nouveau code.")
                    _echecs.append("apple_code")
                    continue
                association.pin(int(code))
                await association.finish()
                if association.has_paired:
                    cible, cle = jarvis_appletv.CIBLES[nom], association.service.credentials
                    if not cle or not ranger(cible, "Jarvis", cle) or lire(cible) != cle:
                        print("Le code est accepté, mais Windows n’a pas confirmé l’enregistrement de cette liaison.")
                        _journal(f"{nom} : enregistrement non confirmé")
                        _echecs.append("apple_erreur")
                        return False
                    print("Associé.")
                    _journal(f"{nom} : associé")
                    break
                print("Code refusé, on recommence.")
                _journal(f"{nom} : code refusé")
                _echecs.append("apple_code")
            except Exception as erreur:
                print("L’association a été interrompue. Vérifie que le code est toujours affiché sur la télé.")
                _journal(f"{nom} : {type(erreur).__name__}")
                _echecs.append("apple_erreur")
            finally:
                await association.close()
            await asyncio.sleep(5)                  # après un échec, l'Apple TV demande d'attendre quelques secondes
        else:
            reussi = False
    return reussi


def main():
    ip = jarvis_appletv.adresse()
    del _echecs[:]
    if not ip:
        print("Je ne trouve pas l'Apple TV sur le réseau.")
        _diagnostics(["apple_erreur"])
    else:
        print("Allume la télé sur l'Apple TV, puis attends le code.")
        try:
            ok = asyncio.run(associer(ip))
        except Exception as erreur:
            _journal(f"Association interrompue : {type(erreur).__name__}")
            _echecs.append("apple_erreur")
            ok = False
        if not ok:                                   # un code mal tapé puis une association réussie n'est pas un échec
            _diagnostics(_echecs)
        print("\nC'est fini, tu peux fermer cette fenêtre." if ok else "\nUne étape n'a pas marché : relance ce fichier.")
    input("\nAppuie sur Entrée pour fermer.")


if __name__ == "__main__":
    main()
