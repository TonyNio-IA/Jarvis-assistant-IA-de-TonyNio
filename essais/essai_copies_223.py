# -*- coding: utf-8 -*-
"""Essai 2.23 (n° 129) : la dernière bonne copie des fichiers de la personne. Dossiers jetables, données inventées."""
import json
import os
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_copies as C  # noqa: E402

R, BASES = [], []
LEO = os.path.join("profils", "leo", "memoire.json")
TOUS = ("config.json", "profils.json", "memoire.json", "rappels.json", "liste.json", LEO)


def note(ok, quoi):
    R.append(bool(ok))
    print("ok   " if ok else "ECHEC", quoi)


def ecrire(base, nom, v):
    f = os.path.join(base, nom)
    os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f, "w", encoding="utf-8") as s:
        s.write(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))


def texte(f):
    with open(f, encoding="utf-8") as s:
        return s.read()


def lire(base, nom):
    return json.loads(texte(os.path.join(base, nom)))


def copies(base):
    d = os.path.join(base, C.NOM)
    return os.listdir(d) if os.path.isdir(d) else []


def neuf():
    C._VUS.clear()
    b = tempfile.mkdtemp(prefix="copies-")
    BASES.append(b)
    for n, v in zip(TOUS, ({"nom": "Camille"}, {"principal": "Camille", "profils": ["leo"]}, {"faits": ["la voiture est au sous-sol"] * 5},
                           [{"texte": "payer la cantine"}], {"courses": ["lait"]}, {"faits": ["judo"]})):
        ecrire(b, n, v)
    return b


for abime, titre in (("", "vide"), ("{{{ pas valable ]]]", "charabia"), (None, "coupé en deux"), ("\x00\x00\x00", "rempli de zéros")):
    b = neuf()
    note(C.verifier(b) == [] and C.message(b) is None, f"{titre} : premier démarrage, rien à dire")
    avant = {n: lire(b, n) for n in TOUS}
    for n in TOUS:
        brut = texte(os.path.join(b, n))
        ecrire(b, n, brut[:len(brut) // 2] if abime is None else abime)
    r = C.verifier(b)
    note(len(r) == len(TOUS) and all(x["remis"] for x in r) and all(lire(b, n) == avant[n] for n in TOUS), f"{titre} : les {len(TOUS)} fichiers reviennent")
    m = C.message(b)
    note(m == "6 de mes fichiers étaient abîmés, j'ai remis la copie de tout à l'heure." and C.message(b) is None, f"{titre} : dit une seule fois")
    note(C.verifier(b) == [], f"{titre} : démarrage suivant normal")

b = neuf()
C.verifier(b)
os.remove(os.path.join(b, "config.json"))
os.remove(os.path.join(b, "liste.json"))
C.verifier(b)
note(lire(b, "config.json") == {"nom": "Camille"}, "config.json absent : remis")
note(not os.path.exists(os.path.join(b, "liste.json")) and "liste.json" not in copies(b), "liste supprimée exprès : elle ne revient pas, sa copie part")

b = neuf()
C.verifier(b)
ecrire(b, "memoire.json", {"faits": ["nouveau"]})
note(C.rafraichir(b) == 1, "un changement : une seule copie refaite")
note(C.rafraichir(b) == 0, "rien n'a changé : aucune écriture")
note("sous-sol" not in texte(C._copie(b, "memoire.json")), "vie privée : un souvenir effacé n'est plus dans la copie")
ecrire(b, "memoire.json", "{ab")
note(C.rafraichir(b) == 0 and "nouveau" in texte(C._copie(b, "memoire.json")), "abîmé pendant la marche : la bonne copie n'est pas écrasée")
C._VUS.clear()
C.verifier(b)
note(lire(b, "memoire.json") == {"faits": ["nouveau"]}, "puis remis au démarrage, avec le dernier état")
os.remove(os.path.join(b, "rappels.json"))
C.rafraichir(b)
note("rappels.json" not in copies(b), "supprimé pendant la marche : la copie part")
shutil.rmtree(os.path.join(b, "profils", "leo"))
C.rafraichir(b)
note(not [x for x in copies(b) if "leo" in x], "profil supprimé : ses copies partent")

b = neuf()
ecrire(b, "memoire.json", "charabia")
note(C.verifier(b) == [{"nom": "memoire.json", "remis": False}] and texte(C._copie(b, "memoire.json") + ".abime") == "charabia", "abîmé sans copie : gardé de côté")
note("je n'ai pas de copie" in (C.message(b) or ""), "abîmé sans copie : dit franchement")

b = neuf()
C.verifier(b)
vrai = C._octets


def occupe(f, essais=10):
    if f.endswith("memoire.json") and C.NOM not in f:
        raise PermissionError("occupé")
    return vrai(f, essais)


C._octets = occupe
C._VUS.clear()
r = C.verifier(b)
C._octets = vrai
note(r == [] and lire(b, "memoire.json")["faits"] and C.message(b) is None, "fichier occupé : jamais pris pour abîmé")

b = neuf()
ecrire(b, "rapports.json", {"niveau": "technique"})
ecrire(b, "telegram.json", {"x": 1})
C.verifier(b)
note(not [x for x in copies(b) if x.startswith(("rapports", "telegram"))], "rapports et Telegram : jamais copiés")
C.tout_effacer(b)
note(not copies(b), "tout effacer : les copies partent")

T = time.mktime((2026, 12, 25, 18, 0, 0, 0, 0, -1))
note(C._jour(T - 3600, T) == "de tout à l'heure" and C._jour(T - 86400, T) == "d'hier" and C._jour(T - 24 * 86400, T) == "du 1er décembre", "dates dites simplement")
b = neuf()
C.verifier(b)
t = time.time()
for _ in range(100):
    C.rafraichir(b)
ms = (time.time() - t) * 10
note(ms < 30, f"léger : {ms:.1f} ms par passage")
for b in BASES:
    shutil.rmtree(b, ignore_errors=True)
print("TOTAL", sum(R), "sur", len(R))
sys.exit(0 if all(R) else 1)
