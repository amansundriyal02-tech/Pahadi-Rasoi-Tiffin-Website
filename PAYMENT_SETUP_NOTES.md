# Payment Integration Notes

Payment gateway integration is intentionally inactive in this repository.

When the business owner has a verified Razorpay account:
- Create payment orders on a secure backend (never from browser JavaScript).
- Keep the Razorpay Key Secret in server-side environment variables.
- Verify checkout signatures on the server.
- Configure and verify webhook signatures.
- Mark orders paid only after server-side verification.
- Do not rely on customer-entered UTR as automatic proof of payment.

Never upload API secrets or private banking details to GitHub.
