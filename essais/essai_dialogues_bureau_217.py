"""Dialogues sur PC fictif, ni micro, ni accès au bureau et au réseau."""
import os, sys
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_reglages as g, jarvis_nature as n, jarvis_local as loc, jarvis_sante_pc as s
import jarvis_recherche_web as web
import jarvis_contexte as ctx
resultats = []
def controle(nom, bon, detail=""):
    resultats.append(bool(bon))
    if not bon:
        print("NON", nom, str(detail)[:108])
def question(t):
    b.bloque.clear()
    b.c._attente = None
    r = b.c.commande_instantanee([t])
    return str(r or "")
with patch.object(b.c, "_volume") as sortie:
    sortie.return_value.GetMasterVolumeLevelScalar.return_value = .3
    sortie.return_value.GetMute.return_value = False
    for debut in ("je n'étais pas demandé de ", "je t'avais jamais dit de ", "je ne vous avais pas ordonné de ",
                  "je ne t'ai absolument pas demandé de ", "je n'ai pas du tout demandé de "):
        for action in ("monter le volume un quatre-vingts", "baisser le son à 8", "fermer la fenêtre", "lancer Chrome"):
            sortie.reset_mock()
            t = debut + action
            r = question(t)
            controle(t, r and not b.bloque and not sortie.called and not b.c.confirmation_en_attente()
                     and n.enonce_sans_ordre(t), r)
    question("mets le volume à 30 pour cent")
    controle("ordre affirmatif", sortie.return_value.SetMasterVolumeLevelScalar.called)
with patch.object(g,"_regler_voix") as changer, patch.object(web, "comparer", return_value=("commerce",None)) as comparer:
    for t in ("Quelle est la différence entre toi et Henri ?", "Quelle différence entre toi et Henry ?",
              "Compare Henri et Denise", "Quelles différences entre la voix de Denise et celle d'Henri ?",
              "Quelle est la différence entre toi et Denise ?"):
        r = question(t)
        controle(t, "henri" in r.lower() and "denise" in r.lower() and not comparer.called and not changer.called and not b.bloque, r)
        comparer.reset_mock()
        changer.reset_mock()
    for t in ("Denise, présente-toi et explique-moi ton caractère.", "Henri, présente-toi", "Parle-moi de ton caractère"):
        r = question(t)
        controle(t, r and not changer.called and not b.bloque and "voix" in r.lower(), r)
        changer.reset_mock()
    for t in ("parle à Henri", "parle avec Denise", "ne change pas de voix", "mets Denise", "appelle Henri", "rappelle-moi de voir Denise", "qui est Henri", "la voix de Denise me plaît",
              "ne prends pas la voix de Denise", "envoie un message à Henri", "demande à Denise de venir"):
        g.commande_voix(t.lower())
        controle(t, not changer.called)
        changer.reset_mock()
    for t, nom in (("prends la voix de Denise","denise"),("reprends la voix d'Henri","henri"),("denise","denise"),("je voudrais une voix de femme","denise"),
                   ("mets une voix de femme","denise"),("prends une voix d'homme","henri")):
        g.commande_voix(t.lower())
        controle(t, changer.call_count == 1 and changer.call_args.kwargs.get("voix")==nom)
        changer.reset_mock()
    question("quelle est la différence entre une tablette et un ordinateur")
    controle("comparaison produits",comparer.called)
import jarvis_systeme
with patch.dict(jarvis_systeme.mesures, {"pret":True,"cpu":37}), patch.object(loc, "_disque",return_value="disque fictif"), patch.object(s,"configuration",return_value="config fictive"), patch.object(s,"charge_processeur",return_value=37.0):
    for t, cle in (("J'aimerais savoir combien il me reste de place sur mon ordinateur.","disque fictif"),
                   ("combien de place me reste-t-il sur mon PC","disque fictif"),
                   ("Est-ce que mon ordinateur est beaucoup sollicité actuellement ?","37"),
                   ("mon PC est-il très chargé en ce moment","37"),
                   ("Tu peux me dire sur quel ordinateur tu fonctionnes ?","config fictive"),
                   ("sur quelle machine est-ce que tu tournes","config fictive")):
        r = question(t)
        controle(t, cle in r and not b.bloque, r)
    for t in ("sur quel ordinateur tu fonctionnes le mieux", "combien de place il me reste dans le train",
              "mon ordinateur est-il compatible avec ce jeu", "mon pc est chargé à 100 % de batterie"):
        controle(t,not any(cle in str(s.commande(t) or loc._systeme(t)) for cle in ("37","config fictive","disque fictif")))
for t, montant in (("ça représente combien de 320 grammes en kilo","0,32"),("Jarvis convertis 41 centimètre à millimètre","410"),
                   ("ça représente combien 70 minutes en secondes","4200"),("convertis 12 mètres en centimètres","1200")):
    rep = question(t)
    controle(t,montant in rep.replace(" ","") and not b.bloque,rep)
with patch.object(b.c, "_volume") as sortie:
    sortie.return_value.GetMasterVolumeLevelScalar.return_value = .3
    sortie.return_value.GetMute.return_value = False
    question("mets le volume à 30 pour cent")
    sortie.reset_mock()
    r = question("Montre-le à 5%.")
    controle("suite ambiguë sans action", "volume" in r and not sortie.return_value.SetMasterVolumeLevelScalar.called and not b.bloque, r)
for t in ("montre-le à 5 %", "montre la de cinq pour cent", "montre-le à vingt"):
    r = ctx.reecrire(t,"mets le volume à 30 pour cent",3,"p","p")
    controle(t,r and r[0]=="reponse" and "volume" in r[1],r)
    controle("hors contexte",ctx.reecrire(t,"ouvre le navigateur",3,"p","p") is None)
    controle("autre profil",ctx.reecrire(t,"mets le volume à 30 pour cent",3,"p","q") is None)
for t in ("raconte-moi une blague sur les ordinateurs", "fais-moi une petite blague sur mes habitudes",
          "raconte une histoire drôle à propos des chats", "raconte une blague sur ouvre la calculatrice"):
    r = question(t)
    controle(t,b.c.DERNIER_MODULE.get("nom")=="conversation" and not b.bloque and not b.c.confirmation_en_attente(),r)
controle("blague libre",question("raconte-moi une blague") and not b.bloque)
print(sum(resultats), "/", len(resultats))
sys.exit(0 if all(resultats) else 1)
