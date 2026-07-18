import streamlit as st
import pdfplumber
import fitz  # PyMuPDF
import easyocr
import numpy as np
from PIL import Image
import re
from datetime import datetime
from icalendar import Calendar, Event
import urllib.parse
from streamlit_cropper import st_cropper

# 1. Set up page configuration
st.set_page_config(
    page_title="Notice Parser Pro", 
    page_icon="⚡", 
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for premium styling
st.markdown("""
    <style>
    .main-title {
        font-family: 'Inter', sans-serif;
        font-size: 2.8rem;
        font-weight: 800;
        color: #FF4B4B;
        text-align: center;
        margin-bottom: 5px;
    }
    .sub-title {
        font-family: 'Inter', sans-serif;
        font-size: 1.1rem;
        color: #a3a8b4;
        text-align: center;
        margin-bottom: 30px;
    }
    .notice-card {
        background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
        border-left: 5px solid #FF4B4B;
        padding: 20px;
        border-radius: 8px;
        margin-bottom: 10px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.15);
    }
    .notice-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        color: #38bdf8;
        font-weight: 700;
        font-size: 0.95rem;
        text-transform: uppercase;
        margin-bottom: 8px;
    }
    .date-badge {
        background-color: #FF4B4B;
        color: white;
        padding: 3px 8px;
        border-radius: 4px;
        font-size: 0.8rem;
        font-weight: bold;
    }
    .notice-body {
        color: #f1f5f9;
        font-size: 1.1rem;
        line-height: 1.6;
    }
    </style>
""", unsafe_allow_html=True)


# --- HELPER FUNCTIONS ---

def clean_sentence_start(text):
    fillers = [
        r"^\s*that\s+the\b", r"^\s*that\b", r"^\s*this\s+is\s+to\b", 
        r"^\s*to\s+inform\s+all\s+students\s+that\b", r"^\s*to\b",
        r"^\s*is\s+to\b", r"^\s*the\s+submission\s+of\b", r"^\s*for\b",
        r"^\s*and\b", r"^\s*with\b", r"^\s*candidates\s+to\b"
    ]
    cleaned = text.strip()
    for _ in range(3):
        for pattern in fillers:
            cleaned = re.sub(pattern, "", cleaned, flags=re.IGNORECASE).strip()
    if cleaned:
        cleaned = cleaned[0].upper() + cleaned[1:]
    return cleaned


def find_date_in_text(text):
    date_patterns = [
        r'\b\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\b',  
        r'\b\d{1,2}(?:st|nd|rd|th)?\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4}\b', 
        r'\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]\s+\d{1,2}(?:st|nd|rd|th)?\s,\s*\d{4}\b' 
    ]
    
    for pattern in date_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            raw_date = match.group(0)
            clean_date_str = re.sub(r'(\d+)(st|nd|rd|th)', r'\1', raw_date)
            for fmt in ('%d.%m.%Y', '%d/%m/%Y', '%d-%m-%Y', '%d %b %Y', '%d %B %Y', '%b %d, %Y', '%B %d, %Y'):
                try:
                    parsed_dt = datetime.strptime(clean_date_str, fmt).date()
                    return parsed_dt, raw_date
                except ValueError:
                    continue
    return None, None


def create_ics_file(summary, event_date):
    cal = Calendar()
    event = Event()
    event.add('summary', f"⚠️ Notice Deadline: {summary[:40]}...")
    event.add('dtstart', event_date)
    event.add('dtend', event_date)
    event.add('description', summary)
    cal.add_component(event)
    return cal.to_ical()


# --- SIDEBAR DESIGN ---

with st.sidebar:
    st.markdown("## ⚙️ Settings & Guide")
    st.write("Welcome to *Notice Parser Pro! This utility scans long documents and images to pull out **deadlines and tasks*.")
    st.markdown("---")
    st.markdown("🛠️ Important Lines Generate Here ➡️")
    st.markdown("---")
    st.markdown("### 🖨️ How to Print Tasks")
    st.markdown("1️⃣ Click the *three dots (⋮)* at the top right corner.")
    st.markdown("2️⃣ Select the *Print* option from the browser menu.")
    st.markdown("3️⃣ Save as PDF or print to get the full list instantly!")
   
   
    


# --- MAIN APP INTERFACE ---
st.markdown('<div class="main-title">⚡ Notice Parser Pro</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-title">Instantly extract important deadlines from chaotic PDFs and Photos!</div>', unsafe_allow_html=True)

# Create an organized layout with columns
col1, col2 = st.columns([1, 4])


with col2:
    uploaded_file = st.file_uploader("Drag & Drop your College Notice Document Here", type=["pdf", "jpg", "jpeg", "png"])

if uploaded_file is not None:
    file_extension = uploaded_file.name.split(".")[-1].lower()
    full_text = ""
    processing_img = None

    # Interactive Image Cropping check
    if file_extension in ["jpg", "jpeg", "png"]:
        processing_img = Image.open(uploaded_file)
        enable_crop = st.checkbox("✂️ Crop Image (Use this to focus on notice text and improve OCR accuracy)")
        
        if enable_crop:
            st.info("Select and crop the area of the notice you want to scan:")
            cropped_img = st_cropper(processing_img, realtime_update=True, box_color='#FF4B4B', aspect_ratio=None)
            if cropped_img:
                processing_img = cropped_img

    with st.spinner("🔍 Analyzing notice file... Running smart OCR scans..."):
        # --- CASE 1: Image Processing ---
        if file_extension in ["jpg", "jpeg", "png"] and processing_img is not None:
            reader = easyocr.Reader(['en'])
            result = reader.readtext(np.array(processing_img), detail=0)
            full_text = " ".join(result)
            
        # --- CASE 2: PDF Processing ---
        elif file_extension == "pdf":
            with pdfplumber.open(uploaded_file) as pdf:
                for page in pdf.pages:
                    text_content = page.extract_text()
                    if text_content:
                        full_text += text_content + " "
            
            # Scanned PDF Fallback
            if full_text.strip() == "":
                uploaded_file.seek(0)
                pdf_document = fitz.open(stream=uploaded_file.read(), filetype="pdf")
                reader = easyocr.Reader(['en'])
                
                ocr_text_list = []
                for page_num in range(len(pdf_document)):
                    page = pdf_document.load_page(page_num)
                    pix = page.get_pixmap()
                    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                    result = reader.readtext(np.array(img), detail=0)
                    ocr_text_list.append(" ".join(result))
                
                full_text = " ".join(ocr_text_list)

    if full_text.strip() == "":
        st.error("🚨 Could not extract any text. Please try another image or document!")
    else:
        # Define keywords
        keywords = [
            "last date", "deadline", "submit", "submission", 
            "fees", "exam", "form", "register", "registration",
            "hall ticket", "penalty", "fine", "timetable",
            "viva", "practical", "admit card", "download"
        ]
        
        # Parse sentences
        cleaned_text = re.sub(r'\s+', ' ', full_text)
        sentences = re.split(r'(?<=[.!?])\s+', cleaned_text)
        important_sentences = []
        
        for sentence in sentences:
            sentence = sentence.strip()
            if len(sentence) > 15 and any(word in sentence.lower() for word in keywords):
                cleaned_sentence = clean_sentence_start(sentence)
                if cleaned_sentence and cleaned_sentence not in important_sentences:
                    important_sentences.append(cleaned_sentence)


        
        # Stats summary row
        m_col1, m_col2 = st.columns([1, 3])
        with m_col1:
            st.metric(label="Action Items Found", value=len(important_sentences))
        with m_col2:
            st.success("✨ Processing Complete! Here are your key findings:")

        # Show Results in beautiful customized Cards
        if important_sentences:
            
            # Generate sharing list text
            todo_text = "📋 COLLEGE NOTICE DEADLINES 📋\n\n"
            
            for idx, sentence in enumerate(important_sentences):
                # Smart Date Highlighting
                detected_date, date_raw_str = find_date_in_text(sentence)
                
                # Format the badge cleanly
                date_badge_html = ""
                if date_raw_str:
                    date_badge_html = f'<span style="background-color: #FF4B4B; color: white; padding: 4px 10px; border-radius: 4px; font-size: 0.85rem; font-weight: bold; float: right;">⏳ Deadline: {date_raw_str}</span>'
                    todo_text += f"[{idx+1}] 📅 {date_raw_str} - {sentence}\n\n"
                else:
                    todo_text += f"[{idx+1}] 📌 {sentence}\n\n"
                
                # Render the card using pure styled HTML safely
                card_html = f"""
                <div style="
                    background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
                    border-left: 5px solid #FF4B4B;
                    padding: 20px;
                    border-radius: 8px;
                    margin-bottom: 15px;
                    box-shadow: 0 4px 12px rgba(0,0,0,0.15);
                    font-family: 'Inter', sans-serif;
                ">
                    <div style="display: block; margin-bottom: 12px; overflow: auto;">
                        <span style="color: #38bdf8; font-weight: 700; font-size: 0.95rem; text-transform: uppercase; float: left;">📌 Notice Action Item #{idx+1}</span>
                        {date_badge_html}
                    </div>
                    <div style="color: #f1f5f9; font-size: 1.1rem; line-height: 1.6; font-family: 'Inter', sans-serif; clear: both;">
                        {sentence}
                    </div>
                </div>
                """
                # Using st.html to prevent Streamlit from wrapping text in markdown codeblocks
                st.html(card_html)
                
                # Action Button Row (Add to calendar)
                btn_col1, btn_col2 = st.columns([1, 4])
                with btn_col1:
                    if detected_date:
                        ics_data = create_ics_file(sentence, detected_date)
                        st.download_button(
                            label="📅 Add to Calendar",
                            data=ics_data,
                            file_name=f"deadline_{idx+1}.ics",
                            mime="text/calendar",
                            key=f"btn_{idx}"
                        )
                    else:
                        st.caption("🔍 No clear date found for calendar.")
                st.write("")

            # WhatsApp Share & Copy To-Do Section
            st.markdown("---")
            st.subheader("📲 Share Task List with your Friends!")
            
            # Format text for web sharing URL
            whatsapp_api_url = f"https://api.whatsapp.com/send?text={urllib.parse.quote(todo_text)}"
            
            share_col1, share_col2 = st.columns([2, 2])
            with share_col1:
                st.text_area("📋 Copy & Paste Task List", value=todo_text, height=180)
            with share_col2:
                st.markdown(f"""
                    <a href="{whatsapp_api_url}" target="_blank" style="text-decoration: none;">
                        <button style="
                            background-color: #25D366;
                            color: white;
                            border: none;
                            padding: 12px 24px;
                            border-radius: 8px;
                            font-weight: bold;
                            font-size: 1.1rem;
                            cursor: pointer;
                            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
                        ">
                            💬 Share Directly to WhatsApp Group
                        </button>
                    </a>
                """, unsafe_allow_html=True)
                st.write("")
                st.info("💡 Pro-tip: Clicking the button above instantly formats these notices into a clean WhatsApp message so you can keep your classmates updated!")

        else:
            st.warning("⚠️ Scanned the text, but found no obvious matching deadline keywords. Review the document below.")

        # Collapsible Full Document view
        with st.expander("📄 View Entire Extracted Text"):
            st.text_area("Full Raw Text", value=full_text, height=300)
