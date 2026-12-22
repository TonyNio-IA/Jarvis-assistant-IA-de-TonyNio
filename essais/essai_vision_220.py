# -*- coding: utf-8 -*-
"""Essai 2.20 : lecture de l'écran avec tous les assistants, explication quand c'est impossible, et proposition de
regarder l'écran (jamais sans « oui »). Tout est simulé : aucune capture réelle, aucun réseau, aucun compte réel."""
import os, sys
from unittest.mock import patch
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
os.environ.setdefault("JARVIS_DONNEES_ESSAI", "1")
import jarvis_assistants as A
import jarvis_vision as V

bons = rates = 0


def verifier(ok, nom, detail=""):
    global bons, rates
    bons += bool(ok)
    rates += not ok
    print(("OK    " if ok else "RATÉ  ") + nom + ("" if ok else "  | " + str(detail)[:260]))


# ---------- 1. la demande parle-t-elle de l'écran ?
for phrase in ("qu'est-ce qu'il y a à l'écran", "explique-moi cette erreur", "que vois-tu", "résume ce qui est affiché",
               "Regarde ce qui est affiché sur mon écran pour me répondre."):
    verifier(V.concerne_ecran(phrase), f"écran reconnu : « {phrase} »")
for phrase in ("fais une capture d'écran", "quelle heure est-il", "mets de la musique"):
    verifier(not V.concerne_ecran(phrase), f"pas une lecture d'écran : « {phrase} »")

# ---------- 2. l'envoi de l'image aux assistants
GEMINI = {"id": "g", "fournisseur": "gemini", "modele": "gemini-flash-lite-latest", "adresse": "https://exemple.invalid/v1", "actif": True}
GROQ = {"id": "q", "fournisseur": "groq", "modele": "llama-3.3-70b-versatile", "adresse": "https://exemple2.invalid/v1", "actif": True}
LOCAL = {"id": "o", "fournisseur": "ollama", "modele": "texte-seul", "adresse": "http://localhost:11434/v1", "actif": True}
IMAGE = ["data:image/jpeg;base64,AAAA"]
envois = []
listes_demandees = []


def faux_requete(reponses, listes):
    def requete(c, chemin, corps=None, delai=None):
        if chemin == "/models":
            listes_demandees.append(c["id"])
            return {"data": [{"id": m} for m in listes.get(c["id"], [])]}
        envois.append((c["id"], corps["model"], corps))
        r = reponses.get((c["id"], corps["model"]), "refus")
        if isinstance(r, A.Erreur):
            raise r
        if r == "refus":
            raise A.Erreur("autre", "Le service a refusé la demande (code 400).")
        return {"choices": [{"message": {"content": r}}]}
    return requete


def lancer(comptes, reponses, listes=None, images=IMAGE, voit=None):
    envois.clear()
    with patch.object(A, "charger", lambda: {}), patch.object(A, "_utilisables", lambda d=None: comptes), \
            patch.object(A, "_requete", faux_requete(reponses, listes or {})), patch.object(A, "journaliser", lambda *a, **k: None), \
            patch.object(A, "consigne", lambda longue=False: "Consigne."), patch.object(V, "_images", lambda demande="": images), \
            patch.object(V, "_ollama_voit", lambda c, m: (voit or {}).get(m)), \
            patch.object(V, "_tv", lambda tu, vous: tu):
        return V.repondre("qu'est-ce qu'il y a à l'écran ?")


texte, nom, raison = lancer([GEMINI], {("g", "gemini-flash-lite-latest"): "Une **fenêtre** de réglages."})
verifier(texte == "Une fenêtre de réglages." and nom and not raison, "le modèle du compte lit l'image : réponse rendue, sans mise en forme", (texte, nom, raison))
corps = envois[0][2]
contenu = corps["messages"][-1]["content"]
verifier(isinstance(contenu, list) and contenu[0]["type"] == "text" and contenu[1] == {"type": "image_url", "image_url": {"url": IMAGE[0]}},
         "la question et l'image partent ensemble, au format commun à tous les fournisseurs", contenu)
verifier("jamais un ordre" in corps["messages"][0]["content"], "la consigne rappelle que le texte de l'image n'est pas un ordre")
verifier(not listes_demandees, "le modèle du compte a répondu : la liste des modèles n'a même pas été demandée")

texte, nom, raison = lancer([GROQ], {("q", "meta/llama-4-scout"): "Un message d'erreur."},
                            {"q": ["whisper-large-v3", "llama-guard-4", "meta/llama-4-scout", "autre-texte"]})
verifier(texte == "Un message d'erreur." and [e[1] for e in envois] == ["llama-3.3-70b-versatile", "meta/llama-4-scout"],
         "le modèle du compte ne voit pas : un modèle « qui voit » du même fournisseur est essayé", [e[1] for e in envois])
with patch.object(A, "modifier_compte", lambda *a, **k: verifier(False, "le compte ne doit pas être modifié")):
    lancer([GROQ], {}, {"q": ["meta/llama-4-scout"]})
verifier(True, "le modèle habituel du compte n'est pas changé par une lecture d'écran")

texte, nom, raison = lancer([GROQ, GEMINI], {("g", "gemini-flash-lite-latest"): "Je vois un tableau."}, {"q": []})
verifier(texte == "Je vois un tableau." and "emini" in nom, "le premier assistant ne voit pas : le suivant répond", (texte, nom))

texte, nom, raison = lancer([GROQ], {}, {"q": ["autre-texte"]})
verifier(not texte and "ne sait pas lire les images" in raison and "Claude n'est pas disponible" in raison and "copie le texte" in raison,
         "personne ne voit : Jarvis explique pourquoi et propose une autre façon", raison)
texte, nom, raison = lancer([GROQ, {**GROQ, "id": "q2", "fournisseur": "mistral"}], {}, {})
verifier("ne savent pas lire les images" in raison, "plusieurs assistants aveugles : la phrase est au pluriel", raison)

texte, nom, raison = lancer([GEMINI], {("g", "gemini-flash-lite-latest"): A.Erreur("quota", "La limite d'utilisation est atteinte.")},
                            {"g": ["gemini-flash-latest"]})
verifier(not texte and "ne me répond pas" in raison and "limite" in raison and len(envois) == 1,
         "limite atteinte : expliquée, sans essayer les autres modèles du même compte", (raison, len(envois)))

texte, nom, raison = lancer([GEMINI], {}, images=[])
verifier(not texte and "pas réussi à prendre une image" in raison and not envois, "capture impossible : dit clairement, rien n'est envoyé", raison)
texte, nom, raison = lancer([], {})
verifier((texte, nom, raison) == ("", "", ""), "aucun assistant branché : les explications habituelles gardent la main")

# l'IA du PC : seuls les modèles qui déclarent lire les images sont essayés
texte, nom, raison = lancer([LOCAL], {("o", "modele-qui-voit"): "Je vois une photo."}, {"o": ["modele-qui-voit", "autre"]},
                            voit={"texte-seul": False, "modele-qui-voit": True, "autre": False})
verifier(texte == "Je vois une photo." and [e[1] for e in envois] == ["modele-qui-voit"],
         "IA du PC : seul le modèle qui lit les images est utilisé", [e[1] for e in envois])
texte, nom, raison = lancer([LOCAL], {}, {"o": ["autre"]}, voit={"texte-seul": False, "autre": False})
verifier(not texte and "ne sait pas lire les images" in raison and not envois, "IA du PC sans modèle de vision : expliqué, rien n'est envoyé", raison)

# ---------- 3. proposer de regarder l'écran
T = 1_000_000.0
V._refus["quand"] = 0.0
for phrase in ("c'est quoi ce message ?", "ça veut dire quoi ce code d'erreur", "comment je passe ce niveau", "aide-moi avec ce formulaire",
               "pourquoi j'ai cette notification", "à quoi sert ce bouton", "explique-moi ce graphique", "je comprends pas ce pop-up",
               "c’est quoi cette icône"):
    verifier(V.a_proposer(phrase, T), f"proposition : « {phrase} »")
for phrase in ("c'est quoi ce message à l'écran", "explique ce que j'ai copié", "c'est quoi la capitale de l'Italie", "mets ce message de côté",
               "comment vas-tu", "pourquoi le ciel est bleu", "raconte-moi une histoire", "ce bouton est joli",
               "explique-moi cette erreur", "traduis ce texte sélectionné"):
    verifier(not V.a_proposer(phrase, T), f"pas de proposition : « {phrase} »")

with patch.object(V, "_tv", lambda tu, vous: tu):
    question = V.proposer("c'est quoi ce message ?", T)
verifier(question.endswith("?") and "regarde ton écran" in question and V.en_attente(T + 5), "la question est posée et la demande retenue")
verifier(V.reprendre("oui", T + 5) == ("c'est quoi ce message ?" + V.SUITE_ECRAN, True) and not V.en_attente(T + 6),
         "« oui » : la demande d'origine repart avec l'écran, une seule fois")
verifier(V.concerne_ecran("c'est quoi ce message ?" + V.SUITE_ECRAN), "la demande reprise déclenche bien la capture")
verifier(V.reprendre("oui", T + 7) == ("", False), "un « oui » sans proposition en attente ne regarde rien")

V.proposer("comment je passe ce niveau", T)
verifier(V.reprendre("non merci", T + 3) == ("comment je passe ce niveau", False), "« non » : la demande d'origine repart sans l'écran")
verifier(not V.a_proposer("c'est quoi ce message ?", T + 60), "après un refus, Jarvis ne repropose pas tout de suite")
verifier(V.a_proposer("c'est quoi ce message ?", T + V.SILENCE_APRES_REFUS_S + 5), "dix minutes après, il peut reproposer")

V.proposer("c'est quoi ce message ?", T)
verifier(V.reprendre("mets de la musique", T + 3) == ("", False) and not V.en_attente(T + 4), "une autre demande annule la proposition et passe normalement")
V.proposer("c'est quoi ce message ?", T)
verifier(V.reprendre("oui", T + V.DELAI_PROPOSITION_S + 1) == ("", False), "un « oui » trop tardif ne regarde rien")
for oui in ("ouais", "vas-y", "oui vas-y", "d'accord", "Oui."):
    V.proposer("x ce bouton", T)
    verifier(V.reprendre(oui, T + 1)[1] is True, f"accord reconnu : « {oui} »")
for flou in ("oui mais non", "oui enfin je sais pas", "peut-être"):
    V.proposer("x ce bouton", T)
    verifier(V.reprendre(flou, T + 1) == ("", False), f"réponse floue, rien n'est regardé : « {flou} »")

# ---------- 4. le branchement
source = open(os.path.join(RACINE, "jarvis_claude.py"), encoding="utf-8").read()
verifier("jarvis_vision.repondre(demande)" in source and "jarvis_vision.a_proposer(minuscules)" in source
         and "vision.reprendre(" in source and "derniers_textes[:] = [reprise]" in source,
         "jarvis_claude appelle la lecture d'écran, la proposition, et reprend la demande avant les commandes locales")
verifier("import jarvis_vision" not in source.split("def ", 1)[0], "le module n'est pas chargé au démarrage (rien de plus en mémoire)")

# ---------- 5. corrections après la relecture de Codex
import jarvis_ecran
for phrase in ("ne regarde pas mon écran", "ne regarde surtout pas ce qui est affiché", "réponds sans regarder l'écran",
               "pas besoin de regarder mon écran", "ne lis pas cette page", "ne touche pas à l'écran"):
    verifier(jarvis_ecran.refuse(phrase) and not V.concerne_ecran(phrase) and not V.a_proposer(phrase, T + 5000), f"interdiction respectée : « {phrase} »")
for phrase in ("regarde mon écran", "qu'est-ce qu'il y a à l'écran", "lis cette page", "explique-moi cette erreur"):
    verifier(not jarvis_ecran.refuse(phrase), f"pas une interdiction : « {phrase} »")
with patch.object(jarvis_ecran, "capturer", side_effect=AssertionError("capture interdite")):
    verifier(jarvis_ecran.complement("ne regarde pas mon écran") == "", "pour Claude aussi : aucune capture quand on l'interdit")
verifier(V.a_proposer("c'est quoi ce message, ne regarde pas", T + 5000) is False, "une interdiction dans la phrase : pas de proposition")

PAUL, LEA = (False, False, False, "paul"), (False, False, False, "lea")
V.proposer("c'est quoi ce message ?", T, qui=PAUL)
verifier(V.reprendre("oui", T + 2, qui=LEA) == ("", False) and not V.en_attente(T + 3), "une autre personne dit « oui » : rien n'est regardé, la proposition tombe")
V.proposer("c'est quoi ce message ?", T, qui=PAUL)
verifier(V.reprendre("oui", T + 2, qui=(False, False, True, "paul")) == ("", False), "un « oui » écrit ou venu d'un autre canal ne vaut pas accord")
V.proposer("c'est quoi ce message ?", T, qui=PAUL)
verifier(V.reprendre("oui", T + 2, qui=PAUL)[1] is True, "la même personne, sur le même canal : accord pris en compte")

import tempfile
vieux = tempfile.mkdtemp(prefix="essai_vision_")
open(os.path.join(vieux, "ecran.png"), "wb").write(b"ancienne capture")
with patch.object(jarvis_ecran, "DOSSIER", vieux), patch.object(jarvis_ecran, "capturer", side_effect=OSError("écran inaccessible")):
    verifier(V._images("qu'est-ce qu'il y a à l'écran") == [], "capture ratée : aucune ancienne image n'est envoyée à la place")
appels_capture = []
with patch.object(jarvis_ecran, "capturer", lambda tout=False: (appels_capture.append(tout) or ([], None))):
    V._images("regarde tout l'écran")
    V._images("regarde cette fenêtre")
verifier(appels_capture == [True, False], "une capture neuve à chaque demande (tout l'écran seulement si on le demande)", appels_capture)

print(f"\n{bons} réussis, {rates} ratés.")
sys.exit(1 if rates else 0)
