"""Real stars (owner 12-04 "B"): the list for the app; the admin import, checked against templates/estates/stars.json.
Reads and writes only through StarRepo."""
from controller import metro_view, schema                            # the Metros field checker (reused); the template (read-only)
from helper.errors import AppError                                   # {"code","message"} errors
from model.stars import StarRepo                                     # the only reader / writer of stars.json

TEMPLATE = "estates/stars.json"                                      # templates/estates/stars.json


def get() -> list[dict]:
    """Every star; [] = not imported yet (the app then draws no stars)."""
    return StarRepo().all()


def put(rows) -> dict:
    """Admin import: the whole list at once; 400 naming the field when one is wrong; nothing written then."""
    try:
        metro_view._walk(schema.get(TEMPLATE)["schema"], rows, "")   # each row, each field, each type
    except AppError as e:
        raise AppError(400, "stars.bad", e.message) from None   # same message, this feature's code
    return {"count": StarRepo().put_all(rows)}                       # how many are in the file now
