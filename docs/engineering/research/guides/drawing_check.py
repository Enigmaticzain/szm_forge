"""Independent raw DXF circle check for the owned plate fixture only."""

from math import pi
from tests.test_cad_drawing_9001 import DrawingExportTests


def circles(text):
    lines = text.splitlines()
    in_entities = False
    entity = None
    result = []
    for code, value in zip(lines[::2], lines[1::2], strict=True):
        code = int(code)
        if code == 0:
            if entity is not None:
                result.append(tuple(entity[i] for i in (10, 20, 40)))
            if value == "ENDSEC":
                in_entities = False
            entity = {} if value == "CIRCLE" and in_entities else None
        elif code == 2 and value == "ENTITIES":
            in_entities = True
        elif code in (10, 20, 40) and entity is not None:
            if code in entity:
                raise ValueError("duplicate scalar")
            entity[code] = float(value)
    return result


def compare():
    DrawingExportTests.setUpClass()
    test = DrawingExportTests()
    test.setUp()
    try:
        doc = test.create_document()
        for revision, change, radius in [
            (1, None, 4.5),
            (2, "edited_spec", 5),
            (3, "removed_hole_spec", None),
        ]:
            if change:
                response = test.client.put(
                    f"/cad/documents/{doc['id']}",
                    json={"expected_revision": revision - 1, "spec": test.fixture[change]},
                )
                test.assertEqual(response.status_code, 200)
                stale = test.export(dict(document_id=doc["id"], expected_revision=revision - 1))
                test.assertEqual(stale.status_code, 409)
            reply = test.export(dict(document_id=doc["id"], expected_revision=revision))
            test.assertEqual(reply.status_code, 200)
            body = reply.json()
            found = circles(body["dxf"])
            test.assertEqual(found, [(50, 30, radius)] if radius else [])
            test.assertEqual(len(body["stale"]), 0 if radius else 3)
            print(revision, found, body["stale"])
        print("extra removed volume in cubic millimetres", pi * 6 * (5**2 - 4.5**2))
    finally:
        test.tearDown()


if __name__ == "__main__":
    compare()
