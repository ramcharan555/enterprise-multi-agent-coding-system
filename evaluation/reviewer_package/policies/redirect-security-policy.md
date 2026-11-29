# Project-authored redirect security policy for the B.Tech demonstration

## Transport security

RS-1. Block any redirect hop from HTTPS to HTTP before the HTTP request is transmitted, even if the host stays the same or the Authorization header would be stripped. Evaluate the source and resolved destination schemes for each hop, including after a chain upgrades to HTTPS. Apply the policy to the Session redirect flow, including any prepared next request it exposes for later sending. Report the block through a clear, documented Requests-compatible failure without including credentials or full sensitive URLs in error text.

## Backward compatibility

RS-2. Preserve existing behavior for allowed HTTPS-to-HTTPS, HTTP-to-HTTPS, and HTTP-to-HTTP redirects, including normal relative and scheme-relative target resolution. Keep redirect limits, history, and current auth, cookie, and method behavior for permitted hops. Preserve explicit no-follow semantics and document how a blocked next hop is surfaced.

## Verification requirements

RS-3. Use deterministic local tests to prove no HTTP request is sent for a blocked HTTPS downgrade, including an HTTPS-to-HTTP hop later in a chain. Cover allowed same-scheme redirects, upgrades, and relative or scheme-relative targets. Reconcile the existing auth-stripping-on-downgrade integration test with the new policy and retain direct coverage of `should_strip_auth`. Run the existing redirect history, method/body, and authorization regression tests.
