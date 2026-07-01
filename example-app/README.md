# MeshLink Example App

Small Vite app for exercising the MeshLink Capacitor plugin against the local native runtime.

## Run

```bash
npm install
npm run start
```

## Build

```bash
npm run build
```

## Android

```bash
cd android
./gradlew clean assembleDebug
```

## Smoke test

Run the smoke helper from the example app root.

Two-device mode:

```bash
npm run smoke -- --target 29 --peer 1f1dad34
```

All-connected mode:

```bash
npm run smoke -- --all-connected
```

Optional remote devices:

```bash
npm run smoke -- --all-connected --include-remote
```

Subset mode:

```bash
npm run smoke -- --all-connected --devices 29,1f1dad34
```

Two-device mode installs the debug APK on both devices, brings the peer up first, then runs the target through permissions, runtime creation, mesh start, peer discovery, and send. All-connected mode installs on every USB-connected adb device in parallel by default, starts the mesh on all of them, waits for peer discovery, then sends to each discovered peer one by one and prints a summary table plus a send-attempt table.

In both modes, the final success gate is the receiver’s live `messageReceived` log entry; diagnostic `DELIVERY_SUCCEEDED` is supporting evidence, not the gate itself.

## Notes

- The app expects the sibling `../MeshLink` checkout so Android can use the local `meshlink` module.
- Use the on-screen controls and live log to verify runtime state, permissions, and peer events.
