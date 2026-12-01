# -*- coding: utf-8 -*-
"""Faux Claude Code pour les essais des tâches de fond (1.85) : répond en stream-json, garde ses sessions
dans FAUX_CLAUDE_DOSSIER, comme le vrai garde les siennes. Aucun quota consommé."""
import json, os, sys, time
sys.stdout.reconfigure(encoding="utf-8")
args = sys.argv[1:]


def val(nom):
    return args[args.index(nom) + 1] if nom in args else None


dossier = os.environ["FAUX_CLAUDE_DOSSIER"]
message, outils = val("-p"), val("--tools")
session = val("--resume") or val("--session-id")
chemin = os.path.join(dossier, f"{session}.json")
with open(os.path.join(dossier, "appels.txt"), "a", encoding="utf-8") as f:
    f.write(("RESUME " if "--resume" in args else "NOUVEAU ") + session + " | " + str(outils) + " | " + message + "\n")
if "--resume" in args and not os.path.exists(chemin):
    print(json.dumps({"type": "result", "is_error": True, "result": "No conversation found"}), flush=True)
    sys.exit(1)
historique = []
if os.path.exists(chemin):
    with open(chemin, encoding="utf-8") as f:
        historique = json.load(f)
historique.append(message)
with open(chemin, "w", encoding="utf-8") as f:
    json.dump(historique, f, ensure_ascii=False)
print(json.dumps({"type": "system", "subtype": "init", "session_id": session}), flush=True)
if outils == "":
    print(json.dumps({"type": "result", "is_error": False, "result": "Rédigé avec : " + " / ".join(historique)}), flush=True)
    sys.exit(0)
for k in range(int(os.environ.get("FAUX_ETAPES", "4"))):
    time.sleep(float(os.environ.get("FAUX_PAUSE", "0.3")))
    print(json.dumps({"type": "assistant", "message": {"content": [
        {"type": "text", "text": "Je cherche."},
        {"type": "tool_use", "name": "WebSearch", "input": {"query": f"étape {k + 1}"}}]}}), flush=True)
print("une ligne qui n'est pas du JSON", flush=True)
print(json.dumps({"type": "result", "is_error": False, "result": "**Résultat** : " + " / ".join(historique)}), flush=True)
