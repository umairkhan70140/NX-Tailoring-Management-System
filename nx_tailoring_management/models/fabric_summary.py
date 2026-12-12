"""Unit-normalized, component-by-component fabric readiness calculations."""


def summarize_fabric(components, missing_components=False, requirements_configured=True):
    required = received = shortage = 0.0
    states = []
    has_receipt = False
    for component in components:
        factor = {'meter': 1.0, 'yard': 0.9144}.get(component.get('length_unit') or 'meter')
        if factor is None:
            states.append('review')
            continue
        need = (component.get('suggested_length') or 0.0) * factor
        actual = (component.get('length_received') or 0.0) * factor
        has_receipt |= actual > 0 and component.get('status') in ('received', 'ready', 'cutting', 'used')
        required += need
        received += actual
        # Surplus in one component never pays for another component's shortage.
        short = max(0, need - actual)
        shortage += short
        if actual > 0 and need > 0 and round(short, 4) > 0:
            state = 'short'
        elif (need > 0 and actual <= 0) or component.get('status') not in ('received', 'ready', 'cutting', 'used'):
            state = 'pending'
        elif ((actual > 0 and need <= 0)
              or (component.get('width', 0) > 0 and not component.get('width_valid', True))
              or not component.get('details_complete', True)
              or not component.get('requirement_quantity_valid', True)
              or not component.get('cutting_confirmed')
              or component.get('cutting_suitability') in ('needs_review', 'short')):
            state = 'review'
        else:
            state = 'ready'
        states.append(state)
    if not states or missing_components:
        states.append('pending')
    state = next((value for value in ('short', 'pending', 'review') if value in states), 'ready')
    if state == 'pending' and has_receipt and not missing_components:
        state = 'partial'
    if not requirements_configured:
        state = 'unconfigured'
    return {'required_m': required, 'received_m': received,
            'shortage_m': shortage, 'state': state}
