# Pahadi Rasoyi mobile app starter

This folder is a Capacitor shell for the existing Pahadi Rasoyi website. It keeps the current website/backend as the single source of truth for menu, subscriptions, orders and Razorpay checkout.

## Requirements
- Node.js 20 or newer
- Android Studio + Android SDK for Android builds
- macOS + Xcode for local iOS builds (or a supported cloud macOS build service)
- Google Play Console and Apple Developer Program accounts for store publishing

## Build setup

```bash
cd mobile-app
npm install
mkdir -p www
printf '<!doctype html><html><head><meta charset="utf-8"></head><body></body></html>' > www/index.html
npx cap add android
npx cap add ios
npx cap sync
npx cap open android
# On macOS:
npx cap open ios
```

The app currently opens `https://pahadirasoi.co.in` using Capacitor's remote server setting. The native projects are generated locally and intentionally are not committed here.

## Customer login — implemented on the website branch

The chosen flow is mobile number + password (no SMS OTP and no Twilio charges). Backend endpoints have been added in this branch:
- POST /api/customer/register
- POST /api/customer/login
- GET /api/customer/session
- GET /api/customer/orders

Before enabling this on the live backend, review and apply `backend/customer_auth_migration.sql` in the Supabase SQL Editor, then add a strong random `CUSTOMER_SESSION_SECRET` environment variable to the Render backend and deploy the backend branch deliberately. Do not expose the Supabase service-role key.

Important limitation: because SMS OTP was declined, a mobile number is not verified as belonging to the person registering it. Do not use this login to recover or expose historical orders by phone number. The API only returns orders newly linked to the authenticated account. A secure phone-ownership verification or manual owner approval is needed before treating the phone number as verified. Password hashes use Werkzeug scrypt; login attempts are rate-limited using the migration table.

The website `index.html` on this branch now includes mobile-number/password login and registration, authenticated My Orders, and sends the customer bearer token with checkout so newly placed orders can be linked to the account. The Capacitor app loads the website remotely, so these screens appear in the app after the website branch is safely deployed. Do not place secrets in the app bundle. No fake login or hard-coded password is included.

## Android build

A GitHub Actions workflow at `.github/workflows/build-mobile.yml` builds a debug APK on pushes to `mobile-app-starter` or when manually dispatched. Open the repository's Actions tab and download the `pahadi-rasoyi-android-debug` artifact after a successful run. This debug APK is for device testing only, not Play Store release. A signed release build, app signing key, store listing, privacy policy, and review are still required. iOS requires macOS/Xcode and Apple signing; this workflow does not publish an iPhone app.

## Important
- The live website is not modified by this starter branch.
- Do not add Razorpay secrets, Supabase service-role keys, owner passwords, or `.env` files to this repository or app bundle.
- Test payment, external links, file uploads, push notifications, and deep links on real devices before store submission.


The app now uses bundled screens in `mobile-app/www` and does not load or edit the production website. The live website `index.html` is intentionally kept identical to `main`.
