import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import sys, os, json, shutil, tempfile, hashlib
sys.path.insert(0, _RACINE); os.chdir(_RACINE)
def h(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()[:10] if os.path.exists(p) else None
avant = {f: h(f) for f in ("memoire.json", "notes.txt", "enfant.json", "liste.json", "rapports.json")}
profils_reel = os.path.exists(os.path.join(_RACINE, "profils.json"))
import jarvis_commandes as c, jarvis_profils as p, jarvis_memoire as m, jarvis_enfant as e, jarvis_extras as x
essai = tempfile.mkdtemp(prefix="jarvis_profils_")
p.FICHIER, p.DOSSIER = os.path.join(essai, "profils.json"), os.path.join(essai, "profils")
import jarvis_apprentissage as _ap; _ap.FICHIER = os.path.join(essai, "apprentissage.json")   # Jarvis 2 : rien d'appris dans le vrai dossier
# 02/12/2026 : « c'est Tom » (profil enfant) allumait le VRAI mode enfant le temps de l'essai : les essais lancés en même
# temps se croyaient en mode enfant (Gemini, alertes, permissions refusés). Copie provisoire, même état de départ.
if os.path.exists(e.FICHIER):
    shutil.copy2(e.FICHIER, os.path.join(essai, "enfant.json"))
e.FICHIER = os.path.join(essai, "enfant.json")
# 22/12/2026 (2.19) : supprimer un profil prévient maintenant la liaison Discord, qui lit les réglages des rapports :
# sur une machine neuve (GitHub), cela créait le VRAI rapports.json. Copie provisoire, comme pour le mode enfant.
import jarvis_rapports as _rp
if os.path.exists(_rp.FICHIER):
    shutil.copy2(_rp.FICHIER, os.path.join(essai, "rapports.json"))
_rp.FICHIER = os.path.join(essai, "rapports.json")
enfant_depart = e.actif()
sys.stdout.reconfigure(encoding="utf-8")
# 20/12/2026 : un vrai verdict. Avant, cet essai affichait ses résultats sans jamais pouvoir être rouge.
_notes = []
def verifier(nom, cond, detail=""):
    _notes.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail != "" and not cond else ""))
faits_depart = list(m.faits())
def dire(phrase):
    r = c.commande_instantanee([phrase]); print(f"{phrase!r} -> {r!r}"); return r
dire("crée un profil pour Zoé"); dire("crée un profil enfant pour Tom"); dire("quels sont les profils")
dire("qui suis-je"); dire("c'est nul"); dire("c'est Zoé"); dire("qui suis-je")
dire("retiens que j'adore le thé vert"); dire("note que acheter des fleurs")
verifier("Zoé a sa propre mémoire", any("thé vert" in f for f in m.faits()) and os.path.normcase(os.path.abspath(m.FICHIER)).startswith(os.path.normcase(os.path.abspath(p.DOSSIER))), m.FICHIER)
print("  faits Zoé:", m.faits(), "| fichier:", os.path.relpath(m.FICHIER, essai))
verifier("les mails du profil principal ne sont pas lus à Zoé", "je ne les lis que sur son profil" in str(dire("lis mes mails")))
verifier("Zoé relit sa note", "fleurs" in str(dire("lis mes notes")))
dire("c'est Tom")
verifier("Tom, enfant : mode enfant allumé", e.actif() is True)
verifier("Tom ne voit pas les souvenirs de Zoé", not any("thé vert" in f for f in m.faits()), m.faits())
verifier("Tom ne voit pas les notes de Zoé", "fleurs" not in str(dire("lis mes notes")))
print("  mode enfant:", e.actif(), "| faits Tom:", m.faits())
dire("passe sur le profil principal")
verifier("retour au profil principal : mode enfant comme avant", e.actif() == enfant_depart)
verifier("le profil principal retrouve exactement ses souvenirs", m.faits() == faits_depart)
print("  mode enfant revenu:", e.actif() == enfant_depart, "| mémoire principale:", m.FICHIER == os.path.join(_RACINE, "memoire.json"), "| nb faits:", len(m.faits()) > 0)
dire("c'est Zoé"); print("  Zoé retrouve:", m.faits()); dire("lis mes notes")
verifier("Zoé retrouve sa mémoire", any("thé vert" in f for f in m.faits()), m.faits())
dire("supprime le profil de Zoé")
verifier("pas de suppression sans confirmation", any(v.get("prenom") == "Zoé" for v in p._lire().values()))
dire("oui"); dire("quels sont les profils"); dire("qui suis-je")
verifier("profil supprimé après « oui »", not any(v.get("prenom") == "Zoé" for v in p._lire().values()))
mis_de_cote = [n for n in os.listdir(os.path.join(p.DOSSIER, "_supprimes")) if n.startswith("zoe-") and os.path.isfile(os.path.join(p.DOSSIER, "_supprimes", n, "memoire.json"))]
print("  mis de côté:", os.listdir(os.path.join(p.DOSSIER, "_supprimes")))
p.activer(None); x.redemarrer_claude = False
apres = {f: h(f) for f in avant}
print("fichiers personnels intacts:", avant == apres, "| profils.json réel créé:", os.path.exists(os.path.join(_RACINE, "profils.json")))
shutil.rmtree(essai, ignore_errors=True)
verifier("fichiers du profil supprimé mis de côté, pas effacés", mis_de_cote)
verifier("fichiers personnels intacts", avant == apres)
verifier("aucun vrai profils.json créé", profils_reel == os.path.exists(os.path.join(_RACINE, "profils.json")))
print(f"{sum(_notes)} / {len(_notes)} essais réussis.")
sys.exit(0 if all(_notes) else 1)
