# -*- coding: utf-8 -*-
"""2.17 (étude, objectif 17) : la sortie audio par défaut de Windows. PC FICTIF (double en mémoire) : aucune sortie réelle
n'est lue ni changée, aucun réglage ouvert pour de vrai. Mode par défaut : rien n'est changé, les réglages de son sont
proposés. Mode bascule (interrupteur allumé pour l'essai seulement) : cible unique et active, « oui » obligatoire, tout
revérifié au « oui », succès annoncé seulement si Windows confirme, homonymes, absents et débranchés refusés."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
# Les réponses exactes vérifiées ici sont celles du style naturel, également hors de la suite.
os.environ["JARVIS_STYLE_ESSAI"] = "naturel"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
    import jarvis_sortie_windows as W, jarvis_sortie_audio as S, jarvis_audio_choix as A, jarvis_enfant, jarvis_extras
from unittest.mock import patch
c = b.c
ok = []
A._fichier = lambda: os.path.join(b.DOSSIER, "audio_choix_essai.json")
A._source_appareils = lambda: []
ENCEINTES, CASQUE, TELE, USB = "Haut-parleurs (Carte son fictive)", "Casque (Bluetooth Fictif 65)", "TV Fictive (Audio HDMI)", "Casque (USB Fictif Pro)"


class FauxPC:
    """Double du PC : sorties, sortie par défaut, et une bascule dont on choisit le comportement."""
    def __init__(self):
        self.liste = [{"id": "id-enceintes", "nom": ENCEINTES, "etat": W.ACTIVE}, {"id": "id-casque", "nom": CASQUE, "etat": W.ACTIVE},
                      {"id": "id-tele", "nom": TELE, "etat": W.ACTIVE}]
        self.par_defaut, self.ordres, self.mode, self.panne_lecture = "id-enceintes", [], "obeit", False

    def sorties(self):
        if self.panne_lecture:
            raise OSError("pilote audio fictif muet")
        return [dict(s) for s in self.liste]

    def defaut(self):
        if self.panne_lecture:
            raise OSError("pilote audio fictif muet")
        return self.par_defaut

    def basculer(self, ident):
        self.ordres.append(ident)
        if self.mode == "refuse":
            raise OSError("SetDefaultEndpoint failed (fictif)")
        if self.mode == "obeit":
            self.par_defaut = ident
        elif self.mode == "autre":
            self.par_defaut = "id-tele"
        elif self.mode == "puis_muet":
            self.par_defaut, self.panne_lecture = ident, True
        # "sourd" : Windows répond sans erreur mais ne change rien


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:320]})" if not cond else ""), flush=True)


def remise(bascule=True):
    pc = FauxPC()
    W._source, W.BASCULE_ACTIVE, c._attente = pc, bascule, None
    return pc


def dire(q):
    """Par le moteur, sans effacer la confirmation en attente (b.essayer l'efface à chaque phrase)."""
    del b.bloque[:]
    with contextlib.redirect_stdout(io.StringIO()):
        r = c.commande_instantanee([q], annoncer=lambda *a, **k: None)
    return str(r), list(b.bloque)


print("0. Le vrai PC est hors d'atteinte pendant les essais")
for nom, appel in [("lister", lambda: W._Windows().sorties()), ("lire la sortie par défaut", lambda: W._Windows().defaut()),
                   ("basculer", lambda: W._Windows().basculer("id"))]:
    try:
        appel()
        verifier(False, f"{nom} : refusé pendant les essais")
    except PermissionError:
        verifier(True, f"{nom} : refusé pendant les essais")
verifier(W.BASCULE_ACTIVE is False, "l'interrupteur de bascule est éteint par défaut")

print("1. Mode par défaut : rien n'est changé, les réglages sont proposés")
for q in ["change la sortie audio sur le casque", "mets le son sur le casque", "passe l'audio sur les enceintes", "change de sortie audio"]:
    pc = remise(bascule=False)
    r, effets = dire(q)
    verifier(W.RIEN in r and "Veux-tu que j'ouvre les réglages de son de Windows ? Dis oui." in r and not pc.ordres and not effets
             and pc.par_defaut == "id-enceintes" or (q.endswith("enceintes") and "sort déjà sur" in r and not pc.ordres),
             f"« {q} » : aucun ordre, réglages proposés", (r, pc.ordres, effets))
pc = remise(bascule=False)
r, _ = dire("change la sortie audio sur le casque")
verifier(f"Le son du PC sort sur {ENCEINTES}." in r and f"{CASQUE} est disponible" in r and "je ne change pas moi-même" in r, "la sortie actuelle et l'état de la cible sont dits", r)
r, effets = dire("oui")
verifier(effets == ["ouvre : ms-settings:sound"] and "réglages de son" in r and "sort maintenant" not in r and not pc.ordres,
         "« oui » : seuls les réglages de son sont ouverts (simulé), aucun succès de bascule annoncé", (r, effets))
pc = remise(bascule=False)
dire("change la sortie audio sur le casque")
r, effets = dire("non")
verifier(not effets and not pc.ordres, "« non » : rien n'est ouvert", (r, effets))

print("2. Mode bascule : cible unique, « oui », relecture")
for q, ident, nom in [("change la sortie audio sur le casque", "id-casque", CASQUE), ("mets le son sur la télé", "id-tele", TELE),
                      ("bascule la sortie son sur le casque bluetooth", "id-casque", CASQUE)]:
    pc = remise()
    r, effets = dire(q)
    verifier(r == f"Passer le son du PC de {ENCEINTES} à {nom} ? Ma voix ne change pas de sortie. Dis oui pour confirmer." and not pc.ordres and not effets,
             f"« {q} » : la question nomme départ et arrivée, aucun ordre avant le « oui »", r)
    r, effets = dire("oui")
    verifier(pc.ordres == [ident] and pc.par_defaut == ident and r.startswith(f"C'est fait : d'après Windows, le son du PC sort maintenant sur {nom}.") and not effets,
             f"… « oui » : un seul ordre, confirmé par relecture", (r, pc.ordres))
    verifier(("celui de la télé ou de l'écran se règle sur l'appareil" in r) == (ident == "id-tele"), "… la remarque sur le volume n'est dite que pour une télé ou un écran", r)
for reponse in ["non", "annule", "oui mais plus tard", "peut-être"]:
    pc = remise()
    dire("change la sortie audio sur le casque")
    dire(reponse)
    dire("oui")
    verifier(not pc.ordres and pc.par_defaut == "id-enceintes", f"réponse « {reponse} », puis « oui » tardif : aucun ordre")
pc = remise()
dire("change la sortie audio sur le casque")
c._attente = (c._attente[0], 0)
dire("oui")
verifier(not pc.ordres, "« oui » après le délai : aucun ordre")

print("3. Jamais de succès sans confirmation de Windows")
for mode, attendu, defaut_final in [("refuse", f"Windows a refusé de passer le son sur {CASQUE}. " + W.RIEN, "id-enceintes"),
                                    ("sourd", f"Windows n'a pas changé de sortie : le son sort toujours sur {ENCEINTES}.", "id-enceintes"),
                                    ("autre", f"Windows n'a pas confirmé {CASQUE} : le son sort maintenant sur {TELE}.", "id-tele"),
                                    ("puis_muet", f"J'ai demandé à Windows de passer le son sur {CASQUE}, mais je ne peux pas le vérifier.", "id-casque")]:
    pc = remise()
    pc.mode = mode
    dire("change la sortie audio sur le casque")
    r, effets = dire("oui")
    verifier(r.startswith(attendu) and "C'est fait" not in r and pc.ordres == ["id-casque"] and pc.par_defaut == defaut_final
             and r.endswith("Veux-tu que j'ouvre les réglages de son de Windows ? Dis oui.") and not effets,
             f"Windows « {mode} » : dit tel quel, un seul ordre, réglages proposés", (r, pc.ordres))
    r, effets = dire("oui")
    verifier(effets == ["ouvre : ms-settings:sound"] and pc.ordres == ["id-casque"], "… puis « oui » : les réglages s'ouvrent (simulé), pas de second ordre", (r, effets, pc.ordres))

print("4. Homonymes, absents, débranchés")
pc = remise()
pc.liste.append({"id": "id-casque-2", "nom": CASQUE, "etat": W.ACTIVE})
r, _ = dire("change la sortie audio sur le casque")
verifier(r.startswith(f"2 sorties portent le même nom, {CASQUE}") and W.RIEN in r and "réglages de son" in r and not pc.ordres, "deux sorties actives de même nom : refus, réglages proposés", r)
dire("non")
pc = remise()
pc.liste.append({"id": "id-casque-2", "nom": CASQUE, "etat": W.DEBRANCHEE})
r, _ = dire("change la sortie audio sur le casque")
verifier(r.startswith(f"Plusieurs sorties portent le nom {CASQUE}") and not pc.ordres, "homonyme débranché : refus aussi (au « oui », lequel serait actif ?)", r)
dire("non")
pc = remise()
pc.liste.append({"id": "id-usb", "nom": USB, "etat": W.ACTIVE})
r, _ = dire("change la sortie audio sur le casque")
verifier(r.startswith("2 sorties correspondent à « casque »") and c._attente is None and not pc.ordres, "deux casques différents : refus, aucune confirmation ouverte", r)
r, _ = dire("change la sortie audio sur le casque usb")
verifier(USB in r and "Dis oui pour confirmer." in r, "précisé par un mot du nom : une seule cible", r)
dire("non")
for etat, dit in [(W.DEBRANCHEE, "est débranchée"), (W.DESACTIVEE, "est désactivée dans Windows"), (W.ABSENTE, "n'est plus présente")]:
    pc = remise()
    pc.liste[1]["etat"] = etat
    r, _ = dire("change la sortie audio sur le casque")
    verifier(r.startswith(f"{CASQUE} {dit}") and W.RIEN in r and c._attente is None and not pc.ordres, f"cible {etat} : dit, aucune confirmation ouverte", r)
pc = remise()
pc.liste = pc.liste[:1]
r, _ = dire("change la sortie audio sur le casque")
verifier(r.startswith("Je ne vois pas de sortie qui corresponde à « casque »") and ENCEINTES in r and not pc.ordres, "cible inconnue : dit avec les sorties disponibles", r)
dire("non")
pc = remise()
r, _ = dire("change la sortie audio sur les enceintes")
verifier(r == f"Le son du PC sort déjà sur {ENCEINTES}. " + W.RIEN and c._attente is None, "déjà la sortie par défaut : dit, rien demandé", r)
pc = remise()
pc.panne_lecture = True
r, _ = dire("change la sortie audio sur le casque")
verifier(r.startswith("Je n'arrive pas à lire les sorties audio de Windows.") and not pc.ordres, "Windows muet : dit, réglages proposés", r)
dire("non")

print("5. Changement entre la demande et le « oui »")
for nom, modifier in [("la cible est débranchée", lambda pc: pc.liste[1].update(etat=W.DEBRANCHEE)),
                      ("la cible disparaît", lambda pc: pc.liste.pop(1)),
                      ("la sortie par défaut a changé entre-temps", lambda pc: setattr(pc, "par_defaut", "id-tele")),
                      ("un homonyme est branché", lambda pc: pc.liste.append({"id": "id-casque-2", "nom": CASQUE, "etat": W.ACTIVE})),
                      ("la cible a changé de nom", lambda pc: pc.liste[1].update(nom="Casque (autre appareil fictif)"))]:
    pc = remise()
    dire("change la sortie audio sur le casque")
    modifier(pc)
    avant = pc.par_defaut
    r, _ = dire("oui")
    verifier(r == "Les sorties audio ont changé depuis ta demande. " + W.RIEN and not pc.ordres and pc.par_defaut == avant, f"{nom} : annulé, aucun ordre", r)
for nom, cible, fonction in [("mode invité", jarvis_extras, "invite"), ("profil enfant", jarvis_enfant, "actif")]:
    pc = remise()
    with patch.object(cible, fonction, lambda: True):
        r = W.demande("casque")
    verifier(r.startswith("Ce réglage vaut pour tout le PC") and not pc.ordres, f"{nom} : refusé dès la demande", r)
    pc = remise()
    W.demande("casque")
    action = c._attente[0]
    c._attente = None
    with patch.object(cible, fonction, lambda: True):
        r = action()
    verifier(r.startswith("Ce réglage vaut pour tout le PC") and not pc.ordres, f"{nom} activé avant le « oui » : refusé", r)

import jarvis_profils
for bascule in (False, True):
    pc = remise(bascule)
    with patch.object(jarvis_profils, "actif", return_value="profil1"):
        W.demande("casque")
        action = c._attente[0]
        c._attente = None
    with patch.object(jarvis_profils, "actif", return_value="profil2"), patch.object(W.os,"startfile") as ouvrir:
        r = action()
        verifier("profil" in r and not pc.ordres and not ouvrir.called, "profil différent au oui, rien modifié", r)
for module, fonction in [(jarvis_enfant,"actif"),(jarvis_extras,"invite")]:
    pc = remise(False)
    with patch.object(module,fonction,return_value=True), patch.object(pc,"sorties") as lire:
        r = W.demande("casque")
        verifier("profil enfant" in r and not lire.called and c._attente is None,"mode réel restreint, aucune consultation",r)
print("6. Volume de la télé, volume du PC, voix de Jarvis : chacun reste à sa place")
pc = remise()
for q in ["monte le son de la télé", "mets le volume de la télé à 20", "baisse le son", "mets le volume à 30", "coupe le son de la télé",
          "monte le son du pc", "mets le son à fond", "le son de la télé est trop fort", "allume la télé", "mets la télé sur la une"]:
    verifier(S.commande(q) is None and not pc.ordres and c._attente is None, f"« {q} » : pas une demande de sortie audio")
r, effets = dire("mets le son du pc sur la télé")
verifier(r.startswith("Quel appareil veux-tu régler, le PC ou la télévision ?") and not pc.ordres and not effets,
         "« mets le son du pc sur la télé » : la question existante PC ou télévision est conservée, aucun ordre", r)
c._attente = None
A._source_appareils = lambda: [{"index": 0, "hostapi": 0, "name": CASQUE, "max_input_channels": 0, "max_output_channels": 2}]
r = S.commande("mets ta voix sur le casque")
verifier(r and "ma voix sort maintenant sur " + CASQUE in r and not pc.ordres and pc.par_defaut == "id-enceintes", "« mets ta voix sur le casque » : la voix seule, la sortie de Windows intacte", r)
r, _ = dire("change la sortie audio sur le casque")
verifier("Ma voix ne change pas de sortie." in r, "la question de bascule dit que la voix ne bouge pas", r)
dire("non")
W._source, W.BASCULE_ACTIVE, c._attente = None, False, None

print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
