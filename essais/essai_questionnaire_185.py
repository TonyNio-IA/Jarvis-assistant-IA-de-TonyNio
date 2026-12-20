# -*- coding: utf-8 -*-
"""1.85 : le questionnaire « Trois petites questions » refait (questions simples, un exemple sous chacune, invitation à
développer une réponse trop courte). Rien n'est envoyé : la fenêtre n'est pas ouverte ici, seules les règles sont vérifiées."""
import os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
D = tempfile.mkdtemp(prefix="questionnaire_185_")
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(D, "journal.jsonl")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_rapports_ui as U
BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)) if not cond else "")


cles = [q[0] for q in U.QUESTIONS]
verifier("toujours les 3 mêmes clés (le Tchat et le Drive les lisent)", cles == ["aime", "gene", "manque"], cles)
verifier("chaque question a un exemple pour aider à développer", all(len(q) == 3 and len(q[2]) > 30 for q in U.QUESTIONS))
verifier("« dans Jarvis » dit clairement (réponse « l'informatique et l'impression 3D » le 01/12)",
         "dans Jarvis" in U.QUESTIONS[0][1])
verifier("questions courtes et simples", all(len(q[1].split()) <= 8 for q in U.QUESTIONS), [q[1] for q in U.QUESTIONS])
r = U.reponses_trop_courtes({"aime": "?", "gene": "connextion a chat gpt", "manque": "trop de chose"})
verifier("« ? » et « trop de chose » : invitation à en dire plus", r == ["aime", "manque"], r)
r = U.reponses_trop_courtes({"aime": "La météo le matin, très pratique", "gene": "", "manque": ""})
verifier("réponse développée ou vide : rien à redemander", r == [], r)
source = open(U.__file__, encoding="utf-8").read()
corps = source[source.index("def _questionnaire"):source.index("def commande(t)")]
verifier("l'invitation n'est faite qu'une fois (on peut envoyer tel quel)", 'deja_invite["oui"] = True' in corps)
verifier("les boutons sont posés en premier, en bas : visibles sur un petit écran",
         corps.index('bas.pack(side="bottom"') < corps.index("for cle, question, exemple in QUESTIONS"))
verifier("petit écran : les cases rétrécissent si tout ne tient pas", "z.configure(height=2)" in corps)
# nouveau questionnaire : reproposé une fois à tous après 30 nouveaux échanges, sauf à ceux qui ont dit « Non merci »
import json, time
import jarvis_rapports as R
R.FICHIER = os.path.join(D, "rapports.json")
base = {"niveau": "complet", "choisi_le": time.time() - 99999, "bascule_165": True, "bascule_175": True, "bascule_176": True,
        "premier_lancement": time.time() - 30 * 86400}
for ancien, attendu, nom in ((time.time(), True, "avait répondu à l'ancien"), ("fait", True, "avait répondu (« fait »)"),
                             (None, True, "n'avait pas encore répondu"), ("refusé", False, "avait dit « Non merci »")):
    json.dump(dict(base, questionnaire=ancien, demandes=40), open(R.FICHIER, "w", encoding="utf-8"))
    R._donnees = None
    verifier(f"{nom} : pas tout de suite (le compteur repart de zéro)", not R.questionnaire_a_proposer())
    for i in range(30):
        R.demande(f"phrase {i}")
        R.echange_termine()
        time.sleep(0.001)
    verifier(f"{nom} : {'proposé' if attendu else 'pas reproposé'} après 30 nouveaux échanges",
             R.questionnaire_a_proposer() is attendu, R._donnees)
    if attendu:
        R.regler("questionnaire", "fait")
        for i in range(20):
            R.demande(f"encore {i}")
            R.echange_termine()
        verifier(f"{nom} : une seule fois (plus rien après la réponse)", not R.questionnaire_a_proposer())
lu = json.load(open(R.FICHIER, encoding="utf-8"))
verifier("le nouveau questionnaire est noté dans le fichier", lu.get("questionnaire_version") == R.QUESTIONNAIRE_VERSION, lu)

print(f"\n{len(BONS)} OK, {len(RATES)} raté(s)")
sys.exit(1 if RATES else 0)
