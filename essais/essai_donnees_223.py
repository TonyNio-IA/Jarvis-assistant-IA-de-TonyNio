# -*- coding: utf-8 -*-
"""Essai de jarvis_donnees (2.23) : fichier occupé, fichier abîmé, écriture refusée plutôt qu'un contenu perdu.
Tout se passe dans un dossier provisoire, avec des données fictives."""
import json, os, sys, tempfile, threading, time
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_config
BASE = tempfile.mkdtemp(prefix="essai-donnees-")
jarvis_config.DOSSIER = BASE
jarvis_config.chemin = lambda nom: os.path.join(BASE, nom)
import jarvis_donnees as D
import jarvis_copies as C

BONS, RATES = 0, 0


def note(ok, quoi):
    global BONS, RATES
    BONS, RATES = BONS + bool(ok), RATES + (not ok)
    print(("OK   " if ok else "NON  ") + quoi)


def plein(n):
    return os.path.join(BASE, n)


def brut(n, t, age=10):
    with open(plein(n), "w", encoding="utf-8") as f:
        f.write(t)
    os.utime(plein(n), (time.time() - age,) * 2)


class Occupe:
    """Un autre programme tient le fichier (vrai verrou de Windows : aucun partage)."""
    def __init__(self, nom):
        self.nom = nom

    def __enter__(self):
        import ctypes
        from ctypes import wintypes as w
        self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        self.k.CreateFileW.restype = w.HANDLE
        self.k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
        self.k.CloseHandle.argtypes = [w.HANDLE]
        self.h = self.k.CreateFileW(plein(self.nom), 0x80000000, 0, None, 3, 0, None)
        assert self.h not in (None, w.HANDLE(-1).value), "verrou impossible"
        return self

    def __exit__(self, *a):
        self.k.CloseHandle(self.h)


# 1. l'ordinaire
note(D.lire_json("a.json", {"x": 0}) == {"x": 0}, "absent : la valeur par défaut")
note(D.ecrire_json("a.json", {"prénom": "Élio"}) and D.lire_json("a.json") == {"prénom": "Élio"}, "écrit puis relu, accents compris")
note(not [n for n in os.listdir(BASE) if n.endswith((".tmp", ".abime"))], "rien ne traîne à côté")
v = D.lire_json("a.json"); v["y"] = 1
note("y" not in D.lire_json("a.json"), "chaque lecture rend un objet neuf")

# 2. occupé un court instant : on attend, rien n'est perdu
brut("b.json", '["un", "deux"]')
with Occupe("b.json") as o:
    threading.Timer(0.1, lambda: None).start()
    libere = threading.Thread(target=lambda: (time.sleep(0.1), o.k.CloseHandle(o.h), setattr(o, "h", None)))
    libere.start()
    lu = D.lire_json("b.json", [])
    libere.join()
note(lu == ["un", "deux"], "occupé 0,1 s : lu quand même")

# 3. occupé longtemps : valeur par défaut, mais l'écriture suivante est refusée
brut("c.json", '["souvenir 1", "souvenir 2"]')
with Occupe("c.json"):
    lu = D.lire_json("c.json", [], signaler=False)
note(lu == [], "occupé longtemps : valeur par défaut")
note(D.ecrire_json("c.json", lu + ["nouveau"]) is False, "écrire par-dessus un fichier non lu : refusé")
note(json.load(open(plein("c.json"), encoding="utf-8")) == ["souvenir 1", "souvenir 2"], "les souvenirs sont toujours là")
try:
    D.ecrire_json_ou_erreur("c.json", []); leve = False
except OSError:
    leve = True
note(leve, "la version « ou erreur » prévient l'appelant")
lu = D.lire_json("c.json", [])
note(lu == ["souvenir 1", "souvenir 2"] and D.ecrire_json("c.json", lu + ["nouveau"]), "relu : l'écriture remarche")
note(len(D.lire_json("c.json")) == 3, "le nouveau souvenir s'est ajouté aux anciens")
with Occupe("c.json"):
    D.lire_json("c.json", [], signaler=False)
D._NON_LUS[plein("c.json")] -= 120
note(D.ecrire_json("c.json", ["repart"]) and len(json.load(open(plein("c.json.abime"), encoding="utf-8"))) == 3,
     "jamais relu depuis une minute : écrit, l'ancien contenu gardé à côté")

# 4. occupé pendant l'écriture
brut("d.json", '{"n": 1}')
D.lire_json("d.json")
with Occupe("d.json"):
    fait = D.ecrire_json("d.json", {"n": 2})
note(fait is False and D.lire_json("d.json") == {"n": 1} and not os.path.exists(plein("d.json.tmp")), "occupé pendant l'écriture : dit non, ancien contenu entier")
note(D.ecrire_json("d.json", {"n": 2}) and D.lire_json("d.json") == {"n": 2}, "libéré : l'écriture passe")

# 5. abîmé, sans copie
brut("e.json", '{"n": 1, "moit')
note(D.lire_json("e.json", {}, signaler=False) == {}, "abîmé sans copie : valeur par défaut")
note(D.ecrire_json("e.json", {"n": 5}) and open(plein("e.json.abime"), encoding="utf-8").read().endswith("moit"), "l'abîmé est gardé à côté avant d'être réécrit")
brut("vide.json", "")
note(D.lire_json("vide.json", [], signaler=False) == [] and D.ecrire_json("vide.json", [1]) and not os.path.exists(plein("vide.json.abime")), "fichier vide : rien à garder à côté")
with open(plein("oct.json"), "wb") as f:
    f.write(b"\xff\xfe\x00\x81\x8d")
note(D.lire_json("oct.json", {}, signaler=False) == {} and D.ecrire_json("oct.json", {"ok": 1}), "octets illisibles : pas de plantage")

# 6. abîmé pendant que Jarvis tourne, avec une copie
D.ecrire_json("memoire.json", {"souvenirs": ["le chat s'appelle Pixel"]})
os.utime(plein("memoire.json"), (time.time() - 10,) * 2)
C.verifier(BASE)
brut("memoire.json", '{"souvenirs": ["le ch')
note(D.lire_json("memoire.json", {}) == {"souvenirs": ["le chat s'appelle Pixel"]}, "abîmé en marche : la copie est remise tout de suite")
note((C.message(BASE) or "").startswith("Un de mes fichiers était abîmé") and C.message(BASE) is None, "dit une seule fois")
brut("memoire.json", '{"souvenirs": ["nouv', age=0)
note(D.lire_json("memoire.json", {}, signaler=False) == {}, "à moitié écrit à l'instant : la copie n'est pas remise par-dessus")

# 7. plusieurs fils à la fois
D.ecrire_json("m.json", {"n": 0})
souci = []


def tourner(k):
    for i in range(40):
        if not D.ecrire_json("m.json", {"n": k * 100 + i}):
            souci.append("écriture")
        if not isinstance(D.lire_json("m.json", None), dict):
            souci.append("lecture")


fils = [threading.Thread(target=tourner, args=(k,)) for k in range(6)]
[t.start() for t in fils]; [t.join() for t in fils]
note(not souci, f"240 écritures et lectures mêlées sans raté {souci[:3]}")
t0 = time.perf_counter()
for _ in range(200):
    D.lire_json("a.json")
note(time.perf_counter() - t0 < 0.5, "200 lectures : toujours rapides")
print(f"TOTAL {BONS} sur {BONS + RATES}")
sys.exit(1 if RATES else 0)
