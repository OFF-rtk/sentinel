-- A device is known only after the app said that its user passed a second proof there (D-056, D-066).
-- The devices in `known_devices` were remembered without one, some of them a stranger's, so they are not copied: every user proves
-- their device once. That column, `last_ip` and `last_geo_data` stay for what they hold, but the engine no longer reads or writes them.
ALTER TABLE engine.user_context ADD COLUMN proven_devices text[] NOT NULL DEFAULT '{}';
