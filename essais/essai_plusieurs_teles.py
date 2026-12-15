# -*- coding: utf-8 -*-
"""Plusieurs télés : la bonne télé reçoit l'ordre. Rien n'est envoyé aux vraies télés ; les télés de l'essai
sont inventées (Marie, salon) et le vrai tele/teles.json n'est ni lu ni modifié."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_tele as tv
import jarvis_web
import jarvis_commandes

jarvis_web.ouvrir_devant = lambda *a, **k: None
import jarvis_caractere
jarvis_caractere.actif = lambda: False   # pas de « Chef » ajouté au hasard selon les réglages du PC
SALON = {"nom": "du salon", "appareil": "player", "defaut": True, "mots": ["salon"]}
CHAMBRE = {"nom": "de la chambre de Marie", "appareil": "TeleTest", "associee": True,
           "mots": ["chambre de marie", "marie"]}
tv.teles = lambda: [SALON, CHAMBRE]
envoye, outils = [], []
tv.executer = lambda actions, tele=None: (envoye.append((tele["appareil"] if tele else "player", actions)) or (True, ""))
tv._lancer_outil = lambda nom, *arguments: outils.append((nom, arguments))
erreurs = 0


def verifie(nom, ok):
    global erreurs
    print(("OK   " if ok else "ERREUR ") + nom)
    erreurs += not ok


cas = [("allume la télé", "player", [("allumer", True)], "J'allume la télé. Je l'ai lancé, mais je ne peux pas le confirmer."),
       ("allume la télé du salon", "player", [("allumer", True)], "J'allume la télé. Je l'ai lancé, mais je ne peux pas le confirmer."),
       ("allume la télé de la chambre de Marie", "TeleTest", [("allumer", True)], "J'allume la télé de la chambre de Marie. Je l'ai lancé, mais je ne peux pas le confirmer."),
       ("Jarvis, éteins la télé de Marie.", "TeleTest", [("allumer", False)], "J'éteins la télé de la chambre de Marie. Je l'ai lancé, mais je ne peux pas le confirmer."),
       ("mets France 2 sur la télé de la chambre de Marie", "TeleTest", [("allumer", True), ("touche", "KEYCODE_2")],
        "Je mets la chaîne 2, sur la télé de la chambre de Marie. Je l'ai lancé, mais je ne peux pas le confirmer."),
       ("monte le son de la télé dans la chambre de Marie", "TeleTest", [("touche", "KEYCODE_VOLUME_UP")] * 3,
        "Je monte le son de la télé de la chambre de Marie. Je l'ai lancé, mais je ne peux pas le confirmer."),
       ("lance Netflix sur la télé de Marie", "TeleTest", [("allumer", True), ("appli", "com.netflix.ninja")], None),
       ("mets la chaîne 6", "player", [("allumer", True), ("touche", "KEYCODE_6")], "Je mets la chaîne 6. Je l'ai lancé, mais je ne peux pas le confirmer.")]
for phrase, appareil, actions, reponse in cas:
    envoye.clear()
    r = jarvis_commandes.commande_instantanee([phrase])
    verifie(f"« {phrase} » -> {r} {envoye}", envoye == [(appareil, actions)] and (reponse is None or r == reponse))
for phrase, attendu in [("associe la télé", ("jarvis_associer_tele.py", ())),
                        ("associe la télé de la chambre de Marie", ("jarvis_associer_tele.py", ("TeleTest",)))]:
    outils.clear()
    r = jarvis_commandes.commande_instantanee([phrase])
    verifie(f"« {phrase} » -> {outils} {r}", outils == [attendu])
envoye.clear()
r = tv.commande("allume la télé de marie", enfant=True)
verifie(f"mode enfant : pas d'allumage -> {r}", "parent" in (r or "") and not envoye)
verifie("sans réglage : une seule télé", (lambda: (setattr(tv, "teles", lambda: []), tv.tele_nommee("allume la télé du salon"))[1])()
        == (None, "allume la télé du salon"))
# 1.85 (chantier 11) : l'allumage et l'extinction sont vérifiés avec l'état que la télé annonce
def faux(etat):
    def f(actions, tele=None):
        tv._dernier_etat["allumee"] = etat
        return True, ""
    return f
for etat, phrase, attendu in [(True, "allume la télé", "C'est fait, la télé est allumée."),
                              (False, "éteins la télé", "C'est fait, la télé est éteinte."),
                              (False, "allume la télé", "Échec : j'ai envoyé l'ordre, mais la télé ne s'est pas allumée."),
                              (True, "éteins la télé", "Échec : j'ai envoyé l'ordre, mais la télé est toujours allumée."),
                              (None, "allume la télé", "J'allume la télé. Je l'ai lancé, mais je ne peux pas le confirmer."),
                              (True, "allume la télé de marie", "C'est fait, la télé de la chambre de Marie est allumée.")]:
    tv.teles = lambda: [SALON, CHAMBRE]
    tv.executer = faux(etat)
    r = tv.commande(phrase)
    verifie(f"vérifié ({etat}) « {phrase} » -> {r}", r == attendu)
tv.executer = faux(True)
r = tv.commande("monte le son de la télé")
verifie(f"volume : non vérifiable -> {r}", r == "Je monte le son de la télé. Je l'ai lancé, mais je ne peux pas le confirmer.")
r = tv.commande("chaîne suivante sur la télé de marie")
verifie(f"chaîne : non vérifiable, avec la télé nommée -> {r}",
        r == "Chaîne suivante, sur la télé de la chambre de Marie. Je l'ai lancé, mais je ne peux pas le confirmer.")
verifie("jamais « c'est fait » pour une action non vérifiable", "C'est fait" not in (tv.commande("coupe le son de la télé") or "x"))
print("erreurs :", erreurs)
sys.exit(1 if erreurs else 0)
