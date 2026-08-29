import os
import re
import io
import urllib.parse
import fitz  # PyMuPDF
import streamlit as st
from datetime import datetime

# ----------------- STREAMLIT UI SETUP -----------------
st.set_page_config(page_title="Lifeguard Quotation Studio", layout="wide")

# Check for web banner logo
web_logo_file = None
for candidate in ["web_logo.png", "logo2.png", "header_logo.png", "logo.png"]:
    if os.path.exists(candidate):
        web_logo_file = candidate
        break

# Center logo at the top of the webpage
if web_logo_file:
    col_left, col_center, col_right = st.columns([1, 2.2, 1])
    with col_center:
        st.image(web_logo_file, use_container_width=True)
    st.markdown("<div style='margin-bottom: 20px;'></div>", unsafe_allow_html=True)
else:
    st.title("Lifeguard Transit Solutions")

# ----------------- DIRECT 100% ACCURATE PDF STAMPER -----------------
def brand_uploaded_pdf_completely(pdf_bytes, logo_path="logo.png"):
    """
    Directly keeps 100% of the uploaded PDF (all tables, columns, IDVs, premiums)
    and overlays your logo, current live date, and advisor contact info.
    """
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    page = doc[0]
    width, height = page.rect.width, page.rect.height

    full_text = page.get_text("text")

    # Extract model name strictly to dynamically name the downloaded file
    model_name = "Vehicle_Quotation"
    m_model = re.search(r'Make\s*(?:&|and)?\s*Model\s*[:\-\s]*([^|\n\r]+?)(?=\s*\||\s*Fuel|\s*\n|$)', full_text, re.I)
    if m_model and len(m_model.group(1).strip()) > 1:
        model_name = m_model.group(1).strip()
    else:
        m2 = re.search(r'Make\s*(?:&|and)?\s*Model\s*\n\s*([^|\n\r]+)', full_text, re.I)
        if m2:
            model_name = m2.group(1).strip()

    # 1. MASK & REPLACE TOP-LEFT BROKER LOGO
    logo_rect = fitz.Rect(14, 10, 360, 78)
    page.draw_rect(logo_rect, color=(1, 1, 1), fill=(1, 1, 1), width=0)

    if os.path.exists(logo_path):
        page.insert_image(logo_rect, filename=logo_path, keep_proportion=True)

    # 2. MASK & REPLACE TOP-RIGHT AREA WITH TODAY'S GENERATING DATE
    right_header_rect = fitz.Rect(width - 240, 10, width - 14, 78)
    page.draw_rect(right_header_rect, color=(1, 1, 1), fill=(1, 1, 1), width=0)

    today_str = datetime.now().strftime("%d %b %Y")
    date_text = f"Date : {today_str}"
    
    # Insert Date aligned on the right
    text_point = fitz.Point(width - 150, 48)
    page.insert_text(
        text_point,
        date_text,
        fontsize=11,
        fontname="helv",
        color=(0.15, 0.15, 0.15)
    )

    # 3. MASK & REPLACE ADVISOR DETAILS IN FOOTER
    adv_box = fitz.Rect(14, height - 74, width - 14, height - 48)
    page.draw_rect(adv_box, color=(1, 1, 1), fill=(1, 1, 1), width=0)

    advisor_line = "Advisor Details: Name: SHAIKH SHAMSHUDDIN | Email: shaikh.shamshuddin0452@gmail.com | Mobile: 8669078188 / 9922630452"
    page.insert_text(
        fitz.Point(18, height - 58),
        advisor_line,
        fontsize=8.5,
        fontname="helv",
        color=(0.15, 0.15, 0.15)
    )

    out_buffer = io.BytesIO()
    doc.save(out_buffer)
    doc.close()
    out_buffer.seek(0)

    return model_name, out_buffer

# ----------------- STREAMLIT UPLOADER -----------------
uploaded_pdf = st.file_uploader("Upload Broker Quotation PDF (PolicyBoss / Landmark)", type=["pdf"])

if uploaded_pdf:
    with st.spinner("Preserving full quotation details & applying Lifeguard branding..."):
        model_name, output_pdf_bytes = brand_uploaded_pdf_completely(
            uploaded_pdf.getvalue(), logo_path="logo.png"
        )

    st.success("✅ 100% of all quotation tables, IDVs, add-ons, and breakup details preserved!")

    safe_model = re.sub(r'[^A-Za-z0-9]+', '_', model_name).strip('_')
    date_str = datetime.now().strftime('%d_%b_%Y')
    download_filename = f"{safe_model}_{date_str}.pdf"

    today_display = datetime.now().strftime("%d %b %Y")
    wa_message = f"""*LIFEGUARD TRANSIT SOLUTIONS*
*Insurance Quotation Summary*

Dear Customer,
Here is your insurance quotation comparison (Date: {today_display}).

_Please find the attached quotation PDF for full coverage, IDV & add-ons breakdown._

*Advisor:* SHAIKH SHAMSHUDDIN
*Mobile:* 8669078188 / 9922630452"""

    encoded_msg = urllib.parse.quote(wa_message)
    wa_link = f"https://api.whatsapp.com/send?text={encoded_msg}"

    st.markdown("---")
    col_down, col_wa = st.columns([1, 1])

    with col_down:
        st.download_button(
            label=f"⬇️ Download {download_filename}",
            data=output_pdf_bytes,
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