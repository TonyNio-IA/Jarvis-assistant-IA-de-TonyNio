# -*- coding: utf-8 -*-
"""Essai de l'envoi de mails SANS rien envoyer : contacts inventés, envoi remplacé par un faux.
Avec --contacts : lit aussi le vrai dossier « Envoyés » (affiche seulement le nombre de contacts)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_mails as m
import jarvis_commandes

erreurs = 0


def verifie(nom, ok):
    global erreurs
    print(("OK   " if ok else "ERREUR ") + nom)
    erreurs += not ok


m._contacts.update(quand=10 ** 12, liste=[("Marie Dupont", "marie.dupont@exemple.fr", 12),
                                          ("", "leo.martin@exemple.fr", 5),
                                          ("Alex Durand", "alex@exemple.fr", 3),
                                          ("Alex Petit", "a.petit@exemple.fr", 2),
                                          ("Sophie ❤️ Robert", "sophie@exemple.fr", 1)])
m.identifiants = lambda cible=m.CIBLE: ("moi@exemple.fr", "faux")
envois = []
m.envoyer = lambda *a: envois.append(a) or "envoyé (faux)"
attente = []


def confirmer(action):
    attente.append(action)


cas = [
    ("Envoie un mail à Marie pour lui dire que je serai en retard ce soir.", "marie.dupont@exemple.fr", "Je serai en retard ce soir."),
    ("écris un mail à Marie : on mange à 20 heures", "marie.dupont@exemple.fr", "On mange à 20 heures."),
    ("envoie un mail à Léo pour lui demander s'il vient samedi", "leo.martin@exemple.fr", "Est-ce que tu viens samedi ?"),
    ("envoie un mail à Marie Dupont et dis-lui que le colis est arrivé", "marie.dupont@exemple.fr", "Le colis est arrivé."),
    ("Envoie-moi un mail pour me rappeler d'appeler le garage.", "moi@exemple.fr", "Penser à appeler le garage."),
    ("envoie-moi un mail pommes me faire penser à acheter du pain", "moi@exemple.fr", "Penser à acheter du pain."),
    ("Envoie-moi un mail pour ne pas oublier de sortir les poubelles.", "moi@exemple.fr", "Penser à sortir les poubelles."),
    ("Envoie un mail à Sophie pour lui dire d'acheter du pain.", "sophie@exemple.fr", "Sophie Robert : « Pense à acheter du pain. »"),
    ("envoie un mail à Marie pour lui demander si elle a fini", "marie.dupont@exemple.fr", "Est-ce que tu as fini ?"),
]
import jarvis_mails_suite                                    # 2.23 : le ton choisi une fois par personne (ici : « tu »)
jarvis_mails_suite._tons = lambda: {a: "tu" for _p, a, _m in cas}
for phrase, adresse, message in cas:
    attente.clear()
    r = m.commande_envoi(jarvis_commandes._propre(phrase), phrase, confirmer)
    bon = bool(r) and len(attente) == 1 and m._envoi_attente.get("adresse") == adresse and "Dis oui" in r
    if message:
        bon = bon and message in r
    verifie(f"« {phrase} » -> {r}", bon)

for phrase, attendu in [("envoie un mail à Alex pour lui dire bonjour", "plusieurs"),
                        ("envoie un mail à Bernard pour lui dire bonjour", "Je ne trouve pas d'adresse"),
                        ("envoie un mail à Marie", "Que veux-tu"),
                        ("envoie un mail", "Que veux-tu")]:
    attente.clear()
    r = m.commande_envoi(jarvis_commandes._propre(phrase), phrase, confirmer)
    verifie(f"« {phrase} » -> {r}", bool(r) and attendu in r and not attente)

r = m.commande_envoi("envoie un mail à marie pour lui dire coucou", "x", confirmer, enfant=True)
verifie("refus en mode enfant", "réservé aux parents" in r)
r = m.commande_envoi("envoie un mail à marie pour lui dire coucou", "x", confirmer, invite=True)
verifie("refus en mode invité", "invité" in r)
for phrase in ["lis-moi mes mails", "est-ce que j'ai des nouveaux mails", "envoie un message à Marie"]:
    verifie(f"« {phrase} » n'est pas un envoi", m.commande_envoi(jarvis_commandes._propre(phrase), phrase, confirmer) is None)
verifie("rien n'est parti sans « oui »", not envois)

# Le « oui » déclenche l'envoi préparé (faux envoi)
r = jarvis_commandes.commande_instantanee(["envoie un mail à Marie pour lui dire que je serai en retard"])
verifie(f"commande complète -> {r}", "Dis oui" in (r or "") or "Dites oui" in (r or ""))
r = jarvis_commandes.commande_instantanee(["oui"])
verifie(f"« oui » -> {r}", r == "envoyé (faux)" and len(envois) == 1 and envois[0][0] == "marie.dupont@exemple.fr")

# ---- 04/12/2026 (PC ef2a20) : mail en plusieurs fois, adresse donnée, texte collé ----
import time as _t


def neuf():
    attente.clear()
    m._brouillon.update(qui="", adresse="", message="", demande=False, quand=0.0)


def suite(phrase, **k):
    return m.commande_suite_envoi(jarvis_commandes._propre(phrase), phrase, confirmer, **k)


def envoi(phrase, **k):
    return m.commande_envoi(jarvis_commandes._propre(phrase), phrase, confirmer, **k)


# adresse dans la demande, écrite ou dite
for phrase, adresse in [("envoie un mail à daniel@gmail.com pour lui dire que j'ai reçu les chaussures", "daniel@gmail.com"),
                        ("Envoie un mail à Daniel daniel.martin@orange.fr pour lui dire merci", "daniel.martin@orange.fr"),
                        ("envoie un mail à daniel arobase gmail point com pour lui dire merci", "daniel@gmail.com"),
                        ("envoie un mail à jean point paul arobase free point fr pour lui dire merci", "jean.paul@free.fr"),
                        ("redige un mail à daniel@gmail.com pour lui dire merci", "daniel@gmail.com")]:
    neuf()
    r = envoi(phrase)
    verifie(f"adresse donnée « {phrase} » -> {r}", bool(r) and len(attente) == 1 and m._envoi_attente.get("adresse") == adresse and "Dis oui" in r)

# introuvable, puis « voici son adresse » : le mail est complété (et attend « oui »)
neuf()
r = envoi("envoie un mail à Daniel pour lui dire que j'ai bien reçu mes chaussures")
verifie(f"Daniel introuvable : on demande son adresse -> {r}", "Donne-moi son adresse" in r and not attente)
verifie("  plus de renvoi vers l'iPhone seulement", "iPhone" not in r)
r = suite("voici son adresse daniel@gmail.com")
verifie(f"« voici son adresse » -> {r}", bool(r) and len(attente) == 1 and m._envoi_attente.get("adresse") == "daniel@gmail.com"
        and "chaussures" in r and "Dis oui" in r)
verifie("  brouillon vidé après", not m._brouillon["quand"])
neuf()
envoi("envoie un mail à Daniel pour lui dire merci pour tout")
for phrase in ("son adresse est daniel arobase gmail point com", "c'est daniel@gmail.com", "daniel@gmail.com",
               "l'adresse : daniel@gmail.com"):
    attente.clear()
    m._brouillon.update(qui="Daniel", adresse="", message="Merci pour tout.", demande=False, quand=_t.time())
    r = suite(phrase)
    verifie(f"  suite « {phrase} » -> {r}", bool(r) and len(attente) == 1 and m._envoi_attente.get("adresse") == "daniel@gmail.com")

# « envoie un mail à Marie » puis « dis-lui que … »
neuf()
r = envoi("envoie un mail à Marie")
verifie(f"destinataire seul -> {r}", "Que veux-tu" in r and m._brouillon["qui"])
r = suite("dis-lui que je serai en retard")
verifie(f"« dis-lui que … » -> {r}", bool(r) and len(attente) == 1 and m._envoi_attente.get("adresse") == "marie.dupont@exemple.fr"
        and "Je serai en retard." in r)

# texte collé + « envoie ce mail à … »
neuf()
texte = ("Bonjour Daniel, J'espère que tu vas bien. Je voulais juste te dire que j'ai bien reçu mes chaussures. "
         "Merci beaucoup. Pourrais-tu envoyer ce mail à daniel@gmail.com")
r = suite(texte)
verifie(f"texte collé + « envoyer ce mail à » -> {str(r)[:90]}", bool(r) and len(attente) == 1
        and m._envoi_attente.get("adresse") == "daniel@gmail.com" and "chaussures" in r)
verifie("  pas de second « Bonjour, » ajouté", m._envoi_attente.get("corps", "").startswith("Bonjour Daniel"))
neuf()
r = suite("Bonjour Daniel, j'ai bien reçu mes chaussures, merci beaucoup. Pourrais-tu m'envoyer ce mail")
verifie(f"texte collé sans destinataire : on demande à qui -> {r}", "À qui" in r and not attente)
r = suite("voici son adresse daniel@gmail.com")
verifie(f"  puis l'adresse -> {str(r)[:80]}", bool(r) and len(attente) == 1 and m._envoi_attente.get("adresse") == "daniel@gmail.com")

# ce qui ne doit PAS être pris
neuf()
for phrase in ("lis le dernier mail de Paul et envoie le mail à Marie", "envoie le mail", "quelle heure est-il",
               "daniel@gmail.com", "voici son adresse daniel@gmail.com", "dis-lui que je serai en retard",
               "ouvre gmail.com", "cherche le mail de la banque et envoie le mail à Marie"):
    verifie(f"pas pris sans mail commencé : « {phrase} »", suite(phrase) is None and not attente)
neuf()
m._brouillon.update(qui="Daniel", adresse="", message="Merci.", demande=False, quand=_t.time() - m.BROUILLON_DUREE - 1)
verifie("brouillon trop vieux (5 min) : oublié", suite("voici son adresse daniel@gmail.com") is None)
neuf()
m._brouillon.update(qui="Daniel", adresse="", message="Merci.", demande=False, quand=_t.time())
verifie("mode enfant : la suite n'envoie rien", suite("voici son adresse daniel@gmail.com", enfant=True) is None and not attente)
verifie("mode enfant : texte collé refusé", "réservé aux parents" in suite(texte, enfant=True))
verifie("mode invité : texte collé refusé", "invité" in suite(texte, invite=True))
verifie("toujours rien de parti sans « oui »", not envois[1:] if envois else True)
envois_avant = len(envois)

# chemin complet : demande, adresse, « oui »
neuf()
jarvis_commandes.commande_instantanee(["envoie un mail à Daniel pour lui dire que j'ai reçu les chaussures"])
r = jarvis_commandes.commande_instantanee(["voici son adresse daniel@gmail.com"])
verifie(f"cascade : adresse donnée après -> {r}", "Dis oui" in (r or "") or "Dites oui" in (r or ""))
r = jarvis_commandes.commande_instantanee(["oui"])
verifie(f"cascade : « oui » -> {r}", r == "envoyé (faux)" and len(envois) == envois_avant + 1 and envois[-1][0] == "daniel@gmail.com")

if "--contacts" in sys.argv:
    import importlib
    importlib.reload(m)
    liste = m.contacts(forcer=True)
    verifie(f"contacts lus dans « Envoyés » : {len(liste)}", isinstance(liste, list))
print("erreurs :", erreurs)
sys.exit(1 if erreurs else 0)
