# Backend engineering

Define service boundaries, input validation, authorization, error semantics, idempotency, timeouts, retries, rate limits and observability. Keep domain rules separate from transport and persistence where appropriate.

Never trust client-supplied identity or permission claims. Validate at the server boundary. Avoid leaking stack traces or secrets. Use transactions for related writes, bounded external calls and explicit failure handling. Test both expected and adversarial inputs.
