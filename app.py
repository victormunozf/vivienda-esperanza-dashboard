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
import plotly.graph_objects as go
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
    st.markdown(f"""<div class='ve-gauge-card ve-gauge-v4 {'ve-descarte' if label == 'Otros' else ''}'>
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
  background:linear-gradient(160deg,#f9fbff,#eaf1f7);border-radius:16px!important;border:1px solid #e1e9f0}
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
.ve-gauge-v4{height:410px;min-height:410px;box-sizing:border-box;gap:10px;padding:18px 14px 20px}
.ve-gauge-v4 .ve-gauge-caption{margin-top:auto;padding-top:8px;overflow-wrap:anywhere}
.ve-gauge-v4 .ve-legend{width:100%;min-height:88px;line-height:1.55;overflow-wrap:anywhere}
.ve-gauge-v4 .ve-gauge-value{overflow-wrap:anywhere;max-width:100%}
.ve-gauge-v4 .ve-gauge-caption{min-height:34px}
.ve-hero{margin-top:21px!important}
@media(max-width:900px){.ve-gauge-v4{height:410px;min-height:410px}}

/* Enlace de antecedentes: mismo contraste que navegación lateral. */
[data-testid="stSidebar"] [data-testid="stLinkButton"] a,
[data-testid="stSidebar"] [data-testid="stLinkButton"] button {
 background:#1b4564!important;color:#fff!important;border:1px solid #48718b!important;
 border-radius:13px!important;min-height:47px!important;font-weight:700!important;
 text-decoration:none!important;
}
[data-testid="stSidebar"] [data-testid="stLinkButton"] a *,
[data-testid="stSidebar"] [data-testid="stLinkButton"] button * {color:#fff!important;fill:#fff!important}
[data-testid="stSidebar"] [data-testid="stLinkButton"] a:hover,
[data-testid="stSidebar"] [data-testid="stLinkButton"] button:hover,
[data-testid="stSidebar"] [data-testid="stLinkButton"] a:focus-visible {
 background:#e9f7fc!important;color:#0c3854!important;border-color:#68c6d8!important;
}
[data-testid="stSidebar"] [data-testid="stLinkButton"] a:hover *,
[data-testid="stSidebar"] [data-testid="stLinkButton"] button:hover *,
[data-testid="stSidebar"] [data-testid="stLinkButton"] a:focus-visible * {color:#0c3854!important;fill:#0c3854!important}
.ve-tech-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(195px,1fr));gap:13px;margin:16px 0 25px}
.ve-tech-card{background:#fff;border:1px solid #dbe5ed;border-radius:14px;padding:17px;min-height:130px;box-shadow:0 3px 12px #15364a0b}
.ve-tech-icon{font-size:1.65rem;margin-bottom:8px;line-height:1.3}
.ve-tech-name{font-weight:800;font-size:1.05rem;color:#103c5c}
.ve-tech-role{font-size:.82rem;color:#526a7d;margin-top:6px;line-height:1.45}
.ve-flow{display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:9px;margin:15px 0 23px}
.ve-flow-node{background:#fff;border:1px solid #a9c8d9;border-radius:13px;padding:14px 16px;min-width:145px;text-align:center;color:#123b59;font-weight:800}
.ve-flow-node small{display:block;color:#526a7d;font-weight:500;margin-top:5px;font-size:.74rem}
.ve-flow-arrow{color:#16876b;font-weight:900;font-size:1.5rem}
@media(max-width:600px){.ve-flow-arrow{transform:rotate(90deg)}}

/* Exportación directa, sin menús desplegables ni barra flotante. */
[data-testid="stDownloadButton"] button {background:#173d5b!important;color:#fff!important;border:1px solid #173d5b!important;border-radius:10px!important}
[data-testid="stDownloadButton"] button * {color:#fff!important}
[data-testid="stDownloadButton"] button:hover, [data-testid="stDownloadButton"] button:focus, [data-testid="stDownloadButton"] button:active {background:#eaf4fa!important;color:#173d5b!important;border-color:#173d5b!important}
[data-testid="stDownloadButton"] button:hover *, [data-testid="stDownloadButton"] button:focus *, [data-testid="stDownloadButton"] button:active * {color:#173d5b!important}
.ve-gauge-card:has(.ve-gauge-title):has(.ve-gauge-value) {}
.ve-dashboard-foot {font-size:.7rem!important;color:#78899a!important;text-align:center;margin:20px 0 0}
.ve-descarte .ve-gauge-value{color:#b42318!important}
.ve-descarte .ve-gauge-title{color:#9d2b24!important}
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
foto_vivienda = ROOT / "vivienda_esperanza_fachada.png"
if foto_vivienda.is_file():
    illustration = base64.b64encode(foto_vivienda.read_bytes()).decode()
    illustration_src = f"data:image/png;base64,{illustration}"
else:
    illustration = base64.b64encode(HOUSE_SVG.encode()).decode()
    illustration_src = f"data:image/svg+xml;base64,{illustration}"
# La identidad institucional queda fija sobre el menú lateral; la cabecera de
# contenido se reserva para el título del proyecto y la ilustración de vivienda.
st.markdown(f"""<section class='ve-hero'>
  <div class='ve-hero-copy'>
    <div class='ve-eyebrow'>GESTIÓN DE RESIDUOS DE CONSTRUCCIÓN · CERRO NAVIA</div>
    <h1>Vivienda Esperanza</h1>
    <p class='ve-hero-lead'>Dashboard de gestión, recuperación y valorización de materiales</p>
    <div class='ve-hero-tags'><span>Economía circular</span><span>Seguimiento técnico</span><span>Evaluación económica</span></div>
  </div>
  <img class='ve-house' src='{illustration_src}' alt='Ilustración de vivienda con paneles, cubierta, puertas y ventanas'/>
</section>""", unsafe_allow_html=True)

PAGINAS = [
    ("📊", "Dashboard"),
    ("🧾", "Presupuesto y APU"),
    ("📋", "Planilla de materiales valorizables"),
    ("🧱", "Centros de materiales"),
    ("💰", "Costos y valorización"),
    ("🤝", "Valor agregado"),
    ("📐", "Modelo VFCI-VE"),
    ("📈", "Evaluación VAN"),
    ("🏷️", "Precios de residuos"),
    ("💻", "Software utilizado"),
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

# Curvas CPTP/CPTR reconstruidas; CRTR se calcula por separado.
fechas = pd.to_datetime(["2026-10-05","2026-10-11","2026-10-18","2026-10-25","2026-11-01","2026-11-08","2026-11-15","2026-11-22","2026-11-29","2026-12-06","2026-12-09","2026-12-10"])
curva_obra = pd.DataFrame({"Fecha": fechas, "CPTP": [0,5,13,25,39,53,67,79,89,97,99,100], "CPTR": [0,2,6,17,31,46,61,75,88,97,100,100]})
for serie in ["CPTP", "CPTR"]:
    curva_obra[serie] = curva_obra[serie] * total_presupuesto / 100

# Mano de obra voluntaria: costo económico presupuestado, no desembolso.
mano_voluntaria = 0.0
if not apu_df.empty and not presupuesto_df.empty:
    recursos_mo = apu_df.loc[apu_df["tipo_recurso"].eq("Mano de obra")].merge(
        presupuesto_df[["id", "cantidad"]], left_on="partida_id", right_on="id")
    mano_voluntaria = float((recursos_mo["valor_total_clp"] * recursos_mo["cantidad"]).sum())
base_sin_mano = max(0.0, total_presupuesto - mano_voluntaria)

# Registros efectivos opcionales. No se inventan desembolsos ni fechas.
registros_crtr, ok_registros_crtr = safe_fetch("costos_reales_obra")
if ok_registros_crtr and not registros_crtr.empty:
    registros_crtr = numeric_frame(registros_crtr, ["monto_clp"])

def mostrar_curva_obra():
    st.subheader("Curva S de construcción · CPTP, CPTR y CRTR")
    if total_presupuesto <= 0:
        st.info("Carga el presupuesto para valorizar las curvas.")
        return
    curva = curva_obra.copy()
    # Si existen desembolsos registrados, CRTR es el acumulado real por fecha.
    # Si no, se muestra una estimación diferenciada y expresamente identificada.
    hay_reales = ok_registros_crtr and not registros_crtr.empty
    if hay_reales:
        movimientos_crtr = registros_crtr.copy()
        movimientos_crtr["Fecha"] = pd.to_datetime(movimientos_crtr["fecha"], errors="coerce").dt.normalize()
        movimientos_crtr = movimientos_crtr.dropna(subset=["Fecha"])
        diario = movimientos_crtr.groupby("Fecha")["monto_clp"].sum().sort_index().cumsum()
        curva["CRTR"] = [float(diario.loc[diario.index <= f].iloc[-1]) if (diario.index <= f).any() else 0.0 for f in curva["Fecha"]]
        nombre_crtr = "CRTR registrado"
    else:
        curva["CRTR"] = (curva["CPTR"] / total_presupuesto) * base_sin_mano
        nombre_crtr = "CRTR referencial"
    datos = curva.melt("Fecha", var_name="Serie", value_name="CLP")
    datos["Serie"] = datos["Serie"].replace({"CRTR": nombre_crtr})
    graf = alt.Chart(datos).mark_line(point=True).encode(
        x=alt.X("Fecha:T", title="Fecha"), y=alt.Y("CLP:Q", title="CLP acumulados"),
        color=alt.Color("Serie:N", scale=alt.Scale(
            domain=["CPTP", "CPTR", nombre_crtr], range=["#1763a1", "#16876b", "#d17a29"])),
        tooltip=["Fecha:T", "Serie:N", alt.Tooltip("CLP:Q", format=",.0f")]
    ).properties(height=330).configure(background="white").configure_axis(
        labelColor="#111111", titleColor="#111111").configure_legend(labelColor="#111111", titleColor="#111111")
    st.altair_chart(graf, use_container_width=True, theme=None)
    st.download_button("⬇ Exportar curva S", data=graf.to_html(),
                       file_name="curva_s_vivienda_esperanza.html", mime="text/html",
                       key="descargar_curva_s")
    if hay_reales:
        st.caption("CRTR: desembolsos acumulados registrados. CPTP y CPTR: reconstrucción ilustrativa; no representan una línea base aprobada ni avance certificado.")
    else:
        st.caption("CRTR referencial = CPTR proporcional al presupuesto, excluyendo mano de obra voluntaria (" + money(mano_voluntaria) + "). No equivale a pagos comprobados. CPTP y CPTR son reconstrucciones ilustrativas.")
    with st.expander("Registrar desembolsos reales para la curva CRTR", expanded=False):
        if not ok_registros_crtr:
            st.info("Para guardar desembolsos entre sesiones, crea la tabla costos_reales_obra con el SQL adjunto. Hasta entonces se mantiene la curva referencial.")
        else:
            if not registros_crtr.empty:
                st.dataframe(registros_crtr, use_container_width=True, hide_index=True)
                excel_download(registros_crtr, "costos_reales_obra.xlsx", "⬇ Descargar planilla de costos")
            if st.session_state.get("admin", False):
                with st.form("registrar_costo_real"):
                    f = st.date_input("Fecha del desembolso", value=date.today())
                    concepto = st.text_input("Concepto / comprobante")
                    monto = st.number_input("Monto desembolsado (CLP)", min_value=0.0, step=1000.0)
                    respaldo = st.text_input("Referencia de respaldo (factura, boleta u otro)")
                    guardar = st.form_submit_button("Guardar desembolso")
                if guardar:
                    if not concepto.strip() or monto <= 0:
                        st.error("Indica concepto y monto positivo.")
                    else:
                        try:
                            db.table("costos_reales_obra").insert({"fecha": f.isoformat(),
                                "concepto": concepto.strip(), "monto_clp": monto,
                                "respaldo": respaldo.strip()}).execute()
                            st.success("Desembolso registrado.")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"No fue posible guardar: {exc}")
            else:
                st.caption("Inicia sesión como administrador para registrar costos efectivos.")

movimientos, ok_movimientos = safe_fetch("movimientos_valorizacion")
inventario, ok_inventario = safe_fetch("inventario_reuso")
auditorias_df, ok_auditorias = safe_fetch("auditorias_materiales")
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

# Indicadores financieros obtenidos de la vista SQL (corte 18-12-2026).
def cargar_indicadores_financieros():
    try:
        rows = db.table("vfci_resultados").select("*").eq("codigo", "JL_20261218").limit(1).execute().data or []
        if not rows:
            return None, "No se encontró el escenario financiero en Supabase."
        r = rows[0]
        st.session_state["jl_ultimo_modelo"] = {
            "bruto_interno": number(r.get("interno_bruto")),
            "interno": number(r.get("interno_neto")),
            "externo": number(r.get("externo_neto")),
            "compartido": number(r.get("interno_neto")) + number(r.get("externo_neto")) - number(r.get("vfci_clp")),
            "integral": number(r.get("vfci_clp")),
            "detalle_externo": [],
        }
        st.session_state["jl_ultimo_vfci"] = number(r.get("vfci_clp"))
        st.session_state["jl_tasa"] = number(r.get("tasa_descuento")) * 100
        st.session_state["jl_anio"] = int(number(r.get("periodo_beneficio")) or 1)
        st.session_state["jl_inversion"] = number(r.get("inversion_adicional_clp"))
        st.session_state["jl_fuente"] = "supabase"
        return r, None
    except Exception as exc:
        return None, f"No fue posible consultar vfci_resultados: {exc}"

# Mermas: consultas de solo lectura. Los criterios técnicos no son residuos observados.
FAMILIAS_MERMA = ["Maderas", "Revestimientos", "Metales", "Otros"]
FAMILIAS_DESCARTE = ("Otros", "Pinturas", "Aislantes", "Hormigones")
COLORES_MERMA = {"Maderas":"#9b6a35", "Revestimientos":"#496e9e", "Metales":"#637a91",
                  "Aislantes":"#288c89", "Pinturas":"#9c6fa6", "Hormigones":"#7d858e", "Otros":"#ab8237"}


def cargar_mermas_dashboard():
    # Las vistas no tienen columna id: safe_fetch() no sirve porque ordena por id.
    try:
        f = pd.DataFrame(db.table("vw_mermas_familias_dashboard").select("*").execute().data or [])
        m = pd.DataFrame(db.table("vw_mermas_materiales_dashboard").select("*").execute().data or [])
        return f, m, None
    except Exception as exc:
        return pd.DataFrame(), pd.DataFrame(), str(exc)


def valor_referencia_familia(familia, detalle_financiero):
    """Beneficio bruto interno por familia del escenario VFCI, NO valorización de merma física."""
    if detalle_financiero.empty:
        return None
    equivalencias = {
        "Maderas": ("madera",), "Revestimientos": ("planchas", "revestimiento"),
        "Metales": ("acero", "metal", "fierro"),
    }
    palabras = equivalencias.get(familia, ())
    if not palabras:
        return None
    datos = detalle_financiero.copy()
    if not {"material", "modalidad", "masa_recuperada_kg", "precio_compra_evitada_clp_kg",
            "disposicion_evitada_clp_kg", "costo_recuperacion_clp_kg"}.issubset(datos.columns):
        return None
    datos = datos[datos["modalidad"].eq("interna") &
                  datos["material"].fillna("").str.lower().apply(lambda t: any(x in t for x in palabras))]
    if datos.empty:
        return None
    for c in ("masa_recuperada_kg", "precio_compra_evitada_clp_kg", "disposicion_evitada_clp_kg", "costo_recuperacion_clp_kg"):
        datos[c] = pd.to_numeric(datos[c], errors="coerce").fillna(0)
    return float((datos["masa_recuperada_kg"] *
                 (datos["precio_compra_evitada_clp_kg"] + datos["disposicion_evitada_clp_kg"] -
                  datos["costo_recuperacion_clp_kg"])).sum())


def tarifa_interna_familia(familia, detalle_financiero):
    """Tarifa neta por kg del escenario, sin convertir m²/m³ a kg arbitrariamente."""
    if detalle_financiero.empty:
        return None
    equivalencias = {"Maderas": ("madera",), "Revestimientos": ("planchas", "revestimiento", "osb"),
                    "Metales": ("acero", "metal", "fierro")}
    palabras = equivalencias.get(familia, ())
    requeridas = {"material", "modalidad", "masa_recuperada_kg", "precio_compra_evitada_clp_kg",
                  "disposicion_evitada_clp_kg", "costo_recuperacion_clp_kg"}
    if not palabras or not requeridas.issubset(detalle_financiero.columns):
        return None
    d = detalle_financiero.copy()
    d = d[d["modalidad"].eq("interna") & d["material"].fillna("").astype(str).str.lower().apply(
        lambda x: any(p in x for p in palabras))].copy()
    if d.empty:
        return None
    cols = ["masa_recuperada_kg", "precio_compra_evitada_clp_kg", "disposicion_evitada_clp_kg", "costo_recuperacion_clp_kg"]
    for c in cols:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.dropna(subset=cols)
    kg = d["masa_recuperada_kg"].sum()
    if kg <= 0:
        return None
    beneficio = (d["masa_recuperada_kg"] * (d["precio_compra_evitada_clp_kg"] +
                  d["disposicion_evitada_clp_kg"] - d["costo_recuperacion_clp_kg"])).sum()
    return float(beneficio / kg)


def cargar_tarifas_familia():
    """Importes y tarifas editables desde Supabase; vista sin columna id."""
    try:
        return pd.DataFrame(db.table("vw_ve_valorizacion_familias").select("*").execute().data or [])
    except Exception:
        return pd.DataFrame()


def consultar_parametros_dashboard():
    try:
        rows = db.table("ve_parametros_dashboard").select("clave,valor").execute().data or []
        return {r["clave"]: number(r["valor"]) for r in rows}
    except Exception:
        return {}


def consultar_descarte_dashboard():
    try:
        rows = db.table("ve_distribucion_descarte").select("categoria,porcentaje,orden").order("orden").execute().data or []
        return pd.DataFrame(rows)
    except Exception:
        return pd.DataFrame()


def resumen_economico_dashboard(tarifas_df):
    if tarifas_df.empty or not {"familia", "valor_referencia_clp"}.issubset(tarifas_df.columns):
        return None
    f = tarifas_df[tarifas_df["familia"].isin(["Maderas", "Revestimientos", "Metales"])].copy()
    if len(f) != 3 or f["valor_referencia_clp"].isna().any():
        return None
    return float(pd.to_numeric(f["valor_referencia_clp"], errors="coerce").sum())


def reloj_merma_familia(familia, familias_df, materiales_df, tarifas_df, costo_retiro=None):
    grupos = FAMILIAS_DESCARTE if familia == "Otros" else (familia,)
    detalle = (materiales_df.loc[materiales_df["familia"].isin(grupos)].copy()
               if "familia" in materiales_df.columns else pd.DataFrame())
    criterios = (familias_df.loc[familias_df["familia"].isin(grupos)].copy()
                 if "familia" in familias_df.columns else pd.DataFrame())
    validos = (detalle.loc[~detalle["unidad"].fillna("").astype(str).str.contains("cobertura", case=False)].copy()
               if not detalle.empty and "unidad" in detalle.columns else pd.DataFrame())
    pct = None
    if familia == "Otros":
        # Porcentaje de registros; no se suman cantidades en unidades distintas.
        total = len(materiales_df)
        pct = 100.0 * len(detalle) / total if total else None
        valor = money(costo_retiro) if costo_retiro is not None else "—"
        nota = "Gestión y disposición · desglose debajo"
    else:
        if not validos.empty and {"unidad", "cantidad_comercial", "merma_cubicacion"}.issubset(validos.columns):
            unidades = validos["unidad"].dropna().unique().tolist()
            if len(unidades) == 1:
                adquirida = pd.to_numeric(validos["cantidad_comercial"], errors="coerce").sum()
                merma = pd.to_numeric(validos["merma_cubicacion"], errors="coerce").sum()
                pct = 100 * merma / adquirida if adquirida > 0 else None
        if pct is None and not criterios.empty and "merma_pct_criterio" in criterios.columns:
            tasa = criterios.iloc[0].get("merma_pct_criterio")
            pct = number(tasa) if pd.notna(tasa) else None
        fila = tarifas_df.loc[tarifas_df["familia"].eq(familia)] if "familia" in tarifas_df else pd.DataFrame()
        if not fila.empty and pd.notna(fila.iloc[0].get("valor_referencia_clp")):
            valor = money(fila.iloc[0]["valor_referencia_clp"])
            nota = f"Tarifa: {money(fila.iloc[0]['tarifa_clp_kg'])}/kg"
        else:
            # Los valores iniciales coinciden con el escenario financiero vigente.
            base = {"Maderas": (150,700), "Revestimientos": (50,900), "Metales": (50,450)}
            masa, tarifa = base[familia]
            valor = money(masa*tarifa)
            nota = f"Tarifa: {money(tarifa)}/kg"
    gauge_card(familia, valor, pct, "#c23d3d" if familia == "Otros" else COLORES_MERMA[familia], nota, "♻️")


def mostrar_mermas_dashboard(costo_retiro=None):
    st.markdown("### Mermas por familia")
    familias_df, materiales_df, error = cargar_mermas_dashboard()
    if error:
        st.warning("No se pudieron consultar las mermas registradas.")
        return
    tarifas_df = cargar_tarifas_familia()
    columnas = st.columns(4)
    for col, familia in zip(columnas, FAMILIAS_MERMA):
        with col:
            reloj_merma_familia(familia, familias_df, materiales_df, tarifas_df, costo_retiro)
    descarte_df = consultar_descarte_dashboard()
    if not descarte_df.empty and costo_retiro is not None:
        suma = pd.to_numeric(descarte_df["porcentaje"], errors="coerce").sum()
        if abs(suma - 100) < 0.01:
            st.markdown("**Distribución del costo de descarte**")
            columnas_descarte = st.columns(len(descarte_df))
            for columna, (_, item) in zip(columnas_descarte, descarte_df.iterrows()):
                with columna:
                    st.metric(str(item["categoria"]), f"{number(item['porcentaje']):.0f}%", money(costo_retiro * number(item["porcentaje"]) / 100), delta_color="off")
        else:
            st.warning("Revisar distribución de descarte: los porcentajes deben sumar 100%.")
    with st.expander("📋 Detalle de cubicaciones y tarifas", expanded=False):
        if not materiales_df.empty:
            campos = ["familia","material","unidad","cantidad_base","cantidad_comercial",
                      "merma_cubicacion","porcentaje_merma","cantidad_residuo_verificado"]
            st.dataframe(materiales_df[[c for c in campos if c in materiales_df.columns]],
                         use_container_width=True, hide_index=True)
        if not tarifas_df.empty:
            st.dataframe(tarifas_df[[c for c in ["familia","tarifa_clp_kg","masa_recuperada_kg",
                         "valor_referencia_clp"] if c in tarifas_df.columns]],
                         use_container_width=True, hide_index=True)
        st.caption("Mermas: cubicación o criterio técnico. Otros: participación de registros; distribución del costo de gestión.")


if pagina == "📊 Dashboard":
    resultado_financiero, error_financiero = cargar_indicadores_financieros()
    st.markdown("### Vivienda Esperanza · Indicadores principales")
    total_compras = float(movimientos["costo_material_clp"].sum()) if not movimientos.empty else 0.0
    costo_desechos = costos
    presupuesto_obra = total_presupuesto
    import math
    formatos, ok_formatos = safe_fetch("formatos_materiales")
    destinos, ok_destinos = safe_fetch("destinos_excedentes")
    retiros, ok_retiros = safe_fetch("gestion_retiros")
    # Fuente oficial de aportes: independiente de las estimaciones de formatos.
    aportes_df, ok_aportes = safe_fetch("ve_costos_aportes_fuente")
    resumen_aportes = {}
    if ok_aportes and not aportes_df.empty and {"clasificacion", "monto_clp", "naturaleza"}.issubset(aportes_df.columns):
        aportes_df["monto_clp"] = pd.to_numeric(aportes_df["monto_clp"], errors="coerce").fillna(0)
        directos = aportes_df[aportes_df["naturaleza"].eq("Costo directo")].copy()
        # Los retiros, la mano de obra y los servicios no se etiquetan como materiales.
        excluir = r"mano de obra|escombro|retiro|extracci[oó]n|traslado|colaci[oó]n|trazado y niveles|moldaje de radier"
        materiales_identificables = directos[~directos["concepto"].fillna("").str.contains(excluir, case=False, regex=True)].copy()
        resumen_aportes = materiales_identificables.groupby("clasificacion")["monto_clp"].sum().to_dict()
    else:
        materiales_identificables = pd.DataFrame()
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
        tarjeta("Valor total de la obra",money(presupuesto_obra),seg,"Costo directo neto")
        if st.button("🔎 Ver presupuesto y APU",key="gauge_obra",use_container_width=True):
            st.session_state.pagina_actual="🧾 Presupuesto y APU"; st.rerun()

    with k2:
        # Se excluye "Por verificar". Las tres fuentes verificadas se muestran
        # como distribución proporcional del costo directo total de la obra;
        # NO se presentan sus montos de origen como partidas adicionales al presupuesto.
        categorias = [
            ("Compras Duoc UC", "Compra Duoc UC", "#1763a1"),
            ("Donaciones", "Donación valorizada", "#16876b"),
            ("Aportes municipales", "Aporte municipal valorizado", "#a97832"),
        ]
        pesos = [max(0.0, float(resumen_aportes.get(clave, 0))) for _, clave, _ in categorias]
        suma_pesos = sum(pesos)
        if suma_pesos > 0 and presupuesto_obra is not None:
            # El último segmento absorbe diferencias de redondeo: ambos relojes
            # presentan exactamente el mismo total, sin duplicar partidas.
            importes = [round(float(presupuesto_obra) * p / suma_pesos) for p in pesos[:-1]]
            importes.append(float(presupuesto_obra) - sum(importes))
            segmentos = [(nombre, importe, color)
                         for (nombre, _, color), importe in zip(categorias, importes)]
            tarjeta("Materiales y partidas aportadas", money(presupuesto_obra), segmentos,
                    "Distribución proporcional del costo directo por fuente identificada.",
                    "Aportes")
            if st.button("🔎 Ver aportes", key="gauge_aportes", use_container_width=True):
                st.session_state.pagina_actual = "🤝 Valor agregado"
                st.rerun()
        else:
            tarjeta("Materiales y partidas aportadas", "—", [],
                    "Pendiente de clasificación de fuentes de aporte.")
    with k3:
        seg=[("Costo de gestión",costo_desechos,"#e07763"),("Resto de referencia",max(0,presupuesto_obra-costo_desechos),"#e5ecf2")] if costo_desechos is not None else []
        tarjeta("Costo de residuos y gestión",money(costo_desechos) if costo_desechos is not None else "—",seg,"Respecto del costo total de la obra",f"{costo_desechos/presupuesto_obra*100:.2f}%" if costo_desechos is not None and presupuesto_obra else "—")
        if st.button("🔎 Ver costos y movimientos",key="gauge_costos",use_container_width=True):
            st.session_state.pagina_actual="💰 Costos y valorización"; st.rerun()
    with k4:
        # Composición económica: retazos valorizados con tarifas de familia; descarte es costo, no ingreso.
        tarifas_portada = cargar_tarifas_familia()
        valor_familias = resumen_economico_dashboard(tarifas_portada)
        parametros = consultar_parametros_dashboard()
        fraccion_bodega = max(0.0, min(1.0, parametros.get("fraccion_bodega", 0.15)))
        if valor_familias is not None:
            valor_bodega = valor_familias * fraccion_bodega
            valor_retazos = valor_familias - valor_bodega
            segmentos = [("Devolución a bodega",valor_bodega,"#1763a1"),
                         ("Retazos valorizables",valor_retazos,"#16876b")]
            if costo_desechos is not None:
                segmentos.append(("Saldo no recuperado · costo",costo_desechos,"#c23d3d"))
            tarjeta("Destino económico de excedentes",money(valor_familias),segmentos,
                    "Recuperación y costo de disposición (CLP)",
                    f"{valor_familias/(valor_familias+costo_desechos)*100:.1f}%" if costo_desechos and valor_familias else "—")
        else:
            tarjeta("Destino económico de excedentes",money(retorno+valor_reuso) if clasificado else "—",
                    [("Devolución a bodega",retorno,"#1763a1"),("Retazos valorizables",valor_reuso,"#16876b")]
                    if clasificado else [],"Recuperación (CLP)")
        if st.button("🔎 Abrir modelo circular",key="gauge_circular",use_container_width=True):
            st.session_state.pagina_actual="📐 Modelo VFCI-VE"; st.rerun()
    mostrar_mermas_dashboard(costo_desechos)
    st.markdown("#### Recuperación económica")
    if resultado_financiero is not None:
        rjl = resultado_financiero
        j1,j2,j3,j4 = st.columns(4)
        j1.metric("Beneficio interno neto", money(rjl.get("interno_neto")))
        j2.metric("Valorización externa neta", money(rjl.get("externo_neto")))
        j3.metric("VFCI-VE neto", money(rjl.get("vfci_clp")))
        rmv = rjl.get("rmv")
        j4.metric("Recuperación de materiales (RMV)", f"{number(rmv)*100:.2f}%" if rmv is not None else "—")
    else:
        st.info("No se pudieron cargar los indicadores económicos.")

    # Tarjetas financieras con gráficos Plotly y datos de la vista SQL.
    st.markdown("### Evaluación económica circular · Vista resumida")

    if error_financiero:
        st.warning(error_financiero)
    f1, f2 = st.columns(2, gap="medium")
    with f1:
        with st.container(border=True):
            st.markdown("#### ♻️ Valor financiero circular integral · VFCI-VE")
            if resultado_financiero is None:
                st.metric("Beneficio circular neto", "—")
            else:
                st.metric("Beneficio circular neto", money(resultado_financiero["vfci_clp"]))
                valores = [number(resultado_financiero["interno_neto"]), number(resultado_financiero["externo_neto"])]
                compartido = number(resultado_financiero["interno_neto"]) + number(resultado_financiero["externo_neto"]) - number(resultado_financiero["vfci_clp"])
                etiquetas = ["Reutilización interna", "Valorización externa", "Costos compartidos"]
                valores.append(-compartido)
                fig = go.Figure(go.Bar(
                    x=etiquetas, y=valores,
                    marker_color=["#087f70", "#2469a4", "#d97758"],
                    text=[money(v) for v in valores], textposition="outside",
                    hovertemplate="%{x}<br>%{y:,.0f} CLP<extra></extra>",
                ))
                fig.update_layout(
                    height=310, margin=dict(l=12,r=12,t=35,b=75),
                    plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                    showlegend=False, font=dict(color="#24425b",size=12),
                    yaxis=dict(title="CLP",tickformat=",.0f",gridcolor="#e1eaf1",zeroline=True),
                    xaxis=dict(tickangle=-30,automargin=True),
                    bargap=.45,
                )
                fig.update_yaxes(rangemode="tozero")
                st.plotly_chart(fig, use_container_width=True, config={"displayModeBar":False})
                st.caption("VFCI-VE = beneficio interno neto + valorización externa neta − costos compartidos.")
            if st.button("📐 Ver fórmulas, materiales y simulación", key="resumen_ir_vfci", use_container_width=True):
                st.session_state.pagina_actual = "📐 Modelo VFCI-VE"
                st.rerun()
    with f2:
        with st.container(border=True):
            st.markdown("#### 📈 Valor actual neto · VAN")
            if resultado_financiero is None:
                st.metric("VAN incremental", "—")
            else:
                vfci = number(resultado_financiero["vfci_clp"])
                tasa = number(resultado_financiero["tasa_descuento"])
                periodo = max(1,int(number(resultado_financiero["periodo_beneficio"])))
                inversion = number(resultado_financiero["inversion_adicional_clp"])
                van = number(resultado_financiero["van_incremental_clp"])
                st.metric("VAN incremental", money(van))
                # Sensibilidad de la tasa, no proyección de flujos futuros observados.
                tasas = [t / 1000 for t in range(0, 201, 10)]
                vanes = [vfci/(1+t)**periodo-inversion for t in tasas]
                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=[100*t for t in tasas],y=vanes,mode="lines",
                    name="Sensibilidad del VAN",line=dict(color="#1763a1",width=3),
                    fill="tozeroy",fillcolor="rgba(23,99,161,.09)",
                    hovertemplate="Tasa %{x:.1f}%<br>VAN %{y:,.0f} CLP<extra></extra>"))
                fig.add_trace(go.Scatter(
                    x=[tasa*100],y=[van],mode="markers+text",name="Tasa actual",
                    marker=dict(size=11,color="#0e9278",line=dict(width=2,color="white")),
                    text=[money(van)],textposition="top center",
                    hovertemplate="Tasa actual %{x:.2f}%<br>VAN %{y:,.0f} CLP<extra></extra>"))
                fig.update_layout(
                    height=310,margin=dict(l=12,r=16,t=35,b=55),
                    plot_bgcolor="rgba(0,0,0,0)",paper_bgcolor="rgba(0,0,0,0)",
                    showlegend=False,font=dict(color="#24425b",size=12),
                    xaxis=dict(title="Tasa de descuento (%)",dtick=5,gridcolor="#edf1f5"),
                    yaxis=dict(title="VAN (CLP)",tickformat=",.0f",gridcolor="#e1eaf1"),
                )
                st.plotly_chart(fig,use_container_width=True,config={"displayModeBar":False})
                st.caption(f"Tasa vigente: {tasa*100:.2f}% · Período: {periodo} · "
                           "La curva representa sensibilidad a la tasa de descuento.")
            if st.button("📈 Ver flujo, fórmula y sensibilidad", key="resumen_ir_van", use_container_width=True):
                st.session_state.pagina_actual = "📈 Evaluación VAN"
                st.rerun()
    st.markdown("<div style='height:24px'></div>", unsafe_allow_html=True)

    # Sankey por etapa constructiva, sin alterar las cifras de los indicadores.
    # Todos los enlaces se expresan en CLP al precio base del material.
    st.markdown("### Flujo de materiales · Distribución por etapa")
    if not balance.empty and compra > 0:
        import unicodedata
        def normalizar(texto):
            return "".join(c for c in unicodedata.normalize("NFD", str(texto).lower())
                           if unicodedata.category(c) != "Mn")
        def etapa_material(fila):
            texto = normalizar(" ".join(str(fila.get(c, "")) for c in
                                     ("material", "descripcion", "formato", "codigo")))
            instalaciones = ("cable", "electri", "enchufe", "interruptor", "tuber", "caneria",
                             "valvula", "sanitari", "grifer", "alcantarill", "ppr", "pvc",
                             "conduit", "ducto", "luminaria", "agua potable", "gasfiter")
            terminaciones = ("piso flotante", "pavimento", "ceramica", "porcelanato", "vinil",
                             "guardapolvo", "moldura", "pintura", "barniz", "esmalte", "sellador",
                             "yeso carton", "volcanita", "cielo", "revestimiento", "puerta",
                             "ventana", "aislacion", "lana mineral", "membrana", "adhesivo")
            if any(p in texto for p in instalaciones): return "Instalaciones"
            if any(p in texto for p in terminaciones): return "Terminaciones"
            return "Obra gruesa"  # Clasificación preliminar cuando no hay etapa explícita.

        etapas = ["Obra gruesa", "Terminaciones", "Instalaciones"]
        paleta = {"Obra gruesa": "#1763a1", "Terminaciones": "#16876b",
                  "Instalaciones": "#9a6cc5"}
        detalle = balance.copy()
        detalle["Etapa de flujo"] = detalle.apply(etapa_material, axis=1)
        nombres = ["Material adquirido"] + etapas + ["Material instalado", "Excedente",
                   "Retorno a bodega", "Retazos reutilizables", "Residuo / saldo"]
        idx = {nombre: i for i, nombre in enumerate(nombres)}
        origen, destino, valores, colores = [], [], [], []
        def flujo(a, b, monto, color):
            if float(monto) > 0.000001:
                origen.append(idx[a]); destino.append(idx[b]); valores.append(float(monto)); colores.append(color)
        for etapa in etapas:
            parte = detalle[detalle["Etapa de flujo"] == etapa]
            adquirido_etapa = float(parte["CLP adquirido"].sum())
            instalado_etapa = float(parte["CLP instalado"].sum())
            excedente_etapa = float((parte["CLP adquirido"] - parte["CLP instalado"]).sum())
            tono = paleta[etapa]
            flujo("Material adquirido", etapa, adquirido_etapa, f"rgba({int(tono[1:3],16)},{int(tono[3:5],16)},{int(tono[5:7],16)},0.60)")
            flujo(etapa, "Material instalado", instalado_etapa, f"rgba({int(tono[1:3],16)},{int(tono[3:5],16)},{int(tono[5:7],16)},0.53)")
            flujo(etapa, "Excedente", excedente_etapa, f"rgba({int(tono[1:3],16)},{int(tono[3:5],16)},{int(tono[5:7],16)},0.47)")
        if clasificado:
            flujo("Excedente", "Retorno a bodega", retorno, "rgba(23,99,161,.60)")
            flujo("Excedente", "Retazos reutilizables", reuso, "rgba(22,135,107,.60)")
            flujo("Excedente", "Residuo / saldo", descarte, "rgba(224,119,99,.55)")
        fig_flujo = go.Figure(go.Sankey(
            arrangement="snap",
            node=dict(pad=24, thickness=20, label=nombres,
                      color=["#123b59", "#1763a1", "#16876b", "#9a6cc5",
                             "#1763a1", "#e0a32b", "#297aa8", "#16876b", "#e07763"]),
            link=dict(source=origen, target=destino, value=valores, color=colores,
                      hovertemplate="%{source.label} → %{target.label}: $%{value:,.0f}<extra></extra>")))
        fig_flujo.update_layout(height=440, margin=dict(l=10,r=10,t=12,b=12),
                                font=dict(family="Arial",size=12,color="#163b57"),
                                paper_bgcolor="white", plot_bgcolor="white")
        st.plotly_chart(fig_flujo, width="stretch", config={"displayModeBar":False})
        st.download_button("⬇ Exportar flujo de materiales",
                           data=fig_flujo.to_html(include_plotlyjs=True, full_html=True),
                           file_name="flujo_materiales_vivienda_esperanza.html", mime="text/html",
                           key="descargar_flujo")
        st.caption("Agrupación preliminar por descripción del material; verificar partidas ambiguas. "
                   "El flujo expresa valor CLP, no mezcla unidades físicas.")
    else:
        st.markdown("<div class='ve-empty-chart'>Sin registros de materiales para representar el flujo.</div>",unsafe_allow_html=True)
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
    st.markdown("<p class='ve-dashboard-foot'>Indicadores calculados con los antecedentes y valores informados para el proyecto Vivienda Esperanza.</p>", unsafe_allow_html=True)

if pagina == "🧱 Centros de materiales":
    st.subheader("🧱 Centros de materiales · Auditoría y cubicación")
    st.caption("Levantamiento físico por familia, con cálculos geométricos y lista de chequeo. Los resultados no modifican el presupuesto ni los indicadores hasta ser verificados.")
    FICHAS = {
        "Madera estructural": ("m³", "Volumen = cantidad × largo × ancho de sección × alto de sección. Para piezas lineales también se informan metros lineales."),
        "OSB y tableros": ("m²", "Superficie = cantidad × ancho × largo × caras. Los vanos se calculan separadamente y no se suman dos veces."),
        "Piso flotante": ("m²", "Superficie de cobertura = cajas × piezas por caja × ancho × largo. Excedente = cobertura − superficie instalada."),
        "Yeso-cartón": ("m²", "Superficie = placas × ancho × largo; recortes y vanos se descuentan según medición."),
        "Perfiles metálicos": ("m lineal", "Longitud = cantidad × largo unitario."),
        "Plásticos y embalajes": ("kg", "La cantidad se determina por pesaje, no por estimación de volumen."),
        "Áridos y escombros": ("m³", "Volumen geométrico = largo × ancho × altura; no equivale a masa sin densidad comprobada."),
        "Otros materiales": ("un", "Conteo de unidades auditadas y clasificación del destino."),
    }
    familia_centro = st.selectbox("Familia / calculadora", list(FICHAS), key="centro_familia")
    unidad_centro, formula_centro = FICHAS[familia_centro]
    st.info(formula_centro)
    c1,c2,c3 = st.columns(3)
    fecha_centro = c1.date_input("Fecha real de inspección", value=date.today(), key="centro_fecha")
    sector_centro = c2.text_input("Sector o elemento", placeholder="Ej.: P-01, muro norte", key="centro_sector")
    material_centro = c3.text_input("Material auditado", value={"Madera estructural":"Pino estructural", "OSB y tableros":"OSB 12,5 mm", "Piso flotante":"Piso flotante", "Yeso-cartón":"Placa yeso-cartón"}.get(familia_centro, familia_centro), key="centro_material")
    a,b,c,d = st.columns(4)
    n_centro = a.number_input("Cantidad de piezas / cajas", min_value=0, value=54 if familia_centro=="OSB y tableros" else 0, step=1, key="centro_n")
    largo_centro = b.number_input("Largo unitario (m)", min_value=0.0, value=2.44 if familia_centro=="OSB y tableros" else 0.0, step=0.01, key="centro_largo")
    ancho_centro = c.number_input("Ancho unitario (m)", min_value=0.0, value=1.22 if familia_centro=="OSB y tableros" else 0.0, step=0.01, key="centro_ancho")
    espesor_centro = d.number_input("Espesor / alto sección (mm)", min_value=0.0, value=12.5 if familia_centro=="OSB y tableros" else 0.0, step=0.5, key="centro_espesor")
    cantidad_calculada = 0.0
    extra_centro = {}
    if familia_centro == "Madera estructural":
        cantidad_calculada = n_centro*largo_centro*ancho_centro*(espesor_centro/1000)
        st.caption(f"Longitud total: {n_centro*largo_centro:.2f} m lineales. El ancho de sección se ingresa en metros y el alto en milímetros.")
    elif familia_centro == "OSB y tableros":
        a,b,c,d = st.columns(4)
        vanos = a.number_input("Vanos", min_value=0, value=6, step=1, key="centro_vanos")
        ancho_vano = b.number_input("Ancho vano (m)", min_value=0.0, value=1.0, key="centro_vano_ancho")
        alto_vano = c.number_input("Alto vano (m)", min_value=0.0, value=1.0, key="centro_vano_alto")
        caras = d.selectbox("Caras de OSB", [1,2], key="centro_caras")
        cantidad_calculada = n_centro*largo_centro*ancho_centro*caras
        recortes = vanos*ancho_vano*alto_vano*caras
        extra_centro = {"area_recortes_m2":recortes,"volumen_recortes_m3":recortes*espesor_centro/1000,"caras":caras}
        if recortes > cantidad_calculada: st.error("Los vanos superan la superficie nominal; revisa las dimensiones.")
        a,b,c = st.columns(3)
        a.metric("Superficie OSB nominal",f"{cantidad_calculada:.2f} m²")
        b.metric("Recortes geométricos",f"{recortes:.2f} m²")
        c.metric("Volumen recortes",f"{extra_centro['volumen_recortes_m3']:.4f} m³")
        st.caption("El recorte geométrico no acredita recuperación. No sumar al retiro global si ya fue contabilizado.")
    elif familia_centro == "Piso flotante":
        piezas_caja = st.number_input("Piezas por caja",min_value=1,value=1,step=1,key="centro_piezas_caja")
        cantidad_calculada = n_centro*piezas_caja*largo_centro*ancho_centro
    elif familia_centro == "Yeso-cartón":
        cantidad_calculada = n_centro*largo_centro*ancho_centro
    elif familia_centro == "Perfiles metálicos":
        cantidad_calculada = n_centro*largo_centro
    elif familia_centro == "Áridos y escombros":
        cantidad_calculada = largo_centro*ancho_centro*(espesor_centro/1000)
        st.caption("En áridos, el espesor/altura se ingresa en milímetros. La cantidad de piezas no interviene.")
    elif familia_centro == "Plásticos y embalajes":
        cantidad_calculada = st.number_input("Masa pesada (kg)",min_value=0.0,value=0.0,step=0.1,key="centro_masa")
    else:
        cantidad_calculada = float(n_centro)
    if familia_centro != "OSB y tableros": st.metric("Cantidad calculada",f"{cantidad_calculada:.3f} {unidad_centro}")
    instalado_centro = st.number_input(f"Cantidad instalada / utilizada ({unidad_centro})",min_value=0.0,value=0.0,step=0.1,key="centro_instalado")
    excedente_centro = max(0.0,cantidad_calculada-instalado_centro)
    st.metric("Excedente geométrico / físico",f"{excedente_centro:.3f} {unidad_centro}")
    if instalado_centro > cantidad_calculada: st.error("La cantidad utilizada supera la cantidad calculada.")
    st.markdown("#### Lista de chequeo de auditoría")
    checks_centro = [st.checkbox(t,key=f"centro_check_{i}") for i,t in enumerate(["Material identificado y clasificado", "Dimensiones o pesaje verificados", "Estado físico inspeccionado", "Destino de reutilización o gestión definido", "Fotografía o respaldo disponible"])]
    responsable_centro = st.text_input("Responsable de la inspección",key="centro_responsable")
    evidencia_centro = st.text_input("Referencia de evidencia (enlace o código)",key="centro_evidencia")
    observaciones_centro = st.text_area("Observaciones",key="centro_observaciones")
    estado_centro = st.selectbox("Estado de la medición",["Estimado","Medido en terreno","Verificado documentalmente"],key="centro_estado")
    st.caption("Guardar crea una auditoría histórica independiente. No inserta automáticamente un movimiento económico ni duplica el inventario de valorización.")
    if st.button("💾 Guardar auditoría en Supabase",disabled=not st.session_state.get("admin",False),key="guardar_centro"):
        if not ok_auditorias:
            st.error("Primero ejecuta migracion_auditoria_materiales.sql en Supabase.")
        elif not material_centro.strip() or not sector_centro.strip() or not responsable_centro.strip():
            st.error("Completa material, sector y responsable.")
        elif instalado_centro > cantidad_calculada:
            st.error("La cantidad utilizada no puede superar la calculada.")
        elif estado_centro == "Verificado documentalmente" and (not all(checks_centro) or not evidencia_centro.strip()):
            st.error("La verificación documental exige todos los chequeos y evidencia.")
        else:
            try:
                db.table("auditorias_materiales").insert({"fecha_medicion":fecha_centro.isoformat(),"familia":familia_centro,"material":material_centro.strip(),"sector":sector_centro.strip(),"unidad":unidad_centro,"cantidad_auditada":round(cantidad_calculada,5),"cantidad_instalada":round(instalado_centro,5),"cantidad_excedente":round(excedente_centro,5),"responsable":responsable_centro.strip(),"estado":estado_centro,"evidencia":evidencia_centro.strip(),"observaciones":observaciones_centro,"checklist":dict(zip(["identificacion","dimension","estado_fisico","destino","evidencia"],checks_centro)),"parametros":{"cantidad_piezas":n_centro,"largo_m":largo_centro,"ancho_m":ancho_centro,"espesor_mm":espesor_centro,**extra_centro}}).execute()
                st.success("Auditoría registrada. Se conserva la trazabilidad sin modificar los relojes.")
                st.rerun()
            except Exception as exc: st.error(f"No se pudo guardar la auditoría: {exc}")
    if not st.session_state.get("admin",False): st.info("Para guardar auditorías, inicia sesión como administrador.")
    st.markdown("#### Historial de auditorías")
    if ok_auditorias:
        if auditorias_df.empty: st.caption("Todavía no existen auditorías guardadas.")
        else:
            st.dataframe(auditorias_df,hide_index=True,use_container_width=True)
            excel_download(auditorias_df,"auditorias_materiales.xlsx","⬇️ Descargar auditorías")
    else: st.caption("El historial estará disponible después de ejecutar la migración SQL.")

if pagina == "📋 Planilla de materiales valorizables":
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

if pagina == "💻 Software utilizado":
    st.subheader("💻 Software y arquitectura tecnológica")
    st.markdown("Tecnologías empleadas para construir, visualizar y mantener el sistema de gestión de materiales y residuos de **Vivienda Esperanza**.")
    tecnologias = [
        ("🐍", "Python", "Lenguaje de programación y cálculos de cubicación, costos y valorización."),
        ("🔴", "Streamlit", "Interfaz web, navegación, formularios, autenticación y publicación."),
        ("⚡", "Supabase", "Servicio de base de datos y conexión con los registros del proyecto."),
        ("🐘", "PostgreSQL / SQL", "Tablas, consultas, migraciones y persistencia de auditorías."),
        ("🐼", "Pandas", "Tratamiento de tablas, balances de materiales y series de costos."),
        ("📊", "Plotly", "Diagrama Sankey de flujos y destinos de materiales."),
        ("📈", "Altair", "Gráficos de avance y curvas S CPTP, CPTR y CRTR."),
        ("📗", "OpenPyXL", "Generación y descarga de planillas Excel desde Python."),
        ("🔗", "GitHub", "Repositorio del código y control de versiones para despliegue."),
    ]
    fichas = "".join(
        f"<article class='ve-tech-card'><div class='ve-tech-icon'>{icono}</div>"
        f"<div class='ve-tech-name'>{escape(nombre)}</div>"
        f"<div class='ve-tech-role'>{escape(funcion)}</div></article>"
        for icono, nombre, funcion in tecnologias
    )
    st.markdown(f"<div class='ve-tech-grid'>{fichas}</div>", unsafe_allow_html=True)
    st.markdown("### Esquema de funcionamiento")
    st.markdown("""<div class='ve-flow'>
      <div class='ve-flow-node'>👷 Registro en terreno<small>Auditorías y cubicaciones</small></div>
      <div class='ve-flow-arrow'>→</div>
      <div class='ve-flow-node'>🐍 Python + Streamlit<small>Validación y procesamiento</small></div>
      <div class='ve-flow-arrow'>↔</div>
      <div class='ve-flow-node'>⚡ Supabase / SQL<small>Almacenamiento persistente</small></div>
      <div class='ve-flow-arrow'>→</div>
      <div class='ve-flow-node'>📊 Dashboard<small>Relojes, Sankey, curva S y Excel</small></div>
    </div>""", unsafe_allow_html=True)
    st.markdown("**Publicación y mantenimiento:** el código se gestiona en GitHub y la aplicación se despliega en Streamlit Community Cloud. Las credenciales de Supabase se configuran mediante Streamlit Secrets; no se incluyen en el código fuente.")
    st.caption("R y RStudio no forman parte de las dependencias identificadas en esta versión de la aplicación.")


# ---- Extensión financiera José Luis · simulación separada de registros oficiales ----
import math as _math
CATALOGO_PRECIOS_JL = [{'familia': 'Madera',
  'material': 'Despuntes de madera maciza limpia',
  'destino': 'Fabricación de astillas, viruta, biomasa',
  'precio_publicado': None,
  'precio_cotizado': None,
  'fuente': 'Ecológica · recepción',
  'condiciones': 'Pino Oregón, pino o costaneras del presupuesto. Consultar precio en origen o planta, humedad, tamaño, '
                 'volumen mínimo y flete. Ver referencias históricas abajo.'},
 {'familia': 'Madera',
  'material': 'Retazos enteros aptos para reuso',
  'destino': 'Reventa de madera recuperada',
  'precio_publicado': None,
  'precio_cotizado': None,
  'fuente': 'Demotec · compra/venta',
  'condiciones': 'Solo piezas útiles, dimensiones y condición comprobadas. Separar del lote de despuntes destinado a '
                 'trituración.'},
 {'familia': 'Madera',
  'material': 'Viruta de madera limpia ya generada',
  'destino': 'Materia prima para pellet/biomasa',
  'precio_publicado': None,
  'precio_cotizado': None,
  'fuente': 'INFOR · sept. 2026',
  'condiciones': 'No es lo mismo que despuntes. Solo si el residuo real es viruta. Ver rango de precio en planta y '
                 'conversión ilustrativa abajo.'},
 {'familia': 'Madera',
  'material': 'Aserrín limpio ya generado',
  'destino': 'Materia prima para pellet/biomasa',
  'precio_publicado': None,
  'precio_cotizado': None,
  'fuente': 'INFOR · sept. 2026',
  'condiciones': 'Solo si el residuo es aserrín segregado y aceptado. Humedad cambia peso y valor unitario.'},
 {'familia': 'Acero',
  'material': 'Perfil delgado / Metalcon / Zincalum',
  'destino': 'Chatarra ferrosa liviana',
  'precio_publicado': 130.0,
  'precio_cotizado': None,
  'fuente': 'Reciclaje San Francisco',
  'condiciones': 'Categoría publicada: lata chatarra. Precio preliminar si el gestor clasifica estos recortes como lata; no '
                 'es oferta específica de Metalcon. Caso académico: $120/kg (2022).'},
 {'familia': 'Acero',
  'material': 'Fierro largo clasificado',
  'destino': 'Fundición de chatarra',
  'precio_publicado': 160.0,
  'precio_cotizado': None,
  'fuente': 'Reciclaje San Francisco',
  'condiciones': 'Solo para fierro largo aceptado en esa clasificación. Precio puesto en bodega. No sumar al lote de perfil '
                 'delgado.'},
 {'familia': 'Acero',
  'material': 'Fierro corto clasificado',
  'destino': 'Fundición de chatarra',
  'precio_publicado': 170.0,
  'precio_cotizado': None,
  'fuente': 'Reciclaje San Francisco',
  'condiciones': 'Solo para fierro corto aceptado en esa clasificación. Precio puesto en bodega.'},
 {'familia': 'Planchas / revest.',
  'material': 'OSB, MDF, HDF (incl. piso laminado)',
  'destino': 'Reciclaje de madera industrial / gestor',
  'precio_publicado': None,
  'precio_cotizado': None,
  'fuente': 'Arauco · planta Teno',
  'condiciones': 'Arauco usa madera reciclada en tableros; no confirma compra ni aceptación de estos recortes específicos. '
                 'No usar tarifa de madera limpia.'},
 {'familia': 'Planchas / revest.',
  'material': 'Panel SIP compuesto OSB/EPS',
  'destino': 'Separación o valorización especializada',
  'precio_publicado': None,
  'precio_cotizado': None,
  'fuente': 'Surpol · EPS segregado',
  'condiciones': 'Presupuesto: 45 paneles SIP. No se acredita recepción de SIP compuesto; consultar costo de separación y '
                 'aceptación de cada fracción.'},
 {'familia': 'Planchas / revest.',
  'material': 'Yeso-cartón (si se usó)',
  'destino': 'Recuperación de yeso en nuevas planchas',
  'precio_publicado': None,
  'precio_cotizado': None,
  'fuente': 'Volcán · memoria 2025',
  'condiciones': 'Itemizado alternativo. Volcán declara valorización de residuos de clientes; no tarifa de compra. Estudio '
                 '2022 documenta un costo de recepción.'},
 {'familia': 'Planchas / revest.',
  'material': 'Fibrocemento (si se usó)',
  'destino': 'Gestión especializada / fracción mineral',
  'precio_publicado': None,
  'precio_cotizado': None,
  'fuente': 'MMA · Greenrec RCD',
  'condiciones': 'Itemizado alternativo. Confirmar aceptación de este producto; no asumir que sea árido reciclable sin '
                 'evaluación.'},
 {'familia': 'Aislación',
  'material': 'EPS limpio / restos de EIFS',
  'destino': 'Reciclaje de poliestireno',
  'precio_publicado': None,
  'precio_cotizado': None,
  'fuente': 'Surpol · recepción EPS',
  'condiciones': 'Acepta restos de EPS de obra; consultar si es limpio, sin adhesivos ni mortero. No presume compra.'},
 {'familia': 'Aislación',
  'material': 'Lana mineral (si se usó)',
  'destino': 'Gestor especializado',
  'precio_publicado': None,
  'precio_cotizado': None,
  'fuente': 'Sin oferta confirmada',
  'condiciones': 'Itemizado alternativo; confirmar generación, recepción y costo; no se identificó un comprador con '
                 'precio.'},
 {'familia': 'Pétreos',
  'material': 'Hormigón endurecido / áridos',
  'destino': 'Trituración para árido reciclado',
  'precio_publicado': None,
  'precio_cotizado': None,
  'fuente': 'Río Claro · reciclaje',
  'condiciones': 'Proyecto: hormigón y base estabilizada. El precio del árido ya chancado no es el precio del residuo. '
                 'Consultar volumen mínimo y tarifa.'},
 {'familia': 'Pétreos',
  'material': 'Cerámicos quebrados (si se incluyen)',
  'destino': 'Gestor RCD / áridos, si acepta',
  'precio_publicado': None,
  'precio_cotizado': None,
  'fuente': 'MMA · Greenrec RCD',
  'condiciones': 'Fuera del alcance material de prueba de tres familias; incluir solo si se confirma ampliación y '
                 'aceptación.'},
 {'familia': 'Vidrio (condicional)',
  'material': 'Vidrio plano de construcción',
  'destino': 'Reciclaje de vidrio',
  'precio_publicado': None,
  'precio_cotizado': None,
  'fuente': 'Recyglass · valorización',
  'condiciones': 'Ventana termopanel en presupuesto; separar solo si realmente hay residuo y receptor admite vidrio '
                 'correspondiente.'},
 {'familia': 'PVC (condicional)',
  'material': 'Recortes de perfil PVC de ventanas',
  'destino': 'Reciclaje especializado',
  'precio_publicado': None,
  'precio_cotizado': None,
  'fuente': 'Sin oferta confirmada',
  'condiciones': 'No imputar valor al PVC de perfil ni tratarlo como PE/PET. Solo si hay recortes efectivamente generados.'},
 {'familia': 'Aluminio (condicional)',
  'material': 'Perfil de aluminio limpio',
  'destino': 'Fundición / reciclaje de aluminio',
  'precio_publicado': 1300.0,
  'precio_cotizado': None,
  'fuente': 'Remetaliza · lista compra',
  'condiciones': 'Solo si el itemizado alternativo de aluminio se ejecutó (presupuesto indica PVC). Remetaliza: $1.300/kg; '
                 'San Francisco: $2.000/kg. No contar unidad completa y fracciones.'},
 {'familia': 'Bustamante et al. (2022)',
  'material': 'Metalcon · Compra con transporte (2022)',
  'destino': '120',
  'precio_publicado': 120.0,
  'precio_cotizado': None,
  'fuente': '120',
  'condiciones': 'Caso habitacional en Concepción. Precio histórico específico de Metalcon; incluye transporte. No '
                 'actualizar por IPC sin contrastar mercado.'},
 {'familia': 'Compra Chatarra',
  'material': 'Acero · Chatarra general (21-08-2026)',
  'destino': '120',
  'precio_publicado': 120.0,
  'precio_cotizado': None,
  'fuente': '120',
  'condiciones': 'Precio referencial de compra para chatarra; no una cotización de este proyecto.'}]

def calcular_vfci(interno, externo, fijo_interno, fijo_compartido):
    subtotal_interno = sum(r["recuperada_kg"] * (r["compra_evitada_kg"] + r["disposicion_evitada_kg"] - r["costo_recuperacion_kg"]) for r in interno)
    vi = subtotal_interno - fijo_interno
    detalle_externo = []
    for r in externo:
        bruto = r["libre_kg"] * r["aceptacion"] * r["precio_kg"]
        variable = r["libre_kg"] * r["costo_variable_kg"]
        evitado = r["disposicion_kg"] * r["tarifa_evitada_kg"]
        neto = bruto - variable + evitado - r["fijo_externo"]
        detalle_externo.append({**r, "venta_clp": bruto, "costo_variable_clp": variable, "disposicion_evitada_clp": evitado, "beneficio_neto_clp": neto})
    ve = sum(r["beneficio_neto_clp"] for r in detalle_externo)
    return {"bruto_interno": subtotal_interno, "interno": vi, "externo": ve, "compartido": fijo_compartido, "integral": vi + ve - fijo_compartido, "detalle_externo": detalle_externo}


def escenario_desde_supabase():
    """Prepara una simulación a partir de movimientos documentados, sin modificar BD.

    No presume masas instaladas, tarifas ni aceptación no registradas.
    """
    base_i, base_e = [], []
    observaciones = []
    if not ok_movimientos:
        return base_i, base_e, ["No fue posible consultar movimientos_valorizacion."]
    if movimientos.empty:
        return base_i, base_e, ["No existen movimientos de valorización registrados."]
    validos = movimientos.loc[
        movimientos["estado"].eq("Verificado documentalmente") &
        movimientos["evidencia"].fillna("").astype(str).str.strip().ne("")
    ].copy()
    for _, r in validos.iterrows():
        kg = number(r.get("kg_recuperados"))
        generado = number(r.get("kg_generados"))
        if kg <= 0:
            observaciones.append(f"{r.get('material', 'Material')}: sin masa recuperada positiva; no se convirtió a CLP/kg.")
            continue
        material = str(r.get("material") or "Material sin nombre")
        tipo = str(r.get("tipo") or "")
        compra = number(r.get("compra_evitada_clp"))
        disposicion = number(r.get("disposicion_evitada_clp"))
        ingreso = number(r.get("ingreso_venta_clp"))
        costo = number(r.get("costo_recuperacion_clp"))
        if tipo == "Reutilización en obra":
            base_i.append({"Material":material,"Instalada kg":max(generado,kg),
                "Recuperada kg":kg,"Compra evitada $/kg":compra/kg,
                "Disposición evitada $/kg":disposicion/kg,"Recuperación $/kg":costo/kg})
        elif tipo in ("Reciclaje externo", "Venta"):
            base_e.append({"Material":material,"Destino":str(r.get("destino") or tipo),
                "Libre kg":kg,"Aceptación %":100.,"Precio $/kg":ingreso/kg,
                "Costo variable $/kg":costo/kg,"Disposición evitada kg":kg if disposicion else 0.,
                "Tarifa evitada $/kg":disposicion/kg,"Fijo externo $":0.})
            if tipo == "Reciclaje externo" and ingreso == 0:
                observaciones.append(f"{material}: reciclaje sin ingreso de venta acreditado; no se asignó precio de catálogo.")
        else:
            observaciones.append(f"{material}: tratamiento '{tipo}' sin ruta VFCI; se excluye.")
    observaciones.append("Las masas 'instaladas' del escenario importado son referencias provisionales basadas en masa generada; no representan masa realmente instalada. RMV requiere levantamiento específico.")
    observaciones.append("Se consideran costos de recuperación por movimiento. Revisar costos fijos y compartidos, no inferibles de estas tablas.")
    return base_i, base_e, observaciones


def _vfci_escenario():
    filas = db.table("vfci_escenarios").select("*").eq("codigo", "JL_20261218").limit(1).execute().data or []
    if not filas:
        raise ValueError("No existe el escenario financiero en Supabase.")
    return filas[0]


def _vfci_tabla(nombre, escenario_id):
    return pd.DataFrame(db.table(nombre).select("*").eq("escenario_id", escenario_id).order("id").execute().data or [])


def _vfci_guardar(nombre, original, editado, campos, escenario_id):
    if not st.session_state.get("admin", False):
        raise PermissionError("Debes iniciar sesión como administrador.")
    if len(editado) != len(original) or editado["id"].tolist() != original["id"].tolist():
        raise ValueError("No se permite añadir, eliminar ni cambiar identificadores desde este editor.")
    for _, fila in editado.iterrows():
        anterior = original.loc[original["id"] == fila["id"]].iloc[0]
        cambios = {}
        for campo in campos:
            actual = fila[campo]
            previo = anterior[campo]
            if pd.isna(actual): actual = None
            if pd.isna(previo): previo = None
            if actual != previo:
                cambios[campo] = actual.item() if hasattr(actual, "item") else actual
        if cambios:
            db.table(nombre).update(cambios).eq("id", int(fila["id"])).eq("escenario_id", escenario_id).execute()


def _vfci_refrescar():
    st.cache_data.clear()
    for clave in ("jl_ultimo_modelo", "jl_ultimo_vfci"):
        st.session_state.pop(clave, None)
    st.rerun()


def modelo_interactivo():
    st.subheader("📐 Modelo financiero circular integral · VFCI-VE")
    try:
        e = _vfci_escenario()
        d = _vfci_tabla("vfci_detalle_materiales", e["id"])
        r = db.table("vfci_resultados").select("*").eq("codigo", e["codigo"]).single().execute().data
    except Exception as exc:
        st.error(f"No se pudieron consultar los datos financieros: {exc}")
        return
    st.caption(f"Fecha de corte: {e['fecha_corte']} · Datos de Supabase")
    if st.button("🔄 Actualizar cálculos desde Supabase", key="vfci_refrescar"):
        _vfci_refrescar()
    with st.expander("Fórmulas y criterios de cálculo", expanded=True):
        st.latex(r"V_I=\sum_i q_i^R(p_i+d_i-c_i)-F_I")
        st.latex(r"V_E=\sum_j[q_j^E\eta_j P_j-q_j^E u_j+m_j^D d_j^E-F_j^E]")
        st.latex(r"VFCI\text{-}VE=V_I+V_E-F_C")
        st.latex(r"RMV=\frac{\text{kg recuperados}}{\text{kg instalados}}\times100")
    a,b,c,dcol = st.columns(4)
    a.metric("Interno bruto", money(r["interno_bruto"]))
    b.metric("Interno neto", money(r["interno_neto"]))
    c.metric("Externo neto", money(r["externo_neto"]))
    dcol.metric("VFCI-VE", money(r["vfci_clp"]))
    st.metric("Recuperación de materiales (RMV)", f"{number(r['rmv'])*100:.2f}%")
    st.markdown("#### Parámetros generales")
    campos_esc = ["masa_instalada_kg", "meta_recuperacion", "costo_fijo_interno_clp", "costo_fijo_compartido_clp"]
    etiquetas = {"masa_instalada_kg":"Masa instalada (kg)","meta_recuperacion":"Meta de recuperación (fracción 0–1)","costo_fijo_interno_clp":"Costo fijo interno (CLP)","costo_fijo_compartido_clp":"Costo fijo compartido (CLP)"}
    admin = st.session_state.get("admin", False)
    with st.form("vfci_form_parametros"):
        columnas = st.columns(2)
        valores = {}
        for i, campo in enumerate(campos_esc):
            valores[campo] = columnas[i%2].number_input(etiquetas[campo], value=float(e[campo] or 0), min_value=0.0, max_value=1.0 if campo=="meta_recuperacion" else None, disabled=not admin, key="v6_"+campo)
        enviar = st.form_submit_button("💾 Guardar parámetros VFCI-VE", disabled=not admin)
    if enviar:
        try:
            db.table("vfci_escenarios").update(valores).eq("id", e["id"]).execute()
            st.success("Parámetros guardados.")
            _vfci_refrescar()
        except Exception as exc: st.error(f"No se pudo guardar: {exc}")
    st.markdown("#### Materiales y rutas de valorización")
    st.caption("Los cambios en cantidades, precios y costos se guardan únicamente al presionar el botón de administración.")
    cols = ["id","modalidad","material","destino","masa_instalada_kg","masa_recuperada_kg","precio_compra_evitada_clp_kg","disposicion_evitada_clp_kg","costo_recuperacion_clp_kg","masa_libre_kg","tasa_aceptacion","precio_venta_clp_kg","costo_variable_externo_clp_kg","masa_disposicion_evitada_kg","tarifa_disposicion_evitada_clp_kg","costo_fijo_ruta_clp","compra_pagada_clp","donacion_clp","otros_aportes_clp"]
    original = d[cols].copy()
    editado = st.data_editor(original, hide_index=True, use_container_width=True, disabled=True if not admin else ["id","modalidad","material","destino"], num_rows="fixed", key="v6_editor_materiales")
    if st.button("💾 Guardar materiales y recalcular", disabled=not admin, key="v6_guardar_materiales"):
        try:
            numeros = [c for c in cols if c not in ("id","modalidad","material","destino")]
            for campo in numeros:
                editado[campo] = pd.to_numeric(editado[campo], errors="raise")
                if editado[campo].isna().any() or (editado[campo] < 0).any(): raise ValueError(f"Valores inválidos en {campo}")
            if (editado["tasa_aceptacion"] > 1).any(): raise ValueError("La tasa de aceptación debe estar entre 0 y 1.")
            _vfci_guardar("vfci_detalle_materiales", original, editado, numeros, e["id"])
            st.success("Materiales actualizados.")
            _vfci_refrescar()
        except Exception as exc: st.error(f"No se pudo guardar: {exc}")
    st.markdown("#### Desglose de valorización")
    interno = d[d["modalidad"] == "interna"].copy()
    externo = d[d["modalidad"] == "externa"].copy()
    if not interno.empty:
        interno["Beneficio CLP"] = interno["masa_recuperada_kg"].astype(float)*(interno["precio_compra_evitada_clp_kg"].astype(float)+interno["disposicion_evitada_clp_kg"].astype(float)-interno["costo_recuperacion_clp_kg"].astype(float))
        st.dataframe(interno[["material","masa_recuperada_kg","Beneficio CLP"]],hide_index=True,use_container_width=True)
        fig=go.Figure(go.Bar(x=interno["material"],y=interno["Beneficio CLP"],marker_color="#16876b",text=interno["Beneficio CLP"],texttemplate="$%{text:,.0f}",textposition="outside"))
        fig.update_layout(height=330,xaxis_tickangle=-30,margin=dict(b=90,t=30),yaxis_title="CLP")
        st.plotly_chart(fig,use_container_width=True)
    if not externo.empty:
        st.dataframe(externo[["material","destino","masa_libre_kg","tasa_aceptacion","precio_venta_clp_kg","costo_variable_externo_clp_kg","costo_fijo_ruta_clp"]],hide_index=True,use_container_width=True)
    if not admin: st.info("Para modificar y guardar estos datos, inicia sesión como administrador en el menú lateral.")
    if st.button("📈 Ver evaluación VAN", key="v6_ir_van"):
        st.session_state.pagina_actual="📈 Evaluación VAN"; st.rerun()


def evaluar_van():
    st.subheader("📈 Evaluación financiera · VAN")
    try:
        e=_vfci_escenario()
        r=db.table("vfci_resultados").select("*").eq("codigo",e["codigo"]).single().execute().data
        flujos=_vfci_tabla("vfci_flujos",e["id"])
    except Exception as exc:
        st.error(f"No se pudo consultar el VAN: {exc}"); return
    st.caption(f"Fecha de corte: {e['fecha_corte']} · Cálculo conectado a Supabase")
    a,b,c=st.columns(3)
    a.metric("VFCI-VE",money(r["vfci_clp"]))
    b.metric("VAN incremental",money(r["van_incremental_clp"]))
    c.metric("VAN con circularidad",money(r["van_circular_clp"]))
    st.latex(r"VAN_{inc}=\frac{VFCI\text{-}VE}{(1+k)^t}-I_0")
    st.latex(r"VAN_{circular}=VAN_{base}+VAN_{inc}")
    admin=st.session_state.get("admin",False)
    with st.form("v6_van_form"):
        c1,c2=st.columns(2)
        tasa=c1.number_input("Tasa de descuento anual (%)",min_value=0.0,max_value=100.0,value=float(e["tasa_descuento"])*100,disabled=not admin)
        periodo=c2.number_input("Período de percepción del beneficio (años)",min_value=0.0,max_value=100.0,value=float(e["periodo_beneficio"]),disabled=not admin)
        inversion=c1.number_input("Inversión adicional inicial (CLP)",min_value=0.0,value=float(e["inversion_adicional_clp"]),disabled=not admin)
        base=c2.number_input("VAN base (CLP)",value=float(e["van_base_clp"]),disabled=not admin)
        enviar=st.form_submit_button("💾 Guardar parámetros VAN",disabled=not admin)
    if enviar:
        try:
            db.table("vfci_escenarios").update({"tasa_descuento":tasa/100,"periodo_beneficio":periodo,"inversion_adicional_clp":inversion,"van_base_clp":base}).eq("id",e["id"]).execute()
            st.success("Parámetros VAN guardados.");_vfci_refrescar()
        except Exception as exc: st.error(f"No se pudo guardar: {exc}")
    st.markdown("#### Sensibilidad a la tasa de descuento")
    vfci=number(r["vfci_clp"]); actual=number(r["tasa_descuento"])
    tasas=sorted(set([0,.025,.05,.075,.10,.125,.15,.20,actual]))
    valores=[vfci/(1+t)**float(e["periodo_beneficio"])-number(e["inversion_adicional_clp"]) for t in tasas]
    fig=go.Figure()
    fig.add_trace(go.Scatter(x=[t*100 for t in tasas],y=valores,mode="lines+markers",name="VAN incremental",line=dict(color="#1763a1",width=3),hovertemplate="Tasa: %{x:.2f}%<br>VAN: $%{y:,.0f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=[actual*100],y=[number(r["van_incremental_clp"])],mode="markers",name="Tasa vigente",marker=dict(color="#16876b",size=13)))
    fig.update_layout(height=370,xaxis_title="Tasa de descuento (%)",yaxis_title="VAN (CLP)",margin=dict(t=35,b=55),hovermode="x unified")
    st.plotly_chart(fig,use_container_width=True)
    st.dataframe(pd.DataFrame({"Tasa (%)":[t*100 for t in tasas],"VAN incremental (CLP)":valores}),hide_index=True,use_container_width=True)
    st.markdown("#### Flujos financieros registrados")
    st.caption("Los flujos se conservan como registros independientes. La vista actual calcula el VAN a partir del VFCI-VE y del período seleccionado; no suma estos flujos al VAN para evitar duplicidades.")
    if flujos.empty:
        st.info("No hay flujos adicionales registrados.")
    else:
        st.dataframe(flujos,hide_index=True,use_container_width=True)
    if not admin: st.info("Para modificar los parámetros del VAN, inicia sesión como administrador.")


def matriz_precios():
    st.subheader("🏷️ Precios de valorización de residuos")
    try:
        df=pd.DataFrame(db.table("vfci_precios_residuos").select("*").order("fila_origen").execute().data or [])
    except Exception as exc:
        st.error(f"No se pudieron consultar los precios: {exc}");return
    if df.empty:
        st.info("No existen precios registrados.");return
    admin=st.session_state.get("admin",False)
    editables=["cotizacion_efectiva_clp_kg","evidencia","fuente","condiciones"]
    mostrar=["id","familia","material","destino","precio_publicado_clp_kg"]+editables
    original=df[mostrar].copy()
    modificado=st.data_editor(original,hide_index=True,use_container_width=True,num_rows="fixed",disabled=True if not admin else [c for c in mostrar if c not in editables],key="v6_precios_editor")
    if st.button("💾 Guardar precios",disabled=not admin,key="v6_precios_guardar"):
        try:
            for _,fila in modificado.iterrows():
                anterior=original[original["id"]==fila["id"]].iloc[0]
                cambios={}
                for campo in editables:
                    v=fila[campo];prev=anterior[campo]
                    v=None if pd.isna(v) else v
                    prev=None if pd.isna(prev) else prev
                    if v!=prev: cambios[campo]=v.item() if hasattr(v,"item") else v
                if cambios:db.table("vfci_precios_residuos").update(cambios).eq("id",int(fila["id"])).execute()
            st.success("Precios guardados.");_vfci_refrescar()
        except Exception as exc:st.error(f"No se pudieron guardar los precios: {exc}")
    if not admin:st.info("Acceso de consulta. La edición requiere iniciar sesión como administrador.")

if pagina == "📐 Modelo VFCI-VE":
    modelo_interactivo()
if pagina == "📈 Evaluación VAN":
    evaluar_van()
if pagina == "🏷️ Precios de residuos":
    matriz_precios()

st.divider()
st.caption("Vivienda Esperanza · Tablero de gestión y evaluación económica circular · Identidad institucional sujeta a autorización.")
