import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { recordClientAuditEvent } from "@/api/audit";
import { getAccessToken } from "@/api/client";
import { en } from "@/i18n/locales/en";
import { es, type TranslationKey } from "@/i18n/locales/es";
import type { Language } from "@/types/api";

export const LANG_STORAGE_KEY = "sentinelx_lang";

export type LanguageChangeSource = "ui" | "chatbot";

const DICTIONARIES: Record<Language, Record<TranslationKey, string>> = { es, en };

let activeLanguageRef: Language = "es";

export function getActiveLanguage(): Language {
  return activeLanguageRef;
}

export function setActiveLanguageSync(lang: Language): void {
  activeLanguageRef = lang;
  if (typeof document !== "undefined") {
    document.documentElement.lang = lang;
  }
}

export function translate(
  lang: Language,
  key: TranslationKey,
  vars?: Record<string, string | number>
): string {
  const dict = DICTIONARIES[lang] ?? es;
  let template: string = dict[key] ?? es[key] ?? key;
  if (vars) {
    for (const [varKey, varVal] of Object.entries(vars)) {
      template = template.replace(new RegExp(`\\{${varKey}\\}`, "g"), String(varVal));
    }
  }
  return template;
}

export interface I18nContextValue {
  language: Language;
  setLanguage: (next: Language, source?: LanguageChangeSource) => void;
  toggleLanguage: () => void;
  t: (key: TranslationKey, vars?: Record<string, string | number>) => string;
}

const DEFAULT_I18N_VALUE: I18nContextValue = {
  language: "es",
  setLanguage: () => {},
  toggleLanguage: () => {},
  t: (key, vars) => translate("es", key, vars),
};

const I18nContext = createContext<I18nContextValue>(DEFAULT_I18N_VALUE);

function readInitialLanguage(): Language {
  try {
    const saved = window.localStorage.getItem(LANG_STORAGE_KEY);
    if (saved === "es" || saved === "en") {
      return saved;
    }
  } catch {
    // Ignore storage access errors
  }
  return "es";
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [language, setLanguageState] = useState<Language>(() => {
    const initial = readInitialLanguage();
    setActiveLanguageSync(initial);
    return initial;
  });

  useEffect(() => {
    setActiveLanguageSync(language);
    try {
      window.localStorage.setItem(LANG_STORAGE_KEY, language);
    } catch {
      // Ignore storage persistence errors
    }
  }, [language]);

  const setLanguage = useCallback((next: Language, source: LanguageChangeSource = "ui") => {
    setLanguageState((prev) => {
      if (prev === next) return prev;
      setActiveLanguageSync(next);
      try {
        window.localStorage.setItem(LANG_STORAGE_KEY, next);
      } catch {
        // Ignore storage persistence errors
      }
      if (source === "ui" && getAccessToken()) {
        void recordClientAuditEvent({
          action: "language_change",
          module: "ui",
          details: { from: prev, to: next, trigger: "ui_toggle" },
        });
      }
      return next;
    });
  }, []);

  const toggleLanguage = useCallback(() => {
    setLanguageState((prev) => {
      const next: Language = prev === "es" ? "en" : "es";
      setActiveLanguageSync(next);
      try {
        window.localStorage.setItem(LANG_STORAGE_KEY, next);
      } catch {
        // Ignore storage persistence errors
      }
      if (getAccessToken()) {
        void recordClientAuditEvent({
          action: "language_change",
          module: "ui",
          details: { from: prev, to: next, trigger: "ui_toggle" },
        });
      }
      return next;
    });
  }, []);

  const t = useCallback(
    (key: TranslationKey, vars?: Record<string, string | number>) =>
      translate(language, key, vars),
    [language]
  );

  const value = useMemo<I18nContextValue>(
    () => ({
      language,
      setLanguage,
      toggleLanguage,
      t,
    }),
    [language, setLanguage, toggleLanguage, t]
  );

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nContextValue {
  return useContext(I18nContext);
}

export type { TranslationKey };
