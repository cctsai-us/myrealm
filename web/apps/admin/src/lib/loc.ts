// era.json names are {en, ja, zh_tw, zh_cn}: pick the admin site's language (zh-TW -> zh_tw), zh_tw when it is missing.
export type Name = Record<string, unknown>;                          // one 4-language name (+ extra keys like status)
export const loc = (n: Name | undefined, locale: string) =>          // name in the current language
  String(n?.[locale.replace('-', '_').toLowerCase()] ?? n?.zh_tw ?? '');   // fallback: zh_tw, then empty; always a string
