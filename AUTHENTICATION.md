# CK Personal Finance access

When the app is opened from home — this computer (`127.0.0.1`) or a private home-network address — it does not ask for sign-in credentials.

When the app is reached from outside the home network, it asks for sign-in. Set:

```text
CKPF_SIGNIN_USERNAME=<username>
CKPF_SIGNIN_PASSWORD=<password>
```

or `CKPF_SIGNIN_PASSWORD_HASH` as a SHA-256 hex digest of the password.

The Windows download binds to `127.0.0.1` only, so a normal home start never asks for sign-in.
