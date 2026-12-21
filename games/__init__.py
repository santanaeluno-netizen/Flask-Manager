from games.poe1 import ADAPTER as POE1
from games.poe2 import ADAPTER as POE2

ADAPTERS = {adapter.profile: adapter for adapter in (POE1, POE2)}
