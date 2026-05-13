import smtplib
import base64
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

def generate_oauth2_string(user, auth_token):
    """Génère la chaîne d'authentification standard XOAUTH2"""
    auth_string = f"user={user}\1auth=Bearer {auth_token}\1\1"
    return base64.b64encode(auth_string.encode()).decode()

def send_client_email(to_email, subject, body):
    # Récupération des variables d'environnement
    sender_email = os.getenv("MAIL_ADDRESS")
    # Ce token est obtenu via le flux SSO (Google Cloud / Azure)
    access_token = os.getenv("OAUTH2_TOKEN") 
    
    smtp_server = "smtp.gmail.com"
    smtp_port = 587

    msg = MIMEMultipart()
    msg['From'] = sender_email
    msg['To'] = to_email
    msg['Subject'] = subject
    msg.attach(MIMEText(body, 'html')) # Passage en HTML pour plus de style

    try:
        server = smtplib.SMTP(smtp_server, smtp_port)
        server.set_debuglevel(1)
        server.ehlo()
        server.starttls()
        server.ehlo()
        
        # Authentification via le token SSO au lieu du mot de passe
        auth_string = generate_oauth2_string(sender_email, access_token)
        server.docmd("AUTH", "XOAUTH2 " + auth_string)
        
        server.send_message(msg)
        server.quit()
        return True
    except Exception as e:
        print(f"Échec de l'envoi sécurisé : {e}")
        return False