from dataclasses import dataclass
from pathlib import PureWindowsPath


@dataclass(frozen=True)
class GameAdapter:
    profile: str
    name: str
    executables: frozenset[str]

    def matches(self, executable):
        return PureWindowsPath(executable).name.casefold() in self.executables

    def matches_window(self, executable, title):
        if not self.matches(executable):
            return False
        names = {"path of exile": "poe1", "path of exile 1": "poe1", "path of exile 2": "poe2",
                 "pathofexile": "poe1", "pathofexile2": "poe2"}
        folder_game = names.get(PureWindowsPath(executable).parent.name.casefold())
        title_game = names.get(title.strip().casefold())
        identities = {game for game in (folder_game, title_game) if game}
        return identities == {self.profile}
