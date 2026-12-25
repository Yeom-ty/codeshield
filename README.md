# CodeShield Guard · local review CLI

**CodeShield Guard v0.1 — local technical preview. MIT-licensed.**

Review evidence for trusted local Git checkouts. Guard compares exact committed content, creates/replays review packets, exports original evidence and supports independently signed scope evidence. It does not scan third-party systems, execute repository code, certify security, transfer approval, or deploy. A digest establishes byte identity, not signer authenticity. Review outputs can contain source bytes: retain private and share only with authorized reviewers. Do not expose the local service publicly.

Requires Python 3.12+ and Git; OpenSSH ssh-keygen only for signed scope verification. No Python third-party installation required. From this folder:

    python __main__.py --help
    python __main__.py packet --help
    python __main__.py preview --help

For an owned local checkout and its exact base and candidate commits:

    python __main__.py packet create --repo LOCAL_CHECKOUT --base BASE_SHA --candidate CANDIDATE_SHA --packet review.zip
    python __main__.py packet review --repo LOCAL_CHECKOUT --base BASE_SHA --candidate CANDIDATE_SHA --packet review.zip
    python __main__.py blobs --repo LOCAL_CHECKOUT --base BASE_SHA --candidate CANDIDATE_SHA --packet review.zip --out originals.zip

The local commands are evidence tools. Independently verify expected artifact identities, review authorization, and signatures when applicable. No hosted API, live GitHub integration, paid value or detection claim is included.

Run `python smoke_owned.py` for the benign generated fixture test. Only temporary local files are created. The source archive excludes actual repository history, fixture outputs, private signatures, credentials, user records and previous receipts. Release manifest records source-only SHA256 checks; it is not a signature or approval.
