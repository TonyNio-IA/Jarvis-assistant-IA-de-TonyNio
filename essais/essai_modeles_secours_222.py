# -*- coding: utf-8 -*-
"""2.22 (23/12/2026) : les modèles d'écoute ont une version figée, une empreinte contrôlée et une copie de secours.

Deux faux sites locaux (l'origine et la copie) et de faux fichiers : rien n'est pris sur Internet, aucun vrai modèle touché."""
import hashlib, http.server, os, shutil, sys, tempfile, threading
sys.stdout.reconfigure(encoding="utf-8")
PROVISOIRE = tempfile.mkdtemp(prefix="jarvis_s222_")
os.environ.setdefault("JARVIS_DONNEES_ESSAI", PROVISOIRE)
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(PROVISOIRE, "journal.jsonl")
os.environ["JARVIS_SANS_COFFRE"] = "1"
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
ok = ko = 0


def verifier(nom, cond):
    global ok, ko
    ok, ko = ok + bool(cond), ko + (not cond)
    print(("OK   " if cond else "RATÉ ") + nom)


import jarvis_modeles as M
import jarvis_parakeet as P

verifier("Whisper vise une version figée, jamais « main »", len(M.WHISPER_REVISION) == 40 and M.WHISPER_REVISION in M.WHISPER_ORIGINE and "/main/" not in M.WHISPER_ORIGINE)
verifier("chaque fichier de Whisper a une taille et une empreinte", all(n > 0 and len(h) == 64 for n, h in M.WHISPER.values()) and "model.bin" in M.WHISPER)
verifier("la copie de secours de Parakeet porte la même version", P.REVISION[:7] in P.SECOURS and P.SECOURS.startswith("https://github.com/") and "{fichier}" in P.SECOURS)
source = open(os.path.join(RACINE, "jarvis_claude.py"), encoding="utf-8").read()
verifier("Jarvis charge le modèle Whisper figé", "jarvis_modeles.whisper(WHISPER_DOSSIER)" in source and "revision=revision" in source)

BON = {f: os.urandom(30000 + 100 * i) for i, f in enumerate(("a.bin", "b.json"))}
ETAT = {}


def remettre(**k):
    ETAT.clear()
    ETAT.update(dict(panne=False, change=False, abime=False, coupe=0, secours_panne=False, vus=[]), **k)


class Site(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        cote, nom = self.path.strip("/").split("/")[0], self.path.rsplit("/", 1)[-1]
        ETAT["vus"].append((cote, nom, self.headers.get("Range")))
        origine = cote == "origine"
        if ETAT["panne"] and origine or ETAT["secours_panne"] and not origine:
            self.send_response(404); self.end_headers(); return
        d = BON[nom]
        if origine and ETAT["change"]:
            d = d + b"nouvelle version"
        if origine and ETAT["abime"]:
            d = os.urandom(len(d))
        p = self.headers.get("Range")
        debut = int(p[6:-1]) if p else 0
        self.send_response(206 if p else 200)
        if p:
            self.send_header("Content-Range", f"bytes {debut}-{len(d) - 1}/{len(d)}")
        self.send_header("Content-Length", str(len(d) - debut)); self.end_headers()
        fin = ETAT["coupe"] if origine and ETAT["coupe"] else len(d)
        self.wfile.write(d[debut:fin])


serveur = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
threading.Thread(target=serveur.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{serveur.server_address[1]}"
M.SECOURS, M.WHISPER_ORIGINE = BASE + "/secours/{lot}/{fichier}", BASE + "/origine/{fichier}"
M.WHISPER = {f: (len(d), hashlib.sha256(d).hexdigest()) for f, d in BON.items()}


def essai(nom, attendu_secours, **k):
    remettre(**k)
    racine = tempfile.mkdtemp(dir=PROVISOIRE)
    try:
        d = M.whisper(racine)
        bon = all(open(os.path.join(d, f), "rb").read() == c for f, c in BON.items())
    except Exception as e:
        bon, d = False, repr(e)
    verifier(nom, bon and any(c == "secours" for c, _, _ in ETAT["vus"]) == attendu_secours)
    return racine, d


racine, d = essai("site d'origine en marche : la copie n'est pas utilisée", False)
remettre(panne=True, secours_panne=True)
verifier("modèle déjà là : rendu sans aucun accès à Internet", M.whisper(racine) == d and not ETAT["vus"])
essai("fichier supprimé par l'auteur : pris sur la copie", True, panne=True)
essai("fichier remplacé par l'auteur : refusé, pris sur la copie", True, change=True)
essai("fichier abîmé (bonne taille, mauvais contenu) : refusé, pris sur la copie", True, abime=True)
essai("coupure en cours de route : la suite est prise sur la copie", True, coupe=12000)
verifier("  le morceau déjà reçu est gardé", any(c == "secours" and p == "bytes=12000-" for c, _, p in ETAT["vus"]))
remettre(panne=True, secours_panne=True)
racine = tempfile.mkdtemp(dir=PROVISOIRE)
try:
    M.whisper(racine); leve = False
except Exception:
    leve = True
verifier("aucun site : une erreur claire, et rien de faux n'est installé", leve and not any(f in BON for _, _, fs in os.walk(racine) for f in fs))
ancien = os.path.join(racine, "models--Systran--faster-whisper-base", "snapshots", M.WHISPER_REVISION)
os.makedirs(ancien)
for f, c in BON.items():
    open(os.path.join(ancien, f), "wb").write(c)
verifier("modèle déjà téléchargé par une version d'avant : gardé, rien à retélécharger", M.whisper(racine) == ancien)

# Parakeet : la même protection, avec sa propre reprise
P.EMPREINTES = {f: (len(BON["a.bin"]), hashlib.sha256(BON["a.bin"]).hexdigest()) for f in P.FICHIERS}
BON.update({f: BON["a.bin"] for f in P.FICHIERS})
P.ADRESSE, P.SECOURS = BASE + "/origine/{fichier}", BASE + "/secours/{fichier}"
P.ATTENTES, P.ESSAIS_PAR_DEMARRAGE, P.PLACE_MINIMUM = (0, 0), 1, 1
for nom, k in (("supprimé", dict(panne=True)), ("abîmé", dict(abime=True)), ("remplacé", dict(change=True)), ("coupé", dict(coupe=9000))):
    P.DOSSIER = os.path.join(PROVISOIRE, "parakeet_" + str(len(nom)) + nom[0]); P.FICHIER_SUIVI = P.DOSSIER + ".json"
    remettre(**k)
    try:
        P._telecharger()
    except Exception as e:
        print("   ", e)
    verifier(f"Parakeet {nom} chez l'auteur : la copie prend le relais", all(open(os.path.join(P.DOSSIER, f), "rb").read() == BON[f] for f in P.FICHIERS if os.path.exists(os.path.join(P.DOSSIER, f))) and P.a_jour())
serveur.shutdown()
shutil.rmtree(PROVISOIRE, ignore_errors=True)
print(f"{ok} réussis, {ko} ratés.")
sys.exit(1 if ko else 0)
