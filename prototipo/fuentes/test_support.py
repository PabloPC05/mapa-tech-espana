"""Datos sintéticos de elegibilidad para pruebas sin red."""
def verify(c, identifier):
    stamp='2026-01-01T10:00:00+00:00'
    c.execute("""INSERT INTO evidence(event_id,field_path,value_json,source_url,fetched_at,document_sha256,method,selector)
        VALUES(?,'eligibility','"audience"','https://example.org/students',?,?,'structured','$.audience')""",
        (identifier,stamp,'a'*64))
    c.execute("""UPDATE events SET checked=?, verified_at=?, eligibility='audience',status_reason=NULL,
        status=CASE WHEN state IN ('cancelled','postponed') THEN 'archived' ELSE 'active' END WHERE id=?""",
        (stamp,stamp,identifier))
