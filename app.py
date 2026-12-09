"""Vivienda Esperanza · dashboard Streamlit/Supabase. Ejecutar: python -m streamlit run app.py"""
from __future__ import annotations
import hashlib
import hmac
from datetime import date, datetime
from io import BytesIO
import base64
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import altair as alt
import streamlit as st
from supabase import create_client

st.set_page_config(page_title="Vivienda Esperanza | Valorización RCD", page_icon="♻️", layout="wide", initial_sidebar_state="expanded")
ROOT = Path(__file__).resolve().parent
FAMILIAS = ["Madera", "Vidrio", "Plásticos", "Pinturas y químicos", "Áridos y escombros", "Metales", "Yeso-cartón", "Papel y cartón", "Mixtos", "Otros"]
DESTINOS = ["Pendiente", "Solo gasto", "Reutilización en obra", "Reciclaje externo", "Venta"]
ESTADOS = ["Sin medir", "Estimado", "Informado", "Medido en terreno", "Verificado documentalmente"]
UNIDADES = ["m²", "m³", "kg", "un", "m lineal", "L"]
ETAPAS = ["Demolición inicial", "Montaje de paneles", "Terminaciones", "Otros"]


def setting(section, key):
    try:
        return str(st.secrets[section][key]).strip()
    except (KeyError, FileNotFoundError, TypeError):
        return ""


def money(v):
    return "$" + f"{float(v or 0):,.0f}".replace(",", ".")


def number(v):
    try:
        return float(v) if pd.notna(v) else 0.0
    except (ValueError, TypeError):
        return 0.0


def verify_password(password, encoded):
    try:
        algorithm, rounds, salt, expected = encoded.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(rounds))
        return hmac.compare_digest(actual, bytes.fromhex(expected))
    except (ValueError, TypeError, OverflowError):
        return False


@st.cache_resource(show_spinner=False)
def client(url, secret):
    return create_client(url, secret)


def fetch(table):
    return pd.DataFrame(db.table(table).select("*").order("id", desc=True).limit(10000).execute().data or [])


def safe_fetch(table):
    try:
        return fetch(table), True
    except Exception:
        return pd.DataFrame(), False


def numeric_frame(df, columns):
    if not df.empty:
        for col in columns:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
    return df


def excel_download(df, name, label):
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Vivienda Esperanza")
    st.download_button(label, output.getvalue(), file_name=name, mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def gauge_card(label, value, percent, color, note, icon="♻️"):
    """Medidor arriba y monto debajo. No representa 0% si falta denominador."""
    pct = max(0.0, min(100.0, float(percent or 0)))
    measured = percent is not None
    fill = (f"conic-gradient({color} {pct:.2f}%, #e5ecf2 {pct:.2f}% 100%)"
            if measured else "conic-gradient(#dce6ed 100%, #dce6ed 100%)")
    center = f"{pct:.1f}%" if measured else "—"
    st.markdown(f"""<div class='ve-gauge-card ve-gauge-v4'>
      <div class='ve-gauge-title'>{icon} {escape(label)}</div>
      <div class='ve-gauge-ring' style='background:{fill}'><div class='ve-gauge-inner'>{center}</div></div>
      <div class='ve-gauge-value'>{escape(str(value))}</div>
      <div class='ve-gauge-caption'>{escape(note)}</div>
    </div>""", unsafe_allow_html=True)


st.markdown("""<style>
/* Colores legibles: texto azul oscuro sobre superficies blancas. */
.stApp, [data-testid="stAppViewContainer"] {background:#f3f6fa;color:#15283c}
[data-testid="stSidebar"] {background:#102e47}
[data-testid="stSidebar"] p, [data-testid="stSidebar"] label,
[data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3, [data-testid="stSidebar"] span {color:#f4f8fc}
.block-container {max-width:1500px;padding-top:1.1rem;padding-bottom:2.5rem}
h1,h2,h3,h4,h5,h6, p, label, [data-testid="stMarkdownContainer"] {color:#15283c}
.hero {background:linear-gradient(105deg,#10334e,#0d6781);border-radius:19px;padding:24px 30px;color:#fff;margin-bottom:17px;box-shadow:0 8px 22px #15364a22}
.hero h1,.hero p {color:#fff !important}
.hero h1 {font-size:2.2rem;margin:0 0 6px}
.hero p {margin:0;color:#e3f3fa !important;overflow-wrap:anywhere}
[data-testid="stMetric"] {background:#fff;border:1px solid #dbe5ed;border-radius:15px;padding:15px 18px;box-shadow:0 4px 12px #21364b0a}
[data-testid="stMetricLabel"] *, [data-testid="stMetricLabel"] {color:#41566a !important}
[data-testid="stMetricValue"] *, [data-testid="stMetricValue"] {color:#123c59 !important}
[data-testid="stDataFrame"] {background:#fff;border-radius:12px}
[data-testid="stAlert"] {border-radius:10px}
/* Evitar que advertencias y campos hereden fondos amarillos del tema anterior. */
[data-testid="stTextInput"] input, [data-testid="stNumberInput"] input,
[data-testid="stDateInput"] input, [data-testid="stTextArea"] textarea,
[data-baseweb="select"] > div {background:#fff !important;color:#15283c !important}
[data-testid="stTextInput"] input, [data-testid="stNumberInput"] input,
[data-testid="stDateInput"] input, [data-testid="stTextArea"] textarea {color:#15283c !important}
[data-testid="stSidebar"] input {color:#15283c !important;background:#fff !important}
div.stButton>button[kind="primary"],div.stDownloadButton>button[kind="primary"] {background:#087b83;border-color:#087b83;color:#fff}

.ve-header {background:linear-gradient(105deg,#082744 0%,#10446c 65%,#087b83 100%);border-radius:16px;padding:17px 23px;color:white;margin-bottom:18px;box-shadow:0 8px 24px #173b5520}
.ve-header h1 {color:white!important;font-size:clamp(1.25rem,2.4vw,2rem);margin:0 0 6px}
.ve-header p,.ve-header small {color:#e5f2fa!important;margin:0}
.ve-header .ve-subtitle {font-size:.86rem;opacity:.92}
.ve-gauge-card {background:#fff;border:1px solid #dbe5ed;border-radius:16px;padding:14px 16px;min-height:160px;box-shadow:0 4px 14px #1c3b5310;margin-bottom:8px}
.ve-gauge-title {font-size:.91rem;font-weight:700;color:#17344d;margin-bottom:12px}
.ve-gauge-layout {display:flex;align-items:center;gap:14px}
.ve-gauge-ring {width:92px;height:92px;border-radius:50%;display:flex;align-items:center;justify-content:center;flex-shrink:0}
.ve-gauge-inner {width:69px;height:69px;border-radius:50%;background:white;display:flex;align-items:center;justify-content:center;font-size:1.12rem;font-weight:800;color:#163b57}
.ve-gauge-reading {min-width:0;display:flex;flex-direction:column;gap:5px}
.ve-gauge-reading strong {font-size:clamp(1.03rem,1.5vw,1.35rem);color:#0b3554;overflow-wrap:anywhere}
.ve-gauge-reading small {font-size:.75rem;color:#536879;line-height:1.35}
.ve-section-label {font-weight:750;font-size:1.07rem;color:#143854;margin:18px 0 10px}
@media(max-width:768px){.block-container{padding-left:.7rem;padding-right:.7rem}.ve-header{padding:14px}.ve-gauge-card{min-height:125px}.ve-gauge-ring{width:76px;height:76px}.ve-gauge-inner{width:57px;height:57px;font-size:.95rem}}

/* Identidad y navegación de portada, más compacta en la parte superior. */
[data-testid="stHeader"] {height:2.3rem;background:transparent}
.block-container {padding-top:.25rem!important;max-width:1600px}
.stApp [data-testid="stImage"]:has(img[src*="OR_Logotipo"]) {background:#fff;border-radius:12px;padding:8px 14px;width:max-content;max-width:100%}
.ve-brand-note {font-size:.7rem;letter-spacing:.12em;font-weight:700;color:#527088;margin:0 0 1px}
.ve-brand-fallback {font-size:1.65rem;font-weight:900;color:#143e63;padding:8px 0}
.ve-brand-fallback span {font-size:.85rem;font-weight:500}
.ve-hero {background:linear-gradient(112deg,#0a2d4b 0%,#124e72 70%,#126c7a 100%);border-radius:16px;display:flex;align-items:center;justify-content:space-between;min-height:190px;padding:16px 30px;margin:7px 0 16px;overflow:hidden;box-shadow:0 8px 24px #173b5520}
.ve-hero-copy {flex:1;min-width:0;position:relative;z-index:1}
.ve-eyebrow {font-size:.73rem;font-weight:750;letter-spacing:.1em;color:#bde9e8}
.ve-hero h1 {font-size:clamp(1.65rem,3.2vw,2.65rem);color:#fff!important;margin:8px 0 5px;line-height:1.15}
.ve-hero-lead {font-size:clamp(.9rem,1.4vw,1.1rem);color:#e0f2f8!important;margin:0 0 16px}
.ve-hero-tags {display:flex;gap:8px;flex-wrap:wrap}
.ve-hero-tags span {font-size:.7rem;color:#f4fcff;border:1px solid #ffffff55;border-radius:20px;padding:4px 10px;background:#ffffff13}
.ve-house {width:min(37%,370px);max-height:190px;object-fit:contain;flex-shrink:0}
.ve-section-heading {font-weight:800;color:#153e5c;font-size:1.12rem;margin:15px 0 10px}
.ve-note {background:#fff;border:1px solid #dce6ee;border-left:4px solid #168c91;border-radius:9px;padding:12px 15px;font-size:.85rem;color:#36566b;margin:9px 0}
[data-testid="stTabs"] [data-baseweb="tab-list"] {gap:5px;background:#eaf0f5;padding:5px;border-radius:12px;flex-wrap:wrap}
[data-testid="stTabs"] [data-baseweb="tab"] {background:#fff;border-radius:8px;color:#173e5b;font-weight:650;padding:9px 13px}
[data-testid="stTabs"] [aria-selected="true"] {background:#145478!important;color:#fff!important}
@media(max-width:700px){.ve-hero{padding:17px;min-height:155px}.ve-house{width:28%;opacity:.75}.ve-hero-tags{display:none}.ve-eyebrow{font-size:.62rem}}

/* Identidad institucional integrada al encabezado y navegación lateral. */
.ve-hero{min-height:210px;margin-top:19px;padding:16px 24px 15px}
.ve-identity{display:flex;align-items:center;gap:13px;margin-bottom:15px}
.ve-brand-logo{max-width:154px;max-height:67px;object-fit:contain;background:#fff;border-radius:10px;padding:8px 12px;box-shadow:0 3px 12px #001c3050}
.ve-brand-word{color:#173e63;background:#fff;border-radius:9px;font-size:1.35rem;font-weight:900;padding:12px}
.ve-identity-text{display:flex;flex-direction:column;gap:2px;padding:6px 12px;border-left:1px solid #ffffff60;color:#fff;font-size:.78rem;line-height:1.25}
.ve-identity-text strong{color:#fff;font-weight:750}
.ve-identity-text span{color:#cdeaf2;font-size:.73rem}
.ve-house{width:min(35%,410px);max-height:220px}
.ve-hero h1{margin:4px 0 3px}
.ve-hero-lead{margin:0}
.ve-side-title{font-size:1rem;font-weight:800;letter-spacing:.055em;color:#fff;margin:3px 0 13px}
.ve-side-caption{color:#aac9dc;font-size:.68rem;font-weight:800;letter-spacing:.1em;margin:16px 0 8px}
[data-testid="stSidebar"] [role="radiogroup"]{gap:7px}
[data-testid="stSidebar"] [role="radiogroup"] label{background:#19425f;border:1px solid #396783;border-radius:13px;padding:12px 12px!important;min-height:45px;transition:background .15s}
[data-testid="stSidebar"] [role="radiogroup"] label:hover{background:#285d7f;border-color:#81b3c9}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked){background:#eaf6fa;border:2px solid #64c4c7;box-shadow:0 0 0 2px #64c4c722}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p{color:#103a57!important;font-weight:800}
[data-testid="stSidebar"] [role="radiogroup"] label p{color:#fff!important;font-size:.86rem;font-weight:650}
[data-testid="stSidebar"] [role="radiogroup"] [data-testid="stWidgetLabel"]{display:none}
[data-testid="stSidebar"] [role="radiogroup"] label>div:first-child{display:none}
@media(max-width:700px){.ve-identity{gap:8px}.ve-brand-logo{max-width:95px}.ve-identity-text{font-size:.65rem;padding:4px 7px}.ve-house{width:27%}.ve-hero{min-height:190px}}


.ve-empty-chart{background:#fff;border:1px solid #dbe5ed;border-radius:15px;padding:22px 20px;
 min-height:205px;text-align:center;color:#173e5b;display:flex;flex-direction:column;align-items:center;justify-content:center}
.ve-empty-chart .ve-empty-icon{font-size:2rem;margin-bottom:8px}
.ve-empty-chart b{color:#123b59;font-size:1rem}
.ve-empty-chart p{color:#647b8c;font-size:.82rem;max-width:360px;margin:8px 0 0}

/* V4: barra institucional compacta, logo blanco, navegación con botones reales. */
[data-testid="stSidebar"] {background:#102f4b!important}
[data-testid="stSidebar"] [data-testid="stSidebarContent"] {padding-top:.4rem!important}
[data-testid="stSidebar"] .block-container {padding-top:0!important}
.ve-sidebar-identity {text-align:center;margin:-4px -6px 12px;padding:13px 9px 15px;
  background:linear-gradient(160deg,#f9fbff,#eaf1f7);border-radius:0 0 16px 16px;border:1px solid #e1e9f0}
.ve-sidebar-identity .ve-brand-logo {display:block;margin:0 auto 10px;width:100%;max-width:205px;
  max-height:80px;object-fit:contain;background:#fff;border-radius:12px;padding:8px 12px;box-shadow:0 3px 9px #0c28451c}
.ve-sidebar-identity .ve-brand-word{margin:0 auto 10px;max-width:205px}
.ve-sidebar-school{font-size:.72rem;font-weight:850;line-height:1.25;color:#163a59;letter-spacing:.01em;margin:3px 0}
.ve-sidebar-project{font-size:.66rem;font-weight:850;letter-spacing:.05em;color:#1b7282;margin-top:8px}
[data-testid="stSidebar"] .ve-side-caption {color:#b4d4e6!important;margin:15px 0 9px}
[data-testid="stSidebar"] [class*="st-key-ve_nav_"] {margin-bottom:5px}
[data-testid="stSidebar"] [class*="st-key-ve_nav_"] button {width:100%;text-align:left!important;justify-content:flex-start!important;
  min-height:47px!important;padding:10px 13px!important;border-radius:13px!important;
  background:#1b4564!important;border:1px solid #48718b!important;box-shadow:none!important;
  color:#fff!important;font-size:.9rem!important;font-weight:700!important;white-space:normal!important}
[data-testid="stSidebar"] [class*="st-key-ve_nav_"] button * {color:#fff!important}
[data-testid="stSidebar"] [class*="st-key-ve_nav_"] button:hover {background:#2b6283!important;border-color:#a1d6e3!important}
[data-testid="stSidebar"] [class*="st-key-ve_nav_"][class*="_activo"] button {background:#e9f7fc!important;
  border:2px solid #68c6d8!important;color:#0c3854!important;box-shadow:0 0 0 2px #6fcfe021!important}
[data-testid="stSidebar"] [class*="st-key-ve_nav_"][class*="_activo"] button * {color:#0c3854!important}
.ve-hero{min-height:195px;margin-top:19px!important}
.ve-gauge-v4 {min-height:250px;text-align:center;display:flex;flex-direction:column;align-items:center;
  justify-content:flex-start;gap:7px;padding:16px 11px 14px}
.ve-gauge-v4 .ve-gauge-title{font-size:.86rem;min-height:40px;margin:0;line-height:1.3}
.ve-gauge-v4 .ve-gauge-ring{width:112px;height:112px;margin:2px auto 4px}
.ve-gauge-v4 .ve-gauge-inner{width:84px;height:84px;font-size:1.16rem}
.ve-gauge-value{font-size:clamp(1.25rem,2vw,1.65rem);font-weight:850;color:#103c5c;line-height:1.2}
.ve-gauge-caption{font-size:.73rem;color:#526a7d;line-height:1.35}
@media(max-width:900px){.ve-gauge-v4{min-height:225px}.ve-gauge-v4 .ve-gauge-ring{width:90px;height:90px}.ve-gauge-v4 .ve-gauge-inner{width:67px;height:67px}}


/* V5: tablas y editores claros, contraste sobrio; panel principal despejado. */
[data-testid="stDataFrame"], [data-testid="stDataEditor"] {background:#fff!important;border-radius:12px;overflow:hidden;border:1px solid #dbe5ee}
[data-testid="stDataFrame"] [role="grid"], [data-testid="stDataEditor"] [role="grid"] {background:#fff!important;color:#34485a!important}
[data-testid="stDataFrame"] [role="columnheader"], [data-testid="stDataEditor"] [role="columnheader"] {background:#eaf1f6!important;color:#243f54!important}
[data-testid="stDataFrame"] [role="gridcell"], [data-testid="stDataEditor"] [role="gridcell"] {background:#fff!important;color:#34485a!important}
[data-testid="stDataFrame"] canvas, [data-testid="stDataEditor"] canvas {filter:none!important}
[data-testid="stSidebar"] [data-testid="stSidebarContent"] {padding-top:0!important}
.ve-sidebar-identity{margin-top:-8px!important}
.ve-gauge-v4{height:auto;min-height:365px;box-sizing:border-box;gap:10px;padding:18px 14px 20px}
.ve-gauge-v4 .ve-gauge-caption{margin-top:auto;padding-top:8px;overflow-wrap:anywhere}
.ve-gauge-v4 .ve-legend{width:100%;min-height:88px;line-height:1.55;overflow-wrap:anywhere}
.ve-gauge-v4 .ve-gauge-value{overflow-wrap:anywhere;max-width:100%}
.ve-gauge-v4 .ve-gauge-caption{min-height:34px}
.ve-hero{margin-top:21px!important}
@media(max-width:900px){.ve-gauge-v4{height:auto;min-height:365px}}

</style>""", unsafe_allow_html=True)

def find_logo():
    for name in ("DuocUC_logo_transparente.png", "OR_Logotipo_DuocUC.png", "OR_Logotipo_DuocUC.webp", "OR_Logotipo_DuocUC.jpg"):
        candidate = ROOT / name
        if candidate.is_file():
            return candidate
    return None

logo = find_logo()
if logo:
    from mimetypes import guess_type
    mime = guess_type(str(logo))[0] or "image/png"
    logo_data = base64.b64encode(logo.read_bytes()).decode()
    logo_html = f"<img class='ve-brand-logo' src='data:{mime};base64,{logo_data}' alt='Duoc UC'/>"
else:
    logo_html = "<div class='ve-brand-word'>DUOC UC</div>"

# Ilustración vectorial liviana: no depende de servicios externos ni de archivos de imagen.
HOUSE_SVG = """<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 500 260' role='img' aria-label='Vivienda de paneles de madera con cubierta y paisajismo'>
<defs><linearGradient id='walls' x1='0' y1='0' x2='1' y2='1'><stop stop-color='#fff2d6'/><stop offset='1' stop-color='#d3e3e3'/></linearGradient><linearGradient id='roof' x1='0' y1='0' x2='1' y2='1'><stop stop-color='#a7cbd9'/><stop offset='1' stop-color='#3f6e85'/></linearGradient></defs>
<ellipse cx='253' cy='233' rx='217' ry='13' fill='#06233c' opacity='.3'/>
<path d='M53 129 L236 32 L440 124 L406 138 L235 61 L85 145 Z' fill='url(#roof)' stroke='#e7f5f8' stroke-width='4'/>
<path d='M91 144 L236 65 L401 141 L401 220 L91 220 Z' fill='url(#walls)' stroke='#e8f4f4' stroke-width='3'/>
<path d='M236 65 L401 141 L401 220 L236 220 Z' fill='#88b2bf' opacity='.25'/>
<path d='M103 147 L235 78 M103 169 L235 100 M103 191 L235 122 M235 84 L390 153 M235 109 L390 176 M235 134 L390 199' stroke='#b7a98c' stroke-width='2' opacity='.55'/>
<path d='M124 151 L198 114 L198 192 L124 192 Z' fill='#b7e5ef' stroke='#ffffff' stroke-width='6'/><path d='M161 134 V193 M124 168 H198' stroke='#567e95' stroke-width='5'/>
<path d='M272 147 H344 V219 H272 Z' fill='#2b5c78' stroke='#ffffff' stroke-width='6'/><circle cx='331' cy='185' r='4' fill='#ffd27e'/>
<path d='M358 157 H386 V189 H358 Z' fill='#d5f2f2' stroke='#fff' stroke-width='4'/>
<path d='M83 220 H415' stroke='#c9e8e6' stroke-width='7' stroke-linecap='round'/>
<path d='M41 219 Q53 179 65 219 M433 219 Q445 173 458 219' fill='none' stroke='#7bc9aa' stroke-width='9' stroke-linecap='round'/>
<path d='M53 180 L65 157 L77 180 M431 179 L445 151 L459 179' fill='none' stroke='#b0e3bf' stroke-width='8' stroke-linecap='round'/>
<path d='M214 220 L275 220 L307 249 L170 249 Z' fill='#9bb6bd' opacity='.55'/>
<path d='M103 220 V145 M236 65 V220 M401 141 V220' stroke='#f7faf9' stroke-width='4' opacity='.65'/>
</svg>"""
illustration = base64.b64encode(HOUSE_SVG.encode()).decode()
# La identidad institucional queda fija sobre el menú lateral; la cabecera de
# contenido se reserva para el título del proyecto y la ilustración de vivienda.
st.markdown(f"""<section class='ve-hero'>
  <div class='ve-hero-copy'>
    <div class='ve-eyebrow'>GESTIÓN DE RESIDUOS DE CONSTRUCCIÓN · CERRO NAVIA</div>
    <h1>Vivienda Esperanza</h1>
    <p class='ve-hero-lead'>Dashboard de gestión, recuperación y valorización de materiales</p>
    <div class='ve-hero-tags'><span>Economía circular</span><span>Seguimiento técnico</span><span>Evaluación económica</span></div>
  </div>
  <img class='ve-house' src='data:image/svg+xml;base64,{illustration}' alt='Ilustración de vivienda con paneles, cubierta, puertas y ventanas'/>
</section>""", unsafe_allow_html=True)

PAGINAS = [
    ("📊", "Dashboard"),
    ("🧱", "Centros de materiales"),
    ("📋", "Inventario y compras"),
    ("🧾", "Presupuesto y APU"),
    ("💰", "Costos y valorización"),
    ("🤝", "Valor agregado"),
    ("📐", "Paneles OSB"),
    ("🗂️", "Reportes e historial"),
]
if "pagina_actual" not in st.session_state:
    st.session_state.pagina_actual = "📊 Dashboard"

with st.sidebar:
    st.markdown(f"""<section class='ve-sidebar-identity'>
      {logo_html}
      <div class='ve-sidebar-school'>ESCUELA DE ADMINISTRACIÓN Y NEGOCIOS</div>
      <div class='ve-sidebar-school'>ESCUELA DE CONSTRUCCIÓN</div>
      <div class='ve-sidebar-project'>PROYECTO DE INNOVACIÓN APLICADA</div>
    </section>""", unsafe_allow_html=True)
    st.markdown("<div class='ve-side-caption'>NAVEGACIÓN</div>", unsafe_allow_html=True)
    for i, (icono, nombre) in enumerate(PAGINAS):
        destino = f"{icono} {nombre}"
        activo = st.session_state.pagina_actual == destino
        with st.container(key=f"ve_nav_{i}{'_activo' if activo else ''}"):
            if st.button(destino, key=f"nav_btn_{i}", use_container_width=True):
                st.session_state.pagina_actual = destino
                st.rerun()
    st.markdown("<div class='ve-side-caption'>ACTUALIZACIÓN</div>", unsafe_allow_html=True)
    @st.fragment(run_every="60s")
    def clock():
        st.markdown("🕒 **" + datetime.now(ZoneInfo("America/Santiago")).strftime("%d-%m-%Y · %H:%M") + "**")
    clock()
    st.markdown("<div class='ve-side-caption'>DOCUMENTACIÓN</div>", unsafe_allow_html=True)
    st.link_button("📁 Antecedentes del proyecto", "https://drive.google.com/drive/folders/1VJqQTbifp-w4MRRxEkLwQInxMbYieSzE", use_container_width=True)
    st.divider()
    if st.session_state.get("admin", False):
        st.success("🔓 Sesión de administrador")
        if st.button("Cerrar sesión"):
            st.session_state.admin = False
            st.rerun()
    else:
        st.markdown("#### Acceso para edición")
        with st.form("admin_login"):
            username = st.text_input("Usuario")
            password = st.text_input("Contraseña", type="password")
            login = st.form_submit_button("Ingresar")
        if login:
            correct_user = hmac.compare_digest(username, setting("auth", "username"))
            correct_password = verify_password(password, setting("auth", "password_hash"))
            if correct_user and correct_password:
                st.session_state.admin = True
                st.rerun()
            else:
                st.error("Usuario o contraseña incorrectos")
    st.caption("Consulta pública · edición solo para administrador")

pagina = st.session_state.pagina_actual

url = setting("supabase", "url")
secret = setting("supabase", "service_role_key")
if not url or not secret:
    st.error("Faltan los Secrets [supabase]: url y service_role_key. En PyCharm usa .streamlit/secrets.toml; en Streamlit Cloud, App settings → Secrets.")
    st.stop()
try:
    db = client(url, secret)
    reportes, ok_reportes = safe_fetch("reportes")
    residuos, ok_residuos = safe_fetch("residuos")
    paneles, ok_paneles = safe_fetch("paneles")
    if not (ok_reportes and ok_residuos and ok_paneles):
        raise RuntimeError("No se pudieron consultar las tablas originales reportes, residuos y paneles")
except Exception as exc:
    st.error("No fue posible conectarse a las tablas originales de Supabase.")
    st.code(str(exc))
    st.stop()

# Presupuesto y análisis de precios unitarios: tablas nuevas, opcionales hasta ejecutar la migración.
presupuesto_df, ok_presupuesto = safe_fetch("presupuesto_partidas")
apu_df, ok_apu = safe_fetch("presupuesto_apu")
presupuesto_df = numeric_frame(presupuesto_df, ["cantidad", "valor_unitario_clp", "valor_total_clp"])
apu_df = numeric_frame(apu_df, ["cantidad_recurso", "precio_unitario_clp", "valor_total_clp"])
total_presupuesto = float(presupuesto_df["valor_total_clp"].sum()) if "valor_total_clp" in presupuesto_df.columns else 0.0

# Curvas reconstruidas: porcentajes acumulados, no registros históricos.
fechas = pd.to_datetime(["2026-10-05","2026-10-11","2026-10-18","2026-10-25","2026-11-01","2026-11-08","2026-11-15","2026-11-22","2026-11-29","2026-12-06","2026-12-09","2026-12-10"])
curva_obra = pd.DataFrame({"Fecha": fechas, "CPTP": [0,5,13,25,39,53,67,79,89,97,99,100], "CPTR": [0,2,6,17,31,46,61,75,88,97,100,100]})
for serie in ["CPTP", "CPTR"]:
    curva_obra[serie] = curva_obra[serie] * total_presupuesto / 100
pendientes = int(presupuesto_df.get("estado_cantidad", pd.Series(dtype=str)).fillna("").str.contains("Pendiente",case=False).sum())
def mostrar_curva_obra():
    st.subheader("Curva S de construcción · CPTP y CPTR")
    st.caption("Reconstrucción ilustrativa retrospectiva; no es línea base aprobada ni avance medido. Costos directos netos del presupuesto registrado. No representa costo real pagado.")
    if total_presupuesto <= 0:
        st.info("Carga el presupuesto para valorizar las curvas.")
        return
    datos = curva_obra.melt("Fecha", var_name="Serie", value_name="CLP")
    graf = alt.Chart(datos).mark_line(point=True).encode(x=alt.X("Fecha:T",title="Fecha"), y=alt.Y("CLP:Q",title="CLP acumulados"), color=alt.Color("Serie:N",scale=alt.Scale(domain=["CPTP","CPTR"],range=["#1763a1","#16876b"])), tooltip=["Fecha:T","Serie:N",alt.Tooltip("CLP:Q",format=",.0f")]).properties(height=330).configure(background="white").configure_axis(labelColor="#111111",titleColor="#111111").configure_legend(labelColor="#111111",titleColor="#111111")
    st.altair_chart(graf, use_container_width=True, theme=None)
    excel_download(curva_obra,"curva_s_estimada.xlsx","Descargar curva S estimada")

movimientos, ok_movimientos = safe_fetch("movimientos_valorizacion")
inventario, ok_inventario = safe_fetch("inventario_reuso")
if not ok_movimientos:
    st.warning("Falta ejecutar migracion_supabase.sql para habilitar movimientos_valorizacion.")
if not ok_inventario:
    st.warning("Falta ejecutar migracion_planilla_reuso.sql para habilitar inventario_reuso.")

# La vista de escenarios no tiene columna id: se consulta directamente.
try:
    escenario_rows = db.table("vw_escenario_paneles").select("*").eq("codigo", "VE-OSB-BASE-2026").limit(1).execute().data or []
    escenario = escenario_rows[0] if escenario_rows else None
    error_escenario = None
except Exception as exc:
    escenario = None
    error_escenario = str(exc)

inventario = numeric_frame(inventario, ["cantidad", "cantidad_reutilizada", "precio_reuso_clp"])
movimientos = numeric_frame(movimientos, ["kg_generados", "kg_recuperados", "costo_retiro_clp", "costo_recuperacion_clp", "compra_evitada_clp", "disposicion_evitada_clp", "ingreso_venta_clp", "costo_material_clp"])

potencial = 0.0
valor_reuso_referencial = 0.0
if not inventario.empty:
    inventario["valor_potencial_clp"] = inventario["cantidad"] * inventario["precio_reuso_clp"]
    inventario["valor_reuso_referencial_clp"] = inventario.apply(lambda r: number(r["cantidad_reutilizada"]) * number(r["precio_reuso_clp"]) if r["estado"] == "Verificado documentalmente" and str(r.get("evidencia") or "").strip() else 0.0, axis=1)
    potencial = float(inventario["valor_potencial_clp"].sum())
    valor_reuso_referencial = float(inventario["valor_reuso_referencial_clp"].sum())

beneficios = costos = recuperacion = 0.0
porcentaje = ratio = None
if not movimientos.empty:
    movimientos["beneficios_clp"] = movimientos[["compra_evitada_clp", "disposicion_evitada_clp", "ingreso_venta_clp"]].sum(axis=1)
    movimientos["costos_clp"] = movimientos[["costo_retiro_clp", "costo_recuperacion_clp"]].sum(axis=1)
    validos = movimientos[(movimientos["estado"] == "Verificado documentalmente") & (movimientos["evidencia"].fillna("").astype(str).str.strip() != "")]
    beneficios = float(validos["beneficios_clp"].sum())
    costos = float(movimientos["costos_clp"].sum())
    masa = float(validos["kg_generados"].sum())
    recuperacion = float(validos["kg_recuperados"].sum())
    porcentaje = recuperacion / masa * 100 if masa > 0 else None
    costo_validado = float(validos["costos_clp"].sum())
    ratio = beneficios / costo_validado if costo_validado > 0 else None


# Navegación real desde la barra lateral; no se muestran pestañas duplicadas.
from contextlib import nullcontext
(t_resumen, t_centro, t_inventario, t_movimientos, t_osb, t_reportes) = [
    nullcontext() for _ in range(6)
]

if pagina == "📊 Dashboard":
    st.markdown("### Vivienda Esperanza · Indicadores principales")
    total_compras = float(movimientos["costo_material_clp"].sum()) if not movimientos.empty else 0.0
    costo_desechos = costos
    presupuesto_obra = total_presupuesto
    import math
    formatos, ok_formatos = safe_fetch("formatos_materiales")
    destinos, ok_destinos = safe_fetch("destinos_excedentes")
    retiros, ok_retiros = safe_fetch("gestion_retiros")
    balance = pd.DataFrame()
    compra = instalado = excedente = retorno = reuso = descarte = valor_reuso = 0.0
    if ok_formatos and not formatos.empty and not presupuesto_df.empty:
        balance = formatos.merge(presupuesto_df[["numero", "cantidad"]], left_on="codigo", right_on="numero")
        for c in ["contenido", "factor_neto", "recargo", "precio_base", "cantidad"]:
            balance[c] = pd.to_numeric(balance[c], errors="raise")
        balance["Instalado"] = balance.cantidad * balance.factor_neto
        balance["Envases"] = ((balance.Instalado*(1+balance.recargo)/balance.contenido)-1e-9).apply(math.ceil).clip(lower=0)
        balance["Adquirido"] = balance.Envases*balance.contenido
        balance["Excedente"] = (balance.Adquirido-balance.Instalado).clip(lower=0)
        balance["CLP adquirido"] = balance.Adquirido*balance.precio_base
        balance["CLP instalado"] = balance.Instalado*balance.precio_base
        compra = balance["CLP adquirido"].sum(); instalado = balance["CLP instalado"].sum(); excedente = compra-instalado
    clasificado = not balance.empty and ok_destinos and not destinos.empty
    if clasificado:
        balance = balance.merge(destinos[["codigo","material","fraccion_reutilizable","factor_precio_reuso","fraccion_bodega"]],on=["codigo","material"],how="left",validate="one_to_one")
        clasificado = not balance[["fraccion_reutilizable","factor_precio_reuso","fraccion_bodega"]].isna().any().any()
    if clasificado:
        for c in ["fraccion_reutilizable","factor_precio_reuso","fraccion_bodega"]: balance[c]=pd.to_numeric(balance[c])
        # Fracción del excedente apta para retorno, escenario editable, no retorno comprobado.
        balance["Retorno"] = balance.Excedente * balance.fraccion_bodega
        saldo = (balance.Excedente-balance.Retorno).clip(lower=0)
        balance["Retazo reutilizable"] = saldo*balance.fraccion_reutilizable
        balance["Residuo"] = saldo-balance["Retazo reutilizable"]
        balance["Valor retorno"] = balance.Retorno*balance.precio_base
        balance["Valor reuso"] = balance["Retazo reutilizable"]*balance.precio_base*balance.factor_precio_reuso
        retorno=balance["Valor retorno"].sum(); valor_reuso=balance["Valor reuso"].sum()
        reuso=(balance["Retazo reutilizable"]*balance.precio_base).sum(); descarte=(balance.Residuo*balance.precio_base).sum()
    costo_desechos = sum(number(v) for v in retiros.get("costo_clp", [])) if ok_retiros else None
    def tarjeta(titulo,monto,segmentos,nota,centro=""):
        total=sum(max(0,v) for _,v,_ in segmentos); pos=0; stops=[]; ley=[]
        for nombre,v,color in segmentos:
            fin=pos+(max(0,v)/total*100 if total else 0)
            if fin>pos: stops.append(f"{color} {pos:.6f}% {fin:.6f}%")
            pos=fin
            ley.append(f"<div style='text-align:left;font-size:.76rem;color:#15283c'><span style='color:{color}'>●</span> {escape(nombre)}: {money(v)}</div>")
        fill='conic-gradient('+','.join(stops)+')' if len(stops)>1 else (stops[0].split()[0] if stops else '#e5ecf2')
        st.markdown(f"""<div class='ve-gauge-card ve-gauge-v4' style='justify-content:flex-start'><div class='ve-gauge-title'>{escape(titulo)}</div><div class='ve-gauge-value'>{escape(monto)}</div><div class='ve-gauge-ring' style='background:{fill}'><div class='ve-gauge-inner'>{escape(centro)}</div></div><div class='ve-legend'>{''.join(ley)}</div><div class='ve-gauge-caption'>{escape(nota)}</div></div>""",unsafe_allow_html=True)
    k1,k2,k3,k4=st.columns(4)
    with k1:
        seg=[]
        if not apu_df.empty and not presupuesto_df.empty:
            d=apu_df.merge(presupuesto_df[["id","cantidad"]],left_on="partida_id",right_on="id")
            d["CLP"]=d.valor_total_clp*d.cantidad
            d["cat"]=d.tipo_recurso.map({"Material":"Materiales","Mano de obra":"Mano de obra","Equipo":"Maquinaria y herramientas","Subcontrato":"Materiales","Otro":"Materiales"})
            g=d.groupby("cat").CLP.sum()
            seg=[(n,float(g.get(n,0)),c) for n,c in [("Materiales","#1763a1"),("Mano de obra","#16876b"),("Maquinaria y herramientas","#e0a32b")]]
        tarjeta("Valor total de la obra",money(presupuesto_obra),seg,"Costo directo neto estimado")
        if seg and abs(sum(v for _,v,_ in seg)-presupuesto_obra)>10: st.warning("APU no conciliado con presupuesto.")
    with k2:
        tarjeta("Material comprado",money(compra) if not balance.empty else "—",[("Material instalado",instalado,"#1763a1"),("Excedente",excedente,"#e0a32b")] if not balance.empty else [],"Materiales analizados",f"{instalado/compra*100:.1f}%" if compra else "—")
    with k3:
        seg=[("Costo de gestión",costo_desechos,"#e07763"),("Resto de referencia",max(0,presupuesto_obra-costo_desechos),"#e5ecf2")] if costo_desechos is not None else []
        tarjeta("Costo de residuos y gestión",money(costo_desechos) if costo_desechos is not None else "—",seg,"Respecto del costo total de la obra",f"{costo_desechos/presupuesto_obra*100:.2f}%" if costo_desechos is not None and presupuesto_obra else "—")
    with k4:
        recuperable=retorno+valor_reuso
        tarjeta("Valor potencial de reutilización",money(recuperable) if clasificado else "—",[("Devolución a bodega",retorno,"#1763a1"),("Retazos valorizables",valor_reuso,"#16876b"),("Saldo no recuperado",max(0,excedente-recuperable),"#e0a32b")] if clasificado else [],"Respecto del valor del excedente",f"{recuperable/excedente*100:.1f}%" if clasificado and excedente else "—")
    st.markdown("<div style='height:24px'></div>", unsafe_allow_html=True)
    st.caption("Valores estimados; compras, cortes, retornos y precios de reuso por validar. El saldo no recuperado incluye pérdida de valor comercial y residuos. El retiro inicial se registra una sola vez en este indicador.")
    if not balance.empty:
        with st.expander("Detalle del balance y destino de materiales"):
            cols=["codigo","material","unidad","formato","Instalado","Envases","Adquirido","Excedente","CLP adquirido","CLP instalado"]
            if clasificado: cols += ["Retorno","Retazo reutilizable","Residuo","Valor retorno","Valor reuso"]
            st.dataframe(balance[cols],hide_index=True,use_container_width=True)
            excel_download(balance,"balance_materiales.xlsx","Descargar balance")
    if ok_retiros:
        with st.expander("Registro de retiros"):
            st.dataframe(retiros,hide_index=True,use_container_width=True)
    if st.session_state.get("admin",False) and ok_destinos and not destinos.empty:
        with st.expander("Editar escenario de reutilización"):
            edit=st.data_editor(destinos[["id","codigo","material","fraccion_reutilizable","factor_precio_reuso","fraccion_bodega"]],disabled=["id","codigo","material"],column_config={c:st.column_config.NumberColumn(min_value=0.,max_value=1.,step=.05) for c in ["fraccion_reutilizable","factor_precio_reuso","fraccion_bodega"]},hide_index=True,key="destinos_v9")
            if st.button("Guardar factores de reutilización"):
                try:
                    for r in edit.to_dict("records"):
                        db.table("destinos_excedentes").update({c:float(r[c]) for c in ["fraccion_reutilizable","factor_precio_reuso","fraccion_bodega"]}).eq("id",int(r["id"])).execute()
                    st.rerun()
                except Exception as exc: st.error(str(exc))
    mostrar_curva_obra()
    grafana_url = setting("grafana", "dashboard_url")
    if grafana_url.startswith("https://"):
        st.link_button("Abrir gráficos en Grafana", grafana_url)

if pagina == "🧱 Centros de materiales":
    st.subheader("🧱 Centros de materiales y rutas de gestión")
    st.caption("Clasificación preliminar para preparar el levantamiento por sectores, muros y partidas. La valorización depende de estado, segregación, gestor y destino verificable.")
    categorias = [
        ("Madera maciza y pino estructural", "Reutilización o reciclaje condicionado", "Separar piezas sanas, registrar dimensiones, tratamiento y destino."),
        ("OSB y tableros derivados", "Reutilización condicionada", "Identificar recortes útiles; no asumir reciclabilidad ni valor de venta."),
        ("Hormigón, ladrillos y escombros", "Reciclaje de áridos condicionado", "Segregar material limpio y verificar aceptación del gestor."),
        ("Metales", "Recuperación potencial", "Clasificar por tipo y medir masa; cotizar gestor autorizado."),
        ("Vidrio", "Solo si existe material", "No registrar vidrio sin evidencia de generación o compra."),
        ("Yeso-cartón", "Gestión diferenciada", "Separar del escombro; reciclaje sujeto a condiciones del receptor."),
        ("Plásticos y embalajes", "Reciclaje condicionado", "Separar por polímero y limpieza; comprobar recepción."),
        ("Pinturas, adhesivos y envases contaminados", "Evaluación especial", "No declarar reciclable sin identificar composición y condiciones de manejo."),
    ]
    for name, status, desc in categorias:
        with st.expander(f"{name} · {status}"):
            st.write(desc)
            sub = inventario[inventario["material"].astype(str).str.contains(name.split()[0],case=False,na=False)] if not inventario.empty and "material" in inventario else pd.DataFrame()
            st.caption(f"Registros preliminares asociados por coincidencia de nombre: {len(sub)}. La asociación definitiva será por código de material/partida.")
    st.markdown("#### Ubicación física de materiales")
    st.info("Próxima etapa: cargar el plano definitivo y asignar códigos a muros (M-01), paneles (P-01), sectores y partidas. No se inventan ubicaciones ni cantidades.")
    st.markdown("#### Metodología de seguimiento")
    st.markdown("**Entrada:** compra/recepción → **Uso:** elemento o partida → **Salida:** merma o residuo → **Destino:** reuso, reciclaje o disposición → **Resultado:** costo y beneficio con respaldo.")

if pagina == "📋 Inventario y compras":
    st.subheader("📋 Planilla de materiales valorizables")
    st.caption("Edición en cuadrícula similar a Excel. Una fila corresponde a un material en una fecha de medición. El precio es referencial y no implica beneficio realizado.")
    if not ok_inventario:
        st.error("Falta la tabla inventario_reuso. Ejecuta migracion_planilla_reuso.sql en Supabase.")
    else:
        f1, f2 = st.columns(2)
        familia_filtro = f1.selectbox("Filtrar por familia", ["Todas"] + FAMILIAS)
        estado_filtro = f2.selectbox("Filtrar por estado", ["Todos"] + ESTADOS)
        view = inventario.copy()
        if not view.empty:
            if familia_filtro != "Todas":
                view = view[view["familia"] == familia_filtro]
            if estado_filtro != "Todos":
                view = view[view["estado"] == estado_filtro]
            view = view.copy()
            view["valor_potencial_clp"] = view["cantidad"] * view["precio_reuso_clp"]
            display_cols = ["id", "fecha_medicion", "familia", "material", "descripcion", "cantidad", "unidad", "cantidad_reutilizada", "precio_reuso_clp", "valor_potencial_clp", "fuente_precio", "fecha_precio", "destino", "estado", "responsable", "evidencia"]
            st.dataframe(view[[c for c in display_cols if c in view.columns]], use_container_width=True, hide_index=True)
            excel_download(view, "inventario_reuso_vivienda_esperanza.xlsx", "⬇️ Descargar inventario Excel")
        else:
            st.info("El inventario está vacío. Ingresa como administrador para crear las primeras filas.")
        if not st.session_state.get("admin", False):
            st.info("🔒 Para ingresar o modificar materiales, inicia sesión en el panel lateral izquierdo.")
        else:
            st.markdown("#### Nueva carga: planilla tipo Excel")
            st.caption("Agrega tantas filas como necesites con el botón + de la cuadrícula. Las cantidades y precios deben corresponder a la misma unidad.")
            plantilla = pd.DataFrame([
                {"fecha_medicion": date.today(), "familia": "Madera", "material": "", "descripcion": "", "cantidad": 0.0, "unidad": "m²", "cantidad_reutilizada": 0.0, "precio_reuso_clp": 0.0, "fuente_precio": "", "fecha_precio": date.today(), "destino": "Pendiente", "estado": "Sin medir", "responsable": "", "evidencia": ""}
            ])
            grid = st.data_editor(
                plantilla, num_rows="dynamic", use_container_width=True, hide_index=True,
                key="planilla_carga",
                column_config={
                    "fecha_medicion": st.column_config.DateColumn("Fecha medición", format="DD/MM/YYYY", required=True),
                    "familia": st.column_config.SelectboxColumn("Familia", options=FAMILIAS, required=True),
                    "material": st.column_config.TextColumn("Material", required=True),
                    "descripcion": st.column_config.TextColumn("Descripción / medidas"),
                    "cantidad": st.column_config.NumberColumn("Cantidad disponible", min_value=0.0, format="%.3f"),
                    "unidad": st.column_config.SelectboxColumn("Unidad", options=UNIDADES, required=True),
                    "cantidad_reutilizada": st.column_config.NumberColumn("Reutilizada", min_value=0.0, format="%.3f"),
                    "precio_reuso_clp": st.column_config.NumberColumn("Precio reuso CLP/unidad", min_value=0.0, format="%.0f"),
                    "fuente_precio": st.column_config.TextColumn("Fuente precio"),
                    "fecha_precio": st.column_config.DateColumn("Fecha cotización", format="DD/MM/YYYY"),
                    "destino": st.column_config.SelectboxColumn("Destino", options=DESTINOS, required=True),
                    "estado": st.column_config.SelectboxColumn("Estado", options=ESTADOS, required=True),
                    "responsable": st.column_config.TextColumn("Responsable"),
                    "evidencia": st.column_config.TextColumn("Evidencia / respaldo"),
                },
            )
            st.metric("Valor potencial de esta carga", money(sum(number(r.get("cantidad")) * number(r.get("precio_reuso_clp")) for r in grid.to_dict("records"))))
            if st.button("💾 Guardar filas en Supabase", type="primary"):
                payloads = []
                problems = []
                for i, r in enumerate(grid.to_dict("records"), 1):
                    material = str(r.get("material") or "").strip()
                    if not material:
                        if any(number(r.get(k)) > 0 for k in ("cantidad", "cantidad_reutilizada", "precio_reuso_clp")):
                            problems.append(f"Fila {i}: falta nombre del material.")
                        continue
                    qty, reused, price = (number(r.get(k)) for k in ("cantidad", "cantidad_reutilizada", "precio_reuso_clp"))
                    if min(qty, reused, price) < 0 or reused > qty:
                        problems.append(f"Fila {i}: cantidades o precios inválidos.")
                    if r.get("estado") == "Verificado documentalmente" and not str(r.get("evidencia") or "").strip():
                        problems.append(f"Fila {i}: la verificación requiere evidencia.")
                    if r.get("destino") in ("Pendiente", "Solo gasto") and reused > 0:
                        problems.append(f"Fila {i}: no puede existir cantidad reutilizada con destino {r.get('destino')}.")
                    def iso(v):
                        return v.isoformat() if isinstance(v, (date, datetime)) else str(v)[:10] if pd.notna(v) else None
                    payloads.append({
                        "fecha_medicion": iso(r.get("fecha_medicion")) or date.today().isoformat(),
                        "familia": r.get("familia") or "Otros", "material": material,
                        "descripcion": str(r.get("descripcion") or ""),
                        "cantidad": qty, "unidad": r.get("unidad") or "un",
                        "cantidad_reutilizada": reused, "precio_reuso_clp": price,
                        "fuente_precio": str(r.get("fuente_precio") or ""),
                        "fecha_precio": iso(r.get("fecha_precio")),
                        "destino": r.get("destino") or "Pendiente",
                        "estado": r.get("estado") or "Sin medir",
                        "responsable": str(r.get("responsable") or ""),
                        "evidencia": str(r.get("evidencia") or ""),
                    })
                if problems:
                    for problem in problems:
                        st.error(problem)
                elif not payloads:
                    st.warning("Escribe al menos un material para guardar.")
                else:
                    try:
                        db.table("inventario_reuso").insert(payloads).execute()
                        st.success(f"Se guardaron {len(payloads)} materiales.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"No se pudieron guardar los materiales: {exc}")
            if not inventario.empty:
                st.markdown("#### Corregir registro guardado")
                selected = st.selectbox("Registro a modificar", inventario["id"].astype(int).tolist(), format_func=lambda x: f"#{x} · {inventario.loc[inventario['id']==x, 'material'].iloc[0]}")
                old = inventario.loc[inventario["id"] == selected].iloc[0]
                with st.form("editar_inventario"):
                    e1, e2, e3 = st.columns(3)
                    new_date = e1.date_input("Fecha de medición", value=date.fromisoformat(str(old["fecha_medicion"])[:10]))
                    new_family = e2.selectbox("Familia", FAMILIAS, index=FAMILIAS.index(old["familia"]) if old["familia"] in FAMILIAS else 0)
                    new_material = e3.text_input("Material", value=str(old["material"]))
                    e1, e2, e3 = st.columns(3)
                    new_qty = e1.number_input("Cantidad disponible", min_value=0.0, value=number(old["cantidad"]), step=0.1)
                    new_reused = e2.number_input("Cantidad reutilizada", min_value=0.0, value=number(old["cantidad_reutilizada"]), step=0.1)
                    new_price = e3.number_input("Precio reuso CLP/unidad", min_value=0.0, value=number(old["precio_reuso_clp"]), step=100.0)
                    e1, e2, e3 = st.columns(3)
                    new_source = e1.text_input("Fuente del precio", value=str(old.get("fuente_precio") or ""))
                    new_unit = e2.selectbox("Unidad", UNIDADES, index=UNIDADES.index(old["unidad"]) if old["unidad"] in UNIDADES else 0)
                    new_dest = e3.selectbox("Destino", DESTINOS, index=DESTINOS.index(old["destino"]) if old["destino"] in DESTINOS else 0)
                    new_state = st.selectbox("Estado", ESTADOS, index=ESTADOS.index(old["estado"]) if old["estado"] in ESTADOS else 0)
                    new_evidence = st.text_area("Evidencia", value=str(old.get("evidencia") or ""))
                    update = st.form_submit_button("Guardar cambios")
                if update:
                    if not new_material.strip() or new_reused > new_qty:
                        st.error("Revisa el material y las cantidades.")
                    elif new_state == "Verificado documentalmente" and not new_evidence.strip():
                        st.error("Para verificar documentalmente, registra evidencia.")
                    elif new_dest in ("Pendiente", "Solo gasto") and new_reused > 0:
                        st.error("No corresponde cantidad reutilizada con ese destino.")
                    else:
                        try:
                            db.table("inventario_reuso").update({"fecha_medicion": new_date.isoformat(), "familia": new_family, "material": new_material.strip(), "cantidad": new_qty, "unidad": new_unit, "cantidad_reutilizada": new_reused, "precio_reuso_clp": new_price, "fuente_precio": new_source, "destino": new_dest, "estado": new_state, "evidencia": new_evidence, "actualizado_en": datetime.now(ZoneInfo("America/Santiago")).isoformat()}).eq("id", int(selected)).execute()
                            st.success("Registro actualizado.")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Error al actualizar: {exc}")

if pagina == "💰 Costos y valorización":
    st.subheader("Movimientos, costos y beneficios")
    if not ok_movimientos:
        st.warning("Ejecuta migracion_supabase.sql para crear movimientos_valorizacion.")
    else:
        if not movimientos.empty:
            st.dataframe(movimientos, hide_index=True, use_container_width=True)
            excel_download(movimientos, "movimientos_valorizacion.xlsx", "⬇️ Exportar movimientos")
        if st.session_state.get("admin", False):
            with st.form("nuevo_movimiento", clear_on_submit=True):
                c1, c2, c3 = st.columns(3)
                fecha_m = c1.date_input("Fecha del movimiento", date.today())
                etapa = c2.selectbox("Etapa", ETAPAS)
                familia_m = c3.selectbox("Familia", FAMILIAS)
                material_m = st.text_input("Material / descripción")
                c1, c2, c3 = st.columns(3)
                tipo = c1.selectbox("Tratamiento", DESTINOS)
                qty = c2.number_input("Cantidad", min_value=0.0, step=0.1)
                unidad_m = c3.selectbox("Unidad", UNIDADES)
                c1, c2 = st.columns(2)
                masa_gen = c1.number_input("Masa generada (kg)", min_value=0.0, step=1.0)
                masa_rec = c2.number_input("Masa recuperada (kg)", min_value=0.0, step=1.0)
                c1, c2, c3 = st.columns(3)
                costo_material = c1.number_input("Costo original material CLP", min_value=0.0, step=1000.0)
                retiro = c2.number_input("Costo retiro CLP", min_value=0.0, step=1000.0)
                costo_rec = c3.number_input("Costo recuperación CLP", min_value=0.0, step=1000.0)
                c1, c2, c3 = st.columns(3)
                compra = c1.number_input("Compra evitada acreditada CLP", min_value=0.0, step=1000.0)
                disposicion = c2.number_input("Disposición evitada acreditada CLP", min_value=0.0, step=1000.0)
                venta = c3.number_input("Ingreso venta acreditado CLP", min_value=0.0, step=1000.0)
                c1, c2 = st.columns(2)
                estado_m = c1.selectbox("Estado", ESTADOS)
                destino_m = c2.text_input("Destino físico")
                responsable_m = st.text_input("Responsable del movimiento")
                evidencia_m = st.text_area("Evidencia")
                save_m = st.form_submit_button("💾 Guardar movimiento", type="primary")
            if save_m:
                if not material_m.strip():
                    st.error("Indica el material")
                elif masa_rec > masa_gen:
                    st.error("La masa recuperada no puede superar la generada")
                elif tipo in ("Solo gasto", "Pendiente") and any(x > 0 for x in (compra, disposicion, venta)):
                    st.error("Un movimiento 'Solo gasto' o 'Pendiente' no puede registrar beneficios")
                elif estado_m == "Verificado documentalmente" and not evidencia_m.strip():
                    st.error("Un registro verificado requiere evidencia")
                else:
                    payload = {"fecha": fecha_m.isoformat(), "etapa": etapa, "familia": familia_m, "material": material_m.strip(), "tipo": tipo, "cantidad": qty, "unidad": unidad_m, "kg_generados": masa_gen if masa_gen > 0 else None, "kg_recuperados": masa_rec if masa_gen > 0 else None, "costo_material_clp": costo_material, "costo_retiro_clp": retiro, "costo_recuperacion_clp": costo_rec, "compra_evitada_clp": compra, "disposicion_evitada_clp": disposicion, "ingreso_venta_clp": venta, "estado": estado_m, "destino": destino_m, "responsable": responsable_m, "evidencia": evidencia_m}
                    try:
                        db.table("movimientos_valorizacion").insert(payload).execute()
                        st.success("Movimiento guardado")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Error al guardar: {exc}")
        else:
            st.info("Para registrar gastos y beneficios debes iniciar sesión como administrador.")

if pagina == "📐 Paneles OSB":
    st.subheader("Conversor de paneles prefabricados OSB")
    c1, c2, c3, c4 = st.columns(4)
    panels = c1.number_input("Paneles", min_value=0, value=54, step=1)
    width = c2.number_input("Ancho panel (m)", min_value=0.01, value=1.22, step=0.01)
    height = c3.number_input("Alto panel (m)", min_value=0.01, value=2.44, step=0.01)
    thickness = c4.number_input("Espesor OSB (mm)", min_value=0.1, value=12.5, step=0.5)
    c1, c2, c3, c4 = st.columns(4)
    openings = c1.number_input("Vanos", min_value=0, value=6, step=1)
    open_width = c2.number_input("Ancho vano (m)", min_value=0.0, value=1.0, step=0.05)
    open_height = c3.number_input("Alto vano (m)", min_value=0.0, value=1.0, step=0.05)
    faces = c4.selectbox("Caras OSB", [1, 2])
    area = panels * width * height * faces
    cut = openings * open_width * open_height * faces
    if cut > area:
        st.error("Los recortes exceden el área disponible. Revisa los datos.")
    a, b, c, d = st.columns(4)
    a.metric("Área OSB nominal", f"{area:,.2f} m²")
    b.metric("Recorte nominal", f"{cut:,.2f} m²")
    c.metric("Volumen OSB recortado", f"{cut*thickness/1000:,.4f} m³")
    d.metric("Fracción recortada", f"{cut/area*100:.2f} %" if area else "—")
    st.progress(min(cut/area, 1.0) if area else 0.0)
    rec = st.number_input("Superficie de recortes realmente reutilizada (m²)", min_value=0.0, max_value=max(cut, 0.01), value=0.0, step=0.1)
    st.metric("Reutilización de recortes", f"{rec/cut*100:.2f} %" if cut else "—")
    st.info("Cálculo geométrico ilustrativo. No equivale a masa medida ni a valorización efectiva. Los recortes de ventanas informados fueron retirados como desecho. El pino 2×3 debe cubicarse por separado.")

if pagina == "🧾 Presupuesto y APU":
    st.markdown("### Presupuesto de obra · Partidas y análisis de precios unitarios")
    st.caption("Presupuesto por partidas, con trazabilidad de recursos. Los importes son CLP y los totales se calculan como cantidad × valor unitario. La edición exige iniciar sesión como administrador.")
    if not ok_presupuesto or not ok_apu:
        st.warning("Las tablas de presupuesto todavía no están creadas en Supabase. Ejecuta el archivo `migracion_presupuesto_apu.sql` en el SQL Editor de Supabase. Mientras tanto puedes revisar el formato vacío.")
    cols = ["Número", "Descripción", "Unidad", "Cantidad", "Valor unitario (CLP)", "Valor total (CLP)"]
    if presupuesto_df.empty:
        tabla_presupuesto = pd.DataFrame(columns=cols)
    else:
        tabla_presupuesto = presupuesto_df.rename(columns={
            "numero": "Número", "descripcion": "Descripción", "unidad": "Unidad", "cantidad": "Cantidad",
            "valor_unitario_clp": "Valor unitario (CLP)", "valor_total_clp": "Valor total (CLP)"
        })[[c for c in cols if c in presupuesto_df.rename(columns={"numero":"Número", "descripcion":"Descripción", "unidad":"Unidad", "cantidad":"Cantidad", "valor_unitario_clp":"Valor unitario (CLP)", "valor_total_clp":"Valor total (CLP)"}).columns]]
    st.dataframe(tabla_presupuesto, use_container_width=True, hide_index=True, height=280)
    st.metric("Presupuesto total registrado", money(total_presupuesto))
    if not presupuesto_df.empty:
        excel_download(tabla_presupuesto, "presupuesto_vivienda_esperanza.xlsx", "⬇️ Descargar presupuesto Excel")

    if st.session_state.get("admin", False) and ok_presupuesto:
        with st.expander("➕ Incorporar partida al presupuesto", expanded=False):
            with st.form("form_partida_v5", clear_on_submit=True):
                c1,c2,c3 = st.columns([1,3,1])
                numero = c1.text_input("Número / código", placeholder="01.01")
                descripcion = c2.text_input("Descripción de la partida", placeholder="Ej.: Estructura de tabiques")
                unidad = c3.selectbox("Unidad", ["m²", "m³", "m", "kg", "un", "gl", "L", "hr", "día"])
                c4,c5 = st.columns(2)
                cantidad = c4.number_input("Cantidad", min_value=0.0, step=1.0, format="%.3f")
                precio = c5.number_input("Valor unitario (CLP)", min_value=0.0, step=1000.0, format="%.2f")
                st.caption(f"Valor total calculado: {money(cantidad*precio)}")
                guardar = st.form_submit_button("💾 Guardar partida", type="primary")
            if guardar:
                if not numero.strip() or not descripcion.strip():
                    st.error("Ingresa el número y la descripción de la partida.")
                else:
                    try:
                        db.table("presupuesto_partidas").insert({"numero":numero.strip(), "descripcion":descripcion.strip(),
                            "unidad":unidad, "cantidad":cantidad, "valor_unitario_clp":precio}).execute()
                        st.success("Partida registrada en Supabase.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"No se pudo guardar la partida: {exc}")
        if not presupuesto_df.empty:
            with st.expander("✏️ Actualizar partida existente"):
                opciones = presupuesto_df["id"].astype(int).tolist()
                elegido = st.selectbox("Selecciona la partida", opciones,
                    format_func=lambda x: str(presupuesto_df.loc[presupuesto_df["id"]==x,"numero"].iloc[0]) + " · " + str(presupuesto_df.loc[presupuesto_df["id"]==x,"descripcion"].iloc[0]))
                fila = presupuesto_df.loc[presupuesto_df["id"]==elegido].iloc[0]
                with st.form("editar_partida_v5"):
                    nuevo_numero = st.text_input("Número", value=str(fila["numero"]))
                    nueva_desc = st.text_input("Descripción", value=str(fila["descripcion"]))
                    nueva_unidad = st.text_input("Unidad", value=str(fila["unidad"]))
                    nueva_cant = st.number_input("Cantidad", min_value=0.0, value=number(fila["cantidad"]), format="%.3f")
                    nuevo_precio = st.number_input("Valor unitario (CLP)", min_value=0.0, value=number(fila["valor_unitario_clp"]), format="%.2f")
                    actualizar = st.form_submit_button("Actualizar partida")
                if actualizar:
                    if not nuevo_numero.strip() or not nueva_desc.strip():
                        st.error("Número y descripción son obligatorios.")
                    else:
                        try:
                            db.table("presupuesto_partidas").update({"numero":nuevo_numero.strip(),"descripcion":nueva_desc.strip(),
                                "unidad":nueva_unidad.strip(),"cantidad":nueva_cant,"valor_unitario_clp":nuevo_precio}).eq("id",int(elegido)).execute()
                            st.success("Partida actualizada.")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"No se pudo actualizar: {exc}")
    elif not st.session_state.get("admin", False):
        st.info("Consulta pública: para incorporar o modificar partidas, inicia sesión en el menú lateral.")

    st.markdown("#### Análisis de precios unitarios (APU)")
    st.caption("Cada recurso se asocia a una partida: materiales, mano de obra, equipos o subcontratos. No se cargan valores ficticios.")
    apu_cols = ["Partida", "Tipo", "Recurso", "Unidad", "Cantidad / rendimiento", "Precio unitario (CLP)", "Total (CLP)"]
    if apu_df.empty:
        st.dataframe(pd.DataFrame(columns=apu_cols), use_container_width=True, hide_index=True)
    else:
        apu_show = apu_df.copy()
        if not presupuesto_df.empty:
            nombres = presupuesto_df.set_index("id").apply(lambda r: str(r["numero"])+" · "+str(r["descripcion"]),axis=1).to_dict()
            apu_show["Partida"] = apu_show["partida_id"].map(nombres).fillna("Sin partida")
        else:
            apu_show["Partida"] = apu_show["partida_id"].astype(str)
        apu_show = apu_show.rename(columns={"tipo_recurso":"Tipo","recurso":"Recurso","unidad":"Unidad",
            "cantidad_recurso":"Cantidad / rendimiento","precio_unitario_clp":"Precio unitario (CLP)","valor_total_clp":"Total (CLP)"})
        st.dataframe(apu_show[[c for c in apu_cols if c in apu_show.columns]], use_container_width=True, hide_index=True)
    if st.session_state.get("admin", False) and ok_apu and not presupuesto_df.empty:
        with st.expander("➕ Agregar recurso a un APU"):
            with st.form("form_apu_v5", clear_on_submit=True):
                partida_id = st.selectbox("Partida asociada", presupuesto_df["id"].astype(int).tolist(),
                    format_func=lambda x: str(presupuesto_df.loc[presupuesto_df["id"]==x,"numero"].iloc[0])+" · "+str(presupuesto_df.loc[presupuesto_df["id"]==x,"descripcion"].iloc[0]))
                tipo = st.selectbox("Tipo de recurso", ["Material", "Mano de obra", "Equipo", "Subcontrato", "Otro"])
                recurso = st.text_input("Descripción del recurso")
                unidad_recurso = st.text_input("Unidad del recurso", value="un")
                cc1,cc2 = st.columns(2)
                cantidad_recurso = cc1.number_input("Cantidad por unidad de partida", min_value=0.0, format="%.4f", step=0.1)
                precio_recurso = cc2.number_input("Precio unitario recurso (CLP)", min_value=0.0, format="%.2f", step=1000.0)
                st.caption(f"Costo directo del recurso por unidad de partida: {money(cantidad_recurso*precio_recurso)}")
                guardar_apu = st.form_submit_button("💾 Guardar recurso APU", type="primary")
            if guardar_apu:
                if not recurso.strip():
                    st.error("Indica el recurso.")
                else:
                    try:
                        db.table("presupuesto_apu").insert({"partida_id":int(partida_id),"tipo_recurso":tipo,
                            "recurso":recurso.strip(),"unidad":unidad_recurso.strip(),"cantidad_recurso":cantidad_recurso,
                            "precio_unitario_clp":precio_recurso}).execute()
                        st.success("Recurso incorporado al APU.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"No se pudo guardar el APU: {exc}")
    st.caption("El APU detalla costos unitarios por recurso. El valor unitario del presupuesto se mantiene independiente hasta que se concilien rendimientos, gastos generales, utilidad e impuestos.")

if pagina == "🤝 Valor agregado":
    st.subheader("Aportes económicos de la construcción")
    mano = 0.0
    if not apu_df.empty and not presupuesto_df.empty:
        mo = apu_df[apu_df["tipo_recurso"] == "Mano de obra"].merge(presupuesto_df[["id","cantidad"]],left_on="partida_id",right_on="id")
        mano = float((mo["valor_total_clp"] * mo["cantidad"]).sum())
    c1,c2 = st.columns(2)
    c1.metric("Costo directo registrado",money(total_presupuesto))
    c2.metric("Mano de obra voluntaria equivalente",money(mano))
    st.caption("Estimación comercial según APU, no horas certificadas ni pago efectivo. Donaciones nuevas no son RCD.")
    don = st.number_input("Materiales nuevos donados (CLP netos) · simulación",min_value=0.0,step=10000.0)
    reu = st.number_input("Materiales recuperados incorporados (CLP netos) · simulación",min_value=0.0,step=10000.0)
    aporte = mano + don + reu
    st.metric("Aporte económico estimado",money(aporte))
    if total_presupuesto and aporte <= total_presupuesto:
        st.metric("Proporción del presupuesto registrado",f"{aporte/total_presupuesto:.1%}")
    elif aporte > total_presupuesto:
        st.warning("Los aportes superan la base registrada. Revisa duplicidades y partidas pendientes.")
    st.caption("Simulación no guardada. No equivale a desembolso efectivo. Evitar contar el mismo material como donación y recuperación.")

if pagina == "🗂️ Reportes e historial":
    st.subheader("Historial y trazabilidad")
    for label, data in [("Reportes originales", reportes), ("Residuos originales", residuos), ("Paneles originales", paneles)]:
        with st.expander(label):
            if data.empty:
                st.info("Sin registros")
            else:
                st.dataframe(data, hide_index=True, use_container_width=True)
                excel_download(data, label.lower().replace(" ", "_") + ".xlsx", "Exportar Excel")
    st.caption("El historial actual conserva registros, pero la edición de una fila no crea aún una auditoría individual de versiones.")

st.divider()
st.caption("Vivienda Esperanza · Tablero de trabajo. Las cifras referenciales y simulaciones no sustituyen mediciones ni respaldos documentales. Identidad institucional sujeta a autorización.")
