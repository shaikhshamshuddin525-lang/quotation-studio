import os
import re
import io
import urllib.parse
from datetime import datetime
import fitz  # PyMuPDF
import streamlit as st

# ----------------- STREAMLIT UI SETUP -----------------
st.set_page_config(page_title="Lifeguard Quotation Studio", layout="wide")

# Center web header logo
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

# ----------------- ONLY REPLACE POLICYBOSS LOGO -----------------
def replace_broker_logo_only(pdf_bytes, logo_path="logo.png"):
    """
    Keeps 100% of the original PDF layout, tables, and text intact.
    Only replaces the PolicyBoss / Landmark logo area with your logo.
    """
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    page = doc[0]

    # Mask only the PolicyBoss logo bounding box (left side below metadata)
    # Coordinates: x0=14, y0=70, x1=340, y1=145
    logo_rect = fitz.Rect(14, 70, 340, 145)
    page.draw_rect(logo_rect, color=(1, 1, 1), fill=(1, 1, 1), width=0)

    if os.path.exists(logo_path):
        page.insert_image(logo_rect, filename=logo_path, keep_proportion=True)

    # Read vehicle name strictly for naming download file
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
    with st.spinner("Applying your logo..."):
        model_name, branded_pdf_bytes = replace_broker_logo_only(
            uploaded_pdf.getvalue(), logo_path="logo.png"
        )

    st.success("✅ PolicyBoss logo replaced with your logo! All original details kept as-is.")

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