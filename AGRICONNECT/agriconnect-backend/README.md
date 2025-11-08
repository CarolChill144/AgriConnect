# 🌾 AgriConnect Backend

**AgriConnect** is an AI-driven agri-fintech platform that connects farmers, investors, and verifiers through milestone-based USDC escrow payments and soil data verification.  
This backend handles all **on-chain logic**, **escrow simulation**, and **micropayment routing** for the system.

---

## ⚙️ Overview

The backend is designed to:
- Simulate **developer-controlled USDC wallets** on testnet.
- Manage **escrow and release** logic for verified farm milestones.
- Handle **micropayments** for premium content or API endpoints using the **x402 protocol**.
- Provide **secure Cloudflare Worker endpoints** for frontend interactions.

In production, these routes will connect directly to **Circle’s Dev-Controlled Wallet API**, but in the current hackathon build, we use **testnet-based logic** for simulation.

---

## 🗂️ Folder Structure

agriconnect-backend/
│
├── workers/
│ ├── payments_worker.js # Cloudflare Worker: escrow + x402 paywall routes
│ └── webhook_listener.js # (optional) listens for verification triggers
│
├── wallets/
│ ├── Developer_Controlled_Wallet_Set.py # Interface for managing wallets
│ ├── Wallet_Set.py # Groups wallets into sets
│ └── Wallet.py # Tracks individual wallets
│
├── config/
│ ├── env_template.env # Environment variable placeholders (safe to share)
│ └── routes_config.json # Describes available endpoints and their fees
│
└── README.md # Documentation (this file)