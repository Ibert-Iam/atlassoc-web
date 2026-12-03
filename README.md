# AtlasSOC web

The AtlasSOC page at <https://ibert.se/AtlasSOC/>: the Threat Atlas core compiled to WebAssembly, plus static page files.

Split from [`Ibert-Iam/threat-atlas`](https://github.com/Ibert-Iam/threat-atlas) on 3 Dec 2026 (see `docs/REPO-SPLIT.md` there); history of these files is kept.

- Build: `sh scripts/build-web.sh` (writes `web/AtlasSOC/atlassoc.wasm`). Deploy notes: `web/README.md`.
- Core: `threat-atlas-core` is a git dependency pinned to a commit of `Ibert-Iam/threat-atlas` in `crates/web/Cargo.toml`. To update it, change `rev` to the new core commit and run `cargo update -p threat-atlas-core`.
- Version follows the shared Threat Atlas version (`[workspace.package]` in `Cargo.toml`).
- Agent rules: `AGENTS.md` in `Ibert-Iam/threat-atlas` applies here too.

No keys, tokens or tracking: the browser connects to GreyNoise only after the visitor presses Start.

License: MIT (`LICENSE`).
