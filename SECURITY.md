# Security

Please do not open a public issue for a security problem. Use **Report a vulnerability** under this repository's **Security** tab, or contact the maintainer privately through GitHub.

## What is protected

- Every request that changes the simulation needs the `X-API-Key` header.
- Vehicle types, ids, speeds and batch sizes are checked and limited.
- The server listens only on your own computer unless you change that.

## What is not

- Reading the simulation state needs no key.
- There is one shared key, with no user accounts and no rate limit.
- The server does not provide HTTPS. Put it behind an HTTPS proxy before opening it to a network, or the key can be read in transit.
- It is a simulator and must not be connected to real traffic signals.
