# -*- coding: utf-8 -*-
"""JARVIS - voix de secours de Windows (utilisée par jarvis_voix quand la voix naturelle ne répond pas).

Refonte : l'ancien fichier contenait aussi le tout premier prototype d'écoute (Vosk + micro), plus utilisé,
qui chargeait sounddevice et Vosk dès l'import. Il ne reste que speak(), sans aucun chargement lourd.
"""
import os
import subprocess

_SCRIPT = """
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$v = $s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -like 'fr-*' } | Select-Object -First 1
if ($v) { $s.SelectVoice($v.VoiceInfo.Name) }
$s.Speak($env:JARVIS_TEXTE)
$s.Dispose()
"""


def speak(text):
    """Dit le texte avec une voix française de Windows (attend la fin). Le texte passe par une variable
    d'environnement : apostrophes et guillemets ne cassent pas la commande."""
    print("JARVIS :", text)
    try:
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _SCRIPT], check=True,
                       env=dict(os.environ, JARVIS_TEXTE=str(text)),
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as erreur:
        print("Erreur vocale :", erreur)
