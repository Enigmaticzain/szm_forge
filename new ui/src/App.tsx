import React, { useEffect } from 'react';
import { useTheme } from './store/ThemeContext';
import ModernApp from './ModernApp';
import LegacyApp from './LegacyApp';

const App: React.FC = () => {
  const { activeTheme, colorScheme } = useTheme();

  // Apply global classes to html and body to scope layout + ergonomic color scheme
  useEffect(() => {
    const layoutClass = activeTheme === 'theme1' ? 'legacy-theme' : 'modern-theme';
    const schemeClass = colorScheme === 'daylight' ? 'daylight-theme' : 'slate-theme';
    document.body.className = `${layoutClass} ${schemeClass}`;
    document.documentElement.classList.toggle('daylight-theme', colorScheme === 'daylight');
  }, [activeTheme, colorScheme]);

  if (activeTheme === 'theme1') {
    return <LegacyApp />;
  }

  return <ModernApp />;
};

export default App;
