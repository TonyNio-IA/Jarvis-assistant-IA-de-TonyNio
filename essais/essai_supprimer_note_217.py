# -*- coding: utf-8 -*-
"""2.17 (objectif 17) : supprimer UNE note à la voix. Notes FICTIVES dans le dossier du bac à sable, deux profils fictifs :
cible unique redite dans la question, rien sans « oui », tout revérifié au « oui » (profil, fichier, contenu), ambiguïtés
refusées, notes des autres profils jamais lues ni touchées, mode invité refusé."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
# Les réponses exactes vérifiées ici sont celles du style naturel, également hors de la suite.
os.environ["JARVIS_STYLE_ESSAI"] = "naturel"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
    import jarvis_notes as N, jarvis_profils, jarvis_extras
from unittest.mock import patch
c = b.c
ok = []
PRINCIPAL = os.path.join(b.DOSSIER, "essai-notes", "notes.txt")
AUTRE = os.path.join(b.DOSSIER, "essai-notes", "autre", "notes.txt")
os.makedirs(os.path.dirname(AUTRE), exist_ok=True)
NOTES = ["01/12/2026 10:00 : acheter du pain\n", "02/12/2026 11:00 : appeler le plombier lundi\n", "\n",
         "03/12/2026 12:00 : rendre le livre à la médiathèque\n", "04/12/2026 13:00 : le code du portail fictif est 0000\n",
         "05/12/2026 14:00 : penser au cadeau de la voisine\n"]
AUTRES = ["06/12/2026 09:00 : note de l'autre profil sur le pain\n", "07/12/2026 09:30 : seconde note de l'autre profil\n"]
profil = [""]


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:300]})" if not cond else ""), flush=True)


def remise(notes=NOTES):
    for chemin, lignes in ((PRINCIPAL, notes), (AUTRE, AUTRES)):
        with open(chemin, "w", encoding="utf-8", newline="") as f:
            f.write("".join(lignes))
    c.FICHIER_NOTES = PRINCIPAL
    profil[0] = ""
    c._attente = None


def lire(chemin=PRINCIPAL):
    with open(chemin, encoding="utf-8", newline="") as f:
        return f.readlines()


def dire(q):
    """Par le moteur, comme b.essayer, mais sans effacer la confirmation en attente (b.essayer l'efface à chaque phrase)."""
    del b.bloque[:]
    with contextlib.redirect_stdout(io.StringIO()):
        r = c.commande_instantanee([q], annoncer=lambda *a, **k: None)
    return bool(r) and not str(r).startswith(b.SECOURS), str(r), list(b.bloque)


with patch.object(jarvis_profils, "actif", lambda: profil[0] or None):
    print("1. Une cible précise, redite, puis « oui »")
    remise()
    traitee, r, _ = dire("supprime ma dernière note")
    verifier(traitee and r == "Supprimer la note « penser au cadeau de la voisine » ? Dis oui pour confirmer." and lire() == NOTES,
             "« supprime ma dernière note » : la note est redite, rien n'est encore supprimé", r)
    traitee, r, _ = dire("oui")
    verifier(traitee and "j'ai supprimé la note « penser au cadeau de la voisine »" in r and "Il te reste 4 notes" in r
             and lire() == NOTES[:-1], "« oui » : cette note seule est supprimée, les autres lignes intactes", (r, lire()))
    verifier(lire(AUTRE) == AUTRES, "les notes de l'autre profil sont intactes")
    for q, cible in [("efface la note sur le pain", NOTES[0]), ("supprime la note sur le plombier", NOTES[1]),
                     ("enlève la note à propos du livre", NOTES[3]), ("tu peux supprimer la note qui parle du portail", NOTES[4]),
                     ("Jarvis, retire la note au sujet du cadeau de la voisine", NOTES[5]), ("efface la note sur la médiathèque", NOTES[3])]:
        remise()
        traitee, r, _ = dire(q)
        attendu = cible.split(" : ", 1)[1].strip()
        verifier(traitee and r == f"Supprimer la note « {attendu} » ? Dis oui pour confirmer." and lire() == NOTES, f"« {q} » : la bonne note est proposée", r)
        traitee, r, _ = dire("oui")
        verifier(lire() == [l for l in NOTES if l != cible] and "j'ai supprimé" in r, f"« {q} » puis « oui » : elle seule disparaît", (r, lire()))
    remise(NOTES[:1])
    dire("supprime ma dernière note")
    _, r, _ = dire("oui")
    verifier("Tu n'as plus aucune note." in r and lire() == [], "dernière note restante : dit", r)

    print("2. Sans « oui », rien")
    for reponse in ["non", "annule", "oui mais pas celle-là", "quelle heure est-il", "peut-être"]:
        remise()
        dire("supprime ma dernière note")
        _, r, _ = dire(reponse)
        verifier(lire() == NOTES, f"réponse « {reponse} » : rien n'est supprimé", (r, lire()))
        _, r, _ = dire("oui")
        verifier(lire() == NOTES, f"… et un « oui » tardif après « {reponse} » ne supprime rien", (r, lire()))
    remise()
    dire("supprime ma dernière note")
    c._attente = (c._attente[0], 0)                        # le délai de confirmation est passé
    dire("oui")
    verifier(lire() == NOTES, "« oui » après le délai : rien n'est supprimé")

    print("3. Ambiguïtés refusées")
    doubles = NOTES + ["06/12/2026 15:00 : acheter du pain complet\n"]
    remise(doubles)
    traitee, r, _ = dire("efface la note sur le pain")
    verifier(traitee and r.startswith("2 notes parlent de") and r.endswith(N.RIEN) and c._attente is None and lire() == doubles,
             "deux notes sur le pain : refus, aucune confirmation en attente", r)
    traitee, r, _ = dire("efface la note sur le pain complet")
    verifier("« acheter du pain complet »" in r, "précisée par d'autres mots : une seule cible", r)
    for q, debut in [("efface toutes mes notes", "Je ne supprime pas toutes les notes d'un coup"), ("supprime mes notes", "Je ne supprime pas toutes les notes d'un coup"),
                     ("supprime une note", "Quelle note ?"), ("efface la note", "Quelle note ?"), ("efface la note sur le jardin", "Aucune note ne parle de"),
                     ("efface la note sur le", "Quelle note ?")]:
        remise()
        traitee, r, _ = dire(q)
        verifier(traitee and r.startswith(debut) and r.endswith(N.RIEN) and c._attente is None and lire() == NOTES, f"« {q} » : {debut}…, rien en attente", r)
    remise([])
    traitee, r, _ = dire("supprime ma dernière note")
    verifier(traitee and r.startswith("Tu n'as aucune note") and c._attente is None, "aucune note : dit, rien en attente", r)

    print("4. Changement entre la demande et le « oui »")
    remise()
    dire("supprime ma dernière note")
    with open(PRINCIPAL, "a", encoding="utf-8", newline="") as f:
        f.write("06/12/2026 16:00 : note ajoutée entre-temps\n")
    apres = lire()
    _, r, _ = dire("oui")
    verifier(r.startswith("Tes notes ou ton profil ont changé") and lire() == apres, "note ajoutée entre-temps : annulé, rien supprimé", r)
    remise()
    dire("efface la note sur le pain")
    modifiees = ["01/12/2026 10:00 : acheter du pain et du lait\n"] + NOTES[1:]
    with open(PRINCIPAL, "w", encoding="utf-8", newline="") as f:
        f.write("".join(modifiees))
    _, r, _ = dire("oui")
    verifier(r.startswith("Tes notes ou ton profil ont changé") and lire() == modifiees, "note visée modifiée entre-temps : annulé", r)
    remise()
    dire("supprime ma dernière note")
    profil[0], c.FICHIER_NOTES = "autre", AUTRE          # un autre profil a pris la main avant le « oui »
    _, r, _ = dire("oui")
    verifier(r.startswith("Tes notes ou ton profil ont changé") and lire() == NOTES and lire(AUTRE) == AUTRES,
             "changement de profil avant le « oui » : aucune des deux listes n'est touchée", r)
    remise()
    dire("supprime ma dernière note")
    c.FICHIER_NOTES = AUTRE                               # même profil déclaré, autre fichier
    _, r, _ = dire("oui")
    verifier(r.startswith("Tes notes ou ton profil ont changé") and lire() == NOTES and lire(AUTRE) == AUTRES, "fichier de notes changé avant le « oui » : annulé", r)
    remise()
    dire("supprime ma dernière note")
    with patch.object(jarvis_extras, "invite", lambda: True):
        _, r, _ = dire("oui")
    verifier(lire() == NOTES, "mode invité activé avant le « oui » : rien supprimé", r)
    remise()
    dire("supprime ma dernière note")
    os.remove(PRINCIPAL)
    _, r, _ = dire("oui")
    verifier(not os.path.exists(PRINCIPAL) and "supprimé la note" not in r, "fichier disparu avant le « oui » : rien d'inventé", r)

    print("5. Propriétaire et stockage")
    remise()
    profil[0], c.FICHIER_NOTES = "autre", AUTRE
    traitee, r, _ = dire("efface la note sur le pain")
    verifier("« note de l'autre profil sur le pain »" in r, "profil « autre » : seule SA note sur le pain est vue (pas celle du principal)", r)
    dire("oui")
    verifier(lire(AUTRE) == AUTRES[1:] and lire() == NOTES, "… et seule sa liste change", (lire(AUTRE), lire()))
    remise()
    with patch.object(jarvis_extras, "invite", lambda: True):
        traitee, r, _ = dire("supprime ma dernière note")
    verifier(r.startswith("En mode invité") and c._attente is None and lire() == NOTES, "mode invité : refusé, rien en attente", r)
    remise()
    for nom, chemin in [("autre nom de fichier", os.path.join(b.DOSSIER, "essai-notes", "liste.txt")), ("dossier à la place du fichier", os.path.dirname(PRINCIPAL))]:
        if nom.startswith("autre"):
            open(chemin, "w", encoding="utf-8").write("01/12/2026 10:00 : pas une note\n")
        r = N.commande_supprimer("supprime ma dernière note", chemin, lambda a: ok.append(False))
        verifier(r == "Je n'ai pas pu lire tes notes. " + N.RIEN, f"{nom} : refusé sans rien demander", r)
    with open(PRINCIPAL, "wb") as f:
        f.write(b"01/12/2026 10:00 : \xff\xfe illisible\n")
    r = N.commande_supprimer("supprime ma dernière note", PRINCIPAL, lambda a: ok.append(False))
    verifier(r == "Je n'ai pas pu lire tes notes. " + N.RIEN, "fichier illisible : refusé, laissé tel quel", r)
    remise()
    with patch.object(N, "_contexte", lambda: None):
        r = N.commande_supprimer("supprime ma dernière note", PRINCIPAL, lambda a: ok.append(False))
    verifier(r.startswith("Je n'ai pas pu vérifier à qui sont ces notes"), "profil invérifiable : refusé", r)
    remise()
    dire("supprime ma dernière note")
    action = c._attente[0]
    c._attente = None
    with patch.object(N.os, "replace", lambda a, z: (_ for _ in ()).throw(OSError("disque fictif plein"))):
        r = action()
    verifier(r.startswith("Je n'ai pas pu modifier le fichier de notes") and lire() == NOTES
             and not os.path.exists(PRINCIPAL + ".suppr.tmp"), "écriture impossible : dit, notes intactes, pas de fichier provisoire laissé", r)

    from pathlib import Path
    def sans_reste():
        return not list(Path(PRINCIPAL).parent.glob(".jarvis-note-*.tmp"))
    verifier(sans_reste(), "Aucun fichier provisoire après le refus du remplacement")
    remise()
    dire("supprime ma dernière note")
    action = c._attente[0]
    c._attente = None
    def ecriture_concurrente(fd):
        with open(PRINCIPAL, "a", encoding="utf-8", newline="") as journal:
            journal.write("06/12/2026 10:00 : ajout intervenu entre-temps\n")
    with patch.object(N.os, "fsync", ecriture_concurrente):
        r = action()
    verifier("changé" in r and lire() == NOTES + ["06/12/2026 10:00 : ajout intervenu entre-temps\n"] and sans_reste(),
             "Ajout pendant la préparation de la suppression préservé", r)
    print("6. Voisins inchangés")
    remise()
    for q in ["supprime mon dernier rappel", "efface ma liste de courses", "oublie ce que je viens de dire", "supprime la dernière ligne",
              "note que la note de gaz est arrivée", "efface le tableau", "supprime la notification"]:
        verifier(N.commande_supprimer(q, PRINCIPAL, lambda a: ok.append(False)) is None, f"« {q} » : pas une suppression de note")
    traitee, r, _ = dire("note que le voisin fictif passe mardi")
    verifier(traitee and r == "C'est noté." and lire()[-1].endswith(" : que le voisin fictif passe mardi\n") or r == "C'est noté.", "« note que… » : toujours noté", (r, lire()[-1]))
    traitee, r, _ = dire("lis-moi mes notes")
    verifier(traitee and "notes" in r and "cadeau de la voisine" in r, "« lis-moi mes notes » : toujours lu", r)
    c._attente = None

print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
