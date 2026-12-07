# -*- coding: utf-8 -*-
"""Essais des corrections du 04/12/2026 (rapports du Drive). Lancer depuis C:\\Jarvis 2."""
import os
import sys
import queue
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ok = ko = 0


def verif(nom, cond):
    global ok, ko
    if cond:
        ok += 1
    else:
        ko += 1
        print("RATE :", nom)


# (a) voix : file vide -> fin propre, sans exception
import jarvis_voix_flux as V
V.ATTENTE_MAX_S = 0.2
f = V._FluxMP3()
b = bytearray(10)
try:
    n = f.readinto(b)
    verif("voix : file vide renvoie 0", n == 0 and isinstance(f.erreur, TimeoutError))
except queue.Empty:
    verif("voix : plus de queue.Empty", False)
f = V._FluxMP3()
f.ajouter(b"abc")
f.finir()
verif("voix : lecture normale", f.readinto(bytearray(10)) == 3 and f.readinto(bytearray(10)) == 0)

# (b) mise à jour : Errno 22
import jarvis_maj as M
e22 = OSError(22, "Invalid argument", "C:\\x")
verif("maj : errno 22 reconnu", M._ecriture_refusee(e22))
verif("maj : cause antivirus (06/12 : refusé partout = antivirus)", M._cause_de(e22) == "antivirus")
verif("maj : réseau pas confondu", not M._ecriture_refusee(M.urllib.error.URLError("x")))
verif("maj : permission pas confondue", not M._ecriture_refusee(PermissionError(13, "x")))
verif("maj : disque", M._cause_de(OSError(28, "x")) == "disque")
verif("maj : dossiers de secours", len(M._dossiers_secours()) >= 1)
verif("maj : rien", not M._ecriture_refusee(None))

# (d) lignes FAIRE mal formées
import jarvis_actions_ia as A
for rep, attendu in [
    ("FAIR: lance la mise à jour de Jarvis", ["lance la mise à jour de Jarvis"]),
    ("D'accord. FAIR: ouvre Discord", ["ouvre Discord"]),
    ("Voilà.\nFAIRE: mets un minuteur de 10 minutes", ["mets un minuteur de 10 minutes"]),
    ("faire: ajoute du lait", ["ajoute du lait"]),
    ("FAIS: ouvre Spotify", ["ouvre Spotify"]),
    ("Il faut faire : les courses demain.", []),
    ("Je fais ce que je peux.", []),
]:
    verif("lignes : " + rep, A.lignes(rep) == attendu)
verif("retirer FAIR", A.retirer("FAIR: lance la mise à jour de Jarvis") == "")
verif("retirer en ligne", A.retirer("D'accord. FAIR: ouvre Discord") == "D'accord.")
verif("retirer garde le texte", A.retirer("Il faut faire : les courses.") == "Il faut faire : les courses.")

# (f) mémoire pour les assistants
import jarvis_memoire as Me
try:
    t = Me.contexte_assistant("quelle est ma voiture")
    verif("mémoire assistants : texte", isinstance(t, str))
except Exception as e:
    print("mémoire :", e)
    verif("mémoire assistants", False)

# (e) demande à deux versions donnée clairement aux assistants
import jarvis_assistants as As
d = As._demande_claire("« Install mise à jour 2.0 » (autre retranscription possible de la même phrase : « ast installe mise à jour de point zéro »)")
verif("demande claire", d.startswith("Install mise à jour 2.0\n") and "«" not in d)
verif("demande simple inchangée", As._demande_claire("quelle heure") == "quelle heure")

# (c) mise à jour : variantes
for phrase, attendu in [
    ("Install mise à jour 2.0", "mets-toi à jour"),
    ("Installe misageur 2.02", "mets-toi à jour"),
    ("l'install de 0.0", "mets-toi à jour"),
    ("installez deux point zéro deux", "mets-toi à jour"),
    ("tu peux installer le nouveau Jarvis", "mets-toi à jour"),
    ("fais la mise à jour", "mets-toi à jour"),
    ("lance la mise a jour de jarvis", "mets-toi à jour"),
    ("mise a jour de jarvis", "cherche les mises à jour"),
    ("mise à jour", "cherche les mises à jour"),
    ("recherche mise a jour", "cherche les mises à jour"),
    ("est-ce qu'il y a une nouvelle version", "cherche les mises à jour"),
    ("Sur quel site tu vas pour la mise à jour ?", M._REP_SITE),
    ("comment installer Open Jarvis", M._REP_COMMENT),
    ("comment je fais la mise à jour de Jarvis", M._REP_COMMENT),
    ("installe la mise à jour de Windows", None),
    ("mets à jour les pilotes nvidia", "mets à jour les pilotes nvidia"),
    ("lance la mise à jour des pilotes nvidia", None),
    ("quelle heure est-il", "quelle heure est-il"),
    ("installe blender", "installe blender"),
    ("mets 2,5 kilos de farine", "mets 2,5 kilos de farine"),
]:
    r = M._variantes_maj(phrase)
    verif(f"maj « {phrase} » -> {r!r}", r == attendu)

# (c) autres demandes locales
import jarvis_demandes185 as D
for phrase, attendu in [
    ("ouvre les assitants", ("relancer", "ouvre la page assistants des réglages")),
    ("assistant", ("relancer", "ouvre la page assistants des réglages")),
    ("Qu'est l'état de ta mémoire ?", ("relancer", "qu'est-ce que tu as retenu")),
    ("qu'a tu retenue", ("relancer", "qu'est-ce que tu as retenu")),
    ("qu'as-tu retenu", ("relancer", "qu'est-ce que tu as retenu")),
    ("Salt", "dire"), ("test", "dire"), ("test test", "dire"),
    ("tu ne réponds pas quand je te parle ?", "dire"), ("tu écoutes", "dire"), ("tu es en veille", "dire"),
    ("Comment associer Jarvis avec le Claude", "claude"), ("connecte Claude", "claude"),
    ("je veux avoir un échange de conversation avec toi comment faire", "dire"),
    ("mon emploi du temps de cette semaine", ("relancer", "qu'est-ce que j'ai cette semaine")),
    ("cherche dans mes agendas", ("relancer", "quels sont mes rendez-vous")),
    ("tu peux changer de voix", ("relancer", "change de voix")),
    ("tu écoutes quoi comme musique", None),
    ("ajoute un rendez-vous demain à 9 h dans mon agenda", None),
    ("quelle heure est-il", None),
]:
    r = D.reecrire(phrase)
    bon = (r is not None and r[0] == attendu) if isinstance(attendu, str) else (r == attendu)
    verif(f"demande « {phrase} » -> {r!r}", bon)

# (point 1) rien de prévu et aucun agenda relié : Jarvis propose de le relier
import jarvis_foyer as F
import jarvis_agenda as AG
import jarvis_enfant as EN
import jarvis_extras as EX
_avant = (F._evenements, AG.evenements, AG._lien, EN.actif, EX.invite)
try:
    F._evenements = lambda *a, **k: []
    AG.evenements = lambda a, b: []
    EN.actif = lambda: False
    EX.invite = lambda: False
    AG._lien = lambda: None
    r = F.commande_consulter("qu'est-ce que j'ai cette semaine")
    verif(f"agenda pas relié -> {r}", bool(r) and "relie mon agenda" in r)
    AG._lien = lambda: "https://exemple.fr/agenda.ics"
    r = F.commande_consulter("qu'est-ce que j'ai cette semaine")
    verif(f"agenda relié : pas de proposition -> {r}", bool(r) and "relie" not in r)
    EN.actif = lambda: True
    AG._lien = lambda: None
    r = F.commande_consulter("qu'est-ce que j'ai cette semaine")
    verif(f"mode enfant : pas de proposition -> {r}", bool(r) and "relie" not in r)
finally:
    F._evenements, AG.evenements, AG._lien, EN.actif, EX.invite = _avant

# (PC ef2a20) « utilise le bon micro » : commande locale du micro, pas Claude
import jarvis_commandes_base as CB
for phrase in ("utilise le bon micro", "prends le bon micro", "passe sur le bon microphone", "change de micro"):
    verif(f"micro « {phrase} »", bool(CB._MICRO_CHOISIR.search(phrase)))
for phrase in ("le bon micro-ondes est en panne", "utilise le bon moment", "prends un bon café"):
    verif(f"pas le micro « {phrase} »", not CB._MICRO_CHOISIR.search(phrase))

print(f"{ok} réussis, {ko} ratés.")
