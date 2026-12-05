# SPDX-License-Identifier: 0BSD
"""Keep only native-validated structural diagnostics from a synthetic test app."""
import argparse
import json
import math
import os
from pathlib import Path
import stat


PHASES = {'loaded', 'rendered', 'foreground', 'settled', 'stalled'}
ERRORS = {'Error', 'TypeError', 'SyntaxError', 'RangeError', 'ReferenceError',
          'URIError', 'EvalError', 'AggregateError'}
COUNTS = {'appChildren', 'appWidth', 'appHeight', 'viewportWidth',
          'viewportHeight', 'visibleControls'}
FLAGS = {'appVisible', 'rootInert', 'rootAriaHidden', 'splashVisible'}


def collect(source, destination):
    fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > 32768:
            raise ValueError('Not a bounded structural report')
        data = stream.read(32769)
    if len(data) > 32768:
        raise ValueError('Structural report grew beyond its bound')
    entries = json.loads(data)
    if type(entries) is not list or len(entries) > 8:
        raise ValueError('Invalid structural record count')
    for entry in entries:
        if type(entry) is not dict or set(entry) - {'phase', 'generation', 'snapshot', 'evaluationFailed', 'evaluationPending', 'recordedAt'}:
            raise ValueError('Unexpected structural record fields')
        if entry.get('phase') not in PHASES or type(entry.get('generation')) is not int or not 0 <= entry['generation'] <= 1_000_000:
            raise ValueError('Invalid structural generation')
        # Older native reports omit this optional field. Accept only the
        # producer's bounded numeric timestamp, never arbitrary metadata.
        if 'recordedAt' in entry:
            recorded_at = entry['recordedAt']
            if type(recorded_at) not in (int, float) or not math.isfinite(recorded_at) or not 0 <= recorded_at <= 4102444800:
                raise ValueError('Invalid structural record time')
        for flag in ('evaluationFailed', 'evaluationPending'):
            if type(entry.get(flag)) is not bool:
                raise ValueError('Invalid evaluation status')
        value = entry.get('snapshot')
        if value is None:
            continue
        if type(value) is not dict or set(value) != COUNTS | FLAGS | {'ready', 'resources', 'errors'}:
            raise ValueError('Unexpected renderer fields')
        if value['ready'] not in {'loading', 'interactive', 'complete', 'unknown'}:
            raise ValueError('Invalid document state')
        if any(type(value[key]) is not int or not 0 <= value[key] <= 10000 for key in COUNTS):
            raise ValueError('Invalid structural dimensions')
        if any(type(value[key]) is not bool for key in FLAGS):
            raise ValueError('Invalid visibility state')
        if type(value['resources']) is not int or not 0 <= value['resources'] <= 99:
            raise ValueError('Invalid resource count')
        if type(value['errors']) is not list or len(value['errors']) > 4 or any(type(name) is not str or name not in ERRORS for name in value['errors']):
            raise ValueError('Invalid error categories')
    # Publish only the validated shape, never arbitrary file contents.
    destination.write_text(json.dumps(entries, sort_keys=True) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    collect(args.source, args.destination)
