---
name: render
description: Call Render's API or manage a Render-hosted service — read or set environment variables, list services, trigger a deploy through a deploy hook, check deploy status, or edit a render.yaml blueprint. Use when a task mentions Render, onrender.com, a deploy hook, a service's env vars, a blueprint sync, or "deploy to Render". Do NOT use for Fly, Railway, Heroku, Kubernetes, or local compose stacks.
metadata:
  audience: personal
  domain: deployment
---

# render

Render's REST API lives at `https://api.render.com/v1` behind one bearer key.
Most mistakes here are not syntax: they are privilege spent too wide, or a
secret copied into a transcript. Read the two traps before the first call.

## Credential

Profile `render` holds `RENDER_API_KEY`; `allow = curl`. Load the `credentials`
skill for the contract. The key never goes on argv, so let curl read its own
environment (needs curl ≥ 8.3):

```bash
cred run render -- curl -sS --variable %RENDER_API_KEY \
  --expand-header 'Authorization: Bearer {{RENDER_API_KEY}}' \
  'https://api.render.com/v1/services?limit=50'
```

`-H "Authorization: Bearer $RENDER_API_KEY"` does not work: the shell expands
`$RENDER_API_KEY` before `cred run` sees it, and an empty header goes out.

The key is **workspace-scoped**: it can read every env value in the workspace,
and Render offers no read-only or per-service variant. Treat it as a session
key — use it, then revoke it. For deploying, a deploy hook is the smaller
grant, so prefer the hook.

## Trap: env-vars returns secrets in plain JSON

`GET /v1/services/{id}/env-vars` returns each `value` in clear text, unlike
most hosts that mask secrets. Piping it to a reader puts database URLs and
encryption keys into the transcript, and a credential scrubber cannot catch
them — they never passed through the vault. Reduce to names first:

```bash
... '/v1/services/SVC/env-vars?limit=100' |
  python3 -c 'import json,sys
for e in json.load(sys.stdin):
    print(e.get("key"), "set" if e.get("value") else "empty")'
```

The endpoint lists only variables set on the service itself; variables from a
linked environment group do not appear.

## Deploy

Prefer the service's own hook, copied from its Settings page:
`POST https://api.render.com/deploy/srv-XXXXXXXX?key=YYYY`.

| status | meaning |
|---|---|
| 200 / 201 | accepted; body is `{"deploy":{"id":"dep-..."}}` |
| 400 | malformed request, usually a bad `imgURL` |
| 401 | the key in the query string is missing or wrong |
| 404 | Render does not know that `srv-`/key pair — re-copy the hook |

For an image-backed service, pin the exact bytes with
`--get --data-urlencode "imgURL=<registry>/<image>@sha256:..."`. Omit `imgURL`
and the hook deploys whatever the blueprint's `image.url` names.

Use the API key only for what a hook cannot do: reading services, reading or
writing env vars, triggering and polling deploys.

## Blueprint facts that waste an hour

- `render.yaml` creates nothing by itself. A new service appears only on a
  **blueprint sync**, and only from the repo's default branch.
- `image.url` is resolved while the blueprint is validated, so a tag that does
  not exist is a sync error for the whole file ("image ... not found"). Point it
  at a movable tag such as `:stg` that promotion re-points.
- `sync: false` means "entered in the dashboard, never overwritten by a sync".
  A committed `value` is overwritten on every sync.
- Free workspace: 750 instance hours total, no shell and no SSH, 15-minute
  spin-down. A static site (`runtime: static`) is not an instance and costs
  none of those hours, which is the only way to add a third service to a
  two-service free fleet.

Static sites build from the repo with their own toolchain, so their bytes are
not the ones a CI release produced. If a repo builds with `engine-strict` or a
pinned Node, set `NODE_VERSION` on the site or the install fails.
