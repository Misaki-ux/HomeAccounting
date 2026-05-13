import random

# Base de données de templates pour éviter l'usage d'IA externe (gain de place au déploiement)
TEMPLATES = {
    "DEVIS": [
        "Bonjour {client_name},\n\nComme convenu, vous trouverez ci-joint le devis concernant votre projet. Je reste à votre entière disposition pour en discuter ou apporter des modifications si nécessaire.\n\nMontant estimé : {amount}€.\n\nCordialement,\n{profile_name}",
        "Hello {client_name} !\n\nVoici le devis détaillé pour la prestation demandée ({amount}€). N'hésitez pas à me faire signe si tout vous semble correct pour que nous puissions démarrer.\n\nÀ très vite,\n{profile_name}",
        "Cher(e) {client_name},\n\nSuite à nos récents échanges, j'ai le plaisir de vous transmettre le devis d'un montant de {amount}€. Ce document récapitule l'ensemble des points abordés.\n\nBien à vous,\n{profile_name}"
    ],
    "FACTURE": [
        "Bonjour {client_name},\n\nVeuillez trouver ci-joint la facture d'un montant de {amount}€ correspondant à la prestation terminée. Je vous remercie pour votre confiance.\n\nCordialement,\n{profile_name}",
        "Hello {client_name},\n\nLe projet est bouclé ! Voici la facture finale ({amount}€). Ce fut un plaisir de travailler avec vous.\n\nÀ bientôt,\n{profile_name}",
        "Bonjour {client_name},\n\nJ'espère que vous allez bien. Je vous transmets la facture pour les derniers travaux réalisés ({amount}€). Merci pour le règlement à réception.\n\nBelle journée,\n{profile_name}"
    ],
    "DEFAULT": [
        "Bonjour {client_name},\n\nVeuillez trouver ci-joint le document ({doc_type}) d'un montant de {amount}€.\n\nCordialement,\n{profile_name}"
    ]
}

def generate_client_email(client_name, doc_type, amount, profile_name):
    """Sélectionne un template professionnel aléatoire pour éviter l'usage de Gemini."""
    
    # Normalisation du type de document
    doc_key = "DEVIS" if "DEVIS" in doc_type.upper() else "FACTURE" if "FACTURE" in doc_type.upper() else "DEFAULT"
    
    # Choix d'une variation
    options = TEMPLATES.get(doc_key, TEMPLATES["DEFAULT"])
    template = random.choice(options)
    
    # Remplissage des variables
    return template.format(
        client_name=client_name,
        amount=amount,
        profile_name=profile_name,
        doc_type=doc_type
    )

def analyze_business_trends(docs, expenses):
    """Analyse les tendances business localement sans IA externe."""
    total_revenue = sum(d.amount for d in docs if d.status == 'Payé')
    total_expenses = sum(e.amount for e in expenses)
    margin = total_revenue - total_expenses
    
    status = "Excellente" if margin > 0 else "À surveiller"
    
    return {
        "summary": f"Votre santé financière est {status}.",
        "revenue": f"{total_revenue:.2f} €",
        "expenses": f"{total_expenses:.2f} €",
        "margin": f"{margin:.2f} €",
        "advice": "Continuez à suivre vos factures impayées pour optimiser votre trésorerie."
    }
