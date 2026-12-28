-- Typing and identity models learn only from proven sessions now (issue 23, D-066). Those learned before may hold a stranger's typing, and
-- then the owner looks like the stranger. So they no longer judge or learn: every user's models start again.
-- They are set aside and not deleted. No service may read them; the owner of the database can look at them, or drop the table.
CREATE TABLE engine.user_behavior_models_before_proof (LIKE engine.user_behavior_models INCLUDING ALL);
INSERT INTO engine.user_behavior_models_before_proof SELECT * FROM engine.user_behavior_models;
DELETE FROM engine.user_behavior_models;
