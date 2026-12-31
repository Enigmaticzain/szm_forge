"""Independent EXP-0273 diagnostic for main after #224. Run on an isolated export.

Keep the upstream experiment unchanged. Check the wire view and authored record
separately, including a fresh read and mismatches on either side of the boundary.
"""
from copy import deepcopy
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient
from cad_service import main
from cad_service.documents import DocumentStore
from docs.engineering.research.trials.lineage.run import advance, assembly, reopen, require


def check(record, wire):
    expected = dict(status="valid", needs_repair=False, verified=False, mates=[],
                    counts=dict(total=0, resolved=0, unresolved=0, legacy=0))
    require('mate_references' not in record, 'computed data persisted')
    require(wire == record | {'mate_references': expected}, 'wire or saved fields changed')
    plate, fastener = record['spec']['items']
    require(record['revision'] == 8 and plate['spec']['b']['radius'] == 5
            and fastener['spec']['part'] == 'shcs', 'lost assembly edit')


def run():
    with TemporaryDirectory() as directory:
        store = DocumentStore(directory)
        with patch.object(main, 'DOCUMENT_STORE', store), TestClient(main.app) as app:
            created = app.post('/cad/documents', json=dict(name='plate', spec=assembly(4.5, 'hex_bolt')))
            require(created.status_code == 201, created.status_code)
            old = advance(store, created.json(), 7)
            url = '/cad/documents/' + old['id']
            update = app.put(url, json=dict(expected_revision=7, spec=assembly(5, 'shcs')))
            require(update.status_code == 200, update.status_code)
        record = reopen('document', directory, old['id'])
        require(len(record['write_audit']) == len(old['write_audit']) + 1, 'wrong write count')
        wire = update.json()
        check(record, wire)
        with patch.object(main, 'DOCUMENT_STORE', DocumentStore(directory)), TestClient(main.app) as app:
            read = app.get(url)
            require(read.status_code == 200 and read.json() == wire, 'fresh HTTP read differs')
        for fault in ('persisted view', 'changed dimension', 'false verification'):
            saved, body = deepcopy(record), deepcopy(wire)
            if fault == 'persisted view':
                saved['mate_references'] = body['mate_references']
            elif fault == 'changed dimension':
                saved['spec']['items'][0]['spec']['b']['radius'] = 4.5
            else:
                body['mate_references']['verified'] = True
            try:
                check(saved, body)
            except AssertionError:
                continue
            raise AssertionError('missed ' + fault)
        print('R8, 10 mm bore, shcs, one write, exact HTTP reread, zero mates, three controls rejected')


if __name__ == '__main__':
    run()
