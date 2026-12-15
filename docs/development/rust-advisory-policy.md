# Rust dependency advisory policy

Scholion audits the locked Rust graph with RustSec. Findings are not all the same kind of risk, and a transitive advisory is not automatically fixable by adding or upgrading a direct Scholion dependency.

## Current Tauri 2 Linux graph

Tauri 2.13.1 uses maintained GTK3 Rust bindings rather than the GTK4/WebKitGTK 6 migration. The resolved Scholion lockfile contains `gtk 0.19.0`, `glib 0.22.11`, and `webkit2gtk 3.1.0`. The Tauri team's [December 7, 2026 release announcement](https://v2.tauri.app/blog/tauri-2.13/) explicitly identifies the upstream-supported remediation of RUSTSEC-2024-0429.

Historically, the Tauri 2.11 graph contained `glib 0.18.5`, affected by unsoundness in `glib::VariantStrIter`, and an archived GTK3 binding family. RustSec tracked that debt under #135; the old temporary allowlist did not imply remediation. GTK3 binding maintenance has resumed, and the new lock graph no longer contains the old GLib implementation, `proc-macro-error`, or the `unic-*` crates. The temporary advisory exemptions have been removed from the workflow. Audit the entire lock graph, and treat new advisories on their own merits.

## Advisory exceptions

Prefer removal or an upstream-supported dependency update over an exception. Any future exception must have an explicit named open owner, dependency-root analysis and a documented release impact. Do not add an ID merely to make CI green. Remove obsolete exceptions, distinguish actual vulnerabilities from informational warnings, and do not use success on one platform to waive another platform's problem.

## Linux release gate

The dependency remediation is distinct from release qualification. Public Linux packaging remains blocked by #135 pending evidence from the resolved graph and an unexempted RustSec audit, cargo-deny policy checks, Linux native builds/tests and representative Wayland/X11, dialogs, playback, Processing IPC, lifecycle and accessibility/navigation qualification. Keep Windows/macOS qualification green. No unsupported GTK/GLib overrides, personal forks, or moving upstream branches are permitted.

The stable GTK3 remediation is an acceptable upstream-supported path for evaluating the original security blocker; GTK4/WebKitGTK 6 remains a separate future framework migration. Do not describe Tauri 2.13 as GTK4 or waive representative-device evidence.

## Dependency-update decision rule

When RustSec reports a new Rust finding, start from the dependency root rather than the leaf crate name:

```text
Scholion direct dependency
        ↓
framework/runtime dependency
        ↓
transitive crate named by RustSec
```

If Scholion owns the direct dependency choice and a compatible patched release exists, update it and regenerate the lockfile. If the affected crate is constrained by a framework runtime, follow the framework's supported migration path or explicitly track the upstream blocker. Do not force an ABI/API-incompatible crate generation underneath a framework just to make the advisory line disappear.
