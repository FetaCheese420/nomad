# Dashboard security

Threat model and OWASP checklist for the optional `nomad_dashboard` on port 8787. Motor invariants stay in the [safety case](architecture/safety-case.md). Pairing steps are in the [dashboard runbook](runbook/dashboard.md).

This page uses OWASP ASVS 5.0 Level 1 as the requirements list, the OWASP Top 10 (2021) as the review lens, and the [OWASP WebSocket Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html).

## Threat model

### Assets

| Asset | Why it matters |
| --- | --- |
| Drive seat and `/cmd_vel` | A remote client can move the tracks when `dry_run` is false. |
| Latching E-STOP engage and release | Engage must stay easy. Release must stay limited to the active driver. |
| Device credentials and pairing codes | A stolen credential is a paired remote. |
| `/scan`, `/diagnostics`, duty, TF | Telemetry of a machine on the LAN. |
| Audit log and device store on the Pi | Evidence of pairing, lockout, seat, and E-STOP events. |

### Actors

| Actor | Capability |
| --- | --- |
| Operator with a paired Mac or phone | Observe, engage E-STOP, claim the single drive seat. |
| Unpaired browser on the same LAN | Can load the static page. Cannot open a telemetry or drive session. |
| Other host on the LAN or tailnet | Can reach port 8787 if routing allows. Pairing and Origin checks still apply. |
| Process on the Pi with the dashboard user | Can run `pair`, `devices list`, and `devices revoke`, and can read the state directory. |
| Internet client | Out of scope. Do not port-forward 8787. |

### Trust boundaries

1. Browser ↔ dashboard HTTP/WebSocket on 8787.
2. Dashboard process ↔ ROS graph (`/cmd_vel`, `/nomad_motor_driver/estop`).
3. Dashboard user ↔ state directory `~/.config/nomad/dashboard` (`0700` / `0600`).
4. LAN HTTP ↔ Tailscale. Tailscale is WireGuard. Plain LAN HTTP is the bench path.

### Abuse cases

| Abuse | Control |
| --- | --- |
| Guess or reuse a pairing code | 8 characters from a 32-symbol alphabet, 120 s TTL, single use, hashed at rest, per-peer lockout. |
| Steal a credential from a URL, log, or launch output | Credential travels only in the first WebSocket message. Query strings on `/ws` are rejected. Logs never print secrets. |
| Cross-site WebSocket hijacking | Origin allowlist. Missing Origin is denied. Credential is not a cookie. |
| Unpaired client drives or releases E-STOP | Deny by default. Unpaired sockets get no telemetry and no commands. |
| Observer releases E-STOP | Pi rejects RELEASE unless that connection holds the drive seat. |
| Clickjack the E-STOP or drive pad | `frame-ancestors 'none'` and `X-Frame-Options: DENY`. |
| XSS from ROS diagnostic strings | Frontend writes untrusted strings with `textContent`. CSP `default-src 'self'` with no inline script. |
| Oversized or malformed frames | 4096-byte cap, strict schema, unknown fields rejected. |
| Brute-force auth | Five failures from one peer in 60 s lock that peer out for 300 s. Unauthenticated sockets time out after 10 s. |

## Transport

Prefer Tailscale. WireGuard encrypts the path, so `ws://<tailnet-host>:8787` is not plaintext on the LAN.

Plain `http://nomad.local:8787/` stays allowed for the bench. Anyone who can sniff that Wi-Fi can see the pairing code while it is typed and can see the device credential on the WebSocket. Use that path on a trusted bench network, then switch to Tailscale for anything beyond the bench.

The dashboard does not terminate TLS itself. A later HTTPS listener would be a separate change. Until then, ASVS items that require WSS or HSTS are deferred, with this paragraph as the justification.

Open the page as `http://nomad.local:8787/` or `http://<pi-ip>:8787/`. For a Tailscale name, pass it at launch:

```bash
ros2 launch nomad_bringup bringup.launch.py dry_run:=true use_lidar:=true use_slam:=false use_dashboard:=true dashboard_origins:=http://<tailnet-host>:8787
```

The Origin allowlist always includes `nomad.local`, loopback, this hostname, and the Pi's current IPv4 addresses, read from local interfaces. Extra origins are exact matches. The dashboard does not probe the public internet to discover its address.

## Pairing and session

There is no shared launch token and no `dashboard_token` argument. A bench escape hatch was considered and rejected: it would put a long-lived secret back into launch output.

1. On the Pi, as the same user that runs the dashboard: `ros2 run nomad_dashboard pair`.
2. The CLI prints a one-time code, and a terminal QR when `python3-qrcode` is installed. The code lasts 120 seconds and works once.
3. The browser sends `pair` or `auth` as the first WebSocket message. The credential is never placed in the URL or a cookie.
4. The Pi stores a hash, device name, created time, and last-seen time. `ros2 run nomad_dashboard devices list` and `devices revoke <id>` manage the store.
5. Paired clients observe and may engage E-STOP. Drive needs the seat lease. Only the lease holder may RELEASE.

State directory: `~/.config/nomad/dashboard`. Override with `NOMAD_DASHBOARD_STATE_DIR` only for tests.

Failed pair or auth: five failures from one peer IP inside 60 seconds lock that peer out for 300 seconds. A success clears the failure window. Lockout is per peer, so one noisy client does not lock every device. The launch log does not print pairing codes.

## OWASP Top 10 (2021)

| ID | Review |
| --- | --- |
| A01 Broken Access Control | Deny by default. Pairing, seat, and RELEASE checks run on the Pi. |
| A02 Cryptographic Failures | Device credentials are 256-bit CSPRNG values, stored as SHA-256. Pairing codes use PBKDF2-HMAC-SHA256. Tailscale covers transport off the bench. |
| A03 Injection | Browser cannot name a topic or service. Schema rejects unknown fields. UI uses `textContent`. |
| A04 Insecure Design | Documented threat model, single driver seat, latching E-STOP, no shared token. |
| A05 Security Misconfiguration | Security headers on every HTTP response. Dashboard stays off unless `use_dashboard:=true`. |
| A06 Vulnerable Components | Runtime deps come from apt/rosdep (`python3-aiohttp`). No CDN scripts. Bandit runs in CI. |
| A07 Identification and Authentication Failures | Per-device credentials, pairing TTL, lockout, auth timeout. |
| A08 Software and Data Integrity Failures | No third-party frontend scripts. CI pins Actions and image digests. |
| A09 Security Logging and Monitoring Failures | Audit log of pairing, revocation, auth failure, lockout, seat, and E-STOP. Summary on `/diagnostics`. |
| A10 Server-Side Request Forgery | Dashboard does not fetch client-supplied URLs. |

## ASVS 5.0 Level 1

Status is **met**, **n/a**, or **deferred**. Deferred items name the residual risk.

| ID | Status | Notes |
| --- | --- | --- |
| V1.2.1 | met | HTML is static. Dynamic UI text uses `textContent`. |
| V1.2.2 | met | WebSocket URL has no credential or query string. |
| V1.2.3 | met | JSON is produced with `json.dumps` / `JSON.stringify`. No dynamic script build. |
| V1.2.4 | n/a | No database. |
| V1.2.5 | n/a | Dashboard does not invoke a shell. |
| V1.3.1 | n/a | No HTML editor or untrusted HTML. |
| V1.3.2 | met | No `eval` in the frontend. |
| V1.5.1 | n/a | No XML parser in the dashboard. |
| V2.1.1 | met | `nomad_dashboard/protocol.py` and this page define the schema. |
| V2.2.1 | met | Server validates type, fields, ranges, and size. |
| V2.2.2 | met | Validation is on the Pi, not in the browser. |
| V2.3.1 | met | Socket must pair or auth before claim, drive, or E-STOP. |
| V3.2.1 | met | `X-Content-Type-Options: nosniff` and CSP on every response. |
| V3.2.2 | met | Diagnostics and logs use `textContent`. |
| V3.3.1 | n/a | No cookies. |
| V3.4.1 | deferred | HSTS needs HTTPS. Bench HTTP and Tailscale are the documented transports. |
| V3.4.2 | met | No CORS reflection. Cross-origin browser calls are not enabled. |
| V3.5.1 | met | Sensitive actions are WebSocket messages after Origin check and first-message auth. `/ws` rejects query strings. |
| V3.5.2 | n/a | CORS preflight is not the control. |
| V3.5.3 | met | Drive and E-STOP are not triggered by GET. |
| V4.1.1 | met | aiohttp sets `Content-Type` for HTML, CSS, and JS. |
| V4.4.1 | deferred | WSS is not terminated on the Pi. Tailscale encrypts the preferred path. Plain LAN `ws://` is bench-only. |
| V5.2.1 | n/a | No file upload. Frame size is still capped. |
| V5.2.2 | n/a | No file upload. |
| V5.3.1 | met | Static files are the packaged frontend, not an upload directory. |
| V5.3.2 | met | Client input never becomes a filesystem path. |
| V6.1.1 | met | Lockout numbers are documented above. |
| V6.2.1 | n/a | No user-set passwords. Pairing codes are generated, not chosen. |
| V6.2.2 | n/a | No passwords. Revocation replaces password change. |
| V6.2.3 | n/a | No passwords. |
| V6.2.4 | n/a | No passwords. |
| V6.2.5 | n/a | No passwords. |
| V6.2.6 | n/a | Pairing code is short-lived and typed in the clear so a phone can read it. |
| V6.2.7 | met | Pairing field allows paste. |
| V6.2.8 | met | Pairing codes are normalized only by case and hyphen; the stored hash uses that canonical form. Credentials are compared exactly. |
| V6.3.1 | met | Per-peer failure window and lockout. |
| V6.3.2 | met | No default account or shared token. |
| V6.4.1 | met | Pairing codes are CSPRNG, 120 s, single use, and never become the device credential. |
| V6.4.2 | met | No secret questions. |
| V7.2.1 | met | Credential hashes are checked on the Pi. |
| V7.2.2 | met | Each pairing issues a new credential. No static shared secret. |
| V7.2.3 | met | `secrets.token_urlsafe(32)` is at least 128 bits. |
| V7.2.4 | met | Pairing issues a new credential. Reconnect authenticates that credential; the WebSocket connection is the session. |
| V7.4.1 | met | Revocation drops the hash. The dashboard polls paired devices every 2 s even when a socket sends no frames, then closes that socket. The browser clears local storage and returns to the pairing gate. Forget-this-browser also clears local storage. |
| V7.4.2 | met | `devices revoke` removes that device. There is one operator role, not a user directory. |
| V8.1.1 | met | Roles are documented here and in the dashboard runbook. |
| V8.2.1 | met | Unpaired, observer, and driver permissions are enforced on the Pi. |
| V8.2.2 | n/a | No per-object user data API. |
| V8.3.1 | met | RELEASE and drive checks are server-side. |
| V9.1.1 | n/a | Credentials are reference tokens, not self-contained JWTs. |
| V9.1.2 | n/a | No JWT algorithm. |
| V9.1.3 | n/a | No JWT keys. |
| V9.2.1 | n/a | Pairing expiry is checked on the stored record, not inside a client token. |
| V10.4.1 | n/a | No OAuth. |
| V10.4.2 | n/a | No OAuth. Pairing codes are still single use. |
| V10.4.3 | n/a | No OAuth. Pairing TTL is 120 s. |
| V10.4.4 | n/a | No OAuth. |
| V10.4.5 | n/a | No OAuth refresh tokens. |
| V11.3.1 | n/a | Dashboard does not encrypt locally. |
| V11.3.2 | n/a | Dashboard does not encrypt locally. |
| V11.4.1 | met | SHA-256 and PBKDF2-HMAC-SHA256. No MD5. |
| V12.1.1 | deferred | No TLS listener on 8787. |
| V12.2.1 | deferred | Dashboard is not an internet-facing HTTPS service. |
| V12.2.2 | deferred | No public certificate. Do not expose 8787. |
| V13.4.1 | met | The running dashboard serves packaged `web/` files, not the git checkout metadata. |
| V14.2.1 | met | Credential is in the first WebSocket message, not the URL. |
| V14.3.1 | met | Forget this browser clears `localStorage`. Revocation fails the next auth. |
| V15.1.1 | met | Dependabot weekly updates. CI fails on pin drift. Remediate a known dashboard dependency advisory before the next bench drive. |
| V15.2.1 | met | Runtime dashboard deps are the distro `python3-aiohttp` and ROS packages installed by the setup script. |
| V15.3.1 | met | Device list and diagnostics omit credential hashes. Pairing returns the credential once. |

Traceability into the safety case is [SAF-012 and SAF-013](architecture/safety-case.md#verification-and-traceability).

## Audit log

`~/.config/nomad/dashboard/audit.log` records pairing, revocation, auth failure, lockout, Origin denial, seat claim and release, and E-STOP engage and release. It does not record pairing codes or credentials.

The dashboard publishes `nomad_dashboard: security` on `/diagnostics` at 1 Hz with device count and event tallies.

## Bandit

CI runs Bandit on the dashboard, motor driver, bringup, and `scripts/`. The intentional `0.0.0.0` bind is marked `# nosec B104` and is documented as LAN or Tailscale only.

## OWASP ZAP baseline

ZAP is not a CI job. The `sil` and `ros` jobs run inside `ros:lyrical`, which has no Docker daemon, and `zaproxy/action-baseline` needs Docker. The dashboard is also off unless `use_dashboard:=true` and needs a ROS graph.

Run a baseline scan on the bench after the dashboard is up:

```bash
docker run --rm --network host -t ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t http://127.0.0.1:8787 -I
```

`-I` keeps warnings from failing the scan so you can read the report. Re-run without `-I` when you want a hard fail. Scan loopback on the Pi or a workstation that can reach port 8787. Do not point ZAP at a public URL.

## Negative tests

| Rule | Test |
| --- | --- |
| Unpaired client denied | `test_unpaired_client_gets_no_telemetry` |
| Revoked device denied | `test_revoked_device_cannot_authenticate`, `test_pair_auth_revoke_and_reuse`, `test_passive_observer_is_disconnected_after_revoke` |
| Reused pairing code | `test_pairing_code_is_single_use`, `test_reused_pairing_code_is_denied` |
| Expired pairing code | `test_expired_pairing_code_is_rejected` |
| Bad Origin | `test_bad_origin_is_rejected` |
| Oversized or malformed frame | `test_oversized_frame_is_rejected`, `test_malformed_and_unknown_fields_are_rejected`, `test_oversized_frame_closes_or_errors` |
| Lockout after repeated failures | `test_lockout_after_repeated_failures` (store and HTTP) |
| Observer RELEASE denied | `test_observer_release_is_denied`, `test_observer_release_is_denied_over_websocket` |
| E-STOP release does not resume a held drive | `test_estop_release_also_halts_drive`, `test_hold_is_rejected_while_estop_is_latched` |
