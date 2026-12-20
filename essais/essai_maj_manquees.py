import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import io, json, sys
sys.path.insert(0, _RACINE)
import urllib.request
import jarvis_maj as m
sys.stdout.reconfigure(encoding="utf-8")
# 20/12/2026 : un vrai verdict. Avant, cet essai affichait ses résultats sans jamais pouvoir être rouge.
_notes = []
def verifier(nom, cond, detail=""):
    _notes.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail != "" and not cond else ""))
m._testeur = lambda: False
m.version_actuelle = lambda: "1.30"
def faux(rep):
    class R(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): pass
    return lambda req, *a, **k: R(json.dumps(rep(req.full_url)).encode())
M = m.MARQUE_FORCEE
liste = [{"tag_name": "v1.33", "body": "normale"}, {"tag_name": "v1.32", "body": M}, {"tag_name": "v1.31", "body": M}, {"tag_name": "v1.30", "body": ""}]
urllib.request.urlopen = faux(lambda u: liste if "per_page" in u else liste[0])
m.verifier(); print("1.30 -> derniere 1.33 normale, 1.31/1.32 forcees manquees :", m.disponible, "forcee =", m.forcee)
verifier("une mise à jour forcée sautée rend la suivante forcée", m.disponible and m.disponible[0] == "1.33" and m.forcee is True, (m.disponible, m.forcee))
m.version_actuelle = lambda: "1.32"
m.verifier(); print("1.32 -> 1.33 normale (rien de force manque) :", m.disponible, "forcee =", m.forcee)
verifier("aucune forcée sautée : mise à jour normale", m.disponible and m.disponible[0] == "1.33" and m.forcee is False, (m.disponible, m.forcee))
print(f"{sum(_notes)} / {len(_notes)} essais réussis.")
sys.exit(0 if all(_notes) else 1)
