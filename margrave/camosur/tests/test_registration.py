"""How camosur finds the game: an entry point, a route and a persona section."""

from importlib.metadata import entry_points

from camosur.brain import activities
from camosur.brain.config import Config, RouteShape

from margrave.camosur import ACTIVITY, ROUTE
from margrave.camosur.activity import WEST_MARCHES

RAW = {
    "networks": {"efnet": {"nicks": ["camosur"]}},
    "routes": {
        "banter": {
            "model": "m1",
            "input_usd_per_mtok": 1.0,
            "output_usd_per_mtok": 4.0,
        }
    },
}


def test_the_activity_is_published_through_the_camosur_entry_point():
    (found,) = [
        ep
        for ep in entry_points(group=activities.ENTRY_POINT_GROUP)
        if ep.name == ACTIVITY
    ]
    assert found.load() is WEST_MARCHES


def test_camosur_loads_the_game_once_before_chat():
    loaded = activities.load_activities()
    assert loaded.count(WEST_MARCHES) == 1
    assert loaded.index(WEST_MARCHES) < len(loaded) - 1


def test_the_game_route_speaks_and_falls_back_to_banters_model():
    assert activities.route_shapes()[ROUTE] == RouteShape(True, 400, fallback=True)
    routes = Config.from_dict(RAW).routes
    assert routes[ROUTE].model_id == routes["banter"].model_id
    assert (routes[ROUTE].speaks, routes[ROUTE].max_output_tokens) == (True, 400)


def test_the_eval_route_resolves():
    assert list(activities.eval_routes()) == [ROUTE]
