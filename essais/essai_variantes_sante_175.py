# -*- coding: utf-8 -*-
"""Variantes de phrases : santé du PC, accélérer le PC, consommation de Jarvis (et voisins).
Chaque phrase doit donner la bonne famille ; les phrases « pièges » ne doivent rien déclencher."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import jarvis_sante_pc as sp

ETIQ = {}
for nom in ("bilan", "accelerer", "consommation_jarvis", "gourmands", "composant_faible", "configuration", "demarrage", "virus"):
    ETIQ[nom] = (lambda n: (lambda *a, **k: n))(nom)
    setattr(sp, nom, ETIQ[nom])
sp._dire = lambda x: x

ATTENDU = {
    "bilan": [
        "fais un bilan de santé de mon PC", "bilan de mon ordinateur", "donne-moi l'état de santé de mon PC",
        "diagnostic du PC", "fais un diagnostic de mon ordinateur", "check-up de mon PC", "fais un check up de ma machine",
        "analyse mon PC", "scanne mon ordinateur", "vérifie mon PC", "contrôle mon ordinateur", "ausculte mon PC",
        "comment va mon PC", "comment se porte mon ordinateur", "mon PC va bien ?", "est-ce que mon PC va bien",
        "est-ce que mon ordinateur est en bonne santé", "mon ordi est en forme ?", "mon PC a un problème ?",
        "santé du PC", "santé de mon ordinateur", "quel est l'état de mon PC", "fais-moi un audit de mon ordinateur",
        "examen de santé du PC", "teste mon ordi", "inspecte mon PC", "diagnostique ma machine",
        "est-ce que mon PC est en bon état", "mon PC est-il en bonne santé", "mon ordinateur est-il en forme",
        "Jarvis, quel est l'état de santé de mon ordinateur", "dis-moi si mon PC va bien", "regarde si mon PC va bien",
        "fais le point sur mon ordinateur", "fais un point sur mon PC", "contrôle de santé du PC",
        "tout va bien sur mon PC", "mon PC est en bonne santé", "vérifie la santé de mon ordinateur",
        "j'aimerais un bilan de mon PC", "peux-tu analyser mon ordinateur",
    ],
    "accelerer": [
        "accélère mon PC", "accélère mon ordinateur", "rends mon PC plus rapide", "rends mon ordinateur plus rapide",
        "comment rendre mon PC plus rapide", "comment accélérer mon ordinateur", "optimise mon PC", "optimise mon ordinateur",
        "booste mon PC", "booste mon ordi", "améliore les performances de mon PC", "améliorer mon ordinateur",
        "comment gagner en performance sur mon PC", "mon PC est lent, accélère-le", "que dois-je changer dans mon PC",
        "qu'est-ce que je dois changer dans mon ordinateur", "que faut-il améliorer sur mon PC", "libère de la RAM",
        "libère de la mémoire", "libère de la mémoire vive sur mon PC", "comment avoir plus de RAM disponible",
        "rends mon PC plus fluide", "je veux un PC plus performant", "rends ma machine plus rapide", "fais aller mon PC plus vite",
        "comment faire pour que mon PC aille plus vite", 
        "fais en sorte que mon PC soit plus rapide", "nettoie mon PC pour qu'il soit plus rapide",
        "accélère l'ordinateur", "optimise le PC", "peux-tu accélérer mon PC", "tu peux optimiser mon ordinateur",
        "j'ai besoin que mon PC aille plus vite", "pourquoi mon PC est lent et comment l'accélérer",
    ],
    "consommation_jarvis": [
        "combien de RAM tu prends", "combien de mémoire tu utilises", "combien de mémoire Jarvis utilise",
        "tu consommes combien de mémoire", "tu consommes combien de RAM", "tu utilises combien de processeur",
        "quelle est ta consommation", "ta consommation de mémoire", "ton utilisation du processeur", "ton empreinte mémoire",
        "tu es gourmand ?", "es-tu gourmand", "est-ce que tu es lourd", "est-ce que tu consommes beaucoup de ressources",
        "est-ce que tu es gourmand en mémoire", "combien de ressources tu prends", "combien de puissance tu utilises",
        "combien d'énergie tu consommes", "tu prends beaucoup de mémoire ?", "tu bouffes de la RAM ?",
        "tu occupes combien de mémoire", "Jarvis, ta consommation", "quelle est la consommation de Jarvis",
        "consommation de Jarvis", "combien Jarvis consomme de mémoire", "Jarvis consomme beaucoup ?",
        "combien de CPU tu utilises", "tu pompes beaucoup de ressources", "tu ralentis mon PC ?", "est-ce que tu ralentis mon ordinateur",
        "quelle est l'utilisation mémoire de Jarvis", "donne-moi ta consommation de ressources",
        "est-ce que Jarvis est lourd pour mon PC", "tu prends combien de place en mémoire",
    ],
    "gourmands": [
        "qu'est-ce qui ralentit mon PC", "qu'est-ce qui consomme le plus de mémoire", "quel programme consomme le plus",
        "quelles applications ralentissent mon ordinateur", "qui bouffe ma RAM", "qu'est-ce qui rame sur mon PC",
        "pourquoi mon PC rame", "pourquoi mon ordinateur est lent", "mon PC rame", "mon ordinateur chauffe",
        "quel programme utilise le plus de processeur", "quelles applications sont gourmandes", "programmes gourmands",
        "quelles applis prennent le plus de mémoire", "qu'est-ce qui plombe mon PC", "qui utilise le plus de CPU", "mon ordinateur est lent, que faire", "mon PC rame, que puis-je faire", "mon PC est trop lent",
    ],
    "composant_faible": [
        "quel est le composant le plus faible de mon PC", "point faible de mon ordinateur", "qu'est-ce qui limite mon PC",
        "que dois-je upgrader en premier", "le goulot de mon PC",
    ],
    "configuration": [
        "quelle est ma configuration", "donne-moi ma config", "tu connais ma configuration", "as-tu accès à ma configuration",
        "c'est quoi ma config",
    ],
    "demarrage": [
        "quels programmes se lancent au démarrage", "liste les programmes au démarrage", "enlève Spotify du démarrage",
        "désactive Teams au démarrage", "ne lance plus Discord au démarrage",
    ],
    "virus": [   # 1.84 : vu dans un rapport du 01/12/2026, plus toutes les variantes imaginables
        "J'ai un virus sur mon ordinateur peut-on enlever ?", "j'ai un virus sur mon ordinateur peux-tu l'enlever",
        "j'ai un virus", "j'ai peut-être un virus", "je crois que j'ai un virus", "je pense avoir un virus sur mon PC",
        "il y a un virus sur mon PC", "y a un virus sur mon ordi", "est-ce que j'ai un virus ?", "est-ce que mon PC a un virus",
        "mon PC a un virus", "mon ordinateur a attrapé un virus", "mon ordi a chopé un virus", "mon PC est infecté",
        "mon ordinateur est contaminé", "mon PC est vérolé", "enlève le virus", "supprime les virus de mon PC",
        "retire ce virus", "élimine les virus", "nettoie les virus de mon ordinateur", "cherche les virus sur mon PC",
        "vérifie s'il y a des virus", "vérifie si j'ai un virus", "scanne mon PC pour les virus", "analyse mon ordinateur pour trouver des virus",
        "détecte les virus", "fais une analyse antivirus", "lance une analyse antivirus", "lance un scan antivirus",
        "fais un scan antivirus de mon PC", "lance l'antivirus", "ouvre l'antivirus", "ouvre Windows Defender",
        "ouvre la sécurité Windows", "ouvre la protection contre les virus", "lance Windows Defender",
        "j'ai un malware", "j'ai un cheval de Troie", "supprime le logiciel malveillant", "j'ai un logiciel espion",
        "il y a un ransomware sur mon PC", "mon PC a été piraté", "on a piraté mon ordinateur", "recherche de virus sur mon PC",
        "Jarvis, j'ai un virus, aide-moi", "peux-tu enlever le virus de mon ordinateur", "tu peux vérifier si j'ai des virus",
    ],
}
PIEGES = [
    "parle plus vite", "parle plus lentement", "mets de la musique plus fort", "ouvre le bilan de ma banque",
    "quelle est la santé de mon chien", "comment va ma femme", "comment va ma mère", "fais un bilan de ma journée",
    "mon fils est lent", "accélère la musique", "tu peux me donner la météo", "ouvre Chrome", "combien de mémoire a ma clé USB",
    "la santé est importante", "c'est quoi un processeur", "il rame sur la rivière", "bonne santé", "mon PC",
    "j'ai le virus de la grippe", "c'est quoi un virus", "raconte-moi une blague sur les virus", "le covid est un virus",
    "comment fonctionne un virus", "mon fils a attrapé un virus, il a de la fièvre", "le virus de la gastro",
    "ouvre la sécurité sociale", "ouvre le site de la sécurité routière",
]

mal = []
total = 0
for fam, phrases in ATTENDU.items():
    for p in phrases:
        total += 1
        r = sp.commande(p)
        if r != fam:
            mal.append((fam, p, r))
faux = []
for p in PIEGES:
    total += 1
    r = sp.commande(p)
    if r:
        faux.append((p, r))
print(f"{total} phrases essayées")
print(f"MANQUÉES ou mal classées : {len(mal)}")
for fam, p, r in mal:
    print(f"  [{fam}] {p!r} -> {r}")
print(f"FAUX POSITIFS : {len(faux)}")
for p, r in faux:
    print(f"  {p!r} -> {r}")
sys.exit(1 if (mal or faux) else 0)
