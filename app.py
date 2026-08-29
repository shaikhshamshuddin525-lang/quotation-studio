import os
import re
import io
import urllib.parse
from datetime import datetime
import fitz  # PyMuPDF
import streamlit as st

# ----------------- STREAMLIT UI SETUP -----------------
st.set_page_config(page_title="Lifeguard Quotation Studio", layout="wide")

# Center web header logo on the Streamlit webpage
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

# ----------------- LOGO REPLACEMENT & FOOTER LOGO STAMP -----------------
def brand_quotation_pdf(pdf_bytes, logo_path="logo.png", footer_logo_path="logo2.png"):
    """
    Replaces the PolicyBoss logo with logo.png,
    and stamps logo2.png centered in the footer area at the exact same size as logo 1.
    """
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    page = doc[0]
    width, height = page.rect.width, page.rect.height

    # 1. Header Logo (logo.png) - Dimensions: width=226, height=66
    logo_rect = fitz.Rect(14, 106, 240, 172)
    page.draw_rect(logo_rect, color=(1, 1, 1), fill=(1, 1, 1), width=0)

    if os.path.exists(logo_path):
        page.insert_image(logo_rect, filename=logo_path, keep_proportion=True)

    # 2. Centered Footer Logo (logo2.png) - Exactly matching logo 1 size (226 x 66)
    footer_logo_target = footer_logo_path if os.path.exists(footer_logo_path) else logo_path
    if os.path.exists(footer_logo_target):
        exact_logo_w = 226
        exact_logo_h = 66
        footer_x0 = (width - exact_logo_w) / 2
        footer_y0 = height - 116
        footer_x1 = footer_x0 + exact_logo_w
        footer_y1 = footer_y0 + exact_logo_h

        footer_rect = fitz.Rect(footer_x0, footer_y0, footer_x1, footer_y1)
        page.draw_rect(footer_rect, color=(1, 1, 1), fill=(1, 1, 1), width=0)
        page.insert_image(footer_rect, filename=footer_logo_target, keep_proportion=True)

    # Read vehicle name strictly for dynamic file naming
    full_text = page.get_text("text")
    model_name = "Vehicle_Quotation"
    m_model = re.search(r'Make\s*Model\s*[:\-\s]*([^|\n\r]+?)(?=\s*\||\s*Fuel|\s*\n|$)', full_text, re.I)
    if m_model and len(m_model.group(1).strip()) > 1:
        model_name = m_model.group(1).strip()

    out_buffer = io.BytesIO()
    doc.save(out_buffer)
    doc.close()
    out_buffer.seek(0)

    return model_name, out_buffer

# ----------------- STREAMLIT UPLOADER & CONTROLS -----------------
uploaded_pdf = st.file_uploader("Upload Broker Quotation PDF (PolicyBoss / Landmark)", type=["pdf"])

if uploaded_pdf:
    with st.spinner("Applying matching logos to quotation..."):
        model_name, branded_pdf_bytes = brand_quotation_pdf(
            uploaded_pdf.getvalue(),
            logo_path="logo.png",
            footer_logo_path="logo2.png"
        )

    st.success("✅ Quotation branded successfully with identical logo dimensions!")

    # Dynamic filename
    safe_model = re.sub(r'[^A-Za-z0-9]+', '_', model_name).strip('_')
    date_str = datetime.now().strftime('%d_%b_%Y')
    download_filename = f"{safe_model}_{date_str}.pdf"

    # WhatsApp share link
    wa_message = f"""*LIFEGUARD TRANSIT SOLUTIONS*
*Insurance Quotation Summary*

Dear Customer,
Here is your insurance quotation comparison for *{model_name}*.

*Advisor:* SHAIKH SHAMSHUDDIN
*Mobile:* 8669078188 / 7020974545"""

    encoded_msg = urllib.parse.quote(wa_message)
    wa_link = f"https://api.whatsapp.com/send?text={encoded_msg}"

    st.markdown("---")
    col_down, col_wa = st.columns([1, 1])

    with col_down:
        st.download_button(
            label=f"⬇️ Download {download_filename}",
            data=branded_pdf_bytes,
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