"""2.22 : contresens et manques relevés dans les conversations du parc (phrases rendues anonymes). Faux réacteur, faux dossier :
rien ne bouge, rien n'est ouvert ni écrit pour de vrai."""
import os
import re
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).parent.resolve()))
import bac_a_sable as b
import jarvis_actions_bureau as ab
import jarvis_actions_ia as ia
import jarvis_corrections as co
import jarvis_demandes218 as d218
import jarvis_demandes222 as d
import jarvis_discord
import jarvis_multi
import jarvis_tablette

c = b.c
ok = []


def verifier(nom, cond, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))


# ---- volume : « son téléphone » n'est pas le son du PC
class Volume:
    niveau, muet = 0.5, 0
    def GetMasterVolumeLevelScalar(self): return self.niveau
    def SetMasterVolumeLevelScalar(self, v, _): Volume.niveau = v
    def GetMute(self): return self.muet
    def SetMute(self, v, _): Volume.muet = v


with patch.object(c, "_volume", lambda: Volume()):
    for phrase in ("fais apparaître son téléphone sur un deuxième pc", "écris à une collègue que son père est tombé de 6 marches", "baisse la tête de son chien"):
        Volume.niveau = 0.5
        r = c._commande_volume(phrase)
        verifier(f"volume intact : « {phrase} »", r is None and Volume.niveau == 0.5, r)
    for phrase, attendu in (("mets le son à 30", 30), ("monte son à 70", 70), ("baisse le son", 40), ("augmente ta voix à 80 %", 80), ("diminue ta voix de 30%", 20),
                            ("baisse ta voix", 40), ("monte ta voix", 60), ("mets le son du pc à 25", 25), ("mets le volume de son ordinateur à 20", 20)):
        Volume.niveau = 0.5
        r = c._commande_volume(phrase)
        verifier(f"volume à {attendu} : « {phrase} »", round(Volume.niveau * 100) == attendu, (r, Volume.niveau))

# ---- Discord
for phrase, voulu in (("ouvre discord", False), ("lance discord s'il te plaît", False), ("ouvre le serveur discord", True), ("ouvre ton discord", True),
                      ("rejoins le discord", True), ("ouvre le discord de jarvis", True), ("envoie-moi l'invitation discord", True)):
    verifier(f"{'invitation' if voulu else 'application'} : « {phrase} »", jarvis_discord.demande(phrase) is voulu)

# ---- « si » dans une conversation
for phrase, voulu in (("je voulais savoir si toi tu m'écoutais", False), ("même si je ferme chrome tu continues", False), ("je me demande si tu vas lancer la musique", False),
                      ("si chrome est ouvert ferme-le", True), ("éteins le pc si la vidéo est finie", True), ("ferme chrome sinon ouvre firefox", True)):
    verifier(f"{'condition' if voulu else 'conversation'} : « {phrase} »", bool(jarvis_multi._condition_reelle(phrase, False)) is voulu)

# ---- l'IA ne demande plus d'accord pour rien, et le demande toujours pour le reste
for commande, voulu in (("les actualités sur les pluies d'étoiles", "sure"), ("lance Plex", "sure"), ("ouvre les paramètres", "sure"), ("ouvre les messages", "sure"), ("montre-toi", "sure"),
                        ("change les paramètres du pare-feu", "sensible"), ("supprime les messages", "sensible"), ("lance truc.exe", "sensible"), ("ouvre TeamViewer", "sensible"),
                        ("envoie les actualités à Paul", "sensible"), ("éteins le PC", "accord"), ("les actualités sur X et supprime tout", "sensible")):
    verifier(f"{voulu} : « {commande} »", ia.classer(commande)[0] == voulu, ia.classer(commande))


# ---- le réacteur
class Faux:
    hwnd = 1
    def __init__(self, x=100, y=100): self.x, self.y = x, y
    def rectangle(self): return self.x, self.y, 200, 300
    def deplacer(self, x, y): self.x, self.y = x, y


ECRANS = [dict(zone=(0, 0, 1920, 1080), travail=(0, 0, 1920, 1040), principal=True), dict(zone=(1920, 0, 3840, 1080), travail=(1920, 0, 3840, 1080), principal=False)]
with patch.object(d218, "_restreint", lambda: False):
    for phrase in ("montre-toi", "je te vois pas", "t'es où ?", "où es-tu", "jarvis, affiche-toi", "montre-moi ton widget"):
        a = Faux(1500, 700)
        r = d.reacteur(phrase, a, ECRANS)
        verifier(f"se montre : « {phrase} »", r and "en bas à droite de l'écran principal" in r and a._montre_jusqua > time.time() and not a._cachee, r)
    a = Faux(5000, 100)
    d.reacteur("montre-toi", a, ECRANS)
    verifier("hors des écrans : ramené dans un écran", 0 <= a.x <= 3640, a.x)
    for phrase in ("cache-toi", "masque ton widget", "camoufle-toi", "peux-tu te cacher", "rends-toi invisible"):
        a = Faux()
        r = d.reacteur(phrase, a, ECRANS)
        verifier(f"se cache, et dit comment le revoir : « {phrase} »", r and a._cachee and "montre-toi" in r and "écoute toujours" in r, r)
    for phrase in ("cache la fenêtre", "montre-moi la météo", "où est chrome", "je ne te vois pas en photo", "réduis la fenêtre de chrome", "montre-toi gentil avec elle", "reste avec moi"):
        a = Faux()
        verifier(f"pas pour le réacteur : « {phrase} »", d.reacteur(phrase, a, ECRANS) is None, d.reacteur(phrase, a, ECRANS))
    regles = []
    import jarvis_reglages_ui
    with patch.object(jarvis_reglages_ui, "regler", lambda cle, val, annulable=False: regles.append((cle, val))):
        for phrase, voulu in (("reste au premier plan", True), ("tu peux rester au premier plan ?", True), ("reste devant les autres fenêtres", True), ("passe derrière", False),
                              ("mets-toi en arrière-plan", False), ("ne reste pas au premier plan", False)):
            regles.clear()
            d.reacteur(phrase)
            verifier(f"premier plan {'allumé' if voulu else 'éteint'} : « {phrase} »", regles == [("devant", voulu)], regles)
    # ---- le bloc-notes
    dossier = tempfile.mkdtemp(prefix="essai_notes_222_")
    with patch.object(ab, "_emplacement", lambda cle: dossier), patch.object(ab, "_en_essai", lambda: True):
        for phrase, texte in (("ouvre un bloc-notes et écris acheter du pain", "Acheter du pain"), ("note dans un bloc-notes faire le contrôle de jeudi", "Faire le contrôle de jeudi"),
                              ("Écris Bonjour Paul dans le bloc-notes", "Bonjour Paul"), ("ouvre un bloc-notes est écrit dedans je suis là", "Je suis là")):
            avant = set(os.listdir(dossier))
            r = d.commande(phrase, None)
            neufs = set(os.listdir(dossier)) - avant
            lu = Path(dossier, neufs.pop()).read_text("utf-8-sig").strip() if len(neufs) == 1 else None
            verifier(f"écrit « {texte} » : « {phrase} »", lu == texte and "Documents" in r, (r, lu))
        nombre = len(os.listdir(dossier))
        for phrase in ("ouvre le bloc-notes", "écris un mail à Paul", "note que j'aime le café", "ouvre le bloc-notes et ferme chrome"):
            verifier(f"aucune note : « {phrase} »", d.ecrire_note(phrase) is None and len(os.listdir(dossier)) == nombre)
    verifier("la phrase du bloc-notes n'est pas coupée en deux", d.est_note("ouvre un bloc-notes et écris acheter du pain et du lait"))
with patch.object(d218, "_restreint", lambda: True):
    verifier("profil enfant ou invité : ni note, ni réglage, ni disparition", all("profil" in (d.commande(p, None) or "") for p in ("écris bonjour dans le bloc-notes", "reste au premier plan"))
             and "visible" in d.reacteur("cache-toi", Faux(), ECRANS))

# ---- façons de dire
for dit, voulu in (("quels app consomme ma ram", "quel programme utilise le plus de mémoire"), ("pourquoi mon cpu est plein", "quel programme utilise le plus de processeur"),
                   ("tu peut trouver la raison de pourquoi je bug autant ,", "pourquoi mon pc est lent"), ("cite-moi les applications ouvertes", "quelles applications sont ouvertes"),
                   ("que peut tu faire actuellement", "que peux-tu faire"), ("est ce que tu menetends", "tu m'entends"), ("jarvis tu m enttends", "jarvis tu m'entends"),
                   ("eteind mon pc", "éteins mon pc"), ("désactive la musique de fond", "arrête la musique"), ("quel est ton rôle", "qui es-tu"), ("redémare le pc", "redémarre le pc")):
    r = co.corriger(dit)
    verifier(f"« {dit} » → « {voulu} »", r.strip(" ,") == voulu, r)
for intact in ("pourquoi je t'aime", "quelle application utilise mon micro", "le rôle de mon père", "éteins la lumière"):
    verifier(f"inchangé : « {intact} »", co.corriger(intact) == intact, co.corriger(intact))
# ---- 2e série : téléphone, casque VR, VPN, « tu as planté », récits
with patch.object(d218, "_restreint", lambda: False):
    for phrase in ("peux-tu te connecter à mon téléphone ?", "peux-tu connecter à mon téléphone ?", "comment te relier à mon téléphone", "je veux te relier à mon portable", "si je t'installe sur mon téléphone, est-ce que tu pourrais faire la connexion"):
        attente, montres = [], []                # 2.24 : le téléphone passe par le QR code de la tablette, plus par Telegram
        with patch.object(jarvis_tablette, "ouvrir_telephone", lambda *a, **k: montres.append(a) or "Vise le QR code"):
            rep = d.commande(phrase, attente.append)
        verifier(f"téléphone, QR code et guide : « {phrase} »", rep and "QR code" in rep and len(montres) == 1 and not attente, rep)
    for phrase in ("connecte mon téléphone en bluetooth", "appelle mon téléphone", "où est mon téléphone", "envoie la photo sur mon téléphone", "connecte la manette à mon pc"):
        verifier(f"pas pour ici : « {phrase} »", d.ailleurs(phrase, [].append) is None, d.ailleurs(phrase, [].append))
    verifier("casque VR : limite dite clairement", "casque" in (d.commande("est-il possible de t'installer sur un casque VR.", [].append) or ""))
    verifier("VPN : limite dite clairement", "VPN" in (d.commande("tu peux mettre des vpn ?", [].append) or "") and d.ailleurs("ouvre nordvpn", [].append) is None)
    for phrase in ("tu as planté", "qu'est-ce qui vient de se passer, tu accrases?", "t'as bugué ?"):
        verifier(f"état réel : « {phrase} »", re.search(r"Je tourne|Je viens de démarrer", d.commande(phrase, None) or ""), d.commande(phrase, None))
    verifier("« mon jeu a planté » n'est pas pour lui", d.etat_jarvis("mon jeu a planté") is None)
    regles = []
    with patch.object(jarvis_reglages_ui, "regler", lambda cle, val, annulable=False: regles.append((cle, val))):
        d.reacteur("tu ne peux pas rester en premier plan ?")
    verifier("« tu ne peux pas rester en premier plan ? » : demande polie, faite", regles == [("devant", True)], regles)
verifier("un récit n'ouvre rien", c._commande_ouvrir("au début on ouvre youtube tu vas respirer tu regardes ce qui va se passer") is None)
import jarvis_maj
with patch.object(jarvis_maj, "verifier", lambda *a, **k: (_ for _ in ()).throw(AssertionError("recherche lancée"))):
    verifier("un long texte qui cite « mets-toi à jour » ne lance rien", jarvis_maj.commande("pour me mettre à jour dis jarvis mets-toi à jour " + "et voici la suite de la présentation " * 6, lambda a: None) is None)
import ctypes, jarvis_pratique, threading, winreg
fini = threading.Event()
with patch.object(winreg, "OpenKey"), patch.object(winreg, "SetValueEx"), patch.object(jarvis_pratique.ctypes, "windll", type("W", (), {"user32": type("U", (), {"SendMessageTimeoutW": staticmethod(lambda *a: (time.sleep(2), fini.set()))})})):
    debut = time.time()
    rep = jarvis_pratique.commande_theme("mets le mode sombre")
    verifier("mode sombre : réponse sans attendre les fenêtres figées", rep == "Mode sombre activé." and time.time() - debut < 1, time.time() - debut)
    verifier("les fenêtres sont quand même prévenues", fini.wait(5))
for dit, voulu in (("cc", "coucou"), ("t'es long à répondre !", "tu es long à répondre !"), ("comment aleliorer le niveau de ram", "libère de la ram"), ("je veux regarder la chaîne squeezie sur youtube", "regarde la chaîne squeezie sur youtube")):
    verifier(f"« {dit} » → « {voulu} »", co.corriger(dit).strip() == voulu, co.corriger(dit))
with patch.object(d218, "_restreint", lambda: False):
    verifier("« Attends, attends, attends. » : une vraie réponse", "temps" in (d.commande("Attends, attends, attends.", None) or ""))
    verifier("« attends que je vérifie le mail » n'est pas pour ici", d.ailleurs("attends que je vérifie le mail", None) is None)
    verifier("chaîne YouTube sans nom : il demande laquelle", "Quelle chaîne" in (d.commande("Je veux regarder la chaîne sur YouTube.", None) or ""))
    import jarvis_demandes175
    for phrase in ("comment t'installer sur mon téléphone", "comment je peux t'installer sur mon téléphone portable"):
        verifier(f"installation sur téléphone, réponse d'avant gardée : « {phrase} »", d.ailleurs(phrase, [].append) is None and "QR code" in (c.commande_instantanee([phrase]) or ""), c.commande_instantanee([phrase]))
    verifier("« installer Jarvis sur mon portable » garde sa réponse d'avant", d.ailleurs("je voudrais installer jarvis sur mon portable android samsung.", [].append) is None)
# ---- 3e série : fichier sur le bureau, ouverture sur l'autre écran, textes inventés
dossier2 = tempfile.mkdtemp(prefix="essai_fichier_222_")
with patch.object(d218, "_restreint", lambda: False), patch.object(ab, "_emplacement", lambda cle: dossier2), patch.object(ab, "_en_essai", lambda: True):
    for phrase, nom in (("crée un fichier sur le bureau", "Nouveau document.txt"), ("Crée un fichier texte sur mon bureau", "Nouveau document (2).txt"),
                        ("crée un document qui s'appelle courses sur le bureau", "Courses.txt"), ("tu peux créer un fichier Recettes: été dans mes documents ?", "Recettes  été.txt"), ("crée un fichier nul sur le bureau", "Nul 1.txt")):
        rep = d.commande(phrase, None)
        verifier(f"fichier créé : « {phrase} »", rep and rep.startswith("C'est fait") and nom in os.listdir(dossier2), (rep, os.listdir(dossier2)))
    nombre = len(os.listdir(dossier2))
    for phrase in ("crée un document word sur le bureau", "crée un dossier photos sur le bureau", "supprime le fichier sur le bureau", "crée un fichier"):
        verifier(f"aucun fichier : « {phrase} »", d.creer_fichier(phrase) is None and len(os.listdir(dossier2)) == nombre, d.creer_fichier(phrase))
    verifier("dossier sans nom : il demande le nom", "Comment" in (d.commande("crée un dossier sur mon bureau", None) or ""))
import jarvis_fenetres as jf
bouge = []
for ecrans, attendu, sur in (([1, 2], "autre écran", 7), ([1], "un seul écran", 7), ([1, 2], "autre écran", 8)):
    bouge.clear()
    listes = iter([[(1, "Ancienne", "x")]])
    with patch.object(d218, "_restreint", lambda: False), patch.object(jf, "ecrans", lambda: [(0, 0, 1920, 1080, 7), (1920, 0, 3840, 1080, 8)][:len(ecrans)]), patch.object(jf, "fenetres", lambda: next(listes, [(1, "Ancienne", "x"), (5, "Sans titre - Bloc-notes", "notepad")])), \
            patch.object(c, "_commande_ouvrir", lambda t: "J'ouvre le bloc-notes."), patch.object(jf, "_ecran_de", lambda h: sur), patch.object(jf, "vers_autre_ecran", lambda h, sens="autre", cible=None: bouge.append(h if cible == 8 else -1) or "ok"), \
            patch.object(jf, "user32", type("U", (), {"MonitorFromPoint": type("F", (), {"__call__": lambda self, *a: 7})()})()):
        rep = d.commande("ouvre le bloc-notes sur mon deuxième écran", None)
        for fil in threading.enumerate():
            if fil.name == "autre-ecran":
                fil.join(20)
        verifier(f"ouverture sur l'autre écran ({len(ecrans)} écran(s), fenêtre sur {sur})", rep and attendu in rep and bouge == ([5] if len(ecrans) == 2 and sur == 7 else []), (rep, bouge))
with patch.object(d218, "_restreint", lambda: False), patch.object(jf, "ecrans", lambda: [(0, 0, 1920, 1080, 7), (1920, 0, 3840, 1080, 8)]), patch.object(jf, "fenetres", lambda: []), patch.object(c, "_commande_ouvrir", lambda t: "Je ne trouve pas « zorglub » sur ce PC."), \
        patch.object(jf, "user32", type("U", (), {"MonitorFromPoint": type("F", (), {"__call__": lambda self, *a: 7})()})()):
    verifier("application introuvable : il ne promet pas de la déplacer", "écran" not in d.commande("ouvre zorglub sur l'autre écran", None))
import jarvis_assistants
verifier("les IA savent qu'elles peuvent inventer un poème ou une chanson", "poème, chanson" in jarvis_assistants.consigne())
# ---- questions sur Jarvis lui-même : une vraie réponse, jamais « je ne sais pas faire une action sous condition »
import jarvis_rapports, jarvis_rapports_ui
with patch.object(d218, "_restreint", lambda: False):
    for phrase, mot in (("Je voulais savoir si toi tu m'écoutais.", "je suis là"), ("Non, je te demandais si tu pouvais obéir à des gens autres que moi.", "toute personne"),
                        ("Non, je veux juste savoir si quelqu'un d'autre pouvait t'activer hors de moi.", "toute personne"), ("est-ce que quelqu'un d'autre peut t'activer ?", "toute personne"),
                        ("Oui, dis-moi si le compte pro est obligatoire pour être utilisé avec toi, avec nous.", "rien de payant"), ("est-ce que Claude est payant ?", "rien de payant")):
        verifier(f"vraie réponse : « {phrase} »", mot in (c.commande_instantanee([phrase]) or ""), c.commande_instantanee([phrase]))
    longue = "Non, je veux savoir si quand je te parle ou qu'on a une conversation, tu m'enregistres pour t'améliorer."
    for niveau, vues, dedans, absent in (("complet", True, "extrait audio", "Aucun son"), ("complet", False, "Aucun son", "extrait audio"), ("technique", True, "confiées à une IA ou qui ont fini en erreur", "ni tes phrases"), ("aucun", True, "ne reçoit ni", "extrait")):
        with patch.object(jarvis_rapports, "niveau", lambda: niveau), patch.object(jarvis_rapports_ui, "conditions_vues", lambda: vues):
            for phrase in (longue, "est-ce que tu m'enregistres ?", "quelles données tu envoies ?"):
                rep = c.commande_instantanee([phrase]) or ""
                verifier(f"enregistrement, réponse vraie (rapport {niveau}, conditions {'vues' if vues else 'pas vues'}) : « {phrase[:40]} »", dedans in rep and absent not in rep and "Gemini" in rep, rep)
    for phrase in ("enregistre-moi une note", "dis-moi si Spotify tourne", "est-ce que tu m'as entendu hier", "je veux savoir si le magasin est ouvert", "tu peux répondre à mon mail"):
        verifier(f"pas une question sur Jarvis : « {phrase} »", d.questions_sur_moi(phrase.lower()) is None, d.questions_sur_moi(phrase.lower()))
# ---- l'essai réel du 23/12/2026 : « ferme complètement discorde » avait fermé Google Chrome (une page Discord y était ouverte)
ferme, onglets = [], []
fen = [(1, "Salon général | Discord - Google Chrome", "chrome"), (2, "Mon projet - Visual Studio Code", "code")]
with patch.object(d218, "_restreint", lambda: False), patch.object(jf, "fenetres", lambda: list(fen)), patch.object(jf, "active", lambda: 2), patch.object(jf, "fermer", lambda h: ferme.append(h)), \
        patch.object(jf, "nom_court", lambda h: "Google Chrome" if h == 1 else "Visual Studio Code"), patch.object(jf, "_fermer_onglet_nomme", lambda nom: onglets.append(nom) or f"Je ferme l'onglet {nom}."), \
        patch.object(jf, "verifier_action", lambda action, h, nom, phrase, *a: phrase):
    for phrase in ("ferme complètement discorde", "ferme discord", "ferme complètement discord"):
        ferme.clear(); onglets.clear()
        rep = jf.commande(phrase)
        verifier(f"jamais tout le navigateur pour une page : « {phrase} »", not ferme and len(onglets) <= 1, (rep, ferme, onglets))
    for phrase, voulu in (("ferme chrome", 1), ("ferme google chrome", 1), ("ferme visual studio code", 2)):
        ferme.clear(); onglets.clear()
        rep = jf.commande(phrase)
        verifier(f"le programme nommé se ferme toujours : « {phrase} »", ferme == [voulu] and not onglets, (rep, ferme, onglets))
with patch.object(d218, "_restreint", lambda: False), patch.object(d, "_processus", lambda exes: [1] if "discord.exe" in exes else []), patch.object(d218, "_fenetres", lambda: []):
    for phrase in ("ferme complètement discorde", "ferme discord complètement", "ferme complètement discord"):
        attente = []
        rep = d.commande(phrase, attente.append)
        verifier(f"Discord en arrière-plan, bien reconnu : « {phrase} »", rep and "Discord tourne en arrière-plan" in rep and len(attente) == 1, rep)
# ---- l'essai réel du 23/12/2026 : « mets le volume à 33 », puis « À 35 pour 100 »
import jarvis_contexte as ctx222
for phrase, dernier, voulu in (
        ("À 35 pour 100", "mais le volume à trente-trois pour cent", "mets le volume à 35 pour cent"),
        ("à trente-cinq pour cent", "mets le volume à 33", "mets le volume à 35 pour cent"),
        ("à 35%", "baisse le son", "mets le volume à 35 pour cent"),
        ("et à 50", "monte le volume", "mets le volume à 50 pour cent"),
        ("à 40 pour cent plutôt", "mets la luminosité à 80", "mets la luminosité à 40 pour cent"),
        ("à 20", "monte le son de la télé", "mets le volume de la télé à 20 pour cent")):
    rep = ctx222.reecrire(phrase, dernier, 10, "Lea", "Lea")
    verifier(f"suite d'un réglage : « {phrase} » après « {dernier} »", rep == ("commande", voulu), rep)
for phrase, dernier, age, profil in (("à 35 pour 100", "ouvre chrome", 10, "Lea"), ("à 150 pour cent", "mets le volume à 33", 10, "Lea"), ("à 8 heures", "mets le volume à 33", 10, "Lea"),
                                     ("à 35 pour 100", "mets le volume à 33", 500, "Lea"), ("à 35 pour 100", "mets le volume à 33", 10, "Paul"), ("à 20 minutes", "baisse le son", 10, "Lea")):
    rep = ctx222.reecrire(phrase, dernier, age, "Lea", profil)
    verifier(f"rien de deviné : « {phrase} » après « {dernier} » ({age} s, {profil})", not (rep and rep[0] == "commande" and rep[1].startswith("mets")), rep)
print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} raté(s).")
sys.exit(0 if all(ok) else 1)
