"""
Legal AI SaaS – Main Streamlit Application
AI-powered legal document analysis for Dutch lawyers
Manual Tikkie payment system with admin approval
"""

import os
import json
import io
import logging
import streamlit as st
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from auth import register_user, login_user, get_user_profile
from database import (
    create_pending_payment,
    get_pending_payment,
    get_user_pending_payments,
    get_all_pending_payments,
    get_pending_payments_by_status,
    approve_pending_payment,
    reject_pending_payment,
    update_payment_analysis_results,
    is_payment_approved,
    get_payment_stats,
    get_user_payment_history,
)
from payments import (
    get_tikkie_link,
    get_payment_amount,
    verify_admin_password,
)
from rag_engine import (
    save_pdf_temporarily,
    load_pdf_from_path,
    cleanup_pdf,
    build_vector_store,
    analyse_samenvatting,
    analyse_risico,
    analyse_termijnen,
    PaymentNotApprovedError,
)

# ══════════════════════════════════════════════════════════════════════════
# Page Configuration
# ══════════════════════════════════════════════════════════════════════════

st.set_page_config(
    page_title="JuridischAI – Juridische Document Analyse",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ══════════════════════════════════════════════════════════════════════════
# Custom Theme / CSS
# ══════════════════════════════════════════════════════════════════════════

st.markdown("""
<style>
    /* ── Global Theme ─────────────────────────────────────────────── */
    .stApp {
        background: linear-gradient(135deg, #0a1628 0%, #121e36 50%, #0d1a2e 100%);
        color: #e0e6ed;
    }
    
    /* ── Sidebar ──────────────────────────────────────────────────── */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0e1a30 0%, #162240 100%);
        border-right: 1px solid #1e3a5f;
    }
    section[data-testid="stSidebar"] .stMarkdown {
        color: #c8d6e5;
    }
    
    /* ── Cards ────────────────────────────────────────────────────── */
    .legal-card {
        background: linear-gradient(135deg, #162240 0%, #1a2d4d 100%);
        border: 1px solid #1e3a5f;
        border-radius: 12px;
        padding: 24px;
        margin: 12px 0;
        box-shadow: 0 4px 20px rgba(0,0,0,0.3);
    }
    .legal-card h3 { color: #4fc3f7; margin-top: 0; }
    .legal-card p  { color: #b0bec5; }
    
    /* ── Payment Box ─────────────────────────────────────────────── */
    .tikkie-payment-box {
        background: linear-gradient(135deg, #1a2d4d 0%, #1e3a5f 100%);
        border: 2px solid #4fc3f7;
        border-radius: 16px;
        padding: 32px;
        text-align: center;
        margin: 20px 0;
    }
    .tikkie-payment-box h3 {
        color: #4fc3f7;
        font-size: 1.4rem;
        margin-bottom: 16px;
    }
    .tikkie-amount {
        font-size: 2.8rem;
        font-weight: 700;
        color: #4fc3f7;
        margin: 12px 0;
    }
    .tikkie-link-box {
        background: #0d1a2e;
        border: 1px solid #2196f3;
        border-radius: 8px;
        padding: 12px 20px;
        margin: 16px 0;
        word-break: break-all;
    }
    .tikkie-link-box a {
        color: #81d4fa;
        font-size: 1.1rem;
        text-decoration: none;
        font-weight: 600;
    }
    .tikkie-link-box a:hover {
        color: #4fc3f7;
        text-decoration: underline;
    }
    
    /* ── Status Badges ────────────────────────────────────────────── */
    .badge-active, .badge-approved {
        display: inline-block;
        background: #1b5e20;
        color: #a5d6a7;
        padding: 4px 14px;
        border-radius: 20px;
        font-size: 0.85rem;
        font-weight: 600;
    }
    .badge-inactive, .badge-rejected {
        display: inline-block;
        background: #b71c1c;
        color: #ef9a9a;
        padding: 4px 14px;
        border-radius: 20px;
        font-size: 0.85rem;
        font-weight: 600;
    }
    .badge-pending {
        display: inline-block;
        background: #e65100;
        color: #ffcc80;
        padding: 4px 14px;
        border-radius: 20px;
        font-size: 0.85rem;
        font-weight: 600;
    }
    
    /* ── Header ───────────────────────────────────────────────────── */
    .main-header {
        text-align: center;
        padding: 20px 0 10px;
    }
    .main-header h1 {
        font-size: 2.4rem;
        background: linear-gradient(90deg, #4fc3f7, #81d4fa, #b3e5fc);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 4px;
    }
    .main-header .subtitle {
        color: #78909c;
        font-size: 1.1rem;
    }
    
    /* ── Analysis result box ──────────────────────────────────────── */
    .analysis-box {
        background: #0d1a2e;
        border-left: 4px solid #4fc3f7;
        border-radius: 8px;
        padding: 20px;
        margin: 16px 0;
        color: #cfd8dc;
        line-height: 1.7;
    }
    
    /* ── GDPR Banner ──────────────────────────────────────────────── */
    .gdpr-banner {
        background: #1a2d1a;
        border: 1px solid #2e7d32;
        border-radius: 8px;
        padding: 12px 20px;
        color: #a5d6a7;
        font-size: 0.9rem;
        text-align: center;
        margin: 8px 0;
    }
    
    /* ── Waiting Banner ───────────────────────────────────────────── */
    .waiting-banner {
        background: linear-gradient(135deg, #1a2a1a 0%, #1a2d1a 100%);
        border: 1px solid #ff9800;
        border-radius: 12px;
        padding: 24px;
        text-align: center;
        margin: 20px 0;
    }
    .waiting-banner h3 {
        color: #ffb74d;
        margin-bottom: 8px;
    }
    .waiting-banner p {
        color: #b0bec5;
    }
    
    /* ── Admin Panel ──────────────────────────────────────────────── */
    .admin-card {
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
        border: 1px solid #e65100;
        border-radius: 12px;
        padding: 20px;
        margin: 10px 0;
    }
    .admin-stat {
        background: #162240;
        border: 1px solid #1e3a5f;
        border-radius: 8px;
        padding: 16px;
        text-align: center;
    }
    .admin-stat h2 {
        color: #4fc3f7;
        font-size: 2rem;
        margin: 0;
    }
    .admin-stat p {
        color: #78909c;
        margin: 4px 0 0;
        font-size: 0.9rem;
    }
    
    /* ── Buttons ──────────────────────────────────────────────────── */
    .stButton > button {
        border-radius: 8px;
        font-weight: 600;
        transition: all 0.2s;
    }
    
    /* ── Hide Streamlit branding ──────────────────────────────────── */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
    
    /* ── Input fields ─────────────────────────────────────────────── */
    .stTextInput input, .stSelectbox select {
        background-color: #162240 !important;
        color: #e0e6ed !important;
        border: 1px solid #1e3a5f !important;
        border-radius: 8px !important;
    }
</style>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════
# Session State Initialisation
# ══════════════════════════════════════════════════════════════════════════

def init_session():
    defaults = {
        "logged_in": False,
        "user_id": None,
        "user_email": None,
        "user_name": None,
        "page": "login",
        "admin_logged_in": False,
        "current_payment_id": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_session()


# ══════════════════════════════════════════════════════════════════════════
# QR Code generation helper
# ══════════════════════════════════════════════════════════════════════════

def generate_qr_code(url: str) -> bytes:
    """Generate a QR code image for the given URL. Returns PNG bytes."""
    try:
        import qrcode
        from io import BytesIO
        qr = qrcode.QRCode(version=1, box_size=8, border=2)
        qr.add_data(url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#4fc3f7", back_color="#0d1a2e")
        buf = BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except ImportError:
        logger.warning("qrcode library not installed; QR code generation skipped.")
        return b""


# ══════════════════════════════════════════════════════════════════════════
# Page: Login / Register
# ══════════════════════════════════════════════════════════════════════════

def page_auth():
    st.markdown("""
    <div class="main-header">
        <h1>⚖️ JuridischAI</h1>
        <p class="subtitle">AI-gestuurde juridische document analyse voor advocaten</p>
    </div>
    """, unsafe_allow_html=True)

    tab_login, tab_register = st.tabs(["🔑 Inloggen", "📝 Registreren"])

    with tab_login:
        with st.form("login_form"):
            st.subheader("Inloggen")
            email = st.text_input("E-mailadres", placeholder="advocaat@kantoor.nl")
            password = st.text_input("Wachtwoord", type="password")
            submitted = st.form_submit_button("Inloggen", use_container_width=True)
            if submitted:
                result = login_user(email, password)
                if result["success"]:
                    user = result["user"]
                    st.session_state.logged_in = True
                    st.session_state.user_id = user["id"]
                    st.session_state.user_email = user["email"]
                    st.session_state.user_name = user.get("full_name", "")
                    st.session_state.page = "upload"
                    st.rerun()
                else:
                    st.error(result["message"])

    with tab_register:
        with st.form("register_form"):
            st.subheader("Account Aanmaken")
            name = st.text_input("Volledige naam", placeholder="mr. J. de Vries")
            reg_email = st.text_input("E-mailadres", placeholder="advocaat@kantoor.nl", key="reg_email")
            reg_pw = st.text_input("Wachtwoord (min. 8 tekens)", type="password", key="reg_pw")
            reg_pw2 = st.text_input("Bevestig wachtwoord", type="password", key="reg_pw2")
            submitted = st.form_submit_button("Registreren", use_container_width=True)
            if submitted:
                if reg_pw != reg_pw2:
                    st.error("Wachtwoorden komen niet overeen.")
                else:
                    result = register_user(reg_email, reg_pw, name)
                    if result["success"]:
                        st.success(result["message"] + " U kunt nu inloggen.")
                    else:
                        st.error(result["message"])


# ══════════════════════════════════════════════════════════════════════════
# Page: Upload & Payment
# ══════════════════════════════════════════════════════════════════════════

def page_upload():
    st.markdown("""
    <div class="main-header">
        <h1>📑 Document Uploaden</h1>
        <p class="subtitle">Upload uw juridisch document voor AI-gestuurde analyse</p>
    </div>
    """, unsafe_allow_html=True)

    # GDPR notice
    st.markdown("""
    <div class="gdpr-banner">
        🔒 <strong>Wij bewaren uw documenten niet permanent.</strong>
        Bestanden worden na analyse verwijderd. Volledig AVG/GDPR-compliant.
    </div>
    """, unsafe_allow_html=True)

    # File Upload
    uploaded_file = st.file_uploader(
        "Upload een PDF-document",
        type=["pdf"],
        help="Ondersteund formaat: PDF. Maximaal 200 MB.",
    )

    if uploaded_file:
        st.success(f"📄 Bestand geselecteerd: **{uploaded_file.name}**")

        # Show Tikkie payment information
        tikkie_link = get_tikkie_link()
        amount = get_payment_amount()

        st.markdown(f"""
        <div class="tikkie-payment-box">
            <h3>💰 Analyse Kosten</h3>
            <div class="tikkie-amount">€{amount:.2f}</div>
            <p style="color:#b0bec5; font-size:1rem; margin-bottom:16px;">
                Betaal via de onderstaande Tikkie-link of QR-code.
            </p>
            <div class="tikkie-link-box">
                <a href="{tikkie_link}" target="_blank">🔗 {tikkie_link}</a>
            </div>
        </div>
        """, unsafe_allow_html=True)

        # QR Code
        qr_bytes = generate_qr_code(tikkie_link)
        if qr_bytes:
            col_qr1, col_qr2, col_qr3 = st.columns([1, 1, 1])
            with col_qr2:
                st.image(qr_bytes, caption="Tikkie QR Code", width=220)

        st.markdown("---")

        # "I Have Paid" button
        if st.button("✅ Ik heb betaald", use_container_width=True, type="primary"):
            with st.spinner("Bezig met opslaan..."):
                try:
                    # Save the PDF temporarily (NOT processing yet)
                    file_path = save_pdf_temporarily(uploaded_file, uploaded_file.name)

                    # Create pending payment record
                    payment_id = create_pending_payment(
                        user_id=st.session_state.user_id,
                        document_name=uploaded_file.name,
                        document_path=file_path,
                        tikkie_link=tikkie_link,
                    )

                    st.session_state.current_payment_id = payment_id
                    logger.info(f"Payment request created: id={payment_id}, user={st.session_state.user_id}")
                    st.session_state.page = "waiting"
                    st.rerun()
                except Exception as e:
                    st.error(f"❌ Fout: {str(e)}")

        st.markdown("""
        <div style="text-align:center; color:#546e7a; margin-top:16px; font-size:0.9rem;">
            ⚠️ Klik op de knop na betaling. Uw betaling wordt door de beheerder geverifieerd.
        </div>
        """, unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════
# Page: Waiting for Approval
# ══════════════════════════════════════════════════════════════════════════

def page_waiting():
    payment_id = st.session_state.get("current_payment_id")

    st.markdown("""
    <div class="main-header">
        <h1>⏳ Wachten op betalingsgoedkeuring</h1>
        <p class="subtitle">Betaling in behandeling</p>
    </div>
    """, unsafe_allow_html=True)

    if not payment_id:
        st.warning("Geen betaling gevonden. Upload een nieuw document.")
        if st.button("📑 Nieuw Document Uploaden"):
            st.session_state.page = "upload"
            st.rerun()
        return

    # Check current status
    payment = get_pending_payment(payment_id)
    if not payment:
        st.error("Betaling niet gevonden.")
        return

    status = payment["payment_status"]

    if status == "approved":
        # Payment approved! Run analysis
        st.balloons()
        st.success("✅ Betaling goedgekeurd! Analyse wordt gestart...")
        _run_approved_analysis(payment)
        return

    elif status == "rejected":
        st.error("❌ Betaling afgewezen. Probeer het opnieuw.")
        if st.button("📑 Nieuw Document Uploaden"):
            st.session_state.page = "upload"
            st.rerun()
        return

    # Status is "pending"
    st.markdown(f"""
    <div class="waiting-banner">
        <h3>⏳ Uw betaling wordt gecontroleerd...</h3>
        <p>De analyse start automatisch na goedkeuring van uw betaling.</p>
        <p style="color:#546e7a; font-size:0.85rem; margin-top:8px;">
            📄 Document: <strong>{payment['document_name']}</strong><br>
            🕐 Ingediend: {payment['created_at']}<br>
            💳 Status: <span class="badge-pending">⏳ In behandeling</span>
        </p>
    </div>
    """, unsafe_allow_html=True)

    col1, col2 = st.columns(2)
    with col1:
        if st.button("🔄 Status vernieuwen", use_container_width=True):
            st.rerun()
    with col2:
        if st.button("📑 Nieuw document uploaden", use_container_width=True):
            st.session_state.page = "upload"
            st.rerun()

    # Auto-refresh every 10 seconds
    st.markdown("""
    <script>
        setTimeout(function(){ window.location.reload(); }, 10000);
    </script>
    """, unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════
# Run Analysis (after admin approval)
# ══════════════════════════════════════════════════════════════════════════

def _run_approved_analysis(payment: dict):
    """Run the full AI analysis after payment has been approved."""
    payment_id = payment["id"]
    doc_path = payment["document_path"]

    # Check if results are already stored
    if payment.get("analysis_results"):
        try:
            results = json.loads(payment["analysis_results"])
            _display_analysis_results(results, payment["document_name"])
            return
        except json.JSONDecodeError:
            pass

    # SECURITY: Double-check payment is approved
    if not is_payment_approved(payment_id):
        logger.warning(f"BLOCKED: Analysis attempted for unapproved payment {payment_id}")
        st.error("❌ Betaling is nog niet goedgekeurd. Analyse geblokkeerd.")
        return

    st.markdown("---")
    st.markdown("### 🧠 AI Analyse wordt uitgevoerd...")

    results = {}

    try:
        # Load PDF
        with st.spinner("📖 Document wordt geladen..."):
            text = load_pdf_from_path(doc_path)
            st.info(f"✅ {len(text):,} tekens geëxtraheerd uit het document.")

        # Build vector store
        with st.spinner("🧠 Vectordatabase wordt opgebouwd..."):
            vs = build_vector_store(text)

        # Run all three analyses
        with st.spinner("📋 Samenvatting wordt gegenereerd..."):
            results["samenvatting"] = analyse_samenvatting(vs, payment_approved=True)

        with st.spinner("⚠️ Risico-analyse wordt uitgevoerd..."):
            results["risico"] = analyse_risico(vs, payment_approved=True)

        with st.spinner("📅 Termijnen worden gecontroleerd..."):
            results["termijnen"] = analyse_termijnen(vs, payment_approved=True)

        # Store results in database
        update_payment_analysis_results(payment_id, json.dumps(results, ensure_ascii=False))

        # Cleanup the PDF (GDPR)
        cleanup_pdf(doc_path)

        logger.info(f"Analysis completed for payment {payment_id}")

    except PaymentNotApprovedError as e:
        st.error(f"🔒 {str(e)}")
        logger.error(f"PaymentNotApprovedError for payment {payment_id}: {e}")
        return
    except Exception as e:
        st.error(f"❌ Fout bij analyse: {str(e)}")
        logger.error(f"Analysis error for payment {payment_id}: {e}")
        return

    _display_analysis_results(results, payment["document_name"])


def _display_analysis_results(results: dict, doc_name: str):
    """Display the analysis results in tabs."""
    st.markdown(f"### ✅ Analyse Resultaten – {doc_name}")

    tab_summary, tab_risk, tab_deadline = st.tabs([
        "📋 Samenvatting",
        "⚠️ Risico-analyse",
        "📅 Termijn Controle",
    ])

    with tab_summary:
        st.markdown("### 📋 Juridische Samenvatting")
        text = results.get("samenvatting", "Niet beschikbaar.")
        st.markdown(f'<div class="analysis-box">{text}</div>', unsafe_allow_html=True)

    with tab_risk:
        st.markdown("### ⚠️ Risico-analyse")
        text = results.get("risico", "Niet beschikbaar.")
        st.markdown(f'<div class="analysis-box">{text}</div>', unsafe_allow_html=True)

    with tab_deadline:
        st.markdown("### 📅 Termijn Controle")
        text = results.get("termijnen", "Niet beschikbaar.")
        st.markdown(f'<div class="analysis-box">{text}</div>', unsafe_allow_html=True)

    st.markdown("---")
    if st.button("📑 Nieuw Document Analyseren", use_container_width=True):
        st.session_state.current_payment_id = None
        st.session_state.page = "upload"
        st.rerun()


# ══════════════════════════════════════════════════════════════════════════
# Page: User Profile & Payment History
# ══════════════════════════════════════════════════════════════════════════

def page_profile():
    st.markdown("""
    <div class="main-header">
        <h1>👤 Mijn Profiel</h1>
    </div>
    """, unsafe_allow_html=True)

    profile = get_user_profile(st.session_state.user_id)
    if not profile:
        st.error("Profiel niet gevonden.")
        return

    st.markdown('<div class="legal-card">', unsafe_allow_html=True)
    st.markdown("#### 👤 Account Informatie")
    st.write(f"**Naam:** {profile.get('full_name', '-')}")
    st.write(f"**E-mail:** {profile['email']}")
    st.write(f"**Aangemaakt:** {profile.get('created_at', '-')}")
    st.markdown('</div>', unsafe_allow_html=True)

    # Payment History
    st.markdown("---")
    st.markdown("#### 📜 Betalingsgeschiedenis")
    history = get_user_payment_history(st.session_state.user_id)
    if history:
        for p in history:
            status_map = {
                "pending": '<span class="badge-pending">⏳ In behandeling</span>',
                "approved": '<span class="badge-approved">✅ Goedgekeurd</span>',
                "rejected": '<span class="badge-rejected">❌ Afgewezen</span>',
            }
            status_html = status_map.get(p["payment_status"], p["payment_status"])
            col1, col2, col3, col4 = st.columns([3, 2, 2, 2])
            with col1:
                st.write(f"📄 {p['document_name']}")
            with col2:
                st.write(f"€{get_payment_amount():.2f}")
            with col3:
                st.markdown(status_html, unsafe_allow_html=True)
            with col4:
                st.write(f"🕐 {p['created_at']}")

            # If approved and has results, allow viewing
            if p["payment_status"] == "approved":
                payment_detail = get_pending_payment(p["id"])
                if payment_detail and payment_detail.get("analysis_results"):
                    with st.expander(f"📊 Resultaten bekijken – {p['document_name']}"):
                        try:
                            results = json.loads(payment_detail["analysis_results"])
                            _display_analysis_results(results, p["document_name"])
                        except json.JSONDecodeError:
                            st.warning("Resultaten konden niet worden geladen.")
            st.markdown("---")
    else:
        st.info("Nog geen betalingen.")


# ══════════════════════════════════════════════════════════════════════════
# Admin Panel (Password Protected)
# ══════════════════════════════════════════════════════════════════════════

def page_admin():
    st.markdown("""
    <div class="main-header">
        <h1>🔐 Beheerderspaneel</h1>
        <p class="subtitle">Betalingsgoedkeuring en beheer</p>
    </div>
    """, unsafe_allow_html=True)

    # Admin Login
    if not st.session_state.get("admin_logged_in"):
        with st.form("admin_login"):
            st.subheader("🔑 Beheerder Inloggen")
            admin_pw = st.text_input("Beheerderswachtwoord", type="password")
            submitted = st.form_submit_button("Inloggen", use_container_width=True)
            if submitted:
                if verify_admin_password(admin_pw):
                    st.session_state.admin_logged_in = True
                    st.rerun()
                else:
                    st.error("❌ Onjuist wachtwoord")
        return

    # Admin is logged in
    st.markdown("---")

    # Analytics / Stats
    stats = get_payment_stats()
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f"""
        <div class="admin-stat">
            <h2>{stats['total']}</h2>
            <p>Totaal</p>
        </div>
        """, unsafe_allow_html=True)
    with col2:
        st.markdown(f"""
        <div class="admin-stat">
            <h2>{stats['pending']}</h2>
            <p>⏳ In behandeling</p>
        </div>
        """, unsafe_allow_html=True)
    with col3:
        st.markdown(f"""
        <div class="admin-stat">
            <h2>{stats['approved']}</h2>
            <p>✅ Goedgekeurd</p>
        </div>
        """, unsafe_allow_html=True)
    with col4:
        st.markdown(f"""
        <div class="admin-stat">
            <h2>{stats['rejected']}</h2>
            <p>❌ Afgewezen</p>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")

    # Filter tabs
    tab_pending, tab_all = st.tabs(["⏳ Wachtende betalingen", "📋 Alle betalingen"])

    with tab_pending:
        pending = get_pending_payments_by_status("pending")
        if not pending:
            st.info("✅ Geen openstaande betalingen.")
        else:
            for p in pending:
                with st.container():
                    st.markdown(f"""
                    <div class="admin-card">
                        <strong>📄 {p['document_name']}</strong><br>
                        👤 {p['user_email']} ({p.get('user_name', '')})<br>
                        🕐 {p['created_at']}<br>
                        🔗 <a href="{p.get('tikkie_link', '#')}" target="_blank" style="color:#81d4fa;">Tikkie Link</a>
                    </div>
                    """, unsafe_allow_html=True)

                    col_a, col_b = st.columns(2)
                    with col_a:
                        if st.button(f"✅ Goedkeuren", key=f"approve_{p['id']}", use_container_width=True, type="primary"):
                            if approve_pending_payment(p["id"], "admin"):
                                st.success(f"✅ Betaling goedgekeurd: {p['document_name']}")
                                logger.info(f"Admin approved payment {p['id']}")
                                st.rerun()
                            else:
                                st.error("Goedkeuring mislukt.")
                    with col_b:
                        if st.button(f"❌ Afwijzen", key=f"reject_{p['id']}", use_container_width=True):
                            if reject_pending_payment(p["id"], "admin"):
                                st.warning(f"❌ Betaling afgewezen: {p['document_name']}")
                                logger.info(f"Admin rejected payment {p['id']}")
                                st.rerun()
                            else:
                                st.error("Afwijzing mislukt.")
                    st.markdown("---")

    with tab_all:
        all_payments = get_all_pending_payments()
        if not all_payments:
            st.info("Nog geen betalingen.")
        else:
            for p in all_payments:
                status_map = {
                    "pending": '<span class="badge-pending">⏳ In behandeling</span>',
                    "approved": '<span class="badge-approved">✅ Goedgekeurd</span>',
                    "rejected": '<span class="badge-rejected">❌ Afgewezen</span>',
                }
                status_html = status_map.get(p["payment_status"], p["payment_status"])

                st.markdown(f"""
                <div class="admin-card" style="border-color:#1e3a5f;">
                    <strong>📄 {p['document_name']}</strong> | 
                    👤 {p['user_email']} | 
                    🕐 {p['created_at']} | 
                    {status_html}
                    {"<br>✅ Goedgekeurd door: " + str(p.get('approved_by_admin', '')) + " | " + str(p.get('approved_at', '')) if p['payment_status'] != 'pending' else ''}
                </div>
                """, unsafe_allow_html=True)

    st.markdown("---")
    if st.button("🚪 Beheerder uitloggen", use_container_width=True):
        st.session_state.admin_logged_in = False
        st.rerun()


# ══════════════════════════════════════════════════════════════════════════
# Sidebar Navigation
# ══════════════════════════════════════════════════════════════════════════

def sidebar():
    with st.sidebar:
        st.markdown("## ⚖️ JuridischAI")
        st.markdown("---")

        if st.session_state.logged_in:
            st.markdown(f"👤 **{st.session_state.user_name or st.session_state.user_email}**")
            st.markdown("---")

            if st.button("📑 Document Uploaden", use_container_width=True):
                st.session_state.page = "upload"
                st.rerun()

            # Show link to current waiting payment if exists
            current_pid = st.session_state.get("current_payment_id")
            if current_pid:
                payment = get_pending_payment(current_pid)
                if payment and payment["payment_status"] == "pending":
                    if st.button("⏳ Wachtende Betaling", use_container_width=True):
                        st.session_state.page = "waiting"
                        st.rerun()
                elif payment and payment["payment_status"] == "approved":
                    if st.button("✅ Resultaten Bekijken", use_container_width=True):
                        st.session_state.page = "waiting"
                        st.rerun()

            if st.button("👤 Mijn Profiel", use_container_width=True):
                st.session_state.page = "profile"
                st.rerun()

            st.markdown("---")

            if st.button("🚪 Uitloggen", use_container_width=True):
                for key in list(st.session_state.keys()):
                    del st.session_state[key]
                st.rerun()

        else:
            st.info("Log in om te beginnen.")

        # Admin panel access (always visible at the bottom)
        st.markdown("---")
        st.markdown("---")
        if st.button("🔐 Admin Panel", use_container_width=True):
            st.session_state.page = "admin"
            st.rerun()

        st.markdown("""
        <div style="font-size:0.75rem; color:#546e7a; text-align:center; margin-top:12px;">
            <p>JuridischAI v2.0</p>
            <p>🔒 AVG/GDPR-compliant</p>
            <p>💰 Tikkie Payment System</p>
            <p>© 2026 JuridischAI</p>
        </div>
        """, unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════
# Main Router
# ══════════════════════════════════════════════════════════════════════════

def main():
    sidebar()

    if st.session_state.page == "admin":
        page_admin()
    elif not st.session_state.logged_in:
        page_auth()
    elif st.session_state.page == "upload":
        page_upload()
    elif st.session_state.page == "waiting":
        page_waiting()
    elif st.session_state.page == "profile":
        page_profile()
    else:
        page_upload()


if __name__ == "__main__":
    main()
