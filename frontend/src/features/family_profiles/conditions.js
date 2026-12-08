export const conditionLabels = {
  diabetes: 'Tiểu đường',
  kidney_disease: 'Suy thận',
  cardiovascular_disease: 'Tim mạch',
  hypertension: 'Tăng huyết áp',
};

export const supportedConditions = (values = []) =>
  values.filter((value) => Object.hasOwn(conditionLabels, value));

export const hasLegacyConditions = (values = []) =>
  values.some((value) => value !== 'none' && !Object.hasOwn(conditionLabels, value));
