import streamlit as st
import re
import math
import os
import io
from collections import Counter

# ─────────────────────────────────────────
#  CONFIGURACIÓN DE PÁGINA
# ─────────────────────────────────────────
st.set_page_config(
    page_title="Detector de Texto IA",
    page_icon="🤖",
    layout="centered"
)

# ─────────────────────────────────────────
#  ESTILOS CSS
# ─────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Share+Tech+Mono&family=Exo+2:wght@300;600;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Share Tech Mono', monospace;
    background-color: #0f1117;
    color: #c8d0e0;
}

.stApp { background-color: #0f1117; }

h1 { 
    font-family: 'Exo 2', sans-serif !important;
    font-weight: 800 !important;
    color: #00d4ff !important;
    text-align: center;
    font-size: 2.4rem !important;
    letter-spacing: 2px;
    margin-bottom: 0 !important;
}

.subtitulo {
    text-align: center;
    color: #555c6e;
    font-size: 0.85rem;
    margin-bottom: 2rem;
    font-family: 'Share Tech Mono', monospace;
}

/* Uploader */
[data-testid="stFileUploader"] {
    border: 1px dashed #00d4ff44 !important;
    border-radius: 12px !important;
    background: #1a1f2e !important;
    padding: 1rem;
}
[data-testid="stFileUploader"] label {
    color: #00d4ff !important;
}

/* Botón analizar */
.stButton > button {
    background-color: #00d4ff !important;
    color: #0f1117 !important;
    font-family: 'Share Tech Mono', monospace !important;
    font-size: 1rem !important;
    font-weight: bold !important;
    border: none !important;
    border-radius: 8px !important;
    padding: 0.6rem 2.5rem !important;
    width: 100%;
    transition: background 0.2s;
}
.stButton > button:hover {
    background-color: #009bbf !important;
}

/* Panel resultado */
.resultado-box {
    background: #1a1f2e;
    border-radius: 14px;
    padding: 1.5rem 2rem;
    margin: 1.2rem 0;
    border-left: 4px solid #00d4ff;
}
.resultado-ia    { border-left-color: #ff4f6d !important; }
.resultado-human { border-left-color: #00d4ff !important; }
.resultado-mixed { border-left-color: #ffb347 !important; }

.veredicto {
    font-family: 'Exo 2', sans-serif;
    font-size: 1.8rem;
    font-weight: 800;
    margin-bottom: 0.2rem;
}
.nivel-texto {
    font-size: 0.8rem;
    color: #888;
    font-family: 'Share Tech Mono', monospace;
}

/* Tabla factores */
.factor-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 0.45rem 0;
    border-bottom: 1px solid #1e2535;
    font-size: 0.82rem;
}
.factor-row:last-child { border-bottom: none; }
.factor-nombre { color: #8899bb; min-width: 200px; }
.factor-barra  { color: #00d4ff; letter-spacing: -1px; flex: 1; padding: 0 12px; }
.factor-pts    { color: #c8d0e0; min-width: 50px; text-align: right; }
.factor-info   { color: #555c6e; font-size: 0.75rem; min-width: 140px; text-align: right; }

.check-ok  { color: #00d4ff; margin-right: 6px; }
.check-no  { color: #2a3144; margin-right: 6px; }

/* Preview */
.preview-box {
    background: #1a1f2e;
    border-radius: 10px;
    padding: 1rem 1.2rem;
    font-size: 0.8rem;
    color: #7a8499;
    white-space: pre-wrap;
    max-height: 160px;
    overflow-y: auto;
    border: 1px solid #1e2535;
    margin-bottom: 1rem;
    font-family: 'Share Tech Mono', monospace;
}

/* Progress bar override */
.stProgress > div > div > div {
    background-color: #00d4ff !important;
}

.titulo-seccion {
    color: #555c6e;
    font-size: 0.75rem;
    text-transform: uppercase;
    letter-spacing: 2px;
    margin: 1.2rem 0 0.5rem 0;
}
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────
#  EXTRACCIÓN DE TEXTO
# ─────────────────────────────────────────

def extraer_texto_pdf(data: bytes) -> str:
    try:
        import pypdf
        reader = pypdf.PdfReader(io.BytesIO(data))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except ImportError:
        st.error("Falta 'pypdf'. Agrega `pypdf` a requirements.txt")
        return ""

def extraer_texto_docx(data: bytes) -> str:
    try:
        import docx
        doc = docx.Document(io.BytesIO(data))
        return "\n".join(p.text for p in doc.paragraphs)
    except ImportError:
        st.error("Falta 'python-docx'. Agrega `python-docx` a requirements.txt")
        return ""

def extraer_texto(archivo) -> str:
    ext = os.path.splitext(archivo.name)[1].lower()
    data = archivo.read()
    if ext == ".pdf":
        return extraer_texto_pdf(data)
    elif ext in (".docx", ".doc"):
        return extraer_texto_docx(data)
    else:
        return data.decode("utf-8", errors="ignore")

# ─────────────────────────────────────────
#  LÓGICA DE DETECCIÓN
# ─────────────────────────────────────────

FRASES_IA = [
    "en conclusión", "en resumen", "es importante destacar",
    "cabe mencionar", "sin embargo", "por otro lado",
    "en primer lugar", "en segundo lugar", "además",
    "it is worth noting", "in conclusion", "furthermore",
    "it should be noted", "in summary", "on the other hand",
    "delve", "certainly", "absolutely", "of course",
    "as an ai", "como modelo de lenguaje", "como ia",
]

def calcular_entropia(texto):
    if not texto: return 0
    freq = Counter(texto)
    total = len(texto)
    return -sum((c/total)*math.log2(c/total) for c in freq.values())

def variedad_vocabulario(palabras):
    if not palabras: return 0
    return len(set(palabras)) / len(palabras)

def longitud_promedio_oraciones(texto):
    oraciones = [o.strip() for o in re.split(r'[.!?]+', texto) if o.strip()]
    if not oraciones: return 0
    return sum(len(o.split()) for o in oraciones) / len(oraciones)

def detectar_ia(texto):
    texto_lower = texto.lower()
    palabras = re.findall(r'\b\w+\b', texto_lower)

    frases_encontradas = [f for f in FRASES_IA if f in texto_lower]
    score_frases    = min(len(frases_encontradas) * 15, 40)

    variedad        = variedad_vocabulario(palabras)
    score_variedad  = 10 if 0.55 < variedad < 0.85 else 0

    long_prom       = longitud_promedio_oraciones(texto)
    score_longitud  = 15 if 18 <= long_prom <= 35 else 0

    entropia        = calcular_entropia(texto)
    score_entropia  = 15 if 4.0 <= entropia <= 5.2 else 0

    comas_pw        = texto.count(',') / max(len(palabras), 1)
    score_puntuacion= 10 if 0.04 <= comas_pw <= 0.12 else 0

    parrafos        = [p for p in texto.split('\n\n') if p.strip()]
    score_parrafos  = 10 if len(parrafos) >= 3 else 0

    total = min(score_frases + score_variedad + score_longitud +
                score_entropia + score_puntuacion + score_parrafos, 100)

    detalles = {
        "Frases típicas de IA":    (score_frases,     40, frases_encontradas if frases_encontradas else ["ninguna"]),
        "Variedad vocabulario":    (score_variedad,   10, f"{variedad:.2f}"),
        "Long. promedio oraciones":(score_longitud,   15, f"{long_prom:.1f} palabras"),
        "Entropía del texto":      (score_entropia,   15, f"{entropia:.2f}"),
        "Densidad de comas":       (score_puntuacion, 10, f"{comas_pw:.3f}"),
        "Estructura párrafos":     (score_parrafos,   10, f"{len(parrafos)} párrafos"),
    }
    return total, detalles

# ─────────────────────────────────────────
#  UI
# ─────────────────────────────────────────

st.markdown("<h1>🤖 Detector de Texto IA</h1>", unsafe_allow_html=True)
st.markdown('<p class="subtitulo">Analiza si un archivo fue escrito por inteligencia artificial</p>', unsafe_allow_html=True)

archivo = st.file_uploader(
    "Sube tu archivo",
    type=["txt", "pdf", "docx", "doc"],
    label_visibility="collapsed"
)

if archivo:
    texto = extraer_texto(archivo)

    if not texto.strip():
        st.warning("⚠ No se pudo extraer texto del archivo.")
    else:
        # Vista previa
        st.markdown('<p class="titulo-seccion">Vista previa</p>', unsafe_allow_html=True)
        preview = texto[:600] + ("…" if len(texto) > 600 else "")
        st.markdown(f'<div class="preview-box">{preview}</div>', unsafe_allow_html=True)

        if st.button("⚡  Analizar"):
            if len(texto.split()) < 30:
                st.warning("El texto es muy corto. Usa un archivo con al menos 30 palabras.")
            else:
                score, detalles = detectar_ia(texto)

                if score >= 70:
                    color = "#ff4f6d"; cls = "resultado-ia"
                    veredicto = f"⚠ {score}% — Probablemente IA"
                    nivel = "Alta probabilidad de texto generado por IA"
                elif score >= 40:
                    color = "#ffb347"; cls = "resultado-mixed"
                    veredicto = f"? {score}% — Incierto"
                    nivel = "Mezcla de características humanas y de IA"
                else:
                    color = "#00d4ff"; cls = "resultado-human"
                    veredicto = f"✓ {score}% — Probablemente humano"
                    nivel = "Baja probabilidad de texto generado por IA"

                # Resultado
                st.markdown(f"""
                <div class="resultado-box {cls}">
                    <div class="veredicto" style="color:{color}">{veredicto}</div>
                    <div class="nivel-texto">{nivel}</div>
                </div>
                """, unsafe_allow_html=True)

                st.progress(score / 100)

                # Factores
                st.markdown('<p class="titulo-seccion">Factores analizados</p>', unsafe_allow_html=True)
                st.markdown('<div class="resultado-box">', unsafe_allow_html=True)

                for factor, (pts, maximo, info) in detalles.items():
                    barra = "█" * int((pts / maximo) * 10) if maximo else ""
                    check = '<span class="check-ok">✔</span>' if pts > 0 else '<span class="check-no">·</span>'
                    info_str = ", ".join(info[:3]) if isinstance(info, list) else str(info)
                    st.markdown(f"""
                    <div class="factor-row">
                        <span class="factor-nombre">{check}{factor}</span>
                        <span class="factor-barra">{barra}</span>
                        <span class="factor-pts">{pts}/{maximo}</span>
                        <span class="factor-info">{info_str}</span>
                    </div>
                    """, unsafe_allow_html=True)

                st.markdown('</div>', unsafe_allow_html=True)
