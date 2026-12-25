
# VetCare AI

**AI-Powered Veterinary Inventory Management System**

VetCare AI is a veterinary clinic inventory management system built with Python, Streamlit, and SQLite.

It helps veterinary clinics manage medicine information, batch inventory, stock movements, expiry alerts, and operational records.

The project focuses on inventory accuracy, traceability, and practical workflow automation.

## 1. Project Background

Veterinary clinics need to manage medicines with different batches, quantities, and expiration dates.

Manual inventory management can lead to:
- Medicine expiration risks
- Inventory discrepancies
- Difficult stock movement tracking
- Inefficient inventory operations

VetCare AI aims to improve these workflows through a lightweight management system.

## 2. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend development |
| Streamlit | Web application interface |
| SQLite | Relational database |
| Pandas | Data processing |
| OpenPyXL | Excel report generation |
| Pytest | Automated testing |
| DeepSeek API | Optional AI assistant integration |

## 3. Core Features

### Medicine Management
- Add, edit, and delete medicine records
- Manage medicine categories and specifications
- Configure minimum stock thresholds

### Inventory Management
- Medicine stock-in and stock-out
- Batch-level inventory tracking
- Inventory quantity validation
- Stock movement records

### FEFO Inventory Allocation

Implements the FEFO (First Expired, First Out) principle.

The system prioritizes eligible batches with the earliest expiration dates when processing stock-out operations.

### Inventory Reversal
- Reverse individual stock-in records
- Reverse individual stock-out records
- Reverse grouped FEFO operations
- Prevent duplicate reversals
- Preserve original inventory records

### Expiry and Low-stock Alerts
- Expired medicine alerts
- Upcoming expiration alerts
- Low-stock alerts

### Operational Audit
- Staff operation records
- Inventory operation tracking
- Reversal history

### Reports and Export
- Export inventory reports to Excel
- Generate multi-sheet workbooks

### AI Assistant (Optional)
- DeepSeek API integration
- Environment-variable-based API configuration
- AI assistance for veterinary inventory questions

The AI feature requires a separately configured API key.

## 4. Project Structure

```text
vetcare_ai/
├── app.py
├── database/
│   ├── db.py
│   └── demo_data.py
├── pages/
│   ├── alerts.py
│   ├── assistant.py
│   ├── dashboard.py
│   ├── inventory.py
│   ├── login.py
│   ├── medicine.py
│   ├── operation_logs.py
│   ├── reports.py
│   └── staff.py
├── services/
│   ├── alert_service.py
│   ├── assistant_service.py
│   ├── auth_service.py
│   ├── dashboard_service.py
│   ├── inventory_service.py
│   ├── medicine_service.py
│   └── ...
├── tests/
├── requirements.txt
├── .env.example
└── .gitignore
```

## 5. Installation

### Requirements

- Python 3.12+
- Git

### Clone the repository

```bash
git clone https://github.com/aynuechn/vetcare-ai.git
cd vetcare-ai
```

### Create a virtual environment

Windows:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### Install dependencies

```powershell
pip install -r requirements.txt
```

### Configure environment variables

Copy `.env.example` to `.env` and configure your own API key if AI chat is required.

```text
DEEPSEEK_API_KEY=your_api_key
DEEPSEEK_MODEL=deepseek-flash
```

The DeepSeek integration is optional.

### Run the application

```powershell
streamlit run app.py
```

## 6. Automated Testing

The project includes pytest test suites covering:

- Database initialization
- Medicine management
- Inventory operations
- Inventory concurrency
- Inventory safety
- FEFO stock allocation and reversal
- Expiry and low-stock alerts
- Dashboard metrics
- Excel export
- Authentication
- Staff management
- Operation audit logs
- Backup and restore

Run tests with:

```powershell
pytest -v
```

## 7. Inventory Design Highlights

### FEFO Strategy

The system selects eligible inventory batches according to expiration date.

### Transaction Safety

Inventory changes use database transactions to help prevent inconsistent stock quantities.

### Reversal Traceability

Original inventory logs are preserved. Reversal actions generate corresponding records rather than deleting historical records.

## 8. Future Improvements

- Online deployment
- More comprehensive role-based permissions
- Improved AI assistant capabilities
- Inventory visualization
- Enhanced automated testing
- Multi-clinic support

## 9. Project Status

This project is under active development.

The repository will be updated as development, testing, and deployment progress.

## 10. Author

GitHub: https://github.com/aynuechn
