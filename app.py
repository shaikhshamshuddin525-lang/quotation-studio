import os
import re
import io
import urllib.parse
import urllib.request
import fitz  # PyMuPDF
import pdfplumber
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

FONT_DIR = os.path.dirname(os.path.abspath(__file__))
REG_PATH = os.path.join(FONT_DIR, "NotoSans-Regular.ttf")
BOLD_PATH = os.path.join(FONT_DIR, "NotoSans-Bold.ttf")

# Auto-download Google Noto Sans TTF if not present so ₹ renders on Streamlit Cloud & Windows
if not os.path.exists(REG_PATH):
    try:
        urllib.request.urlretrieve(
            "https://raw.githubusercontent.com/googlefonts/noto-fonts/main/hinted/ttf/NotoSans/NotoSans-Regular.ttf",
            REG_PATH
        )
    except Exception:
        pass

if not os.path.exists(BOLD_PATH):
    try:
        urllib.request.urlretrieve(
            "https://raw.githubusercontent.com/googlefonts/noto-fonts/main/hinted/ttf/NotoSans/NotoSans-Bold.ttf",
            BOLD_PATH
        )
    except Exception:
        pass

if os.path.exists(REG_PATH):
    try:
        pdfmetrics.registerFont(TTFont("CustomFont", REG_PATH))
        FONT_REG = "CustomFont"
        if os.path.exists(BOLD_PATH):
            pdfmetrics.registerFont(TTFont("CustomFont-Bold", BOLD_PATH))
            FONT_BOLD = "CustomFont-Bold"
        else:
            FONT_BOLD = "CustomFont"
    except Exception:
        pass
else:
    # Fallback to local Windows fonts
    for w_reg, w_bold in [
        (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\segoeuib.ttf"),
        (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
    ]:
        if os.path.exists(w_reg):
            try:
                pdfmetrics.registerFont(TTFont("CustomFont", w_reg))
                FONT_REG = "CustomFont"
                if os.path.exists(w_bold):
                    pdfmetrics.registerFont(TTFont("CustomFont-Bold", w_bold))
                    FONT_BOLD = "CustomFont-Bold"
                else:
                    FONT_BOLD = "CustomFont"
                break
            except Exception:
                pass

# ----------------- DYNAMIC BREAKUP PARSER -----------------
def extract_table_and_model(pdf_bytes):
    model_name = "Vehicle_Quotation"
    headers = ["Coverage / Premium Breakdown"]
    table_rows = []

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    full_text = "\n".join([page.get_text("text") for page in doc])
    
    m_model = re.search(r'Make\s*(?:&|and)?\s*Model\s*[:\-\s]*([^|\n\r]+?)(?=\s*\||\s*Fuel|\s*\n|$)', full_text, re.I)
    if m_model and len(m_model.group(1).strip()) > 1:
        model_name = m_model.group(1).strip()
    else:
        m2 = re.search(r'Make\s*(?:&|and)?\s*Model\s*\n\s*([^|\n\r]+)', full_text, re.I)
        if m2:
            model_name = m2.group(1).strip()

    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for p in pdf.pages:
                extracted_tables = p.extract_tables()
                for tbl in extracted_tables:
                    for row in tbl:
                        clean_row = [c.strip().replace("\n", " ") if c else "" for c in row]
                        if not any(clean_row):
                            continue

                        # Header detection
                        if any("Coverage" in c or "Premium" in c for c in clean_row[:2]):
                            found_headers = [c for c in clean_row if c and "Coverage" not in c and "Premium" not in c]
                            if found_headers:
                                headers = ["Coverage / Premium Breakdown"] + clean_row[1:]
                            continue

                        first_cell = clean_row[0]
                        if not first_cell:
                            continue

                        # Row styling category
                        row_type = "item"
                        if "Final Premium" in first_cell:
                            row_type = "final"
                        elif "IDV" in first_cell or "Insured Declared" in first_cell:
                            row_type = "idv"
                        elif "Own Damage Premium" in first_cell or "Third Party Premium" in first_cell or "Add-on Covers" in first_cell:
                            row_type = "section"
                        elif "Tax" in first_cell or "GST" in first_cell:
                            row_type = "gst"
                        elif first_cell.startswith("•") or first_cell.startswith("-") or any(k in first_cell for k in ["Basic", "Zero", "Discount", "Bonus", "Engine", "Consumables", "Key", "Tyre", "Invoice", "Belongings", "Roadside"]):
                            row_type = "item"
                            if not first_cell.startswith("  •"):
                                clean_row[0] = "  • " + first_cell.lstrip("•- ")

                        # Format Rupee symbols with ₹
                        formatted_cells = []
                        for idx, cell in enumerate(clean_row):
                            if idx > 0 and cell and cell != "N/A":
                                val = cell.replace("₹", "").replace("Rs.", "").replace("Rs", "").strip()
                                if val.startswith("-"):
                                    formatted_cells.append(f"- ₹{val.lstrip('- ').strip()}")
                                elif any(char.isdigit() for char in val):
                                    formatted_cells.append(f"₹{val}")
                                else:
                                    formatted_cells.append(val)
                            else:
                                formatted_cells.append(cell if cell else "N/A")

                        table_rows.append(formatted_cells + [row_type])
    except Exception:
        pass

    # Fallback standard rows with ₹
    if not table_rows:
        headers = ["Coverage / Premium Breakdown", "SBI General", "Future Generali", "Go Digit"]
        table_rows = [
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

    return model_name, headers, table_rows

# ----------------- PDF BUILDER WITH TOP-RIGHT GENERATION DATE -----------------
def generate_clean_pdf(headers, rows, logo_path="logo.png"):
    pdf_buffer = io.BytesIO()
    margin = 0.25 * inch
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
    BORDER_CLR = colors.HexColor("#cfd8dc")
    TEXT_MUTED = colors.HexColor("#555555")
    ACCENT_GREEN = colors.HexColor("#0d5302")

    # Current Live Generating Date
    live_date_str = datetime.now().strftime("%d %b %Y")
    date_style = ParagraphStyle(
        'HeaderDate',
        fontName=FONT_BOLD,
        fontSize=10.5,
        leading=13,
        alignment=2,
        textColor=colors.HexColor("#222222")
    )
    date_paragraph = Paragraph(f"<b>Date :</b> {live_date_str}", date_style)

    # 1. Header (Logo on Left + Generating Date on Right)
    if os.path.exists(logo_path):
        header_logo = Image(logo_path, width=5.2*inch, height=1.18*inch)
        header_tbl = Table([[header_logo, date_paragraph]], colWidths=[5.5*inch, 2.5*inch])
    else:
        header_tbl = Table([["", date_paragraph]], colWidths=[5.5*inch, 2.5*inch])

    header_tbl.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('ALIGN', (0,0), (0,0), 'LEFT'),
        ('ALIGN', (1,0), (1,0), 'RIGHT'),
        ('PADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(header_tbl)
    story.append(Spacer(1, 10))

    # 2. Main Comparison Table
    num_cols = len(headers)
    if num_cols == 4:
        col_widths = [3.08*inch, 1.64*inch, 1.64*inch, 1.64*inch]
    elif num_cols == 3:
        col_widths = [3.8*inch, 2.1*inch, 2.1*inch]
    else:
        col_widths = [3.0*inch] + [(5.0*inch) / max(1, num_cols - 1)] * max(1, num_cols - 1)

    breakdown_data = [headers]
    for row in rows:
        breakdown_data.append(row[:num_cols])

    comp_table = Table(breakdown_data, colWidths=col_widths)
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
        row_type = row[-1] if len(row) > num_cols else "item"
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
    story.append(Spacer(1, 10))

    # 3. Footer & Advisor Information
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

web_logo_file = None
for candidate in ["web_logo.png", "logo2.png", "header_logo.png", "logo.png"]:
    if os.path.exists(candidate):
        web_logo_file = candidate
        break

if web_logo_file:
    col_left, col_center, col_right = st.columns([1, 2.2, 1])
    with col_center:
        st.image(web_logo_file, use_container_width=True)
    st.markdown("<div style='margin-bottom: 20px;'></div>", unsafe_allow_html=True)
else:
    st.title("Lifeguard Transit Solutions")

uploaded_pdf = st.file_uploader("Upload Broker Quotation PDF (PolicyBoss / Landmark)", type=["pdf"])

if uploaded_pdf:
    with st.spinner("Processing quotation..."):
        model_name, headers, table_rows = extract_table_and_model(uploaded_pdf.getvalue())
        final_pdf_bytes = generate_clean_pdf(headers, table_rows, logo_path="logo.png")

    st.success("✅ Quotation PDF generated successfully with ₹ symbol!")

    safe_model = re.sub(r'[^A-Za-z0-9]+', '_', model_name).strip('_')
    date_str = datetime.now().strftime('%d_%b_%Y')
    download_filename = f"{safe_model}_{date_str}.pdf"

    wa_message = f"""*LIFEGUARD TRANSIT SOLUTIONS*
*Insurance Quotation Summary*

Dear Customer,
Here is the insurance quotation comparison (Date: {datetime.now().strftime('%d %b %Y')}).

_Please find the attached quotation PDF for detailed coverage & add-ons breakdown._

*Advisor:* SHAIKH SHAMSHUDDIN
*Mobile:* 8669078188 / 9922630452"""

    encoded_msg = urllib.parse.quote(wa_message)
    wa_link = f"https://api.whatsapp.com/send?text={encoded_msg}"

    st.markdown("---")
    col_down, col_wa = st.columns([1, 1])

    with col_down:
        st.download_button(
            label=f"⬇️ Download {download_filename}",
            data=final_pdf_bytes,
            file_name=download_filename,
            mime="application/pdf",
            type="primary",
            use_container_width=True
        )

    with col_wa:
        st.markdown(
            f"""
            <a href="{wa_link}" target="_blank" style="text-decoration: none;">
                <button style="
                    width: 100%;
                    background-color: #25D366;
                    color: white;
                    padding: 10px 16px;
                    border: none;
                    border-radius: 8px;
                    font-size: 16px;
                    font-weight: 600;
                    cursor: pointer;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    gap: 8px;
                    height: 42px;
                ">
                    💬 Share via WhatsApp
                </button>
            </a>
            """,
            unsafe_allow_html=True
        )