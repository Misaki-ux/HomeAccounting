import os
from flask import render_template
# pyrefly: ignore [missing-import]
from weasyprint import HTML

def generate_pdf(document, profile, client_name=None, date=None, description=None, qty=1, unit_price=0, total_amount=0):
    """Génère un PDF premium en utilisant WeasyPrint et un template HTML."""

    filename = f"{document.type}_{document.id}.pdf"
    static_dir = os.path.join(os.getcwd(), 'static', 'uploads')
    filepath = os.path.join(static_dir, filename)
    
    # Préparation du chemin de la signature pour WeasyPrint
    sig_path = None
    if profile and profile.signature_img:
        sig_path = os.path.join(static_dir, profile.signature_img)
        # WeasyPrint a besoin de préfixes file:// pour les chemins locaux dans certains contextes
        if os.name == 'nt': # Windows
            sig_path = 'file:///' + sig_path.replace('\\', '/')
        else:
            sig_path = 'file://' + sig_path

    # Rendu du template HTML
    html_content = render_template(
        'pdf_template.html',
        doc=document,
        profile=profile,
        client_name=client_name or document.client_name,
        date=date or document.date.strftime('%d/%m/%Y'),
        description=description,
        qty=qty,
        unit_price=unit_price,
        total_amount=total_amount,
        sig_path=sig_path
    )

    # Conversion en PDF
    HTML(string=html_content, base_url=os.getcwd()).write_pdf(filepath)

    return filename
