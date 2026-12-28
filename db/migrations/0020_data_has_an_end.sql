-- Data has an end, and a user can be deleted (issue 55, FR-014, FR-015, SC-005, D-087, D-089, D-119 to D-123, D-128, P-107).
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
    next_look   timestamptz NOT NULL DEFAULT now(), -- when the job looks at it again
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
        ON CONFLICT (app, user_id) DO UPDATE SET deleted_at = now(), next_look = now();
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

    -- Tries during a block are recorded with the name until the block ends, also long after the deletion.
    -- A block's own times are from the engine's clock, all others here from this one. So its record says when it began, and its times only how long it lasts
    blocked := ARRAY(SELECT b.session_id FROM engine.blocks b JOIN engine.audit_logs l ON l.event_id = b.event_id
        WHERE b.app = d.app AND b.user_id = d.user_id AND l.created_at < until);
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
    -- What end_waiting() wrote names nobody and stays: it warns that nobody looked
    UPDATE auditor.reviews r SET user_id = d.new_name,
        reason = CASE WHEN r.stands_for IS NOT NULL OR r.outcome = 'NOT_REVIEWED' THEN r.reason ELSE gone END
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
        UPDATE engine.blocks b SET user_id = d.new_name, device_id = NULL FROM engine.audit_logs l
        WHERE b.app = d.app AND b.user_id = d.user_id AND l.event_id = b.event_id AND l.created_at < until
            AND l.created_at + (b.ends_at - b.created_at) < now() - interval '1 minute';
        GET DIAGNOSTICS n = ROW_COUNT; done := done + n;
    END IF;

    IF done = 0 AND NOT under_review AND now() > until
        AND NOT EXISTS (SELECT FROM engine.blocks b JOIN engine.audit_logs l ON l.event_id = b.event_id
            WHERE b.app = d.app AND b.user_id = d.user_id AND l.created_at < until) THEN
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

-- quiet: the engine allowed it and saw nothing strange. weight: who stays longest when too many wait. The risk decides, but an allowed action with a
-- sign comes before every one without, and then any other action before a login: neither the app nor the engine says which of them move money
ALTER TABLE auditor.review_queue
    ADD COLUMN quiet  boolean NOT NULL GENERATED ALWAYS AS (coalesce(
        payload #>> '{sentinel_analysis,decision}' = 'ALLOW' AND payload #> '{sentinel_analysis,anomaly_vectors}' = '[]', false)) STORED,
    ADD COLUMN weight numeric NOT NULL GENERATED ALWAYS AS (
        CASE WHEN coalesce(payload #>> '{sentinel_analysis,decision}', '') IN ('BLOCK', 'CHALLENGE') THEN 0
            ELSE CASE WHEN payload #> '{sentinel_analysis,anomaly_vectors}' = '[]' THEN 0 ELSE 4 END
                + CASE WHEN lower(regexp_replace(payload #>> '{action_context,action_type}', '[^a-zA-Z0-9]', '', 'g')) = 'login' THEN 0 ELSE 2 END END
        + CASE jsonb_typeof(payload #> '{sentinel_analysis,risk_score}')
            WHEN 'number' THEN greatest(0, least(1, (payload #> '{sentinel_analysis,risk_score}')::numeric)) ELSE 1 END) STORED;
CREATE INDEX review_queue_user ON auditor.review_queue (app, user_id, priority, weight, id DESC);
CREATE INDEX review_queue_event ON auditor.review_queue (event_id); -- for remove_expired(): else 500 old records cost a look at the whole queue

-- Many records of one user become one case for a person: a new one each hour, or when the last one was judged. The first of them stands for all.
-- Blocks, challenges and allowed actions (priority 1, 2 and 3) are never in one case
CREATE FUNCTION auditor.into_one_case(of_app text, who text, kind smallint, events text[]) RETURNS void
LANGUAGE plpgsql SET search_path = '' AS $$
DECLARE
    answer CONSTANT text := CASE kind WHEN 1 THEN 'BLOCK' WHEN 2 THEN 'CHALLENGE' ELSE 'ALLOW' END;
    of_case text;
BEGIN
    events := ARRAY(SELECT e FROM unnest(events) WITH ORDINALITY AS of (e, place)
        WHERE NOT EXISTS (SELECT FROM auditor.reviews r WHERE r.event_id = e) ORDER BY place);
    IF events = '{}' THEN RETURN; END IF;
    of_case := auditor.open_case(of_app, who, answer);
    IF of_case IS NULL THEN
        of_case := events[1];
        INSERT INTO auditor.reviews (app, event_id, user_id, engine_decision, outcome, stands_for) VALUES (of_app, of_case, who, answer, 'WAITS_FOR_PERSON', 0);
    END IF;
    INSERT INTO auditor.reviews (app, event_id, user_id, engine_decision, outcome, reason)
    SELECT of_app, e, who, answer, 'NOT_REVIEWED', 'Too many records of this user waited. They are one case: ' || of_case FROM unnest(events) AS e WHERE e <> of_case;
    UPDATE auditor.reviews SET stands_for = stands_for + cardinality(events), reason = format(
        '%s records of this user could not be reviewed in time. This is one of them. None was reviewed, and none was cleared: a real attack can hide among them. %s',
        to_char(stands_for + cardinality(events), 'FM999,999,999'),
        CASE answer WHEN 'ALLOW' THEN 'The engine allowed all of them' ELSE 'The engine''s own answers to them stand' END)
    WHERE event_id = of_case;
END
$$;

CREATE FUNCTION auditor.open_case(of_app text, who text, answer text) RETURNS text
LANGUAGE sql STABLE SET search_path = '' AS $$
    SELECT r.event_id FROM auditor.reviews r
    WHERE r.app = of_app AND r.user_id = who AND r.stands_for IS NOT NULL AND r.engine_decision = answer AND r.created_at > now() - interval '1 hour'
        AND NOT EXISTS (SELECT FROM dashboard.verdicts v WHERE v.event_id = r.event_id)
    ORDER BY r.created_at DESC LIMIT 1
$$;

-- One round over a part of the queue: the records from this id on, twice as many as "most". Gives the id to go on from, 0 at the end.
-- It also ends after 20 times as many ids: between the few that stay of a flood and the next record there can be 400,000 just deleted, and Postgres
-- still has to step over each of them
-- 1. Of one user of an app at most 300 blocks, 300 challenges and 300 allowed actions wait: an hour of the auditor's work at 5 a minute for each. Those
--    with the least weight become one case. They are counted apart, so that what was refused never pushes out what was let in
-- 2. Only when nobody here has too many: what waited for 24 hours goes to a person by itself, or as one case when it is more than 5 of one user.
--    Not what the engine allowed without any sign. Every ordinary request waits in this queue too, so after a day without the auditor nobody could
--    find an attack between them. It says NOT_REVIEWED
-- Never by reading the whole table: when one user has half of a long queue Postgres would prefer that, 3 seconds for one count of 800,000 records
CREATE FUNCTION engine.end_waiting(most integer, place bigint) RETURNS bigint
LANGUAGE plpgsql SET search_path = '' SET enable_seqscan = off SET enable_bitmapscan = off AS $$
DECLARE
    late CONSTANT timestamptz := now() - interval '24 hours';
    last bigint;
    done integer := 0;
    counted integer := 0;
    n integer;
    many record;
    ended text[];
BEGIN
    IF place <= 1 THEN place := (SELECT min(id) FROM auditor.review_queue); END IF;
    IF place IS NULL OR place > pg_sequence_last_value('auditor.review_queue_id_seq') THEN RETURN 0; END IF;
    last := (SELECT max(id) FROM (SELECT id FROM auditor.review_queue WHERE id >= place AND id < place + 20 * most ORDER BY id LIMIT 2 * most) AS part);
    IF last IS NULL THEN RETURN place + 20 * most; END IF;
    -- Each user is counted once, where the record is that would stay longest. And when many of them have many, the part ends earlier
    FOR many IN SELECT q.id, q.app, q.user_id, q.priority FROM auditor.review_queue q WHERE q.id BETWEEN place AND last
            AND q.id = (SELECT f.id FROM auditor.review_queue f WHERE f.app = q.app AND f.user_id = q.user_id AND f.priority = q.priority ORDER BY f.weight DESC, f.id LIMIT 1)
            ORDER BY q.id LOOP
        EXIT WHEN done >= most;
        IF counted >= 20 * most THEN
            last := many.id - 1;
            EXIT;
        END IF;
        SELECT count(*) INTO n FROM (SELECT FROM auditor.review_queue
            WHERE app = many.app AND user_id = many.user_id AND priority = many.priority LIMIT 300 + most - done) AS theirs;
        counted := counted + n;
        n := n - 300;
        CONTINUE WHEN n <= 0;
        WITH over AS (
            DELETE FROM auditor.review_queue WHERE id IN (
                SELECT id FROM auditor.review_queue WHERE app = many.app AND user_id = many.user_id AND priority = many.priority
                ORDER BY weight, id DESC LIMIT n FOR UPDATE SKIP LOCKED)
            RETURNING event_id, weight, id
        ) SELECT coalesce(array_agg(event_id ORDER BY weight DESC, id), '{}') INTO ended FROM over;
        done := done + cardinality(ended);
        PERFORM auditor.into_one_case(many.app, many.user_id, many.priority, ended);
    END LOOP;
    IF done > 0 THEN RETURN place; END IF; -- the same part again

    WITH quiet AS (
        DELETE FROM auditor.review_queue WHERE id IN (
            SELECT id FROM auditor.review_queue WHERE id BETWEEN place AND last AND created_at < late AND quiet FOR UPDATE SKIP LOCKED)
        RETURNING app, event_id, user_id
    ) INSERT INTO auditor.reviews (app, event_id, user_id, engine_decision, outcome, reason)
    SELECT app, event_id, user_id, 'ALLOW', 'NOT_REVIEWED', 'There was no review within 24 hours. The engine allowed it and saw nothing strange' FROM quiet
    ON CONFLICT (event_id) DO NOTHING;
    FOR many IN SELECT DISTINCT app, user_id, priority FROM auditor.review_queue WHERE id BETWEEN place AND last AND created_at < late LOOP
        IF done >= most THEN RETURN place; END IF; -- the same part again
        WITH old AS (
            DELETE FROM auditor.review_queue WHERE id IN (
                SELECT id FROM auditor.review_queue WHERE app = many.app AND user_id = many.user_id AND priority = many.priority AND created_at < late AND NOT quiet
                LIMIT most FOR UPDATE SKIP LOCKED)
            RETURNING event_id, weight, id
        ) SELECT coalesce(array_agg(event_id ORDER BY weight DESC, id), '{}') INTO ended FROM old;
        done := done + cardinality(ended);
        IF cardinality(ended) > 5 OR auditor.open_case(many.app, many.user_id, CASE many.priority WHEN 1 THEN 'BLOCK' WHEN 2 THEN 'CHALLENGE' ELSE 'ALLOW' END) IS NOT NULL THEN
            PERFORM auditor.into_one_case(many.app, many.user_id, many.priority, ended);
        ELSE
            INSERT INTO auditor.reviews (app, event_id, user_id, engine_decision, outcome, reason)
            SELECT many.app, e, many.user_id, CASE many.priority WHEN 1 THEN 'BLOCK' WHEN 2 THEN 'CHALLENGE' ELSE 'ALLOW' END, 'WAITS_FOR_PERSON',
                'There was no review within 24 hours' FROM unnest(ended) AS e
            ON CONFLICT (event_id) DO NOTHING;
        END IF;
    END LOOP;
    RETURN CASE WHEN done >= most THEN place ELSE last + 1 END;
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

-- One round of one part of the hourly job, for all apps. The engine calls each part until it gives 0, every time from the place that it gave last,
-- first 1. Each round is a transaction of its own, so a part that fails takes nothing from the others.
-- One round at a time, whichever part and engine: the parts change the same rows in another order, so side by side they could stop each other.
-- A deletion waits for the round that runs. For the others NULL: another engine has its turn, so try again.
CREATE FUNCTION engine.remove_old_data(part text, most integer, place bigint) RETURNS bigint
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
    done integer := 0;
    n integer;
    looked boolean := false;
    d engine.deletions;
BEGIN
    IF part = 'deleted users' THEN
        PERFORM pg_advisory_xact_lock(hashtext('engine.remove_old_data'));
    ELSIF NOT pg_try_advisory_xact_lock(hashtext('engine.remove_old_data')) THEN
        RETURN NULL;
    END IF;
    IF part = 'waiting' THEN RETURN engine.end_waiting(most, place); END IF;
    IF part = 'expired' THEN RETURN least(1, engine.remove_expired(most)); END IF;
    IF part <> 'deleted users' THEN RAISE EXCEPTION 'No such part: %', part; END IF;
    FOR d IN SELECT * FROM engine.deletions WHERE next_look <= now() ORDER BY next_look LIMIT 100 LOOP
        looked := true;
        n := engine.go_on_forgetting(d, most);
        IF n = 0 THEN -- nothing to do for now, so the next hour looks again. Not when the user was deleted once more meanwhile
            UPDATE engine.deletions SET next_look = now() + interval '10 minutes' WHERE app = d.app AND user_id = d.user_id AND next_look = d.next_look;
        END IF;
        done := done + n;
        EXIT WHEN done >= most;
    END LOOP;
    RETURN looked::integer;
END
$$;

REVOKE EXECUTE ON FUNCTION engine.without_person(jsonb, text), engine.forget_user(text, text), engine.go_on_forgetting(engine.deletions, integer),
    auditor.into_one_case(text, text, smallint, text[]), auditor.open_case(text, text, text), engine.end_waiting(integer, bigint),
    engine.remove_expired(integer), engine.remove_old_data(text, integer, bigint) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION engine.forget_user(text, text), engine.remove_old_data(text, integer, bigint) TO sentinel_engine;
