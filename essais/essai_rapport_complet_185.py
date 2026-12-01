# -*- coding: utf-8 -*-
"""1.85 : le rapport complet en dit plus (qui a répondu, temps, modes, réponse redite ou contestée, écran, réacteur, son,
Obsidian, réglages changés, état des mises à jour, 50 dernières lignes du journal). Rien de privé ne doit partir.
Fichiers de rapports provisoires : rien n'est envoyé, le vrai journal des rapports n'est pas touché."""
import json, os, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
D = tempfile.mkdtemp(prefix="rapport_complet_185_")
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(D, "journal.jsonl")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_rapports as R
R.FICHIER = os.path.join(D, "rapports.json")
R.JOURNAL = os.path.join(D, "journal.jsonl")
R._donnees = None
R._envoyer = lambda donnees: False                     # jamais d'envoi
json.dump({"niveau": "complet", "choisi_le": time.time() - 9999, "bascule_165": True, "bascule_175": True,
           "bascule_176": True}, open(R.FICHIER, "w", encoding="utf-8"))
R._donnees = None
BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)[:300]) if not cond else "")


verifier("niveau complet pour l'essai", R.niveau() == "complet", R.niveau())
import jarvis_commandes
jarvis_commandes.DERNIER_MODULE["nom"] = "musique_locale"
R.reponse("mets ma musique", "local", 0.42)
R.conversation("mets ma musique", "Je lance ta musique.", "local")
jarvis_commandes.DERNIER_MODULE["nom"] = ""
R.conversation("Ouvre mon dossier musique", "J'ai trouvé 3 résultats.", "local")
R.conversation("non c'est pas ça", "D'accord.", "local")
R.conversation("lis mes mails", "Mail de Marie : rendez-vous demain chez le dentiste", "local")
evs = [e for e in R._lire_journal() if e.get("genre") == "conversation"]
verifier("l'échange retient la partie de Jarvis qui a répondu", evs and evs[0].get("module") == "musique_locale", evs[:1])
verifier("l'échange retient le temps de réponse", evs and evs[0].get("duree_s") == 0.42, evs[:1])
verifier("le contenu d'un mail ne part jamais", all("dentiste" not in json.dumps(e, ensure_ascii=False) for e in evs), evs[-1:])

c = R.marquer_suites([{"t": 100, "demande": "ouvre mon dossier musique"}, {"t": 120, "demande": "ouvre mon dossier musique"},
                      {"t": 130, "demande": "non c'est pas ça"}, {"t": 500, "demande": "quelle heure est-il"}])
verifier("même demande redite : « redite »", c[0].get("suite") == "redite", c)
verifier("« non c'est pas ça » juste après : « contestee »", c[1].get("suite") == "contestee", c)
verifier("rien sinon", "suite" not in c[2] and "suite" not in c[3], c)

R._dernieres_lignes_log = lambda n=80: ["Demande : « quelle heure est-il »", "JARVIS : Il est 9 heures.",
                                        "Mail de Marie : le code de la porte est 1234", "Mon mot de passe est truc",
                                        "Mise à jour : GitHub ne répond pas"][-n:]
j = R.journal_pour_rapport(50)
verifier("journal : les lignes ordinaires sont jointes", "JARVIS : Il est 9 heures." in j, j)
verifier("journal : jamais une ligne de mail ni de mot de passe", not any("1234" in l or "truc" in l for l in j), j)

rapport, n = R.construire_rapport()
ctx = rapport.get("contexte", {})
verifier("contexte : l'écran (taille, échelle)", isinstance(ctx.get("ecran"), dict) and ctx["ecran"].get("largeur"), ctx.get("ecran"))
verifier("contexte : le réacteur et le mode léger", ctx.get("reacteur", {}).get("reacteur") in ("ancien", "holographique"), ctx.get("reacteur"))
verifier("contexte : le son choisi", "son" in ctx, ctx.get("son"))
verifier("contexte : Obsidian (sans contenu de notes)", "obsidian" in ctx and "installe" in ctx["obsidian"], ctx.get("obsidian"))
verifier("contexte : l'état des mises à jour", isinstance(ctx.get("mise_a_jour"), dict) and "testeur" in ctx["mise_a_jour"],
         ctx.get("mise_a_jour"))
verifier("rapport complet : les dernières lignes du journal", rapport.get("journal_fin") and len(rapport["journal_fin"]) <= 50,
         rapport.get("journal_fin"))
conv = rapport.get("conversations", [])
verifier("conversations : module et suite transmis", any(x.get("module") == "musique_locale" for x in conv)
         and any(x.get("suite") == "contestee" for x in conv), conv)
verifier("le rapport reste sous la limite du dépôt", len(json.dumps(rapport, ensure_ascii=False).encode("utf-8")) < 400 * 1024)

# niveau technique : ni journal, ni conversations ordinaires
R.regler("niveau", "technique")
rapport_t, _ = R.construire_rapport()
verifier("technique : pas de journal joint", "journal_fin" not in rapport_t)
verifier("technique : le contexte (rien de personnel) reste utile", "contexte" in rapport_t)
print(f"\n{len(BONS)} OK, {len(RATES)} raté(s)")
sys.exit(1 if RATES else 0)
