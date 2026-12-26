"""Vérifie le bandeau des rappels sans lancer de fenêtre ni lire les données du PC."""
import ast
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
import sys
import time

def extraire(fichier, nom, **env):
    p = Path(__file__).resolve().parents[1] / fichier
    n, = [n for n in ast.walk(ast.parse(p.read_text(encoding="utf-8-sig")))
          if isinstance(n, ast.FunctionDef) and n.name == nom]
    env["time"] = time
    exec(compile(ast.Module(body=[n], type_ignores=[]), str(p), "exec"), env)
    return env[nom]

def verifier():
    etat = NS(invite=False, profil="A", enfant=False)
    extras = NS(invite=lambda: etat.invite)
    profils = NS(actif=lambda: etat.profil, auteur_memoire=lambda x: x)
    t = time.time() + 900
    liste = [dict(quand=t, pour="A", message="Privé A"),
             dict(quand=t+1, pour="B", message="Privé B"),
             dict(quand=t+2, foyer=True, message="Famille")]
    prochain = extraire("jarvis_commandes.py", "prochain_rappel", jarvis_extras=extras, jarvis_enfant=NS(actif=lambda: etat.enfant),
                        _pour_qui=lambda: etat.profil, _lire_rappels=lambda: liste)
    lire = extraire("jarvis_affichage.py", "_prochain_rappel",
                    jarvis_claude=NS(jarvis_commandes=NS(prochain_rappel=prochain)))
    ecran = NS(_rappel_lu=0, _rappel=None)
    with patch.dict(sys.modules, jarvis_extras=extras, jarvis_profils=profils):
        assert lire(ecran)[2] == "Privé A"
        etat.profil = "B"
        assert lire(ecran)[2] == "Privé B"
        etat.profil = "C"
        assert lire(ecran)[2] == "Famille"
        etat.invite = True
        assert lire(ecran) is None
        liste.append(dict(quand=t+3, nom="secret", message="Le minuteur secret"))
        assert prochain()[2] == "Minuteur"
        etat.invite = False
        assert lire(ecran)[2] == "Famille"
        etat.enfant = True                              # 2.23 (n° 157) : un enfant ne voit que ses rappels, pas ceux de la maison
        assert prochain() is None
        etat.profil = "B"
        assert prochain()[2] == "Privé B"
    print("Bandeau des rappels : 8/8")

if __name__ == "__main__":
    verifier()

