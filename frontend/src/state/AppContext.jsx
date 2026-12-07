import { useCallback, useEffect, useRef, useState } from 'react';
import { api, SESSION_KEY } from '../services/api.js';
import { AppContext } from './context.js';

export function AppProvider({ children }) {
  const [ready, setReady] = useState(false);
  const [error, setError] = useState('');
  const [health, setHealth] = useState(null);
  const [households, setHouseholds] = useState([]);
  const [activeId, setActiveId] = useState(() => Number(localStorage.getItem('nutriplan.household')) || null);
  const [members, setMembers] = useState([]);
  const [consents, setConsents] = useState({});
  const [householdLoading, setHouseholdLoading] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const [participant, setParticipant] = useState(() => localStorage.getItem('nutriplan.participant') || '');
  const [usingDemo, setUsingDemo] = useState(() => !!localStorage.getItem('nutriplan.previousSession'));
  const activeRef = useRef(activeId);
  const dataHouseholdRef = useRef(null);
  activeRef.current = activeId;

  const refreshProfiles = useCallback(async (preferredId) => {
    const profiles = await api('/profiles');
    const list = profiles.map(profile => ({ id: profile.profile_id, name: profile.household_name, members: profile.members }));
    setHouseholds(list);
    const desired = preferredId ?? activeRef.current;
    setActiveId(list.some(item => item.id === desired) ? desired : list[0]?.id || null);
    setRefreshKey(key => key + 1);
    return list;
  }, []);

  const refreshHealth = useCallback(async () => {
    try { setHealth(await api('/health', { auth: false, timeout: 7000 })); }
    catch (failure) { setHealth(failure.payload?.services ? failure.payload : { status: 'degraded', services: { db: 'down', vision: 'down', llm: 'disabled' } }); }
  }, []);

  const bootstrap = useCallback(async () => {
    setReady(false);
    setError('');
    try {
      if (!localStorage.getItem(SESSION_KEY)) {
        const session = await api('/sessions', { method: 'POST', auth: false });
        localStorage.setItem(SESSION_KEY, session.token);
      }
      await refreshProfiles();
      setReady(true);
    } catch (failure) { setError(failure.message); }
  }, [refreshProfiles]);

  useEffect(() => { bootstrap(); refreshHealth(); const timer = setInterval(refreshHealth, 30000); return () => clearInterval(timer); }, [bootstrap, refreshHealth]);
  useEffect(() => {
    if (activeId) localStorage.setItem('nutriplan.household', String(activeId));
    else localStorage.removeItem('nutriplan.household');
    if (!activeId || !ready) { setMembers([]); setConsents({}); setHouseholdLoading(false); return; }
    if (dataHouseholdRef.current !== activeId) { setMembers([]); setConsents({}); dataHouseholdRef.current = activeId; }
    let current = true;
    setHouseholdLoading(true);
    Promise.all([api(`/members?householdId=${activeId}`), api(`/consents?householdId=${activeId}`)])
      .then(([people, permissions]) => { if (current) { setMembers(people.data); setConsents(permissions.data.consents); } })
      .catch(failure => { if (current) setError(failure.message); })
      .finally(() => { if (current) setHouseholdLoading(false); });
    return () => { current = false; };
  }, [activeId, ready, refreshKey]);

  async function seedDemo() {
    const result = await api('/dev/seed-demo', { method: 'POST', auth: false, body: { reset: false } });
    if (!localStorage.getItem('nutriplan.previousSession')) localStorage.setItem('nutriplan.previousSession', JSON.stringify({ token: localStorage.getItem(SESSION_KEY), householdId: activeRef.current }));
    localStorage.setItem(SESSION_KEY, result.data.token);
    setUsingDemo(true);
    localStorage.removeItem('nutriplan.lastMeal');
    setError('');
    await refreshProfiles(result.data.householdId);
    setReady(true);
  }

  async function restoreSession() {
    const previous = JSON.parse(localStorage.getItem('nutriplan.previousSession') || 'null');
    if (!previous?.token) return;
    localStorage.setItem(SESSION_KEY, previous.token);
    await refreshProfiles(previous.householdId);
    localStorage.removeItem('nutriplan.previousSession');
    setUsingDemo(false);
    setError('');
    setReady(true);
  }

  async function updateConsent(values) {
    const result = await api('/consents', { method: 'PUT', body: { householdId: activeId, policyVersion: '0.1', consents: values } });
    setConsents(result.data.consents);
  }

  function track(type, task, meta = {}) {
    if (!consents.usage_analytics || !/^P[0-9]{1,4}$/.test(participant)) return;
    let study = sessionStorage.getItem('nutriplan.study');
    if (!study) { study = `study_${crypto.randomUUID()}`; sessionStorage.setItem('nutriplan.study', study); }
    // Only opaque IDs, booleans and fixed event names are sent; never profile data.
    api('/events', { method: 'POST', body: { sessionId: study, participantId: participant, events: [{ type, ...(task ? { task } : {}), at: new Date().toISOString(), meta }] } }).catch(() => {});
  }

  return <AppContext.Provider value={{
    ready, error, health, households, activeId, members, consents, householdLoading,
    activeHousehold: households.find(item => item.id === activeId),
    selectHousehold: setActiveId, refreshProfiles, refreshHealth, bootstrap, seedDemo,
    refreshHousehold: () => setRefreshKey(key => key + 1), updateConsent, track,
    participant, setParticipant: value => { setParticipant(value); localStorage.setItem('nutriplan.participant', value); },
    usingDemo, restoreSession,
    newSession: () => { localStorage.removeItem(SESSION_KEY); localStorage.removeItem('nutriplan.lastMeal'); setActiveId(null); bootstrap(); },
  }}>{children}</AppContext.Provider>;
}

