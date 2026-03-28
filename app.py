import streamlit as st
import pysolr
from tika import parser
import os
import time

SOLR_URL = 'http://localhost:8983/solr/projet_recherche'
UPLOAD_DIR = "uploads"

if not os.path.exists(UPLOAD_DIR):
    os.makedirs(UPLOAD_DIR)

solr = pysolr.Solr(SOLR_URL, always_commit=True, timeout=15)

st.set_page_config(page_title="Solr AI Search", layout="wide")

st.markdown("""
    <style>
    .stApp { background: radial-gradient(circle at 20% 30%, #161a25 0%, #0e1117 100%); }
    .result-card {
        background: rgba(255, 255, 255, 0.03);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 20px;
        padding: 25px;
        margin-bottom: 20px;
        transition: all 0.4s ease;
    }
    .result-card:hover { border: 1px solid #ff4b4b; transform: translateY(-5px); }
    .doc-title { color: #ffffff; font-size: 1.3rem; font-weight: 700; }
    .highlight { background-color: rgba(255, 75, 75, 0.15); color: #ff4b4b; padding: 2px 8px; border-radius: 6px; font-weight: 600; }
    .score-badge { background: linear-gradient(135deg, #ff4b4b 0%, #ff8a8a 100%); color: white; padding: 6px 16px; border-radius: 50px; font-size: 0.85rem; font-weight: 800; }
    [data-testid="stSidebar"] { background-color: #11141b; }
    </style>
    """, unsafe_allow_html=True)

with st.sidebar:
    st.markdown("<div style='text-align: center;'><h1 style='color: #ff4b4b;'> SOLR AI</h1></div>", unsafe_allow_html=True)
    st.markdown("---")
    
    uploaded_files = st.file_uploader("Importer documents", accept_multiple_files=True)
    
    if uploaded_files:
        for f in uploaded_files:
            with st.spinner(f"Indexation de {f.name}..."):
                try:
                    file_path = os.path.join(UPLOAD_DIR, f.name)
                    with open(file_path, "wb") as save_file:
                        save_file.write(f.getbuffer())
                    
                    parsed = parser.from_file(file_path)
                    text_content = parsed.get("content", "")
                    metadata = parsed.get("metadata", {})

                    raw_author = metadata.get("Author") or metadata.get("creator") or metadata.get("dc:creator") or "Anonyme"
                    
                    if isinstance(raw_author, list):
                        author_final = ", ".join([str(a) for a in raw_author if a])
                    else:
                        author_final = str(raw_author)

                    doc = {
                        "id": f.name,
                        "title": metadata.get("resourceName", f.name),
                        "author": author_final.strip(), 
                        "content": text_content,
                        "content_type": metadata.get("Content-Type", "Inconnu"),
                        "file_path": file_path
                    }
                    solr.add([doc])
                except Exception as e:
                    st.error(f"Erreur indexation: {e}")
        st.success("Documents prêts !")

    st.markdown("---")
    if st.button("🗑️ Réinitialiser tout", use_container_width=True):
        solr.delete(q='*:*')
        for filename in os.listdir(UPLOAD_DIR):
            os.remove(os.path.join(UPLOAD_DIR, filename))
        st.rerun()

st.markdown("<h1 style='text-align: center; font-weight: 800;'>Moteur de Recherche AI</h1>", unsafe_allow_html=True)

all_docs = solr.search("*:*", rows=0)
st.columns(3)[0].metric("📁 Fichiers indexés", all_docs.hits)

st.markdown("<br>", unsafe_allow_html=True)

col_q, col_f = st.columns([4, 1])
with col_q:
    user_query = st.text_input("", placeholder="🔍 Tapez un mot-clé ou un nom d'auteur...", label_visibility="collapsed")
with col_f:
    search_field = st.selectbox("", ["Tous les champs", "titre", "auteur", "contenu"], label_visibility="collapsed")

if user_query:
    start_t = time.time()
    clean_q = user_query.strip()
    
   
    if search_field == "titre": final_q = f"title:*{clean_q}*"
    elif search_field == "auteur": final_q = f"author:*{clean_q}*"
    elif search_field == "contenu": final_q = f"content:*{clean_q}*"
    else: final_q = f"*{clean_q}*"

    params = {
        'facet': 'on', 'facet.field': ['content_type', 'author'],
        'fl': '*,score', 'hl': 'on', 'hl.fl': 'content',
        'hl.simple.pre': '<span class="highlight">', 'hl.simple.post': '</span>',
        'rows': 10
    }
    
    try:
        results = solr.search(final_q, **params)
        end_t = time.time()

        st.markdown(f"<p style='color:#555;'>{len(results)} résultats en {round(end_t - start_t, 4)}s</p>", unsafe_allow_html=True)

        for doc in results:
            score = round(doc.get('score', 0), 2)
            title = doc.get('title', 'Document')
            if isinstance(title, list): title = title[0]
            
            author_display = doc.get('author', 'Anonyme')
            if isinstance(author_display, list): author_display = ", ".join(author_display)

            st.markdown(f"""
                <div class="result-card">
                    <div style="display: flex; justify-content: space-between; align-items: flex-start;">
                        <div>
                            <span class="doc-title">📄 {title}</span>
                            <div style="margin-top: 8px;">
                                <span style="color:#ff4b4b; font-size:0.9rem; font-weight:600;">{author_display}</span>
                            </div>
                        </div>
                        <span class="score-badge">PERTINENCE {score}</span>
                    </div>
                </div>
            """, unsafe_allow_html=True)
            
            with st.expander("Analyser l'extrait"):
                col_txt, col_btn = st.columns([5, 1])
                with col_txt:
                    if 'highlighting' in results.raw_response:
                        snips = results.raw_response['highlighting'].get(doc['id'], {}).get('content', [])
                        st.markdown(f"<div style='background:rgba(0,0,0,0.2); padding:15px; border-radius:12px; color:#aaa; font-size:0.9rem;'>... {snips[0] if snips else 'Pas d’extrait'} ...</div>", unsafe_allow_html=True)
                with col_btn:
                    local_path = os.path.join(UPLOAD_DIR, doc['id'])
                    if os.path.exists(local_path):
                        with open(local_path, "rb") as file_data:
                            st.download_button("OPEN", file_data, file_name=doc['id'], key=doc['id'], use_container_width=True)

    except Exception as e:
        st.error(f"Incident : {e}")