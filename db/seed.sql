-- Example data for a laptop, never for a real deployment. Running it again changes nothing.
-- The examples are from yesterday: the hourly job removes records after 90 days, these too, and the next start adds them again.
-- Everything is invented: names start with "demo", and the addresses are from the ranges kept for documentation.

INSERT INTO engine.user_context (app, user_id, known_devices, proven_devices, last_ip, last_geo_data)
VALUES ('first', 'demo_seller', '{demo_laptop}', '{demo_laptop}', '203.0.113.10', '{"city": "London", "country": "GB", "coords": null}')
ON CONFLICT DO NOTHING;

INSERT INTO engine.audit_logs (app, event_id, created_at, payload)
SELECT
    'first',
    event_id,
    at,
    jsonb_build_object(
        'event_id', event_id,
        'correlation_id', 'corr_' || event_id,
        'timestamp', at,
        'environment', 'demo',
        'actor', jsonb_build_object(
            'user_id', user_id, 'role', 'customer', 'session_id', 'demo_session_' || user_id, 'session_age_seconds', 120),
        'network_context', jsonb_build_object(
            'ip_address', ip,
            'geo_location', jsonb_build_object('country', country, 'city', city, 'lat', lat, 'lng', lng),
            'client_fingerprint', jsonb_build_object('device_id', device, 'user_agent', 'Mozilla/5.0 (demo)')),
        'action_context', jsonb_build_object(
            'service', 'payouts', 'action_type', action, 'resource_target', 'demo_account', 'details', '{}'::jsonb),
        'sentinel_analysis', jsonb_build_object(
            'engine_version', 'demo', 'risk_score', risk, 'decision', decision, 'anomaly_vectors', to_jsonb(signs)),
        'security_enforcement', jsonb_build_object(
            'mfa_status', 'verified', 'policy_applied', 'POLICY_SENTINEL_ML'))
FROM (VALUES
    ('evt_demo_1', now() - interval '1 day', 'demo_seller', 'demo_laptop', '203.0.113.10', 'GB', 'London',
     51.5, -0.1, 'login', 0.08, 'ALLOW', '{}'::text[]),
    ('evt_demo_2', now() - interval '1 day' + interval '4 minutes', 'demo_seller', 'demo_phone', '203.0.113.10', 'GB', 'London',
     51.5, -0.1, 'change_payout_method', 0.55, 'CHALLENGE', '{}'::text[]),
    ('evt_demo_3', now() - interval '1 day' + interval '6 minutes', 'demo_bot', 'demo_script', '198.51.100.7', 'US', 'Chicago',
     41.9, -87.6, 'withdraw', 1.0, 'BLOCK', '{unknown_user_agent,mouse_teleportation_1.00}'::text[])
) AS example (event_id, at, user_id, device, ip, country, city, lat, lng, action, risk, decision, signs)
ON CONFLICT DO NOTHING;

-- The examples come with their reviews, so the auditor doesn't get to see them.
DELETE FROM auditor.review_queue WHERE payload->>'environment' = 'demo';

INSERT INTO auditor.agent_traces (app, event_id, agent_role, status, output)
SELECT 'first', 'evt_demo_3', step.*
FROM (VALUES
    ('TRIAGE', 'COMPLETED', '{"risk": "HIGH", "search_vectors": ["automated withdrawal"]}'::jsonb),
    ('JUDGE', 'COMPLETED', '{"verdict": "BLOCK", "confidence": 97, "reason": "Example review, not a real one."}'::jsonb)
) AS step
WHERE NOT EXISTS (SELECT FROM auditor.agent_traces WHERE event_id = 'evt_demo_3');

INSERT INTO auditor.reviews (app, event_id, user_id, engine_decision, outcome, recommendation, confidence, reason)
VALUES
    ('first', 'evt_demo_1', 'demo_seller', 'ALLOW', 'CLEARED', NULL, NULL, 'A customer with a low risk, no signs, and nothing that a policy names.'),
    ('first', 'evt_demo_2', 'demo_seller', 'CHALLENGE', 'WAITS_FOR_PERSON', NULL, NULL, 'The AI''s answer could not be read. Example, not a real review.'),
    ('first', 'evt_demo_3', 'demo_bot', 'BLOCK', 'RECOMMENDED', 'BLOCK', 97, 'Example review, not a real one.')
ON CONFLICT DO NOTHING;

INSERT INTO dashboard.users (email, role) VALUES ('analyst@example.com', 'admin') ON CONFLICT DO NOTHING;
