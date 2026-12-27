# Miyar | معيار — Project Plan

**Status:** Approved by the user for MVP implementation
**Organization:** Miyar Labs — Software Innovation Studio

## Product goal

Build a secure, responsive business-intelligence MVP for Libyan small and medium businesses. Customers upload Excel or CSV business data, review and clean it, and explore evidence-based sales, product, financial, and inventory analysis. Never invent or imply metrics, trends, or recommendations that are not supported by the uploaded data.

## MVP technology

- Python and Streamlit for the web application
- Pandas and NumPy for ingestion, validation, cleaning, and analysis
- Plotly for interactive charts
- A modular data-access boundary that can later be backed by PostgreSQL
- PDF report export

## Experience and modules

- Bilingual Arabic/English UI with RTL/LTR layout, responsive for desktop and mobile
- Navy Blue, Teal, and white visual identity
- Dashboard, file upload, data management, sales, product, financial, and inventory analysis
- Smart Insights grounded in actual computed results, with clear source/context
- Reports, user administration, plans/subscriptions, and payment administration

## Data integrity and analysis

- Accept CSV and Excel uploads; preview data and validate file type, size, columns, and values.
- Make column mapping and cleaning visible to users; report invalid or missing data clearly.
- Compute only metrics for which the input contains the required fields. Show unavailable states instead of fabricated values.
- Recommendations must be traceable to observed data and avoid causal claims unsupported by the data.
- Keep uploaded data isolated by user/account and avoid logging file contents or sensitive payment data.

## Commercial and payment flow

- Libya-first plans priced in LYD; do not hard-code invented prices.
- Bank transfer is the initial payment method. A customer submits a receipt for review.
- Receipt status remains pending until an administrator verifies it. Subscription access is activated only after approval; rejected receipts remain inactive with a visible status.
- Keep plan, subscription, receipt, and verification state distinct so later payment providers can be integrated.

## Architecture and security

- Separate UI, data ingestion/validation, analysis, reporting, and persistence concerns.
- Use a repository/storage abstraction so local MVP persistence can be replaced by PostgreSQL.
- Validate and constrain uploads, handle malformed files explicitly, and do not execute uploaded content.
- Apply least-privilege access to administrative and payment-verification actions.
- Do not store card details. Protect receipt uploads and expose no receipt content to unauthorized users.

## Delivery sequence

1. Establish the app structure, shared UI/theme, localization direction, and local run instructions.
2. Implement file upload, preview, validation, cleaning, and data-backed analysis.
3. Build dashboard and analysis views with Plotly, evidence-based insights, and PDF reports.
4. Add user, plan, subscription, receipt submission, and manual verification workflows.
5. Add focused tests and validate core flows, unsupported/missing data states, and Arabic/English layouts.

## Acceptance criteria

- The application starts locally with documented commands.
- CSV/Excel input can be uploaded, inspected, validated, and analyzed without presenting fabricated KPIs.
- Analysis pages and charts handle missing or unsuitable columns with clear unavailable/validation states.
- Arabic and English direction/layout can be selected and remain usable on narrow screens.
- A submitted bank-transfer receipt cannot activate a subscription before an administrator approves it.
- Relevant tests pass, and the persistence boundary is ready for a future PostgreSQL implementation.

## Deferred beyond the MVP

- Live bank/payment gateway integrations, automatic receipt recognition, production multi-tenant identity infrastructure, and PostgreSQL provisioning.
- Final plan prices and legal/compliance wording require business-owner decisions; do not infer them.
