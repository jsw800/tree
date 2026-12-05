import importlib
import os

EFFECTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'effects')


def get_effect(name):
    return importlib.import_module('effects.%s' % name).Effect


def available_effects():
    # relative to this file, so it works whatever directory run.py is started from
    return sorted(file[:-3] for file in os.listdir(EFFECTS_DIR)
                  if file.endswith('.py') and not file.startswith('_'))
