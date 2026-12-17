"""Guard local data-loss warnings across all iOS block entry points."""
from pathlib import Path
import runpy

import pytest

PROBE = Path(__file__).resolve().parents[1] / 'ios/NextRuntimeProbe'
adapter = runpy.run_path(str(PROBE / 'block_frontend.py'))
rewrite = adapter['rewrite']
SOURCE = (
    '{"banish_confirm":"Block?",block_node_confirm:"Block {name}?",'
    '"bulk_block_confirm":"Block {count} nodes?",banish_identity_confirm:"Block this identity?",'
    'lift_banishment_confirm:"Unblock?",other_banish_confirm:"Unrelated"}'
)


def test_only_the_four_block_confirmations_change():
    for warning in adapter['WARNINGS'].values():
        result = rewrite(SOURCE, warning)
        assert result.count(warning) == 4
        assert result.replace(' ' + warning, '') == SOURCE
        assert 'Block {name}? ' + warning in result
        assert 'Block {count} nodes? ' + warning in result
        assert result.endswith('lift_banishment_confirm:"Unblock?",other_banish_confirm:"Unrelated"}')
        with pytest.raises(ValueError):
            rewrite(result, warning)


def test_preserve_javascript_escapes():
    original = SOURCE.replace('Block?', r"Bloquer l\'utilisateur ?")
    assert r"Bloquer l\'utilisateur ? Attention" in rewrite(original, 'Attention')


@pytest.mark.parametrize('source', [
    SOURCE.replace('block_node_confirm', 'other'),
    SOURCE.replace('bulk_block_confirm', 'block_node_confirm'),
    SOURCE.replace('Block?', ''),
    SOURCE + SOURCE,
])
def test_staging_rejects_changed_prompts(source):
    with pytest.raises(ValueError):
        rewrite(source, 'Deletion warning')


def test_no_partial_update_when_a_locale_is_missing(tmp_path):
    assets = tmp_path / 'assets'
    assets.mkdir()
    for locale in adapter['WARNINGS']:
        if locale != 'zh':
            (assets / f'{locale}-fixture.js').write_text(SOURCE)
    with pytest.raises(ValueError, match='zh'):
        adapter['stage'](tmp_path)
    assert all(path.read_text() == SOURCE for path in assets.iterdir())
