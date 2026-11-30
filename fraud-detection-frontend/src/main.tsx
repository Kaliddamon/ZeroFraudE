import React from 'react';
import ReactDOM from 'react-dom/client';
import { App } from './app/App';
import './index.css';

async function enableMocking() {
  if (import.meta.env.VITE_USE_MOCKS !== 'true') {
    return;
  }
  if (import.meta.env.PROD) {
    throw new Error('MSW cannot be enabled in a production build');
  }
  const { worker } = await import('./mocks/browser');
  return worker.start({
    onUnhandledRequest: 'bypass',
  });
}

// Iniciar aplicación
enableMocking().then(() => {
  // fix ReactDOM import dynamically or statically since react-cast is a typo
  import('react-dom/client').then((ReactDOM) => {
    ReactDOM.createRoot(document.getElementById('root')!).render(
      <React.StrictMode>
        <App />
      </React.StrictMode>
    );
  });
});