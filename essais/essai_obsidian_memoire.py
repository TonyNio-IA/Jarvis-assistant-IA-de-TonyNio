# -*- coding: utf-8 -*-
"""Le cerveau de Jarvis dans Obsidian (dossier « Mémoire de Jarvis », une note par thème, liens, journal), dans les
deux sens. Faux coffre, fausse mémoire, faux réglages : la vraie mémoire et le vrai coffre ne sont jamais touchés."""
import datetime, json, os, shutil, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
base = tempfile.mkdtemp(prefix="obs_memoire_")
import jarvis_obsidian as O
import jarvis_memoire as M
import jarvis_obsidian_memoire as OM
O.FICHIER = os.path.join(base, "obsidian.json")
M.FICHIER = os.path.join(base, "memoire.json")
M._donnees = None
assert base in O.FICHIER and base in M.FICHIER
INSTALLE = {"v": False}
O.obsidian_installe = lambda: INSTALLE["v"]
OM.CALME = 0.0
# 16/12/2026 : pas de veille en arrière-plan pendant l'essai. Elle relisait les notes toutes les 4 s et, si elle tenait le
# verrou au moment où l'essai appelait synchroniser(), cet appel ne faisait rien (« un tour est déjà en cours ») et la
# vérification suivante ratait (vu au contrôle de la 2.13 : « ligne déplacée … son thème change »). L'essai appelle
# lui-même synchroniser() à chaque étape : ce qui est vérifié ne change pas.
OM._veilleur["lance"] = True
verif_officielle = OM.memoire_officielle()          # avec une mémoire d'essai : jamais reliée à Obsidian
verif_principal = OM.processus_principal()          # un essai n'est pas le Jarvis principal
OM.memoire_officielle = lambda: True                # (pour la suite, on fait comme si c'était la vraie,
OM.processus_principal = lambda: True               #  dans le Jarvis principal)
import jarvis_profils
jarvis_profils.actif = lambda: None                 # profil principal, sans prénom de la maison
jarvis_profils._lire = lambda: {}
coffre = os.path.join(base, "Mes notes")
os.makedirs(os.path.join(coffre, ".obsidian"))
D = os.path.join(coffre, "Mémoire de Jarvis")
ACCUEIL = os.path.join(D, "Mémoire de Jarvis.md")
LIENS = os.path.join(D, "Personnes et choses")
CORBEILLE = os.path.join(coffre, ".trash")
JOURNAL = os.path.join(D, "Journal", "Appris le " + datetime.date.today().strftime("%Y-%m-%d") + ".md")
bons = rates = 0


def verif(nom, ok, detail=""):
    global bons, rates
    bons += bool(ok)
    rates += not ok
    print(("  ok   " if ok else "  RATÉ ") + nom + ("" if ok else "  | " + str(detail)[:300]))


def chemin(theme):
    return os.path.join(D, theme + ".md")


def lire(p):
    return open(p, encoding="utf-8").read() if os.path.exists(p) else ""


def ecrire(p, texte):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(texte)
    t = time.time() + 1                              # une date différente de la dernière écriture de Jarvis
    os.utime(p, (t, t))


def theme_de(texte):
    return next((x["categorie"] for x in M.tous() if x["texte"] == texte), None)


def attendre():
    """Attend la fin de la synchronisation planifiée après un changement de mémoire (1 s après le changement).
    1.85 : on attend que le minuteur ait vraiment fini (jusqu'à 20 s) au lieu de 1,8 s fixes : sous la charge de la
    suite complète, 1,8 s ne suffisait pas toujours. Ce qui est vérifié ne change pas."""
    time.sleep(1.1)
    fin = time.time() + 20
    while time.time() < fin:
        t = OM._minuteur.get("t")
        if t is None or not t.is_alive():
            return
        time.sleep(0.05)


print("=== 0. Une mémoire d'essai n'est jamais reliée au vrai coffre")
verif("mémoire d'essai (tests, bac à sable) : pas de synchronisation", verif_officielle is False)
verif("autre fenêtre que le Jarvis principal : pas de synchronisation", verif_principal is False)

print("=== 1. Obsidian pas installé : rien ne change")
O.regler(actif=True, dossier=coffre)
M.retenir("ma voiture est une Clio")
attendre()
OM.synchroniser(force=True)
verif("pas de dossier Mémoire sans Obsidian installé", not os.path.exists(D))
verif("la mémoire marche comme avant", "ma voiture est une Clio" in M.faits())

print("=== 2. Obsidian installé : le cerveau apparaît")
INSTALLE["v"] = True
OM.synchroniser(force=True)
verif("dossier « Mémoire de Jarvis » et sa page d'accueil créés", os.path.isfile(ACCUEIL), os.listdir(coffre))
t = lire(chemin("Véhicules"))
verif("une note par thème : « Véhicules »", "- ma voiture est une [[Clio]]" in t, t)
verif("… avec ses propriétés et son étiquette", t.startswith("---\njarvis: thème\ntags: [jarvis/mémoire]") and "souvenirs: 1" in t, t[:200])
verif("… et un lien vers l'accueil", "[[Mémoire de Jarvis]]" in t, t)
a = lire(ACCUEIL)
verif("l'accueil liste le thème", "- [[Véhicules]] (1)" in a, a)
verif("l'accueil liste les personnes et choses", "## Personnes et choses" in a and "[[Clio]]" in a, a)
c = lire(os.path.join(LIENS, "Clio.md"))
verif("une note « Clio » : ce que Jarvis sait dessus", "- ma voiture est une Clio  · [[Véhicules]]" in c, c)
M.retenir("ma sœur s'appelle Julie")
attendre()
verif("retenu à la voix : nouvelle note de thème toute seule",
      "- ma sœur s'appelle [[Julie]]" in lire(chemin("Famille et proches")), os.listdir(D))
verif("… une note « Julie »", os.path.isfile(os.path.join(LIENS, "Julie.md")))
verif("… et inscrit au journal du jour", "retenu : ma sœur s'appelle [[Julie]]" in lire(JOURNAL), lire(JOURNAL))
verif("l'accueil montre le journal", "Appris le " in lire(ACCUEIL), lire(ACCUEIL))

print("=== 3. Modifications dans Obsidian")
ecrire(chemin("Véhicules"), lire(chemin("Véhicules")) + "- le garagiste s'appelle Marc\n")
OM.synchroniser()
verif("ligne ajoutée dans une note de thème : retenue", "le garagiste s'appelle Marc" in M.faits(), M.faits())
verif("… dans le thème de la note", theme_de("le garagiste s'appelle Marc") == "Véhicules", M.tous())
verif("… et notée au journal", "retenu (ajouté dans Obsidian) : le garagiste s'appelle [[Marc]]" in lire(JOURNAL), lire(JOURNAL))
ecrire(chemin("Véhicules"), lire(chemin("Véhicules")).replace("- ma voiture est une [[Clio]]\n", ""))
OM.synchroniser()
verif("ligne effacée : oubliée", "ma voiture est une Clio" not in M.faits(), M.faits())
verif("… la note « Clio » part à la corbeille d'Obsidian",
      not os.path.exists(os.path.join(LIENS, "Clio.md")) and os.path.exists(os.path.join(CORBEILLE, "Clio.md")))
verif("… et c'est au journal", "un souvenir oublié" in lire(JOURNAL) and "ma voiture est une" not in lire(JOURNAL)   # 2.23 : l'heure seulement
     , lire(JOURNAL))
ecrire(chemin("Véhicules"), lire(chemin("Véhicules")).replace("s'appelle [[Marc]]", "s'appelle Paul"))
OM.synchroniser()
verif("ligne modifiée : l'ancienne oubliée, la nouvelle retenue",
      "le garagiste s'appelle Paul" in M.faits() and "le garagiste s'appelle Marc" not in M.faits(), M.faits())
ecrire(chemin("Véhicules"), lire(chemin("Véhicules")) + "* [ ] le code de la cave est dans le tiroir\n## Un titre\nune phrase sans tiret\n")
OM.synchroniser()
verif("case à cocher et « * » comprises, titres et texte libre ignorés",
      "le code de la cave est dans le tiroir" in M.faits() and not any("titre" in f or "sans tiret" in f for f in M.faits()), M.faits())
ecrire(chemin("Famille et proches"), lire(chemin("Famille et proches")) + "- mon cousin [[Hugo|le grand]] habite Lyon\n")
OM.synchroniser()
verif("les liens sont enlevés à la lecture", "mon cousin le grand habite Lyon" in M.faits(), M.faits())

print("=== 4. Les thèmes : des notes")
M.retenir("le facteur s'appelle Jean")
attendre()
verif("un souvenir sans thème connu va dans la note « Autre »", "le facteur s'appelle [[Jean]]" in lire(chemin("Autre")), os.listdir(D))
ecrire(chemin("Autre"), lire(chemin("Autre")).replace("- le facteur s'appelle [[Jean]]\n", ""))
ecrire(chemin("Quartier"), "- le facteur s'appelle Jean\n- la boulangère s'appelle Anne\n")
OM.synchroniser()
verif("ligne déplacée dans ma nouvelle note « Quartier » : son thème change", theme_de("le facteur s'appelle Jean") == "Quartier", M.tous())
verif("ligne écrite dans ma nouvelle note : retenue dans ce thème", theme_de("la boulangère s'appelle Anne") == "Quartier", M.tous())
verif("ma note « Quartier » est gardée (et mise en forme par Jarvis)", "jarvis: thème" in lire(chemin("Quartier")), lire(chemin("Quartier")))
verif("l'accueil liste le nouveau thème", "[[Quartier]] (2)" in lire(ACCUEIL), lire(ACCUEIL))
os.replace(chemin("Quartier"), chemin("Mon quartier"))
t = time.time() + 2
os.utime(chemin("Mon quartier"), (t, t))
OM.synchroniser()
verif("note renommée : le thème suit", theme_de("le facteur s'appelle Jean") == "Mon quartier"
      and theme_de("la boulangère s'appelle Anne") == "Mon quartier", [(x["texte"], x["categorie"]) for x in M.tous()])
verif("… rien n'a été oublié en route", all(x in M.faits() for x in ("le facteur s'appelle Jean", "la boulangère s'appelle Anne")))

print("=== 5. Prudences")
avant = sorted(M.faits())
os.remove(chemin("Mon quartier"))
OM.synchroniser()
verif("note de thème supprimée : rien n'est oublié", sorted(M.faits()) == avant, (avant, M.faits()))
verif("… et elle est recréée", "la boulangère s'appelle [[Anne]]" in lire(chemin("Mon quartier")), os.listdir(D))
for nom in OM._notes_de_theme(D).values():
    ecrire(nom, "")
OM.synchroniser()
verif("toutes les notes vidées d'un coup : la mémoire est gardée", sorted(M.faits()) == avant, M.faits())
verif("… et les notes sont réécrites", "Julie" in lire(chemin("Famille et proches")))
ecrire(os.path.join(D, "Mes idées.md"), "Des idées à moi, sans liste.\n")
ecrire(os.path.join(LIENS, "Note perso.md"), "Une note à moi.\n")
OM.synchroniser()
verif("une note à moi dans le dossier n'est jamais supprimée",
      os.path.exists(os.path.join(D, "Mes idées.md")) and os.path.exists(os.path.join(LIENS, "Note perso.md")))
verif("… ni ajoutée à la mémoire", not any("idées" in f for f in M.faits()), M.faits())
OM.CALME = 30.0
ecrire(chemin("Famille et proches"), lire(chemin("Famille et proches")) + "- je suis en train d'écrire\n")
os.utime(chemin("Famille et proches"), None)                            # modifiée à l'instant
OM.synchroniser()
verif("note modifiée à l'instant : Jarvis attend que tu aies fini", "je suis en train d'écrire" not in M.faits())
OM.CALME = 0.0
OM.synchroniser()
verif("… puis la prend en compte", "je suis en train d'écrire" in M.faits())
M.oublier("je suis en train d'écrire")
attendre()
verif("oublié à la voix : retiré de la note tout seul", "en train d'écrire" not in lire(chemin("Famille et proches")))
verif("… et noté au journal", "un souvenir oublié" in lire(JOURNAL) and "en train d'écrire" not in lire(JOURNAL), lire(JOURNAL))
for f in ("le chat s'appelle Moustache", "la box est dans le salon", "le dentiste est le docteur Martin"):
    M.retenir(f)
attendre()
p = next(c for c in OM._notes_de_theme(D).values() if "- la box est dans le salon\n" in lire(c))
ecrire(p, lire(p).replace("- la box est dans le salon\n", ""))
OM.synchroniser()
verif("une ligne effacée parmi d'autres : seulement elle est oubliée", "la box est dans le salon" not in M.faits()
      and "le chat s'appelle [[Moustache]]".replace("[[", "").replace("]]", "") in M.faits(), M.faits())
entrees = len(lire(JOURNAL).splitlines())
verif("le journal ne fait que grandir", entrees >= 10, entrees)

print("=== 6. L'ancienne note unique est reprise")
ecrire(os.path.join(coffre, "Mémoire de Jarvis.md"), "# Mémoire de Jarvis\n## Maison\n- la cave est au sous-sol\n- ma sœur s'appelle Julie\n")
r = O.reglages()
O.garder_etat_memoire(M.faits(), 123.0)                          # l'état d'avant (une seule note)
OM.synchroniser()
verif("ce qu'on avait ajouté à l'ancienne note est retenu", "la cave est au sous-sol" in M.faits(), M.faits())
verif("… sans doublon", M.faits().count("ma sœur s'appelle Julie") == 1, M.faits())
verif("… et l'ancienne note est rangée dans la corbeille d'Obsidian",
      not os.path.exists(os.path.join(coffre, "Mémoire de Jarvis.md")) and os.path.exists(os.path.join(CORBEILLE, "Mémoire de Jarvis.md")))
verif("rien d'autre n'a été perdu", all(f in M.faits() for f in avant if f != "la box est dans le salon"), M.faits())

print("=== 7. Mode invité, notes éteintes, autre profil")
import jarvis_extras
jarvis_extras._invite["actif"] = True
verif("mode invité : rien", OM.coffre_actif() is None)
jarvis_extras._invite["actif"] = False
O.regler(actif=False)
verif("notes éteintes : rien", OM.coffre_actif() is None)
O.regler(actif=True)
ancien, lire_profils = jarvis_profils.actif, jarvis_profils._lire
jarvis_profils.actif = lambda: "p_marie"
jarvis_profils._lire = lambda: {"p_marie": {"prenom": "Marie"}}
verif("autre profil : son propre dossier",
      OM.chemin_note(coffre).endswith(os.path.join("Mémoire de Jarvis - Marie", "Mémoire de Jarvis - Marie.md")), OM.chemin_note(coffre))
jarvis_profils.actif, jarvis_profils._lire = ancien, lire_profils

print("=== 8. Parler à Jarvis")
OUVERTS = []
O.ouvrir_note = lambda c, ch: OUVERTS.append(ch) or "Obsidian"
r = O.commande("ouvre ta mémoire dans obsidian")
verif("« ouvre ta mémoire dans Obsidian » ouvre l'accueil du cerveau", r and OUVERTS and OUVERTS[-1] == ACCUEIL, (r, OUVERTS))
r = O.commande("cherche dans mes notes la boulangère")
verif("« cherche dans mes notes » trouve aussi dans le cerveau", r and "Anne" in r, r)
INSTALLE["v"] = False
verif("sans Obsidian, « ouvre ta mémoire » laisse la main à la mémoire habituelle", O.commande("ouvre ta mémoire") is None)
r = O.commande("ouvre ta mémoire dans obsidian")
verif("sans Obsidian, « … dans Obsidian » explique", r and "installé" in r, r)
verif("les vrais fichiers ne sont pas touchés", base in O.FICHIER and base in M.FICHIER)

shutil.rmtree(base, ignore_errors=True)
print(f"\n{bons} réussis, {rates} ratés.")
sys.stdout.flush()
os._exit(1 if rates else 0)
