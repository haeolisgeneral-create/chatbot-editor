import tkinter as tk
from tkinter import simpledialog
import time
import random
import re
import sys
import json
from tkinter import messagebox

# --- LISTE DES MOTS-VIDES (STOP WORDS) ---
# On ignore tous ces mots, ils n'apportent aucun sens
STOP_WORDS = {
    "le", "la", "les", "l", "de", "du", "des", "d", "et", "ou", "mais", "donc", "or", "ni", "car",
    "je", "tu", "il", "elle", "on", "nous", "vous", "ils", "elles", "me", "te", "se", "ce",
    "lequel", "laquelle", "lesquels", "lesquelles", "mon", "ton", "son", "ma", "ta", "sa",
    "mes", "tes", "ses", "notre", "votre", "leur", "nos", "vos", "leurs", "un", "une",
    "que", "qui", "quoi", "quand", "ou", "comment", "pourquoi", "est", "es", "sont", "ete",
    "a", "as", "ont", "ai", "avoir", "etre", "au", "aux", "avec", "dans", "en",
    "pour", "sur", "par", "c", "ca", "t", "s", "m", "j", "n", "y", "ne", "pas", "plus",
    "veux", "veut", "peux", "peut", "suis", "cet", "cette", "ces", "tout", "tous", "v",
    "si", "alors", "ainsi", "suite", "va", "vas", "ici", "la", "non", "oui", "ya", "deja"
}
# (On pourra l'agrandir plus tard)

# --- Chargement du JSON ---
FICHIER_REPONSES = 'reponses.json'

# --- Imports des bibliothèques installées ---
# (Assure-toi de les avoir installées avec 'py -m pip install ...')
try:
    from unidecode import unidecode
    import Levenshtein
except ImportError:
    print("ERREUR: Bibliothèques manquantes. Veuillez exécuter :")
    print("py -m pip install unidecode python-Levenshtein")
    sys.exit()

# --- Importe la LISTE depuis l'autre fichier ---
FICHIER_REPONSES = 'reponses.json'
try:
    with open(FICHIER_REPONSES, 'r', encoding='utf-8') as f:
        reponses = json.load(f) # 'reponses' est maintenant notre variable globale
except FileNotFoundError:
    print(f"ERREUR: Fichier '{FICHIER_REPONSES}' introuvable.")
    print("Veuillez créer ce fichier dans le même dossier que 'chatbot.py'.")
    sys.exit()
except json.JSONDecodeError:
    print(f"ERREUR: Le fichier '{FICHIER_REPONSES}' contient une erreur de syntaxe JSON.")
    sys.exit()


def demander_nom_utilisateur():
    """Demande le nom de l'utilisateur au démarrage."""
    nom = simpledialog.askstring("Nom", "Quel est votre nom ?", parent=fenetre)
    if nom is None or nom == "":
        nom = "Utilisateur"  # Nom par défaut
    return nom

def envoyer_message():
    """Fonction pour envoyer le message de l'utilisateur."""
    message = entree_utilisateur.get()
    entree_utilisateur.delete(0, tk.END)

    if message == "": return

    zone_messages.config(state="normal")
    zone_messages.insert(tk.END, f"{nom_utilisateur}: {message}\n", "utilisateur")
    zone_messages.config(state="disabled")

    if unidecode(message.lower()) in ("au revoir", "bye", "ciao", "quitter"):
        zone_messages.config(state="normal")
        zone_messages.insert(tk.END, f"Chatbot: Au revoir, {nom_utilisateur} !\n", "chatbot")
        zone_messages.config(state="disabled")
        zone_messages.see(tk.END)
        fenetre.after(1000, fenetre.destroy)
        return

    # On récupère les DEUX variables (brutes)
    reponse_chatbot, mots_inconnus = obtenir_reponse(message)

    # --- LA CORRECTION EST ICI ---
    # On applique le formatage MAINTENANT
    reponse_formatee = reponse_chatbot.format(heure=time.strftime("%H:%M"), nom_utilisateur=nom_utilisateur)
    # --- FIN DE LA CORRECTION ---

    zone_messages.config(state="normal")
    # On utilise la nouvelle variable formatée
    zone_messages.insert(tk.END, f"Chatbot: {reponse_formatee}\n", "chatbot") 
    zone_messages.config(state="disabled")
    zone_messages.see(tk.END)

    # Le bloc d'apprentissage (reste identique)
    if mots_inconnus:
        zone_messages.update_idletasks() 
        mot_a_apprendre = mots_inconnus[0] 
        question = f"Je n'ai pas compris le mot :\n'{mot_a_apprendre}'\n\nVoulez-vous m'apprendre à quoi il correspond ?"
        if messagebox.askyesno("Apprentissage", question, parent=fenetre):
            ajouter_mot_cle_reponse()

def construire_index_inverse(liste_reponses):
    """Construit un index inversé (dictionnaire) pour une recherche rapide."""
    index = {}
    for item in liste_reponses:
        categorie = item["categorie"]
        mots_cles = item["mot_cle"]
        reponse_liste = item["reponses"]
        
        # On vérifie si c'est une LISTE ou un TUPLE
        if isinstance(mots_cles, (list, tuple)):
            for mot in mots_cles:
                index[unidecode(mot.lower())] = (categorie, reponse_liste)
        
        # Si c'est un seul mot-clé (un string)
        else:
            # str() pour plus de sécurité (si c'est un nombre comme 2+2)
            index[unidecode(str(mots_cles).lower())] = (categorie, reponse_liste) 
            
    return index

def obtenir_reponse(message):
    """
    Fonction pour générer une réponse du chatbot.
    CORRECTIF : Filtre les "stop words" avant l'analyse.
    """
    global index_inverse, STOP_WORDS # On a besoin de la nouvelle liste

    reponses_trouvees = []
    categories_trouvees = set()
    mots_inconnus = []

    message_minus = unidecode(message.lower())
    mots_utilisateur = re.findall(r'\b\w+\b', message_minus)

    # --- LE NOUVEAU FILTRE ---
    # On crée une nouvelle liste qui ne contient QUE les mots utiles
    mots_filtres = []
    for mot in mots_utilisateur:
        if mot not in STOP_WORDS:
            mots_filtres.append(mot)
    
    print(f"Debug: Mots filtrés: {mots_filtres}") # Pour qu'on voie ce qu'il se passe
    # --- FIN DU FILTRE ---

    # On ne boucle plus sur 'mots_utilisateur', mais sur 'mots_filtres'
    for mot in mots_filtres:
        
        match_trouve = False

        # 1. Recherche dans l'index inversé (match parfait)
        if mot in index_inverse:
            categorie, reponse_liste = index_inverse[mot]
            
            if categorie not in categories_trouvees:
                reponses_trouvees.append(random.choice(reponse_liste))
                categories_trouvees.add(categorie)
                match_trouve = True
            continue 

        # 2. Recherche Levenshtein
        if not match_trouve:
            
            # On n'a plus besoin du filtre len(mot) <= 3
            # car les stop words s'en chargent !

            meilleure_distance = 100
            meilleur_match = None

            for mot_cle_index, (categorie, reponse_liste) in index_inverse.items():
                distance = Levenshtein.distance(mot, mot_cle_index)
                if distance < meilleure_distance:
                    meilleure_distance = distance
                    meilleur_match = (categorie, reponse_liste, mot_cle_index) 
            
            seuil = 1 if len(mot) <= 4 else 2 
            
            if meilleur_match and meilleure_distance <= seuil:
                categorie, reponse_liste, mot_cle_trouve = meilleur_match
                if categorie not in categories_trouvees:
                    print(f"Info: Match approximatif trouvé: '{mot}' -> '{mot_cle_trouve}' (dist: {meilleure_distance})")
                    reponses_trouvees.append(random.choice(reponse_liste))
                    categories_trouvees.add(categorie)
                    match_trouve = True
        
        # Ajout aux mots inconnus (ne se déclenchera plus pour "le", "la", etc.)
        if not match_trouve:
            mots_inconnus.append(mot)

    # --- Assemblage Final ---
    if not reponses_trouvees:
        reponse_chatbot = "Je ne comprends pas encore."
    else:
        reponse_chatbot = " ".join(reponses_trouvees)

    return reponse_chatbot, mots_inconnus

def effacer_messages():
    """Efface le contenu de la zone de messages."""
    zone_messages.config(state="normal")
    zone_messages.delete("1.0", tk.END)
    zone_messages.config(state="disabled")

def afficher_mots_cles():
    """Affiche la liste des mots-clés DANS UNE NOUVELLE FENÊTRE."""
    
    try:
        fenetre_mots = tk.Toplevel(fenetre)
        fenetre_mots.title("Mots-clés compris")
        fenetre_mots.geometry("450x500")
        fenetre_mots.configure(bg=couleur_fond)
    except tk.TclError:
        print("Erreur: Impossible de créer la fenêtre Toplevel.")
        return

    cadre_scroll = tk.Frame(fenetre_mots)
    cadre_scroll.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
    scrollbar = tk.Scrollbar(cadre_scroll)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    zone_locale = tk.Text(cadre_scroll, state="disabled", bg="#FFFFFF", font=police, wrap=tk.WORD, 
                          padx=10, pady=10, yscrollcommand=scrollbar.set)
    zone_locale.pack(fill=tk.BOTH, expand=True)
    scrollbar.config(command=zone_locale.yview)

    zone_locale.tag_configure("categorie", font=police_categorie, foreground=couleur_texte_chatbot)
    
    zone_locale.config(state="normal")
    zone_locale.delete("1.0", tk.END)
    
    categories_mots = {}
    for item in reponses: 
        cat = item["categorie"]
        mots = item["mot_cle"]
        
        if cat not in categories_mots:
            categories_mots[cat] = []
        
        # --- LA CORRECTION EST ICI ---
        # On vérifie si 'mots' est une liste ou un tuple
        if isinstance(mots, (list, tuple)):
            # Si oui, on EXTRAIT les mots (extend)
            categories_mots[cat].extend(mots)
        else:
            # Sinon, on AJOUTE le mot unique (append)
            categories_mots[cat].append(mots)
    # --- FIN DE LA CORRECTION ---

    for categorie in sorted(categories_mots.keys()):
        zone_locale.insert(tk.END, f"{categorie}:\n", "categorie")
        
        # 'mots_tries' ne contiendra maintenant QUE des strings
        mots_tries = sorted(categories_mots[categorie])
        ligne_mots = "  " + ", ".join(mots_tries) + "\n"
        zone_locale.insert(tk.END, ligne_mots)

    zone_locale.config(state="disabled")
    
    # On enlève les lignes 'modales' (que tu as déjà dû enlever)
    # fenetre_mots.transient(fenetre)
    # fenetre_mots.grab_set()
    # fenetre.wait_window(fenetre_mots)
    
def ajouter_mot_cle_reponse():
    """
    (Fonction CORRIGÉE ET STANDARDISÉE)
    Ajoute un nouveau mot-clé et sa réponse à la liste 'reponses' (en mémoire).
    """
    global index_inverse, reponses

    categories_existantes = sorted(list(set(item["categorie"] for item in reponses)))
    categorie = simpledialog.askstring("Ajout - Étape 1/3", 
                                      f"Entrez la catégorie (existante ou nouvelle):\n(Ex: {', '.join(categories_existantes[:3])}...)", 
                                      parent=fenetre)
    if not categorie: return
    mot_cle_str = simpledialog.askstring("Ajout - Étape 2/3", 
                                         "Entrez le nouveau mot-clé :\n(ou synonymes séparés par une virgule, ex: manger, bouffer)", 
                                         parent=fenetre)
    if not mot_cle_str: return
    reponse_str = simpledialog.askstring("Ajout - Étape 3/3", 
                                         "Entrez UNE réponse associée :\n(ex: Je n'ai pas faim.)", 
                                         parent=fenetre)
    if not reponse_str: return

    # Formate le mot-clé
    mots_cles_final = mot_cle_str.strip().lower()
    if "," in mot_cle_str:
        
        # --- CORRECTION DE STANDARDISATION ---
        # On crée une LISTE [], pas un tuple ()
        mots_cles_final = [mot.strip().lower() for mot in mot_cle_str.split(",")]

    # Crée le nouvel item
    nouvel_item = {
        "categorie": categorie.strip(),
        "mot_cle": mots_cles_final,
        "reponses": [reponse_str.strip()]
    }

    reponses.append(nouvel_item)
    index_inverse = construire_index_inverse(reponses)
    
    # On appelle la fonction corrigée
    afficher_mots_cles() 
    
    print(f"Mot-clé '{mots_cles_final}' ajouté à la catégorie '{categorie}'.")
    print("Info: Ajout en mémoire. Sauvegarde en cours...")
    
    sauvegarder_reponses()
    
def sauvegarder_reponses():
    """Sauvegarde la liste 'reponses' (en mémoire) dans le fichier JSON."""
    global reponses, FICHIER_REPONSES
    try:
        with open(FICHIER_REPONSES, 'w', encoding='utf-8') as f:
            # json.dump écrit la variable 'reponses' dans le fichier 'f'
            # indent=4 rend le fichier lisible (joli)
            # ensure_ascii=False permet de garder les accents (é, à, ç...)
            json.dump(reponses, f, indent=4, ensure_ascii=False)
        print("Info: Modifications sauvegardées dans reponses.json")
    except Exception as e:
        print(f"ERREUR lors de la sauvegarde : {e}")

# --- Démarrage de l'application ---
if __name__ == "__main__":
    
    # Création de la fenêtre principale
    fenetre = tk.Tk()
    fenetre.title("Chatbot")
    fenetre.resizable(True, True) # Fenêtre redimensionnable

    # Demander le nom de l'utilisateur
    nom_utilisateur = demander_nom_utilisateur()

    # Construction de l'index inversé. Essentiel !
    index_inverse = construire_index_inverse(reponses)

    # Couleurs et polices (accessibles globalement)
    couleur_fond = "#ECECEC"
    couleur_texte_utilisateur = "#000080"
    couleur_texte_chatbot = "#008080"
    police = ("Arial", 12)
    police_categorie = ("Arial", 12, "bold")

    fenetre.configure(bg=couleur_fond)

    # --- Configuration de la grille (Grid) ---
    fenetre.rowconfigure(0, weight=10) # Ligne 0 (chat) prend toute la hauteur
    fenetre.rowconfigure(1, weight=1)  # Ligne 1 (saisie) est petite
    fenetre.rowconfigure(2, weight=1)  # Ligne 2 (boutons) est petite
    fenetre.columnconfigure(0, weight=1) # 1 seule colonne principale qui prend tout

    # --- Zone d'affichage des messages ---
    # (Elle prend maintenant columnspan=2 pour occuper toute la largeur)
    zone_messages = tk.Text(fenetre, state="disabled", bg="#FFFFFF", font=police, wrap=tk.WORD, padx=10, pady=10)
    zone_messages.grid(row=0, column=0, padx=10, pady=10, sticky="nsew") 

    # --- SUPPRIMÉ ---
    # (L'ancienne 'zone_mots_cles' n'est plus créée ici)

    # Tags pour les couleurs
    zone_messages.tag_configure("utilisateur", foreground=couleur_texte_utilisateur)
    zone_messages.tag_configure("chatbot", foreground=couleur_texte_chatbot)
    
    # --- SUPPRIMÉ ---
    # (Le tag 'zone_mots_cles.tag_configure("categorie", ...)' est déplacé DANS la fonction)

    # --- Cadre pour la saisie (ligne 1) ---
    cadre_saisie = tk.Frame(fenetre, bg=couleur_fond)
    cadre_saisie.grid(row=1, column=0, padx=10, pady=(0, 5), sticky="ew") 
    cadre_saisie.columnconfigure(0, weight=1) # Le champ de saisie prend toute la place

    entree_utilisateur = tk.Entry(cadre_saisie, font=police)
    entree_utilisateur.grid(row=0, column=0, sticky="ew")

    bouton_envoyer = tk.Button(cadre_saisie, text="Envoyer", command=envoyer_message, font=police)
    bouton_envoyer.grid(row=0, column=1, padx=5)

    bouton_effacer = tk.Button(cadre_saisie, text="Effacer", command=effacer_messages, font=police)
    bouton_effacer.grid(row=0, column=2, padx=5)

    # --- Cadre pour les boutons d'options (ligne 2) ---
    cadre_options = tk.Frame(fenetre, bg=couleur_fond)
    cadre_options.grid(row=2, column=0, padx=10, pady=(0, 10), sticky="ew")
    cadre_options.columnconfigure(0, weight=1) # Le bouton 1 s'étend
    cadre_options.columnconfigure(1, weight=1) # Le bouton 2 s'étend
    
    # Bouton pour AJOUTER
    bouton_ajouter = tk.Button(cadre_options, text="Ajouter un mot-clé", command=ajouter_mot_cle_reponse, font=police)
    bouton_ajouter.grid(row=0, column=0, padx=(0,5), sticky="ew")

    # --- AJOUT ---
    # (Nouveau bouton qui appelle notre fonction modifiée)
    bouton_voir_mots = tk.Button(cadre_options, text="Voir les mots-clés", command=afficher_mots_cles, font=police)
    bouton_voir_mots.grid(row=0, column=1, padx=(5,0), sticky="ew")

    # Taille de la fenêtre initiale (plus large maintenant)
    fenetre.geometry("700x500") 
    
    # --- SUPPRIMÉ ---
    # (On n'appelle plus 'afficher_mots_cles()' au démarrage)

    # Bind pour la touche Entrée
    entree_utilisateur.bind("<Return>", lambda event: envoyer_message())
    
    # Mettre le focus sur le champ de saisie
    entree_utilisateur.focus()

    # Lancement de la boucle principale
    fenetre.mainloop()