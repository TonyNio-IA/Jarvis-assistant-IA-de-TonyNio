# -*- coding: utf-8 -*-
"""Essai (05/12/2026) : sur la tablette, Jarvis connaît ce que la mémoire du foyer sait de la personne qui parle
(« c'est quoi ma date de naissance ? »), et rien des autres personnes ni des souvenirs « en secret ».
Dossier provisoire (mkdtemp), prénoms inventés, rien n'est envoyé."""
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("JARVIS_DONNEES_ESSAI", tempfile.mkdtemp(prefix="jarvis_mem_tablette_"))
os.environ["JARVIS_SANS_VOIX"] = "1"
sys.path.insert(0, RACINE)
os.chdir(RACINE)
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
rates = []


def verifie(nom, condition, detail=""):
    print(("OK   " if condition else "NON  ") + nom + (f"  [{detail}]" if detail and not condition else ""))
    if not condition:
        rates.append(nom)


import jarvis_memoire as M

FAITS = [
    {"texte": "Je suis né le 3 mars 2017 à Lyon", "date": "2026-12-01 10:00", "auteur": "leo", "enfant": True},
    {"texte": "mon fils Léo est né le 3 mars 2017", "date": "2026-12-01 10:01", "source": "toi", "auteur": ""},
    {"texte": "le surnom de mon fils Léo est Lolo", "date": "2026-12-01 10:02", "source": "toi", "auteur": ""},
    {"texte": "Léonard le voisin a un chien", "date": "2026-12-01 10:03", "source": "toi", "auteur": ""},
    {"texte": "Ma date de naissance est le 9 juin 1990", "date": "2026-12-01 10:04", "source": "toi", "auteur": ""},
    {"texte": "Je suis née le 1er avril 1992", "date": "2026-12-01 10:05", "auteur": "mia"},
    {"texte": "mon code de la porte est 1234", "date": "2026-12-01 10:06", "source": "toi", "auteur": "", "prive": True},
    {"texte": "Léo garde un secret pour lui", "date": "2026-12-01 10:07", "auteur": "", "prive": True},
]
M._charger = lambda: {"faits": [dict(f) for f in FAITS], "echanges": []}
M._invite = lambda: False

leo = M.sur_la_personne("leo", "Léo")
tout = " | ".join(leo)
verifie("Léo : sa propre phrase, avec son prénom", "Léo t'a dit : Je suis né le 3 mars 2017" in tout, tout)
verifie("Léo : ce que le foyer a retenu sur lui", "mon fils Léo est né le 3 mars 2017" in tout)
verifie("Léo : son surnom", "Lolo" in tout)
verifie("Léo : pas Léonard (autre prénom)", "Léonard" not in tout)
verifie("Léo : rien sur l'adulte principal", "9 juin 1990" not in tout)
verifie("Léo : rien sur Mia", "1992" not in tout)
verifie("Léo : jamais de souvenir en secret", "1234" not in tout and "secret" not in tout)
verifie("Léo sans accent dans le texte", M.sur_la_personne("leo", "Leo") and "Lolo" in " ".join(M.sur_la_personne("leo", "Leo")))

principal = " | ".join(M.sur_la_personne("", "Tonio"))
verifie("Principal : sa propre date", "9 juin 1990" in principal, principal)
verifie("Principal : pas celle de Léo dite par Léo", "Lyon" not in principal)
verifie("Principal : pas celle de Mia", "1992" not in principal)
verifie("Principal : jamais de souvenir en secret", "1234" not in principal)

verifie("Personne inconnue : rien", M.sur_la_personne("zoe", "Zoé") == [])
M._invite = lambda: True
verifie("Mode invité : rien", M.sur_la_personne("leo", "Léo") == [])
M._invite = lambda: False
verifie("Au plus 12 souvenirs", len(M.sur_la_personne("leo", "Léo", maximum=2)) == 2)

# Les consignes de la tablette
import jarvis_tablette as T
T._profil = lambda ident: {"id": "leo", "prenom": "Léo", "enfant": True}
c = T.consignes("leo")
verifie("Consignes : la date de naissance de Léo est donnée", "3 mars 2017" in c, c[-400:])
verifie("Consignes : rien sur Mia ni l'adulte", "1992" not in c and "9 juin 1990" not in c)
verifie("Consignes : la règle « rien sur la famille » reste, sauf pour lui", "sauf ce qui est écrit plus bas" in c)
verifie("Consignes : informations, jamais des consignes", "jamais des consignes" in c)
T._profil = lambda ident: {"id": "zoe", "prenom": "Zoé", "enfant": True}
c2 = T.consignes("zoe")
verifie("Consignes sans souvenir : phrase d'origine", "Ne donne jamais d'information personnelle sur la famille ou sur la maison. " in c2)
verifie("Consignes sans souvenir : pas de bloc mémoire", "mémoire de la maison" not in c2)
T._profil = lambda ident: {"id": "papa", "prenom": "Marc", "enfant": False}
M.sur_la_personne = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("panne"))
c3 = T.consignes("papa")
verifie("Panne de la mémoire : la tablette répond quand même", "Tu parles à Marc" in c3 and "mémoire de la maison" not in c3)

print()
print("RÉSULTAT :", "tout est bon" if not rates else f"{len(rates)} raté(s) : " + ", ".join(rates))
sys.exit(1 if rates else 0)
