# -*- coding: utf-8 -*-
"""2.17 : diagnostic depuis un VRAI sous-processus (les outils d'association s'ouvrent dans leur propre fenêtre).
Un sous-processus ne connaît pas le mode invité de Jarvis : sans l'accord transmis au lancement, il ne charge même pas les
rapports, n'écrit rien et ne crée aucun fichier. Avec l'accord, le niveau relu sur le disque décide encore.
Le sous-processus est un fichier provisoire qui porte le nom de l'outil et n'appelle que jarvis_maison.diagnostic : aucune
télé, aucun réseau, aucune saisie, aucune fenêtre ; données et journal dans un dossier provisoire, effacé à la fin."""
import json, os, shutil, subprocess, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARQUE = "JARVIS_DIAGNOSTIC_ACCORD"
ok, dossiers = [], []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:400]})" if not cond else ""))


def sous_processus(marque, niveau, nom_outil="jarvis_associer_tele.py", complet=True, revoque=False):
    dossier = tempfile.mkdtemp(prefix="essai_diag_sp_")
    dossiers.append(dossier)
    donnees = os.path.join(dossier, "donnees")
    os.makedirs(donnees)
    journal = os.path.join(dossier, "journal.jsonl")
    # préférences fictives déjà présentes : rien n'est copié depuis les vraies, et le mode enfant est éteint
    with open(os.path.join(donnees, "rapports.json"), "w", encoding="utf-8") as f:
        json.dump({"niveau": niveau, "id": "0" * 32, "choisi_le": 1.0, "bascule_165": True, "bascule_175": True,
                   "bascule_176": True, "compteur": True, "testeur": False, "premier_lancement": 1.0} if complet else
                  {"niveau": niveau}, f)                     # incomplet : le chargement normal le compléterait
    with open(os.path.join(donnees, "enfant.json"), "w", encoding="utf-8") as f:
        json.dump({"actif": False}, f)
    lire = lambda: open(os.path.join(donnees, "rapports.json"), "rb").read()
    env = dict(os.environ, JARVIS_DONNEES_ESSAI=donnees, JARVIS_JOURNAL_ESSAI=journal, JARVIS_STYLE_ESSAI="naturel",
               PYTHONIOENCODING="utf-8")
    env.pop(MARQUE, None)
    if complet:
        # Comme chez un utilisateur : Jarvis lui-même a déjà chargé (et complété) ses préférences avant d'ouvrir l'outil.
        principal = os.path.join(dossier, "jarvis_principal_fictif.py")
        with open(principal, "w", encoding="utf-8") as f:
            f.write(f"import sys\nsys.path.insert(0, {RACINE!r})\nimport jarvis_rapports\njarvis_rapports.niveau()\n")
        subprocess.run([sys.executable, "-X", "utf8", "-B", principal], env=env, capture_output=True, timeout=180, cwd=dossier)
    avant = (sorted(os.listdir(donnees)), lire())
    outil = os.path.join(dossier, nom_outil)
    with open(outil, "w", encoding="utf-8") as f:
        f.write("import sys, os, json\n"
                f"sys.path.insert(0, {RACINE!r})\n"
                "import jarvis_maison\n"
                "for code in ('tv_code', 'tv_injoignable', 'mot libre'):\n"
                "    jarvis_maison.diagnostic('association', code)\n"
                "jarvis_maison.diagnostic('maison', 'erreur')\n"
                "print(json.dumps({'autonome': jarvis_maison._outil_autonome(), 'rapports': 'jarvis_rapports' in sys.modules}))\n")
    env["JARVIS_DIAGNOSTIC_SESSION"] = outil + ".absent" if revoque else outil
    if marque:
        env[MARQUE] = marque
    sortie = subprocess.run([sys.executable, "-X", "utf8", "-B", outil], env=env, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=180, cwd=dossier)
    try:
        bilan = json.loads(sortie.stdout.strip().splitlines()[-1])
    except Exception:
        bilan = {"erreur": (sortie.stdout + sortie.stderr)[-600:]}
    lignes = []
    if os.path.exists(journal):
        with open(journal, encoding="utf-8") as f:
            lignes = [json.loads(x) for x in f if x.strip()]
    return bilan, lignes, avant, (sorted(os.listdir(donnees)), lire())


try:
    bilan, lignes, avant, apres = sous_processus(None, "complet")
    verifier(bilan == {"autonome": True, "rapports": False} and not lignes and avant == apres,
             "sans accord transmis (même si le niveau est « complet ») : rapports jamais chargés, rien noté, rien créé",
             f"{bilan} {lignes} {apres}")
    bilan, lignes, avant, apres = sous_processus("oui", "complet")
    verifier(bilan == {"autonome": True, "rapports": False} and not lignes, "marque d'accord inexacte : rien", f"{bilan} {lignes}")
    bilan, lignes, avant, apres = sous_processus("complet", "technique")
    verifier(bilan == {"autonome": True, "rapports": False} and not lignes and avant[1] == apres[1],
             "accord transmis mais niveau « technique » sur le disque : rapports jamais chargés, rien noté, préférences intactes", f"{bilan} {lignes}")
    bilan, lignes, avant, apres = sous_processus("complet", "aucun")
    verifier(bilan.get("rapports") is False and not lignes and avant[1] == apres[1],
             "accord transmis mais rapports refusés sur le disque : rien, préférences intactes", f"{bilan} {lignes}")
    for niveau in ("technique", "aucun", None):
        bilan, lignes, avant, apres = sous_processus("complet", niveau, complet=False)
        verifier(bilan.get("rapports") is False and not lignes and avant[1] == apres[1],
                 f"préférences incomplètes (niveau {niveau}) : l'outil ne les complète pas et ne note rien", f"{bilan} {lignes} {apres}")
    bilan, lignes, avant, apres = sous_processus("complet", "complet", revoque=True)
    verifier(not lignes and bilan.get("rapports") is False, "session révoquée pendant l’association")
    for outil in ("jarvis_associer_tele.py", "jarvis_associer_appletv.py", "jarvis_maison.py"):
        bilan, lignes, avant, apres = sous_processus("complet", "complet", outil)
        diag = [x for x in lignes if x.get("genre") == "diagnostic"]
        verifier(bilan.get("autonome") is True and [(x.get("famille"), x.get("code")) for x in diag]
                 == [("association", "tv_code"), ("association", "tv_injoignable"), ("maison", "erreur")],
                 f"{outil} : accord transmis et niveau « complet » : codes connus notés, mot libre écarté", f"{bilan} {lignes}")
        textes = {k: v for x in diag for k, v in x.items() if isinstance(v, str) and k not in ("genre", "famille", "code", "version")}
        verifier(not textes and len(lignes) == len(diag) and avant[1] == apres[1],
                 f"{outil} : aucune autre ligne, aucun texte libre, préférences intactes", f"{textes} {lignes} {apres[0]}")
    bilan, lignes, avant, apres = sous_processus("complet", "complet", "autre_outil.py")
    verifier(bilan.get("autonome") is False, "un autre programme n'est pas pris pour un outil d'association", bilan)
finally:
    for dossier in dossiers:
        shutil.rmtree(dossier, ignore_errors=True)
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
