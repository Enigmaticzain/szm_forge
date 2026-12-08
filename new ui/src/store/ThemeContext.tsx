import React, { createContext, useContext, useState, useCallback, ReactNode } from 'react';

export type ThemeMode = 'theme1' | 'theme2';
export type ColorSchemeMode = 'slate' | 'daylight';

interface ThemeContextType {
  activeTheme: ThemeMode;
  setTheme: (theme: ThemeMode) => void;
  colorScheme: ColorSchemeMode;
  setColorScheme: (scheme: ColorSchemeMode) => void;
  toggleColorScheme: () => void;
}

const ThemeContext = createContext<ThemeContextType>({
  activeTheme: 'theme2',
  setTheme: () => {},
  colorScheme: 'slate',
  setColorScheme: () => {},
  toggleColorScheme: () => {},
});

export const useTheme = () => useContext(ThemeContext);

export const ThemeProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [activeTheme, setActiveTheme] = useState<ThemeMode>(() => {
    return (localStorage.getItem('szm-theme') as ThemeMode) || 'theme2';
  });

  const [colorScheme, setColorSchemeState] = useState<ColorSchemeMode>(() => {
    const saved = localStorage.getItem('szm-color-scheme');
    return saved === 'daylight' ? 'daylight' : 'slate';
  });

  const setTheme = useCallback((theme: ThemeMode) => {
    localStorage.setItem('szm-theme', theme);
    setActiveTheme(theme);
  }, []);

  const setColorScheme = useCallback((scheme: ColorSchemeMode) => {
    localStorage.setItem('szm-color-scheme', scheme);
    setColorSchemeState(scheme);
  }, []);

  const toggleColorScheme = useCallback(() => {
    setColorSchemeState(prev => {
      const next = prev === 'slate' ? 'daylight' : 'slate';
      localStorage.setItem('szm-color-scheme', next);
      return next;
    });
  }, []);

  return (
    <ThemeContext.Provider value={{ activeTheme, setTheme, colorScheme, setColorScheme, toggleColorScheme }}>
      {children}
    </ThemeContext.Provider>
  );
};
