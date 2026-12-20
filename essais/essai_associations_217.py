# -*- coding: utf-8 -*-
"""2.17 (objectif 8) : associations de fichiers et origine des applications, en LECTURE SEULE. Tables fictives
injectées (aucune lecture du vrai Windows, aucun nom réel), bac à sable : rien n'est ouvert ni modifié."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
    import jarvis_associations as A
ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:300]})" if not cond else ""), flush=True)


def moteur(q):
    del b.bloque[:]
    with contextlib.redirect_stdout(io.StringIO()):
        r = b.essayer(q)
    return str(r[1]), list(r[2])


demandes = []
FAUX = {".pdf": "Lecteur Fictif", ".docx": "Texte Fictif.exe", ".jpg": "Visionneuse Fictive", ".mp3": "Musique Fictive",
        ".mp4": "Cinéma Fictif", ".odt": "Choisir une application"}
A.lecture_association = lambda ext: (demandes.append(ext), FAUX.get(ext))[1]
A.liste_applications = lambda: {"calculette fictive": ("Calculette Fictive", "shell:AppsFolder\\Editeur.Calculette_abc!App"),
                                "dessin fictif": ("Dessin Fictif", "shell:AppsFolder\\{6D80}\\dessin\\dessin.exe"),
                                "photos fictives": ("Photos Fictives", "shell:AppsFolder\\Editeur.Photos_abc!App")}

# 1. Lire une association
for q, nom in [("avec quoi s'ouvre un pdf", "Lecteur Fictif"), ("avec quoi s'ouvrent les pdf", "Lecteur Fictif"),
               ("quel programme ouvre les fichiers docx", "Texte Fictif"), ("quelle est l'application par défaut pour les photos", "Visionneuse Fictive"),
               ("quel logiciel lit les mp3 sur ce pc", "Musique Fictive"), ("c'est quoi le programme par défaut pour les vidéos", "Cinéma Fictif"),
               ("quelle application ouvre les .pdf", "Lecteur Fictif"), ("Jarvis, avec quel logiciel s'ouvrent les documents word s'il te plaît", "Texte Fictif"),
               ("quel est le logiciel par défaut pour la musique", "Musique Fictive")]:
    r = A.commande(q)
    verifier(r and nom in r and "D'après Windows" in r and ".exe" not in r, f"« {q} » → {nom}", r)
r = A.commande("avec quoi s'ouvre un odt")
verifier(r and "associé aux documents ODT" in r, "phrase correcte (« aux », pas « à les »)", r)
verifier(r and "Je n'ai pas pu lire" in r and "Choisir" not in r, "aucune association : c'est dit, sans inventer", r)
r = A.commande("quel programme ouvre les fichiers png")
verifier(r and "Je n'ai pas pu lire" in r, "extension sans réponse de Windows : c'est dit", r)
verifier(set(demandes) <= {".pdf", ".docx", ".jpg", ".mp3", ".mp4", ".odt", ".png"}, "seules des extensions sont demandées à Windows", demandes)

# 2. Ne jamais changer
for q in ["change le programme qui ouvre les pdf", "mets Lecteur Fictif comme application par défaut pour les pdf", "modifie les associations de fichiers",
          "tu peux changer le logiciel par défaut pour la musique"]:
    r = A.commande(q)
    verifier(r and "Je ne change pas" in r and A.RIEN in r, f"« {q} » : refus expliqué", r)

# 3. La page des paramètres : ouverte, rien d'autre ; pas pour un enfant
r, effets = moteur("ouvre les applications par défaut")
verifier("Applications par défaut" in r and any(A.PAGE_DEFAUT in e for e in effets) and len(effets) == 1, "la page des paramètres est demandée, une seule action", (r, effets))
r = A.commande("ouvre les applications par défaut", enfant=True)
verifier("réservé aux parents" in r, "profil enfant : refusé", r)

# 4. Origine des applications
r = A.commande("est-ce que la calculette fictive vient du store")
verifier(r and "Calculette Fictive" in r and "Microsoft Store ou de Windows" in r, "application empaquetée reconnue, sans trancher entre Store et Windows", r)
r = A.commande("d'où vient l'application dessin fictif")
verifier(r and "programme classique" in r, "programme classique reconnu", r)
r = A.commande("est-ce que trucinconnu vient du microsoft store")
verifier(r and "Je ne trouve pas" in r, "application absente : c'est dit", r)
r = A.commande("combien d'applications j'ai")
verifier(r and "compte 3 applications, dont 2 viennent" in r and "Fictif" not in r, "compte sans énumérer les noms", r)
r = A.commande("quelles applications sont installées sur ce pc")
verifier(r and "compte 3" in r, "« quelles applications sont installées » : le compte", r)

# 5. Ce qui n'est pas pour ce module
for q in ["c'est quoi mon navigateur par défaut", "change le navigateur par défaut", "d'où vient le vent", "d'où vient ce bruit", "avec quoi s'ouvre une bouteille",
          "ouvre le fichier pdf", "quel programme regarder ce soir", "d'où vient le mot fenêtre", "ouvre mes téléchargements", "quel logiciel pour faire du montage"]:
    verifier(A.commande(q) is None, f"« {q} » : laissé au reste de Jarvis", A.commande(q))

# 6. Par le moteur entier ; puis sans table (essai) : Windows n'est pas interrogé
for q, mot in [("avec quoi s'ouvre un pdf", "Lecteur Fictif"), ("change le programme qui ouvre les pdf", "Je ne change pas"),
               ("d'où vient l'application photos fictives", "Microsoft Store"), ("combien d'applications j'ai", "compte 3")]:
    r, effets = moteur(q)
    verifier(mot in r and not effets, f"moteur : « {q} » → réponse locale, aucune action", (r, effets))
r, effets = moteur("c'est quoi mon navigateur par défaut")
verifier("navigateur par défaut" in r, "moteur : le navigateur garde sa réponse", r)
A.lecture_association = A.liste_applications = None
r = A.commande("avec quoi s'ouvre un pdf")
verifier(r and "Je n'ai pas pu lire" in r, "en essai, sans table : aucune lecture du vrai Windows", r)
r = A.commande("combien d'applications j'ai")
verifier(r == "Je n'ai pas pu lire la liste des applications de Windows.", "en essai, sans liste : aucune lecture du vrai menu Démarrer", r)
source = open(A.__file__, encoding="utf-8").read()
verifier(not re.search(r"winreg|SetValue|CreateKey|assoc\.exe|ftype|subprocess|open\([^)]*['\"]w", source) if (re := __import__("re")) else False,
         "le module n'écrit nulle part (ni registre, ni commande, ni fichier)")

print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
