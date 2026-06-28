import { MeshLink } from 'capacitor-meshlink';

const resultEl = document.getElementById('result');
const appendResult = (label, value) => {
  const text = typeof value === 'string' ? value : JSON.stringify(value, null, 2);
  resultEl.textContent = `${label}\n${text}\n\n${resultEl.textContent || ''}`.trim();
};

const encodeBase64 = (text) => {
  const bytes = new TextEncoder().encode(text);
  let binary = '';
  for (const byte of bytes) {
    binary += String.fromCharCode(byte);
  }
  return btoa(binary);
};

let listenersInstalled = false;
const installListeners = async () => {
  if (listenersInstalled) {
    return;
  }
  listenersInstalled = true;

  MeshLink.addListener('state', (event) => appendResult('state', event));
  MeshLink.addListener('receiveEvent', (event) => appendResult('receiveEvent', event));
  MeshLink.addListener('message', (event) => appendResult('message', event));
  MeshLink.addListener('foundPeer', (event) => appendResult('foundPeer', event));
  MeshLink.addListener('peerStateChanged', (event) => appendResult('peerStateChanged', event));
  MeshLink.addListener('lostPeer', (event) => appendResult('lostPeer', event));
  MeshLink.addListener('peerEvent', (event) => appendResult('peerEvent', event));
  MeshLink.addListener('diagnosticEvent', (event) => appendResult('diagnosticEvent', event));
};

const getConfig = () => ({
  appId: document.getElementById('appId').value.trim(),
  regulatoryRegion: document.getElementById('regulatoryRegion').value,
  powerMode: document.getElementById('powerMode').value,
  deliveryRetryDeadlineMillis: Number(document.getElementById('retryDeadline').value),
});

const run = async (label, fn) => {
  try {
    const value = await fn();
    appendResult(label, value ?? 'ok');
  } catch (error) {
    appendResult(label, error?.message ?? String(error));
  }
};

window.createMeshLink = async () => {
  await installListeners();
  await run('create', () => MeshLink.create(getConfig()));
};

window.checkMeshLinkPermissions = async () => {
  await run('checkPermissions', () => MeshLink.checkPermissions());
};

window.requestMeshLinkPermissions = async () => {
  await run('requestPermissions', () => MeshLink.requestPermissions());
};

window.startMeshLink = async () => {
  await run('start', () => MeshLink.start());
};

window.pauseMeshLink = async () => {
  await run('pause', () => MeshLink.pause());
};

window.resumeMeshLink = async () => {
  await run('resume', () => MeshLink.resume());
};

window.stopMeshLink = async () => {
  await run('stop', () => MeshLink.stop());
};

window.sendMeshLink = async () => {
  const peerId = document.getElementById('peerId').value.trim();
  const payload = document.getElementById('payload').value;
  const priority = document.getElementById('priority').value;

  await run('send', () =>
    MeshLink.send({
      peerId,
      payloadBase64: encodeBase64(payload),
      priority,
    }),
  );
};

window.forgetMeshLinkPeer = async () => {
  const peerId = document.getElementById('peerId').value.trim();
  await run('forgetPeer', () => MeshLink.forgetPeer({ peerId }));
};

window.updateMeshLinkBattery = async () => {
  await run('updateBattery', () =>
    MeshLink.updateBattery({
      level: 0.5,
      isCharging: false,
    }),
  );
};

window.addEventListener('DOMContentLoaded', () => {
  document.getElementById('createBtn').addEventListener('click', window.createMeshLink);
  document.getElementById('checkPermissionsBtn').addEventListener('click', window.checkMeshLinkPermissions);
  document.getElementById('requestPermissionsBtn').addEventListener('click', window.requestMeshLinkPermissions);
  document.getElementById('startBtn').addEventListener('click', window.startMeshLink);
  document.getElementById('pauseBtn').addEventListener('click', window.pauseMeshLink);
  document.getElementById('resumeBtn').addEventListener('click', window.resumeMeshLink);
  document.getElementById('stopBtn').addEventListener('click', window.stopMeshLink);
  document.getElementById('sendBtn').addEventListener('click', window.sendMeshLink);
  document.getElementById('forgetPeerBtn').addEventListener('click', window.forgetMeshLinkPeer);
  document.getElementById('batteryBtn').addEventListener('click', window.updateMeshLinkBattery);
});
