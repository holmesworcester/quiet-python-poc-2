# Quiet Protocol Design Draft

A minimal, flexible framework for secure, p2p, local-first team collaboration apps like chat, Trello, etc.

It consists of the following parts:

## Database

A standard relational database with the features of SQLite, including WAL-mode and in-memory tables.

## Network Transport

Listens to an incoming socket for [Events](#events), adds them to an `incoming` table in the database with a `received_at_ms` time and additional transport-specific metadata (e.g. `origin_ip` or `origin_port`). 

Drains an `outgoing` table containing outgoing [Events](#events) with additional transport-specific metadata (`destination_ip` and `destination_port`) and a `due_ms` time for sending and sends all `due` events to their respective addresses and ports.

## Tick

The `tick` function runs a single round of [Handlers](#handlers) for all [Events](#events) as needed by the application. 

An application might run `tick` via an API call several times per second.

## Events

Events are small amounts of data corresponding to user actions or protocol feature. All shared application state is represented as an Event.

All data sent over the wire is also represented as an Event. (Events can be size-limited so as to fit over the wire in the chosen transports.)

Every event has an Event Type, which are tailored to a product's needs by application developers.

## Projections

Projections are a synthesis or mirror of Events into our database, in whatever forms are most useful for presentation, validating incoming events, generating more events, syncing data over the network, and so on. 

We take care to ensure that whatever order an Event Set arrives in, its Projections (the values in the database) will be identical. In this sense the Event Set and its projections are a Conflict-free Replicated Data Type (CRDT).

We embrace CQRS and Projections are not written to directly based on user actions; instead, [Commands](#commands) create Events for user actions which are then validated/projected by [Handlers](#handlers).

## Handlers

Each Event Type has an associated `handler.json` for events of that type. Event Types are an array of tuples: [`type_hex`, `type_name`, `handler`] named in an Event Registry. 

Handlers include everything needed to create or process Events of an Event Type, ensure correctness, and update Projections.

Handlers include a **validator**, one or more **commands** , a **job**, and a series of language-agnostic **tests** expressed in json.

TODO: add examples

#### Validator

A Handler's Validator is run by the `tick` API call, periodically called by the application as needed. It validates an incoming event and updates Projections, often relying on data from existing Projections to do so.

##### Unblocking Dependencies

Some events may fail to validate because of a missing dependency (an attachment for a message we don't have, e.g). We use a Projection to mark these events `blocked`.

Validators can query this projection to see if a newly-validated Event has "unblocked" any new events. If so, the Validator marks them `unblocked` so they can be validated in the next `tick`.

#### Commands

Commands are used for creating new events, e.g. upon a Job or an API call from the frontend to add or write new data. 

It would be inconvenient for the frontend if the API call had to include all the parameters needed to create the event(s), so commands will also often rely on data from existing Projections.

##### Why Commands Depend on Projections

Imagine an API call that sends a message with a large file attachment. The API call will offer the greatest simplicity for the frontend if it accepts the message contents and a file path. However, the file is larger than the event size permitted by our [Set Reconciliation]() protocol. Therefore to send a message it must create many events.

Now imagine the message is encrypted to a set of `peer-id`s. The frontend will be simplest if it can provide some identifier for that set (for example a `channel-id` or `chat-id`), so it will be necessary to calculate what group secret corresponds to the `channel-id` to create the message. This implies reading events of another type (channels, add-to-group grants).

If no suitable group secret is available, for example if a peer has just been removed from the group, it will need to create a new secret and encapsulate it to all still-member `peer-id`s along with the events for the message. This implies creating events of another type, encapsulated keys, probably by calling another Command for that even type.

Extracting this data from the Event Set directly duplicates the work of projection and would often be much less efficient, so we rely on projections.

#### Job

Some Event Types have functionality that must be run periodically, like ephemeral keys that must be replenished, or sync requests that must be sent. These run on `tick` and call one or more Commands, which themselves are responsible for exiting if it is not the appropriate time to run.

#### Tests

Tests check that, given existing Projections:

1. The Validator updates projections for incoming events correctly, no matter what order they arrive in.
2. A Command with returns the correct Events for given parameters.

Tests do this by describing given/then conditions in JSON, which a separate test runner then asserts on, with subset matches.

#### Portability

Handlers should be language agnostic. All helper functions should be separate from `handler.json`. This makes them language-portable.

Event Types and Handlers can also be portable between applications. A nice future refinement would be to include a list of dependent event types, i.e. other types that this event requires to function, if any, e.g. a `channel` type required by a `message` type.

## Building a Network

Now we can use [Handlers](#handlers) to build a simplistic peer-to-peer network. In each step we will add and modify Handlers.

We will leave out their helper functions but include realistic tests.

### Minimal Functional Network

For a minimal network, consider these stubbed Handlers for the Event Types `key`, `address`, `message`, where key is a pre-shared symmetric key, `address` is an IP address, and `message` is a message, signed with a `peer-id`, the public key of a keypair each client creates when it joins the network.

(TODO: add handlers with comments describing what the commands and jobs do.) 

### Simulating the Network

We can simulate the network on a single client running `tick` repeatedly, with a `network_transport_simulator` that loops `outgoing` back into `incoming`. 

(Add comment about the invite data going out-of-band from Alice to Bob)

### Disappearing Messages

For disappearing messages, can add a `ttl` to `message` and delete expired messages. A `messages` job can delete disappearing messages at the appropriate time.

(Show how a job deletes messages and that we can test this)

### Multiple Networks

We can add a key hint to the `psk` and then participate in multiple networks. The `hint` can use an HMAC to reveal nothing about the network an observer. 

(Show the new type and test showing it can differentiate.)

### PAKE invite links

Rather than a `psk` that can never change, we can add a Keybase-inspired joining process, `invite`, `user`, `key`, and `remove-user` events.

(Show in the commands and tests how `invite` and `join` and `remove` work, and how fresh `key` events get created when users have been removed. Keep `message` but encrypt to the secret in `key` instead.)

### Unblocking Blocked Messages

Sometimes a `message` will arrive before we receive its corresponding `key`. We can handle this by marking the `message` as `blocked` and then finding and unblocking it later when a new valid `key` event arrives.

(Show how the validator for `key` looks for `message`s that are potentially decryptable and unblocks them for validation on the next `tick`.)

### Sync

How do peers get messages if they are offline? We can add proper syncing with `sync-request` and `sync-response` events.

(Describe in comments how the `sync-request` uses a bloom filter and a salt to express what events it already has, and that `sync-response` sends all events that don't match. Show that the `sync-request` event is forgotten by the recipient, who just generates the response. Show how the response can be spread out over the next few seconds by `due_ms`.)

`sync-response`s can be size limited according to the needs of the network transport.

We present a more refined and efficient `sync-request` event later in the document.

### Transit-Layer Encryption

Sending the raw event ciphertext reveals too much to a network observer. We can add Transit-Layer Encryption by including an ephemeral secret in `peer-request`, encrypted to the `peer-id` in the `address` of the peer we are sending to.

Every `sync-response` can be encrypted to that secret, with a hint.

(Add note that the secret can be discarded.)

### Forward Secrecy

We can prevent a network-surveilling attacker from being able to decrypt messages later (e.g. after compromising a device) by adding `ephemeral-key` events and encrypting `key` and `sync-request` events to `ephemeral-key` instead of `peer-id`.

In future iterations we will show how to tighten the forward secrecy guarantee and extend it to deleted messages.

(Show how the ephemeral key is deleted. We don't want to tackle `rekey` yet so let's just delete `ephemeral-keys` in a job once all events that used it have been deleted. Show how we replenish both long-lived and very short-lived `ephemeral-key`s and use the appropriate ones (very short for transit, and ones close to a message's `ttl` for messages.) 

### Hole Punching 

Most clients behind NATs should be able to connect to each other with help from another participant in the network. We can do this with an `intro` event naming two `peer-id`s and their correct external ip address and port information.

We can make our `network-transport-simulator` more realistic to model NAT behavior for some peers. If an address is in a certain subnet it treats it as behind a hole-punchable NAT and behaves accordingly. Addresses behind another subnet behave as if behind a non-hole-punchable NAT. Typical ip addresses and ports behave as if publicly reachable. 

(Show how the `intro` lets two peers respond. Show the additional realism in `network-transport-simulator`.)

### Messages With Attachments (Blobs)

We can send attachments like images or videos by splitting them into `slice` events identified by a `blob-id` in a `update-message-attachment` type. The `blob-id` is a hash of the file and verifies it. 

(Show we store these events in the database sequentially for quick access, and this is the one case where we prefer directly processing events instead of projection, due to the storage cost of duplication. Show the command for assembling blobs. Show how slices are pending until the message that arrives.)

### Sync With Windows

The existing `sync-request` does not scale past a few thousand messages. (TODO: verify this) To make it more performant we add a `window`, a hash prefix that focuses the `bloom` on a range of events only, to get a low enough false-positive rate. It also does multiple passes.

(Show how this works, and how we store the window state for each peer we are syncing from.)

### Lazy Loading

To sync the most recent messages, or only sync auth-relevant messages, we add `lazy-sync-request`.

(Show how `cursor` works and how )

These trigger the same `sync-response` event as `sync-request` but focus on the latest messages (give a `cursor`) or auth-related messages only, respectively.

### Auth Sync

Events related to group membership, such as `remove-user`, may be more important to receive early than other events.

### Blob Sync

We may sometimes want to prioritize a specific blob, e.g. an image in the current view or a large file. 

(Show how the prioritization is stored in Projections, how a Job sends `blob-sync` requests for prioritized blobs, and show how the prioritization times out appropriately depending on an optional `timeout` in the Command parameters.)

### Download Progress

Download progress can be stored in a Projection, updated as we receive `blob-slice`s. 

(Show how validation does this)

### Merkle Blobs

For download progress that cannot be spoofed by a malicious peer we can introduce Merkle blobs where each `blob-slice` includes a merkle proof to self-validate as belonging to a `blob-id`.

(Show this enhancement)

### Groups

For private channels, users need to be able to have private groups. For monotonic ("add only") groups with eventual consistency we introduce a `group` event. Its hash is the `group-id` and `group` events have no Event-layer encryption to avoid catch-22's and concurrency issues.

(Show how group events are validated to enforce that only members can add other members)

### Fixed Groups

We may want to have groups whose member users cannot change in ways that surprise us. For that we introduce `fixed-group` that names a small set (max 20) users by `user-id` (hash of `user` event.)

(Show how it's validated and projected.)

### Admin Group

We may want admins with special status in a network for limiting the power to remove users. We do this by having the network creator make an initial `group` event whose members are `admin`. The `group-id` is built into the `invite` event data and `user` event so that all users confirm they recognize the same group of admins. 

(Show how senders distribute the correct wrapped `key` to all known group members and generate a fresh `key` when we remove users.)

### Linking Multiple Devices

Users work on multiple devices, so we introduce a `link-invite` event that lets users link multiple clients and works just like `invite` but limited to inviting new peers to join *as the same user*. 

(Show how this works)

### Channels

Channels are a standard Slack-like feature and we can create them with `channel` events, naming a `group-id`, a `channel-name`, and a `disappearing-time`. Its `event-id` is its `channel-id` and the Event Layer encryption is to group members.

Show how:

- All channel messages use the latest known `disappearing-time` (default 0 for permanent.) Backend generates `ttl`. 
- Only members of the admin group can create channels; `channel` events are checked for signing by an admin. 

### Updating Channels

Show how:

- Network Admins can issue a `channel-update` to change `channel-name` or `disappearing-time`.
- Messages include `channel-id`.

### Deleting Channels

Show how:

- Deletion is possible with a `delete-channel` event naming the `channel-id`.
- Only admins can delete normal channels, but any member can delete a `fixed-group` channel (DM, e.g.). 
- To be sure that all messages in the channel are deleted the `delete-channel` event must last forever.

### DMs

Show how:
- DMs (individual and group DMs) are a channel with an empty name and a `fixed-group-id`. 
- To remain Slack-like, application frontends should query the list of existing DMs and guide users towards reusing existing DMs.
- Unlike channels with a `group-id`, channels with a `fixed-group-id` can be deleted by all members with a `delete-fixed-channel` event.
- Show how this is validated and projected

### Unread Counts and Read Receipts

Modern messengers sync unread counts across devices and many share read receipts. To achieve this, we can create `seen` events when viewing new messages, naming a `channel-id`, `viewed_at_ms` timestamp, and a `message_id`, encrypted to channel members.

Show how:
- `seen` events must come from members of the channel. Validation: Signer in channel; message exists with created_at_ms <= viewed_at_ms. TTL matches channel's disappearing time.
- Backend computes per-user/channel: `last_seen_message_id` (from latest seen event), `last_seen_at_ms`. Unreads: Messages > last_seen_at_ms (fallback) or > last_seen_message_id.

TODO: we're mixing channels and fixed channels here, clean this up.

### Hiding Messages from Users

Users sometimes need to subjectively hide messages from another user (also called "block" but we avoid that term because it's overloaded here.) They do so with a `hide-user-for-me` event naming a `user-id` encrypted to all their own peers. When another user is blocked, messages are invisible, and their user status displays "hidden".

Show how:

- Projections track which users are hidden for a given peer
- Hidden status syncs across all devices and is encrypted only to those devices
- `hide-user-for-me` events are considered auth events for priority sync with `sync-auth`.

### Updating Events

TODO: break these out as separate event types. 

We must update events, e.g. to edit a message, add attachments, give a `user-id` a username (or change it), add unfurl metadata to a message, update a profile image, or change a setting. To do so we create `update` events that name an `event-id`, specify an `update-type`, and include a `global-count`, along with the type-specific update content.

- `global-count` increments the highest known `global-count` by 1 and the highest value "wins", with highest `event-id` as an arbitrary tiebreaker.
- In general we mark orphaned updates as "blocked" in our Projections, though some updates (e.g. `update-message-text`) may be validated immediately if otherwise correct.

The root `event-id` must be repeated outside the [Event-layer Encryption](#Event-layer-Encryption) so that deleting the root event can delete all updates, even updates that are not known, even by peers that cannot decrypt them.

Updates must be done by a peer linked to the same `user-id` as the original event.

### Deletion

All peers delete events upon `ttl` expiry. To delete a message, peers can create a `delete-message` event naming the event `id`. `delete-message` events are typically only valid if signed by the same `user-id` that wrote the message. For messages in a `group` (but not in a `fixed-group`) admins can also delete all messages. 

Two rules: 1. Delete all existing events or updates when you get a `delete-message`. 2. Delete all new events or updates for already-received `delete-message` events.

For perfectly reliable deletion, `delete-message` events should last forever. In practice, the `ttl` can be sufficiently greater than the event it deletes so that it always outlives its deleted events.

(Show how handlers enforce these rules)

Blob-related `slice` events may be unknown when the blob root event is deleted. Unknown blobs are deleted via "cryptographic shredding" once the originating event has been deleted, and again once their `ttl` arrives.

### Forward Secrecy for Deleted Events

(Show all this working)

We may delete messages long before they expire, so deleting expired `ephemeral-key`s is not sufficient for protecting deleted events from a server-compromising adversary who later compromises a device too. But we cannot delete the `ephemeral-key` used to wrap `key` and the `key` event itself without destroying the ability for an offline or partitioned peer to subsequently receive the message.

One solution is to re-key all not-yet-deleted deleted events to a new key, by creating `rekey` events that are accepted in place of the original events provided they have identical contents. 

When events are deleted or expire, we mark their associated keys and prekeys (the prekeys their keys were encapsulated to) as "must purge".

Periodically, in one atomic transaction, we create `rekey` events for all *not deleted* events associated with the to-be-purged keys and prekeys, encrypted deterministically to the "clean" (not being purged) key whose `ttl` is minimally greater than the event `ttl`. We then purge the problematic keys and prekeys.

```
new_rekey_ciphertext = seal(new_G, deterministic_nonce = HASH(original_event_id + new_key_id), original_plaintext).

/* scrub working key material */
sodium_memzero(new_G, sizeof new_G);
```

Any `rekey` event whose contents are identical to the original event is valid, and valid `rekey` events replace the original event in every way. If different `rekey` events point to the same event, peers choose the one using the key with the closest (but greater) `ttl` and discard the other. 

Peers that cannot decrypt the original event will not be able to validate `rekey` events; eventually they will expire from the buffer.

Rekeying is more performant if `key` events are not re-used across channels, and if `prekey` events are not re-used by `key` events.

#### Out-of-scope: Forward Secrecy for Not-Yet-Purged Events

Unlike Signal or MLS, we do not pursue Forward Secrecy for not-yet-purged events, since "Slack-like" users typically share historical chats and files with newcomers, and since any device compromise would also compromise these not-yet-purged events.

### Optional Servers

It is good if users can add a server: most people need a level of performance and reliability that exceeds what is *currently* possible with a peer-to-peer network, especially on iOS devices (where apps cannot run in the background.) 

For simplicity it is desirable that servers are just another peer running the same protocol and code.

We add servers with a normal invite link. The blob associated with the `invite` PAKE event can include the server's `address` event. (Peers that see the PAKE can then connect to the server, which is more reliable.)

The invite PAKE is provided to the server out of band. At this point the server can request payment, account creation, ToS and Privacy Policy approval, or CAPTCHA out of band.

If privacy from the server is not desired, we create a "member" role tag and encapsulate keys to it.

For reliability across a range of networks, peers can connect to servers over conventional transports such as WebSockets or [QUIC Streams](https://quic-go.net/docs/quic/streams/)

Only users in the admin group can add servers.

#### Sync Server

A sync server will sync events without being able to decrypt them (because it is not added to the groups that all messages are sent to). This is helpful for fetching the contents of mobile push notifications reliably, for example.

For limiting data retention on the sync server, users might send with a reduced TTL. (Or, if users want permanent retention on the sync server, a "forever" TTL.)

Communities can add multiple sync servers for increased uptime, backup, censorship resistance, or other reasons.

#### Push Notification Server

Communities can add an optional push notification server to deliver push notifications via Apple, Google, and others. The push server can run as the same peer as the [Sync Server](#sync-server), or a separate one.

After the Server joins the community, admins can create a `push-server` event naming its `user-id`. Other peers send events to the push server, encrypted as DMs. The event types are `push-register` to register a push token (contains an Apple/Google-provided token) and `push-mute`/`push-unmute` (containing a `group-id`) to mute/unmute notifications. These are encrypted to the service's `prekey`s. 

The Server bases its state for each peer on events with the highest count, and sends notifications to each registered peer token for all unmuted groups.

The `push-server` event can specify security settings, such as whether push notifications should include the `event-id`, the entire corresponding event, or be empty and just wake up the device.

Our sync protocol and backend must be fast enough and memory-efficient enough to run in a background notification app extension, at least over an HTTP transport.

## API Recommendations

An API is left out of the scope of the framework: implementers can wire up an API to read from Projections and run Commands as needed. 

In both cases, it is recommended that Commands and Projections go as far as they can to meet the needs of the frontend. Handlers should do as much heavy lifting as possible, and the frontend should be a thin layer. To avoid consistency issues between the protocol backend and frontends we recommend frequent polling over complex frontend state management.

When necessary, the API can provide sockets to tell the frontend when to poll for updates.

# Implementation Recommendations

The Quiet Protocol's event handling is modular, with each event type in its own directory under `src/quiet_protocol/event_types/` (e.g., `message/`, `channel/`, hierarchical for subtypes like `message/update-message-text/`). Each type has a language-neutral `handler.json` (JSON spec defining commands, validator as command name, tests, dependencies, jobs as command names), and language-specific impl files (e.g., `create_message.py` for functions). Registration via `core/event_registry.py` scans for `handler.json` recursively, building a map of types (path-based name like "message.update-message-text").

Event storage in DB: Categorized as keys in db_state dict ('incoming_events', 'outgoing_events', 'blocked_events', 'unblocked_events', 'valid_events'). Tests check transitions via presence/absence in 'db_updated' subsets (specify full expected state for lists to test deletions/absences via strict length checks in subset_match).

Testing via unified 'tests' list in handler.json (JSON, declarative subsets for 'then'). Runner (`run_handler_tests`) executes with in-memory TestContext (db as dict, time_ms for timestamps/created_at/received_at_ms). Each test optionally includes a command (via 'command_name'/'params'); if present, runs the command (which may add to outgoing_events). Incoming events are permuted (all orders tested for identical end states, ignoring received_at_ms); if command present, permutations run before/after command. Runner advances state via looped `tick` calls (modes: until stable or fixed steps/frequency for job testing; defaults until stable at 100ms intervals). Assertions use subset matching (strict on list lengths to fail if items missing/extra, enabling absence tests via full expected lists). Labels for reporting PASS/FAIL. The runner uses the production `tick` function (shared core utility) for state advancement—`tick` runs all jobs (as commands; each decides if action needed based on db query), runs validator command on incoming/unblocked events across all handlers (command validates, projects if valid, unblocks dependents if deps met). Commands/jobs handle purging/deleting. Commands that create events import and reuse the validator command for consistency. This ensures tests mirror real client behavior.

Simplifications: there is only one kind of test though it has optional elements, db_state is a single source for all state (events categorized; check transitions via presence/absence in 'db_updated'), time_ms optional (defaults to 0 if omitted), jobs as simple array of command names (run every tick; test via commands).

### `tick` Function
The `tick` function is a production core utility (in `core/utils.py`) that advances time and processes items. It's used in the real client (called periodically by API/simulation) and in the test runner (looped for resolution in tests, e.g., until stable or fixed steps). It runs all jobs from all handlers (as commands; each job queries db to decide if due/action needed), runs validator command on incoming/unblocked events across all handlers (command validates, projects if valid, unblocks dependents if deps met). No separate purge (commands/jobs handle deletes). Here's the Python impl:
```python
def tick(now_ms, ctx):
    """
    Advance to now_ms and process items in production/test.
    - Run all jobs from all handlers (as commands; each decides if due via db query).
    - Process incoming/incoming-without-tl/unblocked: run validator command (validates, projects if valid, unblocks).
    - Params: now_ms (int; new time), ctx (context with db/registry).
    """
    ctx.time_ms = now_ms
    # Run all jobs (from registry; each command impl decides if action needed)
    for handler in ctx.registry.handlers.values():
        for job_name in handler.jobs:
            getattr(handler, job_name)({})  # Run with empty params; impl checks db
    # Process incoming/unblocked (run validator command across all handlers)
    to_process = ctx.db.get('incoming_events', []) + ctx.db.get('unblocked_events', [])
    for event in to_process[:]:
        handler = ctx.registry.get_handler(event['type'])
        if handler:
            validator_cmd = getattr(handler, handler.validator_command)  # Call the named validator command
            is_valid = validator_cmd(ctx.db, event)  # Assumes returns bool; handles projection/unblocking inside if valid
            if not is_valid:
                event_id = event.get('id', 'anon')
                ctx.retry_counts[event_id] = ctx.retry_counts.get(event_id, 0) + 1
                if 'blocked_events' not in ctx.db:
                    ctx.db['blocked_events'] = []
                ctx.db['blocked_events'].append(event)
            if event in ctx.db['incoming_events']:
                ctx.db['incoming_events'].remove(event)
            elif event in ctx.db['unblocked_events']:
                ctx.db['unblocked_events'].remove(event)
            if is_valid:
                ctx.db['valid_events'].append(event)
```
In tests, the runner loops `tick` with incremental now_ms (e.g., +100ms per step) until stable or for specified steps. Mock transport simulates network by draining outgoing_events (gated on 'due' <= now_ms), applying latency/loss, adding to incoming_events with received_at_ms in next tick.

### Complete Template for `handler.json` (with Comments)
This is a full, commented JSON template for a handler.json (e.g., for `event_types/message/handler.json`). It's language-neutral, defining the type's structure.
```json
{
  "commands": [  # Array of dicts: Each command the handler supports (impl in separate .py files)
    {
      "name": "createMessage",  # Function name (matches .py file, e.g., create_message.py); should call validator internally
      "params": ["channel_id", "text", "attachments"],  # Array of param names (for API/tests)
      "description": "Create a message event, optionally slicing large text"  # Optional desc
    },
    {
      "name": "validator",  # The command that validates and projects (if valid); unblocks dependents
      "params": ["db", "event"],  # Typically takes db and event
      "description": "Validate and project event if valid"
    }
    # Add more commands...
  ],
  "validator_command": "validator",  # String: Name of the command that handles validation/projection/unblocking
  "jobs": [  # Array of strings: Command names to run every tick (impl decides if due via db query; no interval)
    "purgeExpiredMessages",
    "replenishPrekeys"
  ],
  "dependencies": [  # Array of strings: Other event types required (for validation/unblocking)
    "channel",
    "key"
  ],
  "tests": [  # Array of dicts: Unified tests (command optional; process db_state via tick permutations)
    {
      "label": "create_message_happy_path",  # Optional; for reporting
      "given": {
        "db_state": {  # Dict for initial state (includes event categories)
          "channels": {"ch1": {"name": "General"}},
          "messages": [],
          "incoming_events": [{"type": "dep1"}, {"type": "dep2"}],  # Permuted in tests
          "outgoing_events": [],
          "blocked_events": [],
          "unblocked_events": [],
          "valid_events": []
        },
        "command_name": "createMessage",  # Optional; if present, run with permutations before/after (calls validator internally)
        "params": {"channel": "ch1", "text": "Hello"}  # Optional; with command_name
      },
      "then": {
        "db_updated": {  # Expected DB subset after all (command + tick processing); use full lists for absence tests
          "messages": [{"text": "Hello"}],
          "valid_events": [{"type": "message", "text": "Hello"}]
        }
      }
    },
    {
      "label": "process_incoming",
      "given": {
        "db_state": {
          "incoming_events": [{"type": "message", "text": "Incoming"}],
          "valid_events": []
        }
      },
      "then": {
        "db_updated": {
          "valid_events": [{"type": "message", "text": "Incoming"}],
          "incoming_events": []  # Full empty list to test absence
        }
      }
    },
    {
      "label": "job_test",
      "given": {
        "db_state": {
          "some_due_condition": true
        },
        "steps": 5,  # Optional; number of ticks (overrides until stable)
        "tick_interval_ms": 1000  # Optional; ms per tick (default 100)
      },
      "then": {
        "db_updated": {
          "purged": true
        }
      }
    }
    # Add more tests...
  ]
}
```

### Test Runner Code
Full runner with unified tests; generates all permutations of incoming_events (tests identical end states, ignoring received_at_ms); if command, permutes before/after. Runs optional command (may add to outgoing_events; command calls validator internally if creating events), then loops `tick` (until stable or specified steps/interval for job tests; defaults until stable at 100ms). Mock transport simulates draining outgoing to incoming per tick (gated on 'due'). Assertions via subset_match on 'db_updated' (strict on list lengths to fail if items missing/extra).
```python
import copy
import itertools

def subset_match(actual, expected):
    if isinstance(expected, dict):
        for key, exp_value in expected.items():
            if key not in actual:
                return False
            if not subset_match(actual[key], exp_value):
                return False
        return True
    elif isinstance(expected, list):
        if len(expected) != len(actual):  # Strict length check to detect missing/extra
            return False
        # Unordered match: find if each expected subsets some actual (no extras due to length)
        matched = set()
        for exp_item in expected:
            found = False
            for i, act_item in enumerate(actual):
                if i not in matched and subset_match(act_item, exp_item):
                    matched.add(i)
                    found = True
                    break
            if not found:
                return False
        return True
    else:
        return actual == expected

class TestContext:
    def __init__(self, registry):
        self.registry = registry
        self.db = {}  # In-memory dict simulating DB tables, e.g., {'messages': []}
        self.time_ms = 0  # Current mock time
        self.retry_counts = {}  # Event ID to retry count, to prevent loops
        self.mock_transport = MockUdpTransport()  # Integrated for sim

    def mock_now_ms(self):
        return self.time_ms  # Use for created_at in event generation

    def process_ticks(self, steps=None, interval_ms=100):
        if steps is None:  # Until stable mode
            while True:
                prev_state = copy.deepcopy(self.db)
                self._single_tick(interval_ms)
                if self.db == prev_state:
                    break
                if any(count > 100 for count in self.retry_counts.values()):
                    raise ValueError("Infinite loop detected")
        else:  # Fixed steps
            for _ in range(steps):
                self._single_tick(interval_ms)
        return self.db

    def _single_tick(self, interval_ms):
        self.time_ms += interval_ms
        # Simulate transport: drain outgoing to incoming with latency/loss/received_at_ms, gated on due_ms
        self.mock_transport.simulate_tick(self.db, self.time_ms)
        # Run production tick which handles all event processing
        tick(self.time_ms, self)

def run_handler_tests(handler, handler_name=None):
    """Run tests for a handler that has already been loaded by the registry."""
    results = {}  # {label: 'PASS' or 'FAIL: reason'}
    handler_label = handler_name or 'handler'
    
    for idx, test in enumerate(handler.tests):
        label = test.get('label', f"test_{idx}")
        given = test['given']
        # Create minimal registry for testing
        class MinimalRegistry:
            def __init__(self, handler):
                self.handlers = {'test': handler}
            def get_handler(self, event_type):
                return handler
        
        ctx = TestContext(MinimalRegistry(handler))
        ctx.db = copy.deepcopy(given.get('db_state', {}))
        ctx.time_ms = given.get('time_ms', 0)
        incoming = ctx.db.get('incoming_events', [])
        command_name = given.get('command_name')
        params = given.get('params', {})
        steps = given.get('steps')  # Optional; None for until stable
        interval_ms = given.get('tick_interval_ms', 100)
        # Generate permutations of incoming_events
        perms = list(itertools.permutations(incoming)) if incoming else [[]]
        expected_db = None
        for perm in perms:
            ctx.db['incoming_events'] = list(perm)
            if command_name:  # Run command if present (may add to outgoing)
                try:
                    command_func = getattr(handler, command_name)
                    result = command_func(ctx, params)
                    if result:
                        ctx.db.setdefault('outgoing_events', []).append(result)
                except Exception as e:
                    if 'raises' in test.get('then', {}):
                        if test['then']['raises'] in str(e):
                            results[label] = 'PASS'
                            continue
                    results[label] = f'FAIL: {str(e)}'
                    continue
            # Process with ticks (production tick handles validation/projection)
            db = ctx.process_ticks(steps, interval_ms)
            # Ignore received_at_ms in comparison
            for cat in ['incoming_events', 'valid_events']:  # Etc.
                for e in db.get(cat, []):
                    e.pop('received_at_ms', None)
            if expected_db is None:
                expected_db = db
            elif db != expected_db:
                results[label] = 'FAIL: Permutation changed state'
                break
        else:
            # Check 'then' with subset_match
            then = test.get('then', {})
            if not subset_match(expected_db, then.get('db_updated', {})):
                results[label] = 'FAIL: Subset match failed'
                continue
            results[label] = 'PASS'

    # Print results
    for lbl, status in results.items():
        print(f"{lbl}: {status}")
    all_pass = all(status == 'PASS' for status in results.values())
    if not all_pass:
        raise AssertionError("Some tests failed")
    print("All tests passed!")

# Example usage (not part of runner)
class DummyRegistry:
    def get_handler(self, event_type):
        return DummyMessageHandler()
    def get_handler_for_command(self, command_name):
        return DummyMessageHandler()

class DummyMessageHandler:
    def validator(self, db, event):
        # Example: validate, project if valid, unblock
        if True:  # Validation logic
            db.setdefault('messages', []).append(event)  # Project
            return True
        return False
    def createMessage(self, params):
        event = {'type': 'message', 'text': params['text']}
        return self.validator({}, event)  # Reuse validator; returns bool, but command may handle

# Define a test (from handler.json['tests'])
tests = [
    {
        'label': 'happy_path',
        'given': {'db_state': {'incoming_events': [{'type': 'dep'}]}, 'command_name': 'createMessage', 'params': {'text': 'Hi'}},
        'then': {'db_updated': {'messages': [{'type': 'message', 'text': 'Hi'}]}}
    }
]
# In practice, handlers are loaded from the registry:
# registry = EventRegistry('src/quiet_protocol/event_types')
# handler = registry.get_handler('message')
# run_handler_tests(handler, 'message')
```

### `mock_udp_transport` Utility
This is a simple network simulator for testing (in `core/utils.py` or `tests/mock_udp_transport.py`). It mocks draining outgoing_events to incoming_events per tick (only if 'due' <= current_ms), stripping address/port, applying packet loss/latency, adding received_at_ms. No peer-ids (encryption handles peer/network differentiation). In real app, actual transport drains outgoing/adds to incoming separately from tick. Useful for multi-peer sim in same client.
```python
import random

class MockUdpTransport:
    def __init__(self, packet_loss=0.0, latency_ms_range=(0, 100)):
        self.packet_loss = packet_loss  # 0-1
        self.latency_range = latency_ms_range  # (min, max) ms delay

    def simulate_tick(self, db, current_ms):
        """Drain outgoing_events if due <= current_ms, apply loss/latency, add to incoming with received_at_ms."""
        outgoing = db.get('outgoing_events', [])[:]
        to_send = [e for e in outgoing if e.get('due_ms', 0) <= current_ms]
        db['outgoing_events'] = [e for e in outgoing if e not in to_send]  # Remove sent
        for event in to_send:
            if random.random() < self.packet_loss:
                continue  # Dropped
            # Strip transport metadata
            event.pop('destination_ip', None)
            event.pop('destination_port', None)
            event.pop('due_ms', None)
            # Apply latency
            latency = random.randint(*self.latency_range)
            event['received_at_ms'] = current_ms + latency
            db.setdefault('incoming_events', []).append(event)

# Example usage in tests/sim (not part of runner)
transport = MockUdpTransport(packet_loss=0.1)
db = {'outgoing_events': [{'type': 'msg', 'due': 900}, {'type': 'msg2', 'due': 1100}]}
transport.simulate_tick(db, 1000)
# Sends only first if due <=1000, adds to incoming with received_at_ms, may drop
```
# Event Data

This is an optional guide to follow; some of these may be inconsistent with this document, and may need to be adapted. Note that `peer-id` is a public key of each peer's permanent keypair and in all other cases an `id` is the `event-id` (blake hash) of the corresponding event.

/////////////////////
// TypeCode mapping
/////////////////////

export const TypeCode = {
  message:        0x00,
  channel:        0x01,
  update:         0x02,
  slice:          0x03,
  rekey:          0x04,
  delete_message: 0x05,
  delete_channel: 0x06,
  sync:           0x07,
  sync_auth:      0x08,
  sync_lazy:      0x09,
  sync_blob:      0x0A,
  intro:          0x0B,
  address:        0x0C,
  invite:         0x0D,
  user:           0x0E,
  link_invite:    0x0F,
  link:           0x10,
  remove_peer:    0x11,
  remove_user:    0x12,
  block:          0x13,
  group:          0x14,
  update_group_name: 0x15,
  fixed_group:    0x16,
  grant:          0x17,
  key:            0x18,
  prekey:         0x19,
  push_server:    0x1A,
  push_register:  0x1B,
  push_mute:      0x1C,
  push_unmute:    0x1D,
  mute_channel:   0x1E,
  channel_update: 0x1F,
  unblock:        0x20,
  seen:           0x21,
} as const;

/////////////////////////////////////
// Helper: decode payload placeholders
/////////////////////////////////////

// In the real impl, these match Appendix A layouts exactly.
export type Payloads = {
  [TypeCode.message]:       { channel_id: Hex16; text: string };
  [TypeCode.channel]:       { group_id: Hex16; channel_name: string; disappearing_time_ms: Millis };
  [TypeCode.update]:        { event_id: Hex16; global_count: number; update_code: number; user_id: Hex16; body: Uint8Array };
  [TypeCode.slice]:         { blob_id: Hex16; slice_no: number; nonce: Uint8Array; ciphertext: Uint8Array; poly_tag: Uint8Array };
  [TypeCode.rekey]:         { original_event_id: Hex16; new_key_id: Hex16; new_ciphertext: Uint8Array };
  [TypeCode.delete_message]:{ message_id: Hex16 };
  [TypeCode.delete_channel]:{ channel_id: Hex16 };
  [TypeCode.sync]:          { window: number; bloom_bits: Uint8Array };
  [TypeCode.sync_auth]:     { window: number; bloom_bits: Uint8Array; limit: number };
  [TypeCode.sync_lazy]:     { cursor: Hex16; bloom_bits: Uint8Array; limit: number; channel_id: Hex16 };
  [TypeCode.sync_blob]:     { blob_id: Hex16; window: number; bloom_bits: Uint8Array; limit: number };
  [TypeCode.intro]:         { address1_id: Hex16; address2_id: Hex16; nonce: Uint8Array };
  [TypeCode.address]:       { transport: number; addr: string; port: number };
  [TypeCode.invite]:        { invite_pk: Hex32; max_join: number; expiry_ms: Millis; network_id: Hex16 };
  [TypeCode.user]:          { pake_proof: Uint8Array; network_id: Hex16 };
  [TypeCode.link_invite]:   { invite_pk: Hex32; max_join: number; expiry_ms: Millis; user_id: Hex16; network_id: Hex16 };
  [TypeCode.link]:          { pake_proof: Uint8Array; user_id: Hex16; network_id: Hex16 };
  [TypeCode.remove_peer]:   { peer_id: Hex32 };
  [TypeCode.remove_user]:   { user_id: Hex16 };
  [TypeCode.block]:         { blocked_user_id: Hex16; global_count: number };
  [TypeCode.group]:         { user_id: Hex16; group_name: string };
  [TypeCode.update_group_name]: { group_id: Hex16; new_name: string };
  [TypeCode.fixed_group]:   { num_members: number; user_ids: Hex16[] };
  [TypeCode.grant]:         { group_id: Hex16; user_id: Hex16 };
  [TypeCode.key]:           { type_inner: number; peer_pk: Hex32; count: number; created_ms: Millis; ttl_ms: Millis; tagId: Hex16; prekey_id: Hex16; sealed_key: Uint8Array };
  [TypeCode.prekey]:        { group_id: Hex16; channel_id: Hex16; prekey_pub: Hex32; eol_ms: Millis };
  [TypeCode.push_server]:   { user_id: Hex16; security_settings: number };
  [TypeCode.push_register]: { token: string; ttl_ms: Millis };
  [TypeCode.push_mute]:     { channel_id: Hex16 };
  [TypeCode.push_unmute]:   { channel_id: Hex16 };
  [TypeCode.mute_channel]:  { channel_id: Hex16; mute_flag: number };
  [TypeCode.channel_update]:{ channel_id: Hex16; new_channel_name?: string; new_disappearing_time_ms?: Millis; global_count: number };
  [TypeCode.unblock]:       { blocked_user_id: Hex16; global_count: number };
  [TypeCode.seen]:          { channel_id: Hex16; viewed_at_ms: Millis; message_id: Hex16 };
};

# Encryption Guidelines

Here are some guidelines that may be helpful for encryption implementation in Python with libsodium. Once these details get locked down, please add them. 

## Transit-Layer Encryption

Same as Event-Layer but we encapsulate a key to the peer-id (or with forward secrecy ephemeral-key) of the user we are responding to, and they respond by wrapping all events in a second layer of Event-Layer encryption (inside a `sync-response` event)

Note that in this appendix I use the term prekey when in the doc I am using ephemeral-key. They are interchangeable but use ephemeral-key.

Also `sync-response` event is not part of the event codes above and should be added. It can contain any other event except itself, and upon being validated/decrypted it projects the event it contains into `incoming` events. By default it has a very short `ttl` so it expires naturally soon after being sent. If it's `ttl` is more than one minute into the future it is invalid.

Invitee receives out-of-band invite link (e.g., URL with network_id, inviter's address, PAKE seed for proof). Needs to send signed `user` event (proving knowledge of PAKE without revealing) to join, but must wrap in transit-layer (asymmetric to some prekey). Invitee has no group keys yet; inviter forgot PAKE seed (not shareable anyway). Chicken-egg: How does invitee wrap to a prekey the group knows, without prior connection?

**Solution Components**:
   - **Invite-Specific Prekey**: Inviter generates a new prekey pair (ephemeral, with expiration > invite TTL, e.g., 1 hour). This prekey is for bootstrap only (not general use).
   - **Sharing to Group**: Inviter syncs the prekey public *and private value* to all existing members (via standard sync; known to group but not invitee yet).
   - **Invite Data**: Link includes: network_id, inviter's address, PAKE seed (for proof), prekey public (for wrap), prekey expiration.
   - **Invitee Action**: Generates signed `user` event (with PAKE proof). Wraps asymmetrically to the prekey public (transit-layer). Sends wrapped `user` + wrapped `sync-request` to inviter's address.
   - **Inviter Processing**: Unwraps with prekey private, verifies `user` signature/PAKE proof, adds to network (syncs new user to group). Processes `sync-request`, responds as normal.
   - **Post-Join**: Invitee now in group; future sync uses standard flow (group knows invitee's prekeys from `user` sync).

### TL Encryption Flow

1. **Sync-Request (Per-Peer, Signed Inner, Asymmetric Wrap)**:
   - Create signed `sync-request` (tailored per peer).
   - Generate ephemeral secret.
   - Wrap signed request + secret to peer's prekey.
   - Send to peer's address.

2. **Sync-Response (Per-Event, Unsigned, Symmetric with Secret)**:
   - Unwrap/verify signature/get secret.
   - Generate matching events, encrypt each symmetrically with secret.
   - Send each encrypted event individually to requester's address.

3. **Bootstrap (Invites)**:
   - Inviter generates invite prekey (ephemeral, exp > invite TTL), syncs public/private to group.
   - Invite link: network_id, address, PAKE seed, prekey public/exp.
   - Invitee sends wrapped/signed `user` + wrapped `sync-request` to prekey public.
   - Inviter unwraps, processes, syncs new user.

4. **General**:
   - ID: Hash of event-layer encrypted.
   - FS: Purge ephemerals/prekeys after use.
   - States: `incoming` (with TL), `incoming-without-tl` (TL removed).

## Event-Layer Encryption

For each known `peer-id` belonging to each known `user-id` in a group, Alice chooses a prekey (with a not-expiring-too-soon `ttl`) and creates one `key` event encapsulating a group key to it.

TODO: there are fewer concurrency problems if peers rotate a user key, like the LFA design, because then any peer can update the prekeys and do key rotations and peers. It also cuts down on prekeys. Consider this change.  

```
inner := {
    type: 0x04                // KEM
    peer_pk                 // sender’s Ed25519 (for sig verification)
    count, created_ms, ttl_ms // common bookkeeping
    tagId                     // which ACL this key is for
    prekey_id                 // ID of the recipient's published prekey used (for lookup/deletion)
    sealedKey = crypto_box_seal(G, prekey_pk_recipient)  // Seal to recipient's prekey public (not static pk)
    
    sig64   = crypto_sign_detached(inner[..payload], sk_sender)
}

/* scrub group secret */
sodium_memzero(G, sizeof G);
``` 

She then uses XChaCha20-Poly1305 with a 24-byte nonce and an HMAC identifying the `prekey`.

```
seal(k,n,pt,ad) = crypto_aead_xchacha20poly1305_ietf_encrypt(pt,ad,-,n,k)
open(k,n,ct,ad) = crypto_aead_xchacha20poly1305_ietf_decrypt(-,ct,ad,n,k)
hint64(k,n)     = crypto_auth_hmacsha256(n, k)[0..1]       # TODO: not the first 2 bytes, the whole thing
```

`created_at` and `ttl` live outside this encryption layer so that peers can support lazy loading (see: [Sync](#Sync)). (Because active peers can infer this timestamp from "received at", the metadata leak is insignificant and outweighed by the benefits.)

Senders can re-use previously sent secrets until a new `remove-user` or `remove-peer` event, at which point they must use a new secret. 

Peers in a group know when a `key` event *claims* to share a secret with another peer, but they cannot be sure, so depending on the situation, peers might only trust the `key` events they created themselves. When adding a peer to a group, they can issue the new `key` themselves to be sure.

## Joining PAKE

We use SPAKE2-Ed25519 to let peers join networks without revealing anything to a network adversary or an attacker who intercepts an expired PAKE. 

Group: Ed25519, order ℓ, base g.
H2C = hash-to-curve (trial hash until valid point).
KDF = BLAKE2b.

```
# constants per network
M = H2C("quiet-M|" ∥ nid)          # hash_to_curve
N = H2C("quiet-N|" ∥ nid)

# invite code → scalar
pw_bytes = BLAKE2b("quiet-invite" ∥ C ∥ nid, 64)
pw = crypto_core_ed25519_scalar_reduce(pw_bytes)

# Alice side
x_bytes = random 64 bytes
x  = crypto_core_ed25519_scalar_reduce(x_bytes)
X  = crypto_scalarmult_ed25519_base_noclamp(x) + crypto_scalarmult_ed25519_noclamp(pw, M)

# Bob side produces Y analogously, then both compute
K  = crypto_scalarmult_ed25519_noclamp(x, Y − crypto_scalarmult_ed25519_noclamp(pw, N))
sk = BLAKE2b("quiet-pake" ∥ K, 32)
```

Libsodium calls:

```
// hash to curve
counter = 0
while (true) {
    candidate = crypto_hash_sha512("quiet-M|" ∥ nid ∥ counter)[:32]
    if (crypto_core_ed25519_is_valid_point(candidate))
        return candidate
    counter++
}

// derive X, Y
    x_bytes = randombytes(64)
    x       = crypto_core_ed25519_scalar_reduce(x_bytes)
    gx      = crypto_scalarmult_ed25519_base_noclamp(x)
    Mpw     = crypto_scalarmult_ed25519_noclamp(pw, M)
    X       = crypto_core_ed25519_add(gx, Mpw)

// shared secret
    Npw     = crypto_scalarmult_ed25519_noclamp(pw, N)
    Y_sub   = crypto_core_ed25519_sub(Y, Npw)
    K       = crypto_scalarmult_ed25519_noclamp(x, Y_sub)
    sk      = crypto_generichash(32, "quiet-pake" ∥ K)

/* wipe */
sodium_memzero(x, 32);
sodium_memzero(K, 32);
```

The PAKE payload can be a blob including any information the inviter peer wants to provide, including KEM events necessary for viewing current or previous messages, or group grants (see [Event-Layer Encryption](#event-layer-encryption) and [Groups and Invites](#groups-and-invites)). 

#### Joining PAKE and Prekeys

Prekeys for a given PAKE password (`invite` event) are created as follows:

```
pw = random 32-byte invite secret  // e.g., crypto_randombytes(pw, 32)

NUM_PREKEYS = 100

master_key = crypto_generichash(32, pw ∥ "quiet-invite-prekeys")

for i from 0 to NUM_PREKEYS-1:
    ctx = "prekey-" + i as little-endian uint32  // 11 bytes total
    
    priv_bytes = crypto_generichash(64, master_key ∥ ctx)
    priv_i = crypto_core_ed25519_scalar_reduce(priv_bytes)
    
    pub_i = crypto_scalarmult_ed25519_base_noclamp(priv_i)
    
    sodium_memzero(priv_i, 32);      /* wipe loop scalar */
}
sodium_memzero(master_key, 32);      /* wipe master key */
```

After creating the keys, the creator creates signed `add-prekey` update events for each and discards the private keys. Invitees re-derive them on join. 