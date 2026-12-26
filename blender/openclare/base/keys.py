"""The keys under which openclare keeps its data in a .blend, all with the
number of the form those data have. A form that cannot be read as the one
before takes the next number, so that data are never mistaken for another
form's.

The registered properties are read by their names written out
(`owner.oc1_settings`): a new number renames them everywhere.
"""

DATA_VERSION = 1
PREFIX = f"oc{DATA_VERSION}_"

# Properties registered on Object.
SETTINGS = PREFIX + "settings"
SOURCE = PREFIX + "source"
FORMS = PREFIX + "forms"
DRAFT = PREFIX + "draft"
REFINED = PREFIX + "refined"
FORMS_OF = PREFIX + "forms_of"
TMESH = PREFIX + "tmesh"
COMPUTED = PREFIX + "computed"
# On Mesh.
OVERLAYS = PREFIX + "overlays"
POLES = PREFIX + "poles"
# On Scene.
INSPECT = PREFIX + "inspect"

# Custom properties of objects and of their curves.
REPORT = PREFIX + "report"
LET_GO = PREFIX + "let_go"
LET_GO_FAILED = PREFIX + "let_go_failed"
FORMS_KEY = PREFIX + "forms_key"
FORMS_SECONDS = PREFIX + "forms_seconds"
FORMS_SCULPTED = PREFIX + "forms_sculpted"
FORMS_STAMP = PREFIX + "forms_stamp"
# On the mesh of a cage held as a model: how many times it is subdivided to
# be shown.
CAGE = PREFIX + "cage"
# On the node groups of openclare: the models the menu of the group offers.
NODE_GROUP = PREFIX + "models"

# Mesh attributes.
FACE = "." + PREFIX + "face"
ON_SOURCE = PREFIX + "on_source"
