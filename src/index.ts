import { registerPlugin } from '@capacitor/core';

import type { MeshLinkPlugin } from './definitions';

const MeshLink = registerPlugin<MeshLinkPlugin>('MeshLink', {
  web: () => import('./web').then((m) => new m.MeshLinkWeb()),
});

export * from './definitions';
export { MeshLink };
