import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import './styles/fonts.css';
import './styles/tokens.css';
import './components/components.css';
import './layouts/layout.css';
import './styles/flows.css';
import './styles/meal-flow.css';
import './styles/menu.css';
import './styles/auth.css';
import './styles/privacy.css';
import './styles/modal.css';
import './styles/accessibility.css';
import './styles/warm-bridge.css';
import App from './App.jsx';
import SessionProvider from './hooks/SessionProvider.jsx';

ReactDOM.createRoot(document.getElementById('root')).render(
  <BrowserRouter>
    <SessionProvider>
      <App />
    </SessionProvider>
  </BrowserRouter>,
);
