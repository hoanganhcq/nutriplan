import { currentSession } from './api.js';
import { service } from './nutriplan.js';

export const USE_MOCK = false;

export const profileApi = {
  ensureSession: async () => ({ session: currentSession() }),
  listProfiles: () => service.getFamily(),
  getProfile: async (id) => {
    const members = await service.getFamily();
    return members.find((m) => String(m.id) === String(id)) ?? null;
  },
  listConsents: async () => {
    const settings = await service.getSettings();
    return Object.entries(settings?.consents || {}).map(([purpose, granted]) => ({
      purpose,
      granted,
    }));
  },
  putConsent: (_id, purpose, body) => service.saveConsent(purpose, Boolean(body?.granted)),
};
