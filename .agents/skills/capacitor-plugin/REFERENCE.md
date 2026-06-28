# Capacitor Plugin Reference

This file keeps the platform-specific notes that are useful while building or reviewing a Capacitor plugin.

## Official docs distilled

- Capacitor plugins let JavaScript talk directly to native APIs.
- Public plugins should stay **small in scope**.
- Public plugins should feel **unified and idiomatic** across platforms, even when native types need coercion.
- Capacitor’s tutorial models plugin architecture as a **Bridge**: a shared interface on top, with platform implementations underneath.
- The tutorial’s example plugin uses the web, iOS, and Android targets together, with a shared TypeScript API and platform-specific implementations.

## Design rules

- Check whether a Web API already exists before inventing a plugin.
- Use the Web API shape as a guide when it is already a good fit.
- Keep platform-specific differences behind the shared TypeScript contract.
- Prefer promise-returning methods for commands and explicit listener events for state changes.
- Normalize enums, timestamps, booleans, and nullable values before they cross into JavaScript.

## Web implementation notes

- Implement the web side by extending `WebPlugin`.
- Use browser APIs directly when possible.
- `WebPlugin` already covers listener plumbing such as `addListener()` and `removeAllListeners()`.
- Use `notifyListeners()` for browser-side events such as orientation or connection changes.
- Feature-detect unsupported browser APIs and return a clear error path.

## iOS implementation notes

- Use Swift.
- Extend `CAPPlugin` and, when needed, `CAPBridgedPlugin`.
- Keep `@objc` on the plugin class and on exported methods so Capacitor can discover them at runtime.
- Register the plugin and its exported methods explicitly.
- Resolve or reject each `CAPPluginCall`.
- Add Info.plist usage strings and other permissions when the feature needs them.
- If UI-affecting work is involved, use the correct thread for UI updates.

## Android implementation notes

- Use `@CapacitorPlugin` with a `Plugin` subclass.
- Mark exported methods with `@PluginMethod`.
- Register the plugin so the app can discover it.
- Use `PluginCall` explicitly and resolve or reject it.
- Add Android permissions and manifest entries only when the feature needs them.
- Keep Android-facing values aligned with the iOS and Web contract.

## Packaging and workflow notes

- Capacitor’s plugin generator command is `npm init @capacitor/plugin@latest`.
- Update the plugin docs and example app as part of the same change.
- Verify the supported platforms before publishing.
- If the plugin is public, keep the package and docs aligned with the platform behavior.

## Source links

- https://capacitorjs.com/docs/plugins/creating-plugins
- https://capacitorjs.com/docs/plugins/tutorial/introduction
- https://capacitorjs.com/docs/plugins/tutorial/designing-the-plugin-api
- https://capacitorjs.com/docs/plugins/tutorial/code-abstraction-patterns
- https://capacitorjs.com/docs/plugins/tutorial/ios-implementation
- https://capacitorjs.com/docs/plugins/tutorial/android-implementation
- https://capacitorjs.com/docs/plugins/tutorial/web
- https://capacitorjs.com/docs/plugins/tutorial/packaging-the-plugin
- https://capacitorjs.com/docs/plugins/tutorial/using-the-plugin-api
