# -*- coding: utf-8 -*-
"""2.17 (objectif 8) : périphériques branchés et logiciels portables. Liste de périphériques et arborescence FICTIVES
injectées (aucune lecture du vrai Windows ni du vrai disque, aucun nom réel), bac à sable : rien n'est lancé."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
# Les réponses exactes vérifiées ici sont celles du style naturel, également hors de la suite.
os.environ["JARVIS_STYLE_ESSAI"] = "naturel"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
    import jarvis_peripheriques as P
    import jarvis_portables as L
    import jarvis_enfant, jarvis_extras
ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:300]})" if not cond else ""), flush=True)


def verifier_parcours():
    "Aucun dossier réel parcouru. Une jonction parente interdit même la lecture du sous-dossier."
    import ctypes
    from unittest.mock import patch
    for dossier, type_disque, lien, attendu in (
            (r"\\serveur\partage\Outils", 4, None, False),
            (r"Z:\Outils", 4, None, False),
            (r"Z:\Outils", 0, None, False),
            (r"D:\Parent\Outils", 3, r"D:\Parent", False),
            (r"D:\Parent\Outils", 3, r"D:\Parent\Outils", False),
            (r"D:\Parent\Outils", 3, None, True),
            (r"E:\Outils", 2, None, True)):
        with patch.object(ctypes, "windll") as api, \
                patch.object(L, "_est_lien", side_effect=lambda p: p == lien) as liens, \
                patch.object(os.path, "realpath", side_effect=lambda p: p), \
                patch.object(os, "scandir") as lecture:
            api.kernel32.GetDriveTypeW.return_value = type_disque
            contenu = L._contenu_windows(dossier)
        verifier(lecture.call_count == int(attendu) and (contenu == [] if attendu else contenu is None)
                 and (type_disque in (2, 3) or not liens.called)
                 and (not lien or liens.called and liens.call_args.args[0] == lien),
                 f"parcours local contrôlé avant lecture {dossier} ({type_disque}, lien {lien})")


verifier_parcours()

def moteur(q):
    del b.bloque[:]
    with contextlib.redirect_stdout(io.StringIO()):
        r = b.essayer(q)
    return str(r[1]), [str(x) for x in r[2]]


# ---------- 1. Rien n'est lu en essai sans données fictives ----------
verifier(P._lus() is None and P.inventaire() is None, "périphériques : aucune lecture de Windows en essai")
verifier(L.liste() is None and L.trouver("outil fictif") == [], "portables : aucun disque lu en essai")
r, e = moteur("quels périphériques sont branchés")
verifier("pas pu lire" in r and "branch" not in r.split("pas pu lire")[0] and not e, "lecture impossible : dit, jamais « branché » sans preuve", (r, e))
r, e = moteur("est-ce que ma manette est branchée")
verifier("pas pu lire" in r and not r.startswith(("Oui", "Non")), "manette, lecture impossible : ni oui ni non", r)

# ---------- 2. Périphériques fictifs ----------
lectures = []
COMPLET = [("Keyboard", "Périphérique clavier PIH", "HID\\VID_0001"), ("Keyboard", "Périphérique clavier PIH", "HID\\VID_0002"),
           ("Mouse", "Souris Fictive Pro", "HID\\VID_0003"), ("HIDClass", "Périphérique d'entrée USB", "USB\\VID_0004"),
           ("HIDClass", "Manette Fictive Game Controller", "HID\\VID_0005"), ("USB", "Concentrateur USB racine (USB 3.0)", "USB\\ROOT_HUB30"),
           ("USB", "Périphérique USB composite", "USB\\VID_0006"), ("DiskDrive", "Clé Fictive USB Device", "USBSTOR\\DISK&VEN_FICTIF"),
           ("DiskDrive", "Disque Interne Fictif", "SCSI\\DISK&VEN_FICTIF"), ("WPD", "Téléphone Fictif", "USB\\VID_0007"),
           ("AudioEndpoint", "Casque (Casque Fictif)", "SWD\\MMDEVAPI\\1"), ("AudioEndpoint", "Haut-parleurs (Carte Fictive)", "SWD\\MMDEVAPI\\2"),
           ("USB", "Tablette Graphique Fictive", "USB\\VID_0008")]
etat = {"liste": COMPLET}
P.lecture_peripheriques = lambda: (lectures.append(1), list(etat["liste"]))[1]

for q in ["quels périphériques sont branchés", "quels sont les périphériques branchés", "quels périphériques sont connectés à mon pc",
          "Jarvis, quels appareils sont branchés sur ce pc s'il te plaît", "qu'est-ce qui est branché", "liste les périphériques branchés",
          "dis-moi quels périphériques tu vois", "quels périphériques j'ai"]:
    r, e = moteur(q)
    verifier(r.startswith("D'après Windows, je vois") and all(x in r for x in ("au moins un clavier", "1 souris (Souris Fictive Pro)",
             "1 manette (Manette Fictive Game Controller)", "1 casque (Casque Fictif)", "1 clé ou disque USB (Clé Fictive)", "Téléphone Fictif", "Tablette Graphique Fictive"))
             and not e, f"« {q} » → inventaire par sorte, sans effet", (r, e))
r, _ = moteur("quels périphériques sont branchés")
verifier(all(x not in r for x in ("Concentrateur", "composite", "Disque Interne", "Haut-parleurs", "Périphérique d'entrée", "PIH", "2 clavier", "USB Device", "Casque (")),
         "hubs, disque interne, haut-parleurs et entrées banales ne sont pas annoncés ; pas de compte inventé pour le clavier", r)
for q in ["qu'est-ce qui est branché en usb", "quels périphériques usb sont branchés", "quels appareils sont branchés en usb",
          "qu'est-ce qui est connecté sur les ports usb"]:
    r, e = moteur(q)
    verifier(r.startswith("D'après Windows, en USB") and "Clé Fictive" in r and "Tablette Graphique Fictive" in r and "manette" in r
             and "casque" not in r.lower() and not e, f"« {q} » → ce qui est en USB", (r, e))
for q, mot in [("est-ce que ma manette est branchée", "Manette Fictive"), ("est-ce que ma souris est connectée", "Souris Fictive Pro"),
               ("est-ce que mon clavier est branché", "au moins un clavier"), ("quelles clés usb sont branchées", "Clé Fictive"),
               ("est-ce que mon casque est branché", "Casque Fictif"), ("est-ce qu'une manette est connectée", "Manette Fictive"),
               ("y a-t-il une clé usb branchée", "Clé Fictive"), ("est-ce que mon disque dur externe est branché", "Clé Fictive"),
               ("tu vois ma manette branchée", "Manette Fictive"), ("est-ce que la manette est bien détectée", "Manette Fictive")]:
    r, e = moteur(q)
    verifier(r.startswith("Oui, d'après Windows") and mot in r and not e, f"« {q} » → oui, {mot}", (r, e))
etat["liste"] = [x for x in COMPLET if x[0] in ("Keyboard", "USB")][:3]
for q, mot in [("est-ce que ma manette est branchée", "aucune manette branchée"), ("est-ce que ma souris est connectée", "aucune souris"),
               ("quelles clés usb sont branchées", "aucune clé"), ("est-ce que mon casque est branché", "aucun casque branché")]:
    r, e = moteur(q)
    verifier(r.startswith("Non, d'après Windows") and mot in r and not e, f"absent : « {q} » → non", (r, e))
r, _ = moteur("qu'est-ce qui est branché en usb")
verifier("rien de branché en USB" in r, "rien en USB : dit", r)
etat["liste"] = []
r, _ = moteur("quels périphériques sont branchés")
verifier("aucun périphérique" in r, "liste vide : dit", r)
P.lecture_peripheriques = lambda: (_ for _ in ()).throw(OSError("refus"))
r, _ = moteur("est-ce que ma souris est connectée")
verifier("pas pu lire" in r, "lecture en erreur : dite", r)
P.lecture_peripheriques = lambda: (lectures.append(1), list(COMPLET))[1]

# les réponses existantes gardent la main (aucune lecture de la liste fictive)
del lectures[:]
for q in ["quels appareils bluetooth sont connectés", "est-ce que ma webcam est branchée", "est-ce qu'une imprimante est branchée",
          "combien d'écrans j'ai", "est-ce que mon micro est branché", "branche la manette", "débranche la clé usb",
          "éjecte la clé usb", "est-ce que la manette de la ps5 est connectée", "quel est le meilleur clavier"]:
    r = P.commande(q)
    verifier(r is None, f"hors sujet, laissé aux autres : « {q} »", r)
verifier(not lectures, "aucune lecture pour une phrase hors sujet", lectures)
for q in ["quels périphériques sont branchés", "est-ce que ma manette est branchée"]:
    jarvis_enfant.actif_ = jarvis_enfant.actif
    jarvis_enfant.actif = lambda: True
    r, e = moteur(q)
    jarvis_enfant.actif = jarvis_enfant.actif_
    verifier("d'après Windows" in r.replace("D'", "d'") and not e, f"profil enfant : « {q} » répond, sans effet", (r, e))

# ---------- 3. Logiciels portables fictifs ----------
ARBRE = {
    r"X:\PortableApps": [("OutilFictifPortable", True), ("Dessin Fictif", True), ("Lecteur_Fictif", True), ("Vide", True),
                         ("CalculFictif.exe", False), ("setup_truc.exe", False), ("notes.txt", False), ("Jumeau", True)],
    r"X:\PortableApps\OutilFictifPortable": [("OutilFictifPortable.exe", False), ("uninstall.exe", False), ("App", True)],
    r"X:\PortableApps\Dessin Fictif": [("dessinfictif64.exe", False), ("crashreporter.exe", False)],
    r"X:\PortableApps\Lecteur_Fictif": [("lecteur.exe", False), ("lecteur_update.exe", False)],
    r"X:\PortableApps\Vide": [("lisezmoi.txt", False)],
    r"X:\PortableApps\Jumeau": [("Jumeau.exe", False)],
    r"Y:\Portables": [("Jumeau", True), ("Montage Fictif Studio", True), ("Montage Fictif Lite", True)],
    r"Y:\Portables\Jumeau": [("Jumeau.exe", False)],
    r"Y:\Portables\Montage Fictif Studio": [("Montage Fictif Studio.exe", False)],
    r"Y:\Portables\Montage Fictif Lite": [("Montage Fictif Lite.exe", False)],
    r"Y:\Telechargements": [("InstallateurFictif.exe", False)],
}
vus = []
L.lecture_dossiers = lambda: [r"X:\PortableApps", r"Y:\Portables", r"Z:\Absent"]
L.lecture_contenu = lambda d: (vus.append(d), ARBRE.get(d))[1]
tous = L.liste()
noms = sorted(a for lot in tous.values() for a, _ in lot)
verifier(noms == ["Calcul Fictif", "Jumeau", "Jumeau", "Montage Fictif Lite", "Montage Fictif Studio", "Outil Fictif", "dessinfictif", "lecteur"],
         "inventaire : un programme par dossier, noms lisibles", noms)
verifier(not any(re_ in c.lower() for lot in tous.values() for _, c in lot for re_ in ("setup", "unins", "update", "crash", "install")),
         "ni installateur, ni désinstallateur, ni mise à jour, ni rapport de plantage", tous)
verifier(all(os.path.dirname(d) in ("X:\\", "Y:\\") or d in (r"X:\PortableApps", r"Y:\Portables", r"Z:\Absent") or os.path.dirname(d) in (r"X:\PortableApps", r"Y:\Portables") for d in vus)
         and r"Y:\Telechargements" not in vus and r"X:\PortableApps\OutilFictifPortable\App" not in vus,
         "deux niveaux au plus, jamais hors des dossiers prévus", vus)

# État fictif de chaque programme (ce que jarvis_portables.controle lirait sur le disque) : X: est un disque du PC,
# Y: un support amovible. Rien n'est lu ni lancé : le bac note seulement ce qui AURAIT été lancé.
def fiche(empreinte, amovible=False, **plus):
    return {"reseau": False, "amovible": amovible, "lien": False, "fichier": True, "taille": 1000, "modif": 1, "empreinte": empreinte,
            "autre_support": False, **plus}


OUTIL = r"X:\PortableApps\OutilFictifPortable\OutilFictifPortable.exe"
ETATS = {OUTIL: fiche("aaa"), r"X:\PortableApps\CalculFictif.exe": fiche("bbb"), r"X:\PortableApps\Jumeau\Jumeau.exe": fiche("ccc"),
         r"Y:\Portables\Jumeau\Jumeau.exe": fiche("ddd", amovible=True),
         r"Y:\Portables\Montage Fictif Studio\Montage Fictif Studio.exe": fiche("eee", amovible=True),
         r"Y:\Portables\Montage Fictif Lite\Montage Fictif Lite.exe": fiche("fff", amovible=True),
         r"X:\PortableApps\Dessin Fictif\dessinfictif64.exe": fiche("ggg"), r"X:\PortableApps\Lecteur_Fictif\lecteur.exe": fiche("hhh")}
controles = []
L.lecture_etat = lambda chemin: (controles.append(chemin), ETATS.get(chemin))[1]
import jarvis_commandes as C
import jarvis_config


def lances(e):
    return [x for x in e if "X:\\" in x or "Y:\\" in x]


def oublier_confirmations():
    C._attente = None
    with contextlib.suppress(OSError):
        os.remove(jarvis_config.chemin(L.FICHIER_CONNUS))


def tour(q):
    """Un tour de conversation SANS remise à zéro de la confirmation en attente (le bac l'efface après chaque phrase)."""
    del b.bloque[:]
    with contextlib.redirect_stdout(io.StringIO()):
        r = C.commande_instantanee([q], annoncer=lambda *a, **k: None)
    return str(r), [str(x) for x in b.bloque]


# 3a. Logiciel jamais confirmé : question, rien lancé ; « oui » : lancé une fois ; ensuite direct
oublier_confirmations()
for q in ["ouvre outil fictif", "lance outil fictif", "ouvre outil fictif portable", "lance le logiciel portable outil fictif",
          "Jarvis, ouvre l'application outil fictif s'il te plaît", "démarre outil fictif"]:
    oublier_confirmations()
    r, e = tour(q)
    verifier("jamais ouvert avec ce profil" in r and r.endswith("Dis oui.") and r"X:\PortableApps" in r and not lances(e),
             f"jamais confirmé : « {q} » → question, rien lancé", (r, e))
r, e = tour("oui")
verifier(r == r"J'ouvre Outil Fictif, un logiciel portable rangé dans X:\PortableApps." and lances(e) == ["programme : " + OUTIL],
         "« oui » : lancé une seule fois, le bon programme", (r, e))
r, e = tour("oui")
verifier(not lances(e), "un second « oui » ne relance rien", (r, e))
r, e = tour("ouvre outil fictif")
verifier(r.startswith("J'ouvre Outil Fictif") and len(lances(e)) == 1, "déjà confirmé par ce profil, inchangé, disque du PC : ouvert directement", (r, e))
verifier(os.path.exists(jarvis_config.chemin(L.FICHIER_CONNUS)) and "aaa" in open(jarvis_config.chemin(L.FICHIER_CONNUS), encoding="utf-8").read()
         and jarvis_config.chemin(L.FICHIER_CONNUS).lower().startswith(b.DOSSIER.lower()), "confirmation gardée dans la copie provisoire seulement")
oublier_confirmations()
tour("ouvre outil fictif")
r, e = tour("non")
verifier(not lances(e), "« non » : rien lancé", (r, e))
r, e = tour("ouvre outil fictif")
verifier("Dis oui." in r and not lances(e), "après un « non », toujours inconnu : la question revient", (r, e))
C._attente = None
r, e = tour("oui")
verifier(not lances(e), "« oui » sans question en attente : rien lancé", (r, e))

# 3b. Programme remplacé
oublier_confirmations()
tour("ouvre outil fictif"); tour("oui")
ETATS[OUTIL] = fiche("zzz", taille=2000)
r, e = tour("ouvre outil fictif")
verifier("n'est plus le même programme" in r and r.endswith("Dis oui.") and not lances(e), "remplacé depuis la dernière ouverture : dit, question, rien lancé", (r, e))
ETATS[OUTIL] = fiche("yyy", taille=3000)
r, e = tour("oui")
verifier("a changé depuis ma question" in r and not lances(e), "remplacé entre la question et le « oui » : refus", (r, e))
oublier_confirmations()
ETATS[OUTIL] = fiche("aaa", modif=2)
tour("ouvre outil fictif")
ETATS[OUTIL] = fiche("aaa", modif=3)
r, e = tour("oui")
verifier("a changé depuis ma question" in r and not lances(e), "même empreinte mais fichier réécrit entre-temps : refus", (r, e))
ETATS[OUTIL] = fiche("aaa")

# 3c. Réseau, lien ou jonction, autre support, programme disparu : refus, sans question
for nom, etat_, mot in [("emplacement réseau", fiche("aaa", reseau=True), "emplacement réseau"), ("lien ou jonction", fiche("aaa", lien=True), "lien ou une jonction"),
                        ("lecteur d'une autre sorte", fiche("aaa", autre_support=True), "ni sur un disque de ce PC"),
                        ("ce n'est plus un fichier", fiche("aaa", fichier=False), "retrouve plus"), ("état illisible", None, "pas pu vérifier")]:
    for connu_avant in (False, True):
        oublier_confirmations()
        if connu_avant:
            ETATS[OUTIL] = fiche("aaa")
            tour("ouvre outil fictif"); tour("oui")
        ETATS[OUTIL] = etat_
        r, e = tour("ouvre outil fictif")
        verifier(mot in r and "rien lancé" in r and "Dis oui" not in r and not lances(e) and not C.confirmation_en_attente(),
                 f"{nom}{' (déjà confirmé avant)' if connu_avant else ''} : refus, aucune question", (r, e))
    oublier_confirmations()
    ETATS[OUTIL] = fiche("aaa")
    tour("ouvre outil fictif")
    ETATS[OUTIL] = etat_
    r, e = tour("oui")
    verifier(mot in r and not lances(e), f"{nom} apparu entre la question et le « oui » : refus", (r, e))
ETATS[OUTIL] = fiche("aaa")
verifier(L.controle("Faux", r"\\serveur\partage\PortableApps\Faux.exe")[0] is not None and "réseau" in L.controle("Faux", "//serveur/partage/Faux.exe")[0],
         "chemin \\\\serveur : refusé d'après le chemin seul")
import json
import tempfile
from unittest.mock import patch
with tempfile.TemporaryDirectory() as provisoire, patch.object(jarvis_config, "chemin", side_effect=lambda f: os.path.join(provisoire, f)):
    with open(jarvis_config.chemin("config.json"), "w", encoding="utf-8") as f:
        json.dump({"dossiers_portables": [r"\\serveur\partage\Outils", "//serveur/outils", r"W:\Outils Fictifs", "relatif\\dossier", 12]}, f)
    verifier(L._dossiers_declares() == [r"W:\Outils Fictifs"], "dossiers déclarés : un chemin réseau ou relatif est ignoré", L._dossiers_declares())


# 3d. Support amovible : toujours une question, jamais retenu
oublier_confirmations()
for passage in (1, 2):
    r, e = tour("ouvre montage fictif studio")
    verifier("support amovible" in r and r.endswith("Dis oui.") and not lances(e), f"amovible, passage {passage} : question avant de lancer", (r, e))
    r, e = tour("oui")
    verifier("J'ouvre Montage Fictif Studio" in r and len(lances(e)) == 1, f"amovible, passage {passage} : lancé après le « oui »", (r, e))
verifier("eee" not in (open(jarvis_config.chemin(L.FICHIER_CONNUS), encoding="utf-8").read() if os.path.exists(jarvis_config.chemin(L.FICHIER_CONNUS)) else ""),
         "amovible : jamais retenu comme connu")

# 3e. Homonymes : même contrôle et même confirmation après le choix
oublier_confirmations()
r, e = tour("ouvre jumeau")
verifier("plusieurs programmes" in r and r"X:\PortableApps" in r and r"Y:\Portables" in r and not lances(e), "même nom dans deux dossiers : demande lequel, rien lancé", (r, e))
r, e = tour("le deuxième")
verifier("support amovible" in r and r"Y:\Portables" in r and r.endswith("Dis oui.") and not lances(e), "choix du deuxième (amovible) : question, rien lancé", (r, e))
r, e = tour("oui")
verifier(lances(e) == [r"programme : Y:\Portables\Jumeau\Jumeau.exe"], "« oui » : le deuxième, et lui seul", (r, e))
tour("ouvre jumeau")
r, e = tour("le premier")
verifier("jamais ouvert avec ce profil" in r and r"X:\PortableApps" in r and not lances(e), "choix du premier (jamais confirmé) : question, rien lancé", (r, e))
ETATS[r"X:\PortableApps\Jumeau\Jumeau.exe"] = fiche("ccc", lien=True)
r, e = tour("oui")
verifier("lien ou une jonction" in r and not lances(e), "homonyme devenu un lien entre le choix et le « oui » : refus", (r, e))
tour("ouvre jumeau")
ETATS[r"Y:\Portables\Jumeau\Jumeau.exe"] = fiche("ddd", reseau=True)
r, e = tour("le deuxième")
verifier("emplacement réseau" in r and not lances(e) and not C.confirmation_en_attente(), "homonyme sur le réseau : refus dès le choix", (r, e))
ETATS[r"X:\PortableApps\Jumeau\Jumeau.exe"] = fiche("ccc")
ETATS[r"Y:\Portables\Jumeau\Jumeau.exe"] = fiche("ddd", amovible=True)
oublier_confirmations()
r, e = tour("ouvre montage fictif")
verifier("plusieurs programmes" in r and "Montage Fictif Studio" in r and "Montage Fictif Lite" in r and not lances(e), "deux éditions : demande laquelle, rien lancé", (r, e))
r, e = tour("le premier")
verifier(r.endswith("Dis oui.") and not lances(e), "édition choisie : question, rien lancé", (r, e))

# 3f. Profil : enfant, invité, changement de profil entre la question et le « oui »
for nom, module, attr in [("enfant", jarvis_enfant, "actif"), ("invité", jarvis_extras, "invite")]:
    oublier_confirmations()
    ancien = getattr(module, attr)
    setattr(module, attr, lambda: True)
    r, e = tour("ouvre outil fictif")
    verifier(not lances(e) and "avec ce profil" in r and "Dis oui" not in r and not C.confirmation_en_attente(), f"profil {nom} : refus, aucune question", (r, e))
    setattr(module, attr, ancien)
    tour("ouvre outil fictif")
    setattr(module, attr, lambda: True)
    r, e = tour("oui")
    setattr(module, attr, ancien)
    verifier(not lances(e), f"profil {nom} arrivé entre la question et le « oui » : rien lancé", (r, e))
oublier_confirmations()
tour("ouvre outil fictif"); tour("oui")
ancien = C._profil_ctx
C._profil_ctx = lambda: "autre profil fictif"
r, e = tour("ouvre outil fictif")
verifier("jamais ouvert avec ce profil" in r and not lances(e), "confirmé par un profil : toujours inconnu pour un autre", (r, e))
C._profil_ctx = ancien
r, e = tour("oui")
verifier("situation a changé" in r and not lances(e), "profil changé entre la question et le « oui » : rien lancé", (r, e))

# 3g. Ce qui ne doit jamais être lancé, et ce qui ne change pas
oublier_confirmations()
r, e = tour("ouvre calcul fictif")
verifier("Calcul Fictif" in r and r"X:\PortableApps" in r and r.endswith("Dis oui.") and not lances(e), "programme posé directement dans le dossier : trouvé, question", (r, e))
for q in ["ouvre installateur fictif", "ouvre setup truc", "ouvre uninstall", "ouvre programme inconnu fictif"]:
    C._attente = None
    r, e = tour(q)
    verifier(not lances(e) and "portable" not in r and not C.confirmation_en_attente(), f"jamais proposé : « {q} »", (r, e))
r, e = tour("ouvre la calculatrice")
verifier("portable" not in r, "un programme connu garde son chemin habituel", (r, e))
verifier(all(c in ETATS or c.startswith(("\\\\", "//")) for c in controles), "seuls les programmes de l'arborescence fictive ont été contrôlés", sorted(set(controles))[:5])
oublier_confirmations()

for q in ["quels logiciels portables tu connais", "quels sont mes logiciels portables", "liste mes logiciels portables",
          "est-ce que j'ai des logiciels portables", "quels programmes portables j'ai sur ce pc", "combien de logiciels portables j'ai"]:
    r, e = moteur(q)
    verifier(r.startswith("Je vois 7 logiciels portables") and "Outil Fictif" in r and "Calcul Fictif" in r and not e, f"« {q} » → liste, sans effet", (r, e))
for q in ["où sont mes logiciels portables", "où tu cherches les logiciels portables", "où ranger mes logiciels portables"]:
    r, e = moteur(q)
    verifier(r"X:\PortableApps" in r and "PortableApps, Portable, Portables" in r and not e, f"« {q} » → où, sans effet", (r, e))
L.lecture_contenu = lambda d: None
r, e = moteur("quels logiciels portables tu connais")
verifier(r.startswith("Je ne vois aucun logiciel portable") and "PortableApps" in r and not e, "aucun : dit, avec où les ranger", (r, e))
r, e = moteur("ouvre outil fictif")
verifier(r.startswith("Je ne trouve pas") and not e, "aucun portable : « introuvable » comme avant", (r, e))
verifier(L.commande("mon ordinateur portable est lent") is None and L.commande("appelle mon portable") is None
         and L.commande("ouvre outil fictif") is None, "« portable » au sens d'ordinateur ou de téléphone : laissé aux autres")

print(f"{sum(ok)} / {len(ok)}")
sys.exit(0 if all(ok) else 1)
