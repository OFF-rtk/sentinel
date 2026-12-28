/**
 * A record as the pages get it. The engine writes records from what callers send, so the types promise nothing about a
 * value: lib/text.ts makes it fit to show.
 */
export type LogPayload = {
  event_id?: string;
  actor?: { user_id?: unknown; role?: unknown; session_age_seconds?: unknown } | null;
  action_context?: {
    service?: unknown; action_type?: unknown; resource_target?: unknown;
    details?: { amount?: unknown; currency?: unknown } | null;
  } | null;
  network_context?: {
    ip_address?: unknown;
    geo_location?: { city?: unknown; country?: unknown; lat?: unknown; lng?: unknown } | null;
    client_fingerprint?: { user_agent?: unknown; device_id?: unknown } | null;
  } | null;
  sentinel_analysis?: { decision?: unknown; risk_score?: unknown; anomaly_vectors?: unknown } | null;
};

/** What the auditor's review ended in (db/migrations/0007_reviews.sql). It changes nobody's access. */
export type Review = {
  outcome: "CLEARED" | "RECOMMENDED" | "WAITS_FOR_PERSON" | "NOT_REVIEWED";
  recommendation: "ALLOW" | "BLOCK" | null;
  reason: string;
};

/** What a person did, when and why (db/migrations/0017_lifts.sql). */
export type Done = { analyst: string; reason: string; at: string };
export type Verdict = Done & { verdict: "ALLOW" | "BLOCK" };
export type Block = {
  /** The case where it began, and where it can be lifted. Another one than this when the record is a try during a block */
  event_id: string;
  reason: string;
  ends_at: string;
  ended: boolean;
  /** Older than 24 hours: it no longer makes the device strict either, so there is nothing to lift */
  over: boolean;
  lift: Done | null;
};
export type Look = { analyst: string; at: string };

export type LogEntry = {
  id: string;
  /** Which app the record is from. The same user name in another app is another person */
  app: string;
  event_id: string;
  created_at: string;
  payload: LogPayload;
  /** The feed only */
  review?: Pick<Review, "outcome" | "recommendation"> | null;
  /** The feed only: a person gave a verdict */
  judged?: boolean;
  /** The list of waiting cases only: how many wait in all */
  total?: number | null;
  /** One case only: set when the record is too large to send whole */
  cut?: { characters: number; start: string } | null;
};

export const MAX_WHOLE = 100_000; // characters of a record that is sent whole

const short = (column: string, path: string) => `left(${column} #>> '{${path}}', 200)`;
const onlyNumber = (column: string, path: string) =>
  `CASE jsonb_typeof(${column} #> '{${path}}') WHEN 'number' THEN ${column} #> '{${path}}' END`;

/** SQL: the summary of `l.payload`, everything the pages show, each text cut (PRIV-30). Join it with `CROSS JOIN LATERAL`. */
export const SUMMARY = `(
  SELECT jsonb_build_object(
    'event_id', l.event_id,
    'actor', jsonb_build_object('user_id', ${short("actor", "user_id")}, 'role', ${short("actor", "role")},
      'session_age_seconds', ${onlyNumber("actor", "session_age_seconds")}),
    'action_context', jsonb_build_object('service', ${short("action_context", "service")},
      'action_type', ${short("action_context", "action_type")}, 'resource_target', ${short("action_context", "resource_target")},
      'details', jsonb_build_object('amount', ${short("action_context", "details,amount")},
        'currency', ${short("action_context", "details,currency")})),
    'network_context', jsonb_build_object('ip_address', ${short("network_context", "ip_address")},
      'geo_location', jsonb_build_object('city', ${short("network_context", "geo_location,city")},
        'country', ${short("network_context", "geo_location,country")},
        'lat', ${onlyNumber("network_context", "geo_location,lat")}, 'lng', ${onlyNumber("network_context", "geo_location,lng")}),
      'client_fingerprint', jsonb_build_object('device_id', ${short("network_context", "client_fingerprint,device_id")},
        'user_agent', ${short("network_context", "client_fingerprint,user_agent")})),
    'sentinel_analysis', jsonb_build_object('decision', ${short("sentinel_analysis", "decision")},
      'risk_score', ${onlyNumber("sentinel_analysis", "risk_score")},
      'anomaly_vectors', (SELECT coalesce(jsonb_agg(left(sign, 100)), '[]') FROM (
        SELECT sign FROM jsonb_array_elements_text(CASE jsonb_typeof(sentinel_analysis->'anomaly_vectors')
          WHEN 'array' THEN sentinel_analysis->'anomaly_vectors' ELSE '[]' END) AS sign LIMIT 20) AS signs))
  ) AS summary
  FROM jsonb_to_record(CASE jsonb_typeof(l.payload) WHEN 'object' THEN l.payload ELSE '{}' END)
    AS parts(actor jsonb, action_context jsonb, network_context jsonb, sentinel_analysis jsonb)
)`;
