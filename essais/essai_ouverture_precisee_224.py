"""Ouverture des applications citées au début de la phrase. Aucun lancement réel."""
from pathlib import Path
import sys
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).parent.resolve()))
import bac_a_sable
import jarvis_demandes224 as d
import jarvis_commandes as c
n=0
def verifier(v):
    global n
    n+=1
    assert v,n
positifs=[
    ("J’ai une application Roblox, ouvre-la","roblox"),
    ("J’ai le logiciel Spotify sur mon ordinateur, lance-le","spotify"),
    ("Moi, j'ai déjà Discord sur mon PC, ouvre-le","discord"),
    ("L’application Discord, ouvre-la maintenant","discord"),
    ("Mon jeu Minecraft, lance-le","minecraft"),
    ("Ouvre-moi Steam tout de suite !","steam"),
    ("Lance Spotify maintenant","spotify"),
    ("Ouvre-moi Opera GX immédiatement","opera gx"),
    ("Peux-tu me lancer Discord tout de suite ?","discord"),
    ("Tu pourrais ouvrir Chrome maintenant s’il te plaît ?","chrome"),
    ("Mon logiciel Libre Office, démarre-le","libre office")]
for p,nom in positifs:
    verifier(d.ouverture_precisee(p)=="ouvre "+nom)
for p in ["J'ai Spotify, ne l'ouvre pas", "J’ai Discord ou Roblox, lance-le",
          "Je n’ai pas Chrome, ouvre-le","J'ai deux applications, ouvre-la","J’ai un jeu, lance-le",
          "Ouvre S team maintenant", "Ouvre Discord puis ferme Steam maintenant", "Je préfère Steam, ouvre-le",
          "J’ai une application inconnue, ouvre-la", "J'ai Steam, désinstalle-le","Ouvre Discord et envoie un message maintenant",
          "Ouvre Discord maintenant dans Chrome", "J’ai un fichier Spotify, ouvre-le",
          "Je te dis ouvre Discord tout de suite", "Non ouvre Steam maintenant", "Ouvre Discord.exe maintenant",
          "Ouvre maintenant", "Lance un jeu maintenant", "Aide-moi à ouvrir Discord tout de suite",
          "Ouvre Steam sur l’écran trois", "Tape ouvre Spotify maintenant", "Ouvre le site Discord maintenant",
          "Comment lancer Discord maintenant", "Installe Steam maintenant", "J'ai une application et j'ai oublié son nom"]:
    verifier(d.ouverture_precisee(p) is None)
with patch.object(c.jarvis_enfant,"actif",return_value=False) as enfant, patch.object(c.jarvis_extras,"invite",return_value=False) as invite, patch.object(c,"confirmation_en_attente",return_value=False) as attente, patch.object(c,"_dictee_en_cours",return_value=False) as dictee:
    for phrase,nom in positifs:
        verifier(c._vie_de_tous_les_jours([phrase],None)==["ouvre "+nom])
    with patch.object(d,'ouverture_precisee',wraps=d.ouverture_precisee) as tentative:
        for cas in (enfant,invite,attente,dictee):
            cas.return_value=True
            c._vie_de_tous_les_jours([positifs[0][0]],None)
            cas.return_value=False
        c._vie_de_tous_les_jours([positifs[0][0],"annule"],None)
        verifier(not tentative.called)
with patch.object(c,'_commande_ouvrir',return_value="Lancement simulé.") as lancer:
    for phrase,nom in positifs:
        lancer.reset_mock()
        r=c.commande_instantanee([phrase])
        print(nom,lancer.call_count, str(lancer.call_args)[:85],str(r)[:75])
        verifier(lancer.call_count==1 and lancer.call_args.args[0]=="ouvre "+nom)
import jarvis_fenetres as f
for exemple, fragment in [
    ("Je te parle","Je suis"),
    ("Mais je vous parle maintenant","Je suis"),
    ("Comment te réveiller en disant Jarvis ?","veille"),
    ("Je peux te réveiller avec ton nom ?","veille"),
    ("Ouvre Discord et écris à mon ami bonjour","rien envoyé"),
    ("Lance Discord puis envoie un message à mon ami","rien envoyé"),
    ("Écris un message sur Discord","rien envoyé"),
    ("Envoie un message à mon ami sur Discord","rien envoyé")
]:
    with patch.object(c,"_commande_ouvrir") as ouvrir:
        resultat=c.commande_instantanee([exemple])
        verifier(fragment in str(resultat))
        verifier(not ouvrir.called)
        verifier("mon ami" not in str(resultat))
        verifier(not c.confirmation_en_attente())
for exemple in ("je te parle de mon PC","ne lance pas Discord","ouvre Discord","écris un message à ma sœur",
                "lis mon message sur Discord","ouvre Discord et montre les réglages","mets le PC en veille",
                "ne me réveille pas avec ton nom","je te parle en anglais","envoie un message sur Telegram",
                "ouvre Discord et dis à haute voix le dernier message"):
    verifier(d.repondre(exemple,lambda:False,f) is None)
print(n,"vérifications réussies")
