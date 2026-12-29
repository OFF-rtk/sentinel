-- Kinds, users and apps take turns for a review (issue 76, D-145): CLAIM and APPS in auditor/api/agents/reviews.py. Only indexes, no data changes.

-- The oldest record of an app and a kind. It takes the place of the index by kind alone, which nothing else used
CREATE INDEX review_queue_turns ON auditor.review_queue (app, priority, quiet, id);
DROP INDEX auditor.review_queue_order;

-- Who had a review by the AI in the last hour, without reading the many that were cleared
CREATE INDEX reviews_by_ai ON auditor.reviews (app, created_at) WHERE outcome NOT IN ('CLEARED', 'NOT_REVIEWED');
