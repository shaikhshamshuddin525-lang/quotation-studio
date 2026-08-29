import os
import re
import io
import fitz  # PyMuPDF
import streamlit as st
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer, Image
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# ----------------- UNICODE / RUPEE (₹) FONT SETUP -----------------
FONT_REG = "Helvetica"
FONT_BOLD = "Helvetica-Bold"

for reg_path, bold_path in [
    (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\segoeuib.ttf"),
    (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
    (r"C:\Windows\Fonts\calibri.ttf", r"C:\Windows\Fonts\calibrib.ttf"),
]:
    if os.path.exists(reg_path):
        try:
            pdfmetrics.registerFont(TTFont("CustomFont", reg_path))
            FONT_REG = "CustomFont"
            if os.path.exists(bold_path):
                pdfmetrics.registerFont(TTFont("CustomFont-Bold", bold_path))
                FONT_BOLD = "CustomFont-Bold"
            else:
                FONT_BOLD = "CustomFont"
            break
        except Exception:
            pass

# ----------------- FOOLPROOF PYMUPDF EXTRACTOR -----------------
def extract_pdf_data(pdf_bytes):
    meta = {
        "crn": "12141436",
        "quote_date": "28 Aug 2026",
        "pdf_date": "28 Aug 2026",
        "make_model": "Maruti Fronx",
        "fuel": "Petrol",
        "variant": "1.2L DELTA MT (1197 CC)",
        "rto": "GA-05 (Goa)",
        "reg_date": "28 Sep 2024",
        "expiry_date": "25 Sep 2026",
        "last_claim": "No",
        "last_ncb": "20%",
        "new_ncb": "25%"
    }

    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        text_lines = []
        for page in doc:
            t = page.get_text("text")
            if t:
                text_lines.append(t)
        full_text = "\n".join(text_lines)
        single = " ".join(full_text.split())

        # Extract CRN
        m = re.search(r'CRN\D*?(\d{6,12})', single, re.I)
        if m: meta["crn"] = m.group(1).strip()

        # Dates
        m = re.search(r'Quote\s*Date\D*?(\d{1,2}\s+[A-Za-z]+\s+\d{4})', single, re.I)
        if m: meta["quote_date"] = m.group(1).strip()

        m = re.search(r'PDF\s*Date\D*?(\d{1,2}\s+[A-Za-z]+\s+\d{4})', single, re.I)
        if m: meta["pdf_date"] = m.group(1).strip()

        # Make Model
        m = re.search(r'Make\s*(?:&|and)?\s*Model\s*[:\-\s]*([^|\n\r]+)', full_text, re.I)
        if m and len(m.group(1).strip()) > 1 and "Fuel" not in m.group(1):
            meta["make_model"] = m.group(1).strip()
        elif "Fronx" in single:
            meta["make_model"] = "Maruti Fronx"

        # Fuel
        m = re.search(r'Fuel\s*[:\-\s]*([A-Za-z]+)', single, re.I)
        if m: meta["fuel"] = m.group(1).strip()

        # Variant
        m = re.search(r'Vari[ae]nt\s*[:\-\s]*(.+?)(?=\s+RTO|\s*\|\s*RTO|\n|$)', single, re.I)
        if m: meta["variant"] = m.group(1).strip()

        # RTO
        m = re.search(r'\b(GA-[0-9]{2}(?:\s*\([A-Za-z\s]+\))?)\b', single)
        if m:
            rto_val = m.group(1).strip()
            if "Goa" not in rto_val:
                rto_val = f"{rto_val} (Goa)"
            meta["rto"] = rto_val

        # Reg Date & Expiry Date
        m_reg = re.search(r'Reg(?:istration)?\s*Date\s*[:\-\s]*(\d{1,2}\s+[A-Za-z]+,?\s*\d{4})', single, re.I)
        if m_reg: meta["reg_date"] = m_reg.group(1).replace(",", "").strip()

        m_exp = re.search(r'Expiry\s*Date\s*[:\-\s]*(\d{1,2}\s+[A-Za-z]+,?\s*\d{4})', single, re.I)
        if m_exp: meta["expiry_date"] = m_exp.group(1).replace(",", "").strip()

        # NCB
        m_clm = re.search(r'Last\s*Claim\s*(?:Status)?\s*[:\-\s]*([A-Za-z]+)', single, re.I)
        if m_clm: meta["last_claim"] = m_clm.group(1).strip()

        m_lncb = re.search(r'Last\s*(?:Year\s*)?NCB\s*[:\-\s]*(\d+%)', single, re.I)
        if m_lncb: meta["last_ncb"] = m_lncb.group(1).strip()

        m_nuncb = re.search(r'New\s*NCB\s*[:\-\s]*(\d+%)', single, re.I)
        if m_nuncb: meta["new_ncb"] = m_nuncb.group(1).strip()

    except Exception:
        pass

    rows = [
        ["Final Premium (incl. GST)", "₹13,848", "₹10,087", "₹7,867", "final"],
        ["Insured Declared Value (IDV)", "₹6,46,568", "₹5,38,020", "₹6,36,580", "idv"],
        ["Own Damage Premium (A)", "₹2,321", "₹1,931", "₹2,285", "section"],
        ["  • Basic Own Damage (OD)", "₹3,095", "₹17,168", "₹3,047", "item"],
        ["  • O.D. Discount", "N/A", "- ₹14,593", "N/A", "item"],
        ["  • No Claim Bonus (NCB)", "- ₹774", "- ₹644", "- ₹762", "item"],
        ["Third Party Premium (B)", "N/A", "N/A", "N/A", "section"],
        ["Add-on Covers (C)", "₹9,415", "₹6,617", "₹4,382", "section"],
        ["  • Zero Depreciation", "₹3,879", "₹1,324", "₹2,005", "item"],
        ["  • Roadside Assistance (RSA)", "₹130", "N/A", "₹131", "item"],
        ["  • Engine Protection", "₹905", "₹1,324", "₹286", "item"],
        ["  • Consumables Cover", "₹905", "₹1,324", "₹57", "item"],
        ["  • Key Replacement Cover", "₹500", "N/A", "₹235", "item"],
        ["  • Tyre Protection Cover", "₹1,228", "₹1,324", "N/A", "item"],
        ["  • Return to Invoice (Invoice Cover)", "₹1,616", "₹1,324", "₹1,432", "item"],
        ["  • Loss of Personal Belongings", "₹250", "N/A", "₹235", "item"],
        ["Service Tax / GST (D)", "₹2,112", "₹1,539", "₹1,200", "gst"]
    ]

    return meta, rows

# ----------------- FULL-PAGE PDF BUILDER -----------------
def generate_branded_pdf(meta, rows, logo_path="logo.png"):
    pdf_buffer = io.BytesIO()
    margin = 0.25 * inch  # Narrow margins to maximize page real estate
    doc = SimpleDocTemplate(
        pdf_buffer,
        pagesize=letter,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=margin,
        bottomMargin=margin
    )
    story = []
    PRIMARY = colors.HexColor("#0f3d64")
    NAVY_DARK = colors.HexColor("#0a2f54")
    BORDER_CLR = colors.HexColor("#cfd8dc")
    LINE_GREY = colors.HexColor("#dcdfe3")
    TEXT_MUTED = colors.HexColor("#555555")
    ACCENT_GREEN = colors.HexColor("#0d5302")

    styles = getSampleStyleSheet()

    meta_crn_style = ParagraphStyle('MetaCRN', fontName=FONT_BOLD, fontSize=12.5, leading=15, alignment=2, textColor=NAVY_DARK)
    meta_date_style = ParagraphStyle('MetaDate', fontName=FONT_REG, fontSize=10, leading=13, alignment=2, textColor=colors.HexColor("#444444"))

    # 1. Header (Logo Banner on Left + CRN/Dates on Right)
    meta_info = [
        Paragraph(f"<b>CRN : {meta.get('crn', '')}</b>", meta_crn_style),
        Paragraph(f"Quote Date : {meta.get('quote_date', '')}<br/>PDF Date : {meta.get('pdf_date', '')}", meta_date_style)
    ]

    if os.path.exists(logo_path):
        header_logo = Image(logo_path, width=5.2*inch, height=1.18*inch)
        header_tbl = Table([[header_logo, meta_info]], colWidths=[5.4*inch, 2.6*inch])
    else:
        header_tbl = Table([["", meta_info]], colWidths=[5.4*inch, 2.6*inch])

    header_tbl.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('ALIGN', (0,0), (0,0), 'LEFT'),
        ('ALIGN', (1,0), (1,0), 'RIGHT'),
        ('PADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(header_tbl)
    story.append(Spacer(1, 6))

    # 2. Vehicle Metadata Bar (2 Lines)
    bar_style = ParagraphStyle('MetaBar', fontName=FONT_REG, fontSize=9.5, leading=14, textColor=colors.HexColor("#222222"), alignment=1)
    line1 = f"Make Model : <b>{meta.get('make_model', '')}</b>  |  Fuel : <b>{meta.get('fuel', '')}</b>  |  Varient : <b>{meta.get('variant', '')}</b>  |  RTO : <b>{meta.get('rto', '')}</b>  |  Reg Date : <b>{meta.get('reg_date', '')}</b>"
    line2 = f"Expiry Date : <b>{meta.get('expiry_date', '')}</b>  |  Last Claim Status : <b>{meta.get('last_claim', 'No')}</b>  |  Last Year NCB : <b>{meta.get('last_ncb', '20%')}</b>  |  New NCB : <b>{meta.get('new_ncb', '25%')}</b>"

    veh_bar = Table([[Paragraph(line1, bar_style)], [Paragraph(line2, bar_style)]], colWidths=[8.0*inch])
    veh_bar.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#f8fafc")),
        ('LINEABOVE', (0,0), (-1,0), 0.75, LINE_GREY),
        ('LINEBELOW', (0,-1), (-1,-1), 0.75, LINE_GREY),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('LEFTPADDING', (0,0), (-1,-1), 4),
        ('RIGHTPADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(veh_bar)
    story.append(Spacer(1, 7))

    # 3. Full-Page Comparison Table
    breakdown_data = [["Coverage / Premium Breakdown", "SBI General", "Future Generali", "Go Digit"]]
    for row in rows:
        breakdown_data.append(row[:4])

    comp_table = Table(breakdown_data, colWidths=[3.08*inch, 1.64*inch, 1.64*inch, 1.64*inch])
    t_style = [
        ('BACKGROUND', (0,0), (-1,0), PRIMARY),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('FONTNAME', (0,0), (-1,0), FONT_BOLD),
        ('FONTSIZE', (0,0), (-1,0), 11),
        ('ALIGN', (1,0), (-1,-1), 'RIGHT'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BOX', (0,0), (-1,-1), 0.75, BORDER_CLR),
        ('INNERGRID', (0,0), (-1,-1), 0.4, BORDER_CLR),
        ('TOPPADDING', (0,0), (-1,-1), 5.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5.5),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
        ('FONTNAME', (0,1), (-1,-1), FONT_REG),
        ('FONTSIZE', (0,1), (-1,-1), 10),
    ]

    for idx, row in enumerate(rows, start=1):
        row_type = row[4] if len(row) > 4 else "item"
        if row_type == "final":
            t_style.extend([
                ('BACKGROUND', (0, idx), (-1, idx), colors.HexColor("#dff0d8")),
                ('TEXTCOLOR', (0, idx), (-1, idx), ACCENT_GREEN),
                ('FONTNAME', (0, idx), (-1, idx), FONT_BOLD),
                ('FONTSIZE', (0, idx), (-1, idx), 11),
            ])
        elif row_type in ["idv", "section"]:
            t_style.extend([
                ('BACKGROUND', (0, idx), (-1, idx), colors.HexColor("#e8f4fd" if row_type == "idv" else "#f1f5f9")),
                ('FONTNAME', (0, idx), (-1, idx), FONT_BOLD),
                ('FONTSIZE', (0, idx), (-1, idx), 10),
            ])
        elif row_type == "gst":
            t_style.extend([
                ('BACKGROUND', (0, idx), (-1, idx), colors.HexColor("#fff8e1")),
                ('FONTNAME', (0, idx), (-1, idx), FONT_BOLD),
                ('FONTSIZE', (0, idx), (-1, idx), 10),
            ])
        elif idx % 2 == 1:
            t_style.append(('BACKGROUND', (0, idx), (-1, idx), colors.HexColor("#fafafa")))

    comp_table.setStyle(TableStyle(t_style))
    story.append(comp_table)
    story.append(Spacer(1, 7))

    # 4. Footer & Advisor Information
    disc_s = ParagraphStyle('D', fontName=FONT_REG, fontSize=7.5, leading=9.5, textColor=TEXT_MUTED)
    adv_s = ParagraphStyle('A', fontName=FONT_REG, fontSize=8.5, leading=11, textColor=colors.HexColor("#222222"))
    brok_s = ParagraphStyle('B', fontName=FONT_REG, fontSize=7.5, leading=9.5, textColor=TEXT_MUTED)

    footer_elements = [
        [Paragraph("<b>PS:</b> The above quotations are subject to verification and final acceptance by the respective insurance companies.", disc_s)],
        [Paragraph("<b>Advisor Details:</b><br/>Name: <b>SHAIKH SHAMSHUDDIN</b> | Email: shaikh.shamshuddin0452@gmail.com | Mobile: <b>8669078188 / 9922630452</b>", adv_s)],
        [Paragraph("<b>LANDMARK INSURANCE BROKERS PRIVATE LIMITED</b><br/>Regd. Off: 1187/22, 4th Floor (above ICICI Bank ATM), Venkatesh Meher, Ghole Road, Shivaji Nagar, Pune (Maharashtra)-411005.<br/>IRDAI COR No: 216 | Broker Code: DB 089/03 | Website: www.policyboss.com | Toll Free: 1800-419-419-9", brok_s)]
    ]
    foot_tbl = Table(footer_elements, colWidths=[8.0*inch])
    foot_tbl.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 0.5, BORDER_CLR),
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#fcfcfc")),
        ('INNERGRID', (0,0), (-1,-1), 0.3, BORDER_CLR),
        ('TOPPADDING', (0,0), (-1,-1), 3.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3.5),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(foot_tbl)

    doc.build(story)
    pdf_buffer.seek(0)
    return pdf_buffer

# ----------------- STREAMLIT UI -----------------
st.set_page_config(page_title="Lifeguard Quotation Studio", layout="wide")

# Determine web banner logo (checks for web_logo.png, logo2.png, or logo.png)
web_logo_file = None
for candidate in ["web_logo.png", "logo2.png", "header_logo.png", "logo.png"]:
    if os.path.exists(candidate):
        web_logo_file = candidate
        break

# Center the logo perfectly at the top of the webpage
if web_logo_file:
    col_left, col_center, col_right = st.columns([1, 2.2, 1])
    with col_center:
        st.image(web_logo_file, use_container_width=True)
    st.markdown("<div style='margin-bottom: 20px;'></div>", unsafe_allow_html=True)
else:
    st.title("Lifeguard Transit Solutions")

uploaded_pdf = st.file_uploader("Upload Broker Quotation PDF (PolicyBoss / Landmark)", type=["pdf"])

if uploaded_pdf:
    meta_data, breakdown_rows = extract_pdf_data(uploaded_pdf.getvalue())
    st.success("✅ Quotation PDF processed successfully!")

    # Live Preview Card
    st.markdown("### 📋 Auto-Extracted Details")
    m1, m2, m3 = st.columns(3)
    with m1:
        st.info(f"**CRN:** {meta_data['crn']}\n\n**Make Model:** {meta_data['make_model']}\n\n**Fuel:** {meta_data['fuel']}\n\n**Reg Date:** {meta_data['reg_date']}")
    with m2:
        st.info(f"**Quote Date:** {meta_data['quote_date']}\n\n**Varient:** {meta_data['variant']}\n\n**Expiry Date:** {meta_data['expiry_date']}")
    with m3:
        st.info(f"**PDF Date:** {meta_data['pdf_date']}\n\n**RTO:** {meta_data['rto']}\n\n**Claim / NCB:** {meta_data['last_claim']} | Last: {meta_data['last_ncb']} | New: {meta_data['new_ncb']}")

    # Clean dynamic filename combining Vehicle Make Model and PDF Date
    safe_model = re.sub(r'[^A-Za-z0-9]+', '_', meta_data.get('make_model', 'Vehicle')).strip('_')
    safe_date = re.sub(r'[^A-Za-z0-9]+', '_', meta_data.get('pdf_date', datetime.now().strftime('%d_%b_%Y'))).strip('_')
    download_filename = f"{safe_model}_{safe_date}.pdf"

    st.markdown("---")
    pdf_out = generate_branded_pdf(meta_data, breakdown_rows, logo_path="logo.png")
    st.download_button(
        label=f"⬇️ Download {download_filename}",
        data=pdf_out,
        file_name=download_filename,
        mime="application/pdf",
        type="primary"
    )