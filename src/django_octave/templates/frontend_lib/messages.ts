// django-octave:lib 4
// The texts of the app come from src/locales/*.json through vue-i18n. Components call `t`.
import { i18n } from '../i18n'

export type Params = Record<string, string | number>

/** The text for a key in the current language, with `{name}` placeholders filled. */
export function t(key: string, params: Params = {}): string {
  return i18n.global.t(key, params)
}

/** Whether a key exists in the current language or the fallback language. */
export function has(key: string): boolean {
  return i18n.global.te(key) || i18n.global.te(key, i18n.global.fallbackLocale.value as string)
}
