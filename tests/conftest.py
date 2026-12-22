import pytest


def pytest_addoption(parser):
    parser.addoption("--navigateur", action="store_true", default=False,
                     help="lance les tests qui utilisent un vrai Chromium")


def pytest_collection_modifyitems(config, items):
    if config.getoption("--navigateur"):
        return
    passer = pytest.mark.skip(reason="test navigateur : lancer avec --navigateur")
    for item in items:
        if "navigateur" in item.keywords:
            item.add_marker(passer)
