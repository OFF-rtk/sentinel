-- The auditor may ask why the engine blocked in one record (issue 45, D-074, P-098). The reason is saved with the block and not in the record,
-- so the review saw a BLOCK and nothing that explained it.
-- Only the block that was saved together with this record counts: no other block of the session, and none for a try during a block. Then the
-- answer is NULL. The auditor still can't read the blocks.
-- SECURITY DEFINER: runs with the rights of the table's owner.
CREATE FUNCTION auditor.block_reason(asked text) RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
    SELECT reason FROM engine.blocks WHERE event_id = asked
$$;
REVOKE EXECUTE ON FUNCTION auditor.block_reason(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION auditor.block_reason(text) TO sentinel_auditor;
