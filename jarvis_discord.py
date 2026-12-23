"""Invitation de la communauté Jarvis. Aucun accès réseau à l'import."""
import base64
import io
import os
from pathlib import Path
import re
import sys
import threading
import unicodedata

INVITATION = "https://discord.gg/7y6fTYR5VP"
BANDEAU = "Rejoignez-nous sur Discord"
# Symbole officiel blanc de Discord (discord.com/branding), PNG transparent.
LOGO = "iVBORw0KGgoAAAANSUhEUgAAAB4AAAAWCAYAAADXYyzPAAADEklEQVR4nK2WzW+NURDGf+ftRX0uinRXSalvEQtiaUFEJBYiEsSiFsTGP0DCQtSCBF1YWGBBohuJWEl3IlJl3ZVQjVhUlPgode99ZK45TF/3NiImOfe8d85zzsycZ2beF4JISuF5rqTdks5JGpL0kBlE0n5Jo5JuSjohaeVM+BSNppQkaTnQC+wFVkcMcBV4A3QCHcAkMAG8Bw4CawL2E/AAGEgp3clBmY1pkUoqJC2UNKLpUpVU099JvQW+1+20la+poZDU58CvLYx9lzTlc9XnrKs1cSLrxyR1eIA/b9AjNUWPpC8OtE3/S8xBkwvTog7RXisB/5fUfUxKWpuDLVJKFmGXJ4cRX/DvohYJXAPagcNZl42Y0XlAvZTF+Cb5mo1WUvO99SYOFD5byc2xYBv8euk089Z0RkXyzUULnEnO2MLxEVe4Q93AjqxYD2wIh0ejprsF7AIOAM9KhyrcxkVgO3AMGGtivO7/LcgG0cc9CWI55AQbmBa+tETSy4DPuNMl3GZJn0NiKczWJ2ZZhCuCR2VObnipzbaRUnoL3Auc2vV+Bm5bddiBNlJKw8BQ4DzKMrNZAXpcUU4qk2+Bn7w+VcKYA1V/jldbxmWx7F5hh65yReQ3e7nPMjClVE0pWYdqd77xaM3oImBnwNn1WxJtKZVnCgF0GR8f9KdkbozHM1bnkjZKulvKh4ybkHREUqekbZKehvUoVZ9PGn/G2+KQxVGyzt5Csz3KZrgsxvf8cGvlZlQFjN6zhfPYqjZj18lX28yofG1+4LtVB6zbKLxjZQNRvgIjoYFkXrORqs/ZmdxALKJx4EVwKta82fxuP/1+lRX3JrfIj8Ala3NWVsCobQhGKj63hWt+BJwCDnmzwc+s+r5ZwBPgfiMSSZuAPstOB2cPbX3Q9Xbd3f6VsdQ5r7nTz22klF5J2uPdbkGJ53fAeeBySmmq8Yr6Zennd9OgfwhkuWJNITg0o0haJ2k87H8tqV9SblS/beaPgbCwVdJ1SY8lWQ5kjI1Kk2Fdyyokv9utDQ9LOmptNpzbwNnzDyUzyWPUjiz4AAAAAElFTkSuQmCC"

_DEMANDE = re.compile(
    r"(?:jarvis )?(?:s il (?:te|vous) plait )?"
    r"(?:(?:peux tu|tu peux|pourrais tu|pouvez vous|vous pouvez|pourriez vous|je veux|je voudrais|j aimerais) )?"
    r"(?:(?:ouvr(?:e|ez|ir)|lanc(?:e|ez|er))(?: moi)?|rejoin(?:s|dre|s moi)|rejoignez|"
    r"(?:emmene|emmenez|amene|amenez|emmener|va|allez|aller)(?: moi)? sur|"
    r"(?:donne|donnez|donner|envoie|envoyez|envoyer)(?: moi)? (?:le lien|l invitation)(?: de| du| pour)?) "
    r"(?:(?:le|ton|votre|notre) )?(?:serveur )?discord(?: officiel)?(?: de jarvis)?"
    r"(?: s il (?:te|vous) plait| stp| svp)?"
)


def demande(texte):
    t = unicodedata.normalize("NFKD", texte.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[\W_]+", " ", t).strip()
    # 2.22 : « ouvre Discord » ouvrait l'invitation au lieu de l'application (redit cinq fois de suite par un utilisateur)
    return bool(_DEMANDE.fullmatch(t) and re.search(r"\b(?:serveur|invitation|lien|officiel|rejoin\w*|jarvis$|ton|votre|notre)\b", t))


def autorise():
    try:
        import jarvis_soutien
        import jarvis_extras
        return not jarvis_soutien.enfant() and not jarvis_extras.invite()
    except Exception:
        return False


def _essai():
    return "bac_a_sable" in sys.modules or any(os.environ.get(k) for k in (
        "JARVIS_ESSAI", "JARVIS_DONNEES_ESSAI", "JARVIS_JOURNAL_ESSAI", "JARVIS_BAC_SOURCE", "JARVIS_SANS_LANCEMENT"))


def ouvrir():
    if not autorise():
        return False
    try:
        os.startfile(INVITATION)
        return True
    except (AttributeError, OSError):
        return False


def clic():
    threading.Thread(target=ouvrir, daemon=True).start()


def apres_succes(version):
    """Réservation atomique commune à l'installateur et au bilan de mise à jour."""
    if _essai() or not re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}", version):
        return False
    try:
        dossier = Path(os.environ["LOCALAPPDATA"]) / "Jarvis" / "invitations"
        dossier.mkdir(parents=True, exist_ok=True)
        (dossier / version).touch(exist_ok=False)
    except (OSError, KeyError):
        return False
    return ouvrir()


def bouton(tk, cadre):
    if not autorise():
        return
    logo = tk.PhotoImage(master=cadre, data=LOGO)
    b = tk.Button(cadre, text="Rejoignez-moi sur Discord", image=logo, compound="left",
                  bg="#5865F2", fg="white", activebackground="#4752C4", activeforeground="white",
                  font=("Segoe UI", 11, "bold"), cursor="hand2", relief="flat", padx=10, pady=6,
                  command=clic, takefocus=True)
    b.logo = logo
    b.bind("<Return>", lambda e: b.invoke())
    b.pack(side="right")

    def ajuster(e):
        titre = max((x.winfo_reqwidth() for x in cadre.winfo_children() if x != b), default=0)
        largeur = max(60, e.width - titre - logo.width() - 42)
        if str(b.cget("wraplength")) != str(largeur):
            b.configure(wraplength=largeur)

    cadre.bind("<Configure>", ajuster, add="+")


def dessiner(pygame, vue, surf, cx, cy, largeur, hauteur):
    police = vue.police_discussion
    cle = (police, largeur, hauteur)
    if getattr(vue, "_cle_discord", None) != cle:
        texte = police.render(BANDEAU, True, "white")
        h = max(16, texte.get_height())
        logo = pygame.image.load(io.BytesIO(base64.b64decode(LOGO)), "discord.png")
        logo = pygame.transform.smoothscale(logo, (h * 59 // 44, h))
        image = pygame.Surface((texte.get_width() + logo.get_width() + 30, h + 10), pygame.SRCALPHA)
        pygame.draw.rect(image, "#5865F2", image.get_rect(), border_radius=8)
        image.blit(logo, (10, 5))
        image.blit(texte, (logo.get_width() + 20, 5))
        facteur = min(1, largeur / image.get_width(), hauteur / image.get_height())
        if facteur < 1:
            image = pygame.transform.smoothscale(image, tuple(max(1, int(n * facteur)) for n in image.get_size()))
        vue._image_discord = image
        vue._cle_discord = cle
    vue._zone_discord = surf.blit(vue._image_discord, vue._image_discord.get_rect(center=(cx, cy)))


if __name__ == "__main__" and len(sys.argv) == 2:
    apres_succes(sys.argv[1])
