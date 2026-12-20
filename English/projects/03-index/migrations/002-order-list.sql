CREATE INDEX orders_by_scope ON orders(tenant, state, created_at DESC, id DESC);
