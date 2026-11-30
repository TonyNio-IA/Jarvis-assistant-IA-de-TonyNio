# -*- coding: utf-8 -*-
"""Essai 1.82 : documents locaux avec références (index SQLite, docx/xlsx/pptx/txt, PDF si pypdf, sécurité des dossiers)."""
import os
import re
import shutil
import sys
import tempfile
import zipfile

os.environ["JARVIS_STYLE_ESSAI"] = "naturel"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_documents as D
import jarvis_verif_mission as V

ok = ko = 0


def verif(nom, condition, detail=""):
    global ok, ko
    if condition:
        ok += 1
    else:
        ko += 1
        print("ÉCHEC :", nom, detail)


racine = tempfile.mkdtemp(prefix="essai_docs_")
bureau = os.path.join(racine, "Bureau")
docs = os.path.join(racine, "Documents")
os.makedirs(os.path.join(docs, "Maison"))
os.makedirs(bureau)
V.dossiers_forces = {"documents": docs, "bureau": bureau, "telechargements": os.path.join(racine, "Dl")}
D._base_forcee = os.path.join(racine, "documents_index.db")
D.asynchrone = False
D._appdata_interdit = ""            # le dossier temporaire des essais est sous AppData
dits = []
D.annonceur = dits.append

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def faire_docx(chemin, paragraphes, saut_apres=()):
    corps = ""
    for i, p in enumerate(paragraphes):
        corps += f'<w:p><w:r><w:t>{p}</w:t></w:r></w:p>'
        if i in saut_apres:
            corps += '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'
    xml = f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{W}"><w:body>{corps}</w:body></w:document>'
    with zipfile.ZipFile(chemin, "w") as z:
        z.writestr("word/document.xml", xml)


def faire_pptx(chemin, diapos):
    with zipfile.ZipFile(chemin, "w") as z:
        for i, texte in enumerate(diapos, 1):
            z.writestr(f"ppt/slides/slide{i}.xml",
                       '<p:sld xmlns:p="p" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:p><a:r><a:t>'
                       + texte + "</a:t></a:r></a:p></p:sld>")


def faire_xlsx(chemin):
    S = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    with zipfile.ZipFile(chemin, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook xmlns="{S}"><sheets><sheet name="Budget" sheetId="1"/></sheets></workbook>')
        z.writestr("xl/sharedStrings.xml", f'<sst xmlns="{S}"><si><t>Loyer</t></si><si><t>Assurance voiture</t></si></sst>')
        z.writestr("xl/worksheets/sheet1.xml",
                   f'<worksheet xmlns="{S}"><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1"><v>650</v></c></row>'
                   f'<row r="2"><c r="A2" t="s"><v>1</v></c><c r="B2"><v>42</v></c></row></sheetData></worksheet>')


# --- fichiers de test ---
faire_docx(os.path.join(docs, "contrat.docx"),
           ["Contrat de location", "Le loyer mensuel est de 650 euros.", "Deuxième page", "La caution est restituée sous deux mois."],
           saut_apres=(1,))
faire_pptx(os.path.join(docs, "reunion.pptx"), ["Ordre du jour", "Le garage propose un devis pour la chaudière"])
faire_xlsx(os.path.join(docs, "budget.xlsx"))
with open(os.path.join(docs, "Maison", "notes.txt"), "w", encoding="utf-8") as f:
    f.write("Ligne un\nLe plombier passe mardi pour la fuite du sous-sol.\nLigne trois\n")
with open(os.path.join(docs, "image.png"), "wb") as f:
    f.write(b"\x89PNG")
with open(os.path.join(docs, "vide.txt"), "w") as f:
    f.write("")

# --- dossiers interdits ---
for interdit, motif in [("C:\\", "disque"), ("C:\\Windows", "système"), ("C:\\Program Files\\x", "système"),
                        (os.path.dirname(os.path.abspath(D.__file__)), "propre")]:
    b, raison = D.dossier_permis(interdit)
    verif(f"interdit {interdit}", not b and motif in raison, raison)
b, raison = D.dossier_permis(os.path.join(racine, "inexistant"))
verif("dossier absent", not b and "trouve" in raison, raison)
b, p = D.dossier_permis(docs)
verif("dossier permis", b)

# --- indexation ---
verif("rien avant", D.compter() == (0, 0))
rep = D.commande("indexe mes documents")
verif("indexe répond", rep and "documents lisibles" in rep and "nouveau" in rep, rep)
f, d = D.compter()
verif("4 documents lus (docx, pptx, xlsx, txt)", f == 4 and d == 1, (f, d))
verif("png ignoré", "image.png" not in str(D.chercher("png")))

# --- recherche avec références ---
r = D.chercher("loyer mensuel")
verif("docx trouvé", r and r[0]["nom"] == "contrat.docx" and r[0]["ref"] == "page 1", r)
r = D.chercher("caution restituée")
verif("docx page 2", r and r[0]["nom"] == "contrat.docx" and r[0]["ref"] == "page 2", r)
r = D.chercher("chaudière devis")
verif("pptx diapositive", r and r[0]["nom"] == "reunion.pptx" and r[0]["ref"] == "diapositive 2", r)
r = D.chercher("assurance voiture")
verif("xlsx feuille", r and r[0]["nom"] == "budget.xlsx" and "feuille Budget" in r[0]["ref"] and "lignes" in r[0]["ref"], r)
r = D.chercher("plombier fuite")
verif("txt lignes", r and r[0]["nom"] == "notes.txt" and r[0]["ref"].startswith("lignes"), r)
r = D.chercher("chaudiere")                                # sans accent
verif("sans accent", r and r[0]["nom"] == "reunion.pptx", r)
verif("rien trouvé", D.chercher("zzzxqwy") == [])
verif("extrait court", all(len(x["extrait"]) <= 200 for x in D.chercher("loyer")))

rep = D.commande("cherche dans mes documents le loyer mensuel")
verif("phrase de recherche", rep and "contrat.docx" in rep and "page 1" in rep and "650" in rep, rep)
rep = D.commande("que disent mes documents sur la chaudière ?")
verif("« que disent mes documents »", rep and "reunion.pptx" in rep, rep)
rep = D.commande("cherche dans mes documents zzzxqwy")
verif("rien : phrase honnête", rep and "ne trouve rien" in rep, rep)
rep = D.commande("cherche dans mes documents")
verif("recherche vide", rep and "ce que je dois chercher" in rep, rep)

# --- ne pas voler les autres phrases ---
for phrase in ["ouvre le document contrat", "cherche une recette de crêpes", "cherche dans mes rappels le garage",
               "quelle heure est-il", "ouvre mes documents", "lis ma musique", "mets ma musique"]:
    verif(f"laisse passer « {phrase} »", D.commande(phrase) is None, D.commande(phrase))
verif("enfant : rien", D.commande("cherche dans mes documents le loyer", enfant=True) is None)
verif("invité : rien", D.commande("indexe mes documents", invite=True) is None)

# --- incrémental, mise à jour, retrait ---
rep = D.commande("combien de documents sont indexés ?")
verif("compte", rep and "4 documents" in rep and "1 dossier" in rep, rep)
rep = D.commande("mets à jour l'index des documents")
verif("maj sans changement", rep and "rien de nouveau" in rep, rep)
import time
time.sleep(1.1)
faire_docx(os.path.join(docs, "contrat.docx"), ["Contrat de location", "Le loyer mensuel est de 700 euros."])
with open(os.path.join(docs, "nouveau.txt"), "w", encoding="utf-8") as f:
    f.write("Le dentiste a rendez-vous jeudi.")
os.remove(os.path.join(docs, "Maison", "notes.txt"))
rep = D.commande("mets à jour l'index des documents")
verif("maj détecte tout", rep and "1 nouveau" in rep and "1 mis à jour" in rep and "1 retiré" in rep, rep)
verif("ancien texte parti", not [x for x in D.chercher("loyer 650") if x["nom"] == "contrat.docx" and "650" in x["extrait"]])
verif("nouveau texte là", D.chercher("700 euros") and D.chercher("dentiste"))
verif("fichier retiré oublié", not D.chercher("plombier"))

# --- fichier supprimé du disque mais encore dans l'index : pas de réponse fantôme ---
os.remove(os.path.join(docs, "nouveau.txt"))
verif("fantôme écarté", not D.chercher("dentiste"))

# --- fichier abîmé ---
with open(os.path.join(docs, "casse.docx"), "wb") as f:
    f.write(b"pas un zip")
rep = D.commande("indexe mes documents")
verif("fichier abîmé : pas de plantage", rep and "C'est fait" in rep, rep)

# --- PDF ---
try:
    import pypdf
    avec_pdf = True
except Exception:
    avec_pdf = False
pdf = os.path.join(docs, "scan.pdf")
if avec_pdf:
    from pypdf import PdfWriter
    w = PdfWriter()
    w.add_blank_page(200, 200)
    with open(pdf, "wb") as f:
        w.write(f)
    rep = D.commande("indexe mes documents")
    verif("PDF sans texte signalé", rep and "scanné" in rep, rep)
else:
    with open(pdf, "wb") as f:
        f.write(b"%PDF-1.4")
    rep = D.commande("indexe mes documents")
    verif("pypdf absent signalé", rep and "mettre à jour ou réparer" in rep, rep)

# --- dossier nommé, dossiers ignorés ---
os.makedirs(os.path.join(bureau, "Projet Alpha"))
os.makedirs(os.path.join(bureau, "node_modules"))
with open(os.path.join(bureau, "Projet Alpha", "plan.txt"), "w", encoding="utf-8") as f:
    f.write("Le budget du projet alpha est validé.")
with open(os.path.join(bureau, "node_modules", "x.txt"), "w", encoding="utf-8") as f:
    f.write("secretnodemodule")
rep = D.commande("indexe le dossier projet alpha")
verif("dossier nommé", rep and "C'est fait" in rep, rep)
verif("dossier nommé lu", D.chercher("projet alpha validé"))
rep = D.commande("indexe mon bureau")
verif("bureau indexé", rep and "C'est fait" in rep, rep)
verif("node_modules ignoré", not D.chercher("secretnodemodule"))
rep = D.commande("indexe le dossier qui n'existe pas")
verif("dossier inconnu", rep and "quel dossier" in rep, rep)

# --- oublier ---
attente = []
rep = D.commande("oublie l'index des documents", demander_confirmation=attente.append)
verif("oubli demande confirmation", rep and "confirmes" in rep and len(attente) == 1 and D.compter()[0] > 0, rep)
fin = attente[0]()
verif("oubli fait", D.compter() == (0, 0) and "fichiers eux-mêmes n'ont pas bougé" in fin, fin)
verif("fichiers intacts", os.path.exists(os.path.join(docs, "contrat.docx")))
rep = D.commande("cherche dans mes documents le loyer")
verif("index vide : invite à indexer", rep and "indexe mes documents" in rep, rep)


# --- indexation en arrière-plan : la fin est annoncée ---
D.vider()
D.asynchrone = True
dits.clear()
rep = D.commande("indexe mes documents")
verif("arrière-plan : réponse immédiate", rep and "arrière-plan" in rep, rep)
for _ in range(50):
    if dits:
        break
    time.sleep(0.1)
verif("arrière-plan : annonce de fin", dits and "C'est fait" in dits[-1], dits)
D.asynchrone = False

# --- le vrai index du profil n'est pas touché ---
D._base_forcee = None
verif("vraie base hors essai", "essai_docs_" not in D.chemin())

shutil.rmtree(racine, ignore_errors=True)
print(f"{ok}/{ok + ko} OK")
sys.exit(1 if ko else 0)
