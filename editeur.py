#
# 📝 Fichier: editeur.py
# (Version finale avec FLASK - simple et fiable)
#

import json
import os
from flask import Flask, render_template, request, redirect, url_for, flash, render_template_string

# On définit le nom de notre fichier de données
FICHIER_REPONSES = 'reponses.json'

# --- Fonctions pour lire et écrire le JSON ---

#
# 🧠 Dans editeur.py
# (Remplace 'charger_reponses' par celle-ci)
#

def charger_reponses():
    if not os.path.exists(FICHIER_REPONSES):
        return [] # Fichier non trouvé = liste vide
    try:
        # --- CORRECTION ---
        # On vérifie si le fichier est vide AVANT de le lire
        if os.path.getsize(FICHIER_REPONSES) == 0:
            return [] # Fichier vide = liste vide
        # --- FIN CORRECTION ---
        
        with open(FICHIER_REPONSES, 'r', encoding='utf-8') as f:
            return json.load(f)
    except json.JSONDecodeError:
        print(f"ERREUR: {FICHIER_REPONSES} est corrompu !")
        return None # On garde le None pour la gestion d'erreur
    except Exception as e:
        print(f"Erreur inconnue au chargement: {e}")
        return None

def sauvegarder_reponses(data):
    try:
        with open(FICHIER_REPONSES, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        print("Info: Modifications sauvegardées.")
        return True
    except Exception as e:
        print(f"ERREUR lors de la sauvegarde : {e}")
        return False

# --- Création de l'application Web ---
app = Flask(__name__)
# Clé secrète pour que les messages "flash" (notifications) fonctionnent
app.secret_key = 'une-cle-secrete-temporaire' 

# --- Définition des "pages" (routes) ---

#
# 🧠 Dans editeur.py
# (Remplace TOUT le bloc @app.route par celui-ci)
#

@app.route('/', methods=['GET', 'POST'])
def editeur_page():
    
    # --- Logique POST (quand on soumet le formulaire) ---
    if request.method == 'POST':
        categorie = request.form.get('categorie')
        mots_cles_str = request.form.get('mots_cles')
        reponse_str = request.form.get('reponse')
        
        # 1. Vérification
        if not categorie or not mots_cles_str or not reponse_str:
            flash("ERREUR: Veuillez remplir tous les champs.", "error")
            return redirect(url_for('editeur_page'))

        # 2. On charge les données
        reponses = charger_reponses()
        if reponses is None: # Si le fichier est corrompu
            flash(f"ERREUR: Impossible de lire {FICHIER_REPONSES}. Fichier corrompu.", "error")
            return redirect(url_for('editeur_page'))

        # 3. On formate les mots-clés
        mots_cles_final = mots_cles_str.strip().lower()
        if "," in mots_cles_str:
            mots_cles_final = [mot.strip().lower() for mot in mots_cles_str.split(",")]
        
        # 4. On crée le nouvel item
        nouvel_item = {
            "categorie": categorie.strip(),
            "mot_cle": mots_cles_final,
            "reponses": [reponse_str.strip()]
        }
        
        # 5. On l'ajoute et on sauvegarde
        reponses.append(nouvel_item)
        if sauvegarder_reponses(reponses):
            flash(f"Mot-clé '{mots_cles_final}' ajouté avec succès !", "success")
        else:
            flash("ERREUR lors de la sauvegarde.", "error")
            
        return redirect(url_for('editeur_page'))

    # --- Logique GET (quand on affiche la page) ---
    if request.method == 'GET':
        reponses = charger_reponses()
        
        # --- CORRECTION ---
        # Si le JSON est cassé, 'reponses' sera None. On gère ce cas.
        if reponses is None:
            # On envoie une page d'erreur simple
            return """
                <h1 style='color: red;'>ERREUR: reponses.json est corrompu.</h1>
                <p>Veuillez vérifier le fichier, le corriger (ou le vider en mettant juste '[]') 
                et relancer le serveur.</p>
                """, 500
        # --- FIN CORRECTION ---
            
        # Si on arrive ici, reponses n'est PAS None (il peut être [])
        categories_existantes = []
        if reponses: # Ce check est maintenant 100% sûr
             categories_existantes = sorted(list(set(item["categorie"] for item in reponses)))
        
        # Le HTML (pas de changement ici)
        HTML_TEMPLATE = """
        <!DOCTYPE html>
        <html lang="fr">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Éditeur Chatbot</title>
            <style>
                body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; 
                       background-color: #f0f2f5; margin: 0; padding: 20px; }
                .container { max-width: 800px; margin: auto; background: #fff; 
                             border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
                h1, h2 { text-align: center; color: #333; }
                form { padding: 20px; border-bottom: 1px solid #ddd; }
                label { display: block; margin-bottom: 5px; font-weight: 600; }
                input[type='text'], textarea { width: 95%; padding: 10px; margin-bottom: 15px; 
                                               border: 1px solid #ddd; border-radius: 4px; }
                button { background-color: #007bff; color: white; padding: 10px 15px; 
                         border: none; border-radius: 4px; cursor: pointer; font-size: 16px; }
                button:hover { background-color: #0056b3; }
                .categorie-list { padding: 10px 20px; font-size: 0.9em; color: #555; }
                .data-view { padding: 20px; }
                .message { padding: 15px; margin: 15px 20px; border-radius: 5px; }
                .message.success { background-color: #d4edda; color: #155724; }
                .message.error { background-color: #f8d7da; color: #721c24; }
            </style>
        </head>
        <body>
            <div class="container">
                <h1>📝 Éditeur de Vocabulaire</h1>
                
                {% with messages = get_flashed_messages(with_categories=true) %}
                  {% if messages %}
                    {% for category, message in messages %}
                      <div class="message {{ category }}">{{ message }}</div>
                    {% endfor %}
                  {% endif %}
                {% endwith %}

                <form action="/" method="POST">
                    <h2>Ajouter une nouvelle réponse</h2>
                    <label for="categorie">Catégorie</label>
                    <input type="text" id="categorie" name="categorie" placeholder="Ex: Nourriture">
                    
                    <div class="categorie-list">
                        <strong>Catégories existantes :</strong> 
                        {{ categories_str }}
                    </div>
                    
                    <label for="mots_cles">Mot(s)-clé(s)</label>
                    <input type="text" id="mots_cles" name="mots_cles" placeholder="Ex: pizza, hamburger">
                    
                    <label for="reponse">Réponse du Chatbot</label>
                    <textarea id="reponse" name="reponse" rows="3" placeholder="Ex: Je ne mange pas..."></textarea>
                    
                    <button type="submit">Ajouter et Sauvegarder</button>
                </form>
                
                <div class="data-view">
                    <h2>Vocabulaire actuel (reponses.json)</h2>
                    <pre style="background: #eee; padding: 10px; border-radius: 5px; overflow-x: auto;">{{ reponses_data }}</pre>
                </div>
            </div>
        </body>
        </html>
        """
        
        # Le code qui envoie le HTML (pas de changement)
        return render_template_string(
            HTML_TEMPLATE,
            categories_str=", ".join(categories_existantes),
            reponses_data=json.dumps(reponses, indent=2, ensure_ascii=False)
        )
        
        return render_template_string(
            HTML_TEMPLATE,
            categories_str=", ".join(categories_existantes),
            reponses_data=json.dumps(reponses, indent=2, ensure_ascii=False)
        )

# --- Démarrage de l'application ---
if __name__ == "__main__":
    print("Lancement de l'application Flask...")
    print("Ouvrez cette URL dans votre navigateur (PC ou téléphone sur le même Wi-Fi):")
    # host='0.0.0.0' rend le serveur visible sur ton réseau Wi-Fi
    app.run(host='0.0.0.0', port=5000, debug=False)