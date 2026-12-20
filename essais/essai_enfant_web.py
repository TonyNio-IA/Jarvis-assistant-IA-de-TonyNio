# Mode enfant simulé (sans toucher enfant.json) : aucune demande ne doit ouvrir le YouTube ordinaire
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import sys, os
sys.path.insert(0, _RACINE); os.chdir(_RACINE)
import jarvis_commandes as c, jarvis_enfant as e, jarvis_web as w
sys.stdout.reconfigure(encoding="utf-8")
# 20/12/2026 : un vrai verdict. Avant, cet essai affichait ses résultats sans jamais pouvoir être rouge.
_notes = []
def verifier(nom, cond, detail=""):
    _notes.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail != "" and not cond else ""))
ouverts = []
e.actif = lambda: True
e._ouvrir = lambda a: ouverts.append(a)
os.startfile = lambda a: ouverts.append(a)
w.navigateur_actif = lambda: False
for q in ["mes mots en vidéo", "mes mois la vidéo de mike et chichi est sur youtube kids", "may youtube kids",
          "mais la 3ème vidéo", "mets de la musique", "mets la reine des neiges", "joue une chanson de pirates",
          "mets une vidéo de dinosaures"]:
    avant = len(ouverts)
    r = c.commande_instantanee([q])
    print(f"{q!r} -> {r!r} | ouvert: {ouverts[avant:]}")
print("YouTube ordinaire ouvert :", any("youtube.com/" in a and "youtubekids" not in a for a in ouverts))
verifier("jamais une adresse hors de YouTube Kids en mode enfant", all(str(a).startswith("https://www.youtubekids.com") for a in ouverts), ouverts)
verifier("l'essai a bien ouvert des pages (sinon il ne prouve rien)", len(ouverts) >= 5, ouverts)
print(f"{sum(_notes)} / {len(_notes)} essais réussis.")
sys.exit(0 if all(_notes) else 1)
