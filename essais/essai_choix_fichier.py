"""Essai lot 4 : choix entre plusieurs fichiers par la voix (faux dossiers, aucun fichier réellement ouvert)."""
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_demandes175 as d

echecs = []


def verifie(nom, condition, detail=""):
    print(("OK   " if condition else "ECHEC"), nom, detail if not condition else "")
    if not condition:
        echecs.append(nom)


racine = tempfile.mkdtemp(prefix="essai_choix_")
for sous, fichiers in {"Documents": ["facture Coralie.pdf", "facture Coralie copie.pdf", "contrat Dupont.pdf", "mots de passe.txt", "devis maison.pdf"],
                       "Downloads": ["facture Coralie.pdf", "recette crepes.pdf"],
                       "Bureau": ["photos vacances"]}.items():
    os.makedirs(os.path.join(racine, sous), exist_ok=True)
    for f in fichiers:
        if f.endswith((".pdf", ".txt")):
            open(os.path.join(racine, sous, f), "w").write("x")
        else:
            os.makedirs(os.path.join(racine, sous, f), exist_ok=True)

d._racines = lambda: [os.path.join(racine, n) for n in ("Documents", "Downloads", "Bureau")]
ouverts = []
os.startfile = lambda chemin: ouverts.append(chemin)


def dire(phrase):
    return d.commande(phrase, phrase)


# 1. un seul résultat exact, pas personnel -> ouvre tout de suite
ouverts.clear()
r = dire("ouvre le fichier contrat Dupont")
verifie("un seul exact : ouvert direct", len(ouverts) == 1 and "contrat Dupont" in ouverts[0], r)

# 2. plusieurs résultats -> aucune ouverture, propose, puis « deux »
ouverts.clear()
r = dire("ouvre la facture Coralie")
verifie("plusieurs : rien d'ouvert", not ouverts, r)
verifie("plusieurs : propose les candidats", r and "Dis un" in r and "1," in r and "2," in r, r)
r = dire("deux")
verifie("« deux » ouvre le 2e", len(ouverts) == 1 and "Coralie" in ouverts[0], r)
r = dire("deux")
verifie("choix déjà fait : « deux » ne rouvre rien", len(ouverts) == 1, r)

# 3. « le premier », « 1 », « le dernier »
for phrase, attendu in (("le premier", 0), ("1", 0), ("le dernier", -1), ("premier", 0), ("le troisieme", -1)):
    ouverts.clear()
    dire("ouvre la facture Coralie")
    liste = list(d._choix_fichier["liste"])
    dire(phrase)
    bon = len(ouverts) == 1 and ouverts[0] == liste[attendu]
    verifie(f"« {phrase} »", bon, str(ouverts))

# 4. « non » / « annule »
for phrase in ("non", "annule", "laisse tomber", "aucun"):
    ouverts.clear()
    dire("ouvre la facture Coralie")
    r = dire(phrase)
    verifie(f"« {phrase} » annule", not ouverts and r and "n'ouvre rien" in r, r)
    verifie(f"« {phrase} » : liste vidée", not d._choix_fichier["liste"])

# 5. « oui » avec plusieurs candidats : demande lequel, n'ouvre rien
ouverts.clear()
dire("ouvre la facture Coralie")
r = dire("oui")
verifie("« oui » avec plusieurs : demande lequel", not ouverts and r and "Lequel" in r, r)
dire("non")

# 6. numéro trop grand
dire("ouvre la facture Coralie")
n = len(d._choix_fichier["liste"])
if n < 3:
    r = dire("trois")
    verifie("numéro trop grand : prévient", r and "Il n'y a que" in r, r)
dire("non")

# 7. fichier personnel : demande avant d'ouvrir
ouverts.clear()
r = dire("ouvre le fichier mots de passe")
verifie("fichier personnel : rien d'ouvert", not ouverts and r and "personnel" in r, r)
r = dire("oui")
verifie("fichier personnel : « oui » ouvre", len(ouverts) == 1 and "mots de passe" in ouverts[0], r)

# 8. nom approximatif : demande au lieu d'ouvrir
ouverts.clear()
r = dire("ouvre le fichier recete crepe")
verifie("approximatif : ne l'ouvre pas tout seul", not ouverts, r)
if d._choix_fichier["liste"]:
    r = dire("oui")
    verifie("approximatif : « oui » ouvre le proche", len(ouverts) == 1, r)

# 9. rien trouvé
ouverts.clear()
r = dire("ouvre le fichier zzzqqq introuvable")
verifie("introuvable : message clair", r and "rien trouvé" in r and not ouverts, r)

# 10. délai dépassé : « deux » ne fait plus rien
ouverts.clear()
dire("ouvre la facture Coralie")
d._choix_fichier["quand"] = time.time() - 120
r = dire("deux")
verifie("délai dépassé : rien d'ouvert", not ouverts and not d._choix_fichier["liste"], r)

# 11. sans attente : « un » tout seul n'ouvre rien
ouverts.clear()
r = dire("un")
verifie("« un » sans question en cours : rien", not ouverts, r)

# 12. dossier
ouverts.clear()
r = dire("ouvre le dossier photos vacances")
verifie("dossier unique : ouvert", len(ouverts) == 1 and "photos vacances" in ouverts[0], r)

# 13. phrases sans rapport pendant l'attente : ne cassent rien
dire("ouvre la facture Coralie")
r = dire("quelle heure est-il")
verifie("phrase sans rapport : pas d'ouverture", not ouverts or len(ouverts) == 1)
dire("non")

print("\nRésultat :", "TOUT EST BON" if not echecs else f"{len(echecs)} échec(s) : {echecs}")
sys.exit(1 if echecs else 0)
