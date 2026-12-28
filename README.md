# 🎓 Uni-Market

### A Student-to-Student Marketplace for Campus Communities

Uni-Market is a campus-focused online marketplace designed to make buying and selling pre-owned products easier, safer, and more affordable for college students.

The platform connects students within a university community, allowing them to list, discover, and purchase items directly from fellow students.

Instead of relying on external marketplaces or informal WhatsApp groups, Uni-Market provides a centralized platform for student transactions.

---

## ✨ Key Features

- **Student Authentication:** Secure registration and login using university email addresses.
- **Product Listings:** Students can upload products with descriptions, prices, categories, and images.
- **Marketplace:** Browse available products listed by other students.
- **Category Filtering:** Explore products across different categories.
- **AI-Powered Image Verification:** Validate uploaded product images using image classification and quality assessment.
- **Duplicate Detection:** Identify potentially duplicated listings using historical image matching.
- **Secure Payments:** Integrated Razorpay payment gateway for checkout.
- **Student Dashboard:** Manage personal listings and marketplace activity.

## 🛍️ Product Categories

Uni-Market initially supports the following categories:

| Category | Examples |
|---|---|
| Books | Textbooks, reference books |
| Electronics | Calculators, electronic devices |
| Lab Equipment | Laboratory coats, scientific instruments |
| Stationery | Notebooks, geometry boxes, drawing tools |
| Accessories | Backpacks, water bottles |

## 🧠 AI-Powered Image Verification

Uni-Market incorporates an image verification pipeline to improve listing quality and reduce misleading product uploads.

The verification pipeline includes:

1. **Product Classification:** CLIP-based image classification to check whether the uploaded image matches the selected category.
2. **Image Quality Assessment:** Checks image clarity, brightness, and overall quality.
3. **Condition Detection:** Evaluates the visible condition of the product.
4. **Historical Duplicate Detection:** Checks whether an image has appeared in previous listings.

### Verification Outcomes

| Condition | Decision |
|---|---|
| Incorrect product category | Rejected |
| Duplicate listing image | Rejected |
| Poor image quality | Manual Review |
| Significant visible damage | Manual Review |
| Valid category and acceptable condition | Approved |

The objective is to maintain a reliable marketplace while minimizing unnecessary manual intervention.

## 🛠️ Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, Vite |
| Backend | Python, FastAPI |
| Database | Firebase Firestore |
| Authentication | Firebase Authentication |
| AI Image Classification | CLIP |
| Image Processing | Python |
| Payment Gateway | Razorpay |
| Version Control | Git, GitHub |
| Frontend Deployment | Vercel (planned) |
| Backend Deployment | Render (planned) |

## 🏗️ Project Structure

```text
uni-market/
│
├── frontend/
│   ├── src/
│   │   ├── pages/
│   │   ├── components/
│   │   └── ...
│   ├── public/
│   └── package.json
│
├── backend/
│   ├── app/
│   │   └── main.py
│   ├── .venv/
│   └── ...
│
├── docs/
│
└── README.md
```

*The structure above represents the main project organization; individual files and modules may evolve during development.*

## 🚀 Getting Started

Follow these instructions to run Uni-Market locally.

### Prerequisites

Make sure you have installed:

- Node.js and npm
- Python 3.10 or later
- Git
- A Firebase project
- Razorpay developer account (for payment integration)

### 1. Clone the Repository

```bash
git clone https://github.com/Uni-Market-RVCE/UNI-MARKET.git
cd UNI-MARKET
```

### 2. Set Up the Frontend

```bash
cd frontend
npm install
npm run dev
```

The frontend will be available at:

```text
http://localhost:5173
```

### 3. Set Up the Backend

Open another terminal:

```bash
cd backend
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install the backend dependencies:

```bash
pip install -r requirements.txt
```

Start the FastAPI server:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The backend will be available at:

```text
http://localhost:8000
```

API documentation:

```text
http://localhost:8000/docs
```

### 4. Configure Environment Variables

Create the required environment configuration files locally.

Configure the appropriate Firebase credentials and Razorpay credentials.

Example:

```env
RAZORPAY_KEY_ID=your_razorpay_key_id
RAZORPAY_KEY_SECRET=your_razorpay_key_secret
```

Never commit API keys, private credentials, service-account JSON files, or other secrets to GitHub.

Refer to the Firebase and Razorpay documentation for credential setup.

---

## 💳 Payment Integration

Uni-Market uses Razorpay to facilitate product checkout.

The backend handles payment order creation and payment verification.

The integration uses:

- Razorpay API
- Backend checkout endpoints
- Product and checkout-session records
- Payment status tracking

Payment integration is being refined to improve transaction reconciliation, payment status synchronization, and order management.

## 🔐 Security Considerations

- University email-based registration.
- Backend-side validation of important operations.
- Secure handling of payment credentials.
- Firebase-based authentication and database services.
- Image verification to reduce misleading listings.
- Environment variables for sensitive configuration.

## 🗺️ Future Development

Planned improvements include:

- Enhanced buyer and seller dashboards.
- Improved payment reconciliation.
- Automated payment status updates.
- Transaction receipts.
- Better listing management.
- Deployment of the frontend and backend.
- Improved AI-based product verification.

The initial release focuses exclusively on **buying and selling**. Additional marketplace capabilities may be considered in future releases.

## 🤝 Contributing

Contributions, suggestions, and bug reports are welcome!

If you would like to contribute:

1. Fork the repository.
2. Create a new branch.

```bash
git checkout -b feature/your-feature-name
```

3. Make your changes.
4. Commit your changes.

```bash
git commit -m "Add: description of changes"
```

5. Push your branch.

```bash
git push origin feature/your-feature-name
```

6. Open a Pull Request describing your changes.

Please ensure that your changes are tested before submitting a pull request.

## 📄 License

A license will be added once the project's distribution terms are finalized.

---

## 💡 Project Vision

Uni-Market aims to build a trusted, affordable, and accessible campus marketplace where students can give pre-owned products a second life.

**Buy smarter. Sell easier. Build a sustainable campus community.**

---

*Developed as a student-focused marketplace project.*
