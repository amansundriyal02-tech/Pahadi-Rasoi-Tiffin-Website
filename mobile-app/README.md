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

## Customer mobile OTP login — pending configuration

The existing website currently implements owner email/password login only; it does not yet implement customer accounts or OTP. The backend has Supabase service-role access, but that key must remain server-side and must never be placed in the mobile app.

Recommended implementation: Supabase Auth phone OTP using the public Supabase project URL and anon/publishable key in the client, with an SMS provider configured in Supabase Auth. Before enabling it:
1. Confirm the Supabase project URL and public anon/publishable key (never share the service-role key).
2. Configure an SMS provider and sender/template in Supabase Auth.
3. Configure allowed redirect/deep-link URLs for `in.co.pahadirasoyi.app`.
4. Add customer profile/order ownership rules and test order history access before release.

No fake OTP or hard-coded verification is included. OTP cannot work until the SMS provider and Supabase Auth settings are configured and the website/app customer flow is implemented.

## Important
- The live website is not modified by this starter branch.
- Do not add Razorpay secrets, Supabase service-role keys, owner passwords, or `.env` files to this repository or app bundle.
- Test payment, external links, file uploads, push notifications, and deep links on real devices before store submission.
