/** What a key for tests looks like, as lib/apps.ts and db/apps.py make it. Only the engine knows whether it is one (lib/console.ts). */
export const looksLikeTestKey = (key: string) => /^sentinel_test_[\w-]{43}$/.test(key);
/** Somebody took the wrong one. */
export const looksLikeRealKey = (key: string) => /^sentinel_(?!test_)/.test(key);
