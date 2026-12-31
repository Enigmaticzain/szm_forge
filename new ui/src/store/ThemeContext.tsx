import React, { createContext, useCallback, useContext, useEffect, useState, ReactNode } from "react";

export type ThemeMode = 'theme1' | 'theme2';
export type ColorMode = 'dark' | 'light';

interface ThemeContextType {
  activeTheme: ThemeMode;
  setTheme: (theme: ThemeMode) => void;
  colorMode: ColorMode;
  setColorMode: (mode: ColorMode) => void;
  highContrast: boolean;
  setHighContrast: (enabled: boolean) => void;
  reducedMotion: boolean;
  setReducedMotion: (enabled: boolean) => void;
}

const ThemeContext = createContext<ThemeContextType>({
  activeTheme: 'theme2',
  setTheme: () => {},
  colorMode: 'dark',
  setColorMode: () => {},
  highContrast: false,
  setHighContrast: () => {},
  reducedMotion: false,
  setReducedMotion: () => {},
});

export const useTheme = () => useContext(ThemeContext);

function storedValue<T extends string>(key: string, fallback: T, allowed: readonly T[]): T {
  try {
    const value = localStorage.getItem(key) as T;
    return allowed.includes(value) ? value : fallback;
  } catch {
    return fallback;
  }
}

function storedBoolean(key: string, fallback: boolean): boolean {
  try {
    const value = localStorage.getItem(key);
    return value === 'true' ? true : value === 'false' ? false : fallback;
  } catch {
    return fallback;
  }
}

function storeValue(key: string, value: string): void {
  try { localStorage.setItem(key, value); } catch { /* storage is optional */ }
}

export const ThemeProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [activeTheme, setActiveTheme] = useState<ThemeMode>(() =>
    storedValue('szm-theme', 'theme2', ['theme1', 'theme2'] as const),
  );
  const [colorMode, setColorModeState] = useState<ColorMode>(() =>
    storedValue('szm-color-mode', 'dark', ['dark', 'light'] as const),
  );
  const [highContrast, setHighContrastState] = useState(() => storedBoolean('szm-high-contrast', false));
  const [reducedMotion, setReducedMotionState] = useState(() =>
    storedBoolean('szm-reduced-motion', window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false),
  );

  useEffect(() => {
    document.documentElement.dataset.szmMode = colorMode;
    document.documentElement.style.colorScheme = colorMode;
  }, [colorMode]);

  useEffect(() => {
    document.documentElement.dataset.szmContrast = highContrast ? 'high' : 'normal';
    storeValue('szm-high-contrast', String(highContrast));
  }, [highContrast]);

  useEffect(() => {
    document.documentElement.dataset.szmMotion = reducedMotion ? 'reduce' : 'full';
    storeValue('szm-reduced-motion', String(reducedMotion));
  }, [reducedMotion]);

  const setTheme = useCallback((theme: ThemeMode) => {
    storeValue('szm-theme', theme);
    setActiveTheme(theme);
  }, []);

  const setColorMode = useCallback((mode: ColorMode) => {
    storeValue('szm-color-mode', mode);
    setColorModeState(mode);
  }, []);

  const setHighContrast = useCallback((enabled: boolean) => setHighContrastState(enabled), []);
  const setReducedMotion = useCallback((enabled: boolean) => setReducedMotionState(enabled), []);

  return (
    <ThemeContext.Provider value={{
      activeTheme, setTheme, colorMode, setColorMode,
      highContrast, setHighContrast, reducedMotion, setReducedMotion,
    }}>
      {children}
    </ThemeContext.Provider>
  );
};
