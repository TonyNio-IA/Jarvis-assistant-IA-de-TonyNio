"""Tchat de Jarvis (créateur) : Gemini branché ou non, réponses « gemini » comptées et filtrables. Faux rapports dans un dossier temporaire."""
import importlib.util, json, os, sys, tempfile
dossier = tempfile.mkdtemp()
os.environ["JARVIS_CHAT_RAPPORTS"] = dossier
spec = importlib.util.spec_from_file_location("chat_createur", r"C:\Jarvis-Createur\chat_createur.pyw")
cc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cc)

echecs = []
def verifier(nom, ok):
    print(("OK   " if ok else "ECHEC"), nom)
    if not ok:
        echecs.append(nom)

def rapport(assistants, claude, convs, stats):
    return {"genre": "rapports_pc", "id": "ab" * 16, "rapports": [{
        "genre": "rapport", "id": "ab" * 16, "niveau": "complet", "version": "1.80", "windows": "Windows 11",
        "recu_ms": 1795998677515, "materiel": {"processeur": "CPU", "memoire_go": 8, "micro": "M"},
        "reglages": {"claude": claude, "assistants": assistants}, "statistiques": stats, "temps": {}, "conversations": convs}]}

convs = [{"t": 100, "demande": "capitale de la France", "reponse": "Paris", "par": "gemini"},
         {"t": 200, "demande": "ouvre chrome", "reponse": "Voilà", "par": "claude"},
         {"t": 300, "demande": "quelle heure", "reponse": "Il est 10 h", "par": "local"},
         {"t": 400, "demande": "une blague", "reponse": "Voici", "par": "secours"}]
with open(os.path.join(dossier, "ab" * 16 + ".json"), "w", encoding="utf-8") as f:
    json.dump(rapport(["gemini"], False, convs, {"demandes": 4, "locales": 1, "claude": 1, "gemini": 1, "en_erreur": 0}), f)

d = cc.lire_rapports("ab" * 16)
cats = [e["cat"] for e in d["echanges"]]
verifier("catégories : gemini, claude, local, secours", sorted(cats) == ["claude", "gemini", "local", "secours"])
r = "\n".join(cc.resume_pc(d))
verifier("résumé : Gemini branché", "Gemini : branché" in r)
verifier("résumé : Claude non branché", "Claude : non branché" in r)
verifier("résumé : « vers Gemini » dans l'activité", "vers Gemini" in r)
verifier("phrase d'échange Gemini", "Gemini" in cc.phrase_echange([e for e in d["echanges"] if e["cat"] == "gemini"][0]))

with open(os.path.join(dossier, "ab" * 16 + ".json"), "w", encoding="utf-8") as f:
    json.dump(rapport([], True, [convs[1]], {"demandes": 1, "locales": 0, "claude": 1, "en_erreur": 0}), f)
d2 = cc.lire_rapports("ab" * 16)
r2 = "\n".join(cc.resume_pc(d2))
verifier("sans Gemini : « Gemini : non branché »", "Gemini : non branché" in r2)
verifier("ancien rapport (sans « gemini ») : pas d'erreur, pas de « vers Gemini »", "vers Gemini" not in r2)

print("TOUT EST BON" if not echecs else "%d ECHEC(S)" % len(echecs))
sys.exit(1 if echecs else 0)
