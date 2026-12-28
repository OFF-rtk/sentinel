-- Data has an end, and a user can be deleted (issue 55, FR-014, FR-015, SC-005, D-087, D-089, D-119 to D-124, P-107).
--
-- The engine calls two functions here: forget_user() when an app deletes a user, and remove_old_data() every hour (engine/persistence/deletion.py).
-- They run with the rights of the tables' owner, because the engine may not read or change records. Whoever adds a table that holds a user adds
-- it here too: engine/tests/v1/test_deletion.py fails until somebody has thought about it.

-- A model is opened only with the engine's own signature. The models that are there have none, so they count as damaged: each of their users is
-- asked for one proof, and learning starts again
ALTER TABLE engine.user_behavior_models ADD COLUMN signature text;

-- To find the records of a user, and the newest one without reading the others. md5, because a name in an old record can be longer than an index takes;
-- so whoever changes a record also compares the name itself
CREATE INDEX audit_logs_user ON engine.audit_logs (app, md5(payload #>> '{actor,user_id}'), created_at);
CREATE INDEX outcomes_user ON engine.outcomes USING hash (user_id);
CREATE INDEX outcomes_age ON engine.outcomes (created_at);
CREATE INDEX agent_traces_age ON auditor.agent_traces (created_at);

-- --- Deleting a user ---------------------------------------------------------------------------------------------------------------------

-- Deletions that aren't finished: a block may still run, or the auditor still work on a record. Until then the name is here, and only here is it
-- known which random name took its place
CREATE TABLE engine.deletions (
    app         text NOT NULL,
    user_id     text NOT NULL,
    new_name    text NOT NULL,
    deleted_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (app, user_id)
);
ALTER TABLE engine.deletions ENABLE ROW LEVEL SECURITY; -- and no rule: no service sees it

-- What stays of a record. It names what stays and not what goes, so whatever is added to a record later goes too: address, place, device, browser,
-- and everything the app sent along, which can name anybody
CREATE FUNCTION engine.without_person(record jsonb, new_name text) RETURNS jsonb
LANGUAGE sql IMMUTABLE SET search_path = '' AS $$
    SELECT jsonb_strip_nulls(jsonb_build_object(
        'event_id', record -> 'event_id', 'timestamp', record -> 'timestamp', 'environment', record -> 'environment',
        'actor', jsonb_build_object('user_id', new_name, 'role', record #> '{actor,role}', 'session_id', record #> '{actor,session_id}',
            'session_age_seconds', record #> '{actor,session_age_seconds}'),
        'action_context', jsonb_build_object('service', record #> '{action_context,service}', 'action_type', record #> '{action_context,action_type}'),
        'sentinel_analysis', record -> 'sentinel_analysis', 'security_enforcement', record -> 'security_enforcement'))
$$;

-- What was learned and the devices are gone at once. The rest is work for remove_old_data(), which the engine starts right after this.
CREATE FUNCTION engine.forget_user(of_app text, who text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    -- The owner's rights know no rule per app, so it is checked here
    IF of_app IS DISTINCT FROM nullif(current_setting('sentinel.app', true), '') THEN
        RAISE EXCEPTION USING ERRCODE = 'insufficient_privilege', MESSAGE = 'Not the app that is served. As with row-level security, no other one can be reached';
    END IF;
    INSERT INTO engine.deletions (app, user_id, new_name) VALUES (of_app, who, 'deleted_' || replace(gen_random_uuid()::text, '-', ''))
        ON CONFLICT (app, user_id) DO UPDATE SET deleted_at = now();
    DELETE FROM engine.user_context WHERE app = of_app AND user_id = who;
    DELETE FROM engine.user_behavior_models WHERE app = of_app AND user_id = who;
    DELETE FROM engine.user_behavior_models_before_proof WHERE app = of_app AND user_id = who;
END
$$;

-- One round of what a deletion leaves to do. Gives the number of changed rows; 0: nothing to do for now, or finished.
-- A request that was on its way can write something after the deletion, so what came within a minute after it belongs to it as well. Whoever is
-- registered again under the name in that minute starts once more.
CREATE FUNCTION engine.go_on_forgetting(d engine.deletions, most integer) RETURNS integer
LANGUAGE plpgsql SET search_path = '' AS $$
DECLARE
    until CONSTANT timestamptz := d.deleted_at + interval '1 minute';
    gone CONSTANT text := 'Removed, because the user was deleted';
    done integer := 0;
    n integer;
    more boolean;
    under_review boolean;
    blocked text[];
    cleaned text[];
BEGIN
    DELETE FROM engine.user_context WHERE app = d.app AND user_id = d.user_id AND created_at < until;
    GET DIAGNOSTICS n = ROW_COUNT; done := done + n;
    DELETE FROM engine.user_behavior_models WHERE app = d.app AND user_id = d.user_id AND created_at < until;
    GET DIAGNOSTICS n = ROW_COUNT; done := done + n;

    -- Tries during a block are recorded with the name until the block ends, also long after the deletion
    blocked := ARRAY(SELECT session_id FROM engine.blocks WHERE app = d.app AND user_id = d.user_id AND created_at < until);
    UPDATE engine.audit_logs SET payload = engine.without_person(payload, d.new_name) WHERE event_id IN (
        SELECT event_id FROM engine.audit_logs WHERE md5(payload #>> '{actor,user_id}') = md5(d.user_id) AND payload #>> '{actor,user_id}' = d.user_id AND app = d.app
            AND (created_at < until OR payload #>> '{actor,session_id}' = ANY (blocked)) LIMIT most);
    GET DIAGNOSTICS n = ROW_COUNT; done := done + n;
    more := n = most;

    -- The app's own number and the fingerprint can be made from the name
    UPDATE engine.outcomes SET user_id = d.new_name, report = 'deleted_' || gen_random_uuid(), fingerprint = '' WHERE id IN (
        SELECT id FROM engine.outcomes WHERE app = d.app AND user_id = d.user_id AND (created_at < until OR session_id = ANY (blocked)) LIMIT most);
    GET DIAGNOSTICS n = ROW_COUNT; done := done + n;
    more := more OR n = most;

    -- While the auditor works on a record it holds the queue's row, and may write the old name until it lets go. Asked before what it writes is
    -- cleaned: then a review that ends right now is not missed
    UPDATE auditor.review_queue SET payload = engine.without_person(payload, d.new_name) WHERE id IN (
        SELECT id FROM auditor.review_queue WHERE app = d.app AND user_id = d.user_id AND created_at < until LIMIT most FOR UPDATE SKIP LOCKED);
    GET DIAGNOSTICS n = ROW_COUNT; done := done + n;
    under_review := EXISTS (SELECT FROM auditor.review_queue WHERE app = d.app AND user_id = d.user_id AND created_at < until);

    -- Who decided what stays, their texts go
    cleaned := ARRAY(SELECT event_id FROM engine.audit_logs
        WHERE md5(payload #>> '{actor,user_id}') = md5(d.new_name) AND payload #>> '{actor,user_id}' = d.new_name AND app = d.app);
    UPDATE auditor.reviews r SET user_id = d.new_name, reason = gone
    WHERE r.app = d.app AND r.event_id = ANY (cleaned) AND r.user_id <> d.new_name;
    GET DIAGNOSTICS n = ROW_COUNT; done := done + n;
    UPDATE auditor.agent_traces t SET output = jsonb_strip_nulls(jsonb_build_object('removed', true, 'msg', gone,
        'risk', CASE WHEN t.output ->> 'risk' IN ('HIGH', 'LOW') THEN t.output -> 'risk' END,
        'verdict', CASE WHEN t.output ->> 'verdict' IN ('ALLOW', 'CHALLENGE', 'BLOCK') THEN t.output -> 'verdict' END))
    WHERE t.app = d.app AND t.event_id = ANY (cleaned) AND NOT t.output ? 'removed';
    GET DIAGNOSTICS n = ROW_COUNT; done := done + n;
    UPDATE dashboard.verdicts v SET reason = gone
    WHERE v.app = d.app AND v.event_id = ANY (cleaned) AND v.reason <> gone;
    GET DIAGNOSTICS n = ROW_COUNT; done := done + n;
    UPDATE dashboard.lifts f SET reason = gone
    WHERE f.app = d.app AND f.event_id = ANY (cleaned) AND f.reason <> gone;
    GET DIAGNOSTICS n = ROW_COUNT; done := done + n;

    -- A block needs the name to stop its session. A minute after its end no try is on its way any more, and those that came are cleaned above
    IF NOT more THEN
        UPDATE engine.blocks SET user_id = d.new_name, device_id = NULL
        WHERE app = d.app AND user_id = d.user_id AND created_at < until AND ends_at < now() - interval '1 minute';
        GET DIAGNOSTICS n = ROW_COUNT; done := done + n;
    END IF;

    IF done = 0 AND NOT under_review AND now() > until
        AND NOT EXISTS (SELECT FROM engine.blocks WHERE app = d.app AND user_id = d.user_id AND created_at < until) THEN
        DELETE FROM engine.deletions WHERE app = d.app AND user_id = d.user_id AND deleted_at = d.deleted_at;
        GET DIAGNOSTICS done = ROW_COUNT;
    END IF;
    RETURN done;
END
$$;

-- --- Records that wait for a review (P-107) ----------------------------------------------------------------------------------------------

-- NOT_REVIEWED: nobody looked at it, and the reason says why (end_waiting below). Never the same as CLEARED
ALTER TABLE auditor.reviews DROP CONSTRAINT reviews_outcome_check;
ALTER TABLE auditor.reviews ADD CONSTRAINT reviews_outcome_check CHECK (outcome IN ('CLEARED', 'RECOMMENDED', 'WAITS_FOR_PERSON', 'NOT_REVIEWED'));
ALTER TABLE auditor.reviews ADD COLUMN stands_for integer; -- for how many records, when it is such a case
CREATE INDEX reviews_flood ON auditor.reviews (app, user_id, created_at) WHERE stands_for IS NOT NULL;

ALTER TABLE auditor.review_queue ADD COLUMN risk numeric NOT NULL GENERATED ALWAYS AS (
    CASE jsonb_typeof(payload #> '{sentinel_analysis,risk_score}')
        WHEN 'number' THEN greatest(0, least(1, (payload #> '{sentinel_analysis,risk_score}')::numeric)) ELSE 1 END) STORED;
CREATE INDEX review_queue_user ON auditor.review_queue (app, user_id, priority, risk, id DESC); -- counting needs only the index, not the records

-- One round. Of one user of an app at most 300 records wait, an hour of the auditor's work at 5 a minute, and blocks are counted apart. Those with
-- the highest risk stay. The others become one case for a person, a new one each hour, or when the last one was judged.
-- What waited for 24 hours goes to a person by itself. Only what the engine allowed without any sign doesn't: every ordinary request waits in this
-- queue too, so after a day without the auditor nobody could find an attack between them. It says NOT_REVIEWED.
CREATE FUNCTION engine.end_waiting(most integer) RETURNS integer
LANGUAGE plpgsql SET search_path = '' AS $$
DECLARE
    done integer;
    n integer;
    many record;
    ended text[];
    of_case text;
BEGIN
    WITH late AS (
        DELETE FROM auditor.review_queue WHERE id IN (
            SELECT id FROM auditor.review_queue WHERE created_at < now() - interval '24 hours' ORDER BY id LIMIT most FOR UPDATE SKIP LOCKED)
        RETURNING app, event_id, user_id, left(payload #>> '{sentinel_analysis,decision}', 100) AS decision,
            (payload #>> '{sentinel_analysis,decision}' = 'ALLOW' AND payload #> '{sentinel_analysis,anomaly_vectors}' = '[]') IS TRUE AS quiet
    ), saved AS (
        INSERT INTO auditor.reviews (app, event_id, user_id, engine_decision, outcome, reason)
        SELECT app, event_id, user_id, decision, CASE WHEN quiet THEN 'NOT_REVIEWED' ELSE 'WAITS_FOR_PERSON' END,
            CASE WHEN quiet THEN 'There was no review within 24 hours. The engine allowed it and saw nothing strange' ELSE 'There was no review within 24 hours' END
        FROM late ON CONFLICT (event_id) DO NOTHING
    ) SELECT count(*) INTO done FROM late;

    FOR many IN SELECT app, user_id, priority = 1 AS blocks, count(*) AS waiting FROM auditor.review_queue GROUP BY 1, 2, 3 HAVING count(*) > 300 LOOP
        EXIT WHEN done >= most;
        WITH over AS (
            DELETE FROM auditor.review_queue WHERE id IN (
                SELECT id FROM auditor.review_queue WHERE app = many.app AND user_id = many.user_id AND (priority = 1) = many.blocks
                ORDER BY risk, id DESC LIMIT least(many.waiting - 300, most) FOR UPDATE SKIP LOCKED)
            RETURNING event_id, risk, id
        ) SELECT array_agg(event_id ORDER BY risk DESC, id DESC) INTO ended FROM over
          WHERE NOT EXISTS (SELECT FROM auditor.reviews r WHERE r.event_id = over.event_id);
        n := coalesce(cardinality(ended), 0);
        CONTINUE WHEN n = 0;
        done := done + n;

        SELECT r.event_id INTO of_case FROM auditor.reviews r
        WHERE r.app = many.app AND r.user_id = many.user_id AND r.stands_for IS NOT NULL AND (r.engine_decision IS NOT DISTINCT FROM 'BLOCK') = many.blocks
            AND r.created_at > now() - interval '1 hour' AND NOT EXISTS (SELECT FROM dashboard.verdicts v WHERE v.event_id = r.event_id)
        ORDER BY r.created_at DESC LIMIT 1;
        IF of_case IS NULL THEN
            of_case := ended[1];
            INSERT INTO auditor.reviews (app, event_id, user_id, engine_decision, outcome, stands_for)
            VALUES (many.app, of_case, many.user_id, CASE WHEN many.blocks THEN 'BLOCK' END, 'WAITS_FOR_PERSON', 0);
        END IF;
        INSERT INTO auditor.reviews (app, event_id, user_id, engine_decision, outcome, reason)
        SELECT many.app, e, many.user_id, CASE WHEN many.blocks THEN 'BLOCK' END, 'NOT_REVIEWED', 'Too many records of this user waited. They are one case: ' || of_case
        FROM unnest(ended) AS e WHERE e <> of_case;
        UPDATE auditor.reviews SET stands_for = stands_for + n, reason = format('%s records of this user came faster than they could be reviewed. This is one of them. '
            'None was reviewed, and none was cleared: a real attack can hide among them. The engine''s own answers to them stand', to_char(stands_for + n, 'FM999,999,999'))
        WHERE event_id = of_case;
    END LOOP;
    RETURN done;
END
$$;

-- --- Data that is older than its time (D-036) --------------------------------------------------------------------------------------------

CREATE FUNCTION engine.remove_expired(most integer) RETURNS integer
LANGUAGE plpgsql SET search_path = '' AS $$
DECLARE
    old CONSTANT timestamptz := now() - interval '90 days';
    done integer := 0;
    n integer;
    t record;
    events text[] := ARRAY(SELECT event_id FROM engine.audit_logs WHERE created_at < old ORDER BY created_at LIMIT most);
BEGIN
    -- A record goes with all that belongs to it. Its block points to it, so that goes first
    IF events <> '{}' THEN
        FOR t IN SELECT * FROM unnest(ARRAY['dashboard.looks', 'dashboard.verdicts', 'dashboard.lifts', 'auditor.agent_traces', 'auditor.reviews',
                                            'auditor.review_queue', 'engine.blocks', 'engine.audit_logs']) AS name LOOP
            EXECUTE format('DELETE FROM %s WHERE event_id = ANY ($1)', t.name) USING events;
        END LOOP;
        done := cardinality(events);
    END IF;
    -- What has no record any more, and reports, which never have one
    FOR t IN SELECT * FROM (VALUES ('dashboard.looks', 'looked_at'), ('dashboard.verdicts', 'judged_at'), ('dashboard.lifts', 'lifted_at'),
            ('auditor.agent_traces', 'created_at'), ('auditor.reviews', 'created_at'), ('engine.outcomes', 'created_at'),
            ('engine.user_behavior_models_before_proof', 'updated_at')) AS of (name, age) LOOP
        EXECUTE format('DELETE FROM %1$s WHERE ctid = ANY (ARRAY(SELECT ctid FROM %1$s WHERE %2$I < $1 LIMIT $2))', t.name, t.age) USING old, most;
        GET DIAGNOSTICS n = ROW_COUNT; done := done + n;
    END LOOP;

    -- A profile goes 90 days after its user's last visit. updated_at says when they last gave a proof or taught the model, and the newest record when
    -- they last came. That is written down, so that a regular user isn't looked up again every hour.
    -- Three columns are cleared too: nobody has read or written them since 0009. A proof also does that (SAVE_DEVICE in engine/persistence/repository.py)
    FOR t IN SELECT * FROM (VALUES ('engine.user_context', ', known_devices = ''{}'', last_ip = NULL, last_geo_data = ''{}'''), ('engine.user_behavior_models', ''))
            AS of (name, cleared) LOOP
        EXECUTE format('WITH old AS (
                SELECT p.ctid AS at, (SELECT l.created_at FROM engine.audit_logs l
                    WHERE l.app = p.app AND md5(l.payload #>> ''{actor,user_id}'') = md5(p.user_id)
                    ORDER BY l.created_at DESC LIMIT 1) AS seen
                FROM %1$s p WHERE p.updated_at < $1 LIMIT $2 FOR UPDATE SKIP LOCKED
            ), stays AS (UPDATE %1$s p SET updated_at = old.seen %2$s FROM old WHERE p.ctid = old.at AND old.seen >= $1
            ), goes AS (DELETE FROM %1$s p USING old WHERE p.ctid = old.at AND (old.seen >= $1) IS NOT TRUE
            ) SELECT count(*) FROM old', t.name, t.cleared) INTO n USING old, most;
        done := done + n;
    END LOOP;
    RETURN done;
END
$$;

-- One round of the hourly job, for all apps. Gives how many rows it dealt with, so whoever calls it goes on until that is 0.
-- NULL: another engine does it right now.
CREATE FUNCTION engine.remove_old_data(most integer) RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
    done integer := 0;
    d engine.deletions;
BEGIN
    IF NOT pg_try_advisory_xact_lock(hashtext('engine.remove_old_data')) THEN RETURN NULL; END IF;
    FOR d IN SELECT * FROM engine.deletions ORDER BY deleted_at LOOP
        done := done + engine.go_on_forgetting(d, most);
        EXIT WHEN done >= most;
    END LOOP;
    IF done < most THEN done := done + engine.end_waiting(most); END IF;
    IF done < most THEN done := done + engine.remove_expired(most); END IF;
    RETURN done;
END
$$;

REVOKE EXECUTE ON FUNCTION engine.without_person(jsonb, text), engine.forget_user(text, text), engine.go_on_forgetting(engine.deletions, integer),
    engine.end_waiting(integer), engine.remove_expired(integer), engine.remove_old_data(integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION engine.forget_user(text, text), engine.remove_old_data(integer) TO sentinel_engine;
