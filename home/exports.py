"""
Module utilitaire pour les exports PDF et Excel
"""
import sys
import os
from io import BytesIO
from datetime import datetime

from django.conf import settings
from django.http import HttpResponse
from django.template.loader import render_to_string
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.utils import get_column_letter

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import cm, mm
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image, PageBreak
    from reportlab.platypus.flowables import Flowable
    from reportlab.pdfgen import canvas
    from reportlab.lib.enums import TA_CENTER, TA_RIGHT
    from reportlab.lib.styles import ParagraphStyle
    REPORTLAB_IMPORT_ERROR = None
except Exception as e:
    colors = None
    A4 = None
    getSampleStyleSheet = None
    SimpleDocTemplate = None
    Table = None
    TableStyle = None
    Paragraph = None
    Spacer = None
    Image = None
    PageBreak = None
    Flowable = None
    canvas = None
    TA_CENTER = None
    TA_RIGHT = None
    ParagraphStyle = None
    mm = cm = 1
    REPORTLAB_IMPORT_ERROR = str(e)


class RestoPilotDocTemplate(SimpleDocTemplate):
    """Template de document PDF personnalisé avec en-tête et pied de page."""
    
    def __init__(self, *args, **kwargs):
        # Attention: SimpleDocTemplate utilise déjà l'attribut 'title'.
        # On stocke donc nos champs dans des attributs dédiés.
        self.rp_title = kwargs.pop('title', "Document RestoPilot")
        self.rp_meta_lines = kwargs.pop('meta_lines', [])
        SimpleDocTemplate.__init__(self, *args, **kwargs)
        self.pagesize = A4
        
    def draw_header_footer(self, canvas, doc):
        """Dessine en-tête et pied de page (callback ReportLab onFirstPage/onLaterPages)."""
        canvas.saveState()
        
        # En-tête branding: texte "RestoPilot" à gauche (sans logo)
        header_top = A4[1] - 22 * mm
        brand_x = 20 * mm
        brand_text_x = brand_x

        canvas.setFont("Helvetica-Bold", 12)
        canvas.setFillColor(colors.HexColor('#7C3AED'))
        canvas.drawString(brand_text_x, header_top - 9 * mm, "RestoPilot")

        # Titre du document (à droite)
        canvas.setFont("Helvetica-Bold", 12)
        canvas.setFillColor(colors.HexColor('#111827'))
        canvas.drawRightString(A4[0] - 20 * mm, header_top - 9 * mm, (self.rp_title or ""))
        
        # Ligne horizontale sous l'en-tête
        canvas.setStrokeColor(colors.HexColor('#7C3AED'))
        canvas.setLineWidth(1)
        canvas.line(20*mm, A4[1] - 35*mm, A4[0] - 20*mm, A4[1] - 35*mm)
        
        # Méta-informations
        canvas.setFont("Helvetica", 10)
        canvas.setFillColor(colors.black)
        y_pos = A4[1] - 45*mm
        for line in (self.rp_meta_lines or []):
            canvas.drawString(20*mm, y_pos, str(line))
            y_pos -= 5*mm
        
        # Pied de page
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.grey)
        
        # Date et heure de génération
        now = datetime.now().strftime("%d/%m/%Y %H:%M")
        canvas.drawString(20*mm, 15*mm, f"Document généré le {now}")
        
        # Numéro de page
        page_num = canvas.getPageNumber()
        canvas.drawRightString(A4[0] - 20*mm, 15*mm, f"Page {page_num}")
        
        # Ligne horizontale au-dessus du pied de page
        canvas.setStrokeColor(colors.lightgrey)
        canvas.setLineWidth(0.5)
        canvas.line(20*mm, 20*mm, A4[0] - 20*mm, 20*mm)
        
        canvas.restoreState()


def render_to_pdf(request, template_name, context, filename="document.pdf"):
    """
    Génère un PDF à partir d'un template HTML via WeasyPrint.
    """
    try:
        from weasyprint import HTML
    except Exception:
        html = (
            "<h3>Export PDF indisponible</h3>"
            "<p>Sur Windows, le PDF nécessite des composants système (GTK/Pango). "
            "Ils ne sont pas installés sur ce poste.</p>"
            "<p><strong>Solutions immédiates :</strong></p>"
            "<ul>"
            "<li>Utilise <strong>Excel (.xlsx)</strong> pour télécharger le rapport</li>"
            "<li>Utilise <strong>Imprimer</strong> (page HTML + impression USB)</li>"
            "</ul>"
            "<p>Pour activer le PDF : "
            "<a href='https://doc.courtbouillon.org/weasyprint/stable/first_steps.html#installation' target='_blank'>"
            "guide d'installation WeasyPrint</a></p>"
        )
        return HttpResponse(html, content_type="text/html; charset=utf-8", status=503)
    
    html_string = render_to_string(template_name, context, request=request)
    
    # Base URL pour les ressources statiques
    base_url = request.build_absolute_uri('/') if request else None
    
    html = HTML(string=html_string, base_url=base_url)
    pdf_bytes = html.write_pdf()
    
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


def render_table_pdf(title, meta_lines, headers, rows, filename="export.pdf"):
    """Génère un PDF simple (tableau) via ReportLab, compatible Windows sans GTK/Pango."""
    if SimpleDocTemplate is None:
        return HttpResponse(
            "PDF indisponible: 'reportlab' n'est pas disponible dans l'environnement Python utilisé par Django. "
            f"Python courant: {sys.executable}. "
            f"Erreur d'import: {REPORTLAB_IMPORT_ERROR or 'inconnue'}. "
            "Installe dans le même venv que ton serveur: env\\Scripts\\python -m pip install reportlab",
            status=500,
        )

    buffer = BytesIO()
    # Utiliser notre template personnalisé
    doc = RestoPilotDocTemplate(
        buffer, 
        pagesize=A4,
        title=title,
        meta_lines=meta_lines or [],
        leftMargin=20*mm,
        rightMargin=20*mm,
        topMargin=40*mm,
        bottomMargin=25*mm
    )
    
    styles = getSampleStyleSheet()
    # Styles personnalisés
    if 'RPTitle' not in styles:
        styles.add(ParagraphStyle(
            name='RPTitle',
            parent=styles['Title'],
            fontName='Helvetica-Bold',
            fontSize=16,
            textColor=colors.HexColor('#7C3AED'),
            spaceAfter=12
        ))
    if 'RPNormalCenter' not in styles:
        styles.add(ParagraphStyle(
            name='RPNormalCenter',
            parent=styles['Normal'],
            alignment=TA_CENTER
        ))
    if 'RPNormalRight' not in styles:
        styles.add(ParagraphStyle(
            name='RPNormalRight',
            parent=styles['Normal'],
            alignment=TA_RIGHT
        ))
    
    story = []

    # Espace pour l'en-tête
    story.append(Spacer(1, 10*mm))

    # Espace supplémentaire avant le tableau
    story.append(Spacer(1, 5*mm))

    table_data = [headers] + rows
    
    # Largeur totale disponible
    available_width = A4[0] - (doc.leftMargin + doc.rightMargin)
    
    # Calculer les largeurs des colonnes (toujours numériques)
    base_w = max(20 * mm, available_width / max(1, len(headers)))
    col_widths = [base_w for _ in headers]
    
    # Donner plus de place aux colonnes textuelles
    text_cols = {"Motif", "Description", "Nom"}
    num_cols = {"Montant (GNF)", "Prix (GNF)"}
    extra = 0
    for i, h in enumerate(headers):
        if h in text_cols:
            col_widths[i] = base_w * 1.7
            extra += col_widths[i] - base_w
        elif h in num_cols:
            col_widths[i] = base_w * 1.1
            extra += col_widths[i] - base_w
    
    # Normaliser pour rentrer dans la page
    total_w = sum(col_widths)
    if total_w > 0:
        scale = available_width / total_w
        col_widths = [w * scale for w in col_widths]

    t = Table(table_data, hAlign='LEFT', colWidths=col_widths, repeatRows=1)

    t.setStyle(TableStyle([
        # Header
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#6D28D9')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
        ('TOPPADDING', (0, 0), (-1, 0), 10),

        # Body
        ('INNERGRID', (0, 0), (-1, -1), 0.25, colors.lightgrey),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.grey),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F5F3FF')]),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 7),
        ('TOPPADDING', (0, 1), (-1, -1), 7),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
    ]))
    
    # Styles spéciaux pour certaines colonnes
    if rows:
        # Aligner à droite les colonnes numériques (montants)
        for i, header in enumerate(headers):
            if header in ["Montant (GNF)", "Prix (GNF)"]:
                t.setStyle(TableStyle([
                    ('ALIGN', (i, 0), (i, -1), 'RIGHT'),
                ]))
        
        # Mise en évidence des totaux
        if len(rows) > 1:
            last_row = len(table_data) - 1
            if any(cell.startswith("Total") for cell in table_data[last_row] if isinstance(cell, str)):
                t.setStyle(TableStyle([
                    ('BACKGROUND', (0, last_row), (-1, last_row), colors.HexColor('#EDE9FE')),
                    ('FONTNAME', (0, last_row), (-1, last_row), 'Helvetica-Bold'),
                ]))

    story.append(t)
    
    # Espace après le tableau
    story.append(Spacer(1, 10*mm))
    
    doc.build(story, onFirstPage=doc.draw_header_footer, onLaterPages=doc.draw_header_footer)

    pdf = buffer.getvalue()
    buffer.close()

    response = HttpResponse(pdf, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


def render_to_excel(data, columns, filename="export.xlsx", sheet_title="Export", title=None):
    """
    Génère un fichier Excel à partir de données.
    
    Args:
        data: liste de dicts ou liste de tuples
        columns: liste de tuples (header, key) ou liste de headers si data est une liste de tuples
        filename: nom du fichier
        sheet_title: titre de la feuille
        title: titre en haut du document (optionnel)
    
    Returns:
        HttpResponse avec le fichier Excel
    """
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_title
    
    # Styles
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="7C3AED", end_color="7C3AED", fill_type="solid")  # Violet RestoPilot
    header_alignment = Alignment(horizontal="center", vertical="center")
    thin_border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    
    row_num = 1
    
    # Titre du document (optionnel)
    if title:
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(columns))
        title_cell = ws.cell(row=1, column=1, value=title)
        title_cell.font = Font(bold=True, size=14)
        title_cell.alignment = Alignment(horizontal="center")
        row_num = 3
    
    # En-têtes
    for col_num, col_info in enumerate(columns, 1):
        header = col_info[0] if isinstance(col_info, tuple) else col_info
        cell = ws.cell(row=row_num, column=col_num, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
        cell.border = thin_border
    
    row_num += 1
    
    # Données
    for item in data:
        for col_num, col_info in enumerate(columns, 1):
            if isinstance(col_info, tuple) and len(col_info) > 1:
                key = col_info[1]
                if isinstance(item, dict):
                    value = item.get(key, "")
                else:
                    value = getattr(item, key, "") if hasattr(item, key) else ""
            elif isinstance(item, (list, tuple)):
                value = item[col_num - 1] if col_num - 1 < len(item) else ""
            else:
                value = item
            
            cell = ws.cell(row=row_num, column=col_num, value=value)
            cell.border = thin_border
            cell.alignment = Alignment(horizontal="left")
        row_num += 1
    
    # Ajuster largeur des colonnes
    for col_num in range(1, len(columns) + 1):
        col_letter = get_column_letter(col_num)
        ws.column_dimensions[col_letter].width = 18
    
    # Générer la réponse
    output = BytesIO()
    wb.save(output)
    output.seek(0)
    
    response = HttpResponse(
        output.read(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


def render_print_page(request, template_name, context):
    """
    Rend une page HTML optimisée pour l'impression (window.print).
    """
    return render_to_string(template_name, context, request=request)
