# -*- coding: utf-8 -*-
"""1.85 : Obsidian s'installe tout seul. Rien n'est installé ni modifié pour de vrai : faux winget, faux coffres, dossiers
provisoires. Vérifie : pas de réinstallation, trois essais au plus espacés d'une semaine, attente d'un PC calme, aucune
réécriture des réglages d'une personne qui a déjà choisi, ses notes jamais touchées, jamais pour un enfant."""
import json, os, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOSSIER = tempfile.mkdtemp(prefix="essai_obs_auto_")
import jarvis_obsidian as O
import jarvis_obsidian_memoire as OM
import jarvis_obsidian_auto as A
O.FICHIER = os.path.join(DOSSIER, "obsidian.json")
A.FICHIER = os.path.join(DOSSIER, "obsidian_auto.json")
# 02/12/2026 : la liste des coffres d'Obsidian (%APPDATA%\obsidian\obsidian.json) est aussi provisoire. Avant, chaque
# passage ajoutait son coffre d'essai dans la VRAIE liste d'Obsidian de TonyNio (60 coffres fantômes trouvés).
A._fichier_obsidian = lambda: os.path.join(DOSSIER, "obsidian_de_windows.json")
OM.planifier = lambda: None
OM.processus_principal = lambda: True
BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)[:300]) if not cond else "", flush=True)


class Resultat:
    def __init__(self, code):
        self.returncode = code


# ---- faut-il installer ?
O.obsidian_installe = lambda: True
verifier("déjà installé : on ne réinstalle pas", A.peut_installer(winget="x", libre=10**10, niveau_permission="confirmer") == (False, "déjà installé"))
O.obsidian_installe = lambda: False
ok, raison = A.peut_installer(winget="C:\\winget.exe", libre=10**10, niveau_permission="confirmer")
verifier("absent : on peut installer", ok, raison)
verifier("permissions « interdit » : jamais", A.peut_installer(winget="x", libre=10**10, niveau_permission="interdit") == (False, "installations interdites dans les permissions"))
verifier("pas de winget : on continue sans", A.peut_installer(winget="", libre=10**10, niveau_permission="confirmer") == (False, "winget absent"))
verifier("disque presque plein : on attend", A.peut_installer(winget="x", libre=10**8, niveau_permission="confirmer") == (False, "pas assez de place sur le disque"))

# ---- l'attente d'un PC calme
horloge = {"t": 0.0}
dormir = lambda s: horloge.__setitem__("t", horloge["t"] + s)
now = lambda: horloge["t"]
suite = iter([90, 80, 10, 10, 10, 10, 10, 10, 10])
verifier("PC calme assez longtemps : on y va", A.attendre_calme(lambda: next(suite), dormir, now) is True)
horloge["t"] = 0.0
verifier("PC jamais calme : on renonce (réessai au prochain démarrage)", A.attendre_calme(lambda: 95, dormir, now) is False)
horloge["t"] = 0.0
alterne = iter([10, 10, 10, 10, 10, 90] * 400)
verifier("un pic interrompt la série : il faut repartir de zéro", A.attendre_calme(lambda: next(alterne), dormir, now) is False)
verifier("mesure impossible : on n'empêche rien", A.attendre_calme(lambda: 1 / 0, dormir, now) is True)

# ---- l'installation
commandes = []
etat = {"installe": False}


def faux_winget(commande):
    commandes.append(commande)
    etat["installe"] = True
    return Resultat(0)
rien = lambda s: None
verifier("installation réussie", A.installer(faux_winget, lambda: etat["installe"], maintenant=1000.0, pause=rien) is True)
c = commandes[0]
verifier("winget officiel, paquet Obsidian, silencieux, sans droits administrateur",
         c[:2] == ["winget", "install"] and "Obsidian.Obsidian" in c and "--silent" in c and c[c.index("--scope") + 1] == "user", c)
verifier("l'essai est noté, et remis à zéro après un succès", A._lire().get("etat") == "installe" and A._lire().get("essais") == 0, A._lire())
os.remove(A.FICHIER)
echec = lambda commande: Resultat(1)
for i in range(1, 4):
    A.installer(echec, lambda: False, maintenant=1000.0 + i * 10, pause=rien)
verifier("trois échecs notés", A._lire().get("essais") == 3 and A._lire().get("etat") == "echec", A._lire())
O.obsidian_installe = lambda: False
verifier("après trois essais : on laisse tomber", A.peut_installer(maintenant=10**9, winget="x", libre=10**10, niveau_permission="confirmer")[1] == "trois essais déjà faits")
os.remove(A.FICHIER)
A.installer(echec, lambda: False, maintenant=5000.0, pause=rien)
verifier("un échec : pas de nouvel essai avant une semaine", A.peut_installer(maintenant=5000.0 + 3600, winget="x", libre=10**10, niveau_permission="confirmer")[1] == "dernier essai trop récent")
verifier("une semaine après : on réessaie", A.peut_installer(maintenant=5000.0 + 8 * 86400, winget="x", libre=10**10, niveau_permission="confirmer")[0])
def plante(commande):
    raise OSError("winget a planté")
os.remove(A.FICHIER)
verifier("winget qui plante : pas d'erreur, on continue sans", A.installer(plante, lambda: False, maintenant=1.0, pause=rien) is False and "sans" in A.dernier_message, A.dernier_message)

# ---- le coffre
O.obsidian_installe = lambda: True
O._enfant_ou_invite = lambda: False
documents = os.path.join(DOSSIER, "Documents")
os.makedirs(documents)
O._profil = lambda: "_principal"
phrase = A.preparer_coffre(documents=documents, coffres=lambda: [])
coffre = os.path.join(documents, A.NOM_COFFRE)
verifier("nouveau : un coffre est créé dans Documents", os.path.isdir(os.path.join(coffre, ".obsidian")), phrase)
r = O.reglages()
verifier("nouveau : les notes sont allumées et reliées", r["actif"] and os.path.normcase(r["dossier"]) == os.path.normcase(coffre), r)
verifier("la phrase le dit", "créé" in phrase, phrase)
phrase = A.preparer_coffre(documents=documents, coffres=lambda: [])
verifier("deuxième passage : rien de refait", phrase == "")
# l'utilisateur éteint les notes : on ne les rallume jamais
O.regler(actif=False)
verifier("notes éteintes par la personne : jamais rallumées", A.preparer_coffre(documents=documents, coffres=lambda: []) == "" and not O.reglages()["actif"])

# une personne qui a déjà Obsidian : son coffre, ses notes intactes
O.FICHIER = os.path.join(DOSSIER, "obsidian2.json")
sien = os.path.join(DOSSIER, "MonCoffre")
os.makedirs(os.path.join(sien, ".obsidian"))
note = os.path.join(sien, "recettes.md")
open(note, "w", encoding="utf-8").write("# Mes recettes\nTarte aux pommes\n")
avant = sorted(os.listdir(sien))
phrase = A.preparer_coffre(documents=documents, coffres=lambda: [("MonCoffre", sien)])
verifier("a déjà Obsidian : relié à son coffre", O.reglages()["actif"] and os.path.normcase(O.reglages()["dossier"]) == os.path.normcase(sien) and "MonCoffre" in phrase, (O.reglages(), phrase))
verifier("a déjà Obsidian : aucun nouveau coffre créé", not os.path.exists(os.path.join(documents, "Autre")))
verifier("a déjà Obsidian : ses notes sont intactes", open(note, encoding="utf-8").read() == "# Mes recettes\nTarte aux pommes\n" and sorted(os.listdir(sien)) == avant)

# déjà réglé par la personne : on n'y touche pas
O.FICHIER = os.path.join(DOSSIER, "obsidian3.json")
choisi = os.path.join(DOSSIER, "Choisi")
os.makedirs(os.path.join(choisi, ".obsidian"))
O.regler(actif=True, dossier=choisi)
A.preparer_coffre(documents=documents, coffres=lambda: [("MonCoffre", sien)])
verifier("a déjà choisi son dossier : inchangé", os.path.normcase(O.reglages()["dossier"]) == os.path.normcase(choisi))

# enfant, invité, Obsidian absent, pas le Jarvis principal
O.FICHIER = os.path.join(DOSSIER, "obsidian4.json")
O._enfant_ou_invite = lambda: True
verifier("profil enfant ou invité : rien", A.preparer_coffre(documents=documents, coffres=lambda: []) == "" and not O.reglages()["actif"])
O._enfant_ou_invite = lambda: False
O.obsidian_installe = lambda: False
verifier("Obsidian pas là : rien, on continue sans", A.preparer_coffre(documents=documents, coffres=lambda: []) == "" and not O.reglages()["actif"])
O.obsidian_installe = lambda: True
OM.processus_principal = lambda: False
verifier("pas le Jarvis principal : rien", A.preparer_coffre(documents=documents, coffres=lambda: []) == "")
OM.processus_principal = lambda: True

# un « coffre » qui est tout un disque est refusé : Jarvis crée le sien dans Documents
O.FICHIER = os.path.join(DOSSIER, "obsidian5.json")
A.preparer_coffre(documents=documents, coffres=lambda: [("C", "C:\\")])
verifier("coffre refusé (tout un disque) : Jarvis en crée un autre", os.path.normcase(O.reglages()["dossier"]) == os.path.normcase(coffre), O.reglages())

# ---- obsidian.json d'Obsidian : coffre connu, sans écraser le reste
conf = os.path.join(DOSSIER, "appdata_obsidian.json")
json.dump({"vaults": {"abc": {"path": "D:\\autre", "ts": 1}}, "frame": "hidden"}, open(conf, "w"))
verifier("Obsidian ouvert : on n'écrit pas dans sa liste", A.faire_connaitre_a_obsidian(coffre, conf, tourne=lambda: True) is False and json.load(open(conf))["vaults"].keys() == {"abc"})
verifier("Obsidian fermé : le coffre est ajouté", A.faire_connaitre_a_obsidian(coffre, conf, tourne=lambda: False) is True)
d = json.load(open(conf))
verifier("sa liste et ses autres réglages sont gardés", "abc" in d["vaults"] and d["frame"] == "hidden" and len(d["vaults"]) == 2, d)
verifier("le coffre est connu d'Obsidian, avec le bon chemin", any(os.path.normcase(v["path"]) == os.path.normcase(coffre) for v in d["vaults"].values()))
A.faire_connaitre_a_obsidian(coffre, conf, tourne=lambda: False)
verifier("pas de doublon au second passage", len(json.load(open(conf))["vaults"]) == 2)
open(conf, "w").write("{abîmé")
verifier("liste d'Obsidian abîmée : on n'y touche pas", A.faire_connaitre_a_obsidian(coffre, conf, tourne=lambda: False) is False and open(conf).read() == "{abîmé")
nouveau = os.path.join(DOSSIER, "pas_encore", "obsidian.json")
verifier("jamais lancé Obsidian : la liste est créée", A.faire_connaitre_a_obsidian(coffre, nouveau, tourne=lambda: False) is True and os.path.exists(nouveau))

# ---- le déroulé au démarrage
journal = []
A.peut_installer = lambda *a, **k: (True, "")
A.attendre_calme = lambda *a, **k: journal.append("calme") or True
A.installer = lambda *a, **k: journal.append("installer") or True
A.preparer_coffre = lambda *a, **k: journal.append("coffre") or ""
A._pret["oui"] = False
A._travail(0)
verifier("démarrage : attendre le calme, installer, puis relier le coffre", journal == ["calme", "installer", "coffre"], journal)
verifier("après le délai de démarrage : prêt", A._pret["oui"] is True)
del journal[:]
A.peut_installer = lambda *a, **k: (False, "déjà installé")
A._travail(0)
verifier("déjà installé : seulement relier le coffre", journal == ["coffre"], journal)
del journal[:]
A.peut_installer = lambda *a, **k: (True, "")
A.attendre_calme = lambda *a, **k: journal.append("calme") or False
A._travail(0)
verifier("PC jamais calme : pas d'installation, coffre quand même", journal == ["calme", "coffre"], journal)
del journal[:]
A._pret["oui"] = False
A.profil_change()
verifier("changement de profil avant la fin du démarrage : rien", journal == [])
A._pret["oui"] = True
A.profil_change()
verifier("changement de profil ensuite : le coffre du profil est relié", journal == ["coffre"], journal)
A._lance["fait"] = False
A._travail = lambda attente: journal.append("travail")
A.demarrer(0)
A.demarrer(0)
time.sleep(0.3)
verifier("lancé une seule fois", journal.count("travail") == 1, journal)

print(f"\n{len(BONS)} bons, {len(RATES)} ratés", RATES)
sys.exit(1 if RATES else 0)
