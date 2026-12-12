from . import test_foundation
from . import test_earnings

from . import test_settlement
from . import test_salesman_workspace
from . import test_workshop_directory
from . import test_profit_reporting

# Odoo discovers test modules exposed directly on the tests package.
from .tailoring import test_earnings as test_tailoring_earnings
from .tailoring import test_integration as test_tailoring_integration
from .pos import test_pos_commission
