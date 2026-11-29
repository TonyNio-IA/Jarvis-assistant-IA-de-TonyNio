# -*- coding: utf-8 -*-
"""1.74 - jeux et règles permanentes, sans rien toucher : fichiers de règles et d'autorisation provisoires,
jeu au premier plan simulé, aucun clic réel."""
import json, os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_regles as R
import jarvis_jeux as J
import jarvis_garde_jeux as G
import jarvis_personnalite as P
ok = total = 0


def verifier(bon, quoi):
    global ok, total
    total += 1
    ok += bool(bon)
    print("OK " if bon else "NON", quoi)


dossier = tempfile.mkdtemp()
R.FICHIER = os.path.join(dossier, "regles.json")
J.FICHIER_AUTORISATION = os.path.join(dossier, "jeux_autorisation.json")
G.journal = lambda texte: None
P.vouvoiement = lambda: False
ACTIF = {"jeu": None}
J.jeu_actif = lambda: ACTIF["jeu"]
confirmations = []
conf = lambda action: confirmations.append(action)


def oui():
    """Comme le « oui » de Jarvis : exécute la dernière action en attente."""
    return confirmations.pop()() if confirmations else None

# ---------- règles : enregistrer, lister, retirer ----------
r = R.commande("Est-ce que je peux te donner des interdictions dont tu te souviendras ?")
verifier(r and r.startswith("Oui") and "règle permanente" in r, "question du rapport -> " + str(r))
phrase = "Ne clique jamais dans League of Legends, Rocket League, Fortnite, Valorant ou Team Fight Tactics."
r = R.commande(phrase)
verifier(r and "règle permanente" in r and len(R.toutes()) == 1, "la règle du rapport est enregistrée tout de suite -> " + str(r)[:80])
verifier(R.commande(phrase).startswith("C'est déjà une de mes règles"), "redite : pas de doublon")
for p in ("ne touche plus jamais à mes fichiers", "je t'interdis d'ouvrir mes mails", "tu n'as pas le droit de fermer Chrome",
          "n'envoie jamais de message sans me demander", "Jarvis, ne lance jamais Fortnite"):
    verifier(R.commande(p) and "règle permanente" in R.commande(p) or "déjà" in (R.commande(p) or ""), f"« {p} » enregistrée")
verifier(len(R.toutes()) == 6, f"6 règles ({len(R.toutes())})")
for p in ("ne parle plus", "ne m'écoute plus", "n'écoute plus", "ne me préviens plus pour le disque", "ne t'inquiète pas",
          "ne me pose plus la question", "ne fais pas ça", "lance League of Legends", "clique sur accepter"):
    verifier(R.commande(p) is None, f"« {p} » : pas une règle")
verifier(len(R.toutes()) == 6, "toujours 6 règles")
r = R.commande("quelles sont tes interdictions")
verifier(r.startswith("6 règles permanentes") and "League of Legends" in r, "liste -> " + r[:70])
verifier(R.commande("qu'est-ce que je t'ai interdit").startswith("6 règles"), "« qu'est-ce que je t'ai interdit »")
p = R.pour_claude()
verifier(p.startswith("(RÈGLES PERMANENTES") and "Fortnite" in p and "refuse" in p, "rappel donné à Claude à chaque demande")
r = R.commande("supprime l'interdiction sur Chrome", conf)
verifier("vraiment retirer" in r and "Chrome" in r and "oui pour confirmer" in r and len(R.toutes()) == 6,
         "retirer une règle : d'abord une confirmation, rien n'est retiré -> " + r)
r = oui()
verifier("C'est retiré" in r and "Chrome" in r and len(R.toutes()) == 5, "… après « oui » : retirée -> " + r)
r = R.commande("supprime l'interdiction sur Fortnite", conf)
verifier("vraiment retirer" in r and len(R.toutes()) == 5, "Fortnite : confirmation demandée")
confirmations.clear()                                  # « non » ou rien dit : l'action en attente est oubliée
verifier(len(R.toutes()) == 5, "… sans « oui » : la règle reste")
verifier(R.commande("supprime l'interdiction sur Fortnite") is None and len(R.toutes()) == 5,
         "sans moyen de confirmer : rien n'est retiré")
r = R.commande("supprime l'interdiction sur Photoshop", conf)
verifier(r.startswith("Je ne trouve pas"), "règle introuvable : dit")

# ---------- règles appliquées aux demandes locales ----------
r = R.refus_local("lance fortnite")
verifier(r is not None and "supprime cette interdiction" in r, "« lance fortnite » refusé (règle « ne lance jamais Fortnite ») -> " + str(r))
r = R.commande("fais-le quand même", conf)
verifier(r and "Ne lance jamais fortnite" in r.lower().capitalize() or (r and "fortnite" in r.lower() and "vraiment retirer" in r),
         "l'utilisateur insiste : Jarvis propose de retirer la règle -> " + str(r))
verifier(len(R.toutes()) == 5, "… mais ne la retire pas tout seul")
r = oui()
verifier(r and "C'est retiré" in r and R.refus_local("lance fortnite") is None, "… « oui » : retirée, Fortnite se lance -> " + str(r))
R.commande("ne lance jamais Fortnite")
R.refus_local("lance fortnite")
r = R.commande("supprime cette interdiction", conf)
verifier(r and "fortnite" in r.lower() and "vraiment retirer" in r, "« supprime cette interdiction » juste après le refus -> " + str(r))
confirmations.clear()
R._dernier_refus.update(regle="", quand=0.0)
J._ecrire({})
verifier(R.commande("fais-le quand même", conf) is None, "insister sans refus récent : rien (pas de retrait au hasard)")
verifier(R.refus_local("lance league of legends") is None, "« lance League of Legends » permis (la règle parle de cliquer)")
verifier(R.refus_local("ouvre mes mails") is not None, "« ouvre mes mails » refusé")
verifier(R.refus_local("ouvre chrome") is None, "« ouvre chrome » permis")
verifier(R.refus_local("quelle heure est-il") is None, "question ordinaire : rien")
verifier(R.interdit_dans("League of Legends") and R.interdit_dans("Valorant"), "interdit de cliquer dans LoL et Valorant")
verifier(R.interdit_dans("Minecraft") is None, "Minecraft : pas de règle")

# ---------- garde-fou de Claude ----------
CMD_CLIC = "Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.SendKeys]::SendWait('{ENTER}')"
verifier(G.decision("Start-Process 'C:\\Riot Games\\Riot Client\\RiotClientServices.exe' --launch-product=league_of_legends") is None,
         "Claude peut LANCER League of Legends")
verifier(G.decision("Get-Date") is None, "commande ordinaire : passe")
verifier(G.decision(CMD_CLIC) is None, "touche simulée, aucun jeu actif ni nommé : passe (Bloc-notes, etc.)")
ACTIF["jeu"] = "League of Legends"
raison = G.decision(CMD_CLIC)
verifier(raison and "règle permanente" in raison, "touche pendant League of Legends, règle de l'utilisateur : bloquée -> " + str(raison)[:70])
ACTIF["jeu"] = "Minecraft"
raison = G.decision(CMD_CLIC)
verifier(raison and "banni" in raison and "je prends le risque" in raison, "touche pendant Minecraft (sans règle) : bloquée avec l'avertissement")
verifier(J.refus_recent() == "Minecraft", "… le refus est noté")
r = J.commande("oui, je prends le risque")
verifier(r and "trois minutes" in r and J.autorise(), "« oui, je prends le risque » -> autorisé 3 minutes : " + r)
verifier(G.decision(CMD_CLIC) is None, "… et la touche passe dans Minecraft")
ACTIF["jeu"] = "League of Legends"
verifier(G.decision(CMD_CLIC) is not None, "… mais jamais dans League of Legends : la règle de l'utilisateur gagne")
J.retirer_autorisation()
ACTIF["jeu"] = None
raison = G.decision("$w = New-Object -ComObject WScript.Shell; $w.AppActivate('League of Legends'); $w.SendKeys('~')")
verifier(raison is not None, "commande qui vise League of Legends par son nom : bloquée")
raison = G.decision("$w = New-Object -ComObject WScript.Shell; $w.AppActivate('Rocket League')")
verifier(raison is not None, "Rocket League nommé : bloqué")
ACTIF["jeu"] = "Minecraft"
J._ecrire({})
verifier(J.commande("oui je prends le risque") is not None, "(refus noté de nouveau)") if J.refus_recent() else None
J._ecrire({"refus": time.time() - 600, "jeu": "Minecraft"})
verifier(J.commande("oui, je prends le risque") is None, "« je prends le risque » 10 min après : rien (pas de vieux refus)")
ACTIF["jeu"] = "Valorant"
verifier(G.decision(CMD_CLIC) is not None, "touche pendant Valorant : bloquée par la règle")
verifier(J.commande("je prends le risque") is None and not J.autorise(), "« je prends le risque » ne passe pas outre une règle")
r = R.commande("je prends le risque", conf)
verifier(r and "Valorant" in r and "vraiment retirer" in r, "… Jarvis propose de retirer la règle, avec confirmation -> " + str(r)[:120])
confirmations.clear()
verifier(R.interdit_dans("Valorant"), "… sans « oui », la règle reste")
ACTIF["jeu"] = "Minecraft"
J.autoriser()
R.commande("ne clique jamais dans Minecraft")
verifier(not J.autorise(), "une nouvelle interdiction retire l'autorisation en cours")
ACTIF["jeu"] = None

# ---------- règle sur une application ordinaire ----------
R.commande("ne clique jamais dans Excel")
raison = G.decision("$w = New-Object -ComObject WScript.Shell; $w.AppActivate('Excel'); $w.SendKeys('^s')")
verifier(raison and "Excel" in raison, "« ne clique jamais dans Excel » : bloqué pour Claude aussi")

# ---------- le crochet lui-même (comme Claude Code l'appelle) ----------
import subprocess
env = dict(os.environ, PYTHONIOENCODING="utf-8", JARVIS_GARDE_JOURNAL=os.path.join(dossier, "garde.log"))
entree = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "PowerShell", "tool_input": {"command": "Get-Date"}})
r = subprocess.run([sys.executable, G.__file__], input=entree, capture_output=True, text=True, encoding="utf-8", env=env)
verifier(r.returncode == 0, "crochet : commande ordinaire -> code 0")
entree = json.dumps({"tool_name": "Read", "tool_input": {"file_path": "x"}})
r = subprocess.run([sys.executable, G.__file__], input=entree, capture_output=True, text=True, encoding="utf-8", env=env)
verifier(r.returncode == 0, "crochet : autre outil -> code 0")
r = subprocess.run([sys.executable, G.__file__], input="pas du json", capture_output=True, text=True, encoding="utf-8", env=env)
verifier(r.returncode == 0, "crochet : entrée illisible -> la commande passe (jamais bloquer Jarvis par erreur)")

# ---------- mode vous ----------
P.vouvoiement = lambda: True
r = J.avertissement("Minecraft", True)
verifier("votre compte" in r and "dites" in r and " tu " not in r, "avertissement au vous")
R.tout_effacer()
verifier(R.commande("quelles sont tes interdictions").startswith("Vous ne m'avez donné aucune"), "aucune règle (vous)")
print(f"\n{ok} / {total} essais réussis.")
sys.exit(0 if ok == total else 1)
