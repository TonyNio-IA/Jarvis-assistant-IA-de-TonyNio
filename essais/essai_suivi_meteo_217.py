# -*- coding: utf-8 -*-
"""2.17, retours des rapports 2.16 : la suite d'une demande de météo garde la ville ET le jour, y compris quand on se
reprend (« non, demain », « pas Valfictif, Bourgfictif ») et après un changement de profil. Villes FICTIVES, service météo
et service des villes simulés : aucune requête, aucune localisation, données dans un dossier provisoire."""
import datetime, os, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="essai_meteo_")
os.environ.setdefault("JARVIS_JOURNAL_ESSAI", os.path.join(os.environ["JARVIS_DONNEES_ESSAI"], "journal.txt"))
os.environ.setdefault("JARVIS_STYLE_ESSAI", "naturel")
racine = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, racine)
sys.path.insert(0, os.path.join(racine, "tests"))
import bac_a_sable as bac
import jarvis_comprendre as K
import jarvis_contexte as X
c = bac.c
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

# ------------------------------------------------------------------ 1. la ville et le jour dits dans la demande
for q, attendu in (("la météo de valfictif demain", ("valfictif", "demain")),
                   ("donne-moi la météo de Bourgfictif", ("Bourgfictif", "")),
                   ("météo pour Val-sur-Rive", ("Val-sur-Rive", "")),
                   ("la météo d'Annefictive après-demain", ("Annefictive", "après-demain")),
                   ("météo de La Rochefictive", ("La Rochefictive", "")),
                   ("quel temps fait-il du côté de Nantfictif", ("Nantfictif", "")),
                   ("la météo de la journée sur Valfictif et ses alentours", ("Valfictif", "")),
                   ("quel temps fait-il demain à Valfictif", ("Valfictif", "demain"))):
    verifier(K._contexte_meteo(q) == attendu, f"« {q} » : {attendu}", str(K._contexte_meteo(q)))
for q in ("météo de la semaine", "météo du jour", "météo pour demain", "météo de demain", "météo pour ce week-end",
          "météo de cette nuit", "météo pour la journée", "météo pour les prochains jours", "quelle météo pour moi",
          "météo de chez moi", "météo d'ici", "météo de la maison", "quel temps fait-il à la maison", "météo de ma ville",
          "il y a du vent", "à quelle heure va-t-il pleuvoir", "météo à midi"):
    verifier(not K._contexte_meteo(q)[0], f"« {q} » : aucune ville (le domicile)", str(K._contexte_meteo(q)))

# ------------------------------------------------------------------ 2. la suite, fonction par fonction
profil = {"id": ""}
K._profil_en_cours = lambda: profil["id"]
propre = lambda x: str(x).lower()
def sujet(ville, jour, age=0.0, qui=""):
    K._sujet.update(nom="meteo", quand=time.time() - age, profil=qui, ville=ville, jour=jour)
def suite(phrase, dernier="", age=None, profil_dernier="", jour=None):
    recente = K._sujet.get("nom") == "meteo" and K._sujet.get("profil", "") == profil["id"]
    r = X.reecrire(phrase, dernier, age, profil_dernier, profil["id"], recente, K._sujet.get("jour", "") if jour is None else jour)
    return r[1] if r else None

sujet("Valfictif", "demain")
for phrase, attendu in (("non, demain", "quel temps fait-il demain à Valfictif"),
                        ("non pour demain", "quel temps fait-il demain à Valfictif"),
                        ("plutôt après-demain", "quel temps fait-il après-demain à Valfictif"),
                        ("non, aujourd'hui", "quel temps fait-il à Valfictif"),
                        ("et à Bourgfictif ?", "quel temps fait-il demain à bourgfictif"),
                        ("non, à Bourgfictif", "quel temps fait-il demain à bourgfictif"),
                        ("et à Bourgfictif aujourd'hui", "quel temps fait-il à bourgfictif"),
                        ("et après-demain à Bourgfictif", "quel temps fait-il après-demain à bourgfictif"),
                        ("pas Valfictif, Bourgfictif", "quel temps fait-il demain à bourgfictif"),
                        ("pas à Valfictif mais à Bourgfictif", "quel temps fait-il demain à bourgfictif"),
                        ("je voulais dire Bourgfictif", "quel temps fait-il demain à bourgfictif"),
                        ("non je parlais de Bourgfictif", "quel temps fait-il demain à bourgfictif"),
                        ("et à la maison ?", "quel temps fait-il demain"),
                        ("et chez moi", "quel temps fait-il demain")):
    verifier(suite(phrase) == attendu, f"après « demain à Valfictif », « {phrase} » : {attendu}", str(suite(phrase)))
for phrase in ("non merci", "non rien", "c'est bon", "c'est tout", "je veux dire oui", "à quelle heure", "pas mal",
               "pas Autreville, Bourgfictif", "et demain", "pour demain", "et à demain", "non"):
    verifier(suite(phrase) is None, f"« {phrase} » : pas une suite de météo ici", str(suite(phrase)))
K._sujet.update(nom=None)
for phrase in ("non, demain", "je voulais dire Bourgfictif", "et à la maison"):
    r = X.reecrire(phrase, "", None, "", "", False, "")
    verifier(r is None, f"sans météo récente, « {phrase} » n'est pas réécrit", str(r))

# « et demain ? », « et ce soir ? » : jarvis_comprendre.suivi
sujet("Valfictif", "demain")
for phrase, attendu in (("et aujourd'hui", "quel temps fait-il à Valfictif"), ("et pour après-demain ?", "quel temps fait-il après-demain à Valfictif"),
                        ("et ce soir ?", "quel temps fait-il ce soir à Valfictif"), ("et ce week-end", "quel temps fait-il ce week-end à Valfictif"),
                        ("et lundi ?", "quel temps fait-il lundi à Valfictif")):
    verifier(K.suivi([phrase], propre) == [attendu], f"« {phrase} » garde la ville : {attendu}", str(K.suivi([phrase], propre)))
K._sujet.update(nom="date", quand=time.time(), profil="")
verifier(K.suivi(["et ce soir"], propre) is None and K.suivi(["et demain"], propre) == ["quelle est la date de demain"],
         "après la date : « et ce soir ? » n'est pas de la météo, « et demain ? » reste la date")
# la pluie demandée seule est un sujet météo quand la réponse en est une
K._sujet.update(nom=None)
K.noter_sujet(["est-ce qu'il va pleuvoir demain à valfictif"], "Demain à Valfictif : pas de pluie prévue.", propre)
verifier(K._sujet["nom"] == "meteo" and K._sujet["ville"] == "valfictif" and K._sujet["jour"] == "demain",
         "« va-t-il pleuvoir demain à Valfictif » est retenu comme météo (ville, jour)", str(K._sujet))
K._sujet.update(nom=None)
K.noter_sujet(["il fait combien de pouces cet écran", "la température du four"], "Cet écran fait 27 pouces.", propre)
verifier(K._sujet["nom"] is None, "une réponse qui n'est pas de la météo ne crée pas de sujet météo", str(K._sujet))

# ------------------------------------------------------------------ 3. changement de profil
sujet("Valfictif", "demain", qui="")
profil["id"] = "invite"
verifier(suite("et à Bourgfictif ?") is None and suite("non, demain") is None and K.suivi(["et demain"], propre) is None,
         "autre profil : la météo du premier n'est jamais reprise (ville, jour)")
sujet("Bourgfictif", "", age=5, qui="invite")
verifier(suite("et à Valfictif demain", dernier="monte le son", age=20, profil_dernier="") == "quel temps fait-il demain à valfictif",
         "le nouveau profil suit SA météo, même si la dernière commande locale venait de l'autre profil")
verifier(suite("non, demain", dernier="monte le son", age=20, profil_dernier="") == "quel temps fait-il demain à Bourgfictif",
         "… et s'y reprend (« non, demain ») avec sa propre ville")
sujet("Bourgfictif", "", age=40, qui="invite")
verifier(suite("et à Valfictif", dernier="monte le son", age=20, profil_dernier="") is None,
         "météo plus ancienne que la commande de l'autre profil : pas de suite devinée")
profil["id"] = ""
verifier(suite("et à Valfictif") is None, "retour au premier profil : la météo de l'invité n'est pas reprise")

# ------------------------------------------------------------------ 4. de bout en bout (services simulés)
demandes = []
def lieu_fictif(nom):
    demandes.append(nom)
    return ((nom or "Maisonfictive").title(), 1.0, 2.0)
jours = [(datetime.date.today() + datetime.timedelta(days=i)).isoformat() for i in range(7)]
heures = [f"{j}T{h:02d}:00" for j in jours for h in range(24)]
def service_fictif(url):
    return {"current": {"temperature_2m": 11, "apparent_temperature": 9, "weather_code": 3, "wind_speed_10m": 12, "wind_gusts_10m": 20},
            "daily": {"time": jours, "weather_code": [3] * 7, "temperature_2m_max": [12] * 7, "temperature_2m_min": [5] * 7,
                      "precipitation_probability_max": [20] * 7, "precipitation_sum": [0] * 7, "snowfall_sum": [0] * 7,
                      "wind_speed_10m_max": [15] * 7, "wind_gusts_10m_max": [25] * 7},
            "hourly": {"time": heures, "temperature_2m": [8] * len(heures), "weather_code": [3] * len(heures),
                       "precipitation_probability": [20] * len(heures)}}
c._lieu, c._json = lieu_fictif, service_fictif
import jarvis_mails, jarvis_profils
jarvis_mails.profil_actif = lambda: profil["id"]
jarvis_profils.actif = lambda: profil["id"]
profil["id"] = ""
K._sujet.update(nom=None)
def dire(phrase):
    del demandes[:]
    return str(c.commande_instantanee([phrase]) or "")
for phrase, ville, jour in (("donne-moi la météo de valfictif demain", "Valfictif", "Demain"),
                            ("et après-demain ?", "Valfictif", "Après-demain"),
                            ("non, à bourgfictif", "Bourgfictif", "Après-demain"),
                            ("non, demain", "Bourgfictif", "Demain"),
                            ("et aujourd'hui ?", "Bourgfictif", "il fait"),
                            ("et à valfictif demain ?", "Valfictif", "Demain"),
                            ("et à la maison ?", "Maisonfictive", "Demain")):
    r = dire(phrase)
    verifier(ville in r and jour in r, f"de bout en bout, « {phrase} » : {jour} / {ville}", f"{r[:140]} | villes demandées {demandes}")
profil["id"] = "invite"
r = dire("et à bourgfictif ?")
verifier(not demandes and "Bourgfictif" not in r, "de bout en bout, autre profil : « et à Bourgfictif ? » ne donne pas de météo", f"{r[:140]} {demandes}")
r = dire("quel temps fait-il")
verifier("Maisonfictive" in r, "l'invité demande sa météo", r[:140])
r = dire("et à valfictif demain ?")
verifier("Valfictif" in r and "Demain" in r, "… puis sa suite, avec ville et jour", f"{r[:140]} {demandes}")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
