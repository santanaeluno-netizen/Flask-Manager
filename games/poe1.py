from games.base_adapter import GameAdapter

ADAPTER = GameAdapter("poe1", "Path of Exile 1", frozenset({
    "pathofexile.exe", "pathofexile_x64.exe",
    "pathofexilesteam.exe", "pathofexile_x64steam.exe",
    "pathofexileegs.exe", "pathofexile_x64egs.exe",
}))
