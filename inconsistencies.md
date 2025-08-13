# Inconsistencies Found During Implementation

## 1. Projector Method Reference
**Issue**: Framework.md test runner example references `self.handler.projector(event)` but this method doesn't exist.
**Resolution**: The validator command handles both validation and projection. Removed the redundant event processing code from the test runner since the production `tick` function already handles all of this.

## 2. Event State Names
**Issue**: Framework.md used "pending_events" but the document describes events as being in states: incoming, incoming-without-tl, blocked, unblocked, outgoing, valid.
**Resolution**: Replaced all references to "pending_events" with "incoming_events" in framework.md.

## 3. Field Name Inconsistencies
**Issue**: Framework.md test runner used inconsistent field names:
- `received_at` instead of `received_at_ms`
- `address`/`port` instead of `destination_ip`/`destination_port`
- `due` instead of `due_ms`
**Resolution**: Updated framework.md to use consistent field names throughout.

## 4. Command Parameter Pattern
**Issue**: Framework.md test runner showed commands being called with `(**params)` but our handlers expect `(ctx, params)`.
**Resolution**: Updated the test runner to pass context as first parameter to all commands.

## 5. Handler Class vs Handler Instance
**Issue**: Framework.md test runner expected a handler_class that gets instantiated, but our implementation uses Handler objects created by the EventRegistry.
**Resolution**: Updated the test runner to work with Handler instances from the registry rather than classes.

## 6. Tick Function Parameters
**Issue**: Framework.md example showed `tick(interval_ms, self)` but the actual tick function signature is `tick(now_ms, ctx)` where now_ms is absolute time, not an interval.
**Resolution**: Updated the test runner to track absolute time and pass it correctly to tick.

## 7. Test Runner Registry Issue
**Issue**: The test runner's MinimalRegistry was returning the same handler for all event types, causing cross-handler tests (like key events unblocking messages) to fail.
**Resolution**: Updated MinimalRegistry to load the full EventRegistry and properly route events to their correct handlers based on event type. This allows handlers to interact correctly during tests.

## 8. Test Runner Command Return Value Logging
**Issue**: User requested that the test runner log command return values so they can be copied and pasted into subsequent tests. This is particularly important for crypto tests where two peer_ids need to share data.
**Resolution**: Added logging of command return values in the test runner. When a command returns a non-None value, it's printed with a ✨ emoji and pretty-formatted JSON for easy copying. This enables testing scenarios where one peer's output (like invite data) can be used as input for another peer's test.

## 9. Real Cryptographic Values in Tests
**Issue**: With real cryptography, we can't use hardcoded test values because signatures depend on the exact content including timestamps. Events with invalid signatures are correctly blocked.
**Resolution**: For handler.json tests that validate incoming events with signatures, we need to either:
1. Generate the test data dynamically (not possible in JSON)
2. Use a two-peer approach where one peer's output is used as another's input (user's suggested approach)
3. Skip signature validation in tests (not recommended)
The user explicitly requested approach #2: "have two peer_id's (keypairs) in the same network. you can pass in bob's invite data as a command parameter and test that he is able to join."