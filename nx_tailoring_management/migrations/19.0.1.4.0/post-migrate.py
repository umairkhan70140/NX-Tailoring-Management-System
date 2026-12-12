def migrate(cr, version):
    # The old unit was a nonstored related field. Snapshot its currently reported
    # unit; never change historical numeric values or infer past unit changes.
    cr.execute("""
        UPDATE tailoring_measurement_line AS value
           SET unit = definition.unit,
               label_snapshot = COALESCE(value.label_snapshot, definition.name),
               urdu_snapshot = COALESCE(value.urdu_snapshot, definition.urdu_label)
          FROM tailoring_measurement_type AS definition
         WHERE value.measurement_type_id = definition.id AND value.unit IS NULL
    """)
