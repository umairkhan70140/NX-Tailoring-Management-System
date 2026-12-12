from . import models
from . import pos_integration
from . import wizard
from . import controllers


def post_init_hook(env):
    """Initialize garment illustrations without rewriting financial history."""
    GarmentType = env['tailoring.garment.type'].sudo()
    GarmentType._initialize_default_diagrams()
    GarmentType._sync_diagram_custom_flags()


