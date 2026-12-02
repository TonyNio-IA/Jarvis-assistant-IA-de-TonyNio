# -*- coding: utf-8 -*-
"""1.86 : guide de l'IA locale (toutes les situations) et IA locale dans les rapports. Rien n'est téléchargé : un
dossier provisoire sert de dossier de Jarvis (bac à sable)."""
import os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
D = tempfile.mkdtemp(prefix="jarvis-guide-ia-locale-")
import jarvis_config
jarvis_config.DOSSIER = D
_chemin = jarvis_config.chemin
jarvis_config.chemin = lambda *noms: os.path.join(D, *noms)
import jarvis_assistants as A
A.FICHIER = os.path.join(D, "assistants.json") if hasattr(A, "FICHIER") else None
import jarvis_guide_ia_locale as G
bons, rates = [], []


def verif(nom, cond, detail=""):
    (bons if cond else rates).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)[:250]) if detail and not cond else "")


PC_JEU = {"processeur": "AMD Ryzen 7 7800X3D 8-Core Processor", "memoire_go": 32, "fils_de_calcul": 16,
          "cartes_graphiques": [{"nom": "NVIDIA GeForce RTX 4070", "memoire_go": 12}]}
PORTABLE = {"processeur": "AMD Ryzen 5 3500U with Radeon Vega Mobile Gfx", "memoire_go": 30, "fils_de_calcul": 8,
            "cartes_graphiques": [{"nom": "AMD Radeon(TM) Vega 8 Graphics", "memoire_go": 2}]}
CELERON = {"processeur": "Intel(R) Celeron(R) J4115 CPU @ 1.80GHz", "memoire_go": 8, "fils_de_calcul": 4,
           "cartes_graphiques": [{"nom": "Intel(R) UHD Graphics 600"}]}
PC_8GO = {"processeur": "Intel(R) Core(TM) i5-10400 CPU @ 2.90GHz", "memoire_go": 8, "fils_de_calcul": 12,
          "cartes_graphiques": [{"nom": "Intel(R) UHD Graphics 630"}]}

a = G.analyser(PC_JEU, libre_go=200, build=26100, existants=[])
verif("PC de jeu : possible", a["possible"])
verif("PC de jeu : conseil rapide parmi les grandes", a["conseil"] in ("qwen3.5:9b", "gemma4:12b"), a["conseil"])
verif("PC de jeu : au moins 8 IA proposées", sum(p["possible"] for p in a["propositions"]) >= 8)
a = G.analyser(PORTABLE, libre_go=300, build=26100, existants=[])
verif("portable économe : possible", a["possible"])
verif("portable économe : pas de grosse IA", not any(p["possible"] for p in a["propositions"] if p["taille"] > 4))
verif("portable économe : conseil léger", a["conseil"] == "gemma3:1b", a["conseil"])
a = G.analyser(CELERON, libre_go=60, build=26100, existants=[])
verif("Celeron : pas assez puissant", not a["possible"] and a["conseil"] is None)
verif("Celeron : message rouge prévu", "pas assez puissant" in G.texte_pc(a))
a = G.analyser(PC_8GO, libre_go=60, build=26100, existants=[])
verif("8 Go : seules les petites", all(p["taille"] <= 2.6 for p in a["propositions"] if p["possible"]),
      [p["id"] for p in a["propositions"] if p["possible"]])
a = G.analyser(PC_JEU, libre_go=5, build=26100, existants=[])
verif("disque presque plein : possible mais rien de choisissable", a["possible"] and not any(p["possible"] for p in a["propositions"]))
verif("disque plein : la raison est dite", any("Pas assez de place" in G.texte_proposition(p, None) for p in a["propositions"]))
# IA déjà présentes (Ollama avec un modèle quelconque, LM Studio)
ex = [{"id": "existant:http://localhost:11434/v1|mistral:latest", "nom": "mistral:latest (déjà dans Ollama)",
       "programme": "Ollama", "adresse": "http://localhost:11434/v1", "modele": "mistral:latest", "taille": 4.1},
      {"id": "existant:http://localhost:1234/v1|qwen2.5-7b-instruct", "nom": "qwen2.5-7b-instruct (déjà dans LM Studio)",
       "programme": "LM Studio", "adresse": "http://localhost:1234/v1", "modele": "qwen2.5-7b-instruct", "taille": 0}]
g = G.Guide(G.analyser(PORTABLE, libre_go=300, build=26100, existants=ex))
for _ in range(3):
    g.suivant()
verif("le guide arrive sur l'analyse du PC", g.page == "pc")
g.suivant()
verif("une IA déjà présente est choisie d'office", g.page == "choix" and g.choix == ex[0]["id"], g.choix)
verif("on peut avancer avec une IA déjà présente", g.peut_avancer())
g.choix = "autre"
g.autre_modele = "deepseek-r1:8b"
verif("autre modèle par son nom : accepté", g.peut_avancer())
g.autre_modele = "pas un nom !"
verif("nom farfelu : refusé", not g.peut_avancer())
g.choix = "gemma4:12b"
verif("IA trop lourde : refusée", not g.peut_avancer())
verif("retour possible depuis le choix", g.retour() and g.page == "pc")
# relier : n'importe quel programme, et l'ancien réglage repris sans doublon
cid1 = G.relier("http://localhost:1234/v1", "qwen2.5-7b-instruct", "LM Studio")
cid2 = G.relier("http://localhost:1234/v1", "autre-modele", "LM Studio")
comptes = A.charger()["comptes"]
verif("même programme : un seul compte, modèle mis à jour", cid1 == cid2 and len(comptes) == 1 and comptes[0]["modele"] == "autre-modele",
      comptes)
ok, _m, ancien = A.ajouter_compte("autre", "cle-pour-essai-123", "llama3", "http://localhost:8080/v1", "mon serveur")
cid3 = G.relier("http://localhost:8080/v1", "llama3.2:3b", "LocalAI ou llama.cpp")
verif("ancien réglage « Autre service » sur ce PC : repris, pas en double", cid3 == ancien, (cid3, ancien))
import jarvis_rapports as R
verif("rapports : l'IA locale branchée autrement est vue comme « locale »", "locale" in R._assistants_branches(),
      R._assistants_branches())
import jarvis_claude as J
J._secours_dernier["nom"] = A.nom_affiche(A.compte(cid1))
verif("réponse de LM Studio notée « locale »", J._qui_a_repondu() == "locale", J._secours_dernier)
J._secours_dernier["nom"] = "Groq (gratuit, très rapide)"
verif("réponse de Groq notée « secours »", J._qui_a_repondu() == "secours")
J._secours_dernier["nom"] = "Google Gemini"
verif("réponse de Gemini notée « gemini »", J._qui_a_repondu() == "gemini")
print(f"\n{len(bons)} OK, {len(rates)} ECHEC")
sys.exit(1 if rates else 0)
