# ⚖️ JuridischAI – AI-gestuurde Juridische Document Analyse

AI-powered legal document analysis for Dutch lawyers with manual Tikkie payment system.

## ✨ Features

- **AI Document Analysis**: Summary, risk analysis, and deadline detection using GPT-4o
- **Dutch Legal Language**: All analyses in professional legal Dutch
- **Manual Tikkie Payments**: €5 per document analysis via Tikkie (Dutch payment service)
- **Admin Approval Panel**: Password-protected admin panel for payment verification
- **GDPR/AVG Compliant**: Documents are not stored permanently; deleted after analysis
- **Payment Security**: OpenAI API calls are blocked until admin approves payment

## 🔒 Payment Flow

1. User logs in → uploads PDF document
2. System shows Tikkie payment screen (€5) with QR code
3. User pays via Tikkie → clicks "Ödemeyi Yaptım" (I Have Paid)
4. System stores request as "pending" (OpenAI API is **blocked**)
5. Admin checks bank account → sees payment received
6. Admin opens admin panel → clicks "Onay" (Approve)
7. System triggers OpenAI analysis automatically
8. User sees results (summary, risk analysis, deadlines)

## 🚀 Installation

### 1. Clone the repository

```bash
git clone <repository-url>
cd legal_ai_saas
```

### 2. Create virtual environment

```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate  # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` with your settings:

| Variable | Description |
|---|---|
| `OPENAI_API_KEY` | Your OpenAI API key |
| `TIKKIE_PAYMENT_LINK` | Your Tikkie payment link |
| `ADMIN_PASSWORD` | Password for the admin panel |
| `APP_ENV` | `development` or `production` |
| `APP_URL` | Application URL (default: http://localhost:8501) |

### 5. Run the application

```bash
streamlit run app.py
```

The app will be available at `http://localhost:8501`.

## 🔐 Admin Panel

Access the admin panel by clicking "🔐 Admin Panel" in the sidebar.

**Features:**
- View all pending payment requests
- Approve or reject payments
- See analytics (total, pending, approved, rejected)
- View complete payment history

**Default password:** `admin123` (change this in `.env` for production!)

## 📁 Project Structure

```
legal_ai_saas/
├── app.py              # Main Streamlit application
├── auth.py             # User authentication
├── database.py         # SQLite database operations
├── payments.py         # Tikkie payment configuration
├── rag_engine.py       # AI/RAG engine with payment guard
├── requirements.txt    # Python dependencies
├── .env               # Environment variables (not in git)
├── .env.example       # Environment variables template
├── .gitignore         # Git ignore rules
├── README.md          # This file
└── uploads/           # Temporary PDF storage (auto-created)
```

## 🛡️ Security

- **Payment Guard**: OpenAI API calls are blocked with `PaymentNotApprovedError` until admin approval
- **Admin Access**: Password-protected admin panel
- **GDPR Compliance**: PDFs are deleted after analysis
- **Logging**: All OpenAI API calls and payment approvals are logged

## 📋 Database Schema

### users
| Column | Type | Description |
|---|---|---|
| id | INTEGER | Primary key |
| email | TEXT | Unique email |
| password_hash | TEXT | Salted SHA-256 hash |
| full_name | TEXT | User's name |
| created_at | TIMESTAMP | Registration date |

### pending_payments
| Column | Type | Description |
|---|---|---|
| id | INTEGER | Primary key |
| user_id | INTEGER | Foreign key to users |
| document_name | TEXT | Uploaded file name |
| document_path | TEXT | Temporary storage path |
| payment_status | TEXT | pending/approved/rejected |
| tikkie_link | TEXT | Tikkie payment link used |
| created_at | TIMESTAMP | Upload timestamp |
| approved_at | TIMESTAMP | Admin approval timestamp |
| approved_by_admin | TEXT | Admin identifier |
| analysis_results | TEXT | JSON analysis results |

## 🔧 Configuration

### Tikkie Setup

1. Create a Tikkie payment request at [tikkie.me](https://tikkie.me)
2. Copy the payment link
3. Set `TIKKIE_PAYMENT_LINK` in your `.env` file

### Production Checklist

- [ ] Change `ADMIN_PASSWORD` to a strong password
- [ ] Set `APP_ENV=production`
- [ ] Set `TIKKIE_PAYMENT_LINK` to your actual Tikkie link
- [ ] Ensure `OPENAI_API_KEY` is valid
- [ ] Configure proper SSL/HTTPS for deployment

## 📄 License

© 2026 JuridischAI. All rights reserved.
