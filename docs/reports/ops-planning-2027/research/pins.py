"""Read public pinned metadata without downloading weights or running upstream code."""
import concurrent.futures
import datetime
import hashlib
import json
from pathlib import Path
import re
import urllib.request

folder = Path(__file__).parent


def probe(record):
    rev, url = record['revision'], record['project']
    result = dict(revision=rev, checked=str(datetime.datetime.now(datetime.UTC).date()))
    try:
        if url.startswith('https://github.com/'):
            repo = url.removeprefix('https://github.com/')
            assert re.fullmatch('[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+', repo)
            endpoint = 'https://api.github.com/repos/'+repo+'/git/trees/'+rev
            with urllib.request.urlopen(endpoint, timeout=20) as response:
                tree = json.load(response)
            files = {x['path']: x for x in tree['tree'] if x['type']=='blob'}
            result['tree'] = tree['sha']
            result['terms'] = {url+'/blob/'+rev+'/'+k: v['sha'] for k,v in files.items()
                               if re.match('license|copying|notice|licence', k, re.I)}
            result['docs'] = [url+'/blob/'+rev+'/'+k for k in files if k.lower().startswith('readme')]
        else:
            assert url.startswith('https://huggingface.co/')
            endpoint = url+'/raw/'+rev+'/README.md'
            with urllib.request.urlopen(endpoint, timeout=20) as response:
                card = response.read(2000000)
            result['card'] = endpoint
            result['digest'] = hashlib.sha256(card).hexdigest()
            result['declared'] = re.findall('^license: (.+)$',card.decode(), re.M)
    except Exception as err:
        result['error'] = type(err).__name__ + str(getattr(err,'code',''))
    return result


if __name__ == '__main__':
    inventory = json.loads((folder/'inventory.json').read_text())
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        print(json.dumps(dict(zip(inventory, pool.map(probe, inventory.values()))), indent=2))
