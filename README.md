# Pahadi Rasoi – Tiffin Subscription Website

Responsive frontend prototype for a vegetarian tiffin subscription service concept in Dehradun, Uttarakhand.

## Features
- Home page and vegetarian food menu
- Breakfast, lunch and dinner subscription plans
- Weekly menu selector
- Pahadi Special Thali and add-ons
- Cart and checkout interface
- Customer order request flow
- Demo owner/admin interface

## Tech Stack
- HTML5
- CSS3
- Vanilla JavaScript
- Browser localStorage (demo only)

## Run Locally
Open `index.html` in a modern browser. No build tools are required.

## Important: Prototype Only
This repository is a frontend prototype, not a production ordering or payment system.
- Orders/admin data are stored only in the current browser.
- No secure customer or owner authentication is implemented.
- No production backend/database is included.
- Razorpay integration is not configured yet.
- Private UPI, QR, bank and owner contact details have been replaced with placeholders.
- Do not collect real payments or customer data until a secure backend, verified payment integration and privacy controls are implemented.

## Before Launch
1. Add a secure backend and database.
2. Create payment orders server-side.
3. Verify payment signatures server-side and configure signed webhooks.
4. Store API secrets only in server environment variables.
5. Add secure owner authentication and access controls.
6. Add privacy policy, terms, refund/cancellation and contact information.
7. Test using gateway test mode before enabling live payments.

Never commit `.env`, API secrets, customer records, passwords, OTPs or private documents.
