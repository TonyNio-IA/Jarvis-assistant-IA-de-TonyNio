"""Essai 2.14 point 3 : le contexte conversationnel (jarvis_contexte). Rien n'est exécuté : on vérifie ce qui est réécrit."""
import os
import sys
import time

ici = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(ici))
sys.path.insert(0, ici)
import bac_a_sable as b          # applique le bac à sable avant de charger Jarvis
import jarvis_contexte as C

ok = []


def verifier(bon, texte):
    ok.append(bool(bon))
    print(("OK    " if bon else "ECHEC ") + texte)


TELE = "Monte le son de la télé de cinq"


def r(phrase, dernier=TELE, age=10, pd="", pa="", meteo=False):
    return C.reecrire(phrase, dernier, age, pd, pa, meteo)


# --- réglages : « encore », « un peu », même sens que la dernière commande, ou le sens demandé
verifier(r("Encore deux") == ("commande", "monte le son de la télé de 2"), "« encore deux » : même télé, deux de plus")
verifier(r("Encore un peu") == ("commande", "monte le son de la télé de 2"), "« encore un peu » sur la télé : 2")
verifier(r("Un peu plus fort") == ("commande", "monte le son de la télé de 2"), "« un peu plus fort »")
verifier(r("Un peu moins fort") == ("commande", "baisse le son de la télé de 2"), "« un peu moins fort » : le sens change")
verifier(r("Baisse encore de trois") == ("commande", "baisse le son de la télé de 3"), "« baisse encore de trois »")
verifier(r("Encore un peu", "monte le son de dix") == ("commande", "monte le son"), "« encore un peu » sur le PC : le pas habituel")
verifier(r("Encore trois", "Jarvis, monte le son de la télé du salon de cinq") == ("commande", "monte le son de la télé du salon de 3"),
         "le nom de la télé est gardé, « Jarvis » enlevé")
# --- « fais pareil » : seulement les réglages anodins
verifier(r("Fais pareil") == ("commande", TELE), "« fais pareil » après un réglage du son : répété")
verifier(r("Fais pareil", "chaîne suivante") == ("commande", "chaîne suivante"), "« fais pareil » après « chaîne suivante »")
for sensible in ["Éteins l'ordinateur", "Redémarre le PC", "Envoie un message à Marie", "Supprime le dossier photos", "Achète des piles"]:
    v = r("Fais pareil", sensible)
    verifier(v and v[0] == "reponse", f"« fais pareil » après « {sensible} » : on demande, on ne rejoue pas")
    v = r("Encore", sensible)
    verifier(v is None, f"« encore » après « {sensible} » : rien n'est réécrit")
# --- pronoms
verifier(r("Éteins-la", "Allume la télé du salon") == ("commande", "éteins la télé du salon"), "« éteins-la » : la télé du salon")
verifier(r("Allume-la", "Éteins la télé") == ("commande", "allume la télé"), "« allume-la » : la télé")
verifier(r("Ferme-le", "Ouvre Chrome") == ("commande", "ferme chrome"), "« ferme-le » : Chrome")
v = r("Ferme-le", "Quelle heure est-il")
verifier(v and v[0] == "reponse", "« ferme-le » sans objet connu : on demande")
verifier(r("Éteins-la", "Ouvre Chrome")[0] == "commande" and r("Éteins-la", "Ouvre Chrome")[1] == "ferme chrome",
         "« éteins-la » après une application : on la ferme")
# --- l'autre, comme avant
v = r("Non, l'autre", "Ouvre Chrome")
verifier(v and v[0] == "reponse" and "Quel autre" in v[1], "« non, l'autre » : jamais deviné, on demande")
verifier(r("Remets comme avant", "Mets le volume à soixante", 30) == ("commande", "annule ta dernière action"),
         "« remets comme avant » : passe par l'annulation (avec sa confirmation)")
v = r("Remets comme avant", TELE, 30)
verifier(v and v[0] == "reponse" and "ancien volume" in v[1], "« remets comme avant » pour la télé : honnête")
verifier(r("Remets comme avant", "Ouvre Chrome", 30) is None, "« remets comme avant » sans réglage : chemin habituel")
# --- météo
verifier(r("Et à Marseille ?", "", None, meteo=True) == ("commande", "quel temps fait-il à marseille"), "« et à Marseille ? » après la météo")
verifier(r("Et à Saint-Étienne", "", None, meteo=True) == ("commande", "quel temps fait-il à saint etienne"), "ville avec trait d'union")
for non_ville in ["Et demain ?", "Et à plus tard", "Et à tout à l'heure", "Et à ce soir"]:
    verifier(r(non_ville, "", None, meteo=True) is None, f"« {non_ville} » n'est pas une ville")
verifier(r("Et à Marseille ?", "", None, meteo=False) is None, "pas de météo récente : rien")
# --- expiration, profils, absence de contexte
verifier(r("Encore deux", age=500) is None, "contexte expiré : rien")
verifier(r("Encore deux", dernier="") is None, "aucun contexte : rien")
verifier(r("Encore deux", pd="marie", pa="") is None, "jamais de contexte d'un autre profil")
verifier(r("Éteins-la", "Allume la télé", pd="", pa="marie") is None, "idem pour un pronom")
verifier(r("Remets comme avant", "Mets le volume à soixante", 30, "marie", "") is None, "idem pour « comme avant »")
verifier(r("Encore deux", "Ouvre Chrome") is None, "« encore » sans réglage avant : chemin habituel")
verifier(r("Ouvre Chrome") is None and r("Mets la musique") is None and r("Monte le son de cinq") is None, "phrases ordinaires intactes")
# --- vitesse
debut = time.perf_counter()
for _ in range(2000):
    r("Ouvre Chrome")
    r("Encore deux")
ms = (time.perf_counter() - debut) * 1000 / 4000
verifier(ms < 0.5, f"coût par phrase : {ms:.3f} ms (< 0,5 ms)")
print(f"\n{sum(ok)}/{len(ok)} vérifications réussies")
sys.exit(0 if all(ok) else 1)
