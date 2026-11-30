# Authentication and sessions

Use established standards and framework primitives. Separate authentication (who) from authorization (what they may do). Store password hashes with modern password hashing algorithms through trusted libraries; never invent cryptography. Protect reset flows, MFA, session rotation, logout, CSRF, token storage, refresh and revocation.

Prefer secure, HttpOnly, SameSite cookies for browser sessions when appropriate. Avoid long-lived tokens in local storage when a safer architecture is practical. Test privilege boundaries and account recovery paths.
