import json
import os
import subprocess
import threading
import urllib.request
import webbrowser
import zipfile
import tkinter as tk
from tkinter import filedialog, messagebox

CONFIG = os.path.join(os.path.expanduser("~"), "lanceur_config.json")
TYPES = [("Programmes", "*.exe *.bat *.cmd"), ("Tous", "*.*")]
serveur = None
attente = None

config = {"serveur": "", "jeu": "", "args_serveur": "", "args_jeu": "",
          "delai": 20, "dossier_jeu": "", "redemarrage": False, "addons": [], "emulateurs": []}
try:
    with open(CONFIG, encoding="utf-8") as f:
        config.update(json.load(f))
except (OSError, ValueError):
    pass


def sauver():
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)


def lancer(chemin, args="", console=False):
    if not os.path.isfile(chemin):
        messagebox.showerror("Erreur", f"Fichier introuvable : {chemin or '(non choisi)'}")
        return None
    chemin = os.path.normpath(chemin)
    commande = f'"{chemin}" {args}'
    if chemin.lower().endswith((".bat", ".cmd")):
        commande = f'cmd /c "{commande}"'
    options = subprocess.CREATE_NEW_CONSOLE if console else 0
    try:
        return subprocess.Popen(commande, cwd=os.path.dirname(chemin), creationflags=options)
    except OSError as e:
        messagebox.showerror("Erreur", str(e))
        return None


def actif():
    return serveur is not None and serveur.poll() is None


def lancer_jeu():
    global attente
    attente = None
    for addon in config["addons"]:
        if addon["actif"]:
            lancer(addon["chemin"])
    if config["jeu"]:
        lancer(config["jeu"], config["args_jeu"])


def demarrer():
    global serveur, attente
    if actif() or attente:
        messagebox.showinfo("Info", "Déjà en cours.")
        return
    serveur = lancer(config["serveur"], config["args_serveur"], console=True)
    if serveur:
        attente = fenetre.after(config["delai"] * 1000, lancer_jeu)


def arreter():
    global serveur, attente
    if attente:
        fenetre.after_cancel(attente)
        attente = None
    if actif():
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(serveur.pid)])
    serveur = None


def surveiller():
    global serveur
    if serveur and serveur.poll() is not None:
        plantage = serveur.returncode != 0
        serveur = None
        if plantage and config["redemarrage"]:
            serveur = lancer(config["serveur"], config["args_serveur"], console=True)
    etat.set("Serveur : en marche" if actif() else "Serveur : arrêté")
    fenetre.after(3000, surveiller)


def choisir(cle, champ):
    chemin = filedialog.askopenfilename(
        filetypes=TYPES, initialdir=config["dossier_jeu"] if cle == "jeu" else None)
    if chemin:
        config[cle] = chemin
        champ.set(chemin)
        sauver()


def choisir_dossier(champ):
    dossier = filedialog.askdirectory(title="Dossier d'installation du jeu")
    if dossier:
        config["dossier_jeu"] = dossier
        champ.set(dossier)
        sauver()


def ouvrir_dossier():
    if os.path.isdir(config["dossier_jeu"]):
        os.startfile(config["dossier_jeu"])
    else:
        messagebox.showerror("Erreur", "Choisis d'abord le dossier du jeu.")


def installer_mod():
    dossier = config["dossier_jeu"]
    if not os.path.isdir(dossier):
        messagebox.showerror("Erreur", "Choisis d'abord le dossier du jeu.")
        return
    archive = filedialog.askopenfilename(filetypes=[("Archive ZIP", "*.zip")])
    if not archive:
        return
    try:
        with zipfile.ZipFile(archive) as z:
            existants = [n for n in z.namelist()
                         if not n.endswith("/") and os.path.exists(os.path.join(dossier, n))]
            if existants and not messagebox.askyesno(
                    "Remplacer ?",
                    f"{len(existants)} fichier(s) du jeu seront remplacés sans sauvegarde. Continuer ?"):
                return
            z.extractall(dossier)
        messagebox.showinfo("OK", "Mod installé.")
    except (OSError, zipfile.BadZipFile) as e:
        messagebox.showerror("Erreur", str(e))


def enregistrer_config():
    chemin = filedialog.asksaveasfilename(
        defaultextension=".json", filetypes=[("Configuration", "*.json")])
    if chemin:
        try:
            with open(chemin, "w", encoding="utf-8") as f:
                json.dump(config, f, indent=2)
        except OSError as e:
            messagebox.showerror("Erreur", str(e))


def charger_config():
    if actif() or attente:
        messagebox.showinfo("Info", "Arrête le serveur avant de changer de configuration.")
        return
    chemin = filedialog.askopenfilename(filetypes=[("Configuration", "*.json")])
    if not chemin:
        return
    try:
        with open(chemin, encoding="utf-8") as f:
            nouvelle = json.load(f)
        if "serveur" not in nouvelle or "jeu" not in nouvelle:
            raise ValueError("Ce fichier n'est pas une configuration du lanceur.")
    except (OSError, ValueError, TypeError) as e:
        messagebox.showerror("Erreur", str(e))
        return
    config.update({"args_serveur": "", "args_jeu": "", "delai": 20, "redemarrage": False,
                   "addons": [], "dossier_jeu": "", "emulateurs": []})
    config.update(nouvelle)
    champs_principaux["serveur"].set(config["serveur"])
    champs_principaux["jeu"].set(config["jeu"])
    dossier_jeu.set(config["dossier_jeu"])
    sauver()


def telecharger_sharpemu():
    """Récupère la dernière version Windows sur le dépôt officiel."""
    api = "https://api.github.com/repos/sharpemu/sharpemu/releases?per_page=5"
    with urllib.request.urlopen(api, timeout=30) as r:
        versions = json.load(r)
    for version in versions:
        for fichier in version["assets"]:
            nom = fichier["name"].lower()
            if "win" in nom and nom.endswith(".zip"):
                dossier = os.path.join(os.path.expanduser("~"), "SharpEmu", version["tag_name"])
                os.makedirs(dossier, exist_ok=True)
                archive = os.path.join(dossier, fichier["name"])
                urllib.request.urlretrieve(fichier["browser_download_url"], archive)
                with zipfile.ZipFile(archive) as z:
                    z.extractall(dossier)
                for racine, _, fichiers in os.walk(dossier):
                    if "SharpEmu.exe" in fichiers:
                        return os.path.join(racine, "SharpEmu.exe")
    raise ValueError("Aucune version Windows trouvée. Utilise la page officielle.")


def installer_sharpemu(bouton):
    resultat = {}

    def travail():
        try:
            resultat["exe"] = telecharger_sharpemu()
        except Exception as e:
            resultat["erreur"] = str(e)

    def attendre():
        if tache.is_alive():
            fenetre.after(500, attendre)
            return
        if bouton.winfo_exists():
            bouton.config(state="normal", text="Installer SharpEmu")
        if "exe" in resultat:
            config["sharpemu"] = resultat["exe"]
            sauver()
            messagebox.showinfo("OK", "SharpEmu est installé. Ajoute maintenant ton jeu.")
        else:
            messagebox.showerror("Erreur", resultat["erreur"])

    bouton.config(state="disabled", text="Téléchargement…")
    tache = threading.Thread(target=travail, daemon=True)
    tache.start()
    attendre()


def ouvrir_xbox():
    try:
        os.startfile("xbox:")
    except OSError:
        messagebox.showerror("Erreur", "Installe l'application Xbox depuis le Microsoft Store.")


def emulateurs():
    w = tk.Toplevel(fenetre)
    w.title("Émulateurs")
    liste = tk.Listbox(w, width=70)
    liste.pack(padx=8, pady=8)

    def afficher():
        liste.delete(0, tk.END)
        for e in config["emulateurs"]:
            nom = os.path.basename(e["jeu"])
            if nom.lower() == "eboot.bin":
                nom = os.path.basename(os.path.dirname(e["jeu"]))
            liste.insert(tk.END, f"{nom}  →  {os.path.basename(e['emulateur'])}")

    def ajouter():
        emu = filedialog.askopenfilename(parent=w, title="1. Choisis l'émulateur", filetypes=TYPES)
        if not emu:
            return
        jeu = filedialog.askopenfilename(parent=w, title="2. Choisis le fichier du jeu")
        if jeu:
            config["emulateurs"].append({"emulateur": emu, "jeu": jeu, "options": ""})
            sauver()
            afficher()

    def ajouter_sharpemu():
        emu = config.get("sharpemu", "")
        if not os.path.isfile(emu):
            emu = filedialog.askopenfilename(
                parent=w, title="Choisis SharpEmu.exe", filetypes=[("SharpEmu", "SharpEmu.exe")])
        if not emu:
            return
        config["sharpemu"] = emu
        sauver()
        jeu = filedialog.askopenfilename(
            parent=w, title="Choisis le eboot.bin de ton jeu", filetypes=[("Jeu PS5", "eboot.bin")])
        if jeu:
            config["emulateurs"].append({"emulateur": emu, "jeu": jeu, "options": ""})
            sauver()
            afficher()

    def telecharger():
        webbrowser.open("https://github.com/sharpemu/sharpemu")

    def jouer():
        for i in liste.curselection():
            e = config["emulateurs"][i]
            jeu = os.path.normpath(e["jeu"])
            lancer(e["emulateur"], f'"{jeu}" {e["options"]}'.strip(), console=True)

    def retirer():
        for i in liste.curselection():
            del config["emulateurs"][i]
        sauver()
        afficher()

    ligne = tk.Frame(w)
    ligne.pack(pady=(0, 4))
    tk.Button(ligne, text="Ajouter un jeu SharpEmu (PS5)", command=ajouter_sharpemu).pack(side="left", padx=6)
    tk.Button(ligne, text="Page officielle SharpEmu", command=telecharger).pack(side="left", padx=6)
    installer = tk.Button(ligne, text="Installer SharpEmu")
    installer.config(command=lambda: installer_sharpemu(installer))
    installer.pack(side="left", padx=6)
    liste.bind("<Double-Button-1>", lambda _: jouer())
    for texte, action in (("▶ Jouer", jouer), ("Ajouter", ajouter), ("Retirer", retirer)):
        tk.Button(w, text=texte, command=action).pack(side="left", padx=8, pady=8)
    afficher()


def reglages():
    w = tk.Toplevel(fenetre)
    w.title("Réglages")
    champs = {}
    libelles = {"args_serveur": "Options du serveur", "args_jeu": "Options du jeu",
                "delai": "Délai avant le jeu (s)"}
    for i, (cle, texte) in enumerate(libelles.items()):
        tk.Label(w, text=texte).grid(row=i, column=0, sticky="w", padx=8, pady=4)
        champs[cle] = tk.StringVar(value=config[cle])
        tk.Entry(w, textvariable=champs[cle], width=40).grid(row=i, column=1, padx=8)
    redem = tk.BooleanVar(value=config["redemarrage"])
    tk.Checkbutton(w, text="Redémarrer le serveur s'il plante", variable=redem).grid(
        row=3, column=0, columnspan=2)

    def valider():
        if not champs["delai"].get().isdigit():
            messagebox.showerror("Erreur", "Le délai doit être un nombre entier.", parent=w)
            return
        config["args_serveur"] = champs["args_serveur"].get()
        config["args_jeu"] = champs["args_jeu"].get()
        config["delai"] = int(champs["delai"].get())
        config["redemarrage"] = redem.get()
        sauver()
        w.destroy()

    tk.Button(w, text="Enregistrer", command=valider).grid(row=4, column=1, sticky="e", pady=8, padx=8)


def addons():
    w = tk.Toplevel(fenetre)
    w.title("Add-ons")
    liste = tk.Listbox(w, width=70)
    liste.pack(padx=8, pady=8)

    def afficher():
        liste.delete(0, tk.END)
        for a in config["addons"]:
            marque = "[x]" if a["actif"] else "[ ]"
            liste.insert(tk.END, f"{marque} {os.path.basename(a['chemin'])}")

    def ajouter():
        chemin = filedialog.askopenfilename(parent=w, filetypes=TYPES)
        if chemin:
            config["addons"].append({"chemin": chemin, "actif": True})
            sauver()
            afficher()

    def modifier(retirer):
        for i in liste.curselection():
            if retirer:
                del config["addons"][i]
            else:
                config["addons"][i]["actif"] = not config["addons"][i]["actif"]
        sauver()
        afficher()

    tk.Button(w, text="Ajouter", command=ajouter).pack(side="left", padx=8, pady=8)
    tk.Button(w, text="Activer / désactiver", command=lambda: modifier(False)).pack(side="left")
    tk.Button(w, text="Retirer", command=lambda: modifier(True)).pack(side="left", padx=8)
    afficher()


fenetre = tk.Tk()
fenetre.title("Lanceur de serveur")
fenetre.resizable(False, False)

FOND, CARTE, ROSE, CYAN, TEXTE = "#120924", "#21113d", "#ff2e97", "#22e0ff", "#f5eaff"
fenetre.configure(bg=FOND)
for option, valeur in {
        "*Toplevel.background": FOND, "*Frame.background": FOND,
        "*Label.background": FOND, "*Label.foreground": CYAN,
        "*Button.background": CARTE, "*Button.foreground": TEXTE,
        "*Button.activeBackground": ROSE, "*Button.activeForeground": "#ffffff",
        "*Button.relief": "flat", "*Button.padX": 14, "*Button.padY": 6,
        "*Button.cursor": "hand2",
        "*Entry.background": CARTE, "*Entry.readonlyBackground": CARTE,
        "*Entry.foreground": TEXTE, "*Entry.insertBackground": CYAN,
        "*Entry.relief": "flat", "*Listbox.background": CARTE,
        "*Listbox.foreground": TEXTE, "*Listbox.selectBackground": ROSE,
        "*Checkbutton.background": FOND, "*Checkbutton.foreground": TEXTE,
        "*Checkbutton.selectColor": CARTE, "*Checkbutton.activeBackground": FOND,
        "*Checkbutton.activeForeground": CYAN, "*Font": "{Segoe UI} 10"}.items():
    fenetre.option_add(option, valeur)
fenetre.bind_class("Button", "<Enter>", lambda e: e.widget.config(bg=ROSE), add="+")
fenetre.bind_class("Button", "<Leave>", lambda e: e.widget.config(bg=CARTE), add="+")


def banniere(largeur, hauteur=130):
    c = tk.Canvas(fenetre, width=largeur, height=hauteur, bg=FOND, highlightthickness=0)
    haut, bas = (18, 9, 36), (255, 94, 120)  # nuit vers coucher de soleil
    for y in range(hauteur):
        t = y / hauteur
        couleur = "#%02x%02x%02x" % tuple(int(a + (b - a) * t) for a, b in zip(haut, bas))
        c.create_line(0, y, largeur, y, fill=couleur)
    milieu = largeur // 2
    for dx, teinte in ((-2, CYAN), (2, ROSE), (0, "#ffffff")):  # effet néon
        c.create_text(milieu + dx, hauteur // 2, text="NEON LAUNCHER",
                      fill=teinte, font=("Segoe UI", 30, "bold italic"))
    c.create_line(0, hauteur - 2, largeur, hauteur - 2, fill=CYAN, width=3)
    return c


champs_principaux = {}
for ligne, cle in enumerate(("serveur", "jeu")):
    champ = champs_principaux[cle] = tk.StringVar(value=config[cle])
    tk.Label(fenetre, text=cle.capitalize()).grid(row=ligne, column=0, padx=8, pady=8)
    tk.Entry(fenetre, textvariable=champ, width=50, state="readonly").grid(row=ligne, column=1)
    tk.Button(fenetre, text="Choisir", command=lambda c=cle, v=champ: choisir(c, v)).grid(
        row=ligne, column=2, padx=8)

dossier_jeu = tk.StringVar(value=config["dossier_jeu"])
tk.Label(fenetre, text="Installation").grid(row=2, column=0, padx=8, pady=8)
tk.Entry(fenetre, textvariable=dossier_jeu, width=50, state="readonly").grid(row=2, column=1)
tk.Button(fenetre, text="Choisir", command=lambda: choisir_dossier(dossier_jeu)).grid(
    row=2, column=2, padx=8)

outils = tk.Frame(fenetre)
outils.grid(row=3, column=0, columnspan=3)
tk.Button(outils, text="Ouvrir le dossier du jeu", command=ouvrir_dossier).pack(side="left", padx=6)
tk.Button(outils, text="Installer un mod (.zip)", command=installer_mod).pack(side="left", padx=6)

barre = tk.Frame(fenetre)
barre.grid(row=4, column=0, columnspan=3, pady=8)
for texte, action in (("▶ Démarrer", demarrer), ("■ Arrêter", arreter),
                      ("Réglages", reglages), ("Add-ons", addons), ("Émulateurs", emulateurs), ("Xbox", ouvrir_xbox)):
    tk.Button(barre, text=texte, command=action).pack(side="left", padx=6)

profils = tk.Frame(fenetre)
profils.grid(row=6, column=0, columnspan=3, pady=8)
tk.Button(profils, text="Enregistrer la config", command=enregistrer_config).pack(side="left", padx=6)
tk.Button(profils, text="Charger une config", command=charger_config).pack(side="left", padx=6)

etat = tk.StringVar()
tk.Label(fenetre, textvariable=etat).grid(row=5, column=0, columnspan=3, pady=4)

# bannière en haut : on décale le reste d'une ligne
for widget in fenetre.grid_slaves():
    widget.grid(row=int(widget.grid_info()["row"]) + 1)
fenetre.update_idletasks()
banniere(fenetre.winfo_reqwidth()).grid(row=0, column=0, columnspan=3, pady=(0, 10))

surveiller()
fenetre.mainloop()
