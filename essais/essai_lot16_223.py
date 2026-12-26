# -*- coding: utf-8 -*-
"""2.23, lot 16 : les fichiers dits naturellement (n° 6, 7, 38, 39, 51, 97, 321, 330, 345, 349).
Fichiers inventés, dans un dossier jetable. Bac à sable : rien ne s'ouvre vraiment, aucun vrai document n'est lu."""
import contextlib, io, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_demandes175 as D, jarvis_fichiers as F, jarvis_permissions as P, jarvis_web as W, jarvis_fenetres as W2, jarvis_ecran as EC
ok = []
def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK   " if cond else "NON  ", nom, "" if cond else f"| {str(detail)[:300]}")
B = tempfile.mkdtemp(prefix="fichiers-")
T = {"Desktop/Liste de courses.txt": "du lait\ndu pain\ndes œufs", "Desktop/recette des crêpes.txt": "250 grammes de farine", "Documents/Maison/budget camping.txt": "maison", "Documents/Travail/budget camping.txt": "travail",
     "Documents/menu fête.csv": "a;b", "Documents/menu fête.txt": "entrée", "Documents/menu fête.html": "<p>x</p>", "Documents/Chrome.txt": "notes", "Documents/facture.pdf.exe": "x", "Documents/mot de passe.txt": "secret-fictif",
     "Documents/Factures/a.pdf": "", "Documents/Factures/b.pdf": "", "Documents/vacances/c.txt": "c", "Music/Chanson 2.mp3": "x", "Documents/vide.txt": ""}
for k, x in T.items():
    f = os.path.join(B, *k.split("/")); os.makedirs(os.path.dirname(f), exist_ok=True); open(f, "w", encoding="utf-8").write(x)
D._racines = lambda: [os.path.join(B, n) for n in ("Desktop", "Documents", "Music")]
P.refus_documents_windows = lambda: None
F._MUSIQUE_ESSAI = os.path.join(B, "Music")
ouverts, lances, copies, fermes = [], [], [], []
os.startfile = lambda p, *a, **k: ouverts.append(str(p))
import subprocess; subprocess.Popen = lambda a, *b, **k: lances.append(a)
EC.ecrire_presse_papiers = lambda x: copies.append(x) or True
def dire(t):
    with contextlib.redirect_stdout(io.StringIO()): return str(c.commande_instantanee([t], annoncer=lambda *a, **k: None))
fin = lambda: os.path.relpath(ouverts[-1], B).replace(os.sep, "/") if ouverts and ouverts[-1].startswith(B) else str(ouverts[-1:])
r = dire("lis-moi le fichier liste de courses"); v("du lait" in r and "du pain" in r, "« lis-moi le fichier liste de courses »", r)
r = dire("lis ma liste de courses"); v("Dans «" not in r, "« lis ma liste de courses » : la liste de Jarvis, comme avant", r)
r = dire("ouvre le fichier recette des crêpes"); v(fin() == "Desktop/recette des crêpes.txt", "ouvrir", (r, fin()))
W2.fenetres = lambda: [(11, "autre chose - Bloc-notes", "notepad.exe"), (12, "recette des crêpes.txt - Bloc-notes", "notepad.exe")]; W2.fermer = lambda h: fermes.append(h)
r = dire("ferme-le"); v(fermes == [12] and "recette" in r, "puis « ferme-le » : la bonne fenêtre", (r, fermes))
r = dire("ouvre mon fichier liste des courses qui est sur le bureau"); v(fin() == "Desktop/Liste de courses.txt" and "J'ouvre" in r, "« qui est sur le bureau » : l'endroit, pas le nom", r)
W._exe_installe = lambda p: r"C:\Logiciels\notepad++.exe" if p == "notepad++" else None
r = dire("ouvre le fichier liste de courses avec Notepad++"); v(lances and lances[-1][0].endswith("notepad++.exe") and lances[-1][1].endswith("Liste de courses.txt"), "« avec Notepad++ »", (r, lances))
r = dire("ouvre le fichier liste de courses avec VLC"); v("ne trouve pas VLC" in r, "logiciel absent : dit", r)
r = dire("ouvre le fichier budget camping"); v("1," in r or "un" in r, "deux fichiers du même nom : proposés", r)
r = dire("celui du dossier Travail"); v(fin() == "Documents/Travail/budget camping.txt", "« celui du dossier Travail »", (r, fin()))
r = dire("ouvre le fichier budget camping du dossier maison"); v(fin() == "Documents/Maison/budget camping.txt", "« … du dossier maison »", (r, fin()))
r = dire("où est le fichier recette des crêpes"); v("sur le Bureau" in r and "Google" not in r, "« où est le fichier… »", r)
r = dire("où est le fichier budget camping"); v("Travail" in r and "Maison" in r, "« où est… », deux réponses", r)
r = dire("ouvre le fichier menu fête point csv"); v(fin() == "Documents/menu fête.csv", "« point csv »", (r, fin()))
r = dire("ouvre le fichier menu fête"); r = dire("celui en html"); v(fin() == "Documents/menu fête.html", "« celui en html »", (r, fin()))
r = dire("ouvre le fichier Chrome"); v(fin() == "Documents/Chrome.txt", "« le fichier Chrome » : le fichier, pas le navigateur", (r, fin()))
n = len(ouverts); r = dire("lis le fichier facture"); v(len(ouverts) == n and ("programme" in r or "pas" in r), "faux document : jamais lu ni lancé", r)
r = dire("lis le fichier mot de passe"); v("secret-fictif" not in r and "oui" in r, "fichier personnel : demandé avant de lire", r); dire("non")
r = dire("lis le fichier vide"); v("est vide" in r, "fichier vide", r)
r = dire("ouvre le fichier impôts point pdf"); v("aucun fichier" in r, "absent : dit", r)
r = dire("cherche dans mes notes"); v("Que dois-je chercher" in r, "« cherche dans mes notes »", r)
r = F.repondre("rechercher un réglage"); v(r and r[0] == "puis", "« rechercher un réglage »", r)
r = dire("combien de fichiers dans mon dossier Factures"); v("2 fichiers" in r, "compter", r)
r = dire("renomme le dossier vacances en Été 2026"); v("oui" in r and os.path.isdir(os.path.join(B, "Documents", "vacances")), "renommer : demandé", r)
r = dire("oui"); v(os.path.isfile(os.path.join(B, "Documents", "Été 2026", "c.txt")), "puis fait, rien de perdu", (r, os.listdir(os.path.join(B, "Documents"))))
for q in ("renomme le dossier Été 2026 en a/b", "renomme le dossier documents en truc", "renomme le dossier inconnu en truc", "renomme le dossier Été 2026 en Factures"): x = F.repondre(q); v(x and x[0] == "dire", f"« {q} » : refusé", x)
r = dire("copie le texte Bonjour à tous"); v(copies == ["Bonjour à tous"], "« copie le texte Bonjour à tous »", (r, copies))
r = dire("ouvre le registre"); v("n'ouvre pas le registre" in r, "registre : expliqué", r); v(F.repondre("ouvre le registre des absences") is None, "« ouvre le registre des absences » : laissé")
r = dire("grossis le texte de Windows"); v(ouverts[-1].startswith("ms-settings:"), "taille du texte de Windows", (r, ouverts[-1]))
r = dire("joue chanson 2"); v(fin() == "Music/Chanson 2.mp3" and "Je joue" in r, "« joue chanson 2 » : le fichier de Musique", (r, fin()))
for q in ("joue une chanson triste", "ouvre Chrome", "ferme la fenêtre", "cherche une recette de crêpes", "où est le chat", "ouvre le fichier facture", "combien de jours dans un mois", "copie le texte sélectionné", "agrandis la fenêtre", "joue au pendu"): x = F.repondre(q); v(x is None, f"« {q} » : laissé", x)
v(F.repondre("lis le fichier recette des crêpes", invite=True) is None and F.repondre("renomme le dossier Factures en x", enfant=True)[0] == "dire", "invité et enfant")
EC.lire_presse_papiers = lambda: "powershell -EncodedCommand AAAA"; r = dire("lis le texte copié"); v("Claude" not in r and r != "None", "texte copié qui contient une commande : expliqué", r)
print("TOTAL", sum(ok), "sur", len(ok)); sys.exit(0 if all(ok) else 1)
