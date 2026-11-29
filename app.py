import streamlit as st, os, io, glob, tempfile, re
st.markdown("""
<style>
    /* AI Processing - No more Black */
    div[data-testid="stStatusWidget"] {
        background: white !important;
        border-radius: 10px !important;
    }
    div[data-testid="stStatusWidget"] p,
    div[data-testid="stStatusWidget"] span,
    div[data-testid="stExpander"] p {
        color: white !important;
    }




    .stApp {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        background-attachment: fixed;
    }
    div[data-testid="stVerticalBlock"] > div {
        background: transparent !important;
        box-shadow: none !important;
    }
    h1 {
        color: black !important;
        text-align: left !important;
        font-weight: 800 !important;
    }
    h2, h3, p, label {
        color: black !important;
        text-align: left !important;
    }
    /* PDF / PPT / WORD - ALL 3 RED */
    div[data-testid="stDownloadButton"] button {
        background: #E74C3C !important;
        color: white !important;
        border: none !important;
        border-radius: 10px !important;
        font-weight: bold !important;
    }
    div[data-testid="stDownloadButton"] button:hover {
        background: #C0392B !important;
    }
</style>
""", unsafe_allow_html=True)
# ONLY ONE HEADING - Keep this, delete any other st.title
st.markdown("<h1>🎓 AI Lecture Summariser</h1>", unsafe_allow_html=True)
st.markdown("<p style='text-align:left; color:black; font-size:18px;'>Upload your lecture audio & get instant notes, summary & PDF</p>", unsafe_allow_html=True)
import yt_dlp
import whisper
from docx import Document
from fpdf import FPDF
from pptx import Presentation
from io import BytesIO



@st.cache_resource
def load_whisper():
    return whisper.load_model("base")

@st.cache_resource
def load_summarizer():
    try:
        from transformers import pipeline
        return pipeline("summarization", model="sshleifer/distilbart-cnn-6-6")
    except:
        return None

whisper_model = load_whisper()
summarizer_model = load_summarizer()

def download_audio(url):
    tmpdir = tempfile.gettempdir()
    for f in glob.glob(os.path.join(tmpdir, "lecture.*")):
        try: os.remove(f)
        except: pass
    out_template = os.path.join(tmpdir, "lecture.%(ext)s")
    ydl_opts = {'format': 'bestaudio/best','outtmpl': out_template,'quiet': False,'noplaylist': True}
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])
    files = glob.glob(os.path.join(tmpdir, "lecture.*"))
    return files[0]

def transcribe_audio(audio_path):
    result = whisper_model.transcribe(audio_path)
    return result["text"]

def summarize_nlp(text):
    text = re.sub(r'\s+', ' ', text).strip()
    if len(text.split()) < 100:
        return text
    if summarizer_model:
        chunks = [text[i:i+3000] for i in range(0, len(text), 3000)]
        summaries = []
        for chunk in chunks[:2]:
            out = summarizer_model(chunk, max_length=130, min_length=30, do_sample=False)
            summaries.append(out[0]['summary_text'])
        return " ".join(summaries)
    else:
        sents = [s.strip() for s in text.split('.') if len(s.split())>8]
        return ". ".join(sents[:5]) + "."

def get_docx(link, summary):
    doc = Document()
    doc.add_heading("AI Lecture Summariser", 0)
    doc.add_paragraph(f"Source: {link}")
    doc.add_paragraph(summary)
    b = io.BytesIO(); doc.save(b); b.seek(0); return b

def get_pdf(link, summary):
    pdf = FPDF(); pdf.add_page(); pdf.set_font("Arial", size=11)
    safe_text = summary.encode('latin-1', 'ignore').decode('latin-1')
    pdf.multi_cell(0, 8, f"Source: {link}\n\n{safe_text}")
    # fpdf2 returns bytes
    pdf_bytes = pdf.output(dest='S') if isinstance(pdf.output(dest='S'), (bytes, bytearray)) else pdf.output(dest='S').encode('latin-1')
    if isinstance(pdf_bytes, str):
        pdf_bytes = pdf_bytes.encode('latin-1')
    return io.BytesIO(pdf_bytes)

def create_ppt(summary_points):
    prs = Presentation()
    slide_layout = prs.slide_layouts[1]
    for point in summary_points:
        if not point.strip(): continue
        slide = prs.slides.add_slide(slide_layout)
        slide.shapes.title.text = "Summarized Note"
        slide.placeholders[1].text = point
    ppt_buffer = BytesIO()
    prs.save(ppt_buffer)
    ppt_buffer.seek(0)
    return ppt_buffer

link = st.text_input("Paste Lecture Audio/Video Link (YouTube)")
if link:
    if st.button("Start AI Processing → Generate Summarized Notes", type="primary"):
        try:
            with st.status("AI Processing...", expanded=True) as status:
                st.write("1. Downloading audio...")
                audio_path = download_audio(link)
                st.write("2. Transcribing...")
                transcript = transcribe_audio(audio_path)
                st.write(f"Transcribed {len(transcript.split())} words")
                st.write("3. Summarizing...")
                summary = summarize_nlp(transcript)
                status.update(label="Summarized Notes Ready!", state="complete")

            st.subheader("Summarized Notes")
            st.success(summary)
            points = [p.strip() for p in summary.split('.') if len(p.strip())>10]
            for i,p in enumerate(points,1):
                st.write(f"{i}. {p}")

            st.divider()
            # CREATE FILES HERE - OUTSIDE create_ppt function!
            word_file = get_docx(link, summary)
            pdf_file = get_pdf(link, summary)
            ppt_file = create_ppt(points)

            col1, col2, col3 = st.columns(3)
            with col1:
                st.download_button("📄 Download WORD", word_file, file_name="notes.docx")
            with col2:
                st.download_button("📕 Download PDF", pdf_file, file_name="notes.pdf")
            with col3:
                st.download_button("📊 Download PPT", ppt_file, file_name="notes.pptx")

        except Exception as e:
            st.error(f"Error: {e}")
            st.exception(e)