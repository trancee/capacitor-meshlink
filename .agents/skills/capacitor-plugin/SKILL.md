---
name: capacitor-plugin
description: Capacitor plugins — use when building, reviewing, packaging, or debugging a plugin bridge for iOS, Android, or Web, including API design, native implementations, listener events, lifecycle hooks, and publishable npm packaging.
---

# Capacitor Plugin Development

Use this skill when the work touches a Capacitor plugin or a plugin-like bridge between TypeScript and native platforms.

## Process

1. **Check whether a plugin is actually needed.**
   - Prefer an existing Web API or an existing Capacitor community plugin when it already covers the job.
   - Keep the scope small: one plugin should expose one focused capability.
   - Completion criterion: the capability is narrow enough that you can explain the public API in one short paragraph.

2. **Design the bridge once.**
   - Define the TypeScript contract first: `definitions.ts`, the exported plugin object in `index.ts`, and any shared types or enums.
   - Keep method names, return values, and error shapes consistent across platforms.
   - Normalize native values into idiomatic JavaScript values before they cross the boundary.
   - Prefer a Bridge-style design: shared API surface on top, platform-specific implementation underneath.
   - Completion criterion: every public method has a cross-platform contract and a predictable result shape.

3. **Implement Web first or in parallel.**
   - Extend `WebPlugin`.
   - Use native browser APIs where they exist; feature-detect them before use.
   - Emit change events through `notifyListeners()` when the browser API exposes state changes.
   - Let `WebPlugin` handle `addListener()` / `removeAllListeners()` unless you truly need custom behavior.
   - If the browser cannot support the feature, fail clearly and explicitly.
   - Completion criterion: the web implementation matches the native contract or returns a clear unsupported-path error.

4. **Implement iOS with Capacitor’s native bridge conventions.**
   - Use Swift with `CAPPlugin` and `CAPBridgedPlugin` when applicable.
   - Keep `@objc` on the plugin class and any exported methods so Capacitor can discover them at runtime.
   - Register the plugin and its methods explicitly.
   - Resolve or reject each `CAPPluginCall` with a typed payload; do not leave calls hanging.
   - Add usage-description strings and any other platform permissions when the feature needs them.
   - Completion criterion: the plugin registers cleanly in Xcode and each exported method works from JavaScript.

5. **Implement Android with Capacitor’s native bridge conventions.**
   - Use `@CapacitorPlugin` with a `Plugin` subclass.
   - Mark exported methods with `@PluginMethod` and handle each `PluginCall` explicitly.
   - Register the plugin so Capacitor can discover it from the app entry point.
   - Add permissions and manifest entries only when the feature requires them.
   - Normalize Android types into the same JS-facing shapes used on iOS and Web.
   - Completion criterion: the plugin registers cleanly in Android Studio and each exported method works from JavaScript.

6. **Package and verify before calling it done.**
   - Use the plugin generator when starting from scratch: `npm init @capacitor/plugin@latest`.
   - Update docs, the example app, and any platform-specific setup notes.
   - Verify on Web, iOS, and Android when the plugin promises support on all three.
   - Completion criterion: docs are current and every supported target has been exercised successfully.

## Rules that matter

- Keep the API small and idiomatic.
- Keep the TS contract authoritative; native code should implement it, not redefine it.
- Use explicit events for state changes instead of polling when the native platform already knows about the change.
- Prefer platform-native behavior over custom shims when it preserves the same JS contract.
- If a platform cannot support part of the API, document that gap instead of quietly diverging.

## Reference

See `REFERENCE.md` for the docs-derived platform notes and source links.
