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

## Notes

- The app expects the sibling `../MeshLink` checkout so Android can use the local `meshlink` module.
- Use the on-screen controls and live log to verify runtime state, permissions, and peer events.
