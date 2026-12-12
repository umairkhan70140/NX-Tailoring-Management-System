"""Refuse duplicate active invoice ownership; never repair financial records."""


def migrate(cr, version):
    cr.execute("""SELECT 1 FROM information_schema.columns
                  WHERE table_schema = current_schema() AND table_name = 'account_move'
                    AND column_name = 'tailoring_order_id'""")
    if not cr.fetchone():
        return
    cr.execute("""SELECT tailoring_order_id, array_agg(id ORDER BY id)
                    FROM account_move
                   WHERE tailoring_order_id IS NOT NULL AND state != 'cancel'
                GROUP BY tailoring_order_id HAVING count(*) > 1""")
    duplicates = cr.fetchall()
    if duplicates:
        raise RuntimeError(
            'Tailoring upgrade stopped: duplicate active accounting documents require manual review. '
            'No invoices were modified. Order/document IDs: %s' % duplicates)
