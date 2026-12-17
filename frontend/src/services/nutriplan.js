import { authenticate, clearSession, currentSession, request as fetchApi } from './api.js';
export { levels as assessmentLabels } from './api.js';

async function request(path, options) {
  const result = await fetchApi(path, options);
  if (options?.raw || (result && Object.hasOwn(result, 'data'))) return result;
  return { data: result };
}

export const mealLabels = {
  breakfast: 'Bữa sáng', lunch: 'Bữa trưa', dinner: 'Bữa tối',
  snack: 'Bữa phụ', snack2: 'Bữa phụ 2', snack3: 'Bữa phụ 3',
};
function mapMember(member) {
  return {
    ...member,
    id: String(member.memberId ?? member.member_id),
    avatar: member.name.trim().split(/\s+/).slice(-2).map((word) => word[0]).join('').toUpperCase(),
    color: '#e5eee6',
    relation: 'Thành viên',
    energyGoalKcal: member.energyGoalKcal ?? member.energy_target_kcal,
    goal: (member.energyGoalKcal ?? member.energy_target_kcal)
      ? `${member.energyGoalKcal ?? member.energy_target_kcal} kcal/ngày` : '',
  };
}

function mapMeal(meal) {
  const memberIds = meal.levels.map(({ memberId }) => String(memberId));
  return {
    ...meal,
    id: String(meal.mealId),
    memberIds,
    date: meal.eatenAt.slice(0, 10),
    meal: mealLabels[meal.mealType] || 'Bữa ăn',
    name: meal.itemNames.join(', ') || 'Bữa ăn',
    score: meal.totals.kcal != null ? `${meal.totals.kcal} kcal` : 'Thêm món để tính dinh dưỡng',
    icon: 'plate',
  };
}

const householdId = () => currentSession()?.householdId;
const getSettings = () => request(`/consents?householdId=${householdId()}`);

function draftItems(plan) {
  return plan.days.flatMap((day, dayIndex) => day.meals.flatMap((meal) => meal.items.map((item) => ({
    dishId: Number(item.dishId), grams: Number(item.grams),
    mealType: meal.mealType, dayIndex: dayIndex + 1,
  }))));
}

function draftBody(plan) {
  return {
    memberId: Number(plan.memberId),
    startDate: plan.startDate,
    energyGoalKcal: Number(plan.energyGoalKcal),
    planningMode: plan.planningMode || 'draft',
    allowFallback: Boolean(plan.validation?.fallbackUsed),
    items: draftItems(plan),
  };
}

export const service = {
  async getSession() {
    const session = currentSession();
    if (!session) return { data: null };
    if (!session.account) {
      localStorage.setItem('nutriplan-legacy-session', JSON.stringify(session));
      clearSession();
      return { data: null };
    }
    try {
      await request(`/households/${session.householdId}`);
      return { data: session };
    } catch (error) {
      if (![401, 404].includes(error.status)) throw error;
      clearSession();
      return { data: null };
    }
  },
  async login({ identifier, password }) {
    return { data: await authenticate('/auth/login', { identifier: identifier.trim(), password }) };
  },
  async register(values) {
    return { data: await authenticate('/auth/register', values) };
  },
  async logout() {
    const token = currentSession()?.token;
    clearSession();
    if (token) await request('/auth/logout', { method: 'POST', token, timeout: 2000 }).catch(() => {});
    return { data: null };
  },
  async getFamily() {
    const { data } = await request(`/members?householdId=${householdId()}`);
    return { data: data.map(mapMember) };
  },
  async addMember(member) {
    const body = {
      householdId: householdId(), name: member.name.trim(), age: member.age,
      conditions: member.conditions, allergies: member.allergies,
      energyGoalKcal: member.energyGoalKcal,
    };
    if (member.weightKg != null) body.weightKg = member.weightKg;
    if (member.heightCm != null) body.heightCm = member.heightCm;
    if (member.texture) body.texture = member.texture;
    if (member.preferences?.length) body.preferences = member.preferences;
    const { data } = await request('/members', { method: 'POST', body });
    return { data: mapMember(data) };
  },
  async updateMember(id, changes) {
    const { data: previous } = await request(`/profiles/${id}`);
    const body = {
      ...previous, name: changes.name.trim(), age: changes.age,
      conditions: changes.conditions, allergies: changes.allergies,
      energy_target_kcal: changes.energyGoalKcal,
    };
    if (changes.weightKg !== undefined) body.weight_kg = changes.weightKg;
    if (changes.heightCm !== undefined) body.height_cm = changes.heightCm;
    if (changes.texture !== undefined) body.texture_requirements = changes.texture;
    if (changes.preferences !== undefined) body.food_preferences = changes.preferences;
    const { data } = await request(`/profiles/${id}`, { method: 'PUT', body });
    return { data: mapMember(data) };
  },
  async removeMember(id) {
    await request(`/profiles/${id}`, { method: 'DELETE' });
    return { data: true };
  },
  async getDiary(memberId) {
    const rows = [];
    const filter = memberId && memberId !== 'all' ? `&memberId=${encodeURIComponent(memberId)}` : '';
    let cursor = 0;
    do {
      const { data, meta } = await request(`/meals?status=all&limit=100&cursor=${cursor}${filter}`);
      rows.push(...data);
      cursor = meta?.nextCursor;
    } while (cursor != null);
    return { data: rows.map(mapMeal).reverse() };
  },
  async removeDiary(id) {
    await request(`/meals/${id}`, { method: 'DELETE' });
    return { data: true };
  },
  async getDiaryDetails(id) {
    return request(`/meals/${id}`);
  },
  getSettings,
  async updateSettings(changes) {
    const { data } = await getSettings();
    return request('/consents', { method: 'PUT', body: {
      householdId: householdId(), policyVersion: data.policyVersion, consents: changes,
    } });
  },
  listPlans: () => request('/menu-plans'),
  getPlan: (planId) => request(`/menu-plans/${planId}`),
  previewMenu: (startDate, energyGoalKcal) => request('/menu-plans/preview', {
    method: 'POST', body: { startDate, energyGoalKcal: Number(energyGoalKcal) },
  }),
  suggestMeal: (mealType, members, excludeDishIds = []) => request('/menu-plans/suggest-meal', {
    method: 'POST',
    body: {
      householdId: householdId(),
      mealType,
      members,
      ...(excludeDishIds?.length ? { excludeDishIds } : {}),
    },
  }),
  async logSuggestedMeal(mealType, memberId, items) {
    const { data: created } = await request('/meals', {
      method: 'POST',
      body: {
        householdId: householdId(),
        mealType,
        memberIds: [Number(memberId)],
        items: items.map((item) => ({ dishId: Number(item.dishId), grams: Number(item.grams) })),
      },
    });
    return request(`/meals/${created.mealId}/confirm`, { method: 'POST', body: {} });
  },
  generateMenu: (memberId, startDate, energyGoalKcal) => request('/menu-plans/generate', {
    method: 'POST', body: {
      memberId: Number(memberId), startDate, days: 1,
      energyGoalKcal: Number(energyGoalKcal), planningMode: 'draft',
    },
  }),
  draftMenu: (memberId, startDate, energyGoalKcal) => request('/menu-plans/draft', {
    method: 'POST', body: {
      memberId: Number(memberId), startDate, days: 1,
      energyGoalKcal: Number(energyGoalKcal), planningMode: 'draft',
    },
  }),
  confirmMenu: (plan) => request('/menu-plans/confirm', { method: 'POST', body: draftBody(plan) }),
  getDraftAlternatives: (plan, itemId) => request('/menu-plans/draft/alternatives', {
    method: 'POST', body: { ...draftBody(plan), itemId: Number(itemId) },
  }),
  exportDraft: (plan) => request('/menu-plans/draft/export', {
    method: 'POST', body: draftBody(plan), raw: true,
  }),
  getAlternatives: (planId, itemId) => request(`/menu-plans/${planId}/items/${itemId}/alternatives`),
  replaceMenuItem: (planId, itemId, dishId, grams) => request(`/menu-plans/${planId}/items/${itemId}`, {
    method: 'PATCH', body: { dishId: Number(dishId), grams: Number(grams) },
  }),
  lockMenuItem: (planId, itemId, locked) => request(`/menu-plans/${planId}/items/${itemId}/lock`, {
    method: 'PUT', body: { locked },
  }),
  regenerateMenu: (planId) => request(`/menu-plans/${planId}/regenerate`, {
    method: 'POST', body: { scope: 'all_unlocked' },
  }),
  undoMenu: (planId) => request(`/menu-plans/${planId}/undo`, { method: 'POST', body: { steps: 1 } }),
  validateMenu: (planId) => request(`/menu-plans/${planId}/validate`, { method: 'POST' }),
  exportMenu: (planId, format) => request(`/menu-plans/${planId}/export?format=${format}`, { raw: true }),
  async removePlan(planId) {
    await request(`/menu-plans/${planId}`, { method: 'DELETE' });
    return { data: true };
  },
};
