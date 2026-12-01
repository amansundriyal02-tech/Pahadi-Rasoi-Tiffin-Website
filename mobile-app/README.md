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

## Customer login — pending implementation

The chosen flow is mobile number + password (no SMS OTP and no Twilio charges). The current backend does not yet provide a customer registration/login API or customer-owned order history. Do not use a front-end-only password check or store plain-text passwords. Implement password hashing, secure sessions, login rate limits, and customer/order ownership before enabling customer accounts.

The supplied Supabase publishable key is safe for client use, but the service-role key must remain server-side. Do not place secrets in this app bundle. No fake login or hard-coded password is included.

## Android build

A GitHub Actions workflow at `.github/workflows/build-mobile.yml` builds a debug APK on pushes to `mobile-app-starter` or when manually dispatched. Open the repository's Actions tab and download the `pahadi-rasoyi-android-debug` artifact after a successful run. This debug APK is for device testing only, not Play Store release. A signed release build, app signing key, store listing, privacy policy, and review are still required. iOS requires macOS/Xcode and Apple signing; this workflow does not publish an iPhone app.

## Important
- The live website is not modified by this starter branch.
- Do not add Razorpay secrets, Supabase service-role keys, owner passwords, or `.env` files to this repository or app bundle.
- Test payment, external links, file uploads, push notifications, and deep links on real devices before store submission.
