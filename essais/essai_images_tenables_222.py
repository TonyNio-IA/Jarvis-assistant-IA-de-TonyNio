"""2.22 : 30 images régulières sur un PC qui ne peut pas en tenir 60 ; rien ne change sur un PC assez rapide."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ast

echecs = 0


def verifier(nom, ok):
    global echecs
    echecs += not ok
    print(("OK    " if ok else "ECHEC ") + nom)


# la vraie méthode, prise dans le fichier sans ouvrir de fenêtre ni de micro
chemin = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "jarvis_affichage.py")
source = open(chemin, encoding="utf-8").read()
fonction = next(n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.FunctionDef) and n.name == "_images_tenables")
espace = {}
exec(compile(ast.Module([fonction], []), chemin, "exec"), espace)


class Reacteur:
    images = espace["_images_tenables"]


def jouer(r, images, cout, n=200):
    return [r.images(images, cout) for _ in range(n)]


r = Reacteur()
verifier("PC rapide (10 ms) : toujours 60", set(jouer(r, 60, 0.010)) == {60})
verifier("PC moyen (15 ms) : toujours 60", set(jouer(Reacteur(), 60, 0.015)) == {60})
verifier("une image lente isolée ne change rien", (r.images(60, 0.2), r.images(60, 0.010)) == (60, 60))
verifier("PC lent (20 ms) : 30 régulières", jouer(r, 60, 0.020)[-1] == 30)
verifier("entre les deux : pas d'aller-retour", set(jouer(r, 60, 0.0145)) == {30})
verifier("le PC se libère : retour à 60", jouer(r, 60, 0.009)[-1] == 60)
lent = Reacteur()
verifier("la veille et le mode léger ne changent pas", [jouer(lent, i, 0.03)[-1] for i in (5, 8, 10, 20)] == [5, 8, 10, 20])
verifier("la boucle s'en sert, après la décision du mode léger",
         source.index("charge.observer(") < source.index("horloge.tick(self._images_tenables(images, cout_image))"))
boucle = next(n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.FunctionDef) and n.name == "lancer")
texte = ast.unparse(boucle)
verifier("60 images seulement en déplaçant le réacteur ou dans son menu", "src.IMAGES_MAIN if self.glisse is not None or getattr(self, '_menu_ouvert', None) is not None else src.IMAGES_ACTIF" in texte)
verifier("le mode léger juge toujours le PC sur 60 images", "budget = 1.0 / (60 if actif else max(images, 1))" in texte)
print("ECHECS :", echecs)
sys.exit(1 if echecs else 0)
