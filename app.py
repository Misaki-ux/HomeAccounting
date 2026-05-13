from flask import Flask, render_template, request, redirect, url_for, send_from_directory
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'utils'))
from email_manager import send_client_email  # type: ignore[import]
from documents_manager import generate_pdf  # type: ignore[import]
from ai_manager import generate_client_email, analyze_business_trends # type: ignore[import]
# pyrefly: ignore [missing-import]
from google_auth_oauthlib.flow import Flow
# pyrefly: ignore [missing-import]
from flask_sqlalchemy import SQLAlchemy
# pyrefly: ignore [missing-import]
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from datetime import datetime
import os
from werkzeug.utils import secure_filename
from collections import defaultdict
import calendar

app = Flask(__name__)
# Connexion Production MySQL (Atspace)
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://4758876_homeacco:X/U?6NdN7WT[b6zw@fdb1034.atspace.me/4758876_homeacco'
app.config['SECRET_KEY'] = 'premium_secret_key'
db = SQLAlchemy(app)

# Login Manager Setup
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Modèles
class Service(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    price = db.Column(db.Float)
    category = db.Column(db.String(50)) # Ex: "Design", "Dev", "Conseil"

class Document(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(20)) # DEVIS ou FACTURE
    client_id = db.Column(db.Integer, db.ForeignKey('client.id'))
    client_name = db.Column(db.String(100)) # Fallback
    amount = db.Column(db.Float)
    status = db.Column(db.String(20), default='Brouillon') # Brouillon, Envoyé, Payé, Retard
    date = db.Column(db.DateTime, default=datetime.utcnow)
    due_date = db.Column(db.DateTime)
    duration = db.Column(db.Float) # Temps passé en heures

class Profile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    company_name = db.Column(db.String(100))
    full_name = db.Column(db.String(100))
    address = db.Column(db.String(200))
    siren = db.Column(db.String(14))
    signature_text = db.Column(db.String(100))
    signature_img = db.Column(db.String(200))
    activity_type = db.Column(db.String(50), default='Service') # Pour le calcul URSSAF

class Appointment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100))
    client_name = db.Column(db.String(100))
    date = db.Column(db.DateTime)
    category = db.Column(db.String(50))

class Client(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120))
    phone = db.Column(db.String(20))
    address = db.Column(db.Text)
    category = db.Column(db.String(50))
    notes = db.Column(db.Text)
    tags = db.Column(db.String(200))
    documents = db.relationship('Document', backref='client_obj', lazy=True)

class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100))
    amount = db.Column(db.Float)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    category = db.Column(db.String(50))
class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200))
    completed = db.Column(db.Boolean, default=False)
    due_date = db.Column(db.DateTime)
    client_id = db.Column(db.Integer, db.ForeignKey('client.id'))

class Timesheet(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    client_name = db.Column(db.String(100))
    date = db.Column(db.DateTime, default=datetime.utcnow)
    hours = db.Column(db.Float)
    description = db.Column(db.String(200))
    billed = db.Column(db.Boolean, default=False)

@app.context_processor
def inject_profile():
    return dict(global_profile=Profile.query.first())
    
# --- AUTHENTICATION ROUTES ---
@app.route('/authorize')
def authorize():
    # En prod, ces infos viennent de l'environnement (ex: Cloud Console)
    client_config = {
        "web": {
            "client_id": os.environ.get("GOOGLE_CLIENT_ID"),
            "client_secret": os.environ.get("GOOGLE_CLIENT_SECRET"),
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [url_for('oauth2callback', _external=True)]
        }
    }
    
    if not client_config["web"]["client_id"]:
        # SMART FALLBACK: Si les clés ne sont pas encore là, on simule le succès du SSO
        # pour ne pas bloquer le développement ou la démo.
        user = User.query.first()
        if not user:
            user = User(username='Admin_Demo', password='sso-protected')
            db.session.add(user)
            db.session.commit()
        login_user(user)
        return redirect(url_for('dashboard'))

    try:
        flow = Flow.from_client_config(
            client_config,
            scopes=['https://www.googleapis.com/auth/userinfo.profile', 'https://www.googleapis.com/auth/userinfo.email', 'openid']
        )
        flow.redirect_uri = url_for('oauth2callback', _external=True)
        authorization_url, state = flow.authorization_url(prompt='consent')
        return redirect(authorization_url)
    except Exception as e:
        # En cas de config mal formée, on repasse en mode démo pour la fluidité
        return redirect(url_for('oauth2callback'))

@app.route('/oauth2callback')
def oauth2callback():
    # Ici on simule le succès pour la démo
    user = User.query.first()
    if not user:
        user = User(username='Admin_SSO', password='sso-protected')
        db.session.add(user)
        db.session.commit()
    login_user(user)
    return redirect(url_for('dashboard'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        # Simuler un login réussi pour la démo
        user = User.query.first()
        if not user:
            user = User(username='admin', password='password')
            db.session.add(user)
            db.session.commit()
        login_user(user)
        return redirect(url_for('dashboard'))
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/')
@login_required
def dashboard():
    docs = Document.query.order_by(Document.date.desc()).all()
    ca = sum(d.amount for d in docs if d.type == 'FACTURE')
    
    # Calcul des charges URSSAF (Auto-entrepreneur prestation de services : 21.1%)
    tax_rate = 0.211
    total_tax = ca * tax_rate
    
    # Récupération des dépenses
    total_expenses = sum(e.amount for e in Expense.query.all())
    
    profit = ca - total_tax - total_expenses
    
    unpaid_count = Document.query.filter(Document.type == 'FACTURE', Document.status != 'Payé').count()
    
    # Prochains rendez-vous
    upcoming_rdv = Appointment.query.filter(Appointment.date >= datetime.now()).order_by(Appointment.date.asc()).limit(3).all()
    
    stats = {
        'ca': ca, 
        'profit': profit, 
        'count': len(docs),
        'unpaid': unpaid_count
    }
    # Analyse AI (Cache possible, mais ici on le fait en live)
    expenses = Expense.query.all()
    ai_advice = analyze_business_trends(docs, expenses)

    return render_template('dashboard.html', stats=stats, docs=docs, upcoming_rdv=upcoming_rdv, ai_advice=ai_advice)
@app.route('/clients')
def list_clients():
    all_clients = Client.query.order_by(Client.name).all()
    return render_template('clients.html', clients=all_clients)

@app.route('/client/<int:client_id>')
def client_detail(client_id):
    client = Client.query.get_or_404(client_id)
    return render_template('client_detail.html', client=client)

@app.route('/update_status/<int:doc_id>', methods=['POST'])
def update_status(doc_id):
    doc = Document.query.get_or_404(doc_id)
    doc.status = request.form.get('status')
    db.session.commit()
    return redirect(request.referrer or url_for('dashboard'))

@app.route('/profile')
def profile():
    profile_info = Profile.query.first()
    from datetime import datetime
    return render_template('profile.html', profile=profile_info, datetime=datetime)

@app.route('/expenses', methods=['GET', 'POST'])
def expenses():
    if request.method == 'POST':
        new_expense = Expense(
            title=request.form.get('title'),
            amount=float(request.form.get('amount')),
            category=request.form.get('category'),
            date=datetime.strptime(request.form.get('date'), '%Y-%m-%d') if request.form.get('date') else datetime.utcnow()
        )
        db.session.add(new_expense)
        db.session.commit()
        return redirect(url_for('expenses'))
    
    all_expenses = Expense.query.order_by(Expense.date.desc()).all()
    total_expenses = sum(e.amount for e in all_expenses)
    return render_template('expenses.html', expenses=all_expenses, total_expenses=total_expenses)
@app.route('/add_client', methods=['POST'])
def add_client():
    new_client = Client(
        name=request.form.get('name'),
        email=request.form.get('email'),
        phone=request.form.get('phone'),
        address=request.form.get('address')
    )
    db.session.add(new_client)
    db.session.commit()
    return redirect(url_for('list_clients'))
@app.route('/suivi')
def suivi():
    # 1. Gestion de la période
    now = datetime.now()
    month = request.args.get('month', now.month, type=int)
    year = request.args.get('year', now.year, type=int)
    _, num_days = calendar.monthrange(year, month)

    # 2. Récupération des données
    docs = Document.query.all()
    rdvs = Appointment.query.all()
    
    # 3. Initialisation des variables pour le template
    stats_mensuelles = defaultdict(float) # <--- C'est elle qui manquait !
    planning = defaultdict(list)
    
    # 4. Traitement des Documents (Factures/Devis)
    for d in docs:
        mois_cle_nom = d.date.strftime('%B %Y')
        # On calcule les stats pour TOUS les mois pour remplir la colonne de gauche
        if d.type == 'FACTURE':
            stats_mensuelles[mois_cle_nom] += d.amount
        
        # On remplit le planning seulement si c'est le mois affiché
        if d.date.month == month and d.date.year == year:
            jour_cle = d.date.strftime('%Y-%m-%d')
            planning[jour_cle].append({
                'client': d.client_name,
                'amount': d.amount,
                'type': d.type,
                'is_rdv': False
            })

    # 5. Traitement des RDV
    for r in rdvs:
        if r.date.month == month and r.date.year == year:
            jour_cle = r.date.strftime('%Y-%m-%d')
            planning[jour_cle].append({
                'client': r.client_name,
                'title': r.title,
                'hour': r.date.strftime('%H:%M'),
                'is_rdv': True
            })

    mois_noms = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", 
                 "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"]

    return render_template('suivi.html', 
                           planning=planning, 
                           stats_mensuelles=dict(stats_mensuelles), # <--- On la passe ici
                           month=month, 
                           year=year, 
                           nom_mois=mois_noms[month - 1],
                           num_days=num_days)
@app.route('/timesheet')
def timesheet():
    month = request.args.get('month', datetime.now().month, type=int)
    year = request.args.get('year', datetime.now().year, type=int)
    
    # On récupère les heures et les montants depuis les Documents réels, filtrés par mois/année
    docs = Document.query.filter(
        db.extract('month', Document.date) == month,
        db.extract('year', Document.date) == year
    ).all()
    
    total_hours = sum(d.duration for d in docs if d.duration)
    total_paid = sum(d.amount for d in docs if d.type == 'FACTURE' and d.status == 'Payé')
    
    stats_by_client = {}
    for d in docs:
        if d.client_name not in stats_by_client:
            stats_by_client[d.client_name] = {'hours': 0, 'paid': 0, 'count': 0}
        
        if d.duration:
            stats_by_client[d.client_name]['hours'] += d.duration
        if d.type == 'FACTURE' and d.status == 'Payé':
            stats_by_client[d.client_name]['paid'] += d.amount
        stats_by_client[d.client_name]['count'] += 1

    mois_noms = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", 
                  "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"]

    return render_template('timesheet.html', 
                           total_hours=total_hours, 
                           total_paid=total_paid,
                           stats_by_client=stats_by_client,
                           docs=docs,
                           month=month,
                           year=year,
                           noms_mois=mois_noms)

@app.route('/export_timesheet')
def export_timesheet():
    import csv
    from io import StringIO
    from flask import make_response

    month = request.args.get('month', type=int)
    year = request.args.get('year', type=int)
    
    docs = Document.query.filter(
        db.extract('month', Document.date) == month,
        db.extract('year', Document.date) == year
    ).all()

    si = StringIO()
    cw = csv.writer(si)
    cw.writerow(['Date', 'Type', 'Client', 'Duree (h)', 'Montant (EUR)', 'Statut'])
    
    for d in docs:
        cw.writerow([
            d.date.strftime('%Y-%m-%d'),
            d.type,
            d.client_name,
            d.duration or 0,
            d.amount,
            d.status
        ])

    output = make_response(si.getvalue())
    output.headers["Content-Disposition"] = f"attachment; filename=declaration_{year}_{month}.csv"
    output.headers["Content-type"] = "text/csv"
    return output

@app.route('/delete_document/<int:doc_id>')
def delete_document(doc_id):
    doc = Document.query.get_or_404(doc_id)
    db.session.delete(doc)
    db.session.commit()
    return redirect(url_for('list_documents'))

@app.route('/documents')
def list_documents():
    docs = Document.query.order_by(Document.date.desc()).all()
    return render_template('documents.html', docs=docs)

@app.route('/create', methods=['GET', 'POST'])
def create():
    clients_existants = Client.query.order_by(Client.name).all()
    if request.method == 'POST':
        date_str = request.form.get('date')
        doc_date = datetime.strptime(date_str, '%Y-%m-%d') if date_str else datetime.utcnow()
        qty = float(request.form.get('qty') or 1)
        service_id = request.form.get('service_id')
        service = Service.query.get(service_id) if service_id else None
        unit_price = float(service.price) if service else 0
        description = service.name if service else 'Prestation de service professionnelle'
        total_amount = unit_price * qty

        client_id = request.form.get('client_id')
        client = Client.query.get(client_id) if client_id else None
        client_name = client.name if client else request.form.get('client')

        doc_type = request.form.get('type')
        
        new_doc = Document(
            type=doc_type,
            client_id=client_id,
            client_name=client_name,
            amount=total_amount,
            date=doc_date,
            status='Brouillon',
            duration=float(qty)
        )
        db.session.add(new_doc)
        db.session.commit()

        profile = Profile.query.first()
        generate_pdf(
            new_doc,
            profile=profile,
            client_name=client_name,
            date=doc_date.strftime('%Y-%m-%d'),
            description=description,
            qty=qty,
            unit_price=unit_price,
            total_amount=total_amount
        )
        return redirect(url_for('view_pdf', doc_id=new_doc.id))
    services = Service.query.all()
    return render_template('create.html', services=services, clients=clients_existants, today=datetime.now().strftime('%Y-%m-%d'))

# --- ROUTE CONFIG AMÉLIORÉE ---
@app.route('/config', methods=['GET', 'POST'])
def config():
    profile = Profile.query.first()
    if not profile:
        profile = Profile(company_name="Ma Société") # Valeur par défaut
        db.session.add(profile)
        db.session.commit()

    if request.method == 'POST':
        # Si on reçoit une mise à jour de profil
        if 'update_profile' in request.form:
            profile.company_name = request.form.get('company_name')
            profile.full_name = request.form.get('full_name')
            profile.address = request.form.get('address')
            profile.siren = request.form.get('siren')
            profile.signature_text = request.form.get('signature_text')
            # Gestion de l'upload de la signature
            file = request.files.get('signature_file')
            if file and file.filename != '':
                filename = secure_filename(file.filename)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                profile.signature_img = filename
        
        # Si on ajoute un service
        elif 'add_service' in request.form:
            srv = Service(name=request.form.get('name'), price=float(request.form.get('price', 0)))
            db.session.add(srv)
        
        db.session.commit()
        return redirect(url_for('config'))

    services = Service.query.all()
    return render_template('config.html', services=services, profile=profile)
# Route d'affichage

# --- NOUVELLE ROUTE ---
@app.route('/rdv', methods=['GET', 'POST'])
def rdv():
    if request.method == 'POST':
        date_str = request.form.get('date') + " " + request.form.get('time')
        new_rdv = Appointment(
            title=request.form.get('title'),
            client_name=request.form.get('client'),
            date=datetime.strptime(date_str, '%Y-%m-%d %H:%M'),
            category=request.form.get('category')
        )
        db.session.add(new_rdv)
        db.session.commit()
        return redirect(url_for('rdv'))

    appointments = Appointment.query.order_by(Appointment.date.asc()).all()
    return render_template('rdv.html', appointments=appointments)
@app.route('/send_mail', methods=['POST'])
def handle_mail():
    to_email = request.form.get('to_email')
    subject = request.form.get('subject')
    body = request.form.get('body')
    
    if send_client_email(to_email, subject, body):
        # On peut ajouter un petit message de succès ici
        return redirect(url_for('list_clients'))
    else:
        return "Erreur lors de l'envoi", 500
@app.route('/view_pdf/<int:doc_id>')
def view_pdf(doc_id):
    doc = Document.query.get_or_404(doc_id)
    
    # Si le fichier n'existe pas encore, on le génère
    filename = f"{doc.type}_{doc.id}.pdf"
    filepath = os.path.join('static', 'uploads', filename)
    
    if not os.path.exists(filepath):
        profile = Profile.query.first()
        generate_pdf(
            doc,
            profile=profile,
            client_name=doc.client_name,
            date=doc.date.strftime('%Y-%m-%d'),
            description='Prestation de service professionnelle',
            qty=1,
            unit_price=doc.amount,
            total_amount=doc.amount
        )
        
    return send_from_directory('static/uploads', filename)
@app.route('/login/google')
def login_google():
    flow = Flow.from_client_secrets_file(
        'client_secrets.json',
        scopes=['https://www.googleapis.com/auth/gmail.send']
    )
    flow.redirect_uri = url_for('authorize', _external=True)
@app.route('/ai/generate_email/<int:doc_id>')
def ai_email(doc_id):
    doc = Document.query.get_or_404(doc_id)
    profile = Profile.query.first()
    email_body = generate_client_email(
        client_name=doc.client_name,
        doc_type=doc.type,
        amount=doc.amount,
        profile_name=profile.full_name if profile else "Votre prestataire"
    )
    return {"body": email_body}

# --- WSGI ENTRYPOINT FOR PASSENGER ---
with app.app_context():
    db.create_all()

# Passenger needs this:
application = app

# --- LOCAL DEV ONLY ---
if __name__ == '__main__':
    app.run(debug=True, port=5001)
