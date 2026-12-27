# -*- coding: utf-8 -*-
"""Essai 2.20 : la recherche des réglages (la loupe) trouve TOUS les réglages. Demande de TonyNio (22/12/2026) :
« Discord » ne ramenait rien ; un réglage ajouté plus tard ne doit plus pouvoir être oublié.
Aucune fenêtre. Les imports utilisent uniquement un dossier de données provisoire."""
import ast, os, re, sys, tempfile
_dossier_recherche = tempfile.TemporaryDirectory(prefix="recherche_reglages_220_")
os.environ.update(JARVIS_DONNEES_ESSAI=_dossier_recherche.name, JARVIS_ESSAI_DONNEES_VIERGES="1")
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
import jarvis_reglages_ui as U

bons = rates = 0


def verifier(ok, nom, detail=""):
    global bons, rates
    bons += bool(ok)
    rates += not ok
    print(("OK    " if ok else "RATÉ  ") + nom + ("" if ok else "  | " + str(detail)[:260]))


# les pages qui existent vraiment : la liste GROUPES du code de la fenêtre
source = open(os.path.join(RACINE, "jarvis_reglages_ui.py"), encoding="utf-8").read()
m = re.search(r"\n    GROUPES = (\[.*?\]\n)", source, re.S)
GROUPES = ast.literal_eval(m.group(1)) if m else []
PAGES = {sous for _cat, subs in GROUPES for sous in subs}
verifier(len(PAGES) >= 15, "la liste des pages des réglages est lue dans le code", PAGES)
index = list(U.index_des_reglages(GROUPES))
verifier(len(index) > 150, "l'index de la recherche est rempli", len(index))


def pages_pour(requete):
    return [sous for _texte, sous in U.chercher_reglages(requete, index)]


# 1. aucune section oubliée : chaque section("…") du code des pages est rangée dans une page et se retrouve par la loupe
sections = U.sections_du_code()
verifier(len(sections) >= 45, "les titres de sections sont lus dans le code des pages", len(sections))
orphelines = sorted({(t, " > ".join(p)) for t, p in sections if not any(f in U.FONCTION_PAGE for f in p)})
verifier(not orphelines, "chaque section appartient à une page connue (sinon : compléter FONCTION_PAGE dans jarvis_reglages_ui)",
         orphelines)
verifier(set(U.FONCTION_PAGE.values()) <= PAGES, "FONCTION_PAGE ne cite que des pages qui existent",
         set(U.FONCTION_PAGE.values()) - PAGES)
rangees = dict(U.sections_des_pages())
introuvables = [t for t, _p in sections if t in rangees and rangees[t] not in pages_pour(t)]
verifier(not introuvables, "chaque titre de section, tapé dans la loupe, ramène sa page", introuvables)

# 2. chaque réglage de la liste REGLAGES se retrouve par son libellé, et chaque mot-clé pointe vers une vraie page
perdus = [e[2] for e in U.REGLAGES if e[1] not in pages_pour(e[2])]
verifier(not perdus, "chaque réglage de la liste REGLAGES se retrouve par son libellé", perdus[:8])
verifier({sous for _t, sous in U.EXTRAS_RECHERCHE} <= PAGES, "les mots-clés pointent vers des pages qui existent",
         {sous for _t, sous in U.EXTRAS_RECHERCHE} - PAGES)
verifier({e[1] for e in U.REGLAGES} <= PAGES | {"Claude", "Réacteur"}, "les réglages pointent vers des pages qui existent",
         {e[1] for e in U.REGLAGES} - PAGES)

# 3. ce que les gens tapent vraiment (dont les réglages ajoutés après coup, absents de la recherche avant la 2.20)
ATTENDU = [("discord", "Assistance"), ("Discord", "Assistance"), ("relier mon compte", "Assistance"), ("relier mon discord", "Assistance"),
           ("relier mon pc", "Assistance"), ("telegram", "Comptes"), ("téléphone", "Comptes"), ("telephone", "Comptes"),
           ("home assistant", "Comptes"), ("domotique", "Comptes"), ("lumières", "Comptes"), ("agenda", "Comptes"),
           ("mail", "Comptes"), ("mails", "Comptes"), ("navigateur", "Comptes"), ("ollama", "Assistants"),
           ("ia locale", "Assistants"), ("gemini", "Assistants"), ("claude", "Assistants"), ("groq", "Assistants"),
           ("chatgpt", "Assistants"), ("mot d'appel", "Son"), ("micro", "Son"), ("couper le micro", "Son"), ("voix", "Son"),
           ("bips", "Son"), ("casque", "Son"), ("conversation", "Conversation vocale"), ("thème", "Apparence"),
           ("theme", "Apparence"), ("couleurs", "Apparence"), ("réacteur", "Apparence"), ("mode léger", "Système"),
           ("démarrage", "Système"), ("sauvegarde", "Système"), ("paramètres par défaut", "Système"), ("réinitialiser", "Système"),
           ("alertes", "Alertes"), ("météo", "Alertes"), ("automatismes", "Alertes"), ("mode enfant", "Profils"),
           ("profils", "Profils"), ("invité", "Profils"), ("historique", "Historique"), ("dernières demandes", "Historique"),
           ("santé", "Santé"), ("diagnostic", "Santé"), ("rapports", "Rapports"), ("rapport", "Rapports"),
           ("conditions d'utilisation", "Rapports"), ("vie privée", "Rapports"), ("confidentialité", "Rapports"),
           ("mes données", "Rapports"), ("enregistrements de voix", "Rapports"), ("mémoire", "Mémoire"), ("obsidian", "Mémoire"),
           ("mise à jour", "À propos"), ("mises à jour", "À propos"), ("désinstaller", "À propos"), ("désinstallation", "À propos"),
           ("version", "À propos"), ("créateur", "Assistance"), ("notifications", "Assistance"), ("don", "Soutenir Jarvis"),
           ("paypal", "Soutenir Jarvis"), ("commandes", "Aide"),
           # fautes de frappe et pluriels
           ("discrod", "Assistance"), ("dicord", "Assistance"), ("telegramme", "Comptes"), ("mirco", "Son"),
           ("themes", "Apparence"), ("sauvegardes", "Système"), ("notification", "Assistance")]
for requete, page in ATTENDU:
    trouvees = pages_pour(requete)
    verifier(page in trouvees, f"« {requete} » ramène la page {page}", trouvees[:6])
r = U.chercher_reglages("discord", index)
verifier(any("Relier mon Discord" in texte for texte, _s in r), "« discord » montre bien « Relier mon Discord »", r[:5])

# 4. pas de bruit
verifier(pages_pour("zzzqqxw") == [] and pages_pour("") == [] and pages_pour("   ") == [], "une recherche sans rapport ou vide ne ramène rien")
verifier(len(pages_pour("discord")) <= 12, "« discord » ne ramène pas toute la liste", len(pages_pour("discord")))
textes = [t for t, _s in U.chercher_reglages("micro", index)]
verifier(len(textes) == len(set(textes)), "aucun résultat en double")
verifier(U.correspond("le micro", "Micro, volume, voix") and not U.correspond("micro ordinateur quantique", "Micro, volume, voix"),
         "tous les mots utiles de la recherche doivent se retrouver")

print(f"\n{bons} réussis, {rates} ratés.")
sys.exit(1 if rates else 0)
