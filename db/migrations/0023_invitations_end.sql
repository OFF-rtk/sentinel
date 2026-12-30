-- An invitation has an end too (issue 74, D-137). It shows only when 0020 and 0021 meet.

-- The hourly job calls remove_expired() until it gives 0. What it did until now keeps its text in 0020, under another name
ALTER FUNCTION engine.remove_expired(integer) RENAME TO remove_expired_records;

CREATE FUNCTION engine.remove_expired(most integer) RETURNS integer
LANGUAGE plpgsql SET search_path = '' AS $$
DECLARE
    done integer := engine.remove_expired_records(most);
    n integer;
BEGIN
    -- 90 days after the link's end, like everything else (D-036). Who was invited stays in the list until an admin removes them or makes a new link
    DELETE FROM dashboard.invitations WHERE user_id IN (
        SELECT user_id FROM dashboard.invitations WHERE ends_at < now() - interval '90 days' LIMIT most);
    GET DIAGNOSTICS n = ROW_COUNT;
    RETURN done + n;
END
$$;
REVOKE EXECUTE ON FUNCTION engine.remove_expired(integer) FROM PUBLIC;
