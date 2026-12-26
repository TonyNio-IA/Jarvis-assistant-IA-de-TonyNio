# -*- coding: utf-8 -*-
"""2.17 (confidentialité des rapports) : aucun identifiant de session d'assistant ni JSON brut ne part dans un rapport.
1. À la source : une réponse en erreur de Claude n'est plus journalisée telle quelle (elle portait session_id, uuid…).
2. À l'export : les lignes des ANCIENS journaux (écrites avant la 2.17) sont filtrées.
Données entièrement fictives ; bac à sable (journal et rapports dans le dossier provisoire). Constat de Codex."""
import contextlib, io, json, os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
    import jarvis_claude as j
    import jarvis_config
    import jarvis_rapports as jr
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

SESSION = "0a1b2c3d-1111-2222-3333-444455556666"          # fictif
UUID = "9f8e7d6c-aaaa-bbbb-cccc-ddddeeeeffff"             # fictif
BRUT = {"type": "result", "subtype": "error_during_execution", "is_error": True, "session_id": SESSION, "uuid": UUID,
        "total_cost_usd": 0.0421, "result": f"Limite atteinte pour la requête req_011AbCdEfGhIjK (session {SESSION})",
        "usage": {"input_tokens": 1234}}
LIGNE_BRUTE = json.dumps(BRUT, ensure_ascii=False)
SECRETS = (SESSION, UUID, "req_011AbCdEfGhIjK", "total_cost_usd", "input_tokens", "session_id")

# 1. à la source
r = j._erreur_claude_sans_identifiant(BRUT)
verifier(not any(s in r for s in SECRETS), "résumé d'erreur de Claude : aucun identifiant, aucun champ brut", r)
verifier("error_during_execution" in r and "Limite atteinte" in r, "résumé d'erreur : la nature et le message restent lisibles", r)
verifier(j._erreur_claude_sans_identifiant({}) and j._erreur_claude_sans_identifiant({"result": None, "subtype": 3}),
         "résumé d'erreur : jamais d'exception sur une réponse incomplète")
verifier(j._erreur_claude_sans_identifiant("pas un dictionnaire") == "détail illisible", "résumé d'erreur : entrée inattendue")
source = open(j.__file__, encoding="utf-8").read()
verifier('print("Claude (erreur) :", ligne' not in source and "sortie[:500])" not in source,
         "jarvis_claude ne journalise plus de ligne ni de sortie JSON brute (conversation, appel ponctuel, mission)")
s = j._sortie_sans_identifiant(f"Error: session_id={SESSION} introuvable ; uuid: {UUID}\n suite " + "x" * 900)
verifier(not any(x in s for x in SECRETS[:3]) and len(s) <= 300 and "introuvable" in s, "sortie illisible : début seulement, sans identifiant", s)

# 2. à l'export : anciens journaux
ANCIENNES = [f"12:01:02 Claude (erreur) : {LIGNE_BRUTE[:500]}",
             f'12:01:03 reprise de la session session_id={SESSION}',
             f"12:01:08 Claude (mission, erreur) : {LIGNE_BRUTE[:500]}",
             f"12:01:04 relais : {{\\\"session_id\\\": \\\"{SESSION}\\\"}}",
             f"12:01:05 conversation {UUID} fermée",
             "12:01:06 Commande instantanée : J'ouvre Chrome.",
             "12:01:07 Mise à jour : version 2.16 installée"]
for l in ANCIENNES[:5]:
    n = jr.sans_identifiants(l)
    verifier(not any(s in n for s in SECRETS[:3]) and n.startswith("12:01"), "ancienne ligne filtrée", n)
verifier(all(jr.sans_identifiants(l) == l for l in ANCIENNES[5:]), "les lignes ordinaires ne changent pas")
verifier(not any(s in jr.anonymiser(ANCIENNES[0], 600) for s in SECRETS), "anonymiser() filtre aussi", jr.anonymiser(ANCIENNES[0], 600))

journal = jarvis_config.chemin("jarvis.log")
verifier(os.path.abspath(journal).lower().startswith(os.path.abspath(tempfile.gettempdir()).lower()), "journal fictif dans le dossier provisoire", journal)
with open(journal, "w", encoding="utf-8") as f:
    f.write("\n".join(ANCIENNES) + "\n")
# 2.23 (n° 221) : les conversations ne sont jointes que d'un journal où les lignes d'enfant et d'invité sont repérées
import jarvis_config, jarvis_prive
_log = jarvis_config.chemin("jarvis.log"); _texte = open(_log, encoding="utf-8").read()
open(_log, "w", encoding="utf-8").write(jarvis_prive.DEBUT_223 + "\n" + _texte)
jr.niveau = lambda: "complet"                      # (en « Technique », ces lignes de conversation ne sont plus jointes du tout)
lues = jr._dernieres_lignes_log(50)
verifier(len(lues) == len(ANCIENNES) + 1 and not any(s in " ".join(lues) for s in SECRETS), "_dernieres_lignes_log : rien ne passe", lues)
pour_rapport = jr.journal_pour_rapport(50)
verifier(not any(s in " ".join(pour_rapport) for s in SECRETS), "journal_pour_rapport : rien ne passe", pour_rapport)
verifier(any("J'ouvre Chrome" in l for l in pour_rapport), "journal_pour_rapport : les lignes utiles restent")
# même si le lecteur du journal ne filtrait pas (sonde de Codex), journal_pour_rapport filtre
vrai = jr._dernieres_lignes_log
jr._dernieres_lignes_log = lambda n=80: list(ANCIENNES)
verifier(not any(s in " ".join(jr.journal_pour_rapport()) for s in SECRETS), "journal_pour_rapport filtre même un journal non nettoyé")
jr._dernieres_lignes_log = vrai
# 3. le rapport complet construit sur ce journal fictif
try:
    with contextlib.redirect_stdout(io.StringIO()):
        rapport = json.dumps(jr.construire_rapport(), ensure_ascii=False, default=str)
    verifier(not any(s in rapport for s in SECRETS[:3]) and "session_id" not in rapport, "rapport construit : aucun identifiant de session")
except Exception as erreur:
    verifier(False, "rapport construit sans erreur", repr(erreur))
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
