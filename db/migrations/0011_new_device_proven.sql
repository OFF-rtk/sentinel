-- The auditor may ask one thing about the engine's records: was the new device of this session proven? (issue 45, D-074)
-- A first login on a new device gets a CHALLENGE. The engine allows the same session later only when the device was proven with a code in between:
-- in this session, or in another one of the same user. Which one is not in the records. Then nobody needs to look at the login.
-- The auditor still can't read the records themselves: the answer is only yes or no.

-- Hash: a session's name in an old record can be longer than an ordinary index takes
CREATE INDEX audit_logs_session ON engine.audit_logs USING hash ((payload #>> '{actor,session_id}'));

-- Yes when the session of this record was asked for a code because of a new device, up to this record, and was allowed after that, from this
-- record on. Never when the engine blocked something in the session.
-- SECURITY DEFINER: runs with the rights of the table's owner.
CREATE FUNCTION auditor.new_device_proven(asked text) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
    WITH this AS (
        SELECT id, payload #>> '{actor,session_id}' AS session, payload #>> '{actor,user_id}' AS person
        FROM engine.audit_logs WHERE event_id = asked
    ), of_session AS MATERIALIZED (
        SELECT l.id, l.payload #>> '{sentinel_analysis,decision}' AS decision,
            l.payload #> '{sentinel_analysis,anomaly_vectors}' ? 'unknown_device' AS new_device
        FROM engine.audit_logs l JOIN this ON l.payload #>> '{actor,session_id}' = this.session AND l.payload #>> '{actor,user_id}' = this.person
    )
    SELECT EXISTS (
        SELECT FROM this
            JOIN of_session question ON question.id <= this.id AND question.decision = 'CHALLENGE' AND question.new_device
            JOIN of_session answer ON answer.id >= this.id AND answer.id > question.id AND answer.decision = 'ALLOW'
    ) AND NOT EXISTS (SELECT FROM of_session WHERE decision = 'BLOCK')
$$;
REVOKE EXECUTE ON FUNCTION auditor.new_device_proven(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION auditor.new_device_proven(text) TO sentinel_auditor;
