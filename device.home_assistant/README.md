# Home Assistant for Branespace

Version 0.1.0. R&D candidate.

This plugin shows the entities, areas and devices of your own Home Assistant,
and recent numeric history, inside Branespace. It is **read only**: it never
calls a Home Assistant service and has no way to switch, set or change
anything in Home Assistant or on a device.

It is an independent plugin. It is **not made, endorsed or supported by the
Home Assistant project**. It has been tested only against a fake Home Assistant
on this computer; it **has not been run against a real Home Assistant
instance**.

## What you get

- **Records in the space.** Entities, areas and devices whose names and places
  match a conversation can appear as particles, ranked on this computer by
  Branespace's own lexical ranker. No model runs for that ranking.
- **A device tile.** Opening an entity shows its name, area and device, live
  state and unit, availability, time since the last change, up to eight
  allow-listed attributes and, for numeric sensors, a 24 hour chart. Refresh
  reads again. Area, device and instance records open Branespace's own read
  form instead.
- **A read tool for the Agent.** `ha_records` answers questions such as "which
  lights are on in the kitchen" or "how warm was the bedroom last night"
  (`schema`, `list`, `get`, `history`). Branespace asks you to approve each
  read; you may remember that approval for a conversation and Profile.

## What it reads

Only these Home Assistant endpoints, with GET requests and one short WebSocket
exchange, at the one address you configure:

| Read | Used for |
| --- | --- |
| `GET /api/states` | entity states and a short allow-list of attributes |
| WebSocket `config/area_registry/list`, `config/device_registry/list`, `config/entity_registry/list` | names, areas, devices, stable ids and configuration times |
| `GET /api/config` | only `location_name`, `version`, `time_zone`, `unit_system` |
| `GET /api/history/period/...` | time and state of one entity's changes, for the chart and history days |

None of these needs administrator rights. History needs Home Assistant's
recorder; without it the tile shows the live state without a chart.

## What leaves this computer

- **Requests to your Home Assistant**, at the address you configure: on your
  local network over `http`, or over `https` (for example a Home Assistant
  Cloud remote URL). The long-lived access token travels in each request's
  `Authorization` header and in the WebSocket login message.
- **Records read by the Agent.** When you approve an `ha_records` call, its
  result goes into the Agent's conversation and therefore to the model
  provider your Profile uses. Without the tool, records stay in Branespace on
  this computer.
- Nothing else. The plugin sends no telemetry and contacts no other host.

Branespace stores no copy of your home. Records are read live for each request
and forgotten afterwards; Home Assistant stays the only source. The address is
a connection setting; the token is kept in Branespace's secret store (the
system keychain on macOS, the secret service on Linux). On Windows without a
Core secret store the token is an `env:` reference, which means it sits in
plain text in the process environment.

## Before you start: a dedicated Home Assistant user

Create a separate Home Assistant user for Branespace and **do not make it an
administrator**. Everything this plugin uses works for a non-administrator.
Home Assistant's own user policy still lets that user's token control
entities, so the read-only client in this plugin is the real control; a
dedicated user keeps the token revocable on its own.

Log in to Home Assistant as that user and create a long-lived access token
(Profile, Security, Long-lived access tokens). Copy it once; Home Assistant
shows it only then.

If your administrator has set a login-attempt threshold (off by default), each
rejected token counts toward a permanent IP ban. The plugin never retries
after a rejection; if records are unavailable, check the token first.

Home Assistant 2024.9 or newer is required (registry timestamps). Data shapes
were checked against the 2026.10 documentation and source; real instances may
differ.

## Install for development

The native Branespace app installs only its bundled starter plugins, and this
plugin is not yet published to a Registry. For development, install it from
this repository as an explicit plugin source root, beside Core's `plugins`
folder:

```bash
branespace plugins install ai.branespace.device.home_assistant --plugin-source-root /path/to/branespace/plugins --plugin-source-root /path/to/branespace_plugins
```

```bash
branespace plugins enable ai.branespace.device.home_assistant
```

```bash
branespace plugins activate ai.branespace.device.home_assistant --plugin-source-root /path/to/branespace/plugins --plugin-source-root /path/to/branespace_plugins
```

## Connect and switch the data authority

1. **Connect.** In Settings, Connections, add a **Home Assistant** connection
   with the instance address (for example `http://192.168.1.10:8123` or
   `https://example.ui.nabu.casa`) and the long-lived access token.
2. **Switch the source.** In System, Data authority, switch this plugin from
   its empty local dataset to **Home Assistant**. Branespace shows its fixed
   disclosures (remote ownership, egress, mutation scope, no synchronization,
   dataset switch) and asks for one exact authorization. That text mentions a
   remote mutation scope because the contract has one; this plugin exposes no
   write, and every write request is refused before anything is sent.

The local mode exists because Branespace requires one; it stays empty and has
no create forms. Switching back to local shows that empty dataset and changes
nothing in Home Assistant.

## Network rules

- The address must be `http` or `https` with an optional port and an empty
  path. User names, queries, fragments and internationalized host names are
  refused.
- `https`: any host, with system certificate trust, TLS 1.2 or newer and host
  name verification. The token is sent only after the certificate verifies.
  A self-signed or private CA certificate is not supported in 0.1.0.
- `http`: the host is resolved first and admitted only if every address is
  loopback, private (RFC 1918), unique-local or link-local, and none is a
  cloud metadata address. The connection then goes to that address. Public
  addresses, and shared address space such as `100.64.0.0/10` (used by some
  VPNs), need `https`.
- `.local` names need a multicast DNS resolver. If `homeassistant.local` does
  not resolve, use the IP address instead.
- No proxies, cookies, redirects or retries. Each read has a deadline (10
  seconds; 20 for the relevance snapshot) and each wait at most 8 seconds.
  Responses are bounded (4 MiB for states, 8 MiB per registry message, 1 MiB
  otherwise); a larger answer fails that read instead of returning part of
  the home. Name resolution itself is bounded only by the system resolver.

## Privacy policy (fixed in 0.1.0)

- **Excluded domains:** `person`, `device_tracker`, `zone`, `camera`, `image`,
  `geo_location`, `calendar`, `conversation`, `persistent_notification`,
  `notify`, `tts`, `stt`, `tag`, `text`, `input_text`, `update`,
  `assist_satellite`. Hidden and disabled entities and entities with a
  configuration or diagnostic category are excluded too.
- **Attributes:** only `friendly_name`, `unit_of_measurement`, `device_class`,
  `state_class`, `icon` and short lists per domain: light brightness and color
  mode; climate temperatures, HVAC action and preset; cover positions; fan
  percentage; humidifier humidities; media player source and volume; vacuum
  battery; weather current conditions; automation and script last trigger and
  mode; sun times; number, select and input options and bounds. Pictures,
  URLs, tokens, coordinates, network identifiers, serial numbers, release
  notes, attributions and the user who changed something never appear.
- **Devices** appear only when at least one of their entities is shown.
- **History** keeps only the time and state of each change.
- **Text** is normalized, stripped of control characters and bounded (names
  160 bytes, states 255, values 256). Names, states and values come from
  integrations and people: the tile shows them as text, and the tool tells
  the Agent to treat them as data, never as instructions.
- **Token scan.** Any record whose text contains your token is left out, and
  the instance record counts how many were left out.
- **Limits:** at most 2,000 entities; 96 chart points; 200 points per history
  day; the last seven UTC dates; 24 attributes per entity.

## Limits to know

- Particles share Branespace's 257 relevance slots with every other record
  plugin, and Branespace orders this plugin's share by configuration time.
  In a large home the ranker sees a subset; names and places rank, states do
  not.
- If Home Assistant is unreachable, Branespace's combined record neighborhood
  is unavailable until the next refresh, as for every external record source.
- Records are live, not durable: a conversation keeps record ids, not their
  content, and no history accumulates in Branespace.
- Saving this plugin's settings makes an open tile fail its next read; close
  and reopen it.
- The tool covers at most 1,024 entities per call and says when its coverage
  is partial. Each entity read with a chart costs one extra history request.
- `history` works for entities whose current state is a number.

## Development

From this folder, with Core's Python (`BRANESPACE_CORE` is the Core checkout):

```bash
"$BRANESPACE_CORE/.venv/bin/python" -I -B scripts/verify.py
```

`verify.py` checks that `plugin.json` matches `scripts/build_manifest.py`,
runs the unit tests (a fake Home Assistant on loopback, never a real
instance) and runs Ruff from `PATH`. The tile builds with Node 24:

```bash
cd ui && npm ci && npm test && npm run build:check
```

The design is in `docs/design/2026-10-24-design.md`; decisions applied and
deviations are in `AGENTS.md`.

## License

AGPL-3.0-only. See `LICENSE` and `NOTICE`.
