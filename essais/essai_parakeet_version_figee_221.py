# -*- coding: utf-8 -*-
"""2.21 (23/12/2026) : la version du modèle Parakeet est figée ; un PC qui en a une autre la remplace sans perdre l'écoute.

Un faux site local et un faux modèle : rien n'est pris sur Internet, le vrai dossier parakeet n'est jamais touché."""
import hashlib, http.server, json, os, shutil, sys, tempfile, threading
sys.stdout.reconfigure(encoding="utf-8")
PROVISOIRE = tempfile.mkdtemp(prefix="jarvis_p221_")
os.environ.setdefault("JARVIS_DONNEES_ESSAI", PROVISOIRE)
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(PROVISOIRE, "journal.jsonl")
os.environ["JARVIS_SANS_COFFRE"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ok = ko = 0


def verifier(nom, cond):
    global ok, ko
    ok, ko = ok + bool(cond), ko + (not cond)
    print(("OK   " if cond else "RATÉ ") + nom)


import numpy as np
import jarvis_parakeet as P

verifier("l'adresse vise une version figée, jamais « main »", len(P.REVISION) == 40 and P.REVISION in P.ADRESSE and "/main/" not in P.ADRESSE)
verifier("les 4 fichiers ont une taille et une empreinte", set(P.EMPREINTES) == set(P.FICHIERS) and all(n > 0 and len(h) == 64 for n, h in P.EMPREINTES.values()))

BON = {f: os.urandom(50000 + 10 * i) for i, f in enumerate(P.FICHIERS)}
AUTRE = {f: os.urandom(40000 + 10 * i) for i, f in enumerate(P.FICHIERS)}
SITE = {"abime": False, "panne": False, "vus": [], "pendant": None}


class Site(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        nom = self.path.rsplit("/", 1)[-1]
        SITE["vus"].append((nom, self.headers.get("Range")))
        if SITE["pendant"]:
            SITE["pendant"]()
        if SITE["panne"]:
            self.send_response(503); self.end_headers(); return
        d = BON[nom] if not SITE["abime"] else os.urandom(len(BON[nom]))
        p = self.headers.get("Range")
        debut = int(p[6:-1]) if p else 0
        self.send_response(206 if p else 200)
        if p:
            self.send_header("Content-Range", f"bytes {debut}-{len(d) - 1}/{len(d)}")
        self.send_header("Content-Length", str(len(d) - debut)); self.end_headers(); self.wfile.write(d[debut:])


serveur = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
threading.Thread(target=serveur.serve_forever, daemon=True).start()
P.ADRESSE = f"http://127.0.0.1:{serveur.server_address[1]}/{{depot}}/{{fichier}}"
P.SECOURS = None          # la copie de secours a son propre essai (essai_modeles_secours_222) ; jamais d'Internet ici
P.EMPREINTES = {f: (len(d), hashlib.sha256(d).hexdigest()) for f, d in BON.items()}
P.DOSSIER, P.FICHIER_SUIVI = os.path.join(PROVISOIRE, "parakeet"), os.path.join(PROVISOIRE, "suivi.json")
P.ATTENTES, P.ESSAIS_PAR_DEMARRAGE, P.PLACE_MINIMUM, P.ATTENTE_REMPLACEMENT = (0, 0), 1, 1, 0


class Modele:
    """Rend du vide avec l'autre version, du texte avec la bonne : comme mesuré sur les vrais PC."""
    def __init__(self):
        self.bon = open(os.path.join(P.DOSSIER, P.FICHIERS[0]), "rb").read() == BON[P.FICHIERS[0]]

    def recognize(self, son, sample_rate):
        return "Lance la musique." if self.bon else ""


P._ouvrir = Modele
PARLE = np.ones(16000, np.float32) * 0.2


def installer(contenu, suffixe=""):
    os.makedirs(P.DOSSIER, exist_ok=True)
    for f, d in contenu.items():
        open(os.path.join(P.DOSSIER, f + suffixe), "wb").write(d)


def vider():
    shutil.rmtree(P.DOSSIER, ignore_errors=True)
    if os.path.exists(P.FICHIER_SUIVI):
        os.remove(P.FICHIER_SUIVI)
    P.modele = None
    P.etat.clear(); P.etat.update(message="pas encore chargé", duree_chargement=None)
    P.compteurs.update(parakeet=0, whisper=0)
    SITE.update(abime=False, panne=False, vus=[], pendant=None)


lire = lambda f: open(os.path.join(P.DOSSIER, f), "rb").read()

# 1. Un PC avec l'autre version : elle sert encore pendant le téléchargement, puis la bonne prend la place
vider(); installer(AUTRE); P._mettre_en_service(Modele())
verifier("l'autre version est reconnue comme « à remplacer »", P.etat["a_remplacer"] and not P.a_jour() and P.bloc_rapport()["modele"] == "à remplacer")
pendant = []
SITE["pendant"] = lambda: pendant.append((P.modele is not None, lire(P.FICHIERS[0]) == AUTRE[P.FICHIERS[0]]))
P.remplacer()
verifier("l'écoute n'est jamais coupée pendant le téléchargement", len(pendant) == 4 and all(a and b for a, b in pendant))
verifier("le bon modèle est en place et en service", all(lire(f) == d for f, d in BON.items()) and P.pret() and P.transcrire(PARLE) == "Lance la musique.")
verifier("plus aucun fichier provisoire", sorted(os.listdir(P.DOSSIER)) == sorted(P.FICHIERS))
verifier("rapport : « bon », état « prêt »", P.bloc_rapport()["modele"] == "bon" and P.resume_court() == "prêt" and P.etat["message"] == "prêt")

# 2. Un PC déjà bon : rien n'est retéléchargé
SITE["vus"] = []
P._telecharger()
verifier("un PC à jour ne télécharge rien", not SITE["vus"])

# 3. Téléchargement impossible ou abîmé : l'ancien reste en service
for nom, reglage in (("site en panne", "panne"), ("fichier abîmé", "abime")):
    vider(); installer(AUTRE); P._mettre_en_service(Modele()); SITE[reglage] = True
    P.remplacer()
    verifier(f"{nom} : les fichiers en place ne bougent pas, l'écoute reste", all(lire(f) == d for f, d in AUTRE.items()) and P.modele is not None and P.etat["message"] == "prêt")
verifier("la raison est notée, le fichier abîmé est effacé", json.load(open(P.FICHIER_SUIVI, encoding="utf-8"))["raison"] == "fichier reçu abîmé" and not any(n.endswith((".part", ".neuf")) for n in os.listdir(P.DOSSIER)))

# 4. Un morceau « .part » de l'autre version n'est jamais complété avec le bon modèle
vider(); os.makedirs(P.DOSSIER); open(os.path.join(P.DOSSIER, P.FICHIERS[0] + ".part"), "wb").write(AUTRE[P.FICHIERS[0]][:20000])
P._telecharger()
verifier("ancien morceau jeté, le fichier est repris depuis le début", SITE["vus"][0] == (P.FICHIERS[0], None) and lire(P.FICHIERS[0]) == BON[P.FICHIERS[0]])
vider(); os.makedirs(P.DOSSIER); P._noter_suivi(revision=P.REVISION); open(os.path.join(P.DOSSIER, P.FICHIERS[0] + ".part"), "wb").write(BON[P.FICHIERS[0]][:20000])
P._telecharger()
verifier("un morceau du bon modèle est bien repris", SITE["vus"][0][1] == "bytes=20000-" and lire(P.FICHIERS[0]) == BON[P.FICHIERS[0]])

# 5. Coupure de courant
vider(); installer(AUTRE); installer(BON, ".neuf")
verifier("coupé juste avant la mise en place : terminé au démarrage", P._installer() and P.a_jour())
vider(); installer(AUTRE); installer({P.FICHIERS[0]: BON[P.FICHIERS[0]]}, ".neuf")
verifier("modèle incomplet : jamais installé à moitié", not P._installer() and lire(P.FICHIERS[0]) == AUTRE[P.FICHIERS[0]])

# 6. Mauvais modèle qui rend du vide : Whisper travaille seul après 6 essais ; jamais avec le bon modèle
vider(); installer(AUTRE); P._mettre_en_service(Modele())
for i in range(6):
    if i == 5:
        verifier("pas de conclusion avant 6 essais", P.pret())
    P.transcrire(PARLE); P.compter("whisper")
verifier("6 essais vides : Whisper n'attend plus Parakeet", P.malade() and not P.pret() and P.avis_preparation() == "")
verifier("le rapport le dit, sans aucune phrase", P.bloc_rapport()["ecoutes"] == {"essais": 6, "vides": 6, "ecartes": 6, "malade": True})
P.remplacer()
verifier("après remplacement, tout repart", P.pret() and not P.malade() and P.ecoute["essais"] == 0)
for _ in range(20):
    P.transcrire(PARLE); P.compter("whisper")
verifier("le bon modèle n'est jamais écarté", P.pret())
serveur.shutdown(); shutil.rmtree(PROVISOIRE, ignore_errors=True)
print(f"\n{ok} OK, {ko} RATÉ(S)")
sys.exit(1 if ko else 0)
