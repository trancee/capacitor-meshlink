import { MeshLink } from 'capacitor-meshlink';

const resultEl = document.getElementById('result');
const permissionStateEl = document.getElementById('permissionState');
const runtimeStateEl = document.getElementById('runtimeState');
const lastActionEl = document.getElementById('lastAction');
const tabButtons = Array.from(document.querySelectorAll('[data-tab-target]'));
const tabPanels = Array.from(document.querySelectorAll('[data-tab-panel]'));
const peerSelectEl = document.getElementById('peerId');
const runtimeConfigEl = document.getElementById('runtimeConfig');
const runtimeConfigToggleEl = document.getElementById('runtimeConfigToggle');
const knownPeers = new Set();
let lastLoggedState = null;
let lastStateSnapshot = null;

const appendResult = (label, value) => {
  const timestamp = new Date().toLocaleTimeString();
  const text = typeof value === 'string' ? value : JSON.stringify(value, null, 2);
  const entry = `[${timestamp}] ${label}\n${text}`;
  resultEl.textContent = `${entry}\n\n${resultEl.textContent || ''}`.trim();
};

const sameJson = (a, b) => JSON.stringify(a) === JSON.stringify(b);

const setStatus = (element, value, tone = 'accent') => {
  element.textContent = value;
  element.dataset.tone = tone;
};

const setLastAction = (value, tone = 'accent') => {
  setStatus(lastActionEl, value, tone);
};

const setRuntimeState = (value, tone = 'accent') => {
  setStatus(runtimeStateEl, value, tone);
};

const setPermissionState = (status) => {
  const bluetooth = status?.bluetooth ?? 'unknown';
  if (bluetooth === 'granted') {
    setStatus(permissionStateEl, 'Bluetooth granted', 'good');
    return;
  }

  if (bluetooth === 'prompt') {
    setStatus(permissionStateEl, 'Bluetooth needs permission', 'warn');
    return;
  }

  if (bluetooth === 'denied') {
    setStatus(permissionStateEl, 'Bluetooth denied', 'bad');
    return;
  }

  setStatus(permissionStateEl, `Bluetooth ${bluetooth}`, 'warn');
};

const formatPermissionSummary = (status) => `Bluetooth: ${status?.bluetooth ?? 'unknown'}`;

const encodeBase64 = (text) => {
  const bytes = new TextEncoder().encode(text);
  let binary = '';
  for (const byte of bytes) {
    binary += String.fromCharCode(byte);
  }
  return btoa(binary);
};

const getConfig = () => ({
  appId: document.getElementById('appId').value.trim(),
  regulatoryRegion: document.getElementById('regulatoryRegion').value,
  powerMode: document.getElementById('powerMode').value,
  deliveryRetryDeadlineMillis: Number(document.getElementById('retryDeadline').value),
});

const getSelectedPeerId = () => peerSelectEl.value.trim();

const renderPeerOptions = () => {
  const peers = Array.from(knownPeers).sort();
  peerSelectEl.replaceChildren();

  if (peers.length === 0) {
    const option = document.createElement('option');
    option.value = '';
    option.disabled = true;
    option.selected = true;
    option.textContent = 'No peers yet';
    peerSelectEl.appendChild(option);
    peerSelectEl.disabled = true;
    return;
  }

  peerSelectEl.disabled = false;
  const placeholder = document.createElement('option');
  placeholder.value = '';
  placeholder.disabled = true;
  placeholder.selected = true;
  placeholder.textContent = 'Select a peer';
  peerSelectEl.appendChild(placeholder);

  for (const peerId of peers) {
    const option = document.createElement('option');
    option.value = peerId;
    option.textContent = peerId;
    peerSelectEl.appendChild(option);
  }
};

const upsertPeer = (peerId) => {
  if (!peerId) return;
  knownPeers.add(peerId);
  renderPeerOptions();
  if (peerSelectEl.value !== peerId && !peerSelectEl.value) {
    peerSelectEl.value = peerId;
  }
};

const removePeer = (peerId) => {
  if (!peerId) return;
  knownPeers.delete(peerId);
  renderPeerOptions();
};

const wireButton = (id, handler) => {
  const button = document.getElementById(id);
  button.addEventListener('click', async () => {
    button.disabled = true;
    try {
      await handler();
    } finally {
      button.disabled = false;
    }
  });
};

const runAction = async (label, action, { successLabel, onSuccess, logResult = true } = {}) => {
  setLastAction(`${label}…`);
  try {
    const value = await action();
    onSuccess?.(value);
    if (logResult) {
      appendResult(successLabel ?? label, value ?? 'ok');
    }
    setLastAction(`${label} complete`, 'good');
    return value;
  } catch (error) {
    const message = error?.message ?? String(error);
    appendResult(`${label} failed`, message);
    setLastAction(`${label} failed`, 'bad');
    throw error;
  }
};

const activateTab = (targetId) => {
  tabButtons.forEach((button) => {
    const active = button.dataset.tabTarget === targetId;
    button.setAttribute('aria-selected', String(active));
  });

  tabPanels.forEach((panel) => {
    panel.hidden = panel.id !== targetId;
  });
};

let listenersInstalled = false;
const installListeners = async () => {
  if (listenersInstalled) {
    return;
  }
  listenersInstalled = true;

  const logEvent = (name) => (event) => {
    if (name === 'state') {
      const nextState = event?.state ?? event?.value ?? event?.status;
      if (typeof nextState === 'string') {
        setRuntimeState(nextState, nextState.toLowerCase().includes('run') ? 'good' : 'accent');
        if (!sameJson(event, lastStateSnapshot)) {
          appendResult(name, event);
          lastStateSnapshot = event;
          lastLoggedState = nextState;
        }
        return;
      }
    }

    if (name === 'found') {
      const peerId = event?.peerId ?? event?.id ?? event?.peer?.id;
      upsertPeer(peerId);
    }

    if (name === 'lost') {
      const peerId = event?.peerId ?? event?.id ?? event?.peer?.id;
      removePeer(peerId);
    }

    appendResult(name, event);
  };

  void MeshLink.addListener('state', logEvent('state'));
  void MeshLink.addListener('message', logEvent('message'));
  void MeshLink.addListener('found', logEvent('found'));
  void MeshLink.addListener('peerStateChanged', logEvent('peerStateChanged'));
  void MeshLink.addListener('lost', logEvent('lost'));
  void MeshLink.addListener('peerEvent', logEvent('peerEvent'));
  void MeshLink.addListener('diagnosticEvent', logEvent('diagnosticEvent'));
};

const refreshPermissions = async (source = 'checkPermissions') => {
  const status = await MeshLink.checkPermissions();
  setPermissionState(status);
  appendResult(source, formatPermissionSummary(status));
  return status;
};

const init = async () => {
  await installListeners();

  tabButtons.forEach((button) => {
    button.addEventListener('click', () => activateTab(button.dataset.tabTarget));
  });

  wireButton('checkPermissionsBtn', async () => {
    setLastAction('Checking permissions…');
    await refreshPermissions('checkPermissions');
    setLastAction('Permissions checked', 'good');
  });

  wireButton('requestPermissionsBtn', async () => {
    setLastAction('Requesting Android permissions…');
    const status = await MeshLink.requestPermissions();
    setPermissionState(status);
    appendResult('requestPermissions', formatPermissionSummary(status));
    setLastAction('Permissions requested', 'good');
  });

  wireButton('createBtn', async () => {
    await runAction('create', () => MeshLink.create(getConfig()), {
      successLabel: 'runtime created',
      logResult: false,
      onSuccess: () => {
        setRuntimeState('Configured', 'accent');
        appendResult('runtime', 'Configured');
      },
    });
  });

  wireButton('startBtn', async () => {
    await runAction('start', () => MeshLink.start(), {
      onSuccess: () => setRuntimeState('Running', 'good'),
    });
  });

  wireButton('pauseBtn', async () => {
    await runAction('pause', () => MeshLink.pause(), {
      onSuccess: () => setRuntimeState('Paused', 'warn'),
    });
  });

  wireButton('resumeBtn', async () => {
    await runAction('resume', () => MeshLink.resume(), {
      onSuccess: () => setRuntimeState('Running', 'good'),
    });
  });

  wireButton('stopBtn', async () => {
    await runAction('stop', () => MeshLink.stop(), {
      onSuccess: () => setRuntimeState('Stopped', 'accent'),
    });
  });

  wireButton('sendBtn', async () => {
    const peerId = getSelectedPeerId();
    const payload = document.getElementById('payload').value;
    const priority = document.getElementById('priority').value;

    if (!peerId) {
      setLastAction('Select a peer first', 'warn');
      appendResult('send failed', 'Select a discovered peer before sending');
      return;
    }

    await runAction('send', () =>
      MeshLink.send({
        peerId,
        payload: encodeBase64(payload),
        priority,
      }),
    );
  });

  wireButton('forgetPeerBtn', async () => {
    const peerId = document.getElementById('peerId').value.trim();
    await runAction('forgetPeer', () => MeshLink.forgetPeer({ peerId }));
  });

  wireButton('batteryBtn', async () => {
    const level = Number(document.getElementById('batteryLevel').value);
    const isCharging = document.getElementById('batteryCharging').value === 'true';

    await runAction('updateBattery', () =>
      MeshLink.updateBattery({
        level,
        isCharging,
      }),
    );
  });

  wireButton('clearLogBtn', async () => {
    resultEl.textContent = 'Log cleared. New events will appear here.';
    setLastAction('Log cleared', 'accent');
  });

  renderPeerOptions();

  try {
    await refreshPermissions('startup check');
  } catch (error) {
    appendResult('checkPermissions failed', error?.message ?? String(error));
    setPermissionState({ bluetooth: 'unknown' });
  }

  appendResult('ready', 'MeshLink demo loaded');
};

window.addEventListener('DOMContentLoaded', () => {
  activateTab('setupPanel');
  runtimeConfigToggleEl?.addEventListener('click', () => {
    const willOpen = runtimeConfigEl?.hidden;
    if (runtimeConfigEl) {
      runtimeConfigEl.hidden = !willOpen;
    }
    runtimeConfigToggleEl.setAttribute('aria-expanded', String(Boolean(willOpen)));
  });
  void init();
});
