-- A sentence to type instead of a code (issue 57, FR-018, D-107). An app allows it for each action, and only for what is harmless (D-043).

-- As in 0016, and an action may have "sentence". Sentinel can't know what an action does, so two things have to agree: the app lets it happen when
-- Sentinel is away, so nothing is lost by it, and its name is none of money, payout, email or login. The names only catch mistakes: such a list is never complete, and the app answers for what it calls harmless.
CREATE OR REPLACE FUNCTION engine.settings_problem(given jsonb) RETURNS text
LANGUAGE plpgsql IMMUTABLE SET search_path = '' AS $$
DECLARE
    named text;
    rules jsonb;
    plain text; -- as the auditor compares names: 'Log-in' and 'login' are the same to it
    seen text[] := '{}';
    words text;
    found text;
BEGIN
    IF given IS NULL OR jsonb_typeof(given) <> 'object' OR jsonb_typeof(given -> 'actions') IS DISTINCT FROM 'object' OR given - 'actions' <> '{}'
        OR given -> 'actions' = '{}' THEN
        RETURN 'The settings are one object with "actions", which names at least one action and nothing else';
    END IF;
    FOR named, rules IN SELECT key, value FROM jsonb_each(given -> 'actions') LOOP
        IF named !~ '^[A-Za-z][A-Za-z0-9 _-]{0,59}$' THEN
            RETURN 'The name of an action starts with a letter, and has at most 60 letters, digits, spaces, "_" and "-"';
        END IF;
        plain := regexp_replace(lower(named), '[^a-z0-9]', '', 'g');
        IF plain = 'login' AND named <> 'login' THEN
            RETURN format('"%s" looks like the login. That one is called "login"', named);
        END IF;
        IF plain = ANY (seen) THEN
            RETURN format('Another action is spelled almost alike: "%s"', named);
        END IF;
        seen := seen || plain;
        IF jsonb_typeof(rules) <> 'object' THEN
            RETURN format('"%s" needs strictness, without_answer and proofs', named);
        END IF;
        IF NOT rules ?& ARRAY['strictness', 'without_answer', 'proofs'] OR rules - ARRAY['strictness', 'without_answer', 'proofs', 'sentence'] <> '{}' THEN
            RETURN format('"%s" needs strictness, without_answer and proofs, may have sentence, and nothing else', named);
        END IF;
        IF rules -> 'strictness' NOT IN ('"strict"', '"normal"', '"relaxed"') THEN
            RETURN format('"%s": strictness is strict, normal or relaxed', named);
        END IF;
        IF rules -> 'without_answer' NOT IN ('"ask_for_proof"', '"hold"', '"go_on"') THEN
            RETURN format('"%s": without_answer is ask_for_proof, hold or go_on', named);
        END IF;
        IF jsonb_typeof(rules -> 'proofs') <> 'array' OR rules -> 'proofs' = '[]' OR NOT rules -> 'proofs' <@ '["code", "email", "passkey"]' THEN
            RETURN format('"%s": proofs is a list with at least one of code, email and passkey', named);
        END IF;
        IF coalesce(rules -> 'sentence', 'false') NOT IN ('true', 'false') THEN
            RETURN format('"%s": sentence is true or false', named);
        END IF;
        IF rules -> 'sentence' = 'true' AND (rules -> 'without_answer' <> '"go_on"' OR rules -> 'strictness' = '"strict"') THEN
            RETURN format('"%s": a typed sentence is only for something harmless, so without_answer has to be go_on and strictness not strict', named);
        END IF;
        IF rules -> 'sentence' = 'true' THEN
            -- "changePIN" and "change_pin" are the words "change pin". Any word is found on its own and spelled apart ("i b a n", "cash-out").
            -- Long ones also inside of another word ("changepassword"). Never across two words: "do not push" has no "otp" in it
            words := trim(regexp_replace(lower(regexp_replace(named, '([a-z0-9])([A-Z])', '\1 \2', 'g')), '[^a-z0-9]+', ' ', 'g'));
            SELECT word INTO found FROM (
                SELECT unnest(ARRAY['login', 'password', 'passwd', 'passkey', 'passcode', 'passphrase', 'credential', 'authenticat', 'twofactor', 'twostep', 'onetime', 'recover', 'apikey',
                    'withdraw', 'transfer', 'money', 'payment', 'payout', 'payee', 'paypal', 'payroll', 'refund', 'cash', 'beneficiar', 'recipient', 'wallet', 'crypto', 'bitcoin', 'credit', 'debit',
                    'voucher', 'purchase', 'checkout', 'email', 'address', 'phonenumber', 'pincode', 'closeaccount', 'deleteaccount', 'removeaccount', 'accountnumber', 'sortcode']) AS word, true AS long
                UNION ALL
                SELECT unnest(ARRAY['logon', 'signin', 'signon', 'otp', 'mfa', '2fa', 'pin', 'token', 'tokens', 'pay', 'repay', 'prepay', 'fund', 'funds', 'card', 'cards', 'bank', 'banks', 'iban', 'buy', 'donate', 'invest',
                    'mail', 'phone', 'telephone']), false
            ) known WHERE long AND words ~ word OR ' ' || words || ' ' ~ (' ' || regexp_replace(word, '(.)', '\1 ?', 'g') || ' ')
            ORDER BY long DESC, word LIMIT 1;
            IF found IS NOT NULL THEN
                RETURN format('"%s" has the word "%s" in it. A typed sentence never counts for money, a payout method, contact data or a login. Set sentence to false, or give a harmless action another name', named, found);
            END IF;
        END IF;
    END LOOP;
    RETURN NULL;
END
$$;

-- Beside the record, whose own form is frozen: this ALLOW was given because a sentence was typed. It says nothing about who typed it
ALTER TABLE engine.audit_logs ADD COLUMN typed_sentence boolean NOT NULL DEFAULT false;

-- As in 0016, and an ALLOW for a typed sentence proves no device
CREATE OR REPLACE FUNCTION auditor.new_device_proven(asked text) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
    WITH this AS (
        SELECT id, app, settings_number, payload #>> '{action_context,action_type}' AS action, payload #>> '{actor,session_id}' AS session, payload #>> '{actor,user_id}' AS person
        FROM engine.audit_logs WHERE event_id = asked
    ), of_session AS MATERIALIZED (
        SELECT l.id, l.payload #>> '{action_context,action_type}' AS action, l.payload #>> '{sentinel_analysis,decision}' AS decision,
            l.payload #> '{sentinel_analysis,anomaly_vectors}' ? 'unknown_device' AS new_device, l.typed_sentence
        FROM engine.audit_logs l JOIN this
            ON l.payload #>> '{actor,session_id}' = this.session AND l.payload #>> '{actor,user_id}' = this.person AND l.app = this.app
    )
    SELECT EXISTS (
        SELECT FROM this
            JOIN of_session question ON question.id <= this.id AND question.decision = 'CHALLENGE' AND question.new_device
            JOIN of_session answer ON answer.id >= this.id AND answer.id > question.id AND answer.decision = 'ALLOW' AND NOT answer.typed_sentence
                AND (this.settings_number IS NULL OR answer.action = this.action)
    ) AND NOT EXISTS (SELECT FROM of_session WHERE decision = 'BLOCK')
$$;
