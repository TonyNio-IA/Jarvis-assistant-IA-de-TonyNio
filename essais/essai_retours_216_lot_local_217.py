# -*- coding: utf-8 -*-
"""2.17, retours des rapports 2.15/2.16 (lot local) : réseau sans Freebox, nom du logiciel à installer, demandes composées
« va sur X et recherche Y ». Tout est SIMULÉ : aucun réseau, aucun winget, aucun coffre d'identifiants, aucune fenêtre ;
données dans un dossier provisoire. Les phrases sont des familles de formulations, pas une liste à faire réussir."""
import os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="essai_retours216_")
os.environ.setdefault("JARVIS_JOURNAL_ESSAI", os.path.join(os.environ["JARVIS_DONNEES_ESSAI"], "journal.txt"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_box as B
import jarvis_demandes175 as D
import jarvis_multi as M
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

# ------------------------------------------------------------------ 1. réseau sans Freebox
OP, RELIEE, VOUS = {"v": ""}, {"v": False}, {"v": False}
B.operateur = lambda attendre=False: OP["v"]
B._noter = lambda cle: None
B._freebox_reliee = lambda: RELIEE["v"]
B._vous = lambda: VOUS["v"]
mesure = lambda: (95.0, 12)
relances = []
relancer = lambda p: relances.append(p) or "RELANCE"
for p in ("j'aimerais savoir le débit de réseau que j'ai sur ce PC", "quel est le débit du wifi", "je voudrais connaître mon débit",
          "donne-moi le débit", "teste le débit"):
    r = B.commande(p, mesure=mesure) or ""
    verifier("95 mégabits" in r, f"sans box connue, « {p} » : mesuré depuis le PC", r)
LISTES = ("affiche-moi les appareils qui sont connectés sur le wifi", "comment savoir qui est connecté sur mon wifi",
          "combien d'appareils sont connectés à la box", "montre-moi les appareils du réseau", "quels appareils sont connectés au wifi")
for p in LISTES:
    r = B.commande(p, relancer=relancer) or ""
    verifier("quelle box tu as" in r and "page du routeur" in r and "pas encore accès" not in r,
             f"ni opérateur ni Freebox reliée, « {p} » : dit la limite, sans exiger la Freebox", r)
VOUS["v"] = True
r = B.commande(LISTES[0], relancer=relancer) or ""
verifier("vous avez" in r and "dites" in r and " tu " not in r and "dis :" not in r, "vouvoiement respecté", r)
VOUS["v"] = False
verifier(not relances, "aucune relance vers la Freebox tant qu'elle n'est pas reliée", str(relances))
RELIEE["v"] = True
for p in ("combien d'appareils sont connectés à la box", "quels appareils sont connectés au wifi", "qui est connecté au wifi"):
    verifier(B.commande(p, relancer=relancer) is None, f"Freebox reliée, « {p} » : laissé à la Freebox (comme avant)")
r = B.commande("affiche-moi les appareils qui sont connectés sur le wifi", relancer=relancer)
verifier(r == "RELANCE" and relances and "freebox" in relances[-1], "Freebox reliée : la liste est redemandée à la Freebox", str(r))
RELIEE["v"] = False
for p in ("active le wifi invité", "donne le code wifi pour les invités"):
    verifier(B.commande(p, relancer=relancer) is None, f"« {p} » : inchangé (Wi-Fi invité)")
OP["v"] = "orange"
r = B.commande("affiche-moi les appareils qui sont connectés sur le wifi", relancer=relancer) or ""
verifier("Livebox" in r and "pas encore la piloter" in r, "Livebox : limite dite, pas la Freebox", r)
OP["v"] = ""
for p in ("affiche ma liste de courses", "montre-moi les appareils photo en promotion", "ouvre le débit de boisson",
          "donne-moi l'heure", "quel appareil de mon réseau tu peux piloter"):
    verifier(B.commande(p, mesure=mesure, relancer=relancer) is None, f"« {p} » : pas pris par la box")

# ------------------------------------------------------------------ 2. nom du logiciel à installer
recherches = []
def faux_resultat(nom):
    recherches.append(nom)
    return {"vlc": ("VLC media player", "VideoLAN.VLC"), "discord": ("Discord", "Discord.Discord")}.get(nom)
D._premier_resultat = faux_resultat
D._winget = lambda *a, **k: (_ for _ in ()).throw(AssertionError("winget ne doit jamais être lancé dans l'essai"))
D._vous = lambda: False
class _Permis:
    accord = None

    @classmethod
    def annuler_installation(cls):
        cls.accord = None

    session_historique = staticmethod(lambda: ("session fictive", "profil test"))
    niveau = staticmethod(lambda quoi: "demander")
sys.modules["jarvis_permissions"] = _Permis
import jarvis_installation
jarvis_installation.installe = lambda ident: False       # jamais les vrais logiciels de ce PC
def installer(p):
    D._installation.update(id=None, nom=None, quand=0.0)
    del recherches[:]
    return D.installer_programme(D._simple(p)) if hasattr(D, "_simple") else D.installer_programme(p.lower())
for p, attendu in (("installe-moi vlc", "vlc"), ("installe l'application de discord", "discord"),
                   ("télécharge discord et installe-le", "discord"), ("installe vlc<unk", "vlc"),
                   ("tu peux installer vlc s'il te plaît", "vlc")):
    _Permis.accord = "ancien choix"
    r = installer(p) or ""
    verifier(_Permis.accord is None, "ancien accord annulé avant la nouvelle confirmation", p)
    verifier(recherches[:1] == [attendu] and "J'ai trouvé" in r and "oui pour confirmer" in r,
             f"« {p} » : cherche « {attendu} » et demande confirmation", f"{recherches} {r}")
for p in ("installe antigravity qui est dans téléchargement", "installe le fichier que j'ai téléchargé dans mes téléchargements",
          "tu peux installer antigravity depuis le dossier téléchargements"):
    r = installer(p) or ""
    verifier(not recherches and "Téléchargements" in r and "rien installé" in r, f"« {p} » : rien cherché, rien lancé", f"{recherches} {r}")
for p in ("installé sur mon mobile", "installe whatsapp sur mon téléphone", "installe netflix sur la télé", "installe ça sur ma tablette"):
    r = installer(p) or ""
    verifier(not recherches and "que sur ce PC" in r, f"« {p} » : seulement sur ce PC, rien cherché", f"{recherches} {r}")
for p in ("installe ça", "installe et puis voilà", "installe pour moi", "installe avec moi"):
    r = installer(p)
    verifier(r is None and not recherches, f"« {p} » : pas un nom de logiciel, aucune recherche", f"{recherches} {r}")
r = installer("télécharge-moi l'application La Suite Bleue") or ""
verifier(recherches[:1] == ["la suite bleue"] and "rien trouvé" in r, "article dans le nom du logiciel", r)
for p in ("installe-moi et pi game", "installe ou deux logiciels"):
    r = installer(p) or ""
    verifier("épeler" in r and not recherches and not D._installation["id"], "nom ambigu sans lancement", r)
r = installer("installe photoshop") or ""
verifier("payant" in r and not recherches, "2.23 (n° 80) : logiciel payant : dit, rien d'installé", r)
r = installer("installe zorglubix") or ""
verifier(recherches[:1] == ["zorglubix"], "nom ordinaire : cherché tel quel", str(recherches))
verifier("rien trouvé" in r and "zorglubix" in r, "logiciel absent du catalogue : dit, rien d'installé", r)
D._vous = lambda: True
r = installer("installe vlc") or ""
verifier("Dites oui" in r and "Dis oui" not in r, "confirmation au vouvoiement", r)
D._installation.update(id=None, nom=None, quand=0.0)

# ------------------------------------------------------------------ 3. demandes composées
DEFAUT = {"v": "chrome"}
M._navigateur_par_defaut = lambda: DEFAUT["v"]
def plan(p):
    return M.analyser(p, lambda x: str(x).lower())
for p, attendu in (("va sur youtube et recherche des recettes de crêpes", "recherche des recettes de crêpes sur youtube"),
                   ("va sur google et cherche la météo marine", "recherche la météo marine sur google"),
                   ("tu peux ouvrir chrome et puis rechercher un convertisseur pdf", "recherche un convertisseur pdf sur google"),
                   ("ouvre chrome, puis cherche des idées de cadeaux", "recherche des idées de cadeaux sur google"),
                   ("lance wikipédia et trouve-moi la tour eiffel", "recherche la tour eiffel sur wikipedia"),
                   ("ouvre ma liste de courses et ajoute du sucre", "ajoute du sucre à ma liste de courses"),
                   ("ouvre la liste de bricolage et mets des vis", "ajoute des vis à la liste de bricolage")):
    r = plan(p) or {}
    etapes = [e["t"] for e in r.get("etapes", [])]
    verifier(r.get("type") == "plan" and etapes == [attendu], f"« {p} » : une seule demande", f"{r}")
# le navigateur explicitement demandé : la recherche n'est regroupée que si c'est celui de Windows
DEFAUT["v"] = "msedge"
for p in ("tu peux ouvrir chrome et puis rechercher un convertisseur pdf", "ouvre firefox et cherche des idées de cadeaux"):
    r = plan(p) or {}
    etapes = [e["t"] for e in r.get("etapes", [])]
    verifier((not etapes or (len(etapes) == 2 and etapes[0].startswith("ouvre"))) and not any("sur google" in e for e in etapes),
             f"autre navigateur que celui de Windows, « {p} » : il est ouvert, la recherche n'est pas faite ailleurs en douce", str(r))
r = plan("ouvre edge et cherche la météo marine") or {}
verifier([e["t"] for e in r.get("etapes", [])] == ["recherche la météo marine sur google"], "navigateur demandé = celui de Windows : une seule demande", str(r))
r = plan("va sur google et cherche la météo marine") or {}
verifier([e["t"] for e in r.get("etapes", [])] == ["recherche la météo marine sur google"], "site sans navigateur nommé : inchangé", str(r))
DEFAUT["v"] = ""
r = plan("ouvre chrome et cherche la météo marine") or {}
verifier(len(r.get("etapes", [])) == 2, "navigateur de Windows inconnu : pas de regroupement", str(r))
DEFAUT["v"] = "chrome"
r = plan("ouvre chrome et firefox") or {}
verifier([e["t"] for e in r.get("etapes", [])] == ["ouvre chrome", "ouvre firefox"], "liste d'applications : deux étapes (comme avant)", str(r))
r = plan("va sur youtube et recherche des chats puis monte le son") or {}
verifier(len(r.get("etapes", [])) != 1 or "monte" not in r["etapes"][0]["t"] or r["etapes"][0].get("libre"),
         "une troisième action n'est pas avalée dans la recherche", str(r))
r = plan("va sur youtube et monte le son") or {}
verifier([e["t"] for e in r.get("etapes", [])] == ["va sur youtube", "monte le son"], "« va sur X et <autre action> » : deux étapes (comme avant)", str(r))
verifier(plan("ouvre youtube et mets de la musique") is None, "« ouvre YouTube et mets de la musique » : chemin habituel (comme avant)")
r = plan("va sur youtube et recherche le volume") or {}
verifier(not any("sur youtube" in e["t"] and "volume" in e["t"] for e in r.get("etapes", [])), "« recherche le volume » : pas une recherche sur le site", str(r))
r = plan("ouvre chrome et recherche des vols, non, laisse tomber")
verifier(not (r and r.get("type") == "plan"), "rétractation finale : aucun plan exécuté", str(r))
r = plan("si youtube est ouvert, va sur google et recherche la météo") or {}
verifier(r.get("type") != "plan", "condition : pas exécuté d'office", str(r))
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
