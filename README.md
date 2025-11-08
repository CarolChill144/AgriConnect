# AgriConnect
AI-driven agri-fintech platform connecting farmers, investors, and verifiers through soil analytics, blockchain escrow, and verified payments.

# 🌱 AgriConnect — AI-Driven Agri-Fintech Platform

**AgriConnect** is an end-to-end **AI + blockchain platform** built to connect **farmers, investors, and verifiers** through onboarding, soil analytics, and **secure escrow-based milestone payments** in USDC.

---

## 💡 What You Can Do Here

### 👩🏾‍🌾 Farmer
- Register using the onboarding form.  
- Upload private documents (ID, proof of ownership, consent forms) for KYC and farm verification.  
- Access AI-driven **soil and field assessment tools** for rehabilitation cost and yield projection.  
- Participate in the **community chat** to engage with verifiers and investors.  

### 💰 Investor
- View verified farmers and pledge funds via **escrow-protected USDC accounts** handled through Circle’s Dev-Controlled Wallet SDK.  
- Only invest in farms that have been verified by authorized verifiers.  
- Receive transparent milestone updates and **on-chain confirmations** through Arc.  

### 🧾 Verifier (Secure Portal)
- Access the **private verification dashboard**, a protected area that requires both a **username and passcode** to log in.  
- Review farmer submissions from `verification_queue.csv`.  
- Examine uploaded KYC and farm documents to confirm authenticity.  
- Approve or reject submissions — approvals trigger **Cloudflare Worker APIs** that release escrow funds and update Arc with verified milestones.  

> ⚠️ The verifier portal handles **sensitive and private documents**. Access is restricted to authorized NGO officers or field agents, ensuring investor trust through authenticated human verification.

---

## 🔒 Escrow + Payment Logic (Backend Integration)

| Layer | Description |
|-------|-------------|
| **Cloudflare Workers** | Secure backend managing verification routes, authentication, and escrow logic |
| **Circle SDK (USDC)** | Dev-Controlled Wallets for holding and releasing funds upon verified milestones |
| **Arc Testnet Agent** | Records and validates on-chain impact events |
| **Standard Chartered (Target Bank)** | Custodian for real escrow accounts |
| **x402 Protocol (optional)** | Enables micropayments for verified educational or expert content |

All transactions pass through Cloudflare’s secure API gateway before interacting with Circle or Arc networks.

---

## 🧠 Soil & Field Analysis

- The `soil_model.pkl` (built with **scikit-learn**) estimates **soil health, fertility, and rehabilitation cost** from farmer-submitted data such as pH, organic carbon, and CEC.  
- The AI provides practical soil-management and investment recommendations.  
- The **field self-assessment** tool allows farmers without lab access to estimate soil condition based on visual observations (color, drainage, crop health, etc.).  

---

## 🗂️ Local Data (for Demo)

| File | Purpose |
|------|----------|
| `farmers.csv`, `investors.csv` | Onboarding records |
| `pledges.csv` | Investor pledges / escrow intents |
| `submissions.csv` | Soil and field submissions |
| `verification_queue.csv` | Pending verifications |
| `chat_log.jsonl` | Community chat transcripts |
| `uploads/` | Private verification documents |

> In production, these synchronize securely with Cloudflare Workers and encrypted storage.

---

## 🚀 How to Use

1. **Open the app** on Hugging Face Spaces.  
2. **Choose your role** — Farmer, Investor, or Verifier.  
3. Farmers fill forms and upload verification documents.  
4. Verifiers log in securely to review and approve submissions.  
5. Investors fund verified farmers; **escrow releases automatically** once milestones are validated.

---

## 🧩 Tech Stack Overview

| Layer | Technology |
|-------|-------------|
| **Frontend (this Space)** | Gradio / Hugging Face |
| **Backend Gateway** | Cloudflare Workers |
| **Payments & Escrow** | Circle SDK (USDC) |
| **On-Chain Verification** | Arc Testnet Agent |
| **Custodian Bank** | Standard Chartered |
| **AI / ML** | scikit-learn |
| **Micropayments (optional)** | x402 Protocol |
| **Authentication** | Cloudflare Workers secure login for verifiers |

---

## 🤝 Vision & Impact

Developed by **Carol Chilufya (Viribus Innovations Ltd.)**  
for the **Arc × Circle × Cloudflare Hackathon**.

AgriConnect unites **AI, fintech, and sustainability** — empowering farmers, protecting investors, and ensuring verified impact through transparent workflows, secure document management, and blockchain-powered trust.

---

## ⚠️ Demo Disclaimer

This Hugging Face Space represents a **functional prototype** of the AgriConnect ecosystem.  
All verification, escrow, and payment flows simulate real-world behavior using **test data and sandbox credentials**.  
Private document uploads are securely stored within the Space environment for demonstration only.  

In production:
- Verifier authentication runs through **Cloudflare Workers with encrypted credentials**.  
- Escrow accounts are managed through **Circle Dev-Controlled Wallets** and **Standard Chartered Bank**.  
- Verified milestones are confirmed on-chain via **Arc smart contracts**.

> 🔐 No actual funds or personal data are processed in this demo — it is designed purely for **testing, evaluation, and educational purposes**.

