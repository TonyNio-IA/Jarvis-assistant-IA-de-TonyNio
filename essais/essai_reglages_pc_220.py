"""Essai ciblé des réglages vocaux, sans accès aux périphériques ni aux profils."""
import sys
import os
from pathlib import Path
from unittest.mock import Mock, patch
from contextlib import ExitStack

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import jarvis_reglages_pc as pc


def principal():
    echecs = []
    total = 0

    def verifier(nom, resultat):
        nonlocal total
        total += 1
        if not resultat:
            echecs.append(nom)

    for r, a, v, phrases in [
        ("wifi","activer",None, "Jarvis, remets le Wi-Fi stp|active le ouifi|tu pourrais allumer le wiffi du PC ?|mets le wifi en marche"),
        ("wifi","couper",None, "Désactive le wi fi|coupe le wifi de mon ordi|éteins le Wi‑Fi|mets le wifi sur off"),
        ("wifi","lire",None, "Est-ce que le Wi-Fi marche ?|le wifi est-il activé ?|vérifie si le wifi est actif"),
        ("bluetooth","lire",None,"Bluetooth off ?"),
        ("wifi","couper",None,"wifi off"),
        ("bluetooth","activer",None,"Bluetooth on"),
        ("son","lire",None,"quel est le niveau du volume"),
        ("luminosite","lire",None,"niveau de luminosité"),
        ("son","baisser",10,"mets moins fort"),
        ("bluetooth","activer",None, "Allume le blutooth|réactive le blue tooth|Jarvis, peux-tu mettre le bluetooth ?|active le bloutouze"),
        ("bluetooth","couper",None, "désactive le bluetooth du portable|coupe-moi le bluetouth"),
        ("bluetooth","lire",None, "est-ce que le bluetooth est activé|le bluetooth est coupé ?|quel est l’état du bluetooth"),
        ("luminosite","regler",45, "règle la luminosité à 45 %|mets la luminausité à quarante-cinq pour cent|luminosité de l’écran à 45"),
        ("luminosite","monter",10, "augmente un peu la luminosité|mon écran est trop sombre|monte la luminosité de dix"),
        ("luminosite","baisser",10, "ça m’éblouit|baisse la luminosité un cran"),
        ("son","regler",80, "mets le volume à quatre-vingts pour cent|son à 80%|monte le volume à 80"),
        ("son","baisser",10, "baisse le son de 10 %|le volume est trop fort"),
        ("son","monter",10, "pousse un peu le son|manque le volume"),
        ("son","couper",None, "mets en sourdine|coupe le son du PC"),
        ("son","activer",None,"remets le son|enlève la sourdine"),
        ("son","lire",None,"à combien est le volume|le son est à combien ?"),
        ("mode_nuit","activer",None,"passe en mode nuit|active le mode silencieux"),
        ("mode_nuit","couper",None,"mets en mode jour|désactive le mode nuit"),
        ("eclairage_nocturne","activer",None,"active le mode nuit de Windows|active l’éclairage nocturne"),
        ("affichage","lire",None,"quelle est la résolution de mon écran|combien d’écrans ai-je"),
        ("affichage","ouvrir",None,"ouvre les paramètres d’affichage|montre-moi les options d’affichage"),
        ("affichage","dupliquer",None,"duplique l’affichage|clone mon écran"),
        ("affichage","etendre",None,"étends mon bureau sur les deux écrans"),
        ("alimentation","regler","économie d’énergie","active le plan économie d’énergie|mets mon PC en mode économie d’énergie"),
        ("alimentation","regler","performances élevées","passe en mode hautes performances"),
        ("alimentation","regler","équilibré","mets le plan équilibré"),
        ("windows","ouvrir",None,"ouvre les réglages de mon PC|ouvre les paramètres Windows"),
        ("batterie","lire",None,"combien me reste-t-il de batterie|ma batterie est à combien"),
    ]:
        for t in phrases.split("|"):
            d = pc.analyser(t)
            verifier(f"{t} → {d}", d == dict(reglage=r, action=a, valeur=v, sensible=False))
    for t in (None, 42, "", "bonjour", "oui", "compte jusqu’à dix", "ouvre mon compte Discord",
              "rappelle-moi de couper le Wi-Fi", "note que je dois activer le Bluetooth",
              "coupe le wifi demain", "coupe le wifi de la Freebox", "désactive le wifi invité",
              "baisse le son de la télé", "mets le volume de Spotify à 40", "ouvre mes documents",
              "mets en mode économie d’énergie", "quelle est la météo", "active le micro", "éteins le PC"):
        verifier(str(t), pc.analyser(t) is None)

    # Phrases ordinaires : laisser la main aux autres fonctions ou à l’assistant.
    ordinaires = (
        "comment supprimer un fichier sur windows", "comment désinstaller un jeu",
        "c'est quoi le registre windows", "explique-moi comment changer mon mot de passe",
        "quel est le meilleur antivirus", "est-ce que mon antivirus est à jour",
        "pourquoi mon antivirus me bloque", "raconte-moi une histoire sur un compte en banque",
        "c'est quoi le mot de passe du wifi", "c'est quoi le bluetooth",
        "est-ce que c'est dangereux de modifier le registre",
        "Jarvis, dis-moi comment désactiver le Bluetooth", "à quoi sert le pare-feu ?",
        "qu’est-ce qu’un compte utilisateur", "est-ce que je peux désinstaller un antivirus",
        "peux-tu m’expliquer le registre Windows", "tu peux me dire pourquoi Defender se lance",
        "comment on fait pour supprimer un dossier", "faut-il vider la corbeille",
        "où se trouve la sécurité Windows", "qui a inventé le Bluetooth",
        "mon antivirus est-il actif ?", "le registre peut-il ralentir le PC ?",
        "quel antivirus choisir", "un mot de passe peut-il expirer",
        "quelle différence entre Wi-Fi et Bluetooth", "pourquoi le volume baisse tout seul",
        "qu'est-ce que le mode nuit", "c’est quoi le wifi", "c’est quoi la luminosité",
        "dis-moi ce que signifie désinstaller", "je voudrais savoir comment changer mon code PIN",
        "peut-on récupérer un fichier supprimé", "est-ce que mon compte est bloqué",
        "explique la différence entre un compte local et un compte Microsoft",
        "mets de la musique", "mets le son de la pluie", "joue la chanson Le Compte à rebours",
        "joue du jazz sur Spotify", "passe au morceau suivant", "plus fort sur la télé",
        "quel temps demain", "va-t-il pleuvoir ce soir", "donne-moi la météo de Lyon",
        "note que je dois supprimer le fichier demain", "écris une note sur le registre",
        "prends une note sur mon antivirus", "ajoute changer mon mot de passe à ma liste",
        "rappelle-moi de désinstaller ce jeu", "programme un rappel pour vérifier Defender",
        "fais une liste des applications installées", "ajoute des piles à la liste de courses",
        "montre ma liste de courses", "lis ma note sur la sécurité Windows",
        "raconte une histoire de pirates", "invente une histoire sur un antivirus",
        "raconte-moi une blague sur les mots de passe", "parle-moi du registre de langue",
        "ouvre mon compte Google", "connecte mon compte Discord", "va sur mon compte Spotify",
        "j’ai perdu mon mot de passe Google", "je ne peux plus ouvrir mon compte Microsoft",
        "combien de personnes ont un compte Discord", "mon compte en banque est bloqué",
        "compte les fichiers du dossier", "compte de un à dix", "je compte partir demain",
        "cherche un tuto pour désinstaller une application", "traduis désactive ton antivirus en anglais",
        "affiche la météo sur mon deuxième écran", "éteins la lumière du salon",
        "coupe le wifi de ma box", "montre les photos de nuit", "ouvre le dossier musique",
        "donne-moi des conseils pour choisir un antivirus", "montre-moi comment désinstaller un jeu",
        "fais-moi un résumé sur le registre", "affiche les étapes pour supprimer un dossier",
        "comment fonctionne la batterie", "quelle est la capitale du Japon", "définis le mot registre",
    )
    for t in ordinaires:
        verifier("phrase ordinaire : " + t, pc.analyser(t) is None)
    print(f"{len(set(ordinaires))} phrases ordinaires distinctes")
    reg = Mock()
    bureau = Mock()
    bureau._en_essai.return_value = False
    permissions = Mock()
    permissions._restreint.return_value = False
    permissions.niveau.return_value = "confirmer"
    local, voix, commandes = Mock(), Mock(), Mock()
    with ExitStack() as pile:
        pile.enter_context(patch.dict(sys.modules, dict(jarvis_reglages=reg, jarvis_permissions=permissions,
            jarvis_actions_bureau=bureau, jarvis_local=local, jarvis_voix=voix, jarvis_commandes=commandes)))
        page = pile.enter_context(patch.object(os,"startfile",create=True))
        processus = pile.enter_context(patch("subprocess.run", side_effect=AssertionError))
        alimentation, niveaux, topo, projection = [
            pile.enter_context(patch.object(pc,nom)) for nom in ("_powercfg","_niveaux_ecrans","_topologie","_projeter")]

        def faire(t, **options):
            return pc.executer(pc.analyser(t), **options)

        for r, texte in [
            ("antivirus","désactive l’antivirus|peux-tu désactiver l’antivirus ?|ouvre Defender|coupe la protection en temps réel|désinstalle Avast|arrête l’anti-virus"),
            ("securite","ouvre les paramètres de sécurité|désactive le pare-feu|ouvre la sécurité Windows"),
            ("registre","lance regedit|modifie le registre"),
            ("comptes","supprime le compte Windows|crée un compte utilisateur"),
            ("mot_de_passe","change mon mot de passe|modifie mon code PIN"),
            ("desinstallation","désinstalle ce logiciel|désinstalle le logiciel|supprime cette application"),
            ("suppression","supprime le fichier rapport sur le bureau|supprime le fichier|efface mes documents|vide la corbeille"),
        ]:
            for t in texte.split("|"):
                d = pc.analyser(t)
                verifier(t, d == dict(reglage=r, action="refuser", valeur=None, sensible=True)
                         and all(pc.executer(d, True, p)[0] is False for p in ("adulte","enfant","invité")))
        for t in ("n’active pas le Wi-Fi","ne coupe pas le wifi","éteins l’écran secondaire","coupe pas le son","active puis coupe le bluetooth",
                  "luminosité à 120 %","mets le volume à -10","mets le volume à 10,5 %",
                  "baisse la luminosité de l’écran 2"):
            verifier(t, pc.analyser(t) is not None and not faire(t)[0])
        for d in (None, {}, dict(reglage="antivirus",action="ouvrir",valeur=None,sensible=False),
                  dict(reglage="son",action="regler",valeur=True,sensible=False),
                  dict(reglage="alimentation",action="regler",valeur="/autre",sensible=False)):
            verifier("entrée invalide", pc.executer(d,True)[0] is False)
        verifier("aucun effet", not any(m.mock_calls for m in (page,reg,commandes,voix,niveaux,alimentation,projection)))
        for t, suffixe in (("ouvre les comptes Windows","yourinfo"),("ouvre les options de connexion","signinoptions"),
                           ("ouvre les applications installées","appsfeatures")):
            page.reset_mock()
            for profil, oui in (("enfant",True),("invité",True),("inconnu",True),("adulte","oui"),("adulte",False),("adulte",1)):
                verifier(f"{t} {profil} {oui}", not faire(t, profil=profil, confirme=oui)[0] and not page.called)
            permissions._restreint.return_value = True
            verifier("profil réel restreint",not faire(t,confirme=True)[0] and not page.called)
            permissions._restreint.return_value = False
            verifier(t,faire(t,confirme=True)[0] and page.call_count==1 and page.call_args.args==("ms-settings:"+suffixe,))
        page.reset_mock()
        for droit in ("interdit", None):
            permissions.niveau.return_value = droit
            verifier("permission refusée",not faire("ouvre les comptes",confirme=True)[0] and not page.called)
        permissions.niveau.return_value = "confirmer"
        permissions._restreint.side_effect = RuntimeError()
        verifier("profil indisponible",not faire("ouvre les comptes",confirme=True)[0] and not page.called)
        permissions._restreint.side_effect = None
        for t,suffixe in (("ouvre les paramètres Windows",""),("ouvre les options d’alimentation","powersleep"),
                          ("ouvre les paramètres du son","sound"),("ouvre le Bluetooth","bluetooth"),
                          ("ouvre les paramètres du Wi-Fi","network-wifi"),("ouvre l’affichage","display")):
            verifier(t,faire(t)[0] and page.call_args.args==("ms-settings:"+suffixe,))
        verifier("filtre manuel",not faire("active l’éclairage nocturne")[0] and page.call_args.args==("ms-settings:nightlight",))
        bureau._en_essai.return_value=True
        verifier("essai protégé",not faire("active le wifi")[0] and not reg.wifi.called)
        bureau._en_essai.return_value=False
        for etat, succes in (("On",True),("Off",False),("",False),("AUCUN",False)):
            reg.bluetooth.return_value=etat
            verifier("radio "+etat,faire("active le Bluetooth")[0] is succes and reg.bluetooth.call_args.args==("On",))
        reg.wifi.return_value="Off"
        verifier("lecture wifi",faire("le wifi est activé ?")[0] and reg.wifi.call_args.args==(None,))
        verifier("coupure wifi",faire("coupe le wifi")[0] and reg.wifi.call_args.args==("Off",))
        niveaux.side_effect=[[],[20,70],[10],[50],[20,80],[40,60],[10,10],[50,50]]
        reg.regler_luminosite.side_effect=[1,2,2]
        verifier("aucun écran réglable",not faire("monte la luminosité")[0])
        verifier("écrans différents",not faire("baisse la luminosité")[0] and not reg.regler_luminosite.called)
        for attendu in (True,False,True):
            verifier("relecture luminosité",faire("mets la luminosité à 50 %")[0] is attendu and reg.regler_luminosite.call_args.args==(50,))
        v = commandes._volume.return_value
        v.GetMasterVolumeLevelScalar.side_effect=[.4,.5,.5,.5,.5,.4]
        v.GetMute.side_effect=[False,False,False,True,True,False]
        verifier("volume",faire("monte le son")[0] and commandes._commande_volume.call_args.args==("mets le volume à 50 pour cent",))
        verifier("sourdine",faire("coupe le son")[0])
        verifier("volume incohérent",not faire("remets le son")[0])
        voix.mode_nuit.side_effect=[True,False,False]
        verifier("mode nuit",faire("active le mode nuit")[0] and faire("désactive le mode nuit")[0])
        verifier("mode nuit inchangé",not faire("active le mode nuit")[0])
        local._batterie.side_effect=[None,"Ce PC n'a pas de batterie.","La batterie est à 60 pour cent."]
        for attendu in (False,False,True):
            verifier("batterie",faire("niveau de batterie")[0] is attendu)
        eco, haute = pc._PROFILS["économie d’énergie"],pc._PROFILS["performances élevées"]
        alimentation.side_effect=[eco,eco,eco,haute,"",haute,eco,haute,"",eco]
        for attendu in (False,True,False):
            verifier("plan",faire("passe en mode hautes performances")[0] is attendu)
        topo.side_effect=[(1,1),(3,3),(2,2),(2,1),(2,1),(2,1),(2,1),(2,1)]
        projection.return_value=True
        for t,attendu in (("étends le bureau",False),("duplique l’écran",False),("duplique le bureau",True),
                          ("étends le bureau",False),("éteins l’écran",False),("éteins tous les écrans",True)):
            verifier(t,faire(t)[0] is attendu)
        verifier("une extinction explicite",bureau._eteindre_ecran.call_count==1)
        reg.wifi.side_effect=OSError("détail interne")
        ok, phrase = faire("active le wifi")
        verifier("erreur masquée",not ok and "interne" not in phrase)
        alimentation.reset_mock()
        alimentation.side_effect=[""]
        verifier("plan illisible",not faire("mets le plan équilibré")[0] and alimentation.call_count==1)
        page.side_effect=OSError()
        verifier("page indisponible",not faire("ouvre les paramètres du son")[0])
        verifier("aucun processus réel",not processus.called)
    for e in echecs:
        print("Échec",e)
    print(f"{total-len(echecs)} réussis, {len(echecs)} ratés")
    return int(bool(echecs))


if __name__ == "__main__":
    raise SystemExit(principal())
