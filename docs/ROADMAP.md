# Roadmap

The roadmap protects a small trustworthy core. Items are candidates, not promises.

## Near term

- Publish adapter examples for Godot, Unity, and JavaScript that run the same golden fixtures.
- Add a machine-readable compatibility corpus for third-party runtimes.
- Support comparison reports in Markdown and self-contained HTML.
- Add analytic expected-value checks where they can be exact and clearly distinguished from
  simulation observations.
- Improve receipt minimization without mutating selection semantics.

## Later

- Multiple named root scenarios in one specification.
- Stateful inventory constraints expressed as a new specification version.
- A local static report explorer generated from evidence JSON.
- Community preset registry with provenance and compatibility metadata.

## Out of scope

- Hosting private game data or collecting player telemetry.
- Optimizing monetization or declaring a probability ethical.
- Replacing a complete economy model.
- Runtime cryptography or server-authoritative anti-cheat.
- Engine editor plug-ins that become a second source of selection semantics.

Proposals that change v1 behavior must describe migration, determinism, replay compatibility,
negative tests, and a recovery path.
