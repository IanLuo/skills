# cred — where the passphrase can come from

Status: researched 2026-11-22 on macOS 26.6.2. The cheap mitigation below is
implemented (2026-12-06): `cred acl` and `cred acl reset`. **Option A, GPG plus a
GUI pinentry, is the next unlock path — documented here, not implemented.** This
page records what was ruled out and why, so a later session does not re-run the
same tests.

## The two problems this answers

1. `cred remember` stores the passphrase in a Keychain item created with `-T ""`.
   Every window therefore raises the system ACL dialog, and that dialog offers
   **Always Allow** — a permanent, silent grant to whichever process asked. The
   button **cannot be removed**. A file-based keychain item has only two endpoints:
   `-T app` (trusted, silent forever, worse) and `-T ""` (this dialog). There is no
   "prompt but disallow Always Allow".
2. On a machine without `security` (any Linux), an agent has no non-TTY way to
   approve a read. The vault file, the holder, the allow-list and the scrub are all
   portable; only the passphrase source is not. So `cred` is unusable *to an agent*
   there, while a human at a terminal can still drive it.

## The constraint that decides every option

The store was never the scarce resource — **a human approval that survives having
no TTY is**. macOS offers exactly three surfaces:

| # | surface | usable here? | why |
|---|---|---|---|
| 1 | `securityd` ACL dialog | yes | file-based keychain; carries the unremovable Always Allow |
| 2 | LocalAuthentication sheet (Touch ID) | **no** | needs `keychain-access-groups`; AMFI kills the binary — tested, see below |
| 3 | an app's own GUI dialog | yes | 1Password, `pinentry-*`, `osascript` |

Every option below resolves to #1 or #3. Nothing reaches #2.

## Ruled out, with evidence

### Data-protection keychain + `SecAccessControl(.userPresence)`

This is the only Apple-native store with no "Always Allow" (there is no trusted-app
list, only a LocalAuthentication sheet). A spike tool was built and signed six ways:

| signature | result |
|---|---|
| unsigned | `-34018` `errSecMissingEntitlement` |
| ad-hoc, no entitlements | `-34018` |
| Apple Development cert, no entitlements | `-34018` |
| ad-hoc + `keychain-access-groups` | SIGKILL (AMFI) |
| dev cert + `com.apple.application-identifier` + `keychain-access-groups` | SIGKILL (AMFI) |
| dev cert + `com.apple.developer.team-identifier` + `keychain-access-groups` | SIGKILL (AMFI) |

`keychain-access-groups` is a restricted entitlement: AMFI kills a binary carrying
it without an *embedded* provisioning profile. So this route needs `cred-run` to
become a signed `.app` bundle with a profile. Also, per Apple's TN3137 the
`SecKeychain` API — which `security` uses — always targets the file-based keychain,
so `cred.sh` would have to stop using `security` at all.

### Passwords.app

A GUI over the data-protection keychain (iCloud Keychain), which is the same store
as above. Items are scoped to Apple's own access groups — `com.apple.password-manager`,
`com.apple.cfnetwork`, `com.apple.webkit.webauthn` — and an access group cannot be
joined by another team's code. `security help` on 26.6.2 lists 40+ subcommands and
none touch it; the only supported way out is File → Export All Passwords, an
unencrypted CSV gated by Touch ID. Structurally closed to any third-party process.

### Secure Enclave key with user presence

Same entitlement, same AMFI kill. Not an escape from #2.

## Options still open

### A. GPG + a GUI pinentry (the file-based route) — the chosen next step

**Decided 2026-12-06, not implemented.** This is the next unlock path: it drops
the Always Allow button completely (there is no trusted-app list in the way), it
keeps the passphrase cache in RAM only, and it ports to a Linux agent with a
logged-in desktop. Everything below is the design, to implement as one change.

`gpg-agent` + `pinentry-mac` gives what cred needs: a GUI dialog that any process can
trigger with no TTY, a passphrase cache **in RAM only**, and nothing but GPG files at
rest. `gpgconf --kill gpg-agent` is an instant `cred lock`.

- `default-cache-ttl` defaults to 600 s and resets on each access; `max-cache-ttl`
  defaults to 7200 s and is an absolute cap. Set `max-cache-ttl 300` for cred's window.
- `no-allow-external-cache` in `gpg-agent.conf` withdraws the one disk-writing path:
  pinentry may only use an external cache if the agent sends
  `allow-external-password-cache`. That is what puts the "Save in Keychain" checkbox
  on the dialog (and "Save passphrase using libsecret" on `pinentry-gtk-2`).
- `pinentry-mac` is Cocoa/macOS-only, but the architecture ports: the same upstream
  project ships `pinentry-gnome3`, `pinentry-gtk-2`, `pinentry-qt`, `pinentry-fltk`.
  `gpg-agent` selects one via `pinentry-program`. A GUI pinentry needs a live desktop
  session, so Linux agent-safety holds only for a logged-in desktop, not over SSH.
- Change to cred: `ENC`/`VDEC` use `gpg --encrypt`/`--decrypt`; `keychain_pass`,
  `passphrase` and `remember` are deleted. Profiles, holder, `@secret`, allow-list and
  scrub are untouched.

### B. `osascript` hidden-answer dialog, keep `openssl`

`display dialog … with hidden answer` is a GUI prompt that works from a TTY-less
process, ships with macOS, and stores nothing. About ten lines: replace `read_secret`
when there is no TTY. Same property as A, no new dependency. Its weakness is the one
the SKILL page already admits — the dialog is drawn by cred, so an impostor can draw
an identical one; it cannot be bound to the requester.

### C. 1Password as the passphrase source

The only option with a **fingerprint**, and its approval is per session, never a
permanent grant. Requires the holder to resolve `@secret` **at window open, not per
`cred run`** — 1Password's app-integration session binds to a terminal window, so a
TTY-less agent gets a biometric prompt *per call* otherwise (there is an open 1Password
feature request for exactly this). Costs a cloud dependency and puts 1Password's own
cache in the trust path.

## Verify before implementing

- Does `pinentry-mac` honour `no-allow-external-cache`? `pinentry-gtk-2`'s source
  visibly does (`#ifdef HAVE_LIBSECRET if (ctx->allow_external_password_cache && …)`);
  pinentry-mac's `canUseKeychain` is *presumed* to derive from the same option, but its
  current source was not read.
- Does `pinentry_mac` from nixpkgs install cleanly on darwin? `brew` is absent on the
  reference machine; `nixpkgs#pinentry_mac` is the route (reported as 1.3.1.1 by a package
  index, not installed here), and the repo rule is
  that the flake owns the recipe.
- Is a Keychain item's **trusted-app list readable without an approval**? **Yes —
  measured 2026-12-06.** `security find-generic-password` (no `-w`) returns the
  keychain path and attributes with no prompt, and `security dump-keychain -a`
  returns the ACLs with no prompt; only the item's data is gated. `security` has
  no per-item ACL dump, though, so the check walks the whole keychain: 287 items
  took ~2 min (132 s measured) on the reference machine after the early exit
  once the item is classified. Implemented as `cred acl`; the cost is why it is
  an audit verb rather than a per-command step.

## The cheap mitigation (implemented 2026-12-06)

Whatever the passphrase source, "Always Allow" clicked by accident makes every
later read silent and permanent. Two verbs make that visible and reversible:

- `cred acl` — read the item's trusted-app list, exit non-zero if it is non-empty.
- `cred acl reset` — verify the passphrase, delete the item, re-add it with `-T ""`.

That does not remove the button. It turns it from silent-and-permanent into
visible-and-reversible, which is the same trade the SKILL page already makes for the
dialog itself: a prompt cannot be made unforgeable, but it can be made auditable.

The GPG route in option A removes the item, and with it the button and this check.
That is the reason to take it, not just a nicer dialog.

## Evidence boundary

Observed on this machine: the six signing results, the absence of any `security` verb
for the DP keychain, the absence of `gpg`/`op`/`bw`/`keepassxc-cli`, the one Apple
Development identity; on 2026-12-06, the prompt-free `find`/`dump-keychain -a` reads
and the ~120 s whole-keychain ACL dump. Read from source or upstream docs: the
pinentry protocol's `allow-external-password-cache` condition, `gpg-agent`'s cache
defaults, `pinentry-gtk-2`'s checkbox guard, `passwords.app`'s access groups, TN3137.
Inferred, not verified: pinentry-mac's handling of `no-allow-external-cache`; whether
a GUI pinentry behaves correctly when the caller has no controlling terminal.
