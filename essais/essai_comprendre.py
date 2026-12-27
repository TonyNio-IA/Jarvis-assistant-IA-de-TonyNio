# -*- coding: utf-8 -*-
"""Compréhension élargie (jarvis_comprendre) : les phrases restées sans réponse chez des utilisateurs sans Claude,
et celles qu'on peut prévoir, doivent être traitées par Jarvis seul. Tout passe par le bac à sable : rien ne se fait sur
le PC. Vérifie aussi qu'avec Claude, la conversation (« oui », « non »...) part toujours à Claude."""
import json, os, subprocess, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, RACINE)

# (phrase, morceau attendu dans la réponse, ou dans les actions bloquées)
ATTENDU = [
    ("un plus un ça fait quoi", "2"), ("A plus un, ça fait quoi ?", "2"), ("c'est un plus un", "2"),
    ("combien font 7 et 5", "12"), ("trois au carré", "9"), ("douze moins quatre ça fait combien", "8"),
    ("jan a 3 pommes et annana a manger 2 pommes combien il reste", "1"),
    ("marie a 5 bonbons elle en donne 2 combien lui en reste-t-il", "3"),
    ("j'ai 10 euros et j'achète un truc à 3 euros combien il me reste", "7 euros"),
    ("ouvre une you tube", "youtube.com"), ("Vra YouTube !", "youtube.com"), ("ouvre youtube", "youtube.com"),
    ("je voudrais que tu ouvres youtu be sur la chaîne de jardin facile", "jardin"),
    ("Je voudrais que tu ouvre YouTube sur la chaîne de Cuisine Maison", "cuisine"),
    ("Ouvre le navigateur sur Google.", "Chrome|Edge|Firefox|Brave|Opera"), ("sur cette page microsoft edge je voudrais que tu entre sur google", "Chrome|Edge|Firefox|Brave|Opera"),
    ("envoie le navigateur", "Chrome|Edge|Firefox|Brave|Opera"), ("Ouvre les dossiers.", "explorateur"), ("ouvre les dossiervdu bureau", "bureau"),
    ("ferme toi", "veille"), ("éteint toi", "veille"), ("ferme", "Que "), ("Jarvis réveil toi", "Je suis là"),
    ("Jarvis, au revoir.", "Au revoir"), ("jarvis revoir", "Au revoir"),
    ("chante la chanson vérité", "youtube.com"), ("chante-moi une chanson", "chanter"),
    ("Essayez de copier ma voix.", "apprendre"),
    ("je voudrais relier mon compte hotmail de à toi", "mail"),
    ("jarvis je veux que je me vois je me vouvoie", "vouvoie"),
    ("tu peux me tutoyer", "tutoie"),
    ("je suis né le 3 mars 1990", "36 ans"), ("je suis né quand", "3 mars 1990"),
    ("ollama a presque fini son installation", "Ollama"), ("as tu deep seek sur toi", "Gemini"),
    ("jarvis est-ce", "fin de ta phrase"), ("non", "D'accord"),
    ("c'est quoi ton nom", "Jarvis"), ("t'es nul", "signaler un problème"), ("tu comprends rien", "mon mieux"),
    ("raconte-moi une histoire", "blague"), ("j'ai faim", "recette"), ("je suis fatigué", "pause"),
    ("il fait froid", "météo"), ("tu sers à quoi", "heure"), ("aide-moi", "heure"),
    ("comment on dit bonjour en anglais", "translate.google"), ("mets la musique plus fort", "Volume"),
]
# avec ces phrases, la réponse ne doit PAS être un calcul ou une autre commande inventée
JAMAIS = [("qu'est-ce que ça fait", "Ça fait"), ("ouvre le dossier photos de vacances", "explorateur"),
          ("ça fait longtemps", "Ça fait")]

# en dernier : « répète après moi », puis la phrase à répéter
PERROQUET = [("réplique ce que je vais dire", "répéter"), ("les chats dorment beaucoup", "les chats dorment beaucoup")]
BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + detail) if detail and not cond else "")


entree = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
entree.write("tutoie-moi\n" + "\n".join(p for p, _ in ATTENDU + JAMAIS + PERROQUET))
entree.close()
sortie = entree.name + ".json"
subprocess.run([sys.executable, os.path.join(ICI, "bac_a_sable.py"), entree.name, sortie], capture_output=True, timeout=900)
res = {r["phrase"]: r for r in json.load(open(sortie, encoding="utf-8"))}
os.remove(entree.name)
os.remove(sortie)
print("1. Traitées par Jarvis seul, sans Claude")
for phrase, attendu in ATTENDU:
    r = res.get(phrase) or {}
    tout = str(r.get("reponse") or "") + " " + " ".join(map(str, r.get("actions") or []))
    verifier(phrase, bool(r.get("traitee")) and any(a.lower() in tout.lower() for a in attendu.split("|")), tout[:120])
for phrase, attendu in PERROQUET:
    r = res.get(phrase) or {}
    verifier("répète après moi : " + phrase, attendu.lower() in str(r.get("reponse") or "").lower(), str(r.get("reponse")))
print("2. Pas de fausse commande")
for phrase, interdit in JAMAIS:
    r = res.get(phrase) or {}
    tout = str(r.get("reponse") or "") + " " + " ".join(map(str, r.get("actions") or []))
    verifier(phrase, interdit.lower() not in tout.lower(), tout[:120])

print("3. Avec Claude : la conversation part toujours à Claude")
# Les imports du processus principal peuvent écrire un repère de compte.
_profil = tempfile.TemporaryDirectory(prefix="comprendre_224_")
os.environ.update(JARVIS_DONNEES_ESSAI=_profil.name, JARVIS_ESSAI_DONNEES_VIERGES="1")
import jarvis_comprendre as jc
import jarvis_commandes as c
jc._sans_aide = lambda: False
# 2.17 : ce contrôle tourne hors du sous-processus isolé ; sans mémoire fictive, il lisait la mémoire du poste et ratait
# « je suis né quand » dès qu'une date de naissance y était retenue (piste de Codex, vérifiée sur deux mémoires fictives)
import jarvis_memoire
jarvis_memoire.faits = lambda *a, **k: []
for phrase in ("non", "oui", "as tu deep seek sur toi", "t'es nul", "j'ai faim", "jarvis est-ce", "raconte-moi une histoire",
               "comment on dit bonjour en anglais", "je suis né quand"):
    verifier(f"« {phrase} » laissé à Claude", jc.repondre([phrase], c._propre, None) is None)
jarvis_memoire.faits = lambda *a, **k: ["Ma date de naissance : le 3 mars 1990"]
verifier("« je suis né quand » avec une date retenue (fictive) : Jarvis répond lui-même, même avec Claude",
         "3 mars 1990" in str(jc.repondre(["je suis né quand"], c._propre, None)))
jarvis_memoire.faits = lambda *a, **k: []
print("4. Normalisation sans effet sur les phrases ordinaires")
for phrase in ("quel temps fait-il", "mets de la musique", "ouvre chrome", "rappelle-moi d'appeler maman dans 10 minutes",
               "qu'est-ce que ça fait", "combien de jours avant noël", "cherche des recettes de crêpes"):
    verifier(f"« {phrase} » inchangée", jc.normaliser(phrase) == phrase, jc.normaliser(phrase))

print(f"\n{len(BONS)} réussis, {len(RATES)} ratés.")
if RATES:
    print("Ratés :", ", ".join(RATES))
sys.stdout.flush()
os._exit(1 if RATES else 0)
