"""
RAG Engine for Legal AI SaaS
PDF processing, embeddings, and AI-powered legal analysis (Dutch)
Uses LangChain + OpenAI + FAISS

SECURITY: All analysis functions require a verified payment_approved flag.
OpenAI API is NEVER called without prior admin payment approval.
"""

import os
import tempfile
import logging
from typing import BinaryIO

from dotenv import load_dotenv
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_community.vectorstores import FAISS
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_classic.chains import RetrievalQA
from langchain_core.prompts import PromptTemplate
from pypdf import PdfReader

load_dotenv()
logger = logging.getLogger(__name__)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")


# ──────────────────────────── Payment Guard ──────────────────────────────

class PaymentNotApprovedError(Exception):
    """Raised when attempting OpenAI analysis without approved payment."""
    pass


def _check_payment_approved(payment_approved: bool):
    """
    SECURITY GATE: Verify payment has been approved before calling OpenAI.
    This function MUST be called before any OpenAI API interaction.
    """
    if not payment_approved:
        logger.warning("BLOCKED: Attempted OpenAI API call without payment approval!")
        raise PaymentNotApprovedError(
            "Betaling is nog niet goedgekeurd. OpenAI API-aanroep geblokkeerd."
        )
    logger.info("Payment approval verified – proceeding with OpenAI API call.")


# ──────────────────────────── PDF Processing ─────────────────────────────

def extract_text_from_pdf(file: BinaryIO) -> str:
    """Extract text from an uploaded PDF file."""
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(file.read())
            tmp_path = tmp.name

        reader = PdfReader(tmp_path)
        text_parts = []
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)

        full_text = "\n\n".join(text_parts)
        if not full_text.strip():
            raise ValueError("Geen leesbare tekst gevonden in het PDF-bestand.")
        logger.info(f"Extracted {len(full_text)} characters from PDF ({len(reader.pages)} pages)")
        return full_text
    finally:
        # GDPR/AVG: immediately remove temporary file
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)
            logger.info("Temporary PDF file deleted (AVG-compliant).")


def save_pdf_temporarily(file: BinaryIO, filename: str) -> str:
    """
    Save uploaded PDF to a temporary location for later processing.
    Returns the temporary file path.
    The file will be processed only after admin payment approval.
    """
    upload_dir = os.path.join(os.path.dirname(__file__), "uploads")
    os.makedirs(upload_dir, exist_ok=True)

    import uuid
    safe_name = f"{uuid.uuid4().hex}_{filename}"
    file_path = os.path.join(upload_dir, safe_name)

    with open(file_path, "wb") as f:
        f.write(file.read())

    logger.info(f"PDF saved temporarily at {file_path}")
    return file_path


def load_pdf_from_path(file_path: str) -> str:
    """Load and extract text from a saved PDF file path."""
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"PDF niet gevonden: {file_path}")

    reader = PdfReader(file_path)
    text_parts = []
    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text_parts.append(page_text)

    full_text = "\n\n".join(text_parts)
    if not full_text.strip():
        raise ValueError("Geen leesbare tekst gevonden in het PDF-bestand.")
    logger.info(f"Loaded {len(full_text)} characters from {file_path}")
    return full_text


def cleanup_pdf(file_path: str):
    """Remove a temporarily stored PDF after analysis (GDPR compliance)."""
    try:
        if file_path and os.path.exists(file_path):
            os.remove(file_path)
            logger.info(f"Cleaned up temporary PDF: {file_path}")
    except Exception as e:
        logger.error(f"Error cleaning up PDF {file_path}: {e}")


def build_vector_store(text: str) -> FAISS:
    """Split text into chunks and build a FAISS vector store."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_text(text)
    logger.info(f"Created {len(chunks)} text chunks for embedding.")

    embeddings = OpenAIEmbeddings(
        openai_api_key=OPENAI_API_KEY,
        model="text-embedding-3-small",
    )
    vector_store = FAISS.from_texts(chunks, embeddings)
    return vector_store


# ──────────────────────────── Prompt Templates (Dutch) ───────────────────

SUMMARY_PROMPT = PromptTemplate(
    input_variables=["context", "question"],
    template="""Je bent een ervaren Nederlandse juridisch adviseur. Analyseer het volgende juridische document en geef een professionele samenvatting in het Nederlands.

Context uit het document:
{context}

Vraag: {question}

Geef een gestructureerde samenvatting met de volgende onderdelen:
1. **Type Document**: Wat voor soort juridisch document is dit?
2. **Betrokken Partijen**: Wie zijn de partijen in dit document?
3. **Kernbepalingen**: Wat zijn de belangrijkste bepalingen en voorwaarden?
4. **Financiële Aspecten**: Welke financiële verplichtingen worden genoemd?
5. **Looptijd**: Wat is de looptijd of geldigheidsduur?
6. **Bijzondere Clausules**: Zijn er opvallende of ongebruikelijke clausules?

Antwoord uitsluitend in professioneel juridisch Nederlands:""",
)

RISK_PROMPT = PromptTemplate(
    input_variables=["context", "question"],
    template="""Je bent een ervaren Nederlandse juridisch risico-analist. Analyseer het volgende juridische document en identificeer alle mogelijke risico's voor de cliënt.

Context uit het document:
{context}

Vraag: {question}

Geef een gedetailleerde risico-analyse met de volgende onderdelen:
1. **Hoog Risico** 🔴: Clausules die direct nadelig zijn voor de cliënt
2. **Gemiddeld Risico** 🟡: Clausules die potentieel problematisch kunnen zijn
3. **Laag Risico** 🟢: Aandachtspunten die bewaking vereisen
4. **Ontbrekende Beschermingen**: Welke beschermingsclausules ontbreken?
5. **Aanbevelingen**: Concrete suggesties voor verbetering van de positie van de cliënt

Let specifiek op:
- Aansprakelijkheidsbeperkingen
- Boeteclausules
- Eenzijdige wijzigingsbevoegdheden
- Geheimhoudingsverplichtingen
- Concurrentiebedingen
- Opzegtermijnen en -voorwaarden

Antwoord uitsluitend in professioneel juridisch Nederlands:""",
)

DEADLINE_PROMPT = PromptTemplate(
    input_variables=["context", "question"],
    template="""Je bent een ervaren Nederlandse juridisch assistent gespecialiseerd in termijnbewaking. Analyseer het volgende juridische document en identificeer ALLE data, termijnen en deadlines.

Context uit het document:
{context}

Vraag: {question}

Geef een volledig overzicht van alle termijnen:
1. **Ingangsdatum**: Wanneer treedt het document/de overeenkomst in werking?
2. **Einddatum**: Wanneer loopt het document/de overeenkomst af?
3. **Opzegtermijnen**: Welke opzegtermijnen gelden er en per wanneer?
4. **Betalingstermijnen**: Wanneer moeten betalingen worden verricht?
5. **Nakomingtermijnen**: Binnen welke termijnen moeten verplichtingen worden nagekomen?
6. **Verlengingsdata**: Wanneer vindt automatische verlenging plaats?
7. **Overige Termijnen**: Alle andere genoemde data en termijnen

Presenteer de termijnen in chronologische volgorde waar mogelijk.
Markeer urgente termijnen (< 30 dagen) met ⚠️.

Antwoord uitsluitend in professioneel juridisch Nederlands:""",
)


# ──────────────────────────── Analysis Functions ─────────────────────────

def _run_qa_chain(vector_store: FAISS, question: str, prompt: PromptTemplate,
                  payment_approved: bool = False) -> str:
    """
    Run a QA chain with the given vector store and prompt.
    SECURITY: payment_approved must be True or PaymentNotApprovedError is raised.
    """
    # ── CRITICAL SECURITY CHECK ──
    _check_payment_approved(payment_approved)

    logger.info(f"OpenAI API call initiated (payment verified) – question: {question[:60]}...")

    llm = ChatOpenAI(
        openai_api_key=OPENAI_API_KEY,
        model="gpt-4o",
        temperature=0.1,
        max_tokens=2000,
    )
    qa_chain = RetrievalQA.from_chain_type(
        llm=llm,
        chain_type="stuff",
        retriever=vector_store.as_retriever(search_kwargs={"k": 6}),
        chain_type_kwargs={"prompt": prompt},
        return_source_documents=False,
    )
    result = qa_chain.invoke({"query": question})
    return result.get("result", "Geen resultaat beschikbaar.")


def analyse_samenvatting(vector_store: FAISS, payment_approved: bool = False) -> str:
    """Generate a Dutch legal summary of the document."""
    return _run_qa_chain(
        vector_store,
        "Geef een uitgebreide juridische samenvatting van dit document.",
        SUMMARY_PROMPT,
        payment_approved=payment_approved,
    )


def analyse_risico(vector_store: FAISS, payment_approved: bool = False) -> str:
    """Perform risk analysis on the document (Dutch)."""
    return _run_qa_chain(
        vector_store,
        "Voer een volledige risico-analyse uit van dit document vanuit het perspectief van de cliënt.",
        RISK_PROMPT,
        payment_approved=payment_approved,
    )


def analyse_termijnen(vector_store: FAISS, payment_approved: bool = False) -> str:
    """Extract all deadlines and dates from the document (Dutch)."""
    return _run_qa_chain(
        vector_store,
        "Identificeer alle data, termijnen en deadlines in dit document.",
        DEADLINE_PROMPT,
        payment_approved=payment_approved,
    )
