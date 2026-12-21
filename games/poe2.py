from games.base_adapter import GameAdapter
from games.poe1 import ADAPTER as POE1

# Los dos clientes de Steam comparten los nombres de sus ejecutables.
ADAPTER = GameAdapter("poe2", "Path of Exile 2", POE1.executables)
