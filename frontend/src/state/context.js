import { createContext, useContext } from 'react';

// Keep context identity separate from component modules during Vite hot reload.
export const AppContext = createContext(null);
export const useApp = () => useContext(AppContext);
