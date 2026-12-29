const WINDOW = 10_000; // milliseconds

/** Counts tries. False when this one had `most` in the last 10 seconds. In memory, like Better Auth's own limit. */
export function limitOf(most: number) {
  const tries = new Map<string, number[]>();
  return (who: string): boolean => {
    const now = Date.now();
    for (const [id, times] of tries) if (times.at(-1)! <= now - WINDOW) tries.delete(id);
    const recent = (tries.get(who) ?? []).filter((time) => time > now - WINDOW);
    if (recent.length >= most) return false;
    tries.set(who, [...recent, now]);
    return true;
  };
}
